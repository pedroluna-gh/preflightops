"""Keep a private, offline pilot register and export anonymous v1 observations."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import sqlite3
import stat
import sys
import tempfile
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Never

from jsonschema import Draft202012Validator, FormatChecker

from preflightops.assessment import validate_assessment_v1
from preflightops.bounded_input import read_text

ROOT = Path(__file__).resolve().parents[1]
DB_ID = 0x504F5052
CASE = re.compile(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}\Z")
WINDOW = timedelta(days=7)
METRICS = ("pre_cab_minutes", "rework_count", "evidence_completeness_pct", "manual_fields_avoided")
COHORTS = ("baseline", "calibration", "holdout")


class RegisterError(ValueError):
    """Messages in this class are safe to show on the operator's console."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        raise RegisterError("Invalid arguments. Use --help.")


def validator(name: str) -> Draft202012Validator:
    schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def local_path(path: Path, *, private: bool) -> Path:
    if str(path).startswith(("//", "\\\\")):
        raise RegisterError("A local filesystem path is required.")
    absolute = Path(os.path.abspath(path))
    if os.name == "nt" and any(":" in part for part in absolute.parts[1:]):
        raise RegisterError("A local filesystem path is required.")
    if os.name == "nt" and ctypes.windll.kernel32.GetDriveTypeW(absolute.anchor) == 4:
        raise RegisterError("A local filesystem path is required.")
    # Refuse links and junctions before accessing the target, including network shares.
    for part in (*reversed(absolute.parents), absolute):
        try:
            mode = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode.st_mode) or getattr(mode, "st_file_attributes", 0) & 0x400:
            raise RegisterError("Linked paths are not supported.")
    if private:
        if absolute.is_relative_to(ROOT) or not absolute.parent.is_dir():
            raise RegisterError("Choose an existing private directory outside the checkout.")
        if os.name == "posix" and absolute.parent.stat().st_mode & 0o077:
            raise RegisterError("The private directory must have owner-only permissions.")
        if absolute.exists():
            info = absolute.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise RegisterError("A private regular file is required.")
            if os.name == "posix" and info.st_mode & 0o077:
                raise RegisterError("The private file must have owner-only permissions.")
    return absolute


def unique_keys(items: list[tuple]) -> dict:
    result = dict(items)
    if len(items) != len(result):
        raise ValueError("Duplicate key")
    return result


def first_signal(assessment: dict | Path | None) -> tuple[str, str | None]:
    if assessment is None:
        return "unknown", None
    if isinstance(assessment, Path):
        assessment = local_path(assessment, private=False)
    try:
        contract = (
            json.loads(read_text(assessment), object_pairs_hook=unique_keys)
            if isinstance(assessment, Path)
            else assessment
        )
        if not validator("assessment-contract-v1").is_valid(contract):
            return "unknown", None
        validate_assessment_v1(contract)
        action = contract["recommendation"]["action"]
        statuses = {control["status"] for control in contract["controls"]}
        if contract["verdict"] == "INDETERMINATE" or statuses & {"ERROR", "UNKNOWN"}:
            return "unknown", action
        if action in {"BLOCK", "DO_NOT_PROCEED", "REVIEW"}:
            return "flagged", action
        if (
            action in {"PROCEED", "PROCEED_WITH_CAUTION"}
            and contract["verdict"] == "READY_FOR_HUMAN_REVIEW"
            and statuses == {"PASS"}
            and contract["scores"]["risk"]["level"] in {"LOW", "MEDIUM"}
        ):
            return "clear", action
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        pass
    return "unknown", None


@contextmanager
def transaction(database: Path, *, create: bool = False) -> Iterator[sqlite3.Connection]:
    try:
        path = local_path(database, private=True)
        with database_transaction(path, create=create) as db:
            yield db
    except RegisterError:
        raise
    except (OSError, sqlite3.Error, ValueError, RecursionError, OverflowError):
        raise RegisterError("Local register operation failed.") from None


@contextmanager
def database_transaction(path: Path, *, create: bool) -> Iterator[sqlite3.Connection]:
    if create:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        if app_id == 0 and create and not db.execute("SELECT 1 FROM sqlite_schema").fetchone():
            db.execute(f"PRAGMA application_id={DB_ID}")
            db.execute("PRAGMA user_version=1")
            db.execute(
                "CREATE TABLE cases (key TEXT PRIMARY KEY, admission TEXT NOT NULL, action TEXT,"
                " human_label TEXT, reviewer_rating INTEGER, phase TEXT NOT NULL DEFAULT 'open',"
                " deployed_at TEXT, outcome TEXT)"
            )
            db.execute("CREATE TABLE withdrawn (key TEXT PRIMARY KEY)")
        elif app_id != DB_ID or db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise RegisterError("Not a supported pilot register.")
        yield db


