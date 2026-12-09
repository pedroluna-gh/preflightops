"""Offline register tests. All observations, including simulated consent, are fabricated."""

import json
import os
import socket
import sqlite3
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from preflightops.assessment import (
    AssessmentContext,
    ControlObservation,
    InputDigest,
    PolicyIdentity,
    TrustKernel,
)
from scripts import pilot_observation as pilot

GOLDEN = pilot.ROOT / "tests/fixtures/assessment/assessment-v1.golden.json"
ENTRY = {
    "consent_basis": "synthetic_fixture",
    "source": "shadow",
    "partition": "holdout",
    "tier": "tier-1",
    "technology": "application",
    "change_type": "deployment",
}
START = datetime(2026, 1, 12, 14, 23, 45, 987654, tzinfo=UTC)
FLAGS = {"change_failed": True, "unplanned_rollback": True, "change_incident": False}


@pytest.fixture
def database():
    # The CI suite may set pytest's base temp inside the checkout.
    with tempfile.TemporaryDirectory() as private:
        yield Path(private).resolve() / "observations.sqlite"


def cli(database, *args):
    return pilot.main(["--db", str(database), *map(str, args)])


def rows(database, *, synthetic=True):
    target = database.with_name(uuid.uuid4().hex + ".jsonl")
    options = ["--synthetic-only"] if synthetic else []
    assert cli(database, "export", "--output", target, *options) == 0
    return [json.loads(line) for line in target.read_text("utf-8").splitlines()]


def open_args(**overrides):
    return dict(ENTRY, **overrides)


