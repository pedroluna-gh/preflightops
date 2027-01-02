"""Exercise optional security evidence through the composite Action's actual Bash step."""

import json
from pathlib import Path

import pytest
from test_action_coverage import ACTION, BASH, IDENTITY, ROOT, STEPS, run_step
from test_security_evidence import manifest, source

from preflightops.security_evidence import evaluate_security, serialize_security

pytestmark = pytest.mark.skipif(not BASH, reason="Requires a native Bash shell")
OUTPUTS = {
    "security-report-path",
    "security-risk",
    "security-confidence",
    "security-recommendation",
}


def test_security_contract_is_optional_and_passed_as_data():
    spec = ACTION["inputs"]["security-manifest"]
    assert spec["required"] is False and spec["default"] == ""
    assert STEPS["assess"]["env"]["PFO_SECURITY_MANIFEST"] == "${{ inputs.security-manifest }}"
    assert "inputs.security-manifest" not in STEPS["assess"]["run"]
    for key in OUTPUTS:
        assert ACTION["outputs"][key]["value"] == "${{ steps.assess.outputs." + key + " }}"


def test_security_omission_does_not_claim_a_clean_scan(tmp_path):
    proc, outputs = run_step(tmp_path)
    assert proc.returncode == 0 and outputs["risk-level"] == "LOW"
    assert OUTPUTS.isdisjoint(outputs)


@pytest.fixture
def evidence(tmp_path):
    private = tmp_path / "canary exports"
    private.mkdir()
    runner = tmp_path / "runner temp"
    runner.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    path = manifest(private, dependabot=source())
    (private / "alerts.json").write_text("[]", encoding="utf-8")
    env = {
        "PFO_SECURITY_MANIFEST": path.as_posix(),
        "PFO_FAIL_ON": "none",
        "RUNNER_TEMP": runner.as_posix(),
    }
    return workspace, path, env


def assert_private(proc, workspace):
    assert b"canary" not in proc.stdout + proc.stderr
    for file in workspace.iterdir():
        if file.is_file():
            assert b"canary" not in file.read_bytes()


@pytest.mark.parametrize(
    ("case", "risk", "confidence", "recommendation", "exit_code"),
    [
        ("clear", "NONE", "COMPLETE", "NO_FINDINGS", 0),
        ("alert", "HIGH", "COMPLETE", "REVIEW", 1),
        ("partial", "CRITICAL", "PARTIAL", "BLOCK", 1),
        ("failed", "UNKNOWN", "NONE", "REVIEW", 1),
        ("malformed", "UNKNOWN", "NONE", "REVIEW", 1),
    ],
)
def test_security_gate_is_independent_of_operational_threshold(
    evidence, case, risk, confidence, recommendation, exit_code
):
    workspace, path, env = evidence
    alerts = path.parent / "alerts.json"
    if case == "alert":
        alert = {"number": 1, "state": "open", "security_advisory": {"severity": "high"}}
        alerts.write_text(json.dumps([alert]), encoding="utf-8")
    elif case == "partial":
        manifest(path.parent, gitleaks=source(), codeql={"status": "failed"})
        alerts.write_text(
            '[{"RuleID":"canary","File":"canary","Match":"canary"}]', encoding="utf-8"
        )
    elif case == "failed":
        manifest(path.parent, trivy={"status": "failed"})
    elif case == "malformed":
        alerts.write_text("canary", encoding="utf-8")
    proc, outputs = run_step(workspace, **env)
    assert proc.returncode == exit_code, proc.stderr
    assert outputs["risk-level"] == "LOW" and outputs["risk-score"] == "0"
    operational = json.loads((workspace / outputs["json-report-path"]).read_bytes())
    assert operational["risk_level"] == "LOW" and "security_risk" not in operational
    assert outputs["security-risk"] == risk
    assert outputs["security-confidence"] == confidence
    assert outputs["security-recommendation"] == recommendation
    summary = Path(outputs["security-report-path"])
    assert summary.resolve().is_relative_to(Path(env["RUNNER_TEMP"]).resolve())
    payload = summary.read_bytes()
    assert payload == serialize_security(evaluate_security(path)).encode()
    assert json.loads(payload)["human_decision"] == "NOT_RECORDED"
    assert b"canary" not in payload
    assert_private(proc, workspace)


