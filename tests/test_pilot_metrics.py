"""Only fabricated cohorts in disposable private registers, including simulated consent."""

import json
import socket
import tempfile
import uuid
from pathlib import Path

import pytest

from scripts import pilot_observation as pilot

ENTRY = {
    "consent_basis": "synthetic_fixture",
    "source": "shadow",
    "partition": "calibration",
    "tier": "tier-1",
    "technology": "application",
    "change_type": "deployment",
}


@pytest.fixture
def database():
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory).resolve() / "observations.sqlite"


def add(database, count, signal="clear", label="ready", phase="open", outcome=None, **fields):
    """Build repeated synthetic rows for aggregate tests without simulating real deployments."""
    row = {
        **ENTRY,
        "schema_version": "pilot-observation-v1",
        "signal": signal,
        "human_label": "unknown",
        "override": None,
        "reviewer_rating": None,
        "outcome": None,
        **dict.fromkeys(pilot.METRICS),
        **fields,
    }
    admission = json.dumps(row)
    deployed = "2026-01-01T00:00:00+00:00" if phase in {"complete", "deploy", "lost"} else None
    keys = [uuid.uuid4().hex for _ in range(count)]
    with pilot.transaction(database, create=True) as db:
        db.executemany(
            "INSERT INTO cases(key, admission, human_label, phase, deployed_at, outcome) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            [
                (k, admission, label, phase, deployed, json.dumps(outcome) if outcome else None)
                for k in keys
            ],
        )
    return keys


def summary(database, **kwargs):
    return pilot.metrics(database, synthetic_only=True, cohort="calibration", **kwargs)


def test_noise_example_offline_privacy_and_no_default_cost(database, capsys, monkeypatch):
    def no_network(*args):
        raise AssertionError("Unexpected network access")

    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    keys = add(database, 60, "flagged", "needs_review")
    add(database, 120, "flagged", "ready")
    add(database, 820, "clear", "ready")
    before = database.read_bytes()
    assert summary(database)["accuracy"]["estimated_false_alert_minutes"] is None
    cmd = ["--db", str(database), "metrics", "--cohort", "calibration", "--synthetic-only"]
    assert pilot.main([*cmd, "--minutes-per-false-alert", "10"]) == 0
    output = capsys.readouterr().out
    assert str(database) not in output and all(key not in output for key in keys)
    assert all(token not in output for token in ("tier-1", "application", "2026-", "action"))
    assert database.read_bytes() == before
    report = json.loads(output)
    assert report["recorded"] == 1000 and report["consent_basis"] == "synthetic_fixture"
    accuracy = report["accuracy"]
    assert accuracy["ppv"]["percent"] == pytest.approx(100 / 3)
    assert accuracy["false_alerts_per_100_conclusive"]["percent"] == 12
    assert accuracy["fpr"]["wilson_upper_95_percent"] == pytest.approx(14.66, abs=0.01)
    assert accuracy["fnr"]["wilson_upper_95_percent"] == pytest.approx(4.32, abs=0.01)
    assert accuracy["estimated_false_alert_minutes"] == 1200


def test_phases_and_outcomes_use_distinct_denominators(database):
    flags = dict(change_failed=True, unplanned_rollback=True, change_incident=True)
    add(database, 5, phase="complete", outcome=flags)
    add(database, 5, phase="complete", outcome=dict.fromkeys(flags, False))
    for phase in ("deploy", "lost", "not-deployed", "open"):
        add(database, 5, phase=phase)
    result = summary(database)["followup"]
    assert result["deployment_unconfirmed"] == result["not_deployed"] == 5
    assert result["pending"] == result["lost"] == 5
    assert result["complete"] == 10 and result["deployed"] == 20
    assert result["coverage"]["percent"] == 50
    for key in flags:
        assert result["outcomes"][key] == {"numerator": 5, "denominator": 10, "percent": 50}


def test_pending_labels_and_holdout_are_separate_from_other_cohorts(database, capsys):
    add(database, 5)
    add(database, 5, source="baseline", partition=None, signal=None)
    add(database, 5, partition="holdout")
    add(database, 1, label=None, partition="holdout")
    add(database, 6, consent_basis="obtained_before_collection")
    assert summary(database)["recorded"] == 5
    assert pilot.metrics(database, cohort="calibration")["recorded"] == 6
    baseline = pilot.metrics(database, cohort="baseline", synthetic_only=True)
    assert baseline["recorded"] == 5 and "accuracy" not in baseline
    args = ["--db", str(database), "metrics", "--cohort", "holdout", "--synthetic-only"]
    assert pilot.main(args) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "pending labels" in captured.err


