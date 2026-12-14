"""Contracts for the enterprise governance and secure release baseline."""

import re
import subprocess
import sys
from pathlib import Path

import yaml

from preflightops import __version__

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
EXTERNAL_USE = re.compile(r"^\s*uses:\s+([^./\s][^@\s]*)@([^\s#]+)", re.MULTILINE)
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


def _load(name: str) -> dict:
    with (WORKFLOWS / name).open(encoding="utf-8") as handle:
        return yaml.load(handle, Loader=yaml.BaseLoader)


def test_all_external_actions_are_immutable():
    surfaces = [ROOT / "action.yml", *WORKFLOWS.glob("*.yml")]
    found = []
    for path in surfaces:
        text = path.read_text(encoding="utf-8")
        if path.parent == WORKFLOWS:
            assert not re.search(r"^\s*pull_request_target\s*:", text, re.MULTILINE)
        for action, ref in EXTERNAL_USE.findall(text):
            found.append((path.name, action))
            assert FULL_SHA.fullmatch(ref), f"{path}: {action}@{ref} is not pinned"
    assert found


def test_security_workflow_is_least_privilege_and_fail_closed():
    workflow = _load("security.yml")
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["jobs"]["codeql"]["permissions"]["security-events"] == "write"
    dependency = workflow["jobs"]["dependency-review"]
    assert dependency["if"] == "${{ github.event_name == 'pull_request' }}"
    step = next(
        s for s in dependency["steps"] if s["name"] == "Reject vulnerable dependency changes"
    )
    assert step["with"]["fail-on-severity"] == "high"
    assert all(
        "continue-on-error" not in step
        for job in workflow["jobs"].values()
        for step in job["steps"]
    )


def test_release_tag_check_runs_before_dependencies_and_requires_exact_version(tmp_path):
    steps = _load("release.yml")["jobs"]["build-attest-release"]["steps"]
    names = [step["name"] for step in steps]
    index = names.index("Verify tag matches package version")
    assert index < names.index("Install frozen build environment")
    step = steps[index]
    assert step["shell"] == "python -I -S {0}"
    script = tmp_path / "verify_tag.py"
    script.write_text(step["run"], encoding="utf-8")
    for tag in (f"v{__version__}", __version__, f"v{__version__}rc1", "v0.0.0"):
        result = subprocess.run(
            [sys.executable, "-I", "-S", str(script)],
            cwd=ROOT,
            env={"GITHUB_REF_NAME": tag},
            capture_output=True,
            text=True,
        )
        if tag == f"v{__version__}":
            assert result.returncode == 0, result.stderr
        else:
            assert result.returncode != 0
            assert "Release tag does not match" in result.stderr


def test_release_builds_reproducibly_and_attests_exact_bundle():
    workflow = _load("release.yml")
    job = workflow["jobs"]["build-attest-release"]
    assert job["needs"] == "dependency-audit"
    assert job["environment"] == "release"
    assert job["permissions"] == {
        "contents": "write",
        "id-token": "write",
        "attestations": "write",
    }
    text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    assert text.count("scripts/release_build.py --output dist --epoch 1704067200") == 1
    assert "anchore/sbom-action@" in text
    assert "actions/attest@" in text
    assert "scripts/release_bundle.py create dist" in text
    assert "scripts/release_bundle.py verify dist" in text
    assert "gh release create" in text
    steps = job["steps"]
    names = [step["name"] for step in steps]
    approval = names.index("Require current license approval before publishing")
    publish = names.index("Publish GitHub release from the verified bundle")
    assert approval < publish
    assert "--publishing" in steps[approval]["run"]
    assert "continue-on-error" not in steps[approval]


def test_release_audits_every_supported_python_before_publish():
    workflow = _load("release.yml")
    audit = workflow["jobs"]["dependency-audit"]
    assert set(audit["strategy"]["matrix"]["python"]) == {"3.11", "3.12", "3.13"}
    steps = {step["name"]: step for step in audit["steps"]}
    export = steps["Export runtime and toolchain dependencies for Python ${{ matrix.python }}"][
        "run"
    ]
    assert '--python "${{ matrix.python }}"' in export
    assert "--all-groups --all-extras" in export
    audit_run = steps["Audit runtime and toolchain dependencies for Python ${{ matrix.python }}"][
        "run"
    ]
    assert audit_run.count("pip-audit") == 2


