"""Reduce local producer JSON to severity labels without retaining finding content."""

from __future__ import annotations

from collections.abc import Iterator

_INVALID = "Invalid or incomplete security report."
_SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
_REPORT_KEYS = {
    "SchemaVersion",
    "Trivy",
    "ReportID",
    "CreatedAt",
    "ArtifactID",
    "ArtifactName",
    "ArtifactType",
    "Metadata",
    "Results",
}
_RESULT_KEYS = {
    "Target",
    "Class",
    "Type",
    "Packages",
    "MisconfSummary",
    "Misconfigurations",
    "Vulnerabilities",
    "Secrets",
    "Licenses",
    "CustomResources",
    "CryptoAssets",
}


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or any(
        k in value for k in ("error", "errors", "Error", "Errors")
    ):
        raise ValueError(_INVALID)
    return value


def _rows(value: object) -> Iterator[dict[str, object]]:
    if not isinstance(value, list):
        raise ValueError(_INVALID)
    for item in value:
        yield _object(item)


def _required(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(_INVALID)
    return value


def _severity(value: object) -> str:
    label = _required(value).upper()
    if label not in (*_SEVERITIES, "UNKNOWN"):
        raise ValueError(_INVALID)
    return label


def _dependabot(data: object) -> Iterator[str]:
    # A single repository's complete, flattened REST export. A duplicate alert
    # number can indicate overlapping pages or a mix of different repositories.
    seen: set[int] = set()
    for alert in _rows(data):
        number = alert.get("number")
        state = alert.get("state")
        if type(number) is not int or not 0 < number < 2**63 or number in seen:
            raise ValueError(_INVALID)
        seen.add(number)
        if state not in ("open", "fixed", "dismissed", "auto_dismissed"):
            raise ValueError(_INVALID)
        labels = [
            _severity(_object(alert[key]).get("severity"))
            for key in ("security_vulnerability", "security_advisory")
            if key in alert
        ]
        if not labels or "UNKNOWN" in labels:
            raise ValueError(_INVALID)
        if state == "open":
            yield max(labels, key=_SEVERITIES.index)


def _trivy(data: object) -> Iterator[str]:
    # Reject unsupported sections (including experimental modified findings)
    # instead of silently reporting a clean scan on schema drift.
    report = _object(data)
    version = report.get("SchemaVersion")
    if type(version) is not int or version != 2 or report.keys() - _REPORT_KEYS:
        raise ValueError(_INVALID)
    if not report.get("Results"):
        raise ValueError(_INVALID)
    for result in _rows(report["Results"]):
        _required(result.get("Target"))
        if result.keys() - _RESULT_KEYS:
            raise ValueError(_INVALID)
        for finding in _rows(result.get("Vulnerabilities", [])):
            _required(finding.get("VulnerabilityID"))
            yield _severity(finding.get("Severity"))
        for finding in _rows(result.get("Secrets", [])):
            _required(finding.get("RuleID"))
            severity = _severity(finding.get("Severity"))
            yield "HIGH" if severity in ("LOW", "MEDIUM") else severity
        for finding in _rows(result.get("Licenses", [])):
            _required(finding.get("Name"))
            yield _severity(finding.get("Severity"))
        failures = 0
        for finding in _rows(result.get("Misconfigurations", [])):
            _required(finding.get("ID"))
            status = finding.get("Status")
            if status == "FAIL":
                failures += 1
                yield _severity(finding.get("Severity"))
            elif status == "EXCEPTION":
                yield "UNKNOWN"
            elif status != "PASS":
                raise ValueError(_INVALID)
        if "MisconfSummary" in result:
            summary = _object(result["MisconfSummary"])
            count = summary.get("Failures")
            successes = summary.get("Successes", 0)
            if (
                summary.keys() - {"Successes", "Failures"}
                or type(successes) is not int
                or successes < 0
                or type(count) is not int
                or count != failures
            ):
                raise ValueError(_INVALID)


def parse_native(data: object, source: str) -> list[str]:
    """Parse bounded JSON after the caller verifies producer completion and scope."""
    if source == "dependabot":
        return list(_dependabot(data))
    if source == "trivy":
        return list(_trivy(data))
    if source == "gitleaks":
        labels = []
        for finding in _rows(data):
            _required(finding.get("RuleID"))
            _required(finding.get("File"))
            # Gitleaks has no native severity. Never inspect Match or Secret.
            labels.append("CRITICAL")
        return labels
    raise ValueError(_INVALID)
