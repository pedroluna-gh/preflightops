"""Signed first-assessment handoff, offline, with synthetic changes and ephemeral keys."""

import base64
import datetime as dt
import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import jsonschema
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from preflightops.assessment import AssessmentContext, serialize_assessment_v1
from preflightops.assessment_binding import build_bound_assessment, verify_assessment_binding
from preflightops.auditable_report import (
    AuditableReportConfig,
    build_auditable_report_v1,
    render_assessment_markdown_v1,
    render_pr_summary_v1,
    render_ticket_summary_v1,
    serialize_auditable_report_v1,
)
from preflightops.evidence import (
    EvidenceError,
    canonical_json,
    evidence_cli,
    generate_evidence_v2,
    sha256_digest,
    sign_statement,
    verify_evidence_v2,
)
from preflightops.report import generate_json_report
from preflightops.risk_engine import assess_risk
from preflightops.sample_data import HIGH_RISK_CHANGE, HIGH_RISK_SERVICES

ROOT = Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 12, 13, tzinfo=dt.UTC)
ALIAS = "run-42"
CI = AssessmentContext("pipeline", "automation", "42", 1, "sample/team", None, "a" * 40, "CI")
SOURCE = {
    "repository": CI.repository,
    "commit": CI.commit,
    "workflow": CI.pipeline_name,
    "run_id": CI.run_id,
    "run_attempt": "1",
}
URL = "https://example.org/internal/report"


def _contract(report, context=CI):
    return build_bound_assessment(
        report, change_doc=HIGH_RISK_CHANGE, change_id=ALIAS, timestamp=NOW, context=context
    )


def _artifacts(contract):
    report = build_auditable_report_v1(
        contract, AuditableReportConfig(include_automation_details=False)
    )
    return {
        "assessment-contract": serialize_assessment_v1(contract),
        "assessment-report-json": serialize_auditable_report_v1(report),
        "assessment-report-markdown": render_assessment_markdown_v1(report).encode(),
        "assessment-pr-summary": render_pr_summary_v1(report, URL).encode(),
        "assessment-ticket-summary": render_ticket_summary_v1(report, URL).encode(),
    }


@pytest.fixture
def bundle():
    report = assess_risk(HIGH_RISK_SERVICES, HIGH_RISK_CHANGE)
    report["business_impact"] = "confidential-impact"
    report["triggered_rules"][0]["description"] = "confidential-resource"
    key = Ed25519PrivateKey.generate()
    inputs = _artifacts(_contract(report))
    options = dict(expected_change_id=ALIAS, full_report_url=URL, include_automation_details=False)
    generate = dict(
        assessment=report,
        change_doc=HIGH_RISK_CHANGE,
        private_key=key,
        provenance=SOURCE,
        inputs=inputs,
        generated_at=NOW,
        **options,
    )
    verify = dict(
        public_key=key.public_key(),
        expected_repository=CI.repository,
        expected_commit=CI.commit,
        expected_workflow=CI.pipeline_name,
        expected_run_id=CI.run_id,
        expected_run_attempt=1,
        trusted_policy_digest=report["policy_pack"]["digest"],
        max_age_seconds=3600,
        now=NOW + dt.timedelta(seconds=300),
        expected_inputs=inputs,
        **options,
    )
    return generate, verify


def test_canonical_binding_omits_free_text_and_binds_each_rendering(bundle):
    generate, verify = bundle
    raw = generate["assessment"]
    contract = _contract(raw)
    encoded = serialize_assessment_v1(contract)
    assert encoded == serialize_assessment_v1(_contract(json.loads(generate_json_report(raw))))
    shuffled = deepcopy(raw)
    shuffled["triggered_rules"].reverse()
    verify_assessment_binding(
        contract, shuffled, change_doc=HIGH_RISK_CHANGE, change_id=ALIAS, context=CI
    )
    envelope = generate_evidence_v2(**generate)
    payload = base64.b64decode(envelope["payload"])
    statement = json.loads(payload)
    jsonschema.validate(
        statement,
        json.loads((ROOT / "schemas/evidence-statement-v2.schema.json").read_text("utf-8")),
    )
    for text in (b"confidential-impact", b"confidential-resource", b"business_impact"):
        assert text not in encoded and text not in payload
    assert statement["predicate"]["assessment"]["assessment_id"] == contract["assessment_id"]
    assert statement["predicate"]["context"]["change_id"] == ALIAS
    result = verify_evidence_v2(envelope, **verify)
    assert result["valid"] and result["checks"]["assessment_binding"]


