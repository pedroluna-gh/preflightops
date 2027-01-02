"""Keep the three documented CLI scenarios runnable from a clean checkout."""

import json
from pathlib import Path

import jsonschema
import pytest

from preflightops.cli import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "scenario, code, expected",
    [
        ("clear", 0, "NONE COMPLETE NO_FINDINGS"),
        ("review", 1, "UNKNOWN PARTIAL REVIEW"),
        ("block", 1, "CRITICAL PARTIAL BLOCK"),
    ],
)
def test_security_walkthrough(tmp_path, capsys, scenario, code, expected):
    source = ROOT / "examples/security-inputs" / f"{scenario}.json"
    target = tmp_path / "summary.json"
    schemas = ROOT / "schemas"
    jsonschema.validate(
        json.loads(source.read_bytes()),
        json.loads((schemas / "security-input-v1.schema.json").read_bytes()),
    )
    assert main(["security", "--manifest", str(source), "--output", str(target)]) == code
    assert capsys.readouterr() == (expected + "\n", "")
    report = json.loads(target.read_bytes())
    jsonschema.validate(
        report, json.loads((schemas / "security-report-v1.schema.json").read_bytes())
    )
    assert set(report["sources"]) == {"codeql", "dependabot", "gitleaks", "trivy", "sarif"}
    assert report["human_decision"] == "NOT_RECORDED"
    assert "sample.conf" not in target.read_text("utf-8")