def test_all_five_producers_use_fresh_summary_paths_and_reproducible_content(evidence):
    workspace, path, env = evidence
    sources = {"dependabot": source(), "gitleaks": source("leaks.json"), "trivy": source("t.json")}
    (path.parent / "leaks.json").write_text("[]", encoding="utf-8")
    trivy = {"SchemaVersion": 2, "Results": [{"Target": "canary"}]}
    (path.parent / "t.json").write_text(json.dumps(trivy), encoding="utf-8")
    for name, driver in (("codeql", "CodeQL"), ("sarif", "canary")):
        run = {"tool": {"driver": {"name": driver}}, "results": []}
        filename = f"{name}.sarif"
        (path.parent / filename).write_text(
            json.dumps({"version": "2.1.0", "runs": [run]}), encoding="utf-8"
        )
        sources[name] = source(filename, "sarif")
    manifest(path.parent, **sources)
    reports = []
    for _ in range(2):
        proc, outputs = run_step(workspace, **env)
        assert proc.returncode == 0
        assert_private(proc, workspace)
        reports.append(Path(outputs["security-report-path"]))
    assert reports[0].parent != reports[1].parent
    payload = reports[0].read_bytes()
    assert payload == reports[1].read_bytes() and b"canary" not in payload
    assert set(json.loads(payload)["sources"]) == set(sources)


def test_clean_security_cannot_override_critical_operational_risk(evidence):
    workspace, _, env = evidence
    env["PFO_FAIL_ON"] = "critical"
    env["PFO_TERRAFORM"] = (ROOT / "examples/terraform-critical.txt").as_posix()
    proc, outputs = run_step(workspace, **env)
    assert proc.returncode == 1
    assert outputs["risk-level"] == "CRITICAL"
    assert outputs["security-recommendation"] == "NO_FINDINGS"


@pytest.mark.parametrize("missing", ["", "missing.json", "missing/input.json"])
def test_invalid_manifest_has_no_public_result(evidence, missing):
    workspace, path, env = evidence
    if missing:
        env["PFO_SECURITY_MANIFEST"] = (path.parent / missing).as_posix()
    else:
        path.write_text('{"canary":"invalid"}', encoding="utf-8")
    proc, outputs = run_step(workspace, **env)
    assert proc.returncode == 2 and not outputs
    assert_private(proc, workspace)


@pytest.mark.parametrize(
    "conflict",
    [
        {**IDENTITY, "PFO_OBSERVE_ONLY": "true"},
        {"PFO_JIRA": "https://example.invalid", "PFO_ASSUME_YES": "true"},
        {"PFO_SERVICENOW": "https://example.invalid", "PFO_ASSUME_YES": "true"},
    ],
)
def test_conflicting_modes_are_rejected_before_any_delivery(evidence, conflict):
    workspace, _, env = evidence
    proc, outputs = run_step(
        workspace, stub="preflightops() { touch called; return 2; }", **env, **conflict
    )
    assert proc.returncode == 2 and not outputs
    assert not (workspace / "called").exists()
    assert_private(proc, workspace)


@pytest.mark.parametrize(
    ("key", "filename"),
    [("PFO_JSON", "alerts.json"), ("PFO_OUTPUT", "new.md"), ("PFO_HTML", "manifest.json")],
)
def test_operational_reports_cannot_overwrite_private_evidence(evidence, key, filename):
    workspace, path, env = evidence
    original = {p.name: p.read_bytes() for p in path.parent.iterdir()}
    env[key] = (path.parent / filename).as_posix()
    proc, outputs = run_step(workspace, **env)
    assert proc.returncode == 2 and not outputs
    assert original == {p.name: p.read_bytes() for p in path.parent.iterdir()}
    assert_private(proc, workspace)


@pytest.mark.parametrize("status", [0, 1, 2])
def test_security_cli_disagreement_never_reuses_a_clean_summary(evidence, status):
    workspace, _, env = evidence
    stub = """
    preflightops() {
        if [ "$1" = security ]; then
            python -m preflightops.cli "$@" >/dev/null || return 2
            if [ "$CLI_STATUS" = 0 ]; then
                echo "UNKNOWN NONE REVIEW"
            else
                echo "NONE COMPLETE NO_FINDINGS"
            fi
            return "$CLI_STATUS"
        fi
        python -m preflightops.cli "$@"
    }
    """
    proc, outputs = run_step(workspace, stub=stub, CLI_STATUS=str(status), **env)
    assert proc.returncode == 2 and not outputs
    assert_private(proc, workspace)