@pytest.mark.parametrize("status", ["ERROR", "UNKNOWN"])
def test_explicit_rule_status_cannot_be_reclassified_as_exposure(bundle, status):
    generate, _ = bundle
    raw = generate["assessment"]
    rule = next(item for item in raw["triggered_rules"] if item["id"] == "production-change")
    rule["status"] = status
    contract = _contract(raw)
    assert any(control["status"] == status for control in contract["controls"])
    assert contract["verdict"] == "INDETERMINATE"
    assert contract["recommendation"]["action"] == "DO_NOT_PROCEED"
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**generate)


@pytest.mark.parametrize("field", ["id", "title", "description", "rollback_plan"])
def test_same_service_change_must_be_the_evaluated_document(bundle, field):
    generate, verify = bundle
    other = deepcopy(HIGH_RISK_CHANGE)
    other["change"][field] = "private-other-case"
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**{**generate, "change_doc": other})
    files = generate["inputs"]
    files["change"] = canonical_json(other)
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**generate)
    files["change"] = json.dumps(HIGH_RISK_CHANGE, indent=2).encode()
    envelope = generate_evidence_v2(**generate)
    payload = base64.b64decode(envelope["payload"])
    claims = json.loads(payload)["predicate"]["assessment"]
    assert claims["change_sha256"] == sha256_digest(canonical_json(HIGH_RISK_CHANGE))
    for sensitive in (b"CHG-200", b"Update checkout API", b"requested_by"):
        assert sensitive not in files["assessment-contract"] and sensitive not in payload
    assert verify_evidence_v2(envelope, **verify)["valid"]
    files["change"] = canonical_json(other)
    assert not verify_evidence_v2(envelope, **verify)["valid"]


def test_opt_in_legacy_report_cannot_identify_a_different_first_assessment(bundle):
    generate, _ = bundle
    raw = generate["assessment"]
    raw["assessment_id"] = _contract(raw)["assessment_id"]
    generate_evidence_v2(**generate)
    raw["assessment_id"] = "unrelated"
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**generate)


@pytest.mark.parametrize("raw", [b"invalid: [", b"change: &a [*a]", b"change: {1: nan}"])
def test_invalid_detached_change_cannot_be_signed(bundle, raw):
    generate, _ = bundle
    generate["inputs"]["change"] = raw
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**generate)


@pytest.mark.parametrize(
    "key",
    [
        "assessment-contract",
        "assessment-report-json",
        "assessment-report-markdown",
        "assessment-pr-summary",
        "assessment-ticket-summary",
    ],
)
def test_mixed_or_missing_artifacts_rejected_on_both_sides(bundle, key):
    generate, verify = bundle
    envelope = generate_evidence_v2(**generate)
    other = _contract(generate["assessment"], replace(CI, run_id="43"))
    files = dict(generate["inputs"])
    files[key] = _artifacts(other)[key]
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**{**generate, "inputs": files})
    assert not verify_evidence_v2(envelope, **{**verify, "expected_inputs": files})["valid"]
    files.pop(key)
    assert not verify_evidence_v2(envelope, **{**verify, "expected_inputs": files})["valid"]


@pytest.mark.parametrize("field", ["service", "policy", "score", "commit", "alias"])
def test_generation_rejects_cross_case_even_with_equal_risk_or_valid_contract(bundle, field):
    generate, _ = bundle
    raw = generate["assessment"]
    if field == "service":
        raw["service"] = "different"
        generate["change_doc"] = {
            "change": {"service": "different", "environment": raw["environment"]}
        }
    elif field == "policy":
        raw["policy_pack"]["digest"] = "0" * 64
    elif field == "score":
        raw["risk_score"] -= 1
    elif field == "commit":
        generate["provenance"] = {**SOURCE, "commit": "f" * 40}
    else:
        generate["expected_change_id"] = "other"
    with pytest.raises(EvidenceError):
        generate_evidence_v2(**generate)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expected_run_id", "43"),
        ("expected_run_attempt", 2),
        ("expected_change_id", "different"),
        ("expected_change_id", None),
        ("trusted_policy_digest", "c" * 64),
        ("full_report_url", "https://example.org/other"),
        ("include_automation_details", True),
        ("max_age_seconds", None),
        ("now", NOW + dt.timedelta(hours=2)),
    ],
)
def test_verifier_rejects_invalid_pins_and_configuration(bundle, field, value):
    generate, verify = bundle
    envelope = generate_evidence_v2(**generate)
    assert not verify_evidence_v2(envelope, **{**verify, field: value})["valid"]


