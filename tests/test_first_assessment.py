"""First-run contract handoff and observation privacy with no CI services."""

import json
import socket
from pathlib import Path

import pytest

from preflightops import cli
from preflightops.assessment import validate_assessment_v1
from scripts.pilot_observation import first_signal

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_private_input_error_does_not_echo_content(tmp_path, capsys):
    sample = tmp_path / "sensitive.yaml"
    sample.write_text("private-sample: [\n", encoding="utf8")
    args = [
        *inputs("low"),
        "--change",
        str(sample),
        "--observe-only",
        "--assessment-output",
        str(tmp_path / "new.json"),
    ]
    assert cli.main(args) == 2
    captured = capsys.readouterr()
    assert not captured.out and captured.err == "Private assessment unavailable.\n"
    assert not (tmp_path / "new.json").exists()


def inputs(level):
    return [
        "--services",
        str(EXAMPLES / f"services-{level}-risk.yaml"),
        "--change",
        str(EXAMPLES / f"change-{level}-risk.yaml"),
        "--assessment-change-id",
        "case-427",
        "--governance-at",
        "2026-12-13T12:00:00Z",
    ]


@pytest.mark.parametrize(
    ("level", "signal", "action"),
    [("low", "clear", "PROCEED"), ("high", "flagged", "REVIEW"), ("critical", "flagged", "BLOCK")],
)
def test_first_run_is_bound_private_stable_and_consumable(
    level, signal, action, tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: pytest.fail("network"))
    args = inputs(level)
    private = tmp_path / "private.json"
    assert cli.main([*args, "--assessment-output", str(private), "--observe-only"]) == 0
    captured = capsys.readouterr()
    assert not captured.out and not captured.err
    assert list(tmp_path.iterdir()) == [private]
    data = private.read_bytes()
    assert data.endswith(b"\n") and b"\r" not in data
    assert b"grafana.example.com" not in data and b"payments-core" not in data
    contract = json.loads(data)
    validate_assessment_v1(contract)
    assert first_signal(contract) == (signal, action)
    assert not contract["recommendation"]["grants_approval"]
    assert cli.main(
        [*args, "--assessment-output", "first.json", "--json-output", "legacy.json"]
    ) == (1 if level == "critical" else 0)
    assert (tmp_path / "first.json").read_bytes() == data
    assert (tmp_path / "report.md").is_file()
    assert first_signal(json.loads((tmp_path / "legacy.json").read_bytes())) == ("unknown", None)
    assert cli.main([*args, "--assessment-output", str(private), "--observe-only"]) == 2
    assert private.read_bytes() == data


@pytest.mark.parametrize(
    "extra",
    [
        ["--output", "public.md"],
        ["--json-output", "public.json"],
        ["--ticket-output", "ticket.md"],
        ["--jira", "https://example.atlassian.net", "--yes"],
        ["--servicenow", "https://example.service-now.com", "--yes"],
        ["--telemetry-output", "trace.json"],
        ["--assessment-change-id", "alias with spaces"],
        ["--assessment-github-context"],
    ],
)
def test_observation_rejects_disclosure_or_incomplete_context(extra, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr(cli, "push_to_jira", lambda *a: pytest.fail("delivery"))
    monkeypatch.setattr(cli, "push_to_servicenow", lambda *a: pytest.fail("delivery"))
    args = [*inputs("low"), "--observe-only", "--assessment-output", "first.json", *extra]
    assert cli.main(args) == 2
    assert not list(tmp_path.iterdir())


def test_output_collision_and_implicit_alias_are_rejected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = inputs("low")
    assert cli.main([*args, "--assessment-output", "report.md"]) == 2
    assert cli.main([*args[:4], "--assessment-output", "contract.json"]) == 2
    assert cli.main([*args, "--observe-only"]) == 2
    assert not list(tmp_path.iterdir())
