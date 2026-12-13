"""Consumer review must evaluate data without executing the caller's repository."""

import re
import socket
from pathlib import Path

import pytest
import yaml

from scripts import consumer_check

ROOT = Path(__file__).resolve().parents[1]


def inputs(level="low"):
    return {
        "REVIEW_REVISION": "b" * 40,
        "REVIEW_SERVICES": f"examples/services-{level}-risk.yaml",
        "REVIEW_CHANGE": f"examples/change-{level}-risk.yaml",
    }


@pytest.mark.parametrize(
    ("level", "recommendation"), [("low", "PROCEED"), ("high", "REVIEW"), ("critical", "BLOCK")]
)
def test_advisory_summary_omits_operational_content(level, recommendation, monkeypatch):
    monkeypatch.setattr(socket, "create_connection", lambda *args: pytest.fail("network"))
    result = consumer_check.review(ROOT, inputs(level))
    assert recommendation in result and "b" * 40 in result
    assert "no approval" in result and "grafana" not in result and "CHG-" not in result
    assert "services, change" in result


@pytest.mark.parametrize(
    "path",
    [
        "",
        "../change.yaml",
        "/etc/test",
        r"C:\input",
        ".github/a.yml",
        "services/../x",
        "--help",
        "a\nb",
        "absent.yml",
    ],
)
def test_refuse_ambiguous_paths(path):
    with pytest.raises(ValueError):
        consumer_check.review(ROOT, {**inputs(), "REVIEW_CHANGE": path})


def test_fail_closed_on_unresolved_scanner_or_policy():
    for key in ("REVIEW_K8S", "REVIEW_MONITORS", "REVIEW_TERRAFORM_JSON", "REVIEW_POLICY"):
        with pytest.raises(ValueError):
            consumer_check.review(ROOT, {**inputs(), key: "unknown-input"})


def test_failed_check_cannot_publish_a_summary(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    for k, v in inputs().items():
        monkeypatch.setenv(k, v)
    assert consumer_check.main() == 2
    assert not (tmp_path / "summary").exists()
    assert str(tmp_path) not in capsys.readouterr().out


def test_no_secret_inheritance_and_separate_evaluator_checkout():
    text = (ROOT / ".github/workflows/read-only-review.yml").read_text(encoding="utf8")
    doc = yaml.load(text, Loader=yaml.BaseLoader)
    assert set(doc["on"]) == {"workflow_call"}
    assert "secrets" not in doc["on"]["workflow_call"]
    assert doc["permissions"] == {"contents": "read"}
    steps = doc["jobs"]["review"]["steps"]
    checkouts = [s["with"] for s in steps if "actions/checkout@" in s.get("uses", "")]
    assert [s["path"] for s in checkouts] == ["evaluator", "consumer"]
    assert all(s["persist-credentials"] == "false" for s in checkouts)
    assert checkouts[0]["ref"] == "${{ job.workflow_sha }}"
    assert checkouts[0]["repository"] == "${{ job.workflow_repository }}"
    assert all("inputs." not in s.get("run", "") for s in steps)
    assert "uv sync --locked --no-dev" in text and "python -I" in text
    assert not re.search("secrets[.]|upload-artifact|pull_request_target|write:", text)
