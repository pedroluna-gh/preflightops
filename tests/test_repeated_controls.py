"""Repeated legacy findings retain one observation per occurrence."""

from copy import deepcopy

import pytest

from preflightops.assessment import (
    AssessmentContext,
    AssessmentContractError,
    ControlObservation,
    adapt_legacy_assessment,
    serialize_assessment_v1,
    validate_assessment_v1,
)
from preflightops.policy import load_policy_pack
from preflightops.risk_engine import assess_risk
from preflightops.sample_data import LOW_RISK_CHANGE, LOW_RISK_SERVICES

NOW = "2026-12-13T00:00:00Z"
CONTEXT = AssessmentContext("tester", "human", "run", 1, "sample", None, "a" * 40, "offline")


def _adapt(result, **kwargs):
    return adapt_legacy_assessment(
        result,
        change_id="synthetic",
        timestamp=NOW,
        context=CONTEXT,
        input_digests={"example": "b" * 64},
        **kwargs,
    )


def test_two_missing_monitor_references_preserve_evidence_and_abstain():
    change = deepcopy(LOW_RISK_CHANGE)
    change["change"]["monitoring_plan"]["monitor_ids"] = ["latency", "errors"]
    result = assess_risk(
        LOW_RISK_SERVICES,
        change,
        policy=load_policy_pack("travel"),
        monitor_inventory={"monitors": []},
    )
    original = deepcopy(result)
    contract = _adapt(result)
    validate_assessment_v1(contract)
    assert result == original
    failures = [c for c in contract["controls"] if c["summary"].startswith("Referenced monitor")]
    assert len(failures) == 2
    assert {c["status"] for c in failures} == {"FAIL"}
    assert len({c["execution_id"] for c in failures}) == 2
    assert len({c["evidence_ids"][0] for c in failures}) == 2
    for control in failures:
        assert "latency" not in control["control_id"]
        assert "errors" not in control["control_id"]
    assert contract["scores"]["risk"]["value"] == result["risk_score"]
    assert contract["verdict"] == "INDETERMINATE"
    assert contract["recommendation"]["action"] == "DO_NOT_PROCEED"
    assert any(
        c["control_id"] == "legacy:rule:monitoring-scope-unknown" and c["status"] == "UNKNOWN"
        for c in contract["controls"]
    )
    result["triggered_rules"].reverse()
    result["monitor_validation"]["referenced_monitor_ids"].reverse()
    assert serialize_assessment_v1(_adapt(result)) == serialize_assessment_v1(contract)


def test_identical_and_distinct_occurrences_are_private_stable_and_waiver_bound():
    repeated = {
        "id": "custom",
        "description": "Check token=do-not-export",
        "raw_payload": "private-payload",
        "score": 10,
    }
    result = {
        "risk_score": 40,
        "risk_level": "MEDIUM",
        "triggered_rules": [repeated, repeated, {**repeated, "score": 20}, {"id": "single"}],
        "missing_controls": ["backup", "backup", "owner"],
        "verified_waivers": [
            {
                "id": "example",
                "digest": "c" * 64,
                "rules": ["custom"],
                "expires_at": "2026-12-14T00:00:00Z",
            }
        ],
    }
    contract = _adapt(result)
    ids = {control["control_id"] for control in contract["controls"]}
    assert len(ids) == len(contract["evidence"]) == len(contract["blockers"]) == 7
    assert {"legacy:rule:single", "legacy:missing:owner"} <= ids
    assert all(control["status"] == "FAIL" for control in contract["controls"])
    waived = contract["waivers"][0]["control_ids"]
    assert len(waived) == 3
    assert sum(c["risk_points"] for c in contract["controls"] if c["control_id"] in waived) == 40
    serialized = serialize_assessment_v1(contract)
    assert b"do-not-export" not in serialized and b"private-payload" not in serialized
    result["triggered_rules"].reverse()
    result["missing_controls"].reverse()
    assert serialize_assessment_v1(_adapt(result)) == serialized


@pytest.mark.parametrize("name", ["custom ", "a" * 300])
def test_normalized_id_collisions_do_not_broaden_a_waiver(name):
    other = name.strip() if name.endswith(" ") else name + "b"
    result = {
        "risk_score": 90,
        "risk_level": "CRITICAL",
        "triggered_rules": [
            {"id": name, "description": "Covered"},
            {"id": other, "description": "Separate"},
        ],
        "verified_waivers": [
            {
                "id": "waiver",
                "digest": "d" * 64,
                "rules": [name],
                "expires_at": "2026-12-14T00:00:00Z",
            }
        ],
    }
    contract = _adapt(result)
    ids = {c["summary"]: c["control_id"] for c in contract["controls"]}
    assert ids["Covered"] != ids["Separate"]
    assert contract["waivers"][0]["control_ids"] == [ids["Covered"]]
    assert contract["verdict"] == "BLOCK"


@pytest.mark.parametrize("risk,level", [(0, "LOW"), (100, "CRITICAL")])
def test_unknown_scope_overrides_score_and_never_approves(risk, level):
    contract = _adapt(
        {
            "risk_score": risk,
            "risk_level": level,
            "triggered_rules": [{"id": "monitoring-scope-unknown"}] * 2,
        }
    )
    assert contract["verdict"] == "INDETERMINATE"
    assert contract["passed_controls"] == []
    assert contract["scores"]["confidence"]["value"] == 0
    assert contract["recommendation"]["action"] == "DO_NOT_PROCEED"


def test_duplicate_native_controls_still_fail_closed():
    native = ControlObservation("provider", "UNKNOWN", "Pending", "external", NOW, None)
    with pytest.raises(AssessmentContractError, match="unique control_ids"):
        _adapt(
            {"risk_score": 0, "risk_level": "LOW", "missing_controls": ["owner", "owner"]},
            additional_controls=[native, native],
        )


def test_unknown_monitor_scope_overrides_a_low_risk_summary_without_inflating_risk():
    legacy = assess_risk(LOW_RISK_SERVICES, LOW_RISK_CHANGE, policy=load_policy_pack("travel"))
    assert (legacy["risk_level"], legacy["risk_score"]) == ("LOW", 25)
    assert legacy["recommendation"].startswith("Do not proceed")
    technical = legacy["decision_record"]["technical_recommendation"]
    assert technical["recommendation"] == legacy["recommendation"]
    contract = _adapt({**legacy, "recommendation": "Proceed with normal deployment process."})
    assert contract["recommendation"]["action"] == "DO_NOT_PROCEED"
    assert contract["recommendation"]["summary"] == legacy["recommendation"]