def open_observation(
    database: Path,
    *,
    consent_basis: str,
    source: str,
    tier: str,
    technology: str,
    change_type: str,
    partition: str | None = None,
    assessment: dict | Path | None = None,
    case: str | None = None,
    pre_cab_minutes: int | None = None,
    rework_count: int | None = None,
    evidence_completeness_pct: int | None = None,
    manual_fields_avoided: int | None = None,
) -> str:
    """Record the first admission and return only its opaque reference."""
    key = uuid.uuid4().hex if case is None else case
    if not isinstance(key, str) or not CASE.fullmatch(key):
        raise RegisterError("Use a lowercase, opaque UUIDv4 without hyphens.")
    row = {
        "schema_version": "pilot-observation-v1",
        "source": source,
        "consent_basis": consent_basis,
        "partition": partition,
        "tier": tier,
        "technology": technology,
        "change_type": change_type,
        "signal": "unknown" if source == "shadow" else None,
        "human_label": "unknown",
        "reviewer_rating": None,
        "override": None,
        "outcome": None,
        "pre_cab_minutes": pre_cab_minutes,
        "rework_count": rework_count,
        "evidence_completeness_pct": evidence_completeness_pct,
        "manual_fields_avoided": manual_fields_avoided,
    }
    # Reject inadmissible records before opening the register or reading raw evidence.
    if not validator("pilot-observation-v1").is_valid(row):
        raise RegisterError("Observation fields do not match schema v1.")
    if source == "baseline" and assessment is not None:
        raise RegisterError("A baseline cannot include an assessment.")
    with transaction(database, create=True) as db:
        if db.execute("SELECT 1 FROM withdrawn WHERE key=?", (key,)).fetchone():
            raise RegisterError("This case was withdrawn.")
        action = None
        if source == "shadow":
            row["signal"], action = first_signal(assessment)
        admission = json.dumps(row, sort_keys=True)
        prior = db.execute("SELECT admission, action FROM cases WHERE key=?", (key,)).fetchone()
        if prior is None:
            db.execute(
                "INSERT INTO cases(key,admission,action) VALUES(?,?,?)", (key, admission, action)
            )
        elif tuple(prior) != (admission, action):
            raise RegisterError("This case already has different first-observation data.")
    return key


def case_record(db: sqlite3.Connection, key: str) -> sqlite3.Row:
    if not isinstance(key, str) or not CASE.fullmatch(key):
        raise RegisterError("Invalid case key.")
    current = db.execute("SELECT * FROM cases WHERE key=?", (key,)).fetchone()
    if current is None:
        raise RegisterError("Unknown or withdrawn case.")
    return current


def withdraw_observation(database: Path, case: str) -> None:
    """Erase row content and retain only the revoked opaque key against replay."""
    with transaction(database) as db:
        if db.execute("SELECT 1 FROM withdrawn WHERE key=?", (case,)).fetchone():
            return
        case_record(db, case)
        db.execute("DELETE FROM cases WHERE key=?", (case,))
        db.execute("INSERT INTO withdrawn VALUES(?)", (case,))


def label_observation(
    database: Path, case: str, human_label: str, reviewer_rating: int | None = None
) -> None:
    if human_label not in ("needs_review", "ready", "unknown"):
        raise RegisterError("Invalid blind label.")
    if reviewer_rating is not None and (
        type(reviewer_rating) is not int or not 1 <= reviewer_rating <= 5
    ):
        raise RegisterError("Invalid reviewer rating.")
    with transaction(database) as db:
        current = case_record(db, case)
        if current["human_label"] is not None:
            if (current["human_label"], current["reviewer_rating"]) == (
                human_label,
                reviewer_rating,
            ):
                return
            raise RegisterError("The blind label has already been sealed.")
        db.execute(
            "UPDATE cases SET human_label=?,reviewer_rating=? WHERE key=?",
            (human_label, reviewer_rating, case),
        )


def utc_now() -> datetime:
    return datetime.now(UTC)


