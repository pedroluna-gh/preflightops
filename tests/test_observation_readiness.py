"""Fabricated inputs and ephemeral keys only. No participant data or approval."""

import hashlib
import json
import socket
import sqlite3
import tempfile
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts import observation_readiness as review

NOW = datetime(2026, 12, 12, 12, tzinfo=UTC)
START = NOW - timedelta(days=16)


def when(at):
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def signed(payload, keys):
    message = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return {
        "payload": payload,
        **{role + "_signature": key.sign(message).hex() for role, key in keys.items()},
    }


def activation(index, minutes=10, days=14):
    return {
        "admitted_at": when(START - timedelta(hours=1)),
        "started_at": when(START),
        "first": {"at": when(START + timedelta(minutes=minutes)), "change": digest(f"a{index}")},
        "returns": [
            {
                "at": when(START + timedelta(minutes=minutes, days=days)),
                "change": digest(f"b{index}"),
            }
        ],
        "tracked_until": when(NOW),
    }


@pytest.fixture
def sample(monkeypatch):
    monkeypatch.setattr(review, "_now", lambda: NOW)
    monkeypatch.setattr(socket, "create_connection", lambda *_: pytest.fail("network"))
    monkeypatch.setattr(sqlite3, "connect", lambda *_: pytest.fail("register access"))
    keys = {role: Ed25519PrivateKey.generate() for role in ("authority", "reviewer")}
    common = {"origin": digest("origin"), "kind": "synthetic"}
    settings = {**common, "policy_sha256": digest("policy"), "version": review.__version__}
    trust = {
        **settings,
        "schema": "observation-trust-v1",
        "state": "active",
        "checked_at": when(NOW - timedelta(minutes=5)),
        "expires_at": when(NOW + timedelta(hours=3)),
        "teams": [],
        **{role + "_key": key.public_key().public_bytes_raw().hex() for role, key in keys.items()},
    }
    cohort = {**common, "schema": "voluntary-activation-v1", "as_of": when(NOW), "teams": []}
    for index in range(2):
        scope = {
            "team": digest(f"team{index}"),
            "services": [digest(f"service{index}")],
            "consent_sha256": digest(f"consent{index}"),
        }
        payload = {
            **settings,
            **scope,
            "schema": "observation-protocol-v1",
            "controls": deepcopy(review.CONTROLS),
            "consented_at": when(START - timedelta(days=4)),
            "signed_at": when(START - timedelta(days=3)),
            "valid_from": when(START - timedelta(days=2)),
            "valid_until": when(NOW + timedelta(days=4)),
        }
        trust["teams"].append(
            {
                **scope,
                "state": "active",
                "group": digest(f"group{index}"),
                "protocol_sha256": hashlib.sha256(review._canonical(payload)).hexdigest(),
            }
        )
        cohort["teams"].append({**activation(index), "protocol": signed(payload, keys)})
    with tempfile.TemporaryDirectory() as home:
        yield Path(home).resolve(), trust, cohort, keys


def _write(path, payload):
    path.write_bytes(json.dumps(payload).encode())
    path.chmod(0o600)


def _args(sample, mode="verify"):
    root, trust, cohort, keys = sample
    protocol = cohort["teams"][0]["protocol"]
    doc = root / "private.json"
    control = root / "trust.json"
    _write(control, trust)
    _write(doc, protocol if mode == "verify" else signed(cohort, keys))
    return [
        mode,
        "--protocol" if mode == "verify" else "--cohort",
        str(doc),
        "--trust",
        str(control),
        "--trust-sha256",
        hashlib.sha256(control.read_bytes()).hexdigest(),
    ]


def _resign(sample, index=0):
    _, trust, cohort, keys = sample
    row = cohort["teams"][index]
    protocol = row["protocol"]["payload"]
    row["protocol"] = signed(protocol, keys)
    trust["teams"][index]["protocol_sha256"] = hashlib.sha256(
        review._canonical(protocol)
    ).hexdigest()


def test_read_only_review_has_no_authority_and_no_private_identifiers(sample, capsys):
    root, _, _, _ = sample
    args = _args(sample)
    before = {path: path.read_bytes() for path in root.iterdir()}
    assert review.main(args) == 0
    assert json.loads(capsys.readouterr().out) == {
        "kind": "synthetic",
        "status": "human_review_only",
        "observation_started": False,
        "grants_approval": False,
        "services": 1,
    }
    assert {path: path.read_bytes() for path in root.iterdir()} == before


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", "different"),
        ("policy_sha256", digest("other")),
        ("origin", digest("foreign")),
        ("kind", "voluntary"),
        ("consent_sha256", digest("new")),
        ("consented_at", when(NOW)),
        ("valid_until", when(NOW)),
        ("valid_from", when(NOW + timedelta(seconds=1))),
        ("signed_at", "not-a-time"),
        ("services", []),
        ("services", sorted(digest(f"service{i}") for i in range(4))),
        ("controls", {**review.CONTROLS, "pause_on": []}),
        ("controls", {**review.CONTROLS, "scope_review": "self"}),
        ("controls", {**review.CONTROLS, "consent": "pending"}),
        ("controls", {**review.CONTROLS, "external_writes": "enabled"}),
        ("free_text", "private.example.invalid"),
    ],
)
def test_even_resigned_protocol_must_respect_external_scope_and_controls(
    sample, field, value, capsys
):
    _, trust, cohort, _ = sample
    cohort["teams"][0]["protocol"]["payload"][field] = value
    if field == "services":
        trust["teams"][0][field] = value
    _resign(sample)
    assert review.main(_args(sample)) == 2
    output = capsys.readouterr()
    assert not output.out and "private.example.invalid" not in output.err


