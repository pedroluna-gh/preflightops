# License review status

Status: **pending**, not cleared for release publication. Owner: `pedroluna-gh`.
This is a technical inventory/review process, not a legal compliance certificate.

The exact LF-normalized uv.lock SHA-256 is recorded in
`security/license-review.json`. CI verifies this binding and the record shape;
the release workflow additionally requires an explicit approved, unexpired
review (maximum 90 days). A changed lock invalidates prior review. A pending
record is permitted during development, never for publishing a release.

## Candidate inventory, 2026-12-13

The [offline inventory](LICENSE_INVENTORY.md) covers all 100 external package
and version pairs in the current lock, including optional dependencies, tools
and alternative platform versions. The Python 3.12 Windows evaluation environment
provided 94 exact metadata matches. Six supplemental wheels supplied the
remaining metadata, including the CPython 3.11 Windows wheel for numpy 2.4.6.
The sample contains 222 candidate notice files. This is a technical record
for review. Redistribution rights still require a human decision.

- Inspect the original artifacts for packageurl-python 0.17.6 and streamlit
  1.67.0. No candidate files were identified in their install records.
- Review unresolved labels for altair and pandas, the multiple classifiers
  for docutils and bundled components in packages such as pip and numpy.
  Preserve applicable notices and check each wheel and source distribution
  selected for delivery, including any internal mirror or offline package set.

### Reproduce offline

Use a trusted local installation with the same interpreter, platform and
locked wheels. Include all extras and the quality group. Place the six
supplemental wheels named in the inventory in a dedicated local directory
called `supplemental`. Use the corresponding artifact URLs from `uv.lock`
or a trusted mirror. From the checkout, run the following with the
installation's own Python interpreter.

```console
python -I -B scripts/license_inventory.py --wheels supplemental
python -I -B scripts/license_inventory.py --wheels supplemental --check docs/LICENSE_INVENTORY.md
```

The script reads the lock and installed metadata without importing dependencies.
It verifies each supplemental wheel's size, SHA-256 and package identity against
the lock without installing, extracting or executing it. Omit `--wheels` to
report unavailable metadata for identities absent from the installation.
It prints Markdown or compares an existing report. The check is specific to that
artifact set. A different platform needs a separate inventory. The report never
includes machine paths, raw license text, package URLs or reviewer identities.
It shows allowlisted expression tokens and legacy labels without interpreting
them as legal conclusions. Unrecognized metadata requires manual inspection.

Candidate files come from installed file lists or wheel archives and include
`.dist-info/licenses/` plus names indicating LICENSE, LICENCE, NOTICE, COPYING,
COPYRIGHT or AUTHORS. For each distribution, sort the relative POSIX paths.
Hash each file's exact bytes with SHA-256. Hash the UTF-8 manifest formed by
concatenating the lowercase hex digest, two spaces, the relative path and LF
for each file. This fingerprint supports comparison. Keep the actual notices
with the reviewed artifacts. Files under other names can escape detection.
Any change in the lock, packaging, platform or notices requires reconciliation
by a human reviewer before publication. The publication gate remains in force.

## Evidence collected on 2026-09-18

- Complete lock SBOM: 103 external package/version identities, including extras,
  build/test/audit tooling and alternative-platform dependencies.
- Syft SPDX over bounded inputs: lock packages found; built PreflightOps 0.4.2
  metadata declares MIT. Lock-only dependency licenses remain NOASSERTION.
- Installed Python 3.12 Windows environment provides matching metadata for 97
  of the 103 locked identities. Missing/different identities: backports-tarfile
  1.2.0, importlib-metadata 9.0.1, jeepney 0.9.0, numpy 2.4.6,
  secretstorage 3.5.0 and zipp 4.1.0. These are not treated as license-free.
- Some metadata uses legacy free-text licenses or generic BSD classifiers;
  these cannot be silently converted into precise SPDX expressions.
- docutils 0.23 advertises multiple classifiers including public domain, BSD
  and GPL. Review its actual distributed notices and scope before deciding;
  the classifier list alone does not establish the license for every file.

## Security maintenance on 2026-11-21

PR #53 updates urllib3 from 2.7.0 to 2.8.0 and addresses additional advisory
findings in certifi, filelock, msgpack, Pillow, pyasn1 and setuptools. Streamlit
is updated to permit the patched Pillow version. The pending review record is
bound to the updated lockfile; its status and null approval timestamps remain
unchanged. This refresh tracks the dependency change and does not approve
licenses or authorize release publication. The September inventory above is
historical evidence and does not establish review of the new distribution.
Review all changed distributions and notices before approval, including
transitive additions/removals. See `SECURITY_MAINTENANCE_2026_11.md` for scope
and verification evidence.

## Before approval

1. Review exact locked distributions/notices, including missing-platform packages
   and bundled code. Preserve identifiers, hashes and notice references.
2. Resolve unknown/ambiguous licenses and distribution obligations; document
   deviations using the security exception process without suppressing scanners.
3. Record the human disposition and evidence in a reviewed PR. Set status,
   reviewed_at and expires_at explicitly only after completing review.
4. Run the publication gate against the same lock and retain both SBOMs/notices.

The record is not a signature: reviewed repository history and actual owner
approval establish authority. Single-maintainer approval is not independent
review. No approval has been fabricated to make a pipeline green.