def record_followup(
    database: Path,
    case: str,
    event: str,
    *,
    change_failed: bool | None = None,
    unplanned_rollback: bool | None = None,
    change_incident: bool | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> None:
    flags = (change_failed, unplanned_rollback, change_incident)
    if event == "outcome":
        if any(type(flag) is not bool for flag in flags):
            raise RegisterError("Record all three observed outcome flags.")
        if not change_failed and (unplanned_rollback or change_incident):
            raise RegisterError("A rollback or incident requires a failed change.")
    elif event not in ("deploy", "not-deployed", "lost") or any(flag is not None for flag in flags):
        raise RegisterError("Invalid follow-up event.")
    with transaction(database) as db:
        current = case_record(db, case)
        if current["human_label"] is None:
            raise RegisterError("Seal the blind label before recording follow-up.")
        phase = current["phase"]
        if event == phase or (event == "deploy" and current["deployed_at"] is not None):
            return
        now = clock()
        if now.utcoffset() is None:
            raise RegisterError("A timezone-aware clock is required.")
        now = now.astimezone(UTC)
        if phase == "open" and event in {"deploy", "not-deployed"}:
            deployed = now.isoformat() if event == "deploy" else None
            db.execute(
                "UPDATE cases SET phase=?,deployed_at=? WHERE key=?", (event, deployed, case)
            )
            return
        if event == "lost" and phase == "deploy":
            db.execute("UPDATE cases SET phase='lost' WHERE key=?", (case,))
            return
        if event != "outcome" or phase not in {"deploy", "complete"}:
            raise RegisterError("This event is incompatible with the recorded follow-up.")
        outcome = json.dumps(
            {
                "change_failed": change_failed,
                "unplanned_rollback": unplanned_rollback,
                "change_incident": change_incident,
            },
            sort_keys=True,
        )
        if phase == "complete":
            if outcome == current["outcome"]:
                return
            raise RegisterError("A confirmed outcome cannot be replaced.")
        if now < datetime.fromisoformat(current["deployed_at"]) + WINDOW:
            raise RegisterError("Seven full days of deployment follow-up are required.")
        db.execute("UPDATE cases SET phase='complete',outcome=? WHERE key=?", (outcome, case))


def _stored_row(record: sqlite3.Row, check: Draft202012Validator) -> dict:
    row = json.loads(record["admission"], object_pairs_hook=unique_keys)
    if not isinstance(row, dict):
        raise RegisterError("Invalid observation.")
    row.update(
        human_label=record["human_label"],
        reviewer_rating=record["reviewer_rating"],
        outcome=(
            json.loads(record["outcome"], object_pairs_hook=unique_keys)
            if record["outcome"] is not None
            else None
        ),
    )
    if not check.is_valid(row):
        raise RegisterError("Stored observation failed schema validation.")
    return row


def metrics(
    database: Path,
    *,
    cohort: str,
    synthetic_only: bool = False,
    minutes_per_false_alert: int | None = None,
) -> dict:
    """Read a single consent class and cohort in one private database snapshot."""
    from scripts.pilot_metrics import summarize

    if cohort not in COHORTS or type(synthetic_only) is not bool:
        raise RegisterError("Invalid metrics selection.")
    if minutes_per_false_alert is not None and (
        cohort == "baseline"
        or type(minutes_per_false_alert) is not int
        or not 0 <= minutes_per_false_alert <= 525600
    ):
        raise RegisterError("Specify an estimated review time only for a shadow cohort.")
    basis = "synthetic_fixture" if synthetic_only else "obtained_before_collection"
    source, partition = ("baseline", None) if cohort == "baseline" else ("shadow", cohort)
    check = validator("pilot-observation-v1")
    rows = []
    phases: Counter[str] = Counter()
    with transaction(database) as db:
        records = db.execute(
            "SELECT admission,human_label,reviewer_rating,outcome,phase FROM cases"
            " WHERE json_extract(admission,'$.consent_basis')=?"
            " AND json_extract(admission,'$.source')=?"
            " AND json_extract(admission,'$.partition') IS ?",
            (basis, source, partition),
        )
        for record in records:
            if record["human_label"] is None:
                raise RegisterError("Seal pending labels before measuring this cohort.")
            row = _stored_row(record, check)
            phase = record["phase"]
            if phase not in ("open", "deploy", "not-deployed", "lost", "complete") or (
                (phase == "complete") != (row["outcome"] is not None)
            ):
                raise RegisterError("Inconsistent follow-up state.")
            rows.append(row)
            phases[phase] += 1
    return summarize(rows, phases, cohort=cohort, basis=basis, minutes=minutes_per_false_alert)


def export(db: sqlite3.Connection, output: Path, database: Path, synthetic_only: bool) -> int:
    path = local_path(output, private=True)
    journals = {
        database.with_name(database.name + ending) for ending in ("-wal", "-shm", "-journal")
    }
    if path.exists() or path in journals:
        raise RegisterError("Select a new output file distinct from the database and its journals.")
    basis = "synthetic_fixture" if synthetic_only else "obtained_before_collection"
    where = " WHERE json_extract(admission,'$.consent_basis')=?"
    if db.execute(
        "SELECT 1 FROM cases" + where + " AND human_label IS NULL LIMIT 1", (basis,)
    ).fetchone():
        raise RegisterError("Seal pending labels before exporting.")
    check = validator("pilot-observation-v1")
    temp = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    )
    count = 0
    try:
        with temp:
            for record in db.execute(
                "SELECT admission,human_label,reviewer_rating,outcome FROM cases"
                + where
                + " ORDER BY key",
                (basis,),
            ):
                row = _stored_row(record, check)
                temp.write(json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n")
                count += 1
        # Publish a complete file atomically, even if another writer claimed this destination.
        if os.name == "nt":
            os.rename(temp.name, path)  # Windows rename fails when the destination exists.
        else:
            os.link(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    return count


def parser() -> argparse.ArgumentParser:
    cli = Parser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--db", type=Path, required=True)
    commands = cli.add_subparsers(dest="command", required=True)
    op = commands.add_parser("open")
    op.add_argument("--case", help="Optional preallocated lowercase UUIDv4 hex for retries")
    op.add_argument("--assessment", type=Path)
    for field in ("consent_basis", "source", "tier", "technology", "change_type", "partition"):
        op.add_argument("--" + field.replace("_", "-"), required=field != "partition")
    for field in METRICS:
        op.add_argument("--" + field.replace("_", "-"), type=int)
    for name in ("label", "deploy", "outcome", "not-deployed", "lost", "withdraw"):
        command = commands.add_parser(name)
        command.add_argument("case")
        if name == "label":
            command.add_argument(
                "--human-label", choices=("needs_review", "ready", "unknown"), required=True
            )
            command.add_argument("--reviewer-rating", choices=range(1, 6), type=int)
        if name == "outcome":
            for flag in ("change-failed", "unplanned-rollback", "change-incident"):
                command.add_argument("--" + flag, choices=("yes", "no"), required=True)
    output = commands.add_parser("export")
    output.add_argument("--output", type=Path, required=True)
    output.add_argument("--synthetic-only", action="store_true")
    summary = commands.add_parser("metrics", help="Private counts for one sealed cohort")
    summary.add_argument("--cohort", required=True, choices=COHORTS)
    summary.add_argument("--synthetic-only", action="store_true")
    summary.add_argument(
        "--minutes-per-false-alert", type=int, help="Assumed minutes per false alert, shadow only"
    )
    return cli


def main(argv: list[str] | None = None, *, clock: Callable[[], datetime] = utc_now) -> int:
    try:
        args = parser().parse_args(argv)
        path = args.db
        message = "OK"
        if args.command == "open":
            options = vars(args).copy()
            del options["command"], options["db"]
            message = open_observation(path, **options)
        elif args.command == "metrics":
            report = metrics(
                path,
                cohort=args.cohort,
                synthetic_only=args.synthetic_only,
                minutes_per_false_alert=args.minutes_per_false_alert,
            )
            message = json.dumps(report, sort_keys=True, indent=2)
        elif args.command == "export":
            with transaction(path) as db:
                database = local_path(path, private=True)
                message = f"rows={export(db, args.output, database, args.synthetic_only)}"
        elif args.command == "label":
            label_observation(path, args.case, args.human_label, args.reviewer_rating)
        elif args.command == "withdraw":
            withdraw_observation(path, args.case)
        elif args.command == "outcome":
            record_followup(
                path,
                args.case,
                "outcome",
                change_failed=args.change_failed == "yes",
                unplanned_rollback=args.unplanned_rollback == "yes",
                change_incident=args.change_incident == "yes",
                clock=clock,
            )
        else:
            record_followup(path, args.case, args.command, clock=clock)
        print(message)
        return 0
    except RegisterError as error:
        print(error, file=sys.stderr)
    except (OSError, sqlite3.Error, ValueError, RecursionError):
        print("Local register operation failed.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
