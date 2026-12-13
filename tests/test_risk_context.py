"""Exposure belongs in risk. Evidence determines the status of each executed control."""

import json
from copy import deepcopy

import pytest

from preflightops.assessment import (
    AssessmentContext,
    AssessmentContractError,
    ControlObservation,
    adapt_legacy_assessment,
    serialize_assessment_v1,
)
from preflightops.auditable_report import (
    build_auditable_report_v1,
    render_assessment_markdown_v1,
    render_pr_summary_v1,
    render_ticket_summary_v1,
)
from preflightops.governance_failure import evaluate_failure_modes
from preflightops.report import (
    generate_github_comment,
    generate_html_report,
    generate_json_report,
    generate_markdown_report,
)
from preflightops.risk_engine import assess_risk
from preflightops.sample_data import HIGH_RISK_CHANGE, HIGH_RISK_SERVICES
from scripts.pilot_observation import first_signal

NOW = "2026-12-13T00:00:00Z"
CONTEXT = AssessmentContext("tester", "human", "run", 1, "sample", None, "a" * 40, "offline")


def _checkout(change_type="deployment"):
    doc = deepcopy(HIGH_RISK_CHANGE)
    change = doc["change"]
    change["change_type"] = change_type
    change["validation_plan"] = ["Confirm a synthetic checkout and a 5xx rate below 1%."]
    change["monitoring_plan"].update(
        alerts=["checkout-5xx"], validation_window="30 minutes", success_criteria=["5xx below 1%"]
    )
    return assess_risk(HIGH_RISK_SERVICES, doc)


def _adapt(result, **kwargs):
    return adapt_legacy_assessment(
        result,
        change_id="synthetic",
        timestamp=NOW,
        context=CONTEXT,
        input_digests={"example": "b" * 64},
        **kwargs,
    )


def test_checkout_remediation_preserves_exposure_and_releases_the_alert():
    original = _adapt(assess_risk(HIGH_RISK_SERVICES, HIGH_RISK_CHANGE))
    assert first_signal(original) == ("flagged", "REVIEW")
    assert "senior review" in original["recommendation"]["summary"]
    result = _checkout()
    prior = deepcopy(result)
    contract = _adapt(result)
    assert contract["scores"]["risk"] == {"level": "MEDIUM", "value": 45}
    assert first_signal(contract) == ("clear", "PROCEED_WITH_CAUTION")
    assert contract["passed_controls"] == ["legacy:monitoring-evidence"]
    assert not contract["blockers"]
    assert contract["recommendation"]["grants_approval"] is False
    summary = contract["recommendation"]["summary"]
    assert "service owner review" in summary
    assert "No corrections identified" in summary
    report = build_auditable_report_v1(contract)
    assert report["controls"]["counts"] == {"PASS": 1, "FAIL": 0, "UNKNOWN": 0, "ERROR": 0}
    assert report["next_actions"]["items"][0]["code"] == "REQUEST_AUTHORIZED_HUMAN_REVIEW"
    for render in (render_assessment_markdown_v1, render_pr_summary_v1, render_ticket_summary_v1):
        text = render(report)
        assert "technical evidence coverage" in text
        assert "legacy adapter caps it at 80/100" in text
        assert "production-change (+20)" in text and "critical-service (+25)" in text
        assert "service owner review" in text
    for render in (generate_markdown_report, generate_github_comment, generate_html_report):
        text = render(result)
        assert "Inherent risk factors" in text
        assert "Review Service Controls" not in text
    assert json.loads(generate_json_report(result))["triggered_rules"] == prior["triggered_rules"]
    assert result == prior
    result["triggered_rules"].reverse()
    assert serialize_assessment_v1(_adapt(result)) == serialize_assessment_v1(contract)


@pytest.mark.parametrize("kind", ["database", "security", "network", "infrastructure"])
def test_change_type_alone_does_not_fail_a_control_but_high_risk_requires_review(kind):
    result = _checkout(kind)
    contract = _adapt(result)
    assert contract["scores"]["risk"]["level"] == "HIGH"
    assert contract["blockers"] == []
    assert first_signal(contract) == ("flagged", "REVIEW")
    assert f"{kind}-change" in contract["recommendation"]["summary"]
    assert "senior review" in contract["recommendation"]["summary"]


def test_critical_policy_threshold_blocks_without_claiming_failed_controls():
    result = _checkout()
    result["triggered_rules"][0]["score"] = 60
    result.update(risk_score=85, risk_level="CRITICAL")
    contract = _adapt(result)
    assert contract["blockers"] == []
    assert first_signal(contract) == ("flagged", "BLOCK")
    assert "production-change (+60)" in contract["recommendation"]["summary"]
    assert "blocked" in contract["recommendation"]["summary"]


def test_exposure_alone_never_manufactures_a_pass():
    result = _checkout()
    del result["monitor_validation"]
    contract = _adapt(result)
    assert contract["passed_controls"] == []
    assert contract["scores"]["confidence"]["value"] == 0
    assert first_signal(contract) == ("unknown", "DO_NOT_PROCEED")


@pytest.mark.parametrize(
    "update,expected",
    [
        ({"status": "ERROR"}, "ERROR"),
        ({"status": "UNKNOWN"}, "UNKNOWN"),
        ({"source": "custom"}, "FAIL"),
        ({"id": "production-change-copy"}, "FAIL"),
        ({"status": "FAIL"}, "FAIL"),
    ],
)
def test_explicit_status_or_unrecognized_rule_cannot_be_hidden_as_exposure(update, expected):
    result = _checkout()
    result["triggered_rules"][0].update(update)
    contract = _adapt(result)
    assert expected in {item["status"] for item in contract["controls"]}
    assert first_signal(contract)[0] == ("flagged" if expected == "FAIL" else "unknown")


@pytest.mark.parametrize("mode,status", [("open", "UNKNOWN"), ("closed", "ERROR")])
def test_policy_disposition_is_bound_and_cannot_be_rewritten_as_ordinary_review(mode, status):
    result = _checkout()
    modes = {
        "evidence_unavailable": mode,
        "signature": "closed",
        "context_conflict": "closed",
        "policy_validation": "closed",
    }
    result["policy_pack"]["failure_modes"] = modes
    result["decision_record"]["failure_handling"] = evaluate_failure_modes(modes, [])
    assert first_signal(_adapt(result)) == ("clear", "PROCEED_WITH_CAUTION")
    handling = evaluate_failure_modes(modes, ["evidence_unavailable"])
    result["decision_record"]["failure_handling"] = handling
    contract = _adapt(result)
    assert first_signal(contract) == ("unknown", "DO_NOT_PROCEED")
    assert contract["scores"]["risk"]["value"] == 45
    assert any(
        c["control_id"] == "legacy:policy-disposition" and c["status"] == status
        for c in contract["controls"]
    )
    handling["blocking"] = not handling["blocking"]
    with pytest.raises(AssessmentContractError, match="failure_handling"):
        _adapt(result)


def test_provider_pass_without_evidence_overrides_context_summary():
    unproven = ControlObservation("provider", "PASS", "Available", "provider", NOW, None)
    contract = _adapt(_checkout(), additional_controls=[unproven])
    assert first_signal(contract) == ("unknown", "DO_NOT_PROCEED")
    assert contract["recommendation"]["summary"].startswith("Do not proceed")
