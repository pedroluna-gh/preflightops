"""Verify that every installation route points to the same reviewed Action."""

import re
from pathlib import Path

import yaml

from preflightops._version import __version__

ROOT = Path(__file__).resolve().parents[1]


RELEASE = "7189d8564bf44ff3c609d32091fcd353534dc1c7"
TAG = "v0.6.0"
ROLLBACK_TAG = "v0.5.0"
GUIDE = (ROOT / "docs/GITHUB_ACTION.md").read_text(encoding="utf8")
README = (ROOT / "README.md").read_text(encoding="utf8")
PUBLISHED, _, ADVISORY = README.partition("## Try it in a pull request")


def test_marketplace_example_uses_the_reviewed_action():
    if re.fullmatch(r"\d+\.\d+\.\d+", __version__):
        assert TAG == f"v{__version__}"
    assert f"**{TAG} Security Intelligence**" in PUBLISHED
    assert f"/releases/tag/{ROLLBACK_TAG})" in PUBLISHED
    assert "/preflightops/releases)" in PUBLISHED
    assert "https://github.com/marketplace/actions/preflightops" in PUBLISHED
    assert "interface evaluation" in PUBLISHED
    assert "still reports package version 0.5.0" in PUBLISHED
    assert f"/blob/{RELEASE}/action.yml" in PUBLISHED
    assert f"@{RELEASE} # {TAG}" in PUBLISHED
    assert f"**{TAG}**" in GUIDE
    for source in (README, GUIDE):
        assert "0.5.0rc1" not in source
        assert "v0.4.2" not in source
        links = re.findall(r"pedroluna-gh/preflightops/blob/([^/]+)/", source)
        assert set(links) == {RELEASE}
    example = re.search(r"```yaml\n(.+?)\n```", PUBLISHED, re.DOTALL)
    workflow = yaml.load(example[1], Loader=yaml.BaseLoader)
    assert workflow["on"] == ["pull_request"]
    assert workflow["permissions"] == {"contents": "read"}
    checkout, action = workflow["jobs"]["review"]["steps"]
    assert re.fullmatch(r"actions/checkout@[a-f0-9]{40}", checkout["uses"])
    assert checkout["with"]["persist-credentials"] == "false"
    assert action["uses"] == f"pedroluna-gh/preflightops@{RELEASE}"
    assert action["with"] == {
        "services": "services.yaml",
        "change": "change.yaml",
        "auto-detect-changes": "false",
        "fail-on": "critical",
    }
    assert "secrets" not in example[1]


def test_consumer_examples_share_a_single_immutable_revision():
    sources = [ADVISORY, GUIDE]
    expressions = r"pedroluna-gh/preflightops(?:\.git|/\.github/workflows/read-only-review\.yml)?@([^\s\x60\x22]+)"
    refs = set()
    for source in sources:
        pins = re.findall(expressions, source)
        assert pins and all(re.fullmatch("[a-f0-9]{40}", p) for p in pins)
        refs.update(pins)
        example = re.search(r"```yaml\n(.+?)\n```", source, re.DOTALL)
        job = yaml.load(example[1], Loader=yaml.BaseLoader)
        assert job["permissions"] == {"contents": "read"}
        assert job["jobs"]["assess"]["uses"].endswith("read-only-review.yml@" + pins[0])
        assert job["jobs"]["assess"]["with"] == {
            "change": "change.yaml",
            "services": "services.yaml",
        }
        assert "secrets" not in example[1]
    assert refs == {RELEASE}
    archives = re.findall(r"pedroluna-gh/preflightops/archive/([^/\s)]+)\.zip", README)
    assert archives == [RELEASE, RELEASE]


def test_security_examples_and_action_share_one_opt_in_contract():
    action = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf8"))
    assert action["name"] == "PreflightOps"
    assert action["inputs"]["security-manifest"]["default"] == ""
    assert "security-manifest" in README and "security-manifest" in GUIDE
    for key in (
        "security-risk",
        "security-confidence",
        "security-recommendation",
        "security-report-path",
    ):
        assert key in action["outputs"] and f"`{key}`" in GUIDE
    for source in (README, (ROOT / "docs/SECURITY_EVIDENCE.md").read_text(encoding="utf8")):
        cases = re.findall(
            r"^preflightops security --manifest (examples/security-inputs/\S+) --output (\S+)$",
            source,
            re.MULTILINE,
        )
        assert cases == [
            (f"examples/security-inputs/{name}.json", f"{name}-summary.json")
            for name in ("clear", "review", "block")
        ]
        assert all((ROOT / path).is_file() for path, _ in cases)


def test_adoption_guides_are_in_the_repository():
    for path in (
        "docs/RELIABILITY_WINDOW.md",
        "docs/OBSERVATION_READINESS.md",
        "docs/TRAVEL_DEMO.md",
        "docs/OFFLINE_INSTALL.md",
        "docs/CONSUMER_INSTALL.md",
        "docs/CHANGE_DRAFT.md",
        "docs/CHECKOUT_REHEARSAL.md",
        ".github/ISSUE_TEMPLATE/synthetic-change.md",
    ):
        assert (ROOT / path).is_file()
