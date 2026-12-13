"""Measure a closed 30-day window of aggregate CLI assessment counts offline."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

DAYS = 30
MIN_VALID = 1_000
MAX_BYTES = 64 * 1024
MAX_COUNTER = 2**53 - 1
COUNTERS = (
    "attempts",
    "operations_cli_completed",
    "operations_cli_blocked",
    "operations_cli_error",
    "invalid_input",
)


def _unique(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key.")
    return result


def _day(value: object) -> date:
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError("Expected a calendar date.")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Expected a canonical date.")
    return parsed


def evaluate(document: object, *, today: date) -> dict:
    """Use integer counts for the objective. A reported percentage is display only."""
    if not isinstance(document, dict) or set(document) != {
        "schema_version",
        "source",
        "window_end",
        "days",
    }:
        raise ValueError("Invalid aggregate document.")
    source = document["source"]
    if document["schema_version"] != "reliability-window-v1" or source not in (
        "field",
        "synthetic",
    ):
        raise ValueError("Invalid version or source.")
    end = _day(document["window_end"])
    if end >= today or end.toordinal() < DAYS:
        raise ValueError("Window must span closed days.")
    start = end - timedelta(days=DAYS - 1)
    rows = document["days"]
    if not isinstance(rows, list) or len(rows) > DAYS:
        raise ValueError("Invalid daily samples.")
    totals = dict.fromkeys(COUNTERS, 0)
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"date", *COUNTERS}:
            raise ValueError("Invalid daily fields.")
        day = _day(row["date"])
        if day in seen or not start <= day <= end:
            raise ValueError("Duplicate or out-of-window date.")
        seen.add(day)
        for key in COUNTERS:
            value = row[key]
            if type(value) is not int or not 0 <= value < MAX_COUNTER:
                raise ValueError("Invalid or saturated counter.")
            totals[key] += value
            if totals[key] > MAX_COUNTER:
                raise ValueError("Aggregate counter overflow.")
        if row["invalid_input"] > row["operations_cli_error"] or (
            row["operations_cli_completed"]
            + row["operations_cli_blocked"]
            + row["operations_cli_error"]
            > row["attempts"]
        ):
            raise ValueError("Contradictory daily counts.")

    completed = totals["operations_cli_completed"]
    blocked = totals["operations_cli_blocked"]
    errors = totals["operations_cli_error"] - totals["invalid_input"]
    finished = completed + blocked
    valid = finished + errors
    missing = totals["attempts"] - valid - totals["invalid_input"]
    enough = len(seen) == DAYS and not missing and valid >= MIN_VALID
    budget = valid // 1_000 if enough else None
    status = "insufficient"
    if budget is not None:
        status = "met" if errors <= budget else "missed"
        if source == "synthetic":
            status = "synthetic"
    return {
        "schema_version": "reliability-result-v1",
        "source": source,
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "days_reported": len(seen),
        "unclassified_attempts": missing,
        "invalid_input": totals["invalid_input"],
        "completed": completed,
        "blocked": blocked,
        "technical_errors": errors,
        "valid_attempts": valid,
        "technical_completions": finished,
        "completion_percent": (finished * 100_000 // valid) / 1_000 if enough else None,
        "error_budget": budget,
        "status": status,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("counts", type=Path, help="Private local reliability-window-v1 JSON file")
    args = parser.parse_args(argv)
    try:
        path = args.counts
        if path.drive.startswith("\\\\") or path.is_symlink() or not path.is_file():
            raise ValueError("Expected a local file.")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Oversize document.")
        doc = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        result = evaluate(doc, today=datetime.now(UTC).date())
    except (OSError, ValueError, RecursionError):
        print("Invalid or unreadable reliability counts.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "met" else 1


if __name__ == "__main__":
    sys.exit(main())
