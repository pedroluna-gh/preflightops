# GitHub Action Usage

PreflightOps can run as a pull-request risk gate.

For a working, public reference, see
[`pedroluna-gh/preflightops-demo`](https://github.com/pedroluna-gh/preflightops-demo)
and its completed
[`HIGH 75/100` example PR](https://github.com/pedroluna-gh/preflightops-demo/pull/1).
The demo is pinned to `v0.3.0`, publishes an idempotent bot comment, uploads
Markdown/JSON/HTML artifacts, and creates no cloud or ITSM resources.

The workflow bundled in this source repository is intentionally manual and uses
the LOW, HIGH and CRITICAL examples shipped under `examples/`. Mandatory source
quality checks run independently in `ci.yml`. Copy the pull-request example
below into a consuming repository, or invoke the composite action directly.

It can:

- read a service catalog;
- read a change request;
- optionally scan a Terraform plan;
- optionally scan Kubernetes manifests;
- detect pull-request filenames and infer Terraform/Kubernetes scanner scope;
- generate a Markdown report;
- generate a compact PR comment and optional static HTML report;
- upload the report as an artifact;
- comment the report on the pull request;
- fail the workflow when risk is `CRITICAL`.

---

## Example workflow

Create this file:

```text
.github/workflows/preflightops.yml
```

Example:

```yaml
name: PreflightOps

on:
  pull_request:
    branches:
      - main

permissions:
  contents: read
  pull-requests: write

jobs:
  risk-review:
    name: Risk review
    runs-on: ubuntu-latest

    env:
      PREFLIGHTOPS_INSTALL: "git+https://github.com/pedroluna-gh/preflightops.git@main"
      PREFLIGHTOPS_SERVICES: services.yaml
      PREFLIGHTOPS_CHANGE: change.yaml
      PREFLIGHTOPS_TERRAFORM: ""
      PREFLIGHTOPS_K8S: ""
      PREFLIGHTOPS_REPORT: preflightops-report.md
      PREFLIGHTOPS_COMMENT: preflightops-comment.md

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install PreflightOps
        run: pip install "$PREFLIGHTOPS_INSTALL"

      - name: Run PreflightOps risk assessment
        id: preflightops
        run: |
          set -uo pipefail

          args=(--services "$PREFLIGHTOPS_SERVICES" --change "$PREFLIGHTOPS_CHANGE")

          if [ -n "${PREFLIGHTOPS_TERRAFORM:-}" ]; then
            args+=(--terraform "$PREFLIGHTOPS_TERRAFORM")
          fi

          if [ -n "${PREFLIGHTOPS_K8S:-}" ]; then
            args+=(--k8s "$PREFLIGHTOPS_K8S")
          fi

          args+=(--output "$PREFLIGHTOPS_REPORT" --github-comment-output "$PREFLIGHTOPS_COMMENT")

          set +e
          preflightops "${args[@]}"
          exit_code=$?
          set -e

          echo "exit_code=$exit_code" >> "$GITHUB_OUTPUT"

      - name: Upload risk report
        if: always() && hashFiles(env.PREFLIGHTOPS_REPORT) != ''
        uses: actions/upload-artifact@v7
        with:
          name: preflightops-report
          path: ${{ env.PREFLIGHTOPS_REPORT }}

      - name: Comment risk report on pull request
        if: always() && github.event_name == 'pull_request' && hashFiles(env.PREFLIGHTOPS_REPORT) != ''
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const marker = '<!-- preflightops-report -->';
            const body = fs.readFileSync(process.env.PREFLIGHTOPS_COMMENT, 'utf8');

            const { owner, repo } = context.repo;
            const issue_number = context.issue.number;

            const comments = await github.paginate(
              github.rest.issues.listComments,
              { owner, repo, issue_number },
            );

            const existing = comments.find((c) => c.body && c.body.includes(marker));

            if (existing) {
              await github.rest.issues.updateComment({
                owner,
                repo,
                comment_id: existing.id,
                body,
              });
            } else {
              await github.rest.issues.createComment({
                owner,
                repo,
                issue_number,
                body,
              });
            }

      - name: Fail on CRITICAL risk
        if: always()
        run: |
          case "${{ steps.preflightops.outputs.exit_code }}" in
            0) echo "Assessment completed below the configured threshold." ;;
            1) echo "PreflightOps reported CRITICAL risk." && exit 1 ;;
            *) echo "Assessment unavailable." && exit 2 ;;
          esac
```

---

## Using the composite action

Instead of the hand-rolled workflow above, you can call the bundled composite
action directly with `uses:`. It sets up Python, installs PreflightOps, runs the
assessment, and gates the job on `fail-on`.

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

`risk-level`, `risk-score`, `report-path`, `json-report-path`, `ticket-path`,
`html-report-path`, `github-comment-path`, `changed-files-path`, and
`scanner-scope` (a comma-separated list such as `terraform,kubernetes`), and
`servicenow-preview-path`, `evidence-v2-path`, and `evidence-v1-path`.

### Coverage checks on the development branch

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

On the development branch, `assessment-output` creates a new canonical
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

Evidence v2 is opt-in. Put the Ed25519 private PEM in a protected environment
secret and expose it as `PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY`. The Action does not
accept key material as an input or command-line argument.

```yaml
jobs:
  evidence:
    environment: preflightops-evidence
    env:
      PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY: ${{ secrets.PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY }}
    steps:
      - uses: actions/checkout@v4
      - uses: pedroluna-gh/preflightops@v0.6.0
        with:
          services: services.yaml
          change: change.yaml
          policy: policy.yaml
          json-output: assessment.json
          evidence-v2-output: evidence-v2.dsse.json
          evidence-v1-output: evidence-v1.json
          evidence-data-classification: internal
```

Upload both outputs during the migration window. Verify v2 in a separate trust
boundary with the public key and the expected repository, commit, workflow,
policy digest and relevant inputs. Full guidance is in
[`EVIDENCE_CONTRACT_V2.md`](EVIDENCE_CONTRACT_V2.md).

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
actions. A consuming workflow can idempotently create/update the marked comment
using the `actions/github-script` example above. The action itself does not
silently mutate the pull request.

Set `html-output: preflightops-report.html` to create a self-contained report
for CAB reviewers. It has no JavaScript, remote CSS, fonts, or runtime
dependencies and can be uploaded with `actions/upload-artifact` alongside the
Markdown and JSON reports.

### Safe example (offline ticket summary)

This stays fully offline — it generates the report and a copy/paste-ready change
ticket summary, with no outbound calls:

```yaml
- uses: pedroluna-gh/preflightops@v0.4.2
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

At the lower-level Action interface, pass the non-secret instance URL as an
input and provide credentials as environment-scoped secrets — never inline. Set
`assume-yes: true` because a CI runner has no interactive terminal:

```yaml
jobs:
  risk-review:
    runs-on: ubuntu-latest
    env:
      SERVICENOW_TOKEN: ${{ secrets.SERVICENOW_TOKEN }}
      JIRA_EMAIL: ${{ secrets.JIRA_EMAIL }}
      JIRA_API_TOKEN: ${{ secrets.JIRA_API_TOKEN }}
      JIRA_PROJECT_KEY: ${{ secrets.JIRA_PROJECT_KEY }}
    steps:
      - uses: actions/checkout@v4
      - uses: pedroluna-gh/preflightops@v0.4.2
        with:
          services: services.yaml
          change: change.yaml
          ticket-output: preflightops-ticket.md
          servicenow: https://example.service-now.com
          servicenow-change: CHG0030001
          servicenow-mapping: examples/servicenow-field-map.yaml
          servicenow-attach-evidence: true
          jira: https://example.atlassian.net
          assume-yes: true
```

Omit `servicenow` / `jira` (or leave them blank) to keep the integrations
disabled — no credentials are needed and no network call is made.

---

## Recommended repository files

Your application repository should include:

```text
services.yaml
change.yaml
tfplan.txt      # optional
k8s.yaml        # optional
```

---

## Exit codes

| Exit code | Meaning |
|---:|---|
| 0 | Risk level is not CRITICAL. |
| 1 | Risk level is CRITICAL. |
| 2 | Input, YAML, or runtime error. |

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
