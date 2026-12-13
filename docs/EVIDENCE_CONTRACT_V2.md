# Evidence Contract v2

Evidence Contract v2 makes a PreflightOps assessment portable and
cryptographically authenticatable without giving PreflightOps CAB authority.
It is an in-toto Statement inside a DSSE envelope, signed with Ed25519 and
verified offline against an explicitly trusted public key.

## Trust and authority model

- The deterministic assessment remains the technical result.
- The signature proves that the holder of the configured private key produced
  the exact envelope. Trust comes from the verifier's public-key distribution,
  not from a self-declared actor field.
- Repository, commit, workflow, run, actor, policy digest and input digests are
  signed claims. Enterprise consumers should pin the claims that matter to
  their control using the verification flags.
- ServiceNow or Jira remains the Change of Record. CAB, Change Management and
  authorized approvers retain approval, scheduling and closure authority.
- An evidence signature is not an approval and cannot change workflow state.

## Generate signed evidence

Generate the normal machine-readable assessment first. Then sign it. The
private key may be an unencrypted Ed25519 PEM file or the value/path in
`PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY`. Do not pass private-key material on a
command line or store it in the repository.

```bash
preflightops \
  --services services.yaml \
  --change change.yaml \
  --policy policy.yaml \
  --json-output assessment.json \
  --output report.md

preflightops evidence generate \
  --assessment assessment.json \
  --change change.yaml \
  --policy policy.yaml \
  --input services=services.yaml \
  --input change=change.yaml \
  --input policy=policy.yaml \
  --output preflightops-evidence-v2.dsse.json \
  --legacy-output preflightops-evidence-v1.json \
  --classification internal
```

`--legacy-output` is the dual-output migration path. It preserves the existing
ServiceNow evidence v1 package while new consumers adopt the signed v2
envelope. Omitting it does not alter the v1 ServiceNow connector default.

## Verify offline and fail closed

The public key may be supplied by file or through
`PREFLIGHTOPS_EVIDENCE_PUBLIC_KEY`. A production verifier should pin policy and
execution identity, not merely check that *some* key signed the document.

```bash
preflightops evidence verify \
  --evidence preflightops-evidence-v2.dsse.json \
  --public-key trusted-preflightops-ed25519.pub.pem \
  --trusted-policy-digest sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef \
  --expected-repository acme/payments-api \
  --expected-commit "$GITHUB_SHA" \
  --expected-workflow "PreflightOps enterprise gate" \
  --expected-input services=services.yaml \
  --expected-input change=change.yaml \
  --max-age-seconds 3600 \
  --output evidence-verification.json
```

Exit codes are `0` for verified evidence, `3` for a cryptographic/trust-policy
rejection, and `2` for invalid input, key or file handling. The result file is
machine-readable when verification reaches a verdict.

## Bind the first assessment and its reports

An optional profile binds Assessment Contract v1 and the reviewed renderings
to one evaluation using the existing v2 named input digests. The following
example uses a single GitHub Actions run with protected execution metadata.
Separate the unsigned evaluation, protected signer and independent verifier.
Keep the original run metadata when those jobs exchange files. Use a new
opaque alias per logical change and separate private directories per run.

```bash
# Evaluate and render without ITSM credentials or signing keys.
preflightops --services services.yaml --change change.yaml \
  --output risk.md --json-output risk.json --assessment-output first.json \
  --assessment-change-id "$CHANGE_ALIAS" --assessment-github-context
preflightops report render --assessment first.json \
  --json-output assessment-report.json --ticket-summary-output summary.md

# In the protected signing job, supply the key only to this command.
preflightops evidence generate --assessment risk.json --change change.yaml \
  --expected-change-id "$CHANGE_ALIAS" --input assessment-contract=first.json \
  --input assessment-report-json=assessment-report.json \
  --input assessment-ticket-summary=summary.md --output signed.json

# Use pins from a trusted control plane, independent of these files.
preflightops evidence verify --evidence signed.json --public-key trusted.pem \
  --expected-repository "$GITHUB_REPOSITORY" --expected-commit "$GITHUB_SHA" \
  --expected-workflow "$GITHUB_WORKFLOW" --expected-run-id "$GITHUB_RUN_ID" \
  --expected-run-attempt "$GITHUB_RUN_ATTEMPT" --expected-change-id "$CHANGE_ALIAS" \
  --trusted-policy-digest "$APPROVED_POLICY_DIGEST" --max-age-seconds 3600 \
  --expected-input assessment-contract=first.json \
  --expected-input assessment-report-json=assessment-report.json \
  --expected-input assessment-ticket-summary=summary.md --output verified.json
```