def test_cli_opens_once_and_seals_without_disclosing_signal(database, capsys, monkeypatch):
    def disallow_network(*_args, **_kwargs):
        raise AssertionError("unexpected network lookup")

    monkeypatch.setattr(socket, "getaddrinfo", disallow_network)
    key = uuid.uuid4().hex
    args = ["open", "--case", key, "--assessment", GOLDEN]
    for field, value in open_args().items():
        args.extend(["--" + field.replace("_", "-"), value])
    assert cli(database, *args) == 0
    assert capsys.readouterr().out.strip() == key
    assert cli(database, *args) == 0
    assert capsys.readouterr().out.strip() == key
    output = database.with_suffix(".jsonl")
    assert cli(database, "export", "--output", output, "--synthetic-only") == 2
    assert not output.exists()
    assert (
        cli(database, "label", key, "--human-label", "needs_review", "--reviewer-rating", "5") == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "OK\n"
    assert "PROCEED" not in captured.err and "clear" not in captured.err
    with pytest.raises(pilot.RegisterError, match="sealed"):
        pilot.label_observation(database, key, "ready")
    assert cli(database, "export", "--output", output, "--synthetic-only") == 0
    data = output.read_bytes()
    observation = json.loads(data)
    assert pilot.validator("pilot-observation-v1").is_valid(observation)
    assert len(data.splitlines()) == 1 and data.endswith(b"\n")
    assert observation["signal"] == "clear" and observation["human_label"] == "needs_review"
    assert observation["reviewer_rating"] == 5 and observation["outcome"] is None
    assert key.encode() not in data and b"PROCEED" not in data and b"2026-" not in data
    assert cli(database, "export", "--output", output, "--synthetic-only") == 2
    assert data == output.read_bytes()
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT action FROM cases").fetchone() == ("PROCEED",)
    private_bytes = database.read_bytes()
    for sentinel in (b"CHG-2026-0042", b"acme/payments-api", b"github.example.test"):
        assert sentinel not in private_bytes


@pytest.mark.parametrize(
    "invalid",
    [
        {"consent_basis": "pending"},
        {"partition": None},
        {"tier": "private name"},
        {"evidence_completeness_pct": 101},
        {"pre_cab_minutes": -1},
        {"rework_count": True},
        {"source": "baseline"},
        {"case": "my-ticket-123"},
    ],
)
def test_reject_before_reading_assessment_or_creating_database(database, monkeypatch, invalid):
    def forbidden(*_args):
        raise AssertionError("raw evidence was read")

    monkeypatch.setattr(pilot, "first_signal", forbidden)
    with pytest.raises(pilot.RegisterError):
        pilot.open_observation(database, assessment=GOLDEN, **open_args(**invalid))
    assert not database.exists()


@pytest.mark.parametrize(
    "content",
    [
        None,
        "no such file",
        "not JSON",
        '{"recommendation":{"action":"PROCEED"}}',
        '{"schema_version":"1.0","schema_version":"1.0"}',
    ],
)
def test_incomplete_missing_or_malformed_contract_abstains(database, content):
    path = None
    if content is not None:
        path = database.with_suffix(".json")
        if content != "no such file":
            path.write_text(content, encoding="utf-8")
    key = pilot.open_observation(database, assessment=path, **open_args())
    pilot.label_observation(database, key, "unknown")
    assert rows(database)[0]["signal"] == "unknown"
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT action FROM cases").fetchone() == (None,)


def test_tampered_assessment_abstains_and_retains_no_content(database):
    contract = json.loads(GOLDEN.read_bytes())
    contract["recommendation"]["summary"] = "private-synthetic-marker"
    assert pilot.validator("assessment-contract-v1").is_valid(contract)
    key = pilot.open_observation(database, assessment=contract, **open_args())
    pilot.label_observation(database, key, "ready")
    assert rows(database)[0]["signal"] == "unknown"
    assert b"private-synthetic-marker" not in database.read_bytes()


@pytest.mark.parametrize(
    ("status", "level", "signal", "action"),
    [
        ("PASS", "MEDIUM", "clear", "PROCEED_WITH_CAUTION"),
        ("PASS", "CRITICAL", "flagged", "BLOCK"),
        ("FAIL", "HIGH", "flagged", "REVIEW"),
        ("ERROR", "LOW", "unknown", "DO_NOT_PROCEED"),
        ("UNKNOWN", "LOW", "unknown", "DO_NOT_PROCEED"),
    ],
)
def test_classification_uses_valid_full_kernel_contract(status, level, signal, action):
    contract = TrustKernel().evaluate(
        change_id="synthetic",
        timestamp=START,
        context=AssessmentContext("operator", "human", "run", 1, "demo", None, "c", "test"),
        policy=PolicyIdentity("p", "1", "b" * 64),
        inputs=(InputDigest("i", "c" * 64),),
        controls=(
            ControlObservation(
                control_id="control",
                status=status,
                summary="Synthetic",
                source="test",
                collected_at=START,
                valid_until=START + timedelta(hours=1),
                risk_points=0,
                evidence_sha256="e" * 64,
            ),
        ),
        risk_level=level,
        risk_score=1,
        recommendation_summary="Synthetic",
    )
    assert pilot.first_signal(contract) == (signal, action)


def test_full_window_measured_from_first_deployment_and_outcome_is_write_once(database):
    key = pilot.open_observation(database, **open_args())

    def event(name, at, **values):
        return pilot.record_followup(database, key, name, clock=lambda: at, **values)

    with pytest.raises(pilot.RegisterError, match="label"):
        event("deploy", START)
    pilot.label_observation(database, key, "ready")
    with pytest.raises(pilot.RegisterError, match="incompatible"):
        event("outcome", START, **FLAGS)
    event("deploy", START)
    event("deploy", START + timedelta(days=2))
    with pytest.raises(pilot.RegisterError, match="Seven"):
        event("outcome", START + timedelta(days=7, microseconds=-1), **FLAGS)
    assert rows(database)[0]["outcome"] is None
    with pytest.raises(pilot.RegisterError, match="requires"):
        event("outcome", START + timedelta(days=7), **dict(FLAGS, change_failed=False))
    event("outcome", START + timedelta(days=7), **FLAGS)
    event("outcome", START + timedelta(days=8), **FLAGS)
    assert rows(database)[0]["outcome"] == FLAGS
    with pytest.raises(pilot.RegisterError, match="replaced"):
        event("outcome", START + timedelta(days=9), **dict(FLAGS, change_incident=True))
    assert cli(database, "deploy", key, "--as-of", "2099-01-01") == 2


@pytest.mark.parametrize("status", ["not-deployed", "lost"])
def test_no_observed_outcome_for_unexecuted_or_lost_cases(database, status):
    key = pilot.open_observation(database, **open_args())
    pilot.label_observation(database, key, "unknown")
    if status == "lost":
        with pytest.raises(pilot.RegisterError):
            pilot.record_followup(database, key, "lost")
        pilot.record_followup(database, key, "deploy", clock=lambda: START)
    pilot.record_followup(database, key, status)
    pilot.record_followup(database, key, status)
    assert rows(database)[0]["outcome"] is None
    with pytest.raises(pilot.RegisterError):
        pilot.record_followup(database, key, "outcome", **FLAGS)


def test_baseline_consent_separation_and_withdrawal_resist_replay(database):
    actual = open_args(
        source="baseline", partition=None, consent_basis="obtained_before_collection"
    )
    key = pilot.open_observation(database, **actual)
    synthetic = pilot.open_observation(database, **open_args())
    pilot.label_observation(database, key, "ready")
    observed = rows(database, synthetic=False)
    assert len(observed) == 1 and observed[0]["signal"] is None
    assert observed[0]["consent_basis"] == "obtained_before_collection"
    pilot.withdraw_observation(database, key)
    pilot.withdraw_observation(database, key)
    with pytest.raises(pilot.RegisterError, match="withdrawn"):
        pilot.open_observation(database, case=key, **actual)
    with pytest.raises(pilot.RegisterError, match="withdrawn"):
        pilot.label_observation(database, key, "unknown")
    assert rows(database, synthetic=False) == []
    pilot.label_observation(database, synthetic, "unknown")
    assert len(rows(database)) == 1


def test_concurrent_retry_records_once_without_overwriting(database):
    key = uuid.uuid4().hex
    with ThreadPoolExecutor(max_workers=4) as pool:
        keys = list(
            pool.map(lambda _: pilot.open_observation(database, case=key, **open_args()), range(8))
        )
    assert keys == [key] * 8
    with pytest.raises(pilot.RegisterError):
        pilot.open_observation(database, case=key, **open_args(tier="tier-0"))
    pilot.label_observation(database, key, "unknown")
    assert len(rows(database)) == 1


def test_private_local_files_only_and_no_overwrite_of_unrelated_data(database):
    with pytest.raises(pilot.RegisterError):
        pilot.open_observation(pilot.ROOT / "pilot-test.sqlite", **open_args())
    with pytest.raises(pilot.RegisterError):
        pilot.open_observation(Path("//example.invalid/share/observation.sqlite"), **open_args())
    private = b"unrelated-existing-file"
    database.write_bytes(private)
    if os.name == "posix":
        database.chmod(0o600)
    with pytest.raises(pilot.RegisterError):
        pilot.open_observation(database, **open_args())
    assert database.read_bytes() == private


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_export_preserves_all_journal_names_for_multisuffix_database(database, suffix):
    path = database.with_name("private.pilot.v1.sqlite3")
    key = pilot.open_observation(path, **open_args())
    pilot.label_observation(path, key, "unknown")
    relative = path.parent / "subdirectory" / ".." / path.name
    sidecar = path.with_name(path.name + suffix)
    assert cli(relative, "export", "--output", sidecar, "--synthetic-only") == 2
    assert not sidecar.exists()


def test_normal_failure_outputs_hide_operator_supplied_values(database, capsys):
    code = cli(
        database, "label", "private-input-marker", "--human-label", "private-argument-marker"
    )
    assert code == 2
    result = capsys.readouterr()
    assert result.out == ""
    assert "private-" not in result.err