def test_release_smokes_exact_wheel_before_attestation_and_publication():
    steps = _load("release.yml")["jobs"]["build-attest-release"]["steps"]
    names = [step["name"] for step in steps]
    smoke_name = "Test clean release wheel and risk exit contracts"
    assert names.index("Validate distributions") < names.index(smoke_name)
    assert names.index(smoke_name) < names.index("Attest release artifacts")
    assert names.index(smoke_name) < names.index("Publish GitHub release from the verified bundle")
    smoke = steps[names.index(smoke_name)]
    assert "scripts/package_smoke.py --requirements .runtime-requirements.txt dist" in smoke["run"]
    assert "continue-on-error" not in smoke
    assert names.index("Verify exact release bundle offline") < names.index(
        "Attest release artifacts"
    )


def test_fuzzing_workflow_is_bounded_pinned_and_least_privilege():
    workflow = _load("fuzzing.yml")
    job = workflow["jobs"]["clusterfuzzlite"]
    assert workflow["permissions"] == "read-all"
    assert job["permissions"] == {
        "contents": "read",
        "security-events": "write",
    }
    assert job["timeout-minutes"] == "25"
    assert "head.repo.full_name == github.repository" in job["if"]
    actions = [step["uses"] for step in job["steps"]]
    assert all(FULL_SHA.fullmatch(action.rsplit("@", 1)[1]) for action in actions)
    run = next(step for step in job["steps"] if step["name"] == "Run fuzz targets")
    assert run["with"]["output-sarif"] == "true"
    assert run["with"]["mode"] == (
        "${{ github.event_name == 'pull_request' && 'code-change' || 'batch' }}"
    )


def test_clusterfuzzlite_python_contract_exists():
    project = yaml.safe_load((ROOT / ".clusterfuzzlite" / "project.yaml").read_text())
    dockerfile = (ROOT / ".clusterfuzzlite" / "Dockerfile").read_text()
    build = (ROOT / ".clusterfuzzlite" / "build.sh").read_text()
    requirements = ROOT / ".clusterfuzzlite" / "requirements.lock"
    target = (ROOT / "fuzz" / "preflightops_fuzzer.py").read_text()
    assert project == {"language": "python"}
    assert re.search(r"base-builder-python@sha256:[0-9a-f]{64}", dockerfile)
    assert requirements.is_file()
    assert "--require-hashes" in build
    assert "requirements.lock" in build
    assert "pip3 install --no-cache-dir ." not in build
    assert "--hash=sha256:" in requirements.read_text(encoding="utf-8")
    assert "pyinstaller" in build
    assert "atheris.Setup" in target
    assert "validate_instance_url" in target
    assert "load_mapping" in target
    assert "validate_monitoring_evidence" in target


def test_enterprise_governance_artifacts_exist():
    required = [
        ROOT / ".github" / "CODEOWNERS",
        ROOT / ".github" / "dependabot.yml",
        ROOT / ".github" / "pull_request_template.md",
        ROOT / "docs" / "ENTERPRISE_GOVERNANCE.md",
        ROOT / "docs" / "THREAT_MODEL.md",
        ROOT / "docs" / "DATA_GOVERNANCE.md",
        ROOT / "docs" / "ENTERPRISE_DOD.md",
        ROOT / "docs" / "RELEASE_MANAGEMENT.md",
    ]
    assert all(path.is_file() and path.stat().st_size > 200 for path in required)


def test_cab_boundary_is_explicit_in_governance():
    text = (ROOT / "docs" / "ENTERPRISE_GOVERNANCE.md").read_text(encoding="utf-8")
    for prohibited in ("approval", "assignment", "scheduling", "state transitions", "closure"):
        assert prohibited in text
