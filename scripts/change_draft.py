"""Prepare an offline, explicitly unconfirmed change from a catalog and PR number."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import NoReturn

import yaml

from preflightops.governance_input import load_document

_SERVICE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_ENVIRONMENTS = {"production", "staging", "development", "test", "qa", "sandbox"}
_TYPES = ("deployment", "infrastructure", "database", "security", "network")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse normally repeats invalid arguments, which can include PR text.
        self.exit(2, "Invalid draft arguments. Use --help for accepted metadata.\n")


def build_draft(
    catalog: dict, pr_number: str, service: str | None = None, change_type: str | None = None
) -> dict:
    """Select exactly one service. Never copy plans or free text from the catalog."""
    if not re.fullmatch(r"[1-9][0-9]{0,9}", pr_number):
        raise ValueError("Supply a positive PR number.")
    if change_type is not None and change_type not in _TYPES:
        raise ValueError("Unsupported change type.")
    services = catalog.get("services")
    if not isinstance(services, list) or not services:
        raise ValueError("A non-empty service catalog is required.")
    selected = []
    for entry in services:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            raise ValueError("Invalid service entry.")
        if service is None or entry["name"] == service:
            selected.append(entry)
    if len(selected) != 1:
        raise ValueError("Select one unambiguous catalog entry with --service.")
    entry = selected[0]
    name = entry["name"]
    if not _SERVICE.fullmatch(name):
        raise ValueError("Use a short service identifier.")
    environment = entry.get("environment")
    if environment is not None and not isinstance(environment, str):
        raise ValueError("Invalid environment.")
    if environment not in _ENVIRONMENTS:
        environment = None
    change = {
        "id": f"PR-{pr_number}",
        "service": name,
        "environment": environment,
        "change_type": change_type,
    }
    if environment in (None, "production") or entry.get("rollback_required") is not False:
        change["rollback_plan"] = None
    change["monitoring_plan"] = None
    change["validation_plan"] = None
    return {
        "draft_change": change,
        "missing_fields": [key for key, value in change.items() if value is None],
    }


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--services", type=Path, required=True, help="Approved local catalog")
    parser.add_argument("--pr-number", required=True, help="PR number only")
    parser.add_argument("--service", help="Exact name when the catalog contains several services")
    parser.add_argument("--change-type", choices=_TYPES)
    parser.add_argument("--output", type=Path, required=True, help="New private YAML file")
    args = parser.parse_args(argv)
    try:
        draft = build_draft(
            load_document(args.services), args.pr_number, args.service, args.change_type
        )
        text = yaml.safe_dump(draft, sort_keys=False)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    except (ValueError, OSError, RecursionError, yaml.YAMLError):
        print(
            "Draft unavailable. Check the catalog, service selection, PR number and new output.",
            file=sys.stderr,
        )
        return 2
    print("Unconfirmed draft. Complete " + ", ".join(draft["missing_fields"]) + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
