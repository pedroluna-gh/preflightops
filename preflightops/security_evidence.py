"""Deterministic local import of precomputed security evidence. No scanner execution."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path, PureWindowsPath
from typing import Any

from preflightops.bounded_input import read_text
from preflightops.security_native import parse_native
from preflightops.security_sarif import parse_sarif

FORMATS = {
    "codeql": ("sarif",),
    "dependabot": ("json",),
    "trivy": ("json", "sarif"),
    "gitleaks": ("json", "sarif"),
    "sarif": ("sarif",),
}
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")
MAX_REPORT_BYTES = 8 * 1024 * 1024
_INVALID = "Invalid security manifest."
_ERRORS = (OSError, ValueError, RecursionError, OverflowError)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    record: dict[str, Any] = {}
    for key, value in pairs:
        if key in record:
            raise ValueError(_INVALID)
        record[key] = value
    return record


def _finite(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(_INVALID)
    return number


def _read_json(path: Path, budget: int) -> Any:
    return json.loads(
        read_text(path, max_bytes=budget),
        object_pairs_hook=_unique,
        parse_float=_finite,
        parse_constant=_finite,
    )


def _manifest(path: Path) -> dict[str, Any]:
    if str(path).startswith(("//", "\\\\")) or path.is_symlink():
        raise ValueError(_INVALID)
    data = _read_json(path, 16 * 1024)
    if (
        not isinstance(data, dict)
        or set(data) != {"schema_version", "sources"}
        or data["schema_version"] != "security-input-v1"
        or not isinstance(data["sources"], dict)
        or not data["sources"]
        or data["sources"].keys() - FORMATS.keys()
    ):
        raise ValueError(_INVALID)
    filenames = [
        item["file"].casefold()
        for item in data["sources"].values()
        if isinstance(item, dict) and isinstance(item.get("file"), str)
    ]
    if len(filenames) != len(set(filenames)):
        raise ValueError(_INVALID)
    return data["sources"]


def _read_source(root: Path, name: str, item: object) -> tuple[str, list[str]]:
    if not isinstance(item, dict) or item.keys() - {"status", "complete", "format", "file"}:
        return "INVALID", []
    if item.get("status") == "failed":
        return "FAILED", []
    if item.get("status") != "success" or item.get("complete") is not True:
        return "INCOMPLETE", []
    filename = item.get("file")
    fmt = item.get("format")
    if (
        fmt not in FORMATS[name]
        or not isinstance(filename, str)
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,120}\.(json|sarif)", filename)
        or PureWindowsPath(filename).is_reserved()
    ):
        return "INVALID", []
    path = root / filename
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            return "UNAVAILABLE", []
        data = _read_json(path, MAX_REPORT_BYTES)
        findings = (parse_sarif if fmt == "sarif" else parse_native)(data, name)
    except _ERRORS:
        return "INVALID", []
    return "UNRATED" if "UNKNOWN" in findings else "OK", findings


def evaluate_security(manifest: Path) -> dict[str, Any]:
    """Summarize requested sources only. No raw content or producer-controlled text escapes."""
    try:
        sources = _manifest(manifest)
    except _ERRORS:
        raise ValueError(_INVALID) from None
    results = {}
    counts = dict.fromkeys(SEVERITIES, 0)
    complete = 0
    for name, item in sorted(sources.items()):
        reason, findings = _read_source(manifest.parent, name, item)
        by_level = {key: findings.count(key) for key in SEVERITIES}
        for key, count in by_level.items():
            counts[key] += count
        state = "UNKNOWN"
        if reason == "OK":
            complete += 1
            state = "FINDINGS" if findings else "CLEAR"
        results[name] = {"status": state, "reason": reason, "counts": by_level}

    confidence = "COMPLETE" if complete == len(results) else "PARTIAL" if complete else "NONE"
    highest = next((key for key in SEVERITIES if counts[key]), "NONE")
    if highest == "NONE" and confidence != "COMPLETE":
        highest = "UNKNOWN"
    if highest == "CRITICAL":
        recommendation = "BLOCK"
    elif highest == "NONE":
        recommendation = "NO_FINDINGS"
    else:
        recommendation = "REVIEW"
    return {
        "schema_version": "security-report-v1",
        "sources": results,
        "counts": counts,
        "security_risk": highest,
        "evidence_confidence": confidence,
        "recommendation": recommendation,
        "human_decision": "NOT_RECORDED",
    }


def serialize_security(report: dict[str, Any]) -> str:
    return json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
