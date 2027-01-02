# License review status

**Pending for the Security Intelligence development lock.** Docutils changed
from 0.23 to 0.23.2 in the quality toolchain. Pillow changed from 13.0.0
to 13.1.0 in the optional Streamlit dependency tree. Review the exact lock,
the updated inventory and the native library notices in the selected Pillow
wheels before publication. The approval below is historical and applies only
to the original v0.5.0 distribution.

## Previous release

**Approved for the PreflightOps v0.5.0 distribution described below.**
On December 13, 2026 (Montevideo), maintainer `pedroluna-gh` approved the
inventory for the [reviewed source](https://github.com/pedroluna-gh/preflightops/commit/90a21a4d7ef30742435246b6ea17e42fbc837a3a)
and the exact lock below. The [historical record](https://github.com/pedroluna-gh/preflightops/blob/v0.5.0/security/license-review.json)
uses UTC and expires on March 14, 2027 at 00:53:29 UTC. This is a
single-maintainer decision. It makes no claim of independent review or legal
certification. Reassess the scope before a new release.

The exact LF-normalized uv.lock SHA-256 is recorded in
`security/license-review.json`. CI verifies this binding and the record shape;
the release workflow additionally requires an explicit approved, unexpired
review (maximum 90 days). A changed lock invalidates prior review. A pending
record is permitted during development, never for publishing a release.

## Technical notice review for v0.5.0, 2026-12-13

The LF-normalized `uv.lock` SHA-256 is
`3d06d3259d2166428f2132713788de0927e4b9ed09ad2bef192ed597396d065a`.
The [v0.5.0 inventory](https://github.com/pedroluna-gh/preflightops/blob/v0.5.0/docs/LICENSE_INVENTORY.md) covers 100 external package/version pairs.
A fresh Windows CPython 3.12 installation matched all 94 applicable inventory
rows, including 197 notice files and two zero-file records. Rechecking the
six supplemental wheels against the lock reproduced all 100 inventory rows
and 222 candidate notice files. The two additional source archives below
matched the locked sizes, SHA-256 digests and internal package names and
versions. Inspection read archive members without executing them.

### Findings for the owner

- **packageurl-python 0.17.6**. The installed `packageurl/__init__.py` embeds
  the MIT notice. The 50,618-byte source archive contains `mit.LICENSE`
  (SHA-256 `8e442c79545ac0c0a1a2cf0cf213312a45826acd6cdc6af223447dd5f708ee5d`).
  Keep that notice with any copy of this component.
- **Streamlit 1.67.0**. The 10,672,027-byte source archive declares
  `Apache-2.0` in `PKG-INFO`. The installed and source `streamlit/__init__.py`
  headers identify Streamlit and Snowflake. Neither the installed record nor
  the source archive yielded a standalone license or notice file. Review the
  upstream license, notices and bundled frontend separately before repacking.
- **Altair 6.2.2 and pandas 2.3.3**. The free-text metadata resolves to
  three-clause BSD text in `altair-6.2.2.dist-info/licenses/LICENSE` and
  `pandas-2.3.3.dist-info/LICENSE`. Both address retention of copyright,
  conditions and disclaimers in source and binary distributions and prohibit
  endorsement using project or contributor names without permission.
- **Docutils 0.23**. The exceptions in `licenses/COPYING.rst` under its
  distribution metadata distinguish public-domain files and BSD components.
  They identify `math2html.py` and `math.css` as relicensed under BSD-2-Clause
  for Docutils. The GPL-3.0-or-later Emacs helper `tools/editors/emacs/rst.el`
  is absent from the installed wheel record. The GPL text is present.
- **pip 26.2.1**. The 42 records include the project license and authors plus
  20 vendor notices for 18 components, each mirrored byte-for-byte between
  `pip/_vendor/` and `pip-26.2.1.dist-info/licenses/src/pip/_vendor/`.
  Preserve component-specific notices, including the multiple packaging texts.
- **NumPy 2.4.6 and 2.5.2**. All 20 notice files in the CPython 3.11 and 3.12
  Windows x64 samples matched byte-for-byte at corresponding paths. Their
  `licenses/LICENSE.txt` (SHA-256
  `a804dff0ead9fadc5293456410bcbfc32bf024be9c4513459663fb7b442d2341`)
  identifies OpenBLAS, LAPACK and the GCC runtime in the bundled DLL.
  Lines 40–135 list BSD-3-Clause, BSD-3-Clause-Open-MPI and
  `GPL-3.0-or-later WITH GCC-exception-3.1` respectively.

### Distribution boundary

The approval covers PreflightOps source and the Action, its own MIT
wheel and source distribution, the two SBOMs, build record and checksums.
The release builder selects project files. Dependencies install separately.
Keep the project license, inventory and notice references with the evidence.
Check the final bundle for unexpected dependency payloads before promotion.

The review excludes redistribution of third-party wheels, bundled runtimes,
mirrors and offline kits. Review actual artifacts and preserve their notices
before any such delivery. A source pin alone cannot establish the versions
chosen by a resolver using dependency ranges. Recheck changed dependencies,
platforms, archives or distribution scope. The local candidate wheel and
source archive matched the project inputs. The local wheel contained only
the PreflightOps package and its own distribution metadata.

## Candidate inventory, 2026-12-13

The [offline inventory](LICENSE_INVENTORY.md) covers all 100 external package
and version pairs in the current lock, including optional dependencies, tools
and alternative platform versions. The Python 3.12 Windows evaluation environment
provided 94 exact metadata matches. Six supplemental wheels supplied the
remaining metadata, including the CPython 3.11 Windows wheel for numpy 2.4.6.
The sample contains 222 candidate notice files. This is a technical record
for review. Redistribution rights still require a human decision.

The findings above supplement the inventory where installed records lacked
standalone files, labels differed or components included bundled libraries.
An internal mirror or offline kit needs its own review.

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

## Before renewing approval

1. Review exact locked distributions/notices, including missing-platform packages
   and bundled code. Preserve identifiers, hashes and notice references.
2. Resolve unknown/ambiguous licenses and distribution obligations; document
   deviations using the security exception process without suppressing scanners.
3. Record the human disposition and evidence in a reviewed PR. Set status,
   reviewed_at and expires_at explicitly only after completing review.
4. Run the publication gate against the same lock and retain both SBOMs/notices.

The owner decision and reviewed repository history establish authority.
The tracking record alone cannot prove identity.
