"""Read the self-contained, security-relevant subset of SARIF 2.1.0 offline."""

from __future__ import annotations

import re
from typing import Any, NamedTuple

_INVALID = "Incomplete or invalid SARIF evidence."
_NAMES = {
    "codeql": ("codeql", "codeql command-line toolchain"),
    "trivy": ("trivy",),
    "gitleaks": ("gitleaks",),
}
_RANKS = ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")
_LEVELS = {"none": 0, "note": 1, "warning": 2, "error": 3}


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict) or any(
        k in value for k in ("error", "errors", "Error", "Errors")
    ):
        raise ValueError(_INVALID)
    return value


def _array(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(_INVALID)
    return value


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(_INVALID)
    return value


def _level(record: dict[str, Any]) -> int:
    level = _text(record.get("level", "none"))
    if level not in _LEVELS:
        raise ValueError(_INVALID)
    return _LEVELS[level]


def _check_invocations(run: dict[str, Any]) -> None:
    for item in _array(run.get("invocations", [])):
        invocation = _object(item)
        exit_code = invocation.get("exitCode", 0)
        if (
            invocation.get("executionSuccessful") is not True
            or type(exit_code) is not int
            or exit_code != 0
            or "exitSignal" in invocation
            or "exitSignalName" in invocation
            or "exitSignalNumber" in invocation
            or "processStartFailureMessage" in invocation
        ):
            raise ValueError(_INVALID)
        for key in ("toolExecutionNotifications", "toolConfigurationNotifications"):
            for notification in _array(invocation.get(key, [])):
                if _level(_object(notification)) == _LEVELS["error"] or "exception" in notification:
                    raise ValueError(_INVALID)


def _score(record: dict[str, Any], tool: str) -> int | None:
    """Prefer explicit security metadata over generic SARIF diagnostic levels."""
    props = _object(record.get("properties", {}))
    rank = None
    if "security-severity" in props:
        value = _text(props["security-severity"])
        if not re.fullmatch(r"(?:[0-9](?:\.[0-9])?|10(?:\.0)?)", value):
            raise ValueError(_INVALID)
        score = float(value)
        rank = sum(score >= floor for floor in (0.1, 4.0, 7.0, 9.0))
    # Trivy supplies both a vendor severity tag and a possibly different CVSS score.
    if tool == "trivy":
        for tag in _array(props.get("tags", [])):
            if not isinstance(tag, str):
                raise ValueError(_INVALID)
            if tag in _RANKS:
                rank = max(rank or 0, _RANKS.index(tag))
    return rank


class _RuleTable(NamedTuple):
    name: str
    ids: list[str]
    metadata: dict[str, tuple[int | None, int]]


def _rules(component: dict[str, Any], tool: str) -> _RuleTable:
    # Resolve metadata once per rule, even for reports with many repeated findings.
    ids: list[str] = []
    rules: dict[str, tuple[int | None, int]] = {}
    for entry in _array(component.get("rules", [])):
        rule = _object(entry)
        rule_id = _text(rule.get("id"))
        if rule_id in rules:
            raise ValueError(_INVALID)
        ids.append(rule_id)
        rules[rule_id] = _score(rule, tool), _level(_object(rule.get("defaultConfiguration", {})))
    return _RuleTable(_text(component.get("name")), ids, rules)


def _resolve(
    result: dict[str, Any],
    driver: _RuleTable,
    extensions: list[_RuleTable],
    components: dict[str, _RuleTable],
) -> tuple[int | None, int]:
    # CodeQL Action groups rules by pack. Indexes are local to each extension.
    reference = _object(result.get("rule", {}))
    table = driver
    if "toolComponent" in reference:
        component = _object(reference["toolComponent"])
        if "index" in component:
            index = component["index"]
            if type(index) is not int or not 0 <= index < len(extensions):
                raise ValueError(_INVALID)
            table = extensions[index]
            if component.get("name", table.name) != table.name:
                raise ValueError(_INVALID)
        else:
            name = _text(component.get("name"))
            if name not in components:
                raise ValueError(_INVALID)
            table = components[name]

    if "ruleIndex" in result or "index" in reference:
        index = result.get("ruleIndex", reference.get("index"))
        if type(index) is not int or not 0 <= index < len(table.ids):
            raise ValueError(_INVALID)
        if type(reference.get("index", index)) is not int or reference.get("index", index) != index:
            raise ValueError(_INVALID)
        rule_id = table.ids[index]
    else:
        rule_id = _text(result.get("ruleId", reference.get("id")))
    if result.get("ruleId", rule_id) != rule_id or reference.get("id", rule_id) != rule_id:
        raise ValueError(_INVALID)
    if (table.metadata or extensions) and rule_id not in table.metadata:
        raise ValueError(_INVALID)
    return table.metadata.get(rule_id, (None, 0))


def _read_run(run: dict[str, Any], source: str) -> list[str]:
    producer = _object(run.get("tool"))
    driver = _object(producer.get("driver"))
    tool = _text(driver.get("name")).lower()
    if source != "sarif" and tool not in _NAMES[source]:
        raise ValueError(_INVALID)
    if "externalPropertyFileReferences" in run:
        raise ValueError(_INVALID)
    _check_invocations(run)
    primary = _rules(driver, tool)
    extensions = [_rules(_object(item), tool) for item in _array(producer.get("extensions", []))]
    components = {table.name: table for table in [primary, *extensions]}
    if len(components) != len(extensions) + 1:
        raise ValueError(_INVALID)

    findings = []
    for item in _array(run.get("results")):
        result = _object(item)
        message = _object(result.get("message"))
        _text(message.get("text", message.get("id")))
        if result.get("kind", "fail") != "fail":
            raise ValueError(_INVALID)
        score, level = _resolve(result, primary, extensions, components)
        result_score = _score(result, tool)
        rank = max(level, _level(result))
        if score is not None or result_score is not None:
            rank = max(score or 0, result_score or 0)
        findings.append("CRITICAL" if tool == "gitleaks" else _RANKS[rank])
    return findings


def parse_sarif(data: object, source: str) -> list[str]:
    """Extract severities from bounded JSON. Reject the whole report on a bad run.

    Callers must independently establish producer success. Empty results are distinct
    from omitted results. Suppression metadata cannot waive a finding here.
    """
    report = _object(data)
    runs = _array(report.get("runs"))
    if (
        source not in ("sarif", "codeql", "trivy", "gitleaks")
        or report.get("version") != "2.1.0"
        or "inlineExternalProperties" in report
        or not runs
    ):
        raise ValueError(_INVALID)
    findings = []
    for run in runs:
        findings.extend(_read_run(_object(run), source))
    return findings
