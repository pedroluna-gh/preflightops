"""Exercise the exact runner step against synthetic metadata without network access."""

import json
import runpy
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/pillow-watch.yml"
CONFIG = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
JOB = CONFIG["jobs"]["check"]
ENDPOINT = "https://pypi.org/pypi/pillow/json"
WHEEL = "pillow-13.1.0-cp312-cp312-win_amd64.whl"


def artifact(name=WHEEL, kind="bdist_wheel", **changes):
    return {
        "filename": name,
        "packagetype": kind,
        "url": f"https://files.pythonhosted.org/packages/{name}",
        "digests": {"sha256": "a" * 64},
        "yanked": False,
        **changes,
    }


def project(files, target="13.1.0"):
    return {"info": {"name": "Pillow"}, "releases": {target: files}}


def test_watch_has_no_write_permissions_or_checkout():
    assert CONFIG["on"]["schedule"] == [{"cron": "0 9 * * *", "timezone": "America/Montevideo"}]
    assert set(CONFIG["on"]) == {"schedule", "workflow_dispatch", "pull_request"}
    assert CONFIG["permissions"] == {}
    assert set(CONFIG["jobs"]) == {"check"}
    assert JOB["runs-on"] == "ubuntu-24.04" and JOB["timeout-minutes"] == "3"
    assert "permissions" not in JOB
    assert len(JOB["steps"]) == 1
    assert JOB["steps"][0]["shell"] == "python3 -I -S {0}"
    assert "secrets." not in WORKFLOW.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("payload", "state"),
    [
        (project([artifact()]), "AVAILABLE"),
        (project([artifact(yanked=True), artifact()]), "AVAILABLE"),
        (project([artifact("pillow-13.1.0.tar.gz", "sdist")]), "AVAILABLE"),
        (project([artifact(yanked=True)]), "YANKED"),
        (project([], "13.1.0rc1"), "WAITING"),
        (project([], "13.0.0"), "WAITING"),
        (project([]), "WAITING"),
        ({"info": {"name": "unrelated"}, "releases": {"13.1.0": []}}, "UNKNOWN"),
        (project([artifact(name="pillow-13.0.0.tar.gz")]), "UNKNOWN"),
        (project([artifact(url="https://example.invalid/missing")]), "UNKNOWN"),
        (project([artifact(yanked=0)]), "UNKNOWN"),
        (project([artifact(digests={})]), "UNKNOWN"),
        (project(None), "UNKNOWN"),
        (b"private-response", "UNKNOWN"),
        pytest.param(b"x" * (8 * 1024 * 1024 + 1), "UNKNOWN", id="oversized"),
        (TimeoutError("private-response"), "UNKNOWN"),
        (503, "UNKNOWN"),
    ],
)
def test_release_metadata(tmp_path, monkeypatch, capsys, payload, state):
    output, summary = tmp_path / "out", tmp_path / "summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    with patch("urllib.request.urlopen") as fetch:
        response = MagicMock()
        response.status = 503 if payload == 503 else 200
        response.geturl.return_value = ENDPOINT
        fetch.return_value.__enter__.return_value = response
        if isinstance(payload, Exception):
            fetch.side_effect = payload
        else:
            response.read.return_value = (
                payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            )
        script = tmp_path / "check.py"
        script.write_text(JOB["steps"][0]["run"], encoding="utf-8")
        if state == "UNKNOWN":
            with pytest.raises(SystemExit) as stop:
                runpy.run_path(str(script))
            assert stop.value.code == 1
        else:
            runpy.run_path(str(script))
    fetch.assert_called_once()
    assert fetch.call_args.args[0].full_url == ENDPOINT
    assert fetch.call_args.kwargs == {"timeout": 25}
    assert output.read_text() == f"status={state}\n"
    details = summary.read_text(encoding="utf-8")
    assert state in details
    assert "private-response" not in details + capsys.readouterr().out
    assert ("update the lock" in details) == (state == "AVAILABLE")
