"""Contract of the security subcommand used by the Action and standalone clients."""

import json
import os
import socket
import stat

import pytest

from preflightops.cli import main
from preflightops.security_evidence import evaluate_security, serialize_security


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "socket", lambda *a, **kw: pytest.fail("network"))
    private = tmp_path / "private evidence"
    private.mkdir()
    manifest = private / "input.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "security-input-v1",
                "sources": {
                    "gitleaks": {
                        "format": "json",
                        "file": "raw.json",
                        "status": "success",
                        "complete": True,
                    }
                },
            }
        )
    )
    (private / "raw.json").write_text("[]")
    return manifest, tmp_path / "summary.json"


def command(manifest, output):
    return ["security", "--manifest", str(manifest), "--output", str(output)]


@pytest.mark.parametrize(
    ("content", "expected", "labels"),
    [
        ("[]", 0, "NONE COMPLETE NO_FINDINGS"),
        ('[{"RuleID":"id","File":"file","Secret":"private"}]', 1, "CRITICAL COMPLETE BLOCK"),
        ("private-invalid", 1, "UNKNOWN NONE REVIEW"),
        (None, 1, "UNKNOWN NONE REVIEW"),
    ],
)
def test_private_summary_and_exact_status(inputs, capsys, content, expected, labels):
    manifest, output = inputs
    raw = manifest.parent / "raw.json"
    if content is None:
        raw.unlink()
    else:
        raw.write_text(content)
    original = manifest.read_bytes()
    assert main(command(manifest, output)) == expected
    assert capsys.readouterr() == (labels + "\n", "")
    assert output.read_bytes() == serialize_security(evaluate_security(manifest)).encode()
    assert b"private" not in output.read_bytes()
    if os.name == "posix":
        assert stat.S_IMODE(output.stat().st_mode) == 0o600
    assert manifest.read_bytes() == original
    assert set(output.parent.iterdir()) == {manifest.parent, output}


def test_partial_evidence_remains_blocking(inputs, capsys):
    manifest, output = inputs
    data = json.loads(manifest.read_text())
    data["sources"]["codeql"] = {"status": "failed"}
    manifest.write_text(json.dumps(data))
    (manifest.parent / "raw.json").write_text('[{"RuleID":"fixture","File":"private"}]')
    assert main(["security", "--output=summary.json", f"--manifest={manifest}"]) == 1
    assert capsys.readouterr() == ("CRITICAL PARTIAL BLOCK\n", "")
    assert json.loads(output.read_text())["human_decision"] == "NOT_RECORDED"


def test_help_without_import(inputs, capsys):
    assert main(["security", "--help"]) == 0
    help_text = capsys.readouterr().out
    assert "--manifest" in help_text and "--output" in help_text
    assert not inputs[1].exists()


@pytest.mark.parametrize(
    "variant",
    [
        [],
        ["--manifest", "PRIVATE"],
        ["--output", "PRIVATE"],
        ["--man", "INPUT", "--output", "OUTPUT"],
        ["--manifest", "INPUT", "--out", "OUTPUT"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--manifest=INPUT"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--output=OUTPUT"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--PRIVATE"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--help"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--telemetry-output", "PRIVATE"],
        ["--manifest", "INPUT", "--output", "OUTPUT", "--correlation-id=PRIVATE"],
        ["--manifest", "INPUT", "--output", "PRIVATE\rsummary"],
        ["--manifest", "INPUT\nPRIVATE", "--output", "OUTPUT"],
        ["--manifest", "INPUT", "--output", "//PRIVATE/share/output"],
        ["--manifest", r"\\PRIVATE\share\input", "--output", "OUTPUT"],
        ["--manifest", "INPUT", "--output", "PRIVATE:stream"],
    ],
)
def test_invalid_argv_never_discloses_or_writes(inputs, capsys, variant):
    manifest, output = inputs
    argv = [arg.replace("INPUT", str(manifest)).replace("OUTPUT", str(output)) for arg in variant]
    assert main(["security", *argv]) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout and stderr and "private" not in stderr.lower()
    assert list(output.parent.iterdir()) == [manifest.parent]


def test_telemetry_before_command_is_also_rejected(inputs, capsys):
    manifest, output = inputs
    assert main(["--telemetry-output=private-trace", *command(manifest, output)]) == 2
    assert "private" not in capsys.readouterr().err
    assert list(output.parent.iterdir()) == [manifest.parent]


def test_manifest_error_has_no_raw_content_or_output(inputs, capsys):
    manifest, output = inputs
    manifest.write_text("private details")
    assert main(command(manifest, output)) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout and stderr and "private" not in stderr
    assert not output.exists()


def test_output_never_overwrites_or_creates_directories(inputs, capsys):
    manifest, output = inputs
    output.write_text("private")
    assert main(command(manifest, output)) == 2
    assert output.read_text() == "private"
    missing = output.parent / "private"
    assert main(command(manifest, missing / "summary.json")) == 2
    assert not missing.exists()
    stdout, stderr = capsys.readouterr()
    assert not stdout and stderr and "private" not in stderr


def test_private_tree_is_never_an_output_destination(inputs):
    manifest, output = inputs
    nested = manifest.parent / "nested"
    nested.mkdir()
    for parent in (manifest.parent, nested, nested / ".."):
        assert main(command(manifest, parent / output.name)) == 2
        assert not (parent / output.name).exists()


def test_reject_existing_entry_even_when_target_is_missing(inputs, monkeypatch, capsys):
    manifest, output = inputs
    original = type(output).lstat

    def simulate_entry(path):
        if path == output:
            return original(manifest)
        return original(path)

    monkeypatch.setattr(type(output), "lstat", simulate_entry)
    assert main(command(manifest, output)) == 2
    assert not output.exists()
    assert not capsys.readouterr().out


def test_reject_links_including_directory_aliases(inputs):
    manifest, output = inputs
    alias = output.parent / "alias"
    try:
        alias.symlink_to(manifest.parent, target_is_directory=True)
    except OSError:
        pytest.skip("Creating directory symlinks requires OS support and permission")
    assert main(command(alias / manifest.name, output)) == 2
    assert main(command(manifest, alias / output.name)) == 2
    assert not output.exists()
    target = output.parent / "missing"
    output.symlink_to(target)
    assert main(command(manifest, output)) == 2
    assert output.is_symlink() and not target.exists()