The signer rebuilds the first contract from the authorized change, risk
metadata, resolved policy and run identity. The risk projection includes
service, environment, change type, scores, rule metadata, explicit rule
statuses and missing controls. It excludes business impact, resource
descriptions and raw plans. Explicit `ERROR` and `UNKNOWN` remain
indeterminate, including on rules that normally describe exposure.

The contract's separate `change` input is SHA-256 over the complete parsed
change document encoded as compact, sorted-key UTF-8 JSON. Use bounded,
JSON-compatible YAML with string keys and finite numbers. Comments and
mapping order do not affect the digest. Changing even a note or the
original ID invalidates the binding, including for two changes with the
same service, environment and score. The risk JSON produced alongside
`--assessment-output` includes the resulting `assessment_id`. Ordinary
legacy invocations remain unchanged. The signer checks this ID when present.

Supply the evaluated document to the signer via `--change`. To pin the
exact source bytes too, add `--input change=change.yaml` at signing and
`--expected-input change=change.yaml` at verification. Each supplied
detached change must also match the contract's canonical digest. A verifier
without the document can validate the signed digest against the contract
but cannot independently compare it with a local file. Keep the original
document private and outside pilot records. Use only approved non-sensitive
inputs. A digest can correlate records and does not conceal guessable data.
The opaque alias is an additional identity check and cannot prove authorship.

The following reserved names select the binding profile. Supply the
canonical `assessment-contract` and every signed rendering to the verifier.
For local use, omit `--assessment-github-context` outside GitHub Actions.
Local evidence cannot satisfy CI identity pins.

| Named input | Required bytes |
| --- | --- |
| `assessment-contract` | Canonical Assessment Contract v1, including its final LF |
| `assessment-report-json` | Canonical Assessment Report v1 |
| `assessment-report-markdown` | Full Markdown report |
| `assessment-pr-summary` | PR summary |
| `assessment-ticket-summary` | Ticket summary |

Each rendering must match a fresh render of the same contract. Use default
rendering limits. Repeat any `--full-report-url` and
`--without-automation-details` options at signing and verification. In this
profile the signed policy digest is the resolved `policy_pack.digest` from
the engine. Omit `--policy` at signing and use `--input policy=policy.yaml`
for an additional approved file digest. The signed predicate carries the
assessment ID, change hash, risk projection hash, risk level, score and verdict. The
service and environment strings are left empty. The original change ID and
full reports remain outside the envelope.

Both operations require `--expected-change-id`. Verification also requires
`--max-age-seconds`. The age limit applies to the original assessment and
the signature. A new signature cannot extend the 24-hour binding window.
Before any external delivery, require a current verification of the exact
bytes to publish, verify the authorized destination separately and retain
the human decision boundary. Reject missing or swapped files, unknown keys,
expired results and mismatched pins. Never reuse a previous verification
file when a command fails. For rollback, stop delivery and retain the
original evidence under the approved retention policy. The ordinary v2
profile remains available for unbound assessments.

## Signed content

The predicate includes organization, repository, commit, ref, workflow, run,
attempt, actor, service, environment, external change id, product version,
policy digest, assessment digest, named input digests, timestamp, classification
and the negative authority contract: no CAB approval and no workflow-state
write.

The envelope is limited to 1 MiB. Secret-like keys are removed, strings,
collections and nesting are bounded, and raw IaC/change input content is not
embedded. A caller must still classify the output and apply retention from
`DATA_GOVERNANCE.md`.

## Key lifecycle

For a pilot, keep the Ed25519 private key in a protected CI secret or HSM-backed
secret broker and expose it only to the protected evidence job. Distribute the
public key through an independently controlled repository or trust bundle.

For enterprise rollout:

1. assign key ownership to Security/Platform, separate from application teams;
2. record key id, owner, purpose, issuance, activation, expiry and revocation;
3. overlap old/new public keys during rotation without sharing private keys;
4. revoke on suspected exposure and reject evidence after the incident cutoff;
5. prefer short-lived keyless identity once its identity and transparency model
   has been approved by the organization.

The current Ed25519 mode is intentionally offline and portable. A later minor
contract revision can add Sigstore bundles without changing the signed v2
predicate.

## Compatibility and rollback

- Contract Set v1 is unchanged.
- Existing CLI assessment invocations and ServiceNow v1 attachments behave as
  before unless v2 output is explicitly requested.
- Consumers must not treat v1 hashes as signatures.
- Roll back by disabling v2 generation and continuing v1 output. Do not accept
  unverifiable v2 evidence as if it were v1.
- Retain dual output for at least the v0.6 compatibility window and remove v1
  only through the documented breaking-change process.

## Required negative tests

The shipped suite rejects a modified payload byte, a different signing key, an
untrusted policy digest, changed input content, wrong repository/commit/workflow
claims and evidence outside the accepted freshness window. These checks are
part of the public security contract, not presentation-only tests.
