"""Exercise the documented three-job handoff with synthetic inputs and no transport."""

import json
import os
import re
import shlex
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from preflightops import cli, integrations
from preflightops.risk_engine import assess_risk
from preflightops.sample_data import LOW_RISK_CHANGE, LOW_RISK_SERVICES

ROOT = Path(__file__).resolve().parents[1]


def test_three_jobs_in_guide(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(integrations, "_http_request", lambda *_: pytest.fail("network"))
    key = Ed25519PrivateKey.generate()
    digest = assess_risk(LOW_RISK_SERVICES, LOW_RISK_CHANGE)["policy_pack"]["digest"]
    for name, value in {
        "GITHUB_REPOSITORY": "team/consumer",
        "GITHUB_SHA": "a" * 40,
        "GITHUB_RUN_ID": "37",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_WORKFLOW": "verified handoff",
        "CHANGE_ALIAS": "run-37",
        "JIRA_BASE_URL": "https://example.atlassian.net",
        "VERIFIER_KEY_PATH": "verifier.pem",
        "SIGNER_KEY_PATH": "signer.pem",
        "APPROVED_POLICY_DIGEST": digest,
    }.items():
        monkeypatch.setenv(name, value)
    for name in ("JIRA_EMAIL", "JIRA_API_TOKEN", "PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY"):
        monkeypatch.delenv(name, raising=False)
    Path("target.json").write_text('{"origin":"https://example.atlassian.net","issue":"OPS-7"}')
    for name in ("services", "change"):
        Path(f"{name}.yaml").write_bytes((ROOT / "examples" / f"{name}-low-risk.yaml").read_bytes())
    guide = (ROOT / "docs/VERIFIED_DELIVERY.md").read_text(encoding="utf-8")
    # Parse the four public CLI examples as arguments only. Never run a shell.
    commands = [
        shlex.split(line)[1:]
        for line in guide.replace("\\\n", " ").splitlines()
        if line.startswith("preflightops ")
    ]
    assert len(commands) == 4
    for i, command in enumerate(commands):
        if i == 2:
            Path("signer.pem").write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        if i == 3:
            Path("signer.pem").unlink()
            Path("verifier.pem").write_bytes(
                key.public_key().public_bytes(
                    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
                )
            )
        args = [re.sub(r"\$(\w+)", lambda m: os.environ[m[1]], arg) for arg in command]
        assert "--confirm" not in args
        assert cli.main(args) == 0
        result = capsys.readouterr()
    assert json.loads(result.out)["mode"] == "preview"
