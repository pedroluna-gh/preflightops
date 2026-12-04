"""Schema conformance examples only. Every test uses fabricated observations."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "pilot-observation-v1.schema.json"


@pytest.fixture(scope="module")
def validator():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.fixture
def observation():
    return {
        "schema_version": "pilot-observation-v1",
        "consent_basis": "synthetic_fixture",
        "source": "shadow",
        "partition": "calibration",
        "tier": "tier-1",
        "technology": "application",
        "change_type": "deployment",
        "pre_cab_minutes": 12,
        "rework_count": 1,
        "evidence_completeness_pct": 75,
        "manual_fields_avoided": 2,
        "reviewer_rating": 4,
        "signal": "flagged",
        "human_label": "needs_review",
        "override": False,
        "outcome": None,
    }


def test_synthetic_observation_and_explicit_missing_measurements(validator, observation):
    validator.validate(observation)
    validator.validate(
        {
            **observation,
            "partition": "holdout",
            "pre_cab_minutes": None,
            "rework_count": None,
            "evidence_completeness_pct": None,
            "manual_fields_avoided": None,
            "reviewer_rating": None,
            "signal": "unknown",
            "human_label": "unknown",
            "override": None,
        }
    )


def test_baseline_has_no_advisory_signal_or_counterfactual_savings(validator, observation):
    baseline = {
        **observation,
        "source": "baseline",
        "partition": None,
        "signal": None,
        "override": None,
        "manual_fields_avoided": None,
    }
    validator.validate(baseline)
    for field, value in (
        ("signal", "clear"),
        ("override", False),
        ("partition", "calibration"),
        ("manual_fields_avoided", 0),
    ):
        assert not validator.is_valid({**baseline, field: value}), field


def test_every_field_must_be_explicit_even_when_unknown(validator, observation):
    for field in observation:
        incomplete = {key: value for key, value in observation.items() if key != field}
        assert not validator.is_valid(incomplete), field


@pytest.mark.parametrize(
    ("failed", "rollback", "incident", "expected"),
    [
        (False, False, False, True),
        (True, False, False, True),
        (True, True, True, True),
        (False, True, False, False),
        (False, False, True, False),
    ],
)
def test_actual_outcomes_are_separate_from_advisory_signal(
    validator, observation, failed, rollback, incident, expected
):
    outcome = {
        "change_failed": failed,
        "unplanned_rollback": rollback,
        "change_incident": incident,
    }
    assert validator.is_valid({**observation, "signal": "clear", "outcome": outcome}) is expected


@pytest.mark.parametrize(
    "invalid",
    [
        {"schema_version": "pilot-observation-v2"},
        {"consent_basis": "pending"},
        {"source": "blocking"},
        {"partition": None},
        {"tier": "customer-tier"},
        {"technology": "operator@example.invalid"},
        {"change_type": "ticket-123"},
        {"signal": None},
        {"signal": "approved"},
        {"signal": "unknown", "override": False},
        {"human_label": "automatic_approval"},
        {"pre_cab_minutes": -1},
        {"pre_cab_minutes": 525601},
        {"rework_count": 101},
        {"evidence_completeness_pct": 101},
        {"manual_fields_avoided": True},
        {"manual_fields_avoided": 1001},
        {"reviewer_rating": 1.5},
        {"reviewer_rating": 0},
        {"reviewer_rating": 6},
        {"outcome": "no_incident_yet"},
        {"outcome": {"change_failed": False}},
        {"outcome": {"change_failed": None, "unplanned_rollback": False, "change_incident": False}},
        {"notes": "synthetic free text"},
        {"change_id": "synthetic-reference"},
        {"reviewer": {"email": "operator@example.invalid"}},
        {
            "outcome": {
                "change_failed": True,
                "unplanned_rollback": False,
                "change_incident": True,
                "incident_url": "https://example.invalid/incident/1",
            }
        },
    ],
)
def test_schema_rejects_privacy_leaks_conflicting_states_and_invalid_measures(
    validator, observation, invalid
):
    assert not validator.is_valid({**observation, **invalid})


def test_human_reference_override_and_observed_outcome_are_independent(validator, observation):
    validator.validate(
        {
            **observation,
            "consent_basis": "obtained_before_collection",
            "signal": "flagged",
            "human_label": "ready",
            "override": True,
            "outcome": {
                "change_failed": False,
                "unplanned_rollback": False,
                "change_incident": False,
            },
        }
    )
