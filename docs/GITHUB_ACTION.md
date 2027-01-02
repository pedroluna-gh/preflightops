# GitHub Action Usage

Use this guide to evaluate the **v0.6.0** interfaces. The examples pin the
[integration commit](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/action.yml),
which still reports package version `0.5.0`. For production, verify the
release and its commit against the [Marketplace listing](https://github.com/marketplace/actions/preflightops)
before updating your approved pin.

## Example workflow

Save this as `.github/workflows/preflightops.yml` in the consuming repository.

Use the [read-only workflow](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/.github/workflows/read-only-review.yml) on GitHub Cloud with synthetic or approved files. It evaluates explicit operational inputs and writes a short visible job summary. Specify the target environment and review [production scope](SCHEMA.md#check-the-deployment-target) before upgrading.

```yaml
name: Advisory change review
on: [pull_request]
permissions:
  contents: read
jobs:
  assess:
    uses: pedroluna-gh/preflightops/.github/workflows/read-only-review.yml@7189d8564bf44ff3c609d32091fcd353534dc1c7
    with:
      services: services.yaml
      change: change.yaml
```

Use [the local package kit](OFFLINE_INSTALL.md) for restricted networks. For a blinded study, use [private observation](PILOT_RUNBOOK.md) in a custodian-controlled environment. A visible summary would disclose the recommendation before human review.

For explicit scanners, add `terraform_json`, `kubernetes` and `monitors` as needed under `with`. Set `policy` to the name of a built-in policy. Use only the data files needed for the review. An explicit missing file fails the job. The visible review stays advisory even for a critical risk. Independent approval and operational action remain with the team.

The [consumer demo](https://github.com/pedroluna-gh/preflightops-demo) includes synthetic files. Its [original PR](https://github.com/pedroluna-gh/preflightops-demo/pull/1) documents a historical comment-based workflow. The source project also has a manual workflow for LOW, HIGH and CRITICAL examples. See [consumer installation and recovery](CONSUMER_INSTALL.md) for permissions, data flow and rollback.

## Using the composite action

The composite Action sets up Python, installs the package, runs the assessment and applies the selected risk threshold. Use the reusable job above for the locked runtime. The composite installer resolves dependency ranges.

### Optional security evidence

Use the composite Action for security imports. The reusable workflow above
accepts operational inputs only. After checkout, have a trusted producer
place a [security-input-v1 manifest](../schemas/security-input-v1.schema.json)
and its completed exports in a new private directory on the same runner.
Add this step to a job with read-only repository access.

```yaml
- name: Review operational and security risk
  id: review
  uses: pedroluna-gh/preflightops@7189d8564bf44ff3c609d32091fcd353534dc1c7
  with:
    services: services.yaml
    change: change.yaml
    auto-detect-changes: "false"
    security-manifest: ${{ runner.temp }}/inputs/manifest.json
    fail-on: critical
```

The importer reads local CodeQL SARIF, Dependabot JSON, Trivy and Gitleaks
JSON or SARIF, and other supported SARIF 2.1.0 reports. It never runs the
scanners. The producer must verify provenance, commit identity, freshness and
completeness. List every required source, including failed or skipped runs.
Omitted sources are outside the review. See the [export formats and synthetic
examples](SECURITY_EVIDENCE.md).

Use opaque paths because the runner may log input values. Keep raw exports
outside the checkout, separate from operational inputs and outputs. Keep the
directory private and unchanged during import. Never upload it as a job
artifact. Remove it after use according to your retention policy. Run private
observation and live Jira or ServiceNow delivery in separate jobs. The Action
rejects `observe-only: "true"`, `jira` and `servicenow` with a security manifest.
Setup and installation can require network access even with discovery disabled.

Omit `security-manifest` to retain the operational workflow. The four security
outputs then have no value. A missing result never counts as a clean import.

| Composite output | Meaning |
| --- | --- |
| `security-report-path` | New [security-report-v1 summary](../schemas/security-report-v1.schema.json) in a private subdirectory of `RUNNER_TEMP`. Read it in the same job. |
| `security-risk` | Highest known severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), `UNKNOWN` for unresolved evidence without a known severity, or `NONE` for a complete, clear import. |
| `security-confidence` | Completeness of the requested sources only, reported as `COMPLETE`, `PARTIAL` or `NONE`. |
| `security-recommendation` | `BLOCK` for a critical finding, `REVIEW` for other findings or uncertainty, or `NO_FINDINGS` for a complete import with no findings. |

The operational `risk-level`, `risk-score` and reports keep their existing
meaning. If CodeQL fails while a Gitleaks export has a critical finding, the
security result remains `CRITICAL PARTIAL BLOCK`. If the remaining sources
are clear, the failed scan still requires review. The summary omits raw
findings and records the human decision as `NOT_RECORDED`.

- **Exit 0** requires both a passing operational gate and, when requested,
  `NONE COMPLETE NO_FINDINGS`. Deployment approval stays with the reviewer.
- **Exit 1** includes `REVIEW` or `BLOCK` even with `fail-on: none`. A completed
  assessment still exposes the separate operational and security outputs.
- **Exit 2** covers invalid manifests, unsafe paths and inconsistent CLI
  results. Treat the evaluation as unavailable. A malformed individual source
  in a valid manifest produces uncertainty and cannot pass the security gate.

To migrate, try the synthetic inputs in a separate job before making the
security gate required. To roll back, remove the optional input and references
to its four outputs. If needed, restore your last approved revision and verify
the operational reports. Keep the existing scanner checks and human review in
place until the import is restored.

### Inputs

| Input | Required | Default | Description |
| --- | --- | --- | --- |
| `services` | yes | — | Path to the service catalog YAML file. |
| `change` | yes | — | Path to the change request YAML file. |
| `terraform` | no | `""` | Optional Terraform plan/diff text file. |
| `terraform-json` | no | `""` | Optional structured `terraform show -json` plan. |
| `k8s` | no | `""` | Optional Kubernetes manifest YAML file. |
| `policy` | no | `""` | Built-in policy pack name or policy YAML path. |
| `policy-public-key` | Policy v2 only | `""` | Trusted Ed25519 public-key file for an active Policy Bundle v2. |
| `waiver` | no | `""` | Signed Waiver Contract v1 file; records an exception without lowering risk or approving. |
| `waiver-public-key` | Waiver only | `""` | Trusted Ed25519 waiver public-key file. |
| `monitors` | no | `""` | Optional offline monitor inventory YAML path. |
| `security-manifest` | no | `""` | Private local manifest of completed security exports. Enables a separate gate. |
| `changed-files` | no | `""` | Optional newline/JSON file manifest; auto-detected in PR runs when blank. |
| `auto-detect-changes` | no | `true` | Fetch PR filenames and infer scanner scope. |
| `output` | no | `preflightops-report.md` | Path to write the Markdown report. |
| `json-output` | no | `preflightops-report.json` | Path to write the JSON report. |
| `evidence-v2-output` | no | `""` | Signed DSSE Evidence Contract v2 path; requires the protected `PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY` environment secret. |
| `evidence-v1-output` | no | `""` | Optional compatibility v1 output emitted beside v2. |
| `evidence-data-classification` | no | `internal` | `public`, `internal`, `confidential`, or `restricted`. |
| `html-output` | no | `""` | Optional dependency-free static HTML report path. |
| `github-comment-output` | no | `preflightops-comment.md` | Compact PR comment Markdown path. |
| `assessment-output` | no | empty | New private path for the first Assessment Contract v1. |
| `assessment-change-id` | no | run alias | Opaque, non-sensitive change alias. |
| `observe-only` | no | `false` | Isolate first observation and suppress risk outputs. |
| `assessment-contract` | no | `""` | Existing Assessment Contract v1 to render instead of generating a new contract. |
| `assessment-report-json-output` | no | `""` | Canonical Assessment Report v1 JSON path. |
| `assessment-report-markdown-output` | no | `""` | Full Assessment Report v1 Markdown path. |
| `assessment-pr-summary-output` | no | `""` | Bounded pull request summary path. |
| `assessment-ticket-summary-output` | no | `""` | Bounded ticket summary path. |
| `assessment-automation-details` | no | `true` | Include bounded automation details in assessment reports. |
| `full-report-url` | no | current run | Optional HTTP(S) workflow/artifact link. |
| `ticket-output` | no | `""` | Optional path to write a ServiceNow/Jira-ready change ticket summary. |
| `ticket-template` | no | `""` | Optional path to a YAML or JSON ticket template. |
| `servicenow` | no | `""` | Optional ServiceNow instance URL for opt-in live ticket push. |
| `servicenow-mapping` | no | `""` | Optional versioned evidence-field mapping YAML/JSON. |
| `servicenow-change` | no | `""` | Existing Change number/sys_id; missing records fail closed. |
| `servicenow-attach-evidence` | no | `false` | Attach and deduplicate the JSON evidence package. |
| `servicenow-dry-run` | no | `false` | Render a validated preview with no credentials or network. |
| `servicenow-preview-output` | no | `servicenow-preview.json` | Path for the dry-run payload. |
| `jira` | no | `""` | Optional Jira base URL for opt-in live ticket push. |
| `assume-yes` | no | `"false"` | Skip confirmation prompts for an explicitly requested live push. |
| `fail-on` | no | `critical` | Minimum risk level that fails the action: `none`, `low`, `medium`, `high`, `critical`. |
| `python-version` | no | `3.11` | Python version to set up. |

### Outputs

- Operational results include `risk-level`, `risk-score`, `report-path`,
  `json-report-path`, `ticket-path`, `html-report-path` and `github-comment-path`.
- Scope includes `changed-files-path`, `scanner-scope` (a comma-separated list
  such as `terraform,kubernetes`) and the [coverage checks](#coverage-checks).
- Optional contracts and renderings use `assessment-contract-path`,
  `assessment-report-json-path`, `assessment-report-markdown-path`,
  `assessment-pr-summary-path` and `assessment-ticket-summary-path`.
- Optional preview and evidence outputs are `servicenow-preview-path`,
  `evidence-v2-path` and `evidence-v1-path`.
- The [security outputs](#optional-security-evidence) are independent of the operational report.

### Coverage checks

Leave unused scanner inputs blank. When a path is supplied for `terraform`,
`terraform-json`, `k8s` or `monitors`, a missing, unreadable or empty file
is an input error (exit 2), including with `fail-on: none`. A missing manifest
explicitly supplied as `changed-files` is also an error. An invalid threshold,
an unknown risk level or an inconsistent CLI result fails the step.

Three additional outputs describe the assessment inputs. Check them before
using a completed job as evidence of scanner coverage.

- `change-detection` reports `provided`, `detected`, `disabled`,
  `not-applicable` or `unavailable`. When discovery is unavailable, require
  explicit inputs or manual scope review.
- `scanner-coverage` is JSON with keys `terraform` (text), `terraform-json`,
  `k8s` and `monitors`. Values are `explicit`, `automatic`, `inferred-only`
  or `not-requested`. For example, a changed Terraform module can yield
  `inferred-only` for structured analysis. Multiple candidate plans require
  an explicit selection. The status describes input selection, not the
  completeness, validity period or business relevance of the evidence.
- `monitor-scope-unknown` is `true` when required monitoring scope cannot
  be established. This prevents a passing risk gate even at low risk.
  With `fail-on: none`, the run can finish for observation and emits a
  warning. Successful execution in that mode never authorizes deployment.

For migration, remove placeholder paths or generate the files before this step.
On rollback, restore the previous approved revision and verify input presence
and scope independently until the coverage checks are restored.

### First assessment and independent delivery

`assessment-output` creates a new canonical
Assessment Contract v1 from the assessment that produced `json-report-path`.
The file must not exist and must be separate from every other output.
`assessment-contract-path` points to it. Set `assessment-change-id` to an
approved opaque alias or use the default GitHub run alias. The Action takes
the repository, revision, workflow, run and attempt from GitHub. Use the
CLI with `--governance-at` to replay at an explicit UTC instant.

For a blind observation, set `observe-only: "true"` and `assessment-output`.
Only the file path is emitted by the assessment step. Both LOW and CRITICAL
finish successfully if recording succeeded. No risk, reports, PR summaries,
signatures or ticket writes are emitted. A failed recording is an error.
Use a private runner and restrict the file to the custodian. Keep the reviewer
away from the input job logs and all artifacts until labeling is complete.
Never upload this file as a public artifact. See the [pilot protocol](PILOT_RUNBOOK.md).

For an ordinary review, the same output also supplies any requested assessment
renderings and signed evidence. An imported `assessment-contract` remains
available for rendering. Choose either import or generation. If signing a
contract, its expected alias and run must match the actual evaluation.
The Action rejects mixing live destinations with assessment handoff or
signing. [Use distinct jobs for evaluation, signing and delivery](VERIFIED_DELIVERY.md).
Revert by removing the new options and restoring the approved workflow. Never
replace a previously recorded first observation.

### Authenticated evidence output

Use [the three-job handoff](VERIFIED_DELIVERY.md) to evaluate without credentials, sign in a separate protected environment and verify independently. The [evidence contract](EVIDENCE_CONTRACT_V2.md) explains key management and dual output. For legacy trusted workflows the Action supports `evidence-v2-output` and `evidence-v1-output`. Keep keys away from untrusted code, caller inputs and event payloads.

### Automatic pull-request scope detection

In a `pull_request` workflow, detection parses the paginated GitHub API
response in memory. It can contain additional fields such as `patch`.
The manifest retains only each changed file's `filename` and `status`.
Use the minimum permissions needed by detection and commenting:

```yaml
permissions:
  contents: read
  pull-requests: write
```

`pull-requests: read` is sufficient when the workflow only generates artifacts.
Detection is bounded and never logs the token. If the
API is unavailable, the action emits a warning and continues with explicit
`terraform`, `terraform-json`, and `k8s` inputs. Set `auto-detect-changes: false`
to disable this network read, or provide `changed-files` locally. Python setup
and package installation can still require network access. For restricted
networks run the preinstalled CLI with a local manifest and integrations off.

Changed `.tf` files identify Terraform scope but are not treated as plan
evidence. For resource-level findings, commit or generate a structured
`terraform show -json` artifact and pass `terraform-json`. An unambiguous changed
Terraform JSON plan and valid Kubernetes manifests are loaded automatically;
multiple Terraform plans require an explicit selection.

### Compact comment and static HTML

The action writes `preflightops-comment.md` by default. It contains the risk
level near the top, a compact summary table, grouped findings, and the top three
actions. Publishing the file as a comment requires a separate authorized
workflow with write permissions. The read-only example above does not
post or update comments.

Set `html-output: preflightops-report.html` to create a self-contained report
for CAB reviewers. It has no JavaScript, remote CSS, fonts, or runtime
dependencies and can be uploaded with `actions/upload-artifact` alongside the
Markdown and JSON reports.

### Generate a local ticket summary

The setup downloads dependencies. With discovery disabled, the assessment and
ticket generation run locally without contacting a ticketing system.

```yaml
- uses: pedroluna-gh/preflightops@7189d8564bf44ff3c609d32091fcd353534dc1c7
  with:
    services: services.yaml
    change: change.yaml
    terraform: tfplan.txt
    k8s: k8s.yaml
    output: preflightops-report.md
    json-output: preflightops-report.json
    ticket-output: preflightops-ticket.md
    auto-detect-changes: false
    fail-on: critical
```

### Advanced example (opt-in live ServiceNow / Jira push)

Live push is **opt-in** and should only be enabled in trusted workflows. The
repository includes `.github/workflows/servicenow-demo.yml`, which separates a
network-free preview from an environment-protected live publication. It requires
an existing Change reference and explicit acknowledgement that ServiceNow/CAB
retain approval authority.

Keep live push disabled in the evaluator. Supply only the credentials needed by a separately authorized publisher. Jira creation is disabled unless `JIRA_ALLOW_CREATE=true` in the legacy integration. For a verified reference to an existing issue, follow the [delivery guide](VERIFIED_DELIVERY.md).

## Recommended repository files

Your application repository should include:

```text
services.yaml
change.yaml
tfplan.txt      # optional
k8s.yaml        # optional
```

---

## CLI and Action exit codes

The CLI uses these codes for the standard local assessment.

| Exit code | Meaning |
|---:|---|
| 0 | Risk level is not CRITICAL. |
| 1 | Risk level is CRITICAL. |
| 2 | Input, YAML, or runtime error. |

The composite Action applies the configured `fail-on` threshold separately.
For example, a MEDIUM assessment passes at `critical` and fails at `medium`.
At `none`, even a CRITICAL operational assessment can finish successfully.
The [security gate](#optional-security-evidence) still applies when requested.
Review the score and findings before deploying. Unknown monitor scope fails an enforced
gate. Missing required files and ambiguous inputs stop the step even in
advisory mode. See the [checkout canary rehearsal](CHECKOUT_REHEARSAL.md).

---

## Recommended workflow behavior

Start with private observations and a blinded human review. Use visible
comments only after the cohort is closed and publication is authorized.
Enforcement requires independent approval and evidence for each service
and risk stratum under the [pilot protocol](PILOT_RUNBOOK.md).

Recommended rollout:

1. Week 1: report only.
2. Week 2: fail on CRITICAL.
3. Later: fail on HIGH for tier-0 services.
