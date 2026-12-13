# Verified handoff to an existing Jira Cloud issue

Use three isolated jobs on the same trusted execution. The example assumes an approved installation, fixed inputs, the same GitHub execution identity throughout and a private transfer area. Never run contributor code with signing or publishing credentials. Keep the original report private. It can contain operational details.

**Blind pilot**. Use only the [observation workflow](PILOT_RUNBOOK.md). A preview, signature, ticket property or visible recommendation would reveal the signal. Do not run the following sequence during blinded review.

## 1. Evaluate without credentials

Use a fresh private directory and approved, read-only input files. The application retains its legacy risk exit status. Handle a critical result explicitly and stop on input errors. Never use a successful shell exit as an approval.

```bash
set -eu
export CHANGE_ALIAS="run-$GITHUB_RUN_ID"
preflightops --services services.yaml --change change.yaml \
  --output risk.md --json-output risk.json --assessment-output first.json \
  --assessment-change-id "$CHANGE_ALIAS" --assessment-github-context
preflightops report render --assessment first.json --json-output review.json
```

## 2. Sign in a protected environment

Require an independently authorized destination. An example of the exact target document is `{"origin":"https://example.atlassian.net","issue":"OPS-7"}`. Prepare it outside the pull request. Transfer the same bytes without reformatting. Set the alias from trusted execution metadata again. Verify the immutable source inputs and reproduce the evaluation in a trusted job before signing. A signature authenticates a statement. Its truth depends on the evaluator and signer.

```bash
set -eu
export CHANGE_ALIAS="run-$GITHUB_RUN_ID"
preflightops evidence generate --assessment risk.json --change change.yaml \
  --expected-change-id "$CHANGE_ALIAS" --input assessment-contract=first.json \
  --input assessment-report-json=review.json --input delivery-target=target.json \
  --input services=services.yaml --input change=change.yaml \
  --private-key "$SIGNER_KEY_PATH" --output signed.json
```

Only this job sees the Ed25519 signing key. Read the [binding and expiry rules](EVIDENCE_CONTRACT_V2.md). Keep each artifact in a distinct file. Generate and verify every view with the same rendering options.

## 3. Verify independently and preview locally

Pin the public key, resolved policy digest, origin, issue and expected execution outside the incoming bundle. The example uses the current trusted workflow identity. Ignore any values offered by the author of the change. Run the following in a private console with no Jira token.

```bash
set -eu
export JIRA_BASE_URL=https://example.atlassian.net
preflightops deliver --evidence signed.json --public-key "$VERIFIER_KEY_PATH" \
  --contract first.json --target target.json --expected-issue OPS-7 \
  --expected-change-id "run-$GITHUB_RUN_ID" --expected-repository "$GITHUB_REPOSITORY" \
  --expected-commit "$GITHUB_SHA" --expected-workflow "$GITHUB_WORKFLOW" \
  --expected-run-id "$GITHUB_RUN_ID" --expected-run-attempt "$GITHUB_RUN_ATTEMPT" \
  --trusted-policy-digest "$APPROVED_POLICY_DIGEST" \
  --rendering assessment-report-json=review.json
```

The delivery command rejects evidence older than one hour, changed inputs, missing signed views and mismatched execution or target before transport. Preview prints a minimal record to stdout. Protect the logs. Approval remains external.

## Controlled enablement and rollback

After separate approval and sandbox validation, only an isolated publisher may repeat the verified command with `--confirm` and provide `JIRA_EMAIL` and `JIRA_API_TOKEN`. It checks the issue key and existing properties, writes a property keyed by assessment ID only when absent, then compares its contents. A sequential retry with identical contents performs no second write. No issue creation, transition or human field edit occurs in this path. Treat properties as visible to issue readers and editable by other authorized clients.

Serialize deliveries per destination. Listing and writing are separate requests. Reconcile a timeout, stale read, conflicting record or failed readback with the owner before retrying. A failed confirmation may follow a completed remote write. The evidence store remains authoritative. Disable the publishing job and revoke its credential to roll back. Review any residual property with its owner before removal.

Legacy `--jira` uses [enhanced search](https://developer.atlassian.com/cloud/jira/platform/rest/v2/api-group-issue-search/) with a distinct update flow. Do not use it to deliver this verified record. The [issue properties API](https://developer.atlassian.com/cloud/jira/platform/rest/v2/api-group-issue-properties/) supplies the separate property operations. ServiceNow v2 remains a Python adapter requiring its own gateway and sandbox validation. Keep all live integrations disabled for evaluation.
