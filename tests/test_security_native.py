"""Synthetic, redacted examples for the supported native JSON profiles."""

from __future__ import annotations

import pytest

from preflightops.security_native import parse_native


def _alert(number: int, state: str = "open") -> dict[str, object]:
    return {
        "number": number,
        "state": state,
        "security_vulnerability": {"severity": "medium"},
        "security_advisory": {"severity": "high"},
    }


def _report(**fields: object) -> dict[str, object]:
    return {"SchemaVersion": 2, "Results": [{"Target": "fixture", **fields}]}


def test_dependabot_preserves_only_open_alerts_with_conservative_severity() -> None:
    alerts = [
        _alert(1),
        _alert(2, "dismissed"),
        _alert(3, "fixed"),
        _alert(4, "auto_dismissed"),
        {**_alert(5), "security_vulnerability": {"severity": "critical"}},
        {"number": 6, "state": "open", "security_advisory": {"severity": "low"}},
    ]
    assert parse_native(alerts, "dependabot") == ["HIGH", "CRITICAL", "LOW"]


def test_gitleaks_findings_have_no_native_severity_or_exported_content() -> None:
    reports = [
        {"RuleID": "sample", "File": "example", "Match": "[REDACTED]", "Secret": "[REDACTED]"},
        {"RuleID": "sample", "File": "fixture"},
    ]
    assert parse_native(reports, "gitleaks") == ["CRITICAL", "CRITICAL"]


@pytest.mark.parametrize("source", ["dependabot", "gitleaks"])
def test_successful_native_empty_array(source: str) -> None:
    assert parse_native([], source) == []


def test_trivy_multiple_targets_and_non_pass_statuses() -> None:
    report = {
        "SchemaVersion": 2,
        "ArtifactType": "container_image",
        "Results": [
            {
                "Target": "fixture",
                "Vulnerabilities": [
                    {"VulnerabilityID": "item", "Severity": "MEDIUM", "Status": "fixed"},
                    {"VulnerabilityID": "other", "Severity": "UNKNOWN"},
                ],
                "Secrets": [
                    {"RuleID": "sample", "Severity": "LOW"},
                    {"RuleID": "sample", "Severity": "CRITICAL"},
                ],
                "Licenses": [{"Name": "example", "Severity": "LOW"}],
            },
            {
                "Target": "config",
                "MisconfSummary": {"Successes": 1, "Failures": 1},
                "Misconfigurations": [
                    {"ID": "one", "Status": "PASS"},
                    {"ID": "two", "Status": "FAIL", "Severity": "HIGH"},
                    {"ID": "three", "Status": "EXCEPTION"},
                ],
            },
        ],
    }
    assert parse_native(report, "trivy") == [
        "MEDIUM",
        "UNKNOWN",
        "HIGH",
        "CRITICAL",
        "LOW",
        "HIGH",
        "UNKNOWN",
    ]


def test_trivy_clean_target() -> None:
    assert parse_native(_report(Class="os-pkgs", Type="alpine"), "trivy") == []


@pytest.mark.parametrize(
    ("source", "report"),
    [
        ("unknown", []),
        ("dependabot", {"message": "failed"}),
        ("dependabot", [[_alert(1)]]),
        ("dependabot", [_alert(1), _alert(1, "fixed")]),
        ("dependabot", [{**_alert(1), "number": True}]),
        ("dependabot", [_alert(1, "unexpected")]),
        ("dependabot", [{"number": 1, "state": "open"}]),
        ("dependabot", [{**_alert(1), "security_vulnerability": {"severity": []}}]),
        ("dependabot", [{**_alert(1), "security_advisory": {"severity": "UNKNOWN"}}]),
        ("dependabot", [{**_alert(1), "security_advisory": None}]),
        ("gitleaks", None),
        ("gitleaks", [_alert(1)]),
        ("gitleaks", [{"RuleID": "sample", "File": "   "}]),
        ("gitleaks", [{"RuleID": "sample", "File": "fixture", "error": "failed"}]),
        ("trivy", {"SchemaVersion": 2, "Results": []}),
        ("trivy", {"SchemaVersion": 2}),
        ("trivy", {**_report(), "SchemaVersion": 2.0}),
        ("trivy", {**_report(), "SchemaVersion": 3}),
        ("trivy", {**_report(), "Errors": ["failure"]}),
        ("trivy", _report(Target=None)),
        ("trivy", _report(vulnerabilities=[])),
        ("trivy", _report(Secrets=None)),
        ("trivy", _report(Secrets=[{"RuleID": "sample"}])),
        ("trivy", _report(Vulnerabilities=[{"Severity": "CRITICAL"}])),
        ("trivy", _report(Vulnerabilities=[{"VulnerabilityID": "test", "Severity": "other"}])),
        ("trivy", _report(Misconfigurations=[{"ID": "sample", "Status": "ERROR"}])),
        ("trivy", _report(MisconfSummary={"Failures": 1})),
        ("trivy", _report(MisconfSummary={"Failures": False})),
        ("trivy", _report(MisconfSummary={"Failures": 0, "Exceptions": 1})),
        ("trivy", _report(MisconfSummary={"Failures": 0, "Exceptions": False})),
        ("trivy", _report(ExperimentalModifiedFindings=[{}])),
    ],
)
def test_incomplete_or_wrong_profile_is_never_a_clean_result(source: str, report: object) -> None:
    with pytest.raises(ValueError, match=r"^Invalid or incomplete security report\.$"):
        parse_native(report, source)
