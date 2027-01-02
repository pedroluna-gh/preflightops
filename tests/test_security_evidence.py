"""Test the boundary between untrusted local evidence and the public summary."""

import json
import socket
from pathlib import Path

import jsonschema
import pytest

from preflightops import security_evidence as security

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"


def schema(name):
    return json.loads((SCHEMAS / f"security-{name}-v1.schema.json").read_text(encoding="utf-8"))


def source(filename="alerts.json", fmt="json"):
    return {"status": "success", "complete": True, "format": fmt, "file": filename}


def manifest(tmp_path, **sources):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"schema_version": "security-input-v1", "sources": sources}))
    return path


@pytest.mark.parametrize("location", ["report", "run", "invocation"])
def test_sarif_explicit_errors_override_success(tmp_path, location):
    invocation = {"executionSuccessful": True}
    run = {"tool": {"driver": {"name": "CodeQL"}}, "results": [], "invocations": [invocation]}
    report = {"version": "2.1.0", "runs": [run]}
    {"report": report, "run": run, "invocation": invocation}[location]["errors"] = ["private"]
    (tmp_path / "scan.sarif").write_text(json.dumps(report))
    data = security.evaluate_security(manifest(tmp_path, codeql=source("scan.sarif", "sarif")))
    assert data["sources"]["codeql"]["status"] == data["security_risk"] == "UNKNOWN"
    assert data["recommendation"] == "REVIEW"
    assert "private" not in security.serialize_security(data)


@pytest.mark.parametrize("count", ["ERROR", None, False, -1, 0.5])
def test_trivy_invalid_success_count_is_unknown(tmp_path, count):
    result = {"Target": "config", "MisconfSummary": {"Failures": 0, "Successes": count}}
    (tmp_path / "alerts.json").write_text(json.dumps({"SchemaVersion": 2, "Results": [result]}))
    data = security.evaluate_security(manifest(tmp_path, trivy=source()))
    assert data["sources"]["trivy"]["status"] == data["security_risk"] == "UNKNOWN"
    assert data["recommendation"] == "REVIEW"


def test_all_inputs_deterministic_sanitized_and_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a, **kw: pytest.fail("network"))
    sources = {}
    for name in ("codeql", "sarif"):
        run = {
            "tool": {"driver": {"name": "CodeQL" if name == "codeql" else "internal"}},
            "results": [{"level": "warning", "ruleId": "private", "message": {"text": "private"}}],
        }
        filename = name + ".sarif"
        (tmp_path / filename).write_text(json.dumps({"version": "2.1.0", "runs": [run]}))
        sources[name] = source(filename, "sarif")
    for name, data in {
        "dependabot": [{"number": 1, "state": "open", "security_advisory": {"severity": "high"}}],
        "trivy": {"SchemaVersion": 2, "Results": [{"Target": "private"}]},
        "gitleaks": [{"RuleID": "private", "File": "private", "Match": "private"}],
    }.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(data))
        sources[name] = source(f"{name}.json")
    path = manifest(tmp_path, **sources)
    jsonschema.validate(json.loads(path.read_text()), schema("input"))
    report = security.evaluate_security(path)
    jsonschema.validate(report, schema("report"))
    assert report["counts"] == {"CRITICAL": 1, "HIGH": 1, "MEDIUM": 2, "LOW": 0, "UNKNOWN": 0}
    assert report["evidence_confidence"] == "COMPLETE"
    assert report["recommendation"] == "BLOCK"
    assert report["human_decision"] == "NOT_RECORDED"
    assert report["sources"]["trivy"]["status"] == "CLEAR"
    serialized = security.serialize_security(report)
    assert "private" not in serialized and ".json" not in serialized
    again = security.evaluate_security(manifest(tmp_path, **dict(reversed(sources.items()))))
    assert security.serialize_security(again) == serialized


