"""End-to-end signed delivery with ephemeral keys and no external transport."""

import base64
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from preflightops import cli, evidence, integrations, sample_data
from preflightops.assessment import AssessmentContext, serialize_assessment_v1
from preflightops.assessment_binding import build_bound_assessment
from preflightops.auditable_report import (
    AuditableReportConfig,
    build_auditable_report_v1,
    render_ticket_summary_v1,
    serialize_auditable_report_v1,
)
from preflightops.integration_errors import IntegrationError
from preflightops.risk_engine import assess_risk

NOW = datetime(2026, 12, 1, 12, 30, tzinfo=UTC)
ORIGIN = "https://example.atlassian.net"
ISSUE = "OPS-42"
BASE = f"{ORIGIN}/rest/api/2/issue/{ISSUE}"
CHANGE_ID = "synthetic-42"
URL = "https://github.com/example/demo/actions/runs/101"
SOURCE = {
    "repository": "example/demo",
    "commit": "a" * 40,
    "workflow": "Private assessment",
    "run_id": "101",
    "run_attempt": "2",
}


@pytest.fixture(autouse=True)
def http(monkeypatch):
    transport = Mock(side_effect=AssertionError("Unexpected HTTP request"))
    monkeypatch.setattr(integrations, "_http_request", transport)
    monkeypatch.setattr(evidence, "_utc_now", lambda: NOW + timedelta(minutes=1))
    monkeypatch.setenv("JIRA_BASE_URL", ORIGIN)
    monkeypatch.setenv("JIRA_EMAIL", "operator@example.invalid")
    monkeypatch.setenv("JIRA_API_TOKEN", "private-fixture")
    return transport


def _bundle(directory, *, change=CHANGE_ID, render=False, target=None, sign_target=True):
    private = Ed25519PrivateKey.generate()
    public_path = directory / "public.pem"
    public_path.write_bytes(
        private.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    report = assess_risk(sample_data.LOW_RISK_SERVICES, sample_data.LOW_RISK_CHANGE)
    context = AssessmentContext(
        actor_id="pipeline",
        actor_type="automation",
        repository=SOURCE["repository"],
        commit=SOURCE["commit"],
        run_id=SOURCE["run_id"],
        run_attempt=int(SOURCE["run_attempt"]),
        pipeline_name=SOURCE["workflow"],
        pull_request=None,
    )
    contract = build_bound_assessment(
        report,
        change_doc=sample_data.LOW_RISK_CHANGE,
        change_id=change,
        timestamp=NOW,
        context=context,
    )
    contract_raw = serialize_assessment_v1(contract)
    target_raw = target or evidence.canonical_json({"origin": ORIGIN, "issue": ISSUE})
    inputs = {"assessment-contract": contract_raw}
    if sign_target:
        inputs["delivery-target"] = target_raw
    if render:
        config = AuditableReportConfig(include_automation_details=False)
        rendered = build_auditable_report_v1(contract, config)
        inputs["assessment-report-json"] = serialize_auditable_report_v1(rendered)
        inputs["assessment-ticket-summary"] = render_ticket_summary_v1(rendered, URL).encode()
    signed = evidence.generate_evidence_v2(
        report,
        sample_data.LOW_RISK_CHANGE,
        private_key=private,
        generated_at=NOW,
        provenance=SOURCE,
        expected_change_id=change,
        inputs=inputs,
        include_automation_details=not render,
        full_report_url=URL if render else None,
    )
    options = {
        "public-key": public_path,
        "contract": directory / "contract.json",
        "target": directory / "target.json",
        "evidence": directory / "evidence.json",
        "expected-change-id": change,
        "expected-issue": ISSUE,
        "trusted-policy-digest": contract["policy"]["hash"]["value"],
        **{f"expected-{key.replace('_', '-')}": value for key, value in SOURCE.items()},
    }
    options["evidence"].write_bytes(evidence.canonical_json(signed))
    options["target"].write_bytes(target_raw)
    options["contract"].write_bytes(contract_raw)
    args = ["deliver"]
    for name, value in options.items():
        args.extend(["--" + name, str(value)])
    if render:
        args.extend(["--full-report-url", URL, "--without-automation-details"])
        for name in ("assessment-report-json", "assessment-ticket-summary"):
            path = directory / name
            path.write_bytes(inputs[name])
            args.extend(["--rendering", f"{name}={path}"])
    return args


def _record(tmp_path):
    contract = json.loads((tmp_path / "contract.json").read_bytes())
    return {
        "assessment_id": contract["assessment_id"],
        "risk": "LOW",
        "recommendation": "PROCEED",
        "grants_approval": False,
    }


def _rejected(args, http, capsys):
    assert cli.main([*args, "--confirm"]) == 2
    result = capsys.readouterr()
    assert not result.out and "Reconcile" in result.err
    assert "private-fixture" not in result.err and ISSUE not in result.err
    http.assert_not_called()


@pytest.mark.parametrize("render", [False, True])
def test_preview_needs_no_credentials_or_network(tmp_path, monkeypatch, http, capsys, render):
    args = _bundle(tmp_path, render=render)
    monkeypatch.delenv("JIRA_EMAIL")
    monkeypatch.delenv("JIRA_API_TOKEN")
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out) == {"mode": "preview", "record": _record(tmp_path)}
    _rejected(args, http, capsys)


