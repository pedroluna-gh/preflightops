"""Bind an opt-in first assessment and its renderings to the same technical result."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

import yaml

from ._version import __version__
from .assessment import (
    AssessmentContext,
    AssessmentContractError,
    adapt_legacy_assessment,
    serialize_assessment_v1,
    validate_assessment_v1,
)
from .auditable_report import (
    AuditableReportConfig,
    build_auditable_report_v1,
    render_assessment_markdown_v1,
    render_pr_summary_v1,
    render_ticket_summary_v1,
    serialize_auditable_report_v1,
)
from .bounded_input import (
    MAX_TEXT_BYTES,
    MAX_YAML_BYTES,
    MAX_YAML_DEPTH,
    MAX_YAML_NODES,
    validate_yaml_structure,
)
from .evidence import canonical_json, sha256_digest
from .risk_engine import RECOMMENDATIONS, SOURCE_ORDER

CONTRACT_INPUT = "assessment-contract"
REPORT_INPUTS = frozenset(
    {
        "assessment-report-json",
        "assessment-report-markdown",
        "assessment-pr-summary",
        "assessment-ticket-summary",
    }
)


def change_digest(change_doc: Mapping[str, Any]) -> str:
    """Hash the complete parsed change without emitting any of its content."""
    if not isinstance(change_doc, dict) or not isinstance(change_doc.get("change"), dict):
        raise AssessmentContractError("A complete change document is required.")
    try:
        stack: list[tuple[Any, int]] = [(change_doc, 0)]
        count = 0
        while stack:
            item, depth = stack.pop()
            count += 1
            if count > MAX_YAML_NODES or depth > MAX_YAML_DEPTH:
                raise ValueError
            if isinstance(item, dict):
                if not all(isinstance(k, str) for k in item):
                    raise ValueError
                stack.extend((child, depth + 1) for child in item.values())
            elif isinstance(item, list):
                stack.extend((child, depth + 1) for child in item)
            elif item is not None and not isinstance(item, (str, int, float, bool)):
                raise ValueError
        encoder = json.JSONEncoder(
            ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        digest = hashlib.sha256()
        size = 0
        for fragment in encoder.iterencode(change_doc):
            data = fragment.encode()
            size += len(data)
            if size > MAX_TEXT_BYTES:
                raise ValueError
            digest.update(data)
        return digest.hexdigest()
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise AssessmentContractError("Change must be bounded, JSON-compatible YAML.") from None


def change_input_digest(raw: bytes) -> str:
    """Validate a detached YAML change against the canonical evaluated input."""
    if len(raw) > MAX_YAML_BYTES:
        raise AssessmentContractError("Change exceeds the input budget.")
    try:
        text = raw.decode("utf-8")
        validate_yaml_structure(text)
        return change_digest(yaml.safe_load(text))
    except (ValueError, yaml.YAMLError, RecursionError):
        raise AssessmentContractError("Invalid detached change document.") from None


def _project(report: Mapping[str, Any]) -> dict[str, Any]:
    """Keep the binding independent of free text, raw infrastructure and file paths."""
    policy = report.get("policy_pack")
    if not isinstance(policy, Mapping) or not all(
        policy.get(k) for k in ("digest", "name", "version")
    ):
        raise AssessmentContractError("A resolved policy identity is required.")
    if report.get("preflightops_version", __version__) != __version__:
        raise AssessmentContractError("Risk report producer does not match this assessment.")
    level = report["risk_level"]
    if level not in RECOMMENDATIONS or not isinstance(report["triggered_rules"], list):
        raise AssessmentContractError("Invalid risk report.")
    if not isinstance(report["missing_controls"], list) or not all(
        re.fullmatch(r"[a-z0-9_-]+", name) for name in report["missing_controls"]
    ):
        raise AssessmentContractError("Invalid missing control identifier.")
    if not isinstance(report["monitor_validation"], Mapping):
        raise AssessmentContractError("Invalid monitoring status.")
    rules = []
    for rule in report["triggered_rules"]:
        name = rule["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}", name):
            raise AssessmentContractError("Invalid risk rule identifier.")
        if rule["source"] not in SOURCE_ORDER or rule["severity"] not in (
            "low",
            "medium",
            "high",
            "critical",
        ):
            raise AssessmentContractError("Unsupported risk rule metadata.")
        status = {}
        if "status" in rule:
            if str(rule["status"]).upper() not in {"ERROR", "UNKNOWN", "FAIL", "PASS"}:
                raise AssessmentContractError("Unsupported risk rule status.")
            status["status"] = str(rule["status"]).upper()
        # Descriptions can contain resource names, URLs and configuration fragments.
        rules.append(
            {
                "id": name,
                **status,
                "description": name.replace("-", " ").capitalize(),
                "source": rule["source"],
                "severity": rule["severity"],
                "score": rule["score"],
                "waiver_ids": sorted(rule.get("waiver_ids", [])),
            }
        )
    technical = {
        "service": report["service"],
        "environment": report["environment"],
        "change_type": report["change_type"],
        "risk_level": level,
        "risk_score": report["risk_score"],
        "recommendation": RECOMMENDATIONS[level],
        "triggered_rules": sorted(rules, key=canonical_json),
        "missing_controls": sorted(report["missing_controls"]),
        "policy_pack": dict(policy),
        "monitor_validation": report["monitor_validation"],
        "decision_record": report.get("decision_record", {}),
        "errors": ["Assessment error."] * len(report.get("errors", [])),
        "verified_waivers": [
            {key: item[key] for key in ("id", "digest", "rules", "expires_at") if key in item}
            for item in report.get("verified_waivers", [])
        ],
    }
    return technical


def build_bound_assessment(
    report: Mapping[str, Any],
    *,
    change_doc: Mapping[str, Any],
    change_id: str,
    timestamp: dt.datetime | str,
    context: AssessmentContext,
) -> dict[str, Any]:
    """Build the deterministic v1 contract from an engine result or its JSON report."""
    if not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", context.commit) and not (
        context.commit == "not-provided"
        and context.pipeline_name == "local"
        and context.actor_type == "human"
        and context.repository == "not-provided"
    ):
        raise AssessmentContractError("An immutable commit is required for a pipeline run.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}", change_id):
        raise AssessmentContractError("An opaque assessment change ID is required.")
    try:
        technical = _project(report)
        change_hash = change_digest(change_doc)
        if any(
            change_doc["change"].get(k, "") != technical[k]
            for k in ("service", "environment", "change_type")
        ):
            raise AssessmentContractError("Change and report have different scopes.")
        projection = {
            key: technical[key]
            for key in (
                "service",
                "environment",
                "change_type",
                "risk_level",
                "risk_score",
                "triggered_rules",
                "missing_controls",
            )
        }
        projection["policy_digest"] = technical["policy_pack"]["digest"]
        contract = adapt_legacy_assessment(
            technical,
            change_id=change_id,
            timestamp=timestamp,
            context=context,
            input_digests={
                "change": change_hash,
                "risk-report-v1": sha256_digest(canonical_json(projection)),
            },
        )
        if "assessment_id" in report and report["assessment_id"] != contract["assessment_id"]:
            raise AssessmentContractError("Risk report belongs to another assessment.")
        return contract
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise AssessmentContractError("Invalid risk report for assessment binding.") from exc


def verify_assessment_binding(
    contract: Mapping[str, Any],
    report: Mapping[str, Any],
    *,
    change_doc: Mapping[str, Any],
    change_id: str,
    context: AssessmentContext,
) -> None:
    """Reject any different evaluation, including a self-consistent but unrelated contract."""
    validate_assessment_v1(contract)
    rebuilt = build_bound_assessment(
        report,
        change_doc=change_doc,
        change_id=change_id,
        timestamp=contract["timestamp"],
        context=context,
    )
    if serialize_assessment_v1(rebuilt) != serialize_assessment_v1(contract):
        raise AssessmentContractError("Assessment does not match the risk report and run.")


def bound_artifacts(
    inputs: Mapping[str, bytes],
    *,
    full_report_url: str | None,
    include_automation_details: bool,
) -> dict[str, Any]:
    """Require canonical bytes and re-render each presentation supplied for signing."""
    if len(inputs[CONTRACT_INPUT]) > MAX_TEXT_BYTES:
        raise AssessmentContractError("Contract exceeds the input budget.")
    contract = json.loads(inputs[CONTRACT_INPUT].decode("utf-8"))
    if (
        not isinstance(contract, dict)
        or serialize_assessment_v1(contract) != inputs[CONTRACT_INPUT]
    ):
        raise AssessmentContractError("Canonical Assessment Contract v1 bytes are required.")
    if REPORT_INPUTS.intersection(inputs):
        config = AuditableReportConfig(include_automation_details=include_automation_details)
        report = build_auditable_report_v1(contract, config)
        expected = {
            "assessment-report-json": serialize_auditable_report_v1(report),
            "assessment-report-markdown": render_assessment_markdown_v1(report).encode(),
            "assessment-pr-summary": render_pr_summary_v1(report, full_report_url).encode(),
            "assessment-ticket-summary": render_ticket_summary_v1(report, full_report_url).encode(),
        }
        if any(inputs[name] != expected[name] for name in REPORT_INPUTS.intersection(inputs)):
            raise AssessmentContractError("A rendering does not match the assessment.")
    return contract
