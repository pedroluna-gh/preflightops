"""Offline booking rehearsal. Only the bundled synthetic data is evaluated."""

from __future__ import annotations

import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from preflightops import cli
from preflightops.assessment import serialize_assessment_v1
from preflightops.assessment_binding import CONTRACT_INPUT, build_bound_assessment
from preflightops.bounded_input import read_text
from preflightops.evidence import (
    canonical_json,
    generate_evidence_v2,
    sha256_digest,
    verify_evidence_v2,
)
from preflightops.first_assessment import assessment_context
from preflightops.governance_input import load_document
from preflightops.policy import load_policy_pack
from preflightops.risk_engine import assess_risk

DATA = Path(__file__).resolve().parents[1] / "examples" / "travel-demo"
AT = datetime(2026, 12, 13, 12, tzinfo=UTC)
ALIAS = "travel-demo"


def _within(value: object, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def business_review(signals: dict) -> dict:
    """Example-only business checks independent of the technical risk score."""
    regions = signals.get("regions", {})
    impaired = []
    for name in ("north", "south"):
        region = regions.get(name, {})
        if not (
            _within(region.get("p95_ms"), 1, 250)
            and _within(region.get("availability_bps"), 9990, 10000)
        ):
            impaired.append(name)
    booking = signals.get("booking", {})
    confirmed = (
        _within(booking.get("api_status"), 200, 200)
        and _within(booking.get("accepted"), 1, 10000)
        and _within(booking.get("confirmed"), 1, 10000)
        and booking["accepted"] == booking["confirmed"]
    )
    rings = signals.get("rings", [])
    ready = len(rings) == 2 and all(
        item.get("name") == name
        and item.get("health") == "healthy"
        and _within(item.get("minutes"), 15, 1440)
        and item.get("owner") == "booking-operations"
        and item.get("recovery") == "restore-previous"
        for name, item in zip(("canary", "limited"), rings, strict=True)
    )
    return {
        "regions_to_hold": impaired,
        "booking": "OWNER_REVIEW" if confirmed else "HOLD_FOR_HUMAN_RECONCILIATION",
        "rings": "OWNER_REVIEW" if ready else "HOLD_EXPANSION",
        "expansion": "OWNER_REVIEW" if not impaired and confirmed and ready else "HOLD",
    }


def _missing_plan() -> int:
    """Run the actual CLI with a missing explicit plan and an isolated output."""
    with (
        TemporaryDirectory() as directory,
        redirect_stderr(StringIO()),
        redirect_stdout(StringIO()),
    ):
        output = Path(directory) / "result.md"
        code = cli.main(
            [
                "--services",
                str(DATA / "services.yaml"),
                "--change",
                str(DATA / "change.yaml"),
                "--terraform-json",
                str(Path(directory) / "missing.json"),
                "--output",
                str(output),
            ]
        )
        if code != 2 or output.exists():
            raise ValueError("Missing plan did not stop the evaluation.")
        return code


def run_demo() -> dict:
    missing_exit = _missing_plan()
    services = load_document(DATA / "services.yaml")
    change = load_document(DATA / "change.yaml")
    monitors = load_document(DATA / "monitors.yaml")
    signals = load_document(DATA / "signals.yaml")
    plan = read_text(DATA / "plan.json")
    policy = load_policy_pack("travel")

    def evaluate(document: dict) -> dict:
        return assess_risk(
            services, document, policy=policy, monitor_inventory=monitors, terraform_json=plan
        )

    wrong = deepcopy(change)
    wrong["change"]["monitoring_plan"]["monitor_ids"][1] = "payroll-latency"
    foreign = evaluate(wrong)
    result = evaluate(change)
    advice = business_review(signals)
    context = assessment_context(ALIAS, None)
    contract = build_bound_assessment(
        result, change_doc=change, change_id=ALIAS, timestamp=AT, context=context
    )
    if contract["recommendation"]["action"] not in {"PROCEED", "PROCEED_WITH_CAUTION"}:
        advice["expansion"] = "HOLD"
    inputs = {
        CONTRACT_INPUT: serialize_assessment_v1(contract),
        "change": canonical_json(change),
        "services": canonical_json(services),
        "monitors": canonical_json(monitors),
        "terraform-json": plan.encode(),
        "demo-signals": canonical_json(signals),
        "demo-business-review": canonical_json(advice),
    }
    key = Ed25519PrivateKey.generate()
    envelope = generate_evidence_v2(
        result,
        change,
        private_key=key,
        inputs=inputs,
        generated_at=AT,
        env={},
        expected_change_id=ALIAS,
    )
    verified = verify_evidence_v2(
        envelope,
        key.public_key(),
        expected_change_id=ALIAS,
        expected_inputs=inputs,
        trusted_policy_digest=result["policy_pack"]["digest"],
        max_age_seconds=60,
        now=AT,
    )
    if not verified["valid"]:
        raise ValueError("Demo evidence rejected.")
    return {
        "synthetic": True,
        "missing_plan_exit": missing_exit,
        "out_of_scope_monitor": foreign["monitor_validation"]["status"],
        "out_of_scope_risk": foreign["risk_score"],
        "booking_monitors": result["monitor_validation"]["status"],
        "technical_risk": contract["scores"]["risk"],
        "api_ok": signals["booking"].get("api_status") == 200,
        "business_review": advice,
        "business_review_sha256": sha256_digest(inputs["demo-business-review"]),
        "assessment_id": contract["assessment_id"],
        "evidence": verified["status"],
        "grants_approval": False,
    }


def main() -> int:
    try:
        result = run_demo()
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        print("Synthetic rehearsal incomplete. Hold expansion.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
