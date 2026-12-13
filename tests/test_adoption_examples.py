"""Keep the public consumer examples pinned separately for the release and preview."""

import re
from pathlib import Path

import yaml

from preflightops._version import __version__

ROOT = Path(__file__).resolve().parents[1]


RELEASE = "18accffd720483bb1fe31999002747845518dd16"
GUIDE = (ROOT / "docs/GITHUB_ACTION.md").read_text(encoding="utf8")
README = (ROOT / "README.md").read_text(encoding="utf8")
PUBLISHED, _, PREVIEW = README.partition("## Preview the next release")


def test_marketplace_example_uses_the_published_action():
    assert "/releases/tag/v0.4.2" in PUBLISHED
    assert f"/blob/{RELEASE}/action.yml" in PUBLISHED
    assert __version__ not in PUBLISHED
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
    sources = [PREVIEW, GUIDE]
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
    assert len(refs) == 1
    (revision,) = refs
    assert revision != RELEASE
    assert __version__ in PREVIEW and __version__ in GUIDE
    archives = re.findall(r"pedroluna-gh/preflightops/archive/([^/\s)]+)\.zip", PREVIEW)
    assert archives == [revision, revision]


def test_adoption_guides_are_in_the_repository():
    for path in (
        "docs/RELIABILITY_WINDOW.md",
        "docs/OBSERVATION_READINESS.md",
        "docs/TRAVEL_DEMO.md",
        "docs/OFFLINE_INSTALL.md",
        "docs/CONSUMER_INSTALL.md",
        "docs/CHANGE_DRAFT.md",
        ".github/ISSUE_TEMPLATE/synthetic-change.md",
    ):
        assert (ROOT / path).is_file()