def test_signature_does_not_renew_assessment_age(bundle):
    generate, verify = bundle
    generate["generated_at"] = NOW + dt.timedelta(minutes=59)
    envelope = generate_evidence_v2(**generate)
    verify["now"] = NOW + dt.timedelta(minutes=61)
    result = verify_evidence_v2(envelope, **verify)
    assert result["checks"]["freshness"]
    assert not result["valid"]
    for moment in (NOW - dt.timedelta(seconds=1), NOW + dt.timedelta(days=1)):
        with pytest.raises(EvidenceError):
            generate_evidence_v2(**{**generate, "generated_at": moment})


def test_wrong_signature_or_signed_approval_and_duplicate_inputs_never_verify(bundle):
    generate, verify = bundle
    envelope = generate_evidence_v2(**generate)
    changed = deepcopy(envelope)
    changed["signatures"][0]["sig"] = base64.b64encode(b"x" * 64).decode()
    verdict = verify_evidence_v2(changed, **verify)
    assert not verdict["valid"] and not verdict["checks"]["signature"]
    statement = json.loads(base64.b64decode(envelope["payload"]))
    forged = deepcopy(statement)
    forged["predicate"]["governance"]["grants_approval"] = True
    ambiguous = deepcopy(statement)
    ambiguous["predicate"]["inputs"].append(ambiguous["predicate"]["inputs"][0])
    for wrong in (forged, ambiguous):
        result = verify_evidence_v2(sign_statement(wrong, generate["private_key"]), **verify)
        assert not result["valid"]


def test_explicit_local_context_is_distinct_from_pipeline(bundle):
    generate, _ = bundle
    local = AssessmentContext(
        "local-operator", "human", ALIAS, 1, "not-provided", None, "not-provided", "local"
    )
    contract = _contract(generate["assessment"], local)
    files = {"assessment-contract": serialize_assessment_v1(contract)}
    generate.update(inputs=files, provenance=None, env={})
    envelope = generate_evidence_v2(**generate)
    assert verify_evidence_v2(
        envelope,
        generate["private_key"].public_key(),
        expected_change_id=ALIAS,
        expected_inputs=files,
        now=NOW,
        max_age_seconds=60,
    )["valid"]
    with pytest.raises(ValueError):
        _contract(generate["assessment"], replace(CI, commit="main"))


def test_bound_cli_refuses_bad_key_or_mixed_files_before_writing(bundle, tmp_path, monkeypatch):
    generate, _ = bundle
    monkeypatch.setattr("preflightops.evidence._utc_now", lambda: NOW)
    for name, value in SOURCE.items():
        monkeypatch.setenv("GITHUB_" + ("SHA" if name == "commit" else name.upper()), value)
    risk_path = tmp_path / "risk.json"
    risk_path.write_text(generate_json_report(generate["assessment"]), encoding="utf-8")
    change_path = tmp_path / "change.json"
    change_path.write_text(json.dumps(HIGH_RISK_CHANGE), encoding="utf-8")
    envelope = tmp_path / "evidence.json"
    output = tmp_path / "verification.json"
    common = [
        "--expected-change-id",
        ALIAS,
        "--full-report-url",
        URL,
        "--without-automation-details",
    ]
    issue = [
        "generate",
        "--assessment",
        str(risk_path),
        "--change",
        str(change_path),
        "--output",
        str(envelope),
        *common,
    ]
    check = [
        "verify",
        "--evidence",
        str(envelope),
        "--output",
        str(output),
        "--max-age-seconds",
        "3600",
        "--expected-run-id",
        CI.run_id,
        "--expected-run-attempt",
        "1",
        *common,
    ]
    for name, content in generate["inputs"].items():
        path = tmp_path / name
        path.write_bytes(content)
        issue.extend(["--input", f"{name}={path}"])
        check.extend(["--expected-input", f"{name}={path}"])
    monkeypatch.setenv("PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY", "invalid")
    assert evidence_cli(issue) == 2 and not envelope.exists()
    key = generate["private_key"]
    monkeypatch.setenv(
        "PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY",
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode(),
    )
    monkeypatch.setenv(
        "PREFLIGHTOPS_EVIDENCE_PUBLIC_KEY",
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode(),
    )
    ticket = tmp_path / "assessment-ticket-summary"
    ticket.write_bytes(b"unrelated")
    assert evidence_cli(issue) == 2 and not envelope.exists()
    ticket.write_bytes(generate["inputs"]["assessment-ticket-summary"])
    assert evidence_cli(issue) == 0
    assert evidence_cli(check) == 0
    ticket.write_bytes(b"changed")
    assert evidence_cli(check) == 3
    assert not json.loads(output.read_text("utf-8"))["valid"]
