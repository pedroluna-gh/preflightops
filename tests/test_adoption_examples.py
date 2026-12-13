"""Keep the public consumer examples consistent with one immutable evaluator."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_consumer_examples_share_a_single_immutable_revision():
    sources = [
        (ROOT / path).read_text(encoding="utf8") for path in ("README.md", "docs/GITHUB_ACTION.md")
    ]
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
