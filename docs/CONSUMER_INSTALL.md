# Consumer installation and recovery

[Check the target environment](SCHEMA.md#check-the-deployment-target) and confirm the published release before switching. Select a reviewed 40-character source revision. Record its SHA, Python version, lock digest, resolved policy digest, owner, deputy and review expiry in the consumer change register. Recheck private advisories and [license evidence](LICENSE_REVIEW.md) before redistribution.

## Evaluate Security Intelligence for 0.6.0

Keep the [v0.5.0 release](https://github.com/pedroluna-gh/preflightops/releases/tag/v0.5.0)
at `530bf07ac79730263764986790d891d7992fcc5e` as the rollback reference.
Evaluate the candidate separately. Before promoting a new pin, verify the
published tag, commit, release assets and Marketplace listing.

1. Run the [synthetic imports](SECURITY_EVIDENCE.md) on the candidate CLI.
   Confirm that a failed producer triggers REVIEW and a known critical
   finding still triggers BLOCK when another producer fails.
2. For CI, use the composite Action directly. The reusable advisory workflow
   does not expose `security-manifest`. Start with a trusted, isolated job
   and read-only permissions. Keep original reports outside the checkout
   and out of logs, caches and uploaded artifacts.
3. Check the producer identity, revision and coverage. Declare every
   required source, including failed and skipped runs. Missing outputs
   require investigation. Keep the operational check and human decision
   separate from the security recommendation.

To return to operational assessment alone, omit `security-manifest` and
remove consumers of its four outputs. Retain any mandatory scanner gates.
For a full rollback, restore the approved environment and policy with the
previous pin after checking current advisories.

## Choose the data boundary

- **Connected, advisory**. Use the reusable [workflow](../.github/workflows/read-only-review.yml) on GitHub Cloud. Supply a catalog, a completed change and explicit optional paths to Terraform JSON, Kubernetes or a monitor inventory. A built-in policy name is optional. Use relative, visible paths without symbolic links. The evaluator and the data checkouts are separate. No automatic file discovery, upload, comment, signing, custom code or ITSM credentials are needed.
- **Private, blinded**. Use the CLI with `--observe-only` and private custody per the [pilot protocol](PILOT_RUNBOOK.md). The connected advisory job exposes its recommendation. Do not use it for a blinded cohort.
- **Restricted or disconnected**. Use the [verified local kit](OFFLINE_INSTALL.md) on a supported matching platform. The consumer approves the source of the installer, manifest digest, wheels and interpreter independently. Keep signing, publishing and provider access disabled. Apply host-level network restrictions during the offline test.

The reusable check uses [GitHub job identity](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context) to select the repository and revision containing the workflow. Runners without this identity must use the local route. Allow only reviewed immutable revisions of checkout, setup-python, setup-uv and the reusable workflow. The connected path downloads code, the interpreter, tooling and packages. The public package index or the configured mirror sees these requests. It does not require outbound submission of the change document. The job summary exposes tool revision, categories, counts, risk and recommendation to readers of the run. Retention of job summaries, logs and artifacts is a consumer control. Review that access first.

## Accept a revision

1. A platform owner prepares an approved mirror, the dependency kit and a read-only workflow. Use the [change draft](CHANGE_DRAFT.md) if a complete change is missing. Review all inputs for sensitivity before collection.
2. A different reviewer checks the source, SBOM, license inventory and hashes. For an actual published release also verify the release provenance. A locally generated digest alone cannot establish origin.
3. In a separate test repository, run a complete example, an omitted scanner file and a missing monitor reference. Confirm that a missing explicit file fails, the report discloses incomplete evidence and the deployment process still requires a human.
4. Retain the previous immutable source, environment and policy. Build the new environment alongside it. Verify package version, exit codes and approved examples. Switch the consumer reference only after acceptance. Repeat from a clean runner with a deputy.
5. For recovery, disable the new job, restore the previous workflow reference, environment and policy together, rerun the same examples and record the restored identity. Reconcile any authorized external writes separately. Keep the audit record and remove stale credentials. No automatic downgrade or reuse of an assessment made under another revision.

## Authority and support

The consumer records the assessment ID, agreed scope, authorizer, reason, policy, issue and expiry of each exception outside the evaluator. Deployment ownership and emergency rollback remain local. Escalate missing scope and unsupported policies to the service owner. Stop evaluation after unexpected publication, lost consent, an unexplained critical miss or any apparent approval from an indeterminate result. Report suspected security problems privately per [SECURITY.md](../SECURITY.md).

Record each independent test privately with date, installation method, approved SHA, kit digest, success or failure, time to first explanation, recovery result and owner. Two automated runs are a rehearsal. Independent team acceptance requires their own results.