def test_explicit_delivery_reconciles_one_property_without_rewriting_on_retry(
    tmp_path, http, capsys
):
    args = [*_bundle(tmp_path, render=True), "--confirm"]
    record = _record(tmp_path)
    key = "preflightops." + record["assessment_id"].rsplit(":", 1)[-1]
    value = {"key": key, "value": record}
    http.side_effect = [
        (200, {"key": ISSUE}),
        (200, {"keys": [{"key": "unrelated"}]}),
        (201, {}),
        (200, value),
        (200, {"key": ISSUE}),
        (200, {"keys": [{"key": key}]}),
        (200, value),
    ]
    for mode in ("recorded", "unchanged"):
        assert cli.main(args) == 0
        assert json.loads(capsys.readouterr().out) == {"mode": mode, "record": record}
    writes = [item.args for item in http.call_args_list if item.args[1] != "GET"]
    assert len(writes) == 1
    assert writes[0][:2] == (f"{BASE}/properties/{key}", "PUT")
    assert writes[0][3] == record
    assert all(c.args[0].startswith(BASE) for c in http.call_args_list)


@pytest.mark.parametrize(
    ("option", "different"),
    [
        ("--expected-issue", "OPS-43"),
        ("--expected-change-id", "another-change"),
        ("--expected-run-id", "202"),
        ("--expected-run-attempt", "3"),
        ("--expected-repository", "example/other"),
        ("--expected-commit", "b" * 40),
        ("--expected-workflow", "Other pipeline"),
        ("--trusted-policy-digest", "c" * 64),
    ],
)
def test_exact_destination_policy_and_execution_pins(tmp_path, http, capsys, option, different):
    args = _bundle(tmp_path)
    args[args.index(option) + 1] = different
    _rejected(args, http, capsys)


