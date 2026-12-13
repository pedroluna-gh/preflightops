"""Verified, opt-in delivery of a small evidence reference to an existing Jira issue."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import integrations
from .assessment_binding import REPORT_INPUTS
from .bounded_input import read_text
from .evidence import verify_evidence_v2
from .integration_errors import IntegrationError


def _unique(items: list[tuple[str, object]]) -> dict:
    result = dict(items)
    if len(items) != len(result):
        raise ValueError("Duplicate field.")
    return result


def _send(origin: str, issue: str, record: dict) -> str:
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_API_TOKEN")
    if not email or not token:
        raise IntegrationError("Jira credentials unavailable.")
    headers = {
        "Authorization": integrations._basic_auth_header(email, token),
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    # A separate property per assessment leaves human-owned fields untouched.
    key = "preflightops." + record["assessment_id"].rsplit(":", 1)[-1]
    base = f"{origin}/rest/api/2/issue/{issue}"
    request = integrations._http_request
    _, current = request(base + "?fields=key", "GET", headers)
    if current.get("key") != issue:
        raise IntegrationError("The selected issue moved or cannot be confirmed.")
    _, listing = request(base + "/properties", "GET", headers)
    keys = listing.get("keys")
    if not isinstance(keys, list) or any(
        not isinstance(entry, dict) or not isinstance(entry.get("key"), str) for entry in keys
    ):
        raise IntegrationError("Cannot reconcile delivery.")
    url = f"{base}/properties/{key}"
    action = "unchanged"
    if not any(entry["key"] == key for entry in keys):
        request(url, "PUT", headers, record)
        action = "recorded"
    _, stored = request(url, "GET", headers)
    if stored.get("key") != key or stored.get("value") != record:
        raise IntegrationError("Unconfirmed delivery. Reconcile before any retry.")
    return action


def deliver_cli(argv: list[str], *, parse_args=argparse.ArgumentParser.parse_args) -> int:
    parser = argparse.ArgumentParser(prog="preflightops deliver", allow_abbrev=False)
    for field in (
        "evidence",
        "public-key",
        "contract",
        "target",
        "expected-issue",
        "expected-change-id",
        "expected-repository",
        "expected-commit",
        "expected-workflow",
        "expected-run-id",
        "trusted-policy-digest",
    ):
        parser.add_argument("--" + field, required=True)
    parser.add_argument("--expected-run-attempt", required=True, type=int)
    parser.add_argument("--rendering", action="append", default=[], metavar="NAME=PATH")
    parser.add_argument("--full-report-url")
    parser.add_argument("--without-automation-details", action="store_true")
    parser.add_argument("--confirm", action="store_true", help="Write one verified Jira property.")
    args = parse_args(parser, argv)
    try:
        target_raw = read_text(args.target, max_bytes=4096).encode()
        target = json.loads(target_raw, object_pairs_hook=_unique)
        origin = os.environ.get("JIRA_BASE_URL", "").rstrip("/")
        issue = args.expected_issue
        if (
            not re.fullmatch(r"https://[a-zA-Z0-9-]+[.]atlassian[.]net", origin)
            or not re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9][0-9]*", issue)
            or target != {"origin": origin, "issue": issue}
            or not re.fullmatch(r"[0-9a-f]{40}", args.expected_commit)
            or args.expected_run_attempt < 1
            or not args.expected_run_id.isdigit()
            or not args.expected_workflow.strip()
            or not args.expected_repository.strip()
        ):
            raise ValueError("Untrusted destination or execution identity.")
        contract_raw = read_text(args.contract).encode()
        inputs = {"assessment-contract": contract_raw, "delivery-target": target_raw}
        for pair in args.rendering:
            name, separator, path = pair.partition("=")
            if not separator or name not in REPORT_INPUTS or name in inputs:
                raise ValueError("Invalid rendering reference.")
            inputs[name] = read_text(path).encode()
        envelope = json.loads(read_text(args.evidence), object_pairs_hook=_unique)
        if not isinstance(envelope, dict):
            raise ValueError("Invalid envelope.")
        verified = verify_evidence_v2(
            envelope,
            public_key=Path(args.public_key),
            expected_inputs=inputs,
            full_report_url=args.full_report_url,
            include_automation_details=not args.without_automation_details,
            expected_change_id=args.expected_change_id,
            expected_repository=args.expected_repository,
            expected_commit=args.expected_commit,
            expected_workflow=args.expected_workflow,
            expected_run_id=args.expected_run_id,
            expected_run_attempt=args.expected_run_attempt,
            trusted_policy_digest=args.trusted_policy_digest,
            max_age_seconds=3600,
        )
        if not verified["valid"] or not verified["checks"].get("assessment_binding"):
            raise ValueError("Delivery verification failed.")
        contract = json.loads(contract_raw, object_pairs_hook=_unique)
        record = {
            "assessment_id": contract["assessment_id"],
            "risk": contract["scores"]["risk"]["level"],
            "recommendation": contract["recommendation"]["action"],
            "grants_approval": False,
        }
        action = _send(origin, issue, record) if args.confirm else "preview"
    except (ValueError, OSError, KeyError, TypeError, IntegrationError, RecursionError):
        print("Delivery unavailable or unconfirmed. Reconcile before retrying.", file=sys.stderr)
        return 2
    print(json.dumps({"mode": action, "record": record}, sort_keys=True))
    return 0
