"""A shared inventory must not lend coverage to unrelated changes."""

from copy import deepcopy

import pytest

from preflightops.monitoring import validate_monitoring_evidence
from preflightops.policy import load_policy_pack
from preflightops.risk_engine import assess_risk

LATENCY = {"id": "latency", "provider": "grafana", "enabled": True}
ERRORS = {"id": "errors", "provider": "prometheus", "enabled": True}
FOREIGN = {"id": "payroll", "provider": "prometheus", "enabled": True, "service": "payroll"}


def _change(*ids):
    return {
        "service": "checkout",
        "environment": "production",
        "monitoring_plan": {"monitor_ids": list(ids)},
    }


def _check(change, *monitors):
    policy = {"monitoring": {"minimum_enabled_monitors": 1, "required_providers": ["grafana"]}}
    return validate_monitoring_evidence(change, {"monitors": list(monitors)}, policy)


def test_travel_risk_does_not_drop_when_adding_an_unrelated_monitor():
    services = {
        "services": [
            {
                "name": "checkout",
                "criticality": "high",
                "owner": "sre",
                "runbook": "runbook",
                "business_impact": "checkout unavailable",
            }
        ]
    }
    change = _change("latency")
    change["monitoring_plan"].update(
        dashboards=["https://example.org/checkout"],
        alerts=["latency"],
        validation_window="30 minutes",
        success_criteria=["error rate below 1%"],
    )
    change.update(
        validation_plan=["Run a synthetic checkout"],
        rollback_plan="Redeploy checkout:1.2.3 if error rate rises, owner sre, within 10 minutes.",
    )

    def assess(*monitors):
        return assess_risk(
            services,
            {"change": change},
            policy=load_policy_pack("travel"),
            monitor_inventory={"monitors": list(monitors)},
        )

    baseline = assess(LATENCY)
    mixed = assess(LATENCY, FOREIGN)
    assert baseline["risk_score"] == mixed["risk_score"] == 80
    assert mixed["monitor_validation"]["inventory_monitor_count"] == 2
    assert mixed["monitor_validation"]["enabled_monitor_count"] == 1
    assert mixed["monitor_validation"]["status"] == "fail"
    change["monitoring_plan"]["monitor_ids"].append("errors")
    covered = assess(LATENCY, ERRORS)
    assert covered["risk_score"] == 55
    assert covered["monitor_validation"]["status"] == "pass"


def test_scope_and_providers_are_unique_stable_and_do_not_mutate_the_inputs():
    change = _change("latency", "errors", "latency")
    scoped = {**LATENCY, "service": "checkout", "environment": "production"}
    original = deepcopy((change, scoped))
    findings, report = _check(change, ERRORS, FOREIGN, scoped)
    assert not findings
    assert report["enabled_monitor_count"] == 2
    assert report["providers"] == ["grafana", "prometheus"]
    assert report["referenced_monitor_ids"] == ["errors", "latency"]
    assert (change, scoped) == original
    assert _check(_change("errors", "latency"), scoped, ERRORS, FOREIGN) == (findings, report)


def test_unreferenced_same_service_monitor_cannot_satisfy_a_provider_requirement():
    findings, report = _check(_change("errors"), ERRORS, {**LATENCY, "service": "checkout"})
    assert [item["id"] for item in findings] == ["monitoring-required-provider-missing"]
    assert report["providers"] == ["prometheus"]


@pytest.mark.parametrize(
    ("change", "monitor"),
    [
        (_change(), LATENCY),
        (_change("latency"), {**LATENCY, "service": "payroll"}),
        (_change("latency"), {**LATENCY, "environment": "staging"}),
        (_change("latency"), {**LATENCY, "environment": None}),
        (_change("latency"), {"id": "latency", "provider": "grafana"}),
        ({**_change("latency"), "service": ""}, LATENCY),
        ({**_change("latency"), "environment": None}, LATENCY),
        ({**_change("latency"), "environment": "UNKNOWN"}, LATENCY),
    ],
)
def test_unverifiable_binding_never_contributes_to_minimum_or_provider(change, monitor):
    findings, report = _check(change, monitor)
    assert report["enabled_monitor_count"] == 0
    assert report["providers"] == []
    assert report["status"] == "fail"
    assert {rule["id"]: rule["score"] for rule in findings} == {
        "monitoring-scope-unknown": 0,
        "monitoring-insufficient-coverage": 25,
        "monitoring-required-provider-missing": 25,
    }
    assert "payroll" not in str(findings)


def test_explicit_inventory_without_references_is_not_verified_even_without_a_minimum():
    findings, report = validate_monitoring_evidence(_change(), {"monitors": [LATENCY]})
    assert [rule["id"] for rule in findings] == ["monitoring-scope-unknown"]
    assert report["status"] == "fail"


def test_required_but_absent_inventory_is_unknown_and_preserves_v1_risk():
    findings, report = validate_monitoring_evidence(_change(), policy=load_policy_pack("travel"))
    assert [rule["id"] for rule in findings] == [
        "monitoring-scope-unknown",
        "monitoring-insufficient-coverage",
    ]
    assert sum(rule["score"] for rule in findings) == 25
    assert report["status"] == "fail"


def test_duplicate_references_never_inflate_coverage_or_repeat_missing_findings():
    findings, report = _check(_change("missing", "missing", "latency", "latency"), LATENCY)
    assert report["enabled_monitor_count"] == 1
    assert [rule["id"] for rule in findings] == [
        "monitoring-reference-not-found",
        "monitoring-scope-unknown",
    ]


@pytest.mark.parametrize(
    "other",
    [LATENCY, {**LATENCY, "enabled": False}, {**LATENCY, "provider": "prometheus"}],
)
def test_duplicate_inventory_ids_are_ambiguous_in_either_order(other):
    for pair in ((LATENCY, other), (other, LATENCY)):
        with pytest.raises(ValueError, match="unique"):
            _check(_change("latency"), *pair)


@pytest.mark.parametrize("bad_id", ["", "  ", "latency ", None])
def test_malformed_ids_cannot_establish_identity(bad_id):
    with pytest.raises(ValueError):
        _check(_change(bad_id), LATENCY)
    with pytest.raises(ValueError):
        _check(_change("latency"), {**LATENCY, "id": bad_id})


@pytest.mark.parametrize("bad", [{"enabled": 1}, {"enabled": "true"}, {"provider": None}])
def test_invalid_inventory_attributes_are_rejected(bad):
    with pytest.raises(ValueError):
        _check(_change("latency"), {**LATENCY, **bad})
