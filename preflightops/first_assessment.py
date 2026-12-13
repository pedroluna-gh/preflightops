"""Explicit, offline handoff of a first assessment to its private custodian."""

from __future__ import annotations

import argparse
import os
import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from .assessment import AssessmentContext, serialize_assessment_v1
from .assessment_binding import build_bound_assessment


def configure_first_assessment(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--assessment-output", help="New local file for Assessment Contract v1.")
    parser.add_argument("--assessment-change-id", help="Opaque change alias without personal data.")
    parser.add_argument(
        "--assessment-github-context",
        action="store_true",
        help="Use GitHub Actions execution metadata. Requires --assessment-output.",
    )
    parser.add_argument(
        "--observe-only",
        action="store_true",
        help="Only write the private contract. No reports, disclosure of risk or external writes.",
    )


def assessment_alias(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise ValueError("Use an opaque assessment alias of 1-64 letters, digits, dots, _ or -.")
    return value


def assessment_context(alias: str, env: Mapping[str, str] | None) -> AssessmentContext:
    if env is None:
        return AssessmentContext(
            "local-operator", "human", alias, 1, "not-provided", None, "not-provided", "local"
        )
    commit = env.get("GITHUB_SHA", "")
    run = env.get("GITHUB_RUN_ID", "")
    attempt = env.get("GITHUB_RUN_ATTEMPT", "")
    repository = env.get("GITHUB_REPOSITORY", "")
    workflow = env.get("GITHUB_WORKFLOW", "")
    if not (
        re.fullmatch(r"[0-9a-f]{40}", commit)
        and re.fullmatch(r"[1-9][0-9]*", run)
        and re.fullmatch(r"[1-9][0-9]*", attempt)
        and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
        and workflow.strip()
    ):
        raise ValueError("Incomplete GitHub execution identity.")
    return AssessmentContext(
        "pipeline", "automation", run, int(attempt), repository, None, commit, workflow
    )


def validate_options(args: argparse.Namespace, telemetry: bool) -> None:
    if not args.assessment_output:
        if args.observe_only or args.assessment_change_id or args.assessment_github_context:
            raise ValueError("Assessment options require --assessment-output.")
        return
    assessment_alias(args.assessment_change_id or "")
    if args.jira or (args.servicenow and not args.servicenow_dry_run):
        raise ValueError("Separate assessment and live delivery.")
    outputs = [
        path
        for name, path in vars(args).items()
        if path
        and name.endswith("_output")
        and name != "assessment_output"
        and (name != "servicenow_preview_output" or args.servicenow_dry_run)
    ]
    if args.observe_only and (telemetry or outputs or args.servicenow or args.output):
        raise ValueError("Private observation requires an isolated assessment output.")
    dest = Path(args.assessment_output)
    if dest.is_symlink() or dest.exists():
        raise ValueError("First assessment requires a new destination.")
    if not args.observe_only:
        outputs.append(args.output or "report.md")
    if dest.resolve() in (Path(p).resolve() for p in outputs):
        raise ValueError("Assessment and report destinations must be distinct.")


def record_first(
    result: dict, args: argparse.Namespace, at: datetime, *, change_doc: Mapping[str, object]
) -> str:
    alias = assessment_alias(args.assessment_change_id or "")
    contract = build_bound_assessment(
        result,
        change_doc=change_doc,
        change_id=alias,
        timestamp=at,
        context=assessment_context(alias, os.environ if args.assessment_github_context else None),
    )
    payload = serialize_assessment_v1(contract)
    # O_EXCL prevents two runs from claiming the same first observation.
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(args.assessment_output, flags, 0o600), "wb") as handle:
        handle.write(payload)
    if not args.observe_only:
        result["assessment_id"] = contract["assessment_id"]
    return str(contract["assessment_id"])