@pytest.mark.parametrize(
    "value",
    [
        "[]",
        "{}",
        '{"schema_version":"security-input-v1","sources":{}}',
        '{"schema_version":"security-input-v1","sources":{"private":1}}',
        '{"schema_version":"security-input-v1","sources":{"trivy":{},"trivy":{}}}',
        "private" * 3000,
    ],
)
def test_invalid_envelope_is_a_sanitized_error(tmp_path, value):
    path = tmp_path / "private"
    path.write_text(value)
    with pytest.raises(ValueError, match=r"^Invalid security manifest\.$"):
        security.evaluate_security(path)


@pytest.mark.parametrize(
    "entry,reason",
    [
        (None, "INVALID"),
        ({**source(), "extra": True}, "INVALID"),
        ({"status": "failed"}, "FAILED"),
        ({"status": "skipped"}, "INCOMPLETE"),
        ({**source(), "complete": 1}, "INCOMPLETE"),
        ({**source(), "complete": False}, "INCOMPLETE"),
        (source("../outside.json"), "INVALID"),
        (source("CON.json"), "INVALID"),
        (source("https://example.invalid"), "INVALID"),
        (source("absent.json"), "UNAVAILABLE"),
        (source("alerts.json", "sarif"), "INVALID"),
    ],
)
def test_incomplete_producer_cannot_reuse_clean_evidence(tmp_path, entry, reason):
    (tmp_path / "alerts.json").write_text("[]")
    report = security.evaluate_security(manifest(tmp_path, dependabot=entry))
    assert report["sources"]["dependabot"]["reason"] == reason
    assert report["security_risk"] == "UNKNOWN"
    assert report["recommendation"] == "REVIEW"
    assert report["evidence_confidence"] == "NONE"


@pytest.mark.parametrize(
    "content",
    [b"", b"\xff", b"[", b"[NaN]", b"[1e500]", b'[{"a":1,"a":2}]', b"[" * 5000, b"[]" + b" " * 512],
)
def test_untrusted_report_rejected(tmp_path, content, monkeypatch):
    monkeypatch.setattr(security, "MAX_REPORT_BYTES", 512)
    (tmp_path / "alerts.json").write_bytes(content)
    report = security.evaluate_security(manifest(tmp_path, gitleaks=source()))
    assert report["sources"]["gitleaks"]["reason"] == "INVALID"
    assert report["security_risk"] == "UNKNOWN"


def test_partial_coverage_preserves_critical(tmp_path):
    (tmp_path / "alerts.json").write_text('[{"RuleID":"sample","File":"private"}]')
    report = security.evaluate_security(
        manifest(tmp_path, gitleaks=source(), codeql={"status": "failed"})
    )
    assert report["evidence_confidence"] == "PARTIAL"
    assert report["security_risk"] == "CRITICAL"
    assert report["recommendation"] == "BLOCK"


def test_unrated_is_not_clean(tmp_path):
    run = {
        "tool": {"driver": {"name": "CodeQL"}},
        "results": [{"ruleId": "x", "message": {"text": "y"}}],
    }
    (tmp_path / "a.sarif").write_text(json.dumps({"runs": [run], "version": "2.1.0"}))
    report = security.evaluate_security(manifest(tmp_path, codeql=source("a.sarif", "sarif")))
    assert report["sources"]["codeql"]["reason"] == "UNRATED"
    assert report["security_risk"] == "UNKNOWN"


def test_one_empty_export_cannot_clear_two_producers(tmp_path):
    (tmp_path / "alerts.json").write_text("[]")
    path = manifest(tmp_path, dependabot=source(), gitleaks=source("Alerts.json"))
    with pytest.raises(ValueError, match="Invalid security manifest"):
        security.evaluate_security(path)


def test_clean_is_limited_to_requested_sources(tmp_path):
    (tmp_path / "alerts.json").write_text("[]")
    report = security.evaluate_security(manifest(tmp_path, dependabot=source()))
    assert list(report["sources"]) == ["dependabot"]
    assert report["security_risk"] == "NONE"
    assert report["recommendation"] == "NO_FINDINGS"
