# PreflightOps

[![CI](https://github.com/pedroluna-gh/preflightops/actions/workflows/ci.yml/badge.svg)](https://github.com/pedroluna-gh/preflightops/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](#requirements)

**Review deployment risk before you ship.** PreflightOps is a GitHub Action and Python CLI for SRE, platform and DevOps teams. Check ownership, rollback, monitoring, Terraform plans and Kubernetes manifests. Get an operational risk score from 0 to 100 and the reasons behind it.

**What if the deployment looks safe but a scanner found a secret?** Import local CodeQL, Dependabot, Trivy, Gitleaks or SARIF reports to see a separate security recommendation. A critical finding stays visible when another scan fails. Your team decides whether to deploy.

[Watch the 54-second demo](https://www.linkedin.com/pulse/who-gets-paged-checkout-breaks-six-months-building-luna-salmon-p1iff/) · [GitHub Marketplace](https://github.com/marketplace/actions/preflightops) · [Quick demo](#quick-demo) · [Project website](https://pedroluna-gh.github.io/preflightops/)

## Install the Marketplace Action

**v0.6.0 Security Intelligence** adds optional security evidence. Check [GitHub Releases](https://github.com/pedroluna-gh/preflightops/releases) and the [Marketplace version selector](https://github.com/marketplace/actions/preflightops) before adopting a release. The example pins the [tested integration commit](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/action.yml) for evaluation. It includes the new interfaces and still reports package version 0.5.0. For rollback, see the [v0.5.0 release](https://github.com/pedroluna-gh/preflightops/releases/tag/v0.5.0).

Copy the [service catalog](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/examples/services-high-risk.yaml) and [change request](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/examples/change-high-risk.yaml) into a test repository as `services.yaml` and `change.yaml`. Save this workflow as `.github/workflows/preflightops.yml` and open a pull request.

```yaml
name: PreflightOps risk check
on: [pull_request]
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: pedroluna-gh/preflightops@7189d8564bf44ff3c609d32091fcd353534dc1c7 # v0.6.0 interface evaluation
        with:
          services: services.yaml
          change: change.yaml
          auto-detect-changes: "false"
          fail-on: critical
```

Look for `PreflightOps risk: HIGH (80/100)` in the job log. The sample has a dashboard but lacks an alert and post-deployment checks. The job passes because its threshold is `critical`. Your team decides whether to deploy.

## Try Security Intelligence

The [sample reports](examples/security-inputs/) show how incomplete evidence changes a review. Run these commands from a checkout with the CLI installed. Each command needs a new output path. The last two intentionally return exit code 1.

```sh
preflightops security --manifest examples/security-inputs/clear.json --output clear-summary.json
preflightops security --manifest examples/security-inputs/review.json --output review-summary.json
preflightops security --manifest examples/security-inputs/block.json --output block-summary.json
```

| Evidence | Security risk | Confidence | Recommendation |
| --- | --- | --- | --- |
| Five complete reports, no findings | NONE | COMPLETE | NO_FINDINGS |
| CodeQL failed, other reports clear | UNKNOWN | PARTIAL | REVIEW |
| Gitleaks flagged a secret and CodeQL failed | CRITICAL | PARTIAL | BLOCK |

To use the composite Action, supply `security-manifest` from a trusted producer job. The importer reads local files without running scanners or sending data. Keep raw reports private. The summary contains counts and classifications. Coverage reflects only requested sources. REVIEW and BLOCK fail the security check even if the operational threshold is disabled. Invalid manifests stop the command with exit code 2.

Omit the input to keep existing behavior. [Set up producers and review outputs](docs/SECURITY_EVIDENCE.md) · [Action guide](docs/GITHUB_ACTION.md).

## What changed in v0.5.0

**Production reviews now use the service and its target environment.** In the [checkout canary rehearsal](docs/CHECKOUT_REHEARSAL.md), staging appeared first in the catalog. The same incomplete production change now scores **CRITICAL 100/100** in either order. A rollback plan, alert and validation step bring it to **MEDIUM 45/100**. A reviewer still decides whether to proceed.

**Upgrading from an earlier version?** Set `change.environment`, give repeated service names distinct environments and remove duplicate YAML keys. Review signed production overlays before rollout. [Check the migration steps](docs/SCHEMA.md#check-the-deployment-target).

The release includes a read-only pull request summary, per-container Kubernetes checks and a report that separates risk from confidence in the evidence. A missing file explicitly requested by the workflow stops the review. [Explore the Action guide](docs/GITHUB_ACTION.md) or [run the local demo](#quick-demo).

![PreflightOps risk results for the synthetic payments service. Critical risk of 100 out of 100, with findings grouped by service controls, change type, Terraform and Kubernetes.](docs/screenshots/risk-results.png)

*Critical Risk Example in the local app.* The four categories contribute 355 points before the score is capped at 100. The six Kubernetes findings account for 85 points. [Reproduce this result](#quick-demo).

## Try it in a pull request

For an advisory review, use this workflow in place of the Marketplace example above. The [read-only workflow](https://github.com/pedroluna-gh/preflightops/blob/7189d8564bf44ff3c609d32091fcd353534dc1c7/.github/workflows/read-only-review.yml) runs on GitHub Cloud. Copy the [sample catalog](https://github.com/pedroluna-gh/preflightops-demo/blob/1cf3b5d8f728ea993cc71e6e0b898c944d4a8770/services.yaml) and [sample change](https://github.com/pedroluna-gh/preflightops-demo/blob/1cf3b5d8f728ea993cc71e6e0b898c944d4a8770/change.yaml) to the root of a test repository. Save the following as `.github/workflows/preflightops.yml` and open a pull request.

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

Open the job summary to see the risk level, failed controls and recommendation. These two demo files produce **HIGH 65/100**. The [earlier four-file demo](https://github.com/pedroluna-gh/preflightops-demo/actions/runs/49110091751) adds Terraform and Kubernetes inputs and scores **HIGH 75/100**. The job uses read-only permissions and no integration secrets. A green check means the assessment ran.

| What you want to do | Where to start |
| --- | --- |
| Prepare a review from an existing service catalog | [Create a change draft](docs/CHANGE_DRAFT.md) |
| Evaluate a fictional booking change | [Run the travel exercise](docs/TRAVEL_DEMO.md) with `python -m scripts.travel_demo` from the [integration source](#quick-demo) |
| Install in a restricted network | [Verify the offline package kit](docs/OFFLINE_INSTALL.md) |
| Record a first assessment without revealing the recommendation | [Prepare a private observation](docs/OBSERVATION_READINESS.md) |

## Observe a change in the personal pilot

Open **Voluntary pilot** before running the assessment. The custodian records the first recommendation privately, collects a human judgment before revealing the result and follows up seven full days after deployment. Pending outcomes stay unknown. Keep visible summaries and live integrations disabled during this process.

The [pilot runbook](docs/PILOT_RUNBOOK.md#registro-privado-por-cambio) covers consent, local SQLite storage, withdrawal and follow-up. The [technical completion window](docs/RELIABILITY_WINDOW.md) measures reliability separately from accuracy. [Qualification results](https://github.com/pedroluna-gh/preflightops/pull/73#issuecomment-7672393981) cover synthetic tests. Field accuracy and independent adoption remain open. See the [license review](docs/LICENSE_REVIEW.md) for the scope of distribution.

## What it checks

- Production changes without a valid rollback plan
- Critical / high-criticality services
- Missing service ownership, runbooks, and business impact
- Incomplete monitoring plans and missing post-deploy validation
- Risky Terraform signals: IAM/role changes, security groups, firewalls, DNS, KMS, database instances, public IP exposure, and `destroy` / `delete` actions
- Risky Kubernetes signals: Ingress, Secret, NetworkPolicy, StatefulSet, LoadBalancer exposure, `replicas: 0`, and Deployments missing readiness / liveness probes
- Bounded Terraform JSON 1.x resource/action evidence with sensitive-value masking, plus fail-closed multi-document Kubernetes parsing with per-object/field evidence and Secret sanitization
- Versioned policy packs for SaaS, fintech, ecommerce, healthcare, critical platforms, and lightweight startup governance
- Offline Datadog, Grafana, Prometheus, Zabbix, and GCP Cloud Monitoring inventory validation
- Structured semantic validation of rollback, monitoring, and validation plans,
  with explicit PASS/FAIL/UNKNOWN/ERROR/N/A, confidence components, and expiry
- Canonical Assessment Report v1 JSON plus bounded Markdown, PR and ticket views
  that keep risk, confidence, technical recommendation and human approval separate

## Quick demo

For the local app and examples, download and extract the [integration source](https://github.com/pedroluna-gh/preflightops/archive/7189d8564bf44ff3c609d32091fcd353534dc1c7.zip). In a fresh Python environment, run these commands from the directory containing `app.py`.

```bash
python -m pip install -e ".[app]"
python -m streamlit run app.py --server.address 127.0.0.1 --server.enableCORS true --server.enableXsrfProtection true
```

Select **Risk assessment**, choose **Critical Risk Example** and click **Run Risk Assessment**. Inspect the score breakdown and triggered rules, then download the Markdown or JSON report. The bundled scenario uses fictional data.

![PreflightOps showing Risk assessment and Voluntary pilot, the three sample scenarios, the service catalog and the Terraform plan.](docs/screenshots/app-overview.png)

### Reproduce the checkout walkthrough

Open a second terminal in the same directory and activate the same environment. The bundled checkout change starts at **HIGH 80/100** under the default policy.

```bash
preflightops \
  --services examples/services-high-risk.yaml \
  --change examples/change-high-risk.yaml \
  --output report.md --json-output risk.json \
  --assessment-output assessment-v1.json --assessment-change-id sample-001
```

To see why the score changes, edit a copy of `examples/change-high-risk.yaml` and pass its path to `--change`. Keep the dashboard and rollback plan. Rerun after each edit with fresh output paths and a new assessment alias.

| Change to the plan | Expected score |
| --- | --- |
| Add `Confirm health endpoint returns 200` and `Confirm 5xx rate stays below 1%` to `change.validation_plan` | HIGH 65/100 |
| Also set `change.monitoring_plan.alerts` to `[checkout-api-5xx-rate]` | MEDIUM 45/100 |

Production and service criticality still contribute 45 points. These checks review the plan. Confirm that a customer can complete a purchase before treating the rollout as successful.

Only fingerprint
approved, non-sensitive inputs. The contract records evidence coverage, exposure
and the technical recommendation. The reviewer retains the decision.
Render this contract locally alongside the existing risk reports.

```bash
preflightops report render \
  --assessment assessment-v1.json \
  --json-output assessment-report-v1.json \
  --markdown-output assessment-report-v1.md \
  --pr-summary-output assessment-pr-summary.md \
  --ticket-summary-output assessment-ticket-summary.md
```

See [`docs/AUDITABLE_REPORTS_V1.md`](docs/AUDITABLE_REPORTS_V1.md) for invariants,
redaction, Automation Details, Action inputs, migration and rollback.

## Installation

For the CLI alone, install the pinned integration source in an isolated Python environment.

```bash
python -m pip install "https://github.com/pedroluna-gh/preflightops/archive/7189d8564bf44ff3c609d32091fcd353534dc1c7.zip"
```

The CLI package installs the engine and command. The [web app](#quick-demo), example inputs and pilot scripts require their source files. See [consumer installation and recovery](docs/CONSUMER_INSTALL.md) for pinned dependencies, independent verification and rollback.

### Requirements

- Python 3.11+
- Core dependencies: `pyyaml` and `cryptography` (Ed25519 authenticated
  evidence). The web UI extras add `streamlit` and `pandas`.

## Usage

### Web app

Follow the [local setup](#quick-demo). Choose a sample or supply approved inputs in **Risk assessment**. Use **Voluntary pilot** only after arranging private storage and consent.

### Command line

```bash
preflightops \
  --services examples/services-critical-risk.yaml \
  --change examples/change-critical-risk.yaml \
  --terraform examples/terraform-critical.txt \
  --terraform-json examples/tfplan.json \
  --k8s examples/k8s-risk.yaml \
  --policy fintech \
  --monitors examples/monitors.yaml \
  --output report.md \
  --json-output report.json \
  --html-output report.html \
  --github-comment-output pr-comment.md
```

(The equivalent `python -m preflightops.cli ...` also works.)

This example intentionally returns exit code `1` for critical risk. A completed assessment below that threshold returns `0` under the default policy. Input errors return `2`. To include PR scope, supply your own local file with `--changed-files changed-files.json`. The CLI can load unambiguous structured plans and manifests from that list.

Structured inputs, policy packs, and the secrets-free observability inventory
are documented in [`docs/POLICY_AND_EVIDENCE.md`](docs/POLICY_AND_EVIDENCE.md).
Kubernetes limits, evidence invariants, migration and rollback are detailed in
[`docs/KUBERNETES_MANIFESTS.md`](docs/KUBERNETES_MANIFESTS.md).
Semantic plan contracts, confidence calibration and freshness are documented in
[`docs/SEMANTIC_VALIDATION_V1.md`](docs/SEMANTIC_VALIDATION_V1.md).

### Governed policy and verified exceptions

Enterprise Policy Bundle v2 adds signed, effective-dated, hierarchical rules
for environment, service tier, normal/standard/emergency classification, and
technical change type. Teams can lint, diff, and simulate a draft before an
independent owner activates it. Mandatory controls cannot be weakened by an
overlay and ambiguous precedence fails closed.

Waiver Contract v1 verifies a scoped, expiring exception with separate
requester/approver identities, evidence, compensating controls, and an Ed25519
signature. A waiver never lowers the technical score or approves a change;
ServiceNow/Jira and CAB remain authoritative. See
[`docs/POLICY_GOVERNANCE_V2.md`](docs/POLICY_GOVERNANCE_V2.md).

### Authenticated pre-CAB evidence

Evidence Contract v2 signs the exact assessment and its repository, commit,
workflow, policy digest and named input digests as an in-toto Statement inside a
DSSE envelope. Verification is offline and machine-readable; it does not grant
approval or modify the authoritative ServiceNow/Jira workflow.

```bash
preflightops evidence generate \
  --assessment report.json \
  --change change.yaml \
  --policy policy.yaml \
  --input services=services.yaml \
  --input change=change.yaml \
  --output evidence-v2.dsse.json \
  --legacy-output evidence-v1.json

preflightops evidence verify \
  --evidence evidence-v2.dsse.json \
  --public-key trusted-ed25519.pub.pem \
  --expected-repository acme/payments-api \
  --expected-commit "$GITHUB_SHA" \
  --max-age-seconds 3600 \
  --output verification.json
```

Private-key material comes from a protected PEM file or
`PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY`; the GitHub Action never accepts it as an
input. See [`docs/EVIDENCE_CONTRACT_V2.md`](docs/EVIDENCE_CONTRACT_V2.md) for
trust distribution, dual-output migration, verification pins and rollback.

### GitHub Action (PR risk gate)

PreflightOps ships a composite Action that consuming repositories can configure
as a pull-request gate. The workflow in
[`.github/workflows/preflightops.yml`](.github/workflows/preflightops.yml) is a
manually dispatched adoption example using the LOW, HIGH, and CRITICAL inputs
shipped in `examples/`. Engineering quality gates run separately in
`.github/workflows/ci.yml`.
The complete pull-request workflow for consuming repositories is documented in
[`docs/GITHUB_ACTION.md`](docs/GITHUB_ACTION.md).

The [separate consumer demo](https://github.com/pedroluna-gh/preflightops-demo/blob/1cf3b5d8f728ea993cc71e6e0b898c944d4a8770/.github/workflows/preflightops.yml) evaluates four synthetic files. Its four-file example produces **HIGH 75/100** with one failed control and a **REVIEW** recommendation. Pull requests get a read-only job summary. A separate [manual run](https://github.com/pedroluna-gh/preflightops-demo/actions/runs/49110091751) generates Markdown, JSON, HTML and a comment file for a day.

Run the manual source workflow and choose a scenario to inspect the result in
the job summary. It has only `contents: read`; it does not comment on pull
requests or write repository state.

You can also call the bundled composite action directly with `uses:`. It detects
changed PR filenames, infers relevant scanners, generates a compact comment,
runs the assessment, and gates the job on `fail-on`. Add `html-output` for a
self-contained CAB artifact or `ticket-output` for a copy/paste-ready change
summary:

```yaml
- uses: pedroluna-gh/preflightops@7189d8564bf44ff3c609d32091fcd353534dc1c7
  with:
    services: services.yaml
    change: change.yaml
    terraform: tfplan.txt
    k8s: k8s.yaml
    output: preflightops-report.md
    html-output: preflightops-report.html
    ticket-output: preflightops-ticket.md
    fail-on: critical
```

Live ServiceNow/Jira push is optional and should only be enabled in trusted workflows, with credentials provided through GitHub Actions secrets — see [Opt-in: push from the GitHub Action](#opt-in-push-from-the-github-action) and the [GitHub Action guide](docs/GITHUB_ACTION.md).

## ServiceNow / Jira-ready change summaries

PreflightOps can generate a copy/paste-friendly Markdown change summary for ServiceNow, Jira, CAB reviews, or internal approval workflows.

It does **not** require ServiceNow or Jira API access, authentication, tokens, or any network call. It simply turns the risk assessment into a structured change-record-style ticket you can paste into your change-management tool of choice.

Add `--ticket-output` to write the summary alongside the normal report:

```bash
preflightops \
  --services examples/services-critical-risk.yaml \
  --change examples/change-critical-risk.yaml \
  --terraform examples/terraform-critical.txt \
  --k8s examples/k8s-risk.yaml \
  --output report.md \
  --ticket-output ticket.md
```

The ticket includes the change title, service, environment, business impact, risk level and score, a risk-level-aware approval recommendation and deployment window, the rollback / monitoring / validation plans (with fallback text when missing), the risk findings, and recommended actions. See a full sample in [`examples/ticket-critical.md`](examples/ticket-critical.md) and the [ticket generator guide](docs/TICKET_GENERATOR.md).

> `--ticket-output` is a copy/paste summary generator: it makes **no network calls** and needs **no credentials**.

### Customize the ticket layout

The change summary uses a built-in layout, but you can tailor it with
`--ticket-template` — a YAML or JSON file that controls the section order,
headings, and the approval / deployment-window wording. The template shapes the
summary everywhere it is produced (the `--ticket-output` file and any opt-in
ServiceNow / Jira push below), and any sections you leave out fall back to the
built-in defaults.

```bash
preflightops \
  --services examples/services-critical-risk.yaml \
  --change examples/change-critical-risk.yaml \
  --output report.md \
  --ticket-output ticket.md \
  --ticket-template my-cab-template.yaml
```

### Opt-in: push straight into ServiceNow / Jira

If you want the assessment to flow directly into your change-management tool, add
the opt-in `--servicenow` and/or `--jira` flags. These take the **non-secret**
instance/base URL; every credential is read from the environment only and is
never accepted on the command line or hard-coded.

```bash
# Credentials via environment/secrets only — never on the command line.
export SERVICENOW_TOKEN=...       # preferred OAuth bearer token
# Or, for an isolated test user only:
# export SERVICENOW_USER=...
# export SERVICENOW_PASSWORD=...
export JIRA_EMAIL=...             # Jira
export JIRA_API_TOKEN=...
export JIRA_PROJECT_KEY=OPS

preflightops \
  --services examples/services-critical-risk.yaml \
  --change examples/change-critical-risk.yaml \
  --output report.md \
  --servicenow https://dev12345.service-now.com \
  --jira https://example.atlassian.net
```

The legacy ServiceNow path can create or update a `change_request`. The development
version of the Jira Cloud path looks up one issue by project and correlation label.
It stops on ambiguous or incomplete results. Creation requires the additional
opt-in `JIRA_ALLOW_CREATE=true`. Check for a previous delivery before enabling
creation because indexing can lag a successful write. Set `JIRA_ISSUE_TYPE` to
override the default issue type (`Task`). Keep creation disabled for retries.

Before any live push, PreflightOps prints the target instance/base URL, the
deterministic correlation id and intended operation, then asks for an explicit
confirmation so a typo or a
copy-pasted command never silently reaches a production change-management system.
Pass `--yes` (alias `--assume-yes`) to skip the prompt for CI/automation. When
there is no interactive terminal and `--yes` was not given, the push is skipped
(no API call) and the run exits cleanly.

The integration is **strictly opt-in**: when you omit both flags, PreflightOps
makes no outbound network calls and the offline `--ticket-output` path keeps
working exactly as before. An integration misconfiguration (missing credentials,
bad URL, API error) is reported to stderr and exits non-zero **without** touching
the offline report paths.

For controlled enterprise adoption, prefer enriching an existing Change and
attaching evidence:

```bash
preflightops \
  --services examples/services-high-risk.yaml \
  --change examples/change-high-risk.yaml \
  --output report.md \
  --servicenow https://dev12345.service-now.com \
  --servicenow-change CHG0030001 \
  --servicenow-mapping examples/servicenow-field-map.yaml \
  --servicenow-attach-evidence \
  --servicenow-dry-run
```

Dry-run reads no credentials and makes no API calls. Remove
`--servicenow-dry-run`, review the preview, and explicitly confirm to publish.
An existing Change reference is fail-closed: PreflightOps never creates a
replacement when that reference is missing. Every live write is read back and
verified, while evidence attachments are deduplicated by semantic SHA-256.
See [ServiceNow pre-change evidence integration](docs/SERVICENOW_INTEGRATION.md).
The production target is documented separately in the
[ServiceNow enterprise golden path](docs/SERVICENOW_ENTERPRISE_GOLDEN_PATH.md).
Its v2 schemas and public Python adapter are implemented as an additive enterprise
surface. V2 stays dry-run/offline by default and does not replace the current v1 CLI,
Action or web connector. Production v2 writes require the Evidence Gateway, OAuth,
unique delivery identity, atomic CAS, explicit confirmation and verified read-back;
Basic Auth is excluded. See the
[v2 runbook](docs/SERVICENOW_ENTERPRISE_RUNBOOK.md) and separate
[sandbox procedure](docs/SERVICENOW_SANDBOX_VALIDATION.md).

The [protected reference workflow](.github/workflows/servicenow-demo.yml) validates the request and renders a credential-free preview. Publication requires an approved environment. The [historical workflow capture](docs/screenshots/servicenow-protected-workflow.png) and [guardrail summary](docs/screenshots/servicenow-publication-guardrails.png) document a controlled test with an existing change. Deployment approval stays with the change authority.

### Opt-in: push from the GitHub Action

The composite action can run the same opt-in push. ServiceNow publication should
be separated from pull-request assessment and placed behind a protected GitHub
Environment; the included `ServiceNow pre-change evidence demo` workflow is the
reference implementation.

Keep live destinations off during evaluation. Use [separate jobs for evaluation, signing and verified delivery](docs/VERIFIED_DELIVERY.md). The existing Action inputs for live delivery are a legacy path for protected workflows. Never give the review job publishing credentials. Only a separately authorized publisher may access the following variables.

| Secret | Used by | Required |
| --- | --- | --- |
| `SERVICENOW_TOKEN` | ServiceNow | preferred bearer authentication |
| `SERVICENOW_USER` | ServiceNow | test-only alternative when no bearer token is set |
| `SERVICENOW_PASSWORD` | ServiceNow | test-only alternative when no bearer token is set |
| `JIRA_EMAIL` | Jira | when the `jira` input is set |
| `JIRA_API_TOKEN` | Jira | when the `jira` input is set |
| `JIRA_PROJECT_KEY` | Jira | when the `jira` input is set |
| `JIRA_ISSUE_TYPE` | Jira | optional (defaults to `Task`) |

Omit `servicenow` / `jira` (or leave them blank) to keep both integrations
disabled — no secrets are needed and no network call is made. Because re-runs are
matched by a deterministic correlation id, repeated pushes for the same change
update the existing record instead of creating duplicates.

### Opt-in: send from the web app

The Streamlit app exposes the same opt-in integration. After running an
assessment, the **Send to ServiceNow / Jira (live)** section can update a real
ServiceNow `change_request` or matching Jira issue from the generated
summary. To prevent an accidental push to a production system, each send is
gated behind a **Review before sending** step: expand it to see the target
instance/base URL and the create-or-update action, tick the confirmation
checkbox, and only then does the **Send** button become enabled.

As with the CLI, credentials are read from the environment only (the same
`SERVICENOW_TOKEN` or `SERVICENOW_USER` / `SERVICENOW_PASSWORD`, and `JIRA_EMAIL` / `JIRA_API_TOKEN` /
`JIRA_PROJECT_KEY` variables). The send controls stay hidden — with guidance on
which variables to set — until the integration is configured, so the app makes
no outbound network calls unless you opt in.

## Example output

Excerpt from the [checkout CLI example](#quick-demo) using the default policy. Production and service criticality contribute 45 points. Missing plans account for the remaining 35.

```markdown
# PreflightOps Risk Report

## Summary

Service: checkout-api
Environment: production
Change Type: deployment
Risk Score: 80/100
Risk Level: HIGH

## Recommendation

Senior review recommended before deployment. Address missing controls before proceeding.

## Score Breakdown

Inherent risk factors include critical-service (+25), production-change (+20).

### Service Controls — +80 pts (100%, 4 findings)

- production-change | medium | +20 | Change targets production environment
- critical-service | high | +25 | Service is marked as high or critical
- missing-monitoring-plan | medium | +20 | No monitoring plan defined
- missing-validation-plan | medium | +15 | Post-deploy validation plan is missing

## Missing Controls

- monitoring_plan
- validation_plan

## Business Impact

Customers may be unable to complete checkout
```

The JSON report (`--json-output`) contains the same data plus a grouped `score_breakdown` summary, ready for tooling and auditing.

## How scoring works

PreflightOps sums the points from triggered rules and scanner findings and caps the total at 100. The default thresholds are shown below. A policy pack can change them.

| Score   | Level      | What it means                                                        |
| ------- | ---------- | ------------------------------------------------------------------- |
| 0–30    | `LOW`      | Proceed with the normal deployment process.                         |
| 31–60   | `MEDIUM`   | Proceed with caution and confirm owner review and post-deploy checks.   |
| 61–80   | `HIGH`     | Seek senior review and address missing controls first.          |
| 81–100  | `CRITICAL` | Block until rollback, monitoring, ownership, or validation gaps close. |

Findings are grouped by source — **Service Controls**, **Change Type**, **Terraform**, and **Kubernetes** — so you can see exactly where the risk comes from.

> **Note:** Final risk score is capped at 100. Breakdown values show raw contributing points before the cap is applied.

## Project structure

```
preflightops/
├── app.py                     # Streamlit web app (UI, example loader, results)
├── preflightops/               # Core package
│   ├── risk_engine.py         # Rules, scoring, levels, recommendations
│   ├── validators.py          # Rollback / monitoring / validation plan checks
│   ├── scanners.py            # Legacy Terraform and Kubernetes scanner entry points
│   ├── terraform_plan.py      # Bounded structured Terraform Plan JSON parser
│   ├── report.py              # Markdown & JSON report generators
│   ├── sample_data.py         # Built-in low/high/critical scenarios
│   └── cli.py                 # Command-line entry point (exit 1 on CRITICAL)
├── examples/                  # Example YAML / text inputs for each scenario
├── tests/                     # pytest suite (engine, validators, scanners, CLI, UI)
├── .github/workflows/         # Mandatory CI + manual adoption example
├── scripts/                   # Reproducible packaging smoke checks
├── pyproject.toml             # Packaging + console script + optional extras
└── requirements.txt           # Editable install for local development
```

## Running the tests

PreflightOps ships with a `pytest` suite covering the risk-engine rules, the rollback/monitoring/validation validators, the Terraform/Kubernetes scanners (including the readiness/liveness probe checks), the CLI and report generators, the web UI, and the documented LOW / HIGH / CRITICAL scenarios.

```bash
uv sync --locked --all-extras --group quality
uv run pytest
```

Run from the `preflightops/` directory. Tests live under `tests/`; all mandatory
local commands are documented in [`docs/QUALITY_GATES.md`](docs/QUALITY_GATES.md).

## Read-only Zabbix evidence provider

The additive Python `ZabbixProvider` retrieves bounded host, trigger, maintenance,
problem/event and sample-age evidence through Provider Contract v1. It is explicitly
opt-in and does not enable network calls in the CLI or Action. The offline risk
engine remains unchanged. See the [Zabbix runbook](docs/ZABBIX_PROVIDER_V1.md) and
[architecture decision](docs/ADR_ZABBIX_PROVIDER_V1.md) for token roles, pinned HTTPS,
supported versions, redaction, limits, sandbox validation and rollback.

## Read-only GCP evidence provider

The opt-in Python `GcpProvider` uses injected official ADC and bounded read-only
APIs for an explicitly selected project, Monitoring resources, metric freshness
and selected Asset Inventory metadata. It emits Provider Contract v1 facts,
not CAB approvals. Missing permissions and incomplete responses cannot become
PASS; resource existence does not establish coverage. Identity that cannot be
independently attested remains UNKNOWN. Legacy CLI/Action outputs stay unchanged.
See the [GCP runbook](docs/GCP_PROVIDER_V1.md) and
[architecture decision](docs/ADR_GCP_PROVIDER_V1.md) for IAM, optional dependencies,
authentication restrictions, cooperative deadlines, privacy and rollback.

## Public contracts and compatibility

Optional local operational telemetry is available through `--telemetry-output`
with a new output path. It contains bounded structured events and fixed-cardinality
metrics, without input payloads or remote exception messages. Assessment hashes,
legacy reports and risk exit codes remain unchanged. Run the offline synthetic
probe with `python -m preflightops.operational_probe --iterations 100`; see the
[operations runbook](docs/OPERATIONS_RUNBOOK.md) for limits, SLOs, privacy,
failure handling and recovery. These are internal engineering objectives, not
a service availability guarantee or human approval.

Machine-readable schemas live under [`schemas/`](schemas/). The CLI, Python API,
Action, exit codes, reports, and offline/integration behavior are inventoried in
[`docs/CONTRACTS.md`](docs/CONTRACTS.md). Compatibility and deprecation rules are
defined in [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md).

## Contributing

Contributions are welcome — bug reports, new risk rules, scanner signals, and docs all help.

1. Fork the repo and create a feature branch.
2. Make your change and **add or update tests** under `tests/`.
3. Run `pytest` and make sure the full suite passes.
4. Keep the assessment core offline, deterministic and independent of a database or login. Keep pilot storage local and optional. Scope network access to explicit integrations and the Action's bounded PR filename discovery.
5. Open a pull request with a clear description of the change and the risk it addresses.

New risk rules should be transparent and explainable: a stable rule id, a severity, a point value, and a human-readable description. Please open an issue first for larger changes so we can align on direction.

## Security

Enterprise adoption and release governance are defined in
[`docs/ENTERPRISE_GOVERNANCE.md`](docs/ENTERPRISE_GOVERNANCE.md), with the
corresponding [`threat model`](docs/THREAT_MODEL.md),
[`data-governance policy`](docs/DATA_GOVERNANCE.md),
[`Definition of Done`](docs/ENTERPRISE_DOD.md), and
[`release-management runbook`](docs/RELEASE_MANAGEMENT.md). These controls keep
PreflightOps in the evidence-assurance role: ServiceNow, Jira and the CAB remain
authoritative for workflow and approval.

PreflightOps' **risk assessment is offline by default**: it makes no outbound
network calls. An opted-in local pilot stores authorized records. The connected workflow fetches dependencies and code. GitHub may send patch content with the changed-file response. Detection retains only filename and status. For restricted use, disable discovery and supply a local manifest to the [offline CLI](docs/OFFLINE_INSTALL.md). Review the destination and lifetime of reports and job logs before execution.

- Treat any input you paste as sensitive — Terraform plans and Kubernetes manifests can contain infrastructure details. The bundled examples use placeholder data only.
- PreflightOps is a **decision-support aid, not a security boundary.** It surfaces risk signals to inform human review; it does not guarantee a change is safe.
- Found a vulnerability? Please report it privately via a GitHub security advisory rather than a public issue.

## Roadmap

| Milestone | Where it stands |
| --- | --- |
| Review scanner reports | The [security evidence guide](docs/SECURITY_EVIDENCE.md) covers five formats and the limits of a clean result. |
| Assess and recover | Versioned evidence, bounded Terraform JSON and Kubernetes checks, policy packs, auditable reports, optional local telemetry and a tested offline recovery procedure remain available. [Operations runbook](docs/OPERATIONS_RUNBOOK.md) |
| Observe recommendations | The pilot has a private per-change recorder, a versioned anonymized export and criteria for measuring false alarms and missed risks. [Pilot runbook](docs/PILOT_RUNBOOK.md) |
| Reevaluate | Compare the frozen recommendations with blind human judgments and observed outcomes. The next review also needs field reliability data, integration checks and independent review. [Final review](docs/FINAL_MATURITY_REVIEW.md) · [Roadmap](docs/ROADMAP.md) |

## License

Released under the [MIT License](LICENSE).

---

_Built for SRE, DevOps, Platform Engineering and Cloud Operations teams._