@pytest.mark.parametrize(
    "case",
    [
        "origin",
        "pin",
        "expired",
        "stale",
        "paused",
        "revoked",
        "authority",
        "reviewer",
        "same-key",
        "missing",
        "duplicate",
        "oversize",
        "untrusted-control",
        "untrusted-cohort",
    ],
)
def test_no_bypass_without_current_trust_and_both_signatures(sample, case):
    root, trust, cohort, keys = sample
    protocol = cohort["teams"][0]["protocol"]
    if case == "origin":
        trust["origin"] = digest("other")
    elif case == "expired":
        trust["expires_at"] = when(NOW)
    elif case == "stale":
        trust["checked_at"] = when(NOW - timedelta(days=2))
    elif case == "paused":
        trust["state"] = "paused"
    elif case == "revoked":
        trust["teams"][0]["state"] = "revoked"
    elif case in ("authority", "reviewer"):
        protocol[case + "_signature"] = "1" * 128
    elif case == "same-key":
        trust["reviewer_key"] = trust["authority_key"]
        protocol["reviewer_signature"] = protocol["authority_signature"]
    elif case == "missing":
        del protocol["reviewer_signature"]
    args = _args(sample, "measure" if case == "untrusted-cohort" else "verify")
    if case == "pin":
        args[-1] = "2" * 64
    elif case == "duplicate":
        path = root / "private.json"
        path.write_bytes(b'{"payload": {},' + path.read_bytes()[1:])
    elif case == "oversize":
        (root / "private.json").write_bytes(b" " * 262145)
    elif case == "untrusted-control":
        trust["authority_key"] = keys["reviewer"].public_key().public_bytes_raw().hex()
        _write(root / "trust.json", trust)
    elif case == "untrusted-cohort":
        path = root / "private.json"
        raw = json.loads(path.read_bytes())
        raw["payload"]["teams"][0]["started_at"] = when(START - timedelta(minutes=1))
        _write(path, raw)
    assert review.main(args) == 2


def test_simulated_use_never_certifies_adoption(sample, capsys):
    assert review.main(_args(sample, "measure")) == 0
    text = capsys.readouterr().out
    result = json.loads(text)
    assert result["teams_started"] == result["first_evaluation"] == result["both"] == 2
    assert result["followup_14_days_complete"] == result["different_change_in_14_days"] == 2
    assert not result["two_team_target_met"] and not result["observation_started"]
    assert digest("team0") not in text and digest("a0") not in text


def test_fabricated_boundary_for_two_distinct_groups_cannot_mix_kinds(sample, capsys):
    # Exercise the counter with in-memory test keys only, never a real observation.
    _, trust, cohort, _ = sample
    trust["kind"] = cohort["kind"] = "voluntary"
    for index, row in enumerate(cohort["teams"]):
        row["protocol"]["payload"]["kind"] = "voluntary"
        _resign(sample, index)
        if index == 0:
            assert review.main(_args(sample, "measure")) == 2
    assert review.main(_args(sample, "measure")) == 0
    assert json.loads(capsys.readouterr().out)["two_team_target_met"]
    cohort["teams"][0]["returns"] = []
    assert review.main(_args(sample, "measure")) == 0
    assert not json.loads(capsys.readouterr().out)["two_team_target_met"]


def test_deadlines_are_strict_for_first_use_and_inclusive_for_different_change(sample, capsys):
    _, _, cohort, _ = sample
    row = cohort["teams"][0]
    row.update(activation(0, minutes=15))
    other = cohort["teams"][1]
    other.update(activation(1, days=15))
    other["returns"].append(
        {"at": when(START + timedelta(days=1)), "change": other["first"]["change"]}
    )
    assert review.main(_args(sample, "measure")) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["under_15_minutes"] == result["different_change_in_14_days"] == 1
    assert not result["two_team_target_met"] and result["both"] == 0


def test_incomplete_and_open_followup_are_separate_from_nonreturn(sample, capsys):
    _, _, cohort, _ = sample
    open_row, lost = cohort["teams"]
    open_row["first"]["at"] = when(NOW - timedelta(days=3))
    lost["tracked_until"] = when(START + timedelta(days=2))
    open_row["returns"] = lost["returns"] = []
    assert review.main(_args(sample, "measure")) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["followup_pending"] == result["followup_incomplete"] == 1
    assert result["followup_14_days_complete"] == 0
    lost["first"] = None
    assert review.main(_args(sample, "measure")) == 0
    assert json.loads(capsys.readouterr().out)["no_first_evaluation"] == 1


@pytest.mark.parametrize("case", ["group", "team", "missing", "future", "admission", "chronology"])
def test_no_cherry_picking_reuse_or_invalid_chronology(sample, case):
    _, trust, cohort, _ = sample
    rows = cohort["teams"]
    if case == "group":
        trust["teams"][1]["group"] = trust["teams"][0]["group"]
    elif case == "team":
        rows[1] = rows[0]
    elif case == "missing":
        rows.pop()
    elif case == "future":
        cohort["as_of"] = when(NOW + timedelta(seconds=1))
    elif case == "admission":
        rows[0]["admitted_at"] = rows[0]["started_at"]
    else:
        rows[0]["returns"][0]["at"] = rows[0]["first"]["at"]
    assert review.main(_args(sample, "measure")) == 2