@pytest.mark.parametrize("item", ["contract", "evidence", "public-key"])
def test_two_individually_valid_runs_cannot_be_mixed(tmp_path, http, capsys, item):
    args = _bundle(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    second = _bundle(other, change="another-change")
    assert cli.main(args) == cli.main(second) == 0
    capsys.readouterr()
    index = args.index("--" + item) + 1
    args[index] = second[index]
    _rejected(args, http, capsys)


def test_invalid_signature_and_expired_assessment(tmp_path, http, capsys, monkeypatch):
    args = _bundle(tmp_path)
    path = tmp_path / "evidence.json"
    signed = json.loads(path.read_bytes())
    signed["signatures"][0]["sig"] = base64.b64encode(bytes(64)).decode()
    path.write_bytes(evidence.canonical_json(signed))
    _rejected(args, http, capsys)
    args = _bundle(tmp_path)
    monkeypatch.setattr(evidence, "_utc_now", lambda: NOW + timedelta(seconds=3601))
    _rejected(args, http, capsys)


def test_even_a_matching_local_destination_must_be_signed(tmp_path, http, capsys):
    _rejected(_bundle(tmp_path, sign_target=False), http, capsys)
    args = _bundle(tmp_path)
    target = tmp_path / "target.json"
    target.write_bytes(target.read_bytes() + b"\n")
    _rejected(args, http, capsys)
    (tmp_path / "target.json").write_bytes(
        evidence.canonical_json({"origin": ORIGIN, "issue": "OPS-43"})
    )
    args[args.index("--expected-issue") + 1] = "OPS-43"
    _rejected(args, http, capsys)


@pytest.mark.parametrize(
    ("origin", "issue"),
    [
        ("https://example.atlassian.net.invalid", ISSUE),
        ("http://example.atlassian.net", ISSUE),
        (ORIGIN, "OPS-0"),
        (ORIGIN, "OPS-42/other"),
    ],
)
def test_trusted_signature_never_overrides_invalid_destination(
    tmp_path, monkeypatch, http, capsys, origin, issue
):
    monkeypatch.setenv("JIRA_BASE_URL", origin)
    args = _bundle(tmp_path, target=evidence.canonical_json({"origin": origin, "issue": issue}))
    args[args.index("--expected-issue") + 1] = issue
    _rejected(args, http, capsys)


@pytest.mark.parametrize(
    "raw",
    [
        b'{"origin":"https://example.atlassian.net","issue":"OPS-42","issue":"OPS-42"}',
        b'{"origin":"https://example.atlassian.net","issue":"OPS-42","extra":true}',
        b"not JSON",
        b" " * 4097,
    ],
)
def test_signed_target_must_be_bounded_and_exact(tmp_path, http, capsys, raw):
    _rejected(_bundle(tmp_path, target=raw), http, capsys)


@pytest.mark.parametrize("fault", ["missing", "duplicate", "changed", "unsupported", "options"])
def test_signed_renderings_must_be_supplied_unchanged(tmp_path, http, capsys, fault):
    args = _bundle(tmp_path, render=True)
    if fault == "missing":
        del args[-2:]
    elif fault == "duplicate":
        args.extend(args[-2:])
    elif fault == "changed":
        (tmp_path / "assessment-ticket-summary").write_bytes(b"unrelated rendering")
    elif fault == "unsupported":
        args.extend(["--rendering", f"delivery-target={tmp_path / 'target.json'}"])
    else:
        args.remove("--without-automation-details")
    _rejected(args, http, capsys)


@pytest.mark.parametrize(
    "reads",
    [
        [IntegrationError("private-fixture")],
        [(200, {"key": "OPS-43"})],
        [(200, {"key": ISSUE}), IntegrationError("private-fixture")],
        [(200, {"key": ISSUE}), (200, {})],
        [(200, {"key": ISSUE}), (200, {"keys": [{}]})],
    ],
)
def test_uncertain_reads_stop_before_writing(tmp_path, http, capsys, reads):
    http.side_effect = reads
    assert cli.main([*_bundle(tmp_path), "--confirm"]) == 2
    output = capsys.readouterr()
    assert "private-fixture" not in output.err and not output.out
    assert all(c.args[1] == "GET" for c in http.call_args_list)


def test_missing_acknowledgement_then_conflicting_readback_never_replaces_property(
    tmp_path, http, capsys
):
    args = [*_bundle(tmp_path), "--confirm"]
    key = "preflightops." + _record(tmp_path)["assessment_id"].rsplit(":", 1)[-1]
    http.side_effect = [
        (200, {"key": ISSUE}),
        (200, {"keys": []}),
        (201, {}),
        IntegrationError("private-fixture"),
        (200, {"key": ISSUE}),
        (200, {"keys": [{"key": key}]}),
        (200, {"key": key, "value": {"risk": "CRITICAL"}}),
    ]
    assert cli.main(args) == cli.main(args) == 2
    output = capsys.readouterr()
    assert not output.out and "private-fixture" not in output.err
    assert [c.args[1] for c in http.call_args_list].count("PUT") == 1
