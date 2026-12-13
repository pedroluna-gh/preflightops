"""Run the composite Action's Bash steps offline with the actual Python CLI."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from preflightops.evidence import verify_evidence_v2

ROOT = Path(__file__).resolve().parents[1]
ACTION = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
STEPS = {step["id"]: step for step in ACTION["runs"]["steps"] if "id" in step}
# Windows' default bash.exe can be a WSL launcher. Opt in with a native Bash path.
BASH = os.environ.get("PREFLIGHTOPS_TEST_BASH", "" if os.name == "nt" else "/bin/bash")
pytestmark = pytest.mark.skipif(not BASH, reason="Requires a native Bash shell")


def run_step(tmp_path, step_id="assess", *, stub="", **env):
    step = STEPS[step_id]
    output = tmp_path / f"{step_id}.out"
    defaults = {key: "" for key in step["env"]}
    if step_id == "assess":
        defaults.update(
            PFO_SERVICES=(ROOT / "examples/services-low-risk.yaml").as_posix(),
            PFO_CHANGE=(ROOT / "examples/change-low-risk.yaml").as_posix(),
            PFO_OUTPUT="report.md",
            PFO_JSON="report.json",
            PFO_FAIL_ON=ACTION["inputs"]["fail-on"]["default"],
        )
    else:
        defaults["PFO_AUTO_DETECT"] = ACTION["inputs"]["auto-detect-changes"]["default"]
    shell = """
    python() { "$ACTION_PYTHON" "$@"; }
    preflightops() { python -m preflightops.cli "$@"; }
    """
    # Keep the subprocess isolated from runner secrets, GitHub events and Bash profiles.
    process = subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", "-s"],
        input=(shell + stub + "\n" + step["run"]).encode(),
        cwd=tmp_path,
        env={
            **{k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP") if k in os.environ},
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "ACTION_PYTHON": Path(sys.executable).as_posix(),
            "GITHUB_WORKSPACE": tmp_path.as_posix(),
            "GITHUB_EVENT_NAME": "pull_request",
            "RUNNER_TEMP": tmp_path.as_posix(),
            "GITHUB_OUTPUT": output.as_posix(),
            **defaults,
            **env,
        },
        capture_output=True,
        timeout=30,
    )
    lines = output.read_text(encoding="utf-8").splitlines() if output.exists() else []
    return process, dict(line.split("=", 1) for line in lines)


@pytest.mark.parametrize(
    "key",
    [
        "PFO_TERRAFORM",
        "PFO_TERRAFORM_JSON",
        "PFO_K8S",
        "PFO_MONITORS",
        "PFO_CHANGED_FILES",
        "PFO_POLICY_PUBLIC_KEY",
        "PFO_WAIVER",
        "PFO_WAIVER_PUBLIC_KEY",
        "PFO_TICKET_TEMPLATE",
        "PFO_SERVICENOW_MAPPING",
        "PFO_ASSESSMENT_CONTRACT",
    ],
)
def test_missing_path_aborts_before_cli_even_in_advisory_mode(tmp_path, key):
    proc, outputs = run_step(
        tmp_path,
        stub="preflightops() { touch called; return 2; }",
        PFO_FAIL_ON="none",
        **{key: "private-name.yaml"},
    )
    assert proc.returncode == 2
    assert b"::error::" in proc.stdout and b"private-name" not in proc.stdout
    assert not outputs and not (tmp_path / "called").exists()


@pytest.mark.parametrize("key", ["PFO_TERRAFORM", "PFO_TERRAFORM_JSON", "PFO_K8S", "PFO_MONITORS"])
def test_empty_scanner_file_is_not_an_omission(tmp_path, key):
    (tmp_path / "empty").touch()
    proc, outputs = run_step(tmp_path, **{key: "empty"})
    assert proc.returncode == 2 and not outputs
    assert not (tmp_path / "report.md").exists()


def test_omitted_inputs_preserve_legacy_outputs(tmp_path):
    proc, outputs = run_step(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert outputs["risk-level"] == "LOW"
    assert outputs["risk-score"] == "0"
    assert outputs["scanner-scope"] == ""
    assert outputs["monitor-scope-unknown"] == "false"
    assert set(json.loads(outputs["scanner-coverage"]).values()) == {"not-requested"}
    assert (tmp_path / outputs["json-report-path"]).is_file()


@pytest.mark.parametrize(("threshold", "code"), [("critical", 1), ("none", 0)])
def test_indeterminate_monitoring_is_never_presented_as_a_pass(tmp_path, threshold, code):
    proc, outputs = run_step(tmp_path, PFO_POLICY="travel", PFO_FAIL_ON=threshold)
    assert proc.returncode == code, proc.stderr
    assert outputs["risk-level"] == "LOW"
    assert outputs["monitor-scope-unknown"] == "true"
    assert b"Monitoring scope is unknown" in proc.stdout
    assert "Do not proceed" in (tmp_path / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("threshold", "code"), [("critical", 1), ("NONE", 0)])
def test_explicit_inputs_are_assessed_and_gate_still_applies(tmp_path, threshold, code):
    examples = ROOT / "examples"
    proc, outputs = run_step(
        tmp_path,
        PFO_TERRAFORM=(examples / "terraform-critical.txt").as_posix(),
        PFO_TERRAFORM_JSON=(examples / "tfplan.json").as_posix(),
        PFO_K8S=(examples / "k8s-risk.yaml").as_posix(),
        PFO_MONITORS=(examples / "monitors.yaml").as_posix(),
        PFO_FAIL_ON=threshold,
    )
    assert proc.returncode == code, proc.stderr
    assert outputs["risk-level"] == "CRITICAL"
    assert json.loads(outputs["scanner-coverage"]) == {
        name: "explicit" for name in ("terraform", "terraform-json", "k8s", "monitors")
    }


def test_scope_distinguishes_inferred_names_and_selected_evidence(tmp_path):
    manifest = tmp_path / "manifest.txt"
    manifest.write_text("infra/main.tf\nk8s/app.yaml\n", encoding="utf-8")
    (tmp_path / "k8s").mkdir()
    (tmp_path / "k8s/app.yaml").write_bytes((ROOT / "examples/k8s-risk.yaml").read_bytes())
    proc, outputs = run_step(tmp_path, PFO_CHANGED_FILES=manifest.name, PFO_FAIL_ON="none")
    assert proc.returncode == 0, proc.stderr
    assert outputs["scanner-scope"] == "terraform,kubernetes"
    assert json.loads(outputs["scanner-coverage"]) == {
        "terraform": "not-requested",
        "terraform-json": "inferred-only",
        "k8s": "automatic",
        "monitors": "not-requested",
    }


@pytest.mark.parametrize(
    "env",
    [
        {"PFO_FAIL_ON": "hihg"},
        {"PFO_EVIDENCE_V1": "legacy.json"},
        {"PFO_ASSESSMENT_REPORT_JSON": "assessment.json"},
        {"PFO_ASSESSMENT_CONTRACT": "contract.json"},
    ],
)
def test_inconsistent_configuration_aborts_before_cli(tmp_path, env):
    (tmp_path / "contract.json").write_text("{}", encoding="utf-8")
    proc, outputs = run_step(tmp_path, **env)
    assert proc.returncode == 2 and not outputs
    assert not (tmp_path / "report.md").exists()


@pytest.mark.parametrize(
    ("status", "level"),
    [(2, "LOW"), (127, "LOW"), (0, "UNKNOWN"), (0, "ERROR"), (0, "CRITICAL"), (1, "LOW")],
)
def test_untrusted_exit_or_level_cannot_pass_with_existing_json(tmp_path, status, level):
    (tmp_path / "report.json").write_text(
        json.dumps({"risk_level": level, "risk_score": 0}), encoding="utf-8"
    )
    proc, outputs = run_step(
        tmp_path,
        stub='preflightops() { return "$CLI_STATUS"; }',
        CLI_STATUS=str(status),
        PFO_FAIL_ON="none",
    )
    assert proc.returncode == 2 and not outputs


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"PFO_AUTO_DETECT": "false"}, "disabled"),
        ({"GITHUB_EVENT_NAME": "push"}, "not-applicable"),
        ({"PFO_CHANGED_FILES": "changed.txt"}, "provided"),
        ({}, "unavailable"),
    ],
)
def test_detection_status_records_degraded_scope_without_network(tmp_path, env, expected):
    (tmp_path / "changed.txt").touch()
    proc, outputs = run_step(tmp_path, "changes", stub="python() { return 1; }", **env)
    assert proc.returncode == 0
    assert outputs["detection"] == expected
    assert (b"::warning::" in proc.stdout) == (expected == "unavailable")
    assert outputs["path"] == env.get("PFO_CHANGED_FILES", "")


def test_missing_manifest_fails_before_detection(tmp_path):
    proc, outputs = run_step(
        tmp_path, "changes", stub="python() { return 1; }", PFO_CHANGED_FILES="missing.txt"
    )
    assert proc.returncode == 2 and not outputs


IDENTITY = {
    "GITHUB_REPOSITORY": "team/service",
    "GITHUB_WORKFLOW": "private-review",
    "GITHUB_SHA": "a" * 40,
    "GITHUB_RUN_ID": "375",
    "GITHUB_RUN_ATTEMPT": "1",
    "PFO_ASSESSMENT_OUTPUT": "assessment.json",
}


def test_action_observation_does_not_reveal_a_critical_result(tmp_path):
    proc, outputs = run_step(
        tmp_path,
        **IDENTITY,
        PFO_OBSERVE_ONLY="true",
        PFO_TERRAFORM=(ROOT / "examples/terraform-critical.txt").as_posix(),
        PFO_GITHUB_COMMENT="comment.md",
    )
    assert proc.returncode == 0, proc.stderr
    assert not proc.stdout and not proc.stderr
    assert outputs == {"assessment-contract-path": "assessment.json"}
    assert {p.name for p in tmp_path.iterdir()} == {"assess.out", "assessment.json"}
    doc = json.loads((tmp_path / "assessment.json").read_bytes())
    assert doc["recommendation"]["action"] == "BLOCK"
    assert doc["context"]["commit"] == "a" * 40
    assert doc["change_id"] == "run-375"


def test_action_can_render_the_exact_first_assessment(tmp_path):
    proc, outputs = run_step(tmp_path, **IDENTITY, PFO_ASSESSMENT_REPORT_JSON="review.json")
    assert proc.returncode == 0, proc.stderr
    contract = json.loads((tmp_path / outputs["assessment-contract-path"]).read_bytes())
    rendered = (tmp_path / "review.json").read_text(encoding="utf-8")
    assert contract["assessment_id"] in rendered
    assert outputs["json-report-path"] == "report.json"


@pytest.mark.parametrize("destination", ["PFO_JIRA", "PFO_SERVICENOW"])
@pytest.mark.parametrize("binding", ["PFO_ASSESSMENT_OUTPUT", "PFO_EVIDENCE_V2"])
def test_signing_and_delivery_cannot_be_combined(tmp_path, destination, binding):
    proc, outputs = run_step(
        tmp_path,
        stub="preflightops() { echo called > invoked; }",
        **{destination: "https://example.com", binding: "first.json", "PFO_ASSUME_YES": "true"},
    )
    assert proc.returncode == 2 and not outputs
    assert not (tmp_path / "invoked").exists()


@pytest.mark.parametrize(
    "destination",
    ["./assessment.json", "report.json", "review.json", "assess.out", "change.yml", "path\noutput"],
)
def test_bound_outputs_are_disjoint_before_running(tmp_path, destination):
    (tmp_path / "change.yml").write_bytes(b"private")
    proc, outputs = run_step(
        tmp_path,
        **IDENTITY,
        PFO_EVIDENCE_V2=destination,
        PFO_ASSESSMENT_REPORT_JSON="review.json",
        PFO_CHANGE="change.yml",
    )
    assert proc.returncode == 2 and not outputs
    assert b"distinct" in proc.stdout
    assert (tmp_path / "change.yml").read_bytes() == b"private"
    assert not (tmp_path / "assessment.json").exists()


def test_action_signs_exact_first_assessment_and_report(tmp_path):
    key = Ed25519PrivateKey.generate()
    secret = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    proc, outputs = run_step(
        tmp_path,
        **IDENTITY,
        PFO_EVIDENCE_V2="signed.json",
        PFO_EVIDENCE_CLASSIFICATION="internal",
        PFO_ASSESSMENT_REPORT_JSON="review.json",
        PFO_ASSESSMENT_AUTOMATION_DETAILS="true",
        PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY=secret.decode(),
    )
    assert secret.splitlines()[1] not in proc.stdout + proc.stderr
    assert proc.returncode == 0, proc.stderr
    envelope = json.loads((tmp_path / outputs["evidence-v2-path"]).read_bytes())
    result = verify_evidence_v2(
        envelope,
        public_key=key.public_key(),
        expected_change_id="run-375",
        max_age_seconds=3600,
        expected_inputs={
            "assessment-contract": (tmp_path / "assessment.json").read_bytes(),
            "assessment-report-json": (tmp_path / "review.json").read_bytes(),
        },
    )
    assert result["valid"] and result["checks"]["assessment_binding"], result["checks"]


def test_detected_manifest_is_handed_to_cli_without_network(tmp_path):
    (tmp_path / "tfplan.json").write_bytes((ROOT / "examples/tfplan.json").read_bytes())
    proc, changes = run_step(tmp_path, "changes", stub='python() { echo tfplan.json > "$4"; }')
    assert proc.returncode == 0 and changes["detection"] == "detected"
    proc, outputs = run_step(tmp_path, PFO_CHANGED_FILES=changes["path"], PFO_FAIL_ON="none")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(outputs["scanner-coverage"])["terraform-json"] == "automatic"
    assert (
        ACTION["outputs"]["change-detection"]["value"] == "${{ steps.changes.outputs.detection }}"
    )
    assert (
        ACTION["outputs"]["scanner-coverage"]["value"]
        == "${{ steps.assess.outputs.scanner-coverage }}"
    )