def test_unknown_is_not_a_negative_and_no_denominator_is_null(database):
    add(database, 5, "unknown")
    add(database, 5, "clear", "unknown")
    report = summary(database, minutes_per_false_alert=10)
    accuracy = report["accuracy"]
    assert accuracy["unknown_signal"]["percent"] == accuracy["unknown_label"]["percent"] == 50
    assert accuracy["conclusive_pairs"]["numerator"] == 0
    for name in ("ppv", "fpr", "fnr", "false_alerts_per_100_conclusive"):
        assert accuracy[name]["percent"] is None
    assert accuracy["estimated_false_alert_minutes"] is None
    assert report["followup"]["coverage"]["percent"] is None


def test_protect_small_cells_complements_and_withdrawals(database):
    keys = add(database, 5, pre_cab_minutes=30)
    add(database, 1, "flagged", phase="lost")
    report = summary(database, minutes_per_false_alert=10)
    assert report["accuracy"] == report["followup"] == {"suppressed": True}
    assert report["measurements"]["pre_cab_minutes"] == {"suppressed": True}
    for key in keys[:2]:
        pilot.withdraw_observation(database, key)
    assert summary(database) == {
        "cohort": "calibration",
        "consent_basis": "synthetic_fixture",
        "minimum_cell": 5,
        "suppressed": True,
    }


def test_protect_small_intersections_of_outcome_flags(database):
    flags = dict(change_failed=True, unplanned_rollback=True, change_incident=True)
    add(database, 5, phase="complete", outcome=flags)
    add(database, 1, phase="complete", outcome=dict(flags, change_incident=False))
    assert summary(database)["followup"]["outcomes"] == {"suppressed": True}


def test_absent_is_distinct_from_measured_zero(database):
    add(database, 5, pre_cab_minutes=0, rework_count=0, evidence_completeness_pct=100)
    add(database, 5, pre_cab_minutes=30, manual_fields_avoided=0)
    fields = summary(database)["measurements"]
    assert fields["pre_cab_minutes"]["median"] == 15
    assert fields["pre_cab_minutes"]["p95"] == 30
    assert fields["rework_count"]["mean"] == fields["manual_fields_avoided"]["total"] == 0
    assert fields["evidence_completeness_pct"]["complete"]["percent"] == 100
    assert fields["evidence_completeness_pct"]["complete_of_recorded"]["percent"] == 50
    assert fields["reviewer_rating"]["measured"]["numerator"] == 0


def test_corrupt_state_and_invalid_assumptions_refuse_safely(database, capsys):
    add(database, 5, phase="complete")
    args = ["--db", str(database), "metrics", "--synthetic-only"]
    assert pilot.main([*args, "--cohort", "calibration"]) == 2
    assert pilot.main([*args, "--cohort", "baseline", "--minutes-per-false-alert", "5"]) == 2
    assert pilot.main([*args, "--cohort", "holdout", "--minutes-per-false-alert", "-1"]) == 2
    assert pilot.main(args) == 2
    result = capsys.readouterr()
    assert result.out == "" and str(database) not in result.err


def test_optional_ui_measurements_are_blank_by_default_and_preserve_blinding(database, monkeypatch):
    st = pytest.importorskip("streamlit")
    from test_app_pilot import button, open_pilot

    monkeypatch.setenv("PREFLIGHTOPS_PILOT_DB", str(database))
    get = st.get_option
    settings = {
        "server.address": "127.0.0.1",
        "server.enableCORS": True,
        "server.enableXsrfProtection": True,
    }
    monkeypatch.setattr(st, "get_option", lambda key: settings.get(key, get(key)))
    original = pilot.open_observation
    monkeypatch.setattr(
        pilot,
        "open_observation",
        lambda path, **kw: original(path, **{**kw, "consent_basis": "synthetic_fixture"}),
    )
    ui = open_pilot()
    ui.checkbox[0].check().run()
    ui.radio(key="pilot_input_mode").set_value("No assessment available").run()
    assert all(ui.number_input(key=f"pilot_{field}").value is None for field in pilot.METRICS)
    ui.number_input(key="pilot_pre_cab_minutes").set_value(32)
    ui.number_input(key="pilot_rework_count").set_value(0)
    ui.number_input(key="pilot_evidence_completeness_pct").set_value(90)
    button(ui, "Open private case").click().run()
    assert not ui.exception and not ui.metric
    assert ui.selectbox(key="pilot_reviewer_rating").value is None
    ui.selectbox[0].set_value("ready")
    ui.selectbox(key="pilot_reviewer_rating").set_value(5)
    ui.checkbox[0].check()
    button(ui, "Save case update").click().run()
    assert not ui.exception and not ui.metric and ui.success
    with pilot.transaction(database) as db:
        stored = db.execute("SELECT admission,reviewer_rating FROM cases").fetchone()
    row = json.loads(stored["admission"])
    assert [row[field] for field in pilot.METRICS] == [32, 0, 90, None]
    assert stored["reviewer_rating"] == 5
