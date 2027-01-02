# Security evidence profiles

The Security Intelligence development branch accepts **local, completed exports**. Collection, tool configuration, permissions, freshness and commit identity belong to the trusted producer pipeline. No scanner runs inside the importer. Keep raw files in a private temporary directory, outside the checkout and separate from published artifacts. Remove them after processing.

## Producer contract

Generate a [security-input-v1 manifest](../schemas/security-input-v1.schema.json) in a trusted job. Use a new directory for every assessment. For each required producer, include exactly one entry, even when it fails. A complete example of the input shape follows.

```json
{
  "schema_version": "security-input-v1",
  "sources": {
    "codeql": {"format":"sarif","file":"codeql.sarif","status":"success","complete":true},
    "dependabot": {"format":"json","file":"alerts.json","status":"success","complete":true},
    "trivy": {"format":"json","file":"image.json","status":"success","complete":true},
    "gitleaks": {"format":"json","file":"redacted.json","status":"success","complete":true},
    "sarif": {"format":"sarif","file":"additional.sarif","status":"success","complete":true}
  }
}
```

A subset of sources is valid. Omitted sources are outside the assessment. A producer that did not run must be represented by `{"status":"skipped"}` if required. Use `{"status":"failed"}` on execution, authorization or export error. Only declare `success` and `complete: true` if every expected result for this assessment was collected. Distinguish a producer's documented findings exit from execution errors. Never blindly turn nonzero exits into success.

Use unique simple filenames ending in .json or .sarif in the manifest directory. The importer accepts up to 16 KiB for the manifest and 8 MiB per report in UTF-8. No remote references, links to report files, repeated file names or duplicate JSON keys. Invalid envelopes abort evaluation. An invalid source becomes UNKNOWN. Keep the directory immutable while reading.

| Producer | Accepted export and interpretation |
| --- | --- |
| [CodeQL](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Self-contained SARIF 2.1.0. Combine all required languages as runs. Driver and extension rules are resolved locally. |
| [Dependabot](https://docs.github.com/en/rest/dependabot/alerts#list-dependabot-alerts-for-a-repository) | Flatten **all** REST pages for one repository into one array with unique alert numbers. Open alerts count at the higher of advisory and vulnerability severity. Repository alerts may predate a PR and can miss changes to its dependency graph. |
| [Trivy](https://trivy.dev/latest/docs/configuration/reporting/) | JSON SchemaVersion 2 with targets, or SARIF. Native findings cover vulnerabilities, failing misconfigurations, secrets and license findings. A fix being available still counts. Targetless reports are indeterminate. |
| [Gitleaks](https://github.com/gitleaks/gitleaks) | Redacted JSON array or SARIF. Each finding counts as CRITICAL. Protect the original even with redaction enabled. |
| [Other SARIF](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning) | One additional SARIF 2.1.0 export, possibly with multiple runs. Include explicit result arrays and rule references. Do not submit the same analysis twice. |

## Reading the summary

The [security-report-v1 summary](../schemas/security-report-v1.schema.json) counts observations, not unique vulnerabilities. It omits identifiers, locations, free text, file names and traces. Investigate details in the producer's protected interface. Observations can overlap across tools. Evidence is deterministic for the same files and inputs.

- Security risk is the highest known severity. NONE requires complete imports with no findings. UNKNOWN covers missing or unrated evidence without a known severity.
- Evidence confidence describes import completeness for **requested sources only**. COMPLETE, PARTIAL and NONE say nothing about reachability, authenticity or tool coverage beyond the declaration. Always check this field alongside severity.
- A CRITICAL observation recommends BLOCK even with another failed source. Other findings and uncertainty recommend REVIEW. NO_FINDINGS carries no approval. The human decision remains NOT_RECORDED.
- SARIF security scores use cutoffs 0.1, 4, 7 and 9. Diagnostic note, warning and error map to LOW, MEDIUM and HIGH when a security score is absent. Unrated results remain uncertain. Suppression metadata never grants a waiver.

The supported subset rejects ambiguous rule references and unsupported formats. It cannot detect a stale, forged, filtered or truncated export that the producer incorrectly marks complete. Protect job definitions and artifact provenance. Keep operational risk, security findings and human approval independent.

## Compatibility and rollback

This import layer adds no dependency and changes no legacy report schema. Reverting its implementation commit removes the importer without undoing the separate toolchain patch. Existing v0.5.0 consumers keep their published pin.
