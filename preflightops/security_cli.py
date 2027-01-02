"""Standalone offline import of security evidence, isolated from operational telemetry."""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path
from typing import NoReturn

from .security_evidence import evaluate_security, serialize_security


class _PrivateParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse normally echoes unrecognized arguments and their values.
        raise ValueError


def _local_path(value: str) -> Path:
    if (
        not value.strip()
        or not value.isprintable()
        or value.replace("\\", "/").startswith("//")
        or value.endswith(("/", "\\"))
        or ":" in os.path.splitdrive(value)[1]
    ):
        raise ValueError
    path = Path(value).absolute()
    if path.drive.startswith("\\\\"):
        raise ValueError
    # Check ancestors from the root before following any path component.
    for directory in reversed(path.parents):
        entry = directory.lstat()
        if not stat.S_ISDIR(entry.st_mode) or (
            getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError
    return path.parent.resolve(strict=True) / path.name


def security_cli(argv: list[str]) -> int:
    """Write one new summary. Only a complete, clear import exits successfully."""
    parser = _PrivateParser(
        prog="preflightops security",
        description="Import local security evidence offline. Keep input directories private.",
        allow_abbrev=False,
        add_help=False,
    )
    parser.add_argument(
        "--manifest", action="append", required=True, metavar="PATH", help="Security input v1."
    )
    parser.add_argument(
        "--output",
        action="append",
        required=True,
        metavar="PATH",
        help="New summary file outside the manifest directory.",
    )
    if argv in (["--help"], ["-h"]):
        parser.print_help()
        return 0
    try:
        args = parser.parse_args(argv)
        if len(args.manifest) != 1 or len(args.output) != 1:
            raise ValueError
        manifest = _local_path(args.manifest[0])
        output = _local_path(args.output[0])
        if manifest.lstat().st_nlink != 1 or any(
            parent.samefile(manifest.parent) for parent in output.parents
        ):
            raise ValueError
        # Windows can follow a dangling file symlink even with O_EXCL.
        # Inspect the directory entry itself and keep exclusive creation below.
        try:
            output.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        print("Invalid input. See preflightops security --help.", file=sys.stderr)
        return 2
    try:
        report = evaluate_security(manifest)
        payload = serialize_security(report).encode("utf-8")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(output, flags, 0o600), "wb") as handle:
            handle.write(payload)
        print(report["security_risk"], report["evidence_confidence"], report["recommendation"])
    except (OSError, ValueError):
        print("Security manifest unavailable or summary could not be written.", file=sys.stderr)
        return 2
    return 0 if report["recommendation"] == "NO_FINDINGS" else 1
