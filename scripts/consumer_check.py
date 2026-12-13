"""Evaluate data files in a separate checkout and emit an advisory summary only."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
from collections.abc import Mapping
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from preflightops import cli
from preflightops._version import __version__
from preflightops.assessment import validate_assessment_v1
from preflightops.policy import BUILTIN_POLICY_PACKS


def _file(root: Path, raw: str) -> str:
    if not raw or len(raw) > 512 or not re.fullmatch(r"[A-Za-z0-9_./-]+", raw):
        raise ValueError("Invalid consumer path.")
    path = root
    for name in raw.split("/"):
        if name in ("", ".", "..") or name.startswith("."):
            raise ValueError("Expected visible files under consumer checkout.")
        path = path / name
        if path.is_symlink():
            raise ValueError("Refusing symbolic links.")
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Missing input.")
    return str(path.resolve())


def review(root: Path, env: Mapping[str, str]) -> str:
    revision = env["REVIEW_REVISION"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or root.is_symlink():
        raise ValueError("Unverified review source.")
    args = []
    sources = []
    for name in ("services", "change", "terraform-json", "k8s", "monitors"):
        raw = env.get("REVIEW_" + name.replace("-", "_").upper(), "")
        if raw or name in ("services", "change"):
            args.extend(["--" + name, _file(root, raw)])
            sources.append(name)
    policy = env.get("REVIEW_POLICY", "")
    if policy:
        if policy not in BUILTIN_POLICY_PACKS:
            raise ValueError("Select a built-in policy.")
        args.extend(["--policy", policy])
    with tempfile.TemporaryDirectory() as private:
        first = Path(private) / "first.json"
        args.extend(
            [
                "--assessment-output",
                str(first),
                "--assessment-change-id",
                "consumer-review",
                "--observe-only",
            ]
        )
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            if cli.main(args) != 0:
                raise ValueError("Evaluation unavailable.")
        contract = json.loads(first.read_bytes())
        validate_assessment_v1(contract)
    risk = contract["scores"]["risk"]
    action = contract["recommendation"]["action"]
    failed = sum(c["status"] == "FAIL" for c in contract["controls"])
    unknown = sum(c["status"] in {"ERROR", "UNKNOWN"} for c in contract["controls"])
    return (
        f"### PreflightOps {__version__} · advisory review\n\n"
        f"Evaluator `{revision}`  \n"
        f"Inputs evaluated · {', '.join(sources)}  \n"
        f"Risk · {risk['level']} ({risk['value']}/100)  \n"
        f"Failed controls · {failed} · Unknown or error · {unknown}  \n"
        f"Recommendation · {action}\n\n"
        "A completed review confers no approval. Confirm missing evidence with the service owner.\n"
    )


def main() -> int:
    try:
        root = Path(os.environ["GITHUB_WORKSPACE"]) / "consumer"
        result = review(root, os.environ)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as summary:
            summary.write(result)
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        print("::error::Review unavailable. Confirm the selected files and policy.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
