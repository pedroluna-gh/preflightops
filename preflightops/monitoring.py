"""Offline observability evidence validation.

The validator deliberately uses configuration only. It never calls provider
APIs or requires secrets, making it safe for pull requests from forks.
"""

from typing import Any, TypeGuard
from urllib.parse import urlparse

from .validators import canonical_environment

SCOPE_UNKNOWN = "monitoring-scope-unknown"
SCOPE_RECOMMENDATION = (
    "Do not proceed. Verify the monitoring scope and enabled references for this change."
)

SUPPORTED_PROVIDERS = {
    "datadog",
    "grafana",
    "prometheus",
    "zabbix",
    "gcp-cloud-monitoring",
    "other",
}


def _valid_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _finding(rule_id: str, description: str, score: int, severity: str = "medium") -> dict:
    return {
        "id": rule_id,
        "description": description,
        "severity": severity,
        "score": score,
        "source": "Observability",
    }


def _identifier(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _inventory_by_id(inventory: Any) -> dict[str, dict]:
    if inventory is None:
        return {}
    if not isinstance(inventory, dict) or not isinstance(inventory.get("monitors"), list):
        raise ValueError("Monitor inventory must contain a top-level 'monitors' list.")
    by_id: dict[str, dict] = {}
    for item in inventory["monitors"]:
        if not isinstance(item, dict) or not _identifier(item.get("id")):
            raise ValueError("Every monitor requires a non-empty, unpadded string 'id'.")
        if item["id"] in by_id:
            raise ValueError("Monitor inventory IDs must be unique.")
        provider = item.get("provider")
        if not isinstance(provider, str) or provider.lower() not in SUPPORTED_PROVIDERS:
            raise ValueError("Every monitor requires a supported provider.")
        if "enabled" in item and not isinstance(item["enabled"], bool):
            raise ValueError("Monitor 'enabled' must be a boolean when present.")
        by_id[item["id"]] = {**item, "provider": provider.lower()}
    return by_id


def _matches_scope(change: dict, monitor: dict) -> bool:
    # A direct ID reference binds legacy inventories. Explicit scope always takes precedence.
    for key in ("service", "environment"):
        value = change.get(key)
        if not _identifier(value) or value.lower() in {"unknown", "not-provided", "n/a"}:
            return False
        if key in monitor and monitor[key] != value:
            if key == "service":
                return False
            try:
                if canonical_environment(monitor[key]) != canonical_environment(value):
                    return False
            except ValueError:
                return False
    return True


def validate_monitoring_evidence(
    change: dict, inventory: Any = None, policy: dict | None = None
) -> tuple[list[dict], dict]:
    """Count only explicitly referenced, enabled monitors in the change's scope."""
    plan = change.get("monitoring_plan") or {}
    if not isinstance(plan, dict):
        plan = {}
    findings: list[dict] = []
    dashboards = plan.get("dashboards", [])
    if not isinstance(dashboards, list):
        dashboards = []
    monitoring_policy = (policy or {}).get("monitoring", {})
    minimum = monitoring_policy.get("minimum_enabled_monitors", 0)
    required_providers = monitoring_policy.get("required_providers", [])
    referenced = plan.get("monitor_ids", [])
    if referenced is None:
        referenced = []
    if not isinstance(referenced, list) or not all(_identifier(item) for item in referenced):
        raise ValueError("monitoring_plan.monitor_ids must contain non-empty, unpadded strings.")
    referenced = sorted(set(referenced))

    validation_enabled = (
        inventory is not None or minimum > 0 or bool(required_providers) or bool(referenced)
    )
    invalid_urls = [url for url in dashboards if validation_enabled and not _valid_url(url)]
    for url in invalid_urls:
        findings.append(
            _finding(
                "monitoring-invalid-dashboard-url",
                f"Monitoring dashboard URL is invalid: {url}",
                15,
            )
        )

    by_id = _inventory_by_id(inventory)
    scope_unknown = validation_enabled and not referenced
    enabled = []
    for monitor_id in referenced:
        monitor = by_id.get(monitor_id)
        if monitor is None:
            scope_unknown = True
            findings.append(
                _finding(
                    "monitoring-reference-not-found",
                    f"Referenced monitor '{monitor_id}' is not present in the inventory",
                    20,
                    "high",
                )
            )
        elif not _matches_scope(change, monitor) or "enabled" not in monitor:
            scope_unknown = True
        elif not monitor["enabled"]:
            findings.append(
                _finding(
                    "monitoring-reference-disabled",
                    f"Referenced monitor '{monitor_id}' is disabled",
                    20,
                    "high",
                )
            )
        else:
            enabled.append(monitor)

    if scope_unknown:
        findings.append(
            _finding(
                SCOPE_UNKNOWN,
                "Check monitor references, service, environment and enabled state.",
                0,
                "high",
            )
        )
    if len(enabled) < minimum:
        findings.append(
            _finding(
                "monitoring-insufficient-coverage",
                f"Policy requires at least {minimum} enabled monitors; found {len(enabled)}",
                25,
                "high",
            )
        )
    enabled_providers = {item["provider"] for item in enabled}
    for provider in required_providers:
        if provider not in enabled_providers:
            findings.append(
                _finding(
                    "monitoring-required-provider-missing",
                    f"Policy requires an enabled {provider} monitor",
                    25,
                    "high",
                )
            )

    return findings, {
        "status": "pass" if not findings else "fail",
        "dashboard_count": len(dashboards),
        "valid_dashboard_count": len(dashboards) - len(invalid_urls),
        "inventory_monitor_count": len(by_id),
        "enabled_monitor_count": len(enabled),
        "referenced_monitor_ids": referenced,
        "providers": sorted(enabled_providers),
    }
