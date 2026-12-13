"""Read-only review of externally signed observation protocols and voluntary use."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Never

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

if __name__ == "__main__":
    # The reviewed checkout supplies the private-path rules even under python -I.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from preflightops._version import __version__
from scripts.pilot_observation import local_path, unique_keys

CONTROLS = {
    "mode": "shadow",
    "first_signal": "sealed_until_human_label",
    "external_writes": "disabled",
    "decisions": "human_only",
    "scope_review": "independent",
    "consent": "all_before_use",
    "support": "available",
    "reference": "available",
    "rollback": "rehearsed",
    "pause_on": [
        "withdrawal",
        "revocation",
        "scope_or_policy_drift",
        "privacy_or_blinding_failure",
        "critical_miss",
        "threshold_or_coverage_breach",
        "stop_request",
    ],
}
FOLLOWUP = timedelta(days=14)
ACTIVATION = timedelta(minutes=15)


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("Readiness check failed.")


def _shape(data: dict, fields: str) -> None:
    _require(isinstance(data, dict) and data.keys() == set(fields.split()))


def _hex(value: str, length: int = 64) -> str:
    _require(isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]+", value)))
    _require(len(value) == length and value != "0" * length)
    return value


def _time(value: str) -> datetime:
    _require(bool(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value)))
    return datetime.fromisoformat(value)


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _signed(envelope: dict, trust: dict) -> dict:
    _shape(envelope, "payload authority_signature reviewer_signature")
    raw = _canonical(envelope["payload"])
    for role in ("authority", "reviewer"):
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(trust[role + "_key"]))
        key.verify(bytes.fromhex(_hex(envelope[role + "_signature"], 128)), raw)
    return envelope["payload"]


def _roster(trust: dict, now: datetime) -> dict[str, dict]:
    _shape(
        trust,
        "schema origin kind version policy_sha256 authority_key reviewer_key "
        "checked_at expires_at state teams",
    )
    _require(trust["schema"] == "observation-trust-v1" and trust["state"] == "active")
    _require(trust["version"] == __version__ and trust["kind"] in ("synthetic", "voluntary"))
    _require(_hex(trust["authority_key"]) != _hex(trust["reviewer_key"]))
    _hex(trust["origin"])
    _hex(trust["policy_sha256"])
    checked, expires = _time(trust["checked_at"]), _time(trust["expires_at"])
    _require(checked <= now < expires <= checked + timedelta(hours=24))
    teams = trust["teams"]
    _require(isinstance(teams, list) and 1 <= len(teams) <= 25)
    roster = {}
    groups: set[str] = set()
    for scope in teams:
        _shape(scope, "team group services consent_sha256 protocol_sha256 state")
        team, group = _hex(scope["team"]), _hex(scope["group"])
        _require(team not in roster and group not in groups and scope["state"] == "active")
        _hex(scope["consent_sha256"])
        _hex(scope["protocol_sha256"])
        services = scope["services"]
        _require(isinstance(services, list) and 1 <= len(services) <= 3)
        _require(services == sorted({_hex(item) for item in services}))
        groups.add(group)
        roster[team] = scope
    return roster


def _protocol(envelope: dict, trust: dict, roster: dict, now: datetime) -> dict:
    payload = _signed(envelope, trust)
    _shape(
        payload,
        "schema origin kind version policy_sha256 team services consent_sha256 "
        "consented_at signed_at valid_from valid_until controls",
    )
    _require(payload["schema"] == "observation-protocol-v1" and payload["controls"] == CONTROLS)
    scope = roster[payload["team"]]
    _require(hashlib.sha256(_canonical(payload)).hexdigest() == scope["protocol_sha256"])
    for key in ("origin", "kind", "version", "policy_sha256"):
        _require(payload[key] == trust[key])
    for key in ("services", "consent_sha256"):
        _require(payload[key] == scope[key])
    signed = _time(payload["signed_at"])
    _require(_time(payload["consented_at"]) <= signed <= _time(trust["checked_at"]))
    _require(signed <= _time(payload["valid_from"]) <= now < _time(payload["valid_until"]))
    return payload


def _completion(event: dict) -> tuple[str, datetime]:
    _shape(event, "change at")
    return _hex(event["change"]), _time(event["at"])


def _measure(envelope: dict, trust: dict, roster: dict, now: datetime) -> dict:
    data = _signed(envelope, trust)
    _shape(data, "schema origin kind as_of teams")
    _require(data["schema"] == "voluntary-activation-v1")
    _require(data["origin"] == trust["origin"] and data["kind"] == trust["kind"])
    cutoff = _time(data["as_of"])
    _require(cutoff <= now and isinstance(data["teams"], list))
    _require(len(data["teams"]) == len(roster))
    fast = activated = pending = completed = returned = lost = both = 0
    seen: set[str] = set()
    for row in data["teams"]:
        _shape(row, "protocol admitted_at started_at first returns tracked_until")
        protocol = _protocol(row["protocol"], trust, roster, now)
        _require(protocol["team"] not in seen)
        seen.add(protocol["team"])
        admitted = _time(row["admitted_at"])
        started, tracked = _time(row["started_at"]), _time(row["tracked_until"])
        _require(_time(protocol["valid_from"]) <= admitted < started <= tracked <= cutoff)
        events = row["returns"]
        _require(isinstance(events, list) and len(events) <= 100)
        if row["first"] is None:
            _require(not events)
            continue
        change, first = _completion(row["first"])
        _require(started <= first <= tracked)
        activated += 1
        quick = first - started < ACTIVATION
        fast += int(quick)
        end = first + FOLLOWUP
        repeat = False
        for event in events:
            other, at = _completion(event)
            _require(first < at <= tracked)
            repeat |= other != change and at <= end
        if cutoff < end:
            pending += 1
        elif tracked < end:
            lost += 1
        else:
            completed += 1
            returned += int(repeat)
            both += int(quick and repeat)
    return {
        "teams_started": len(seen),
        "first_evaluation": activated,
        "under_15_minutes": fast,
        "no_first_evaluation": len(seen) - activated,
        "followup_14_days_complete": completed,
        "followup_pending": pending,
        "followup_incomplete": lost,
        "different_change_in_14_days": returned,
        "both": both,
        "two_team_target_met": trust["kind"] == "voluntary" and both >= 2,
    }


def _read(path: Path, pin: str | None = None) -> dict:
    limit = 256 * 1024
    with local_path(path, private=True).open("rb") as file:
        raw = file.read(limit + 1)
    _require(0 < len(raw) <= limit)
    if pin is not None:
        _require(hashlib.sha256(raw).hexdigest() == _hex(pin))
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        raise ValueError("Invalid arguments.")


def _now() -> datetime:
    return datetime.now(UTC)


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for mode, option in (("verify", "--protocol"), ("measure", "--cohort")):
        sub = commands.add_parser(mode, allow_abbrev=False)
        sub.add_argument(option, type=Path, required=True)
        sub.add_argument("--trust", type=Path, required=True)
        sub.add_argument("--trust-sha256", required=True)
    try:
        args = parser.parse_args(argv)
        trust = _read(args.trust, args.trust_sha256)
        now = _now()
        roster = _roster(trust, now)
        result = {"observation_started": False, "grants_approval": False, "kind": trust["kind"]}
        if args.command == "verify":
            protocol = _protocol(_read(args.protocol), trust, roster, now)
            result.update(status="human_review_only", services=len(protocol["services"]))
        else:
            result.update(
                status="private_summary", **_measure(_read(args.cohort), trust, roster, now)
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        OverflowError,
        RecursionError,
        InvalidSignature,
    ):
        print("Observation paused. Check private evidence and trust offline.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
