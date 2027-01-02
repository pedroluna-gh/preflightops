# Security evidence profiles

The Security Intelligence development branch accepts **local, completed exports**. Collection, tool configuration, permissions, freshness and commit identity belong to the trusted producer pipeline. No scanner runs inside the importer. Keep raw files in a private temporary directory, outside the checkout and separate from published artifacts. Remove them after processing.

## Try the development build

The command and Action input below require a revision containing the security interfaces. Keep the published v0.5.0 installation unchanged until you adopt a release that includes them.

With this checkout installed, run each command once from the project root. Use a new output name for every retry. These [synthetic reports](../examples/security-inputs/) contain no live alerts.

```sh
preflightops security --manifest examples/security-inputs/clear.json --output clear-summary.json
preflightops security --manifest examples/security-inputs/review.json --output review-summary.json
preflightops security --manifest examples/security-inputs/block.json --output block-summary.json
```

| Case | Console summary | Exit | Operator response |
| --- | --- | ---: | --- |
| Five completed exports | `NONE COMPLETE NO_FINDINGS` | 0 | Continue the separate operational review. |
| CodeQL failed | `UNKNOWN PARTIAL REVIEW` | 1 | Resolve the failed analysis and import a fresh set. |
| Gitleaks finding and CodeQL failure | `CRITICAL PARTIAL BLOCK` | 1 | Inspect the finding in the producer and restore missing coverage. |
| Bad manifest or unsafe destination | No usable summary | 2 | Fix the input or destination and retry. |

A failed source inside a readable manifest yields uncertainty, even when every other source is clear. The command accepts no telemetry flags. A successful write creates a new file outside the input directory. Use real local directories, keep them private and stable, and restrict access with filesystem ACLs on Windows. Do not use links, network paths or existing output files. Ignore partial files after an I/O failure.

## GitHub Action

To test a trusted checkout of this revision, add this step after your producer jobs have placed a manifest and exports in a private directory on the runner. Never execute a local Action from an untrusted pull request with access to privileged data. Pin a reviewed commit in consumer workflows.

```yaml
- name: Review change and scanner evidence
  uses: ./
  id: review
  with:
    services: examples/services-low-risk.yaml
    change: examples/change-low-risk.yaml
    auto-detect-changes: "false"
    security-manifest: ${{ runner.temp }}/inputs/manifest.json
    fail-on: critical
```

`security-manifest` is opt-in. When omitted there is no security result. When present, the Action writes a new summary in a separate private subdirectory under `RUNNER_TEMP`. Outputs are `security-report-path`, `security-risk`, `security-confidence` and `security-recommendation`. The summary is local to the job. Keep raw exports private and remove them according to your retention policy. Use opaque path names because the runner may log input values.

The operational report and `risk-level` keep their original meanings. A technical security recommendation of REVIEW or BLOCK fails the step even with `fail-on: none`. Conversely, clean security results cannot override an operational failure. Treat missing outputs and command failures as unavailable evidence. Do not combine security import with private observation or live ticket delivery. Keep operational destinations outside the input directory. Installation and optional change detection can require network access. The importer itself reads only local files.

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

Start with synthetic evidence. Add one trusted producer at a time and include an explicit failed or skipped entry for any required source you could not collect. Retain the operational gate and human approval. To roll back, remove the optional input and dependent output references or restore the previous reviewed Action pin. Preserve dependency patches in maintained deployments. No evidence migration is required.
