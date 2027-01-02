# Offline CLI installation

Use this procedure to evaluate the PreflightOps CLI on a restricted network.
The example uses a locally built `0.6.0` candidate. A successful installation demonstrates
that the local kit works on the tested host. Publication, license clearance
and production adoption require their own decisions.

## Trust boundary

1. Approve a source revision, its `uv.lock`, the installer and the candidate
   wheel through the organization's normal artifact review. Verify the
   candidate's SHA-256 against the reviewed build record and check the
   inventory, licenses and outstanding exceptions. Preserve the previous
   environment and its approval record.
2. Prepare one kit per CPython minor version, platform, architecture and ABI.
   The CLI profile supports CPython 3.11–3.13 with a compatible wheel for
   each dependency. Use a managed Python with `venv`, `ensurepip` and either
   `packaging` or a pip distribution that bundles it. Use a trusted temporary
   directory. No signing keys or deployment credentials are needed.
3. Have the approver deliver the expected manifest SHA-256 through a
   separate authenticated channel, such as a protected deployment setting.
   Record the approved revision, candidate wheel digest, lock digest,
   platform, owner and expiration alongside it. A digest shipped in the same
   directory as the artifacts cannot establish who approved them.

## Prepare an approved kit

These examples use Bash from the approved source root. An acquisition
operator can stage the five wheels from an internal store without network
access. When downloads are authorized, the following **connected build
step** uses the CI export and previously built wheel. Run it on a matching
host. Keep the kit separate from the source, installation and build output.

```bash
set -eu
kit="$(mktemp -d)"
uv export --locked --no-dev --no-emit-project --format requirements-txt \
  --output-file .runtime-requirements.txt
python -m pip download --only-binary=:all: --no-deps --require-hashes \
  --requirement .runtime-requirements.txt --dest "$kit"
cp dist/preflightops-0.6.0-py3-none-any.whl "$kit/"
```

Only PreflightOps, cryptography, cffi, pycparser and PyYAML belong in the
directory. Keep the web UI, test tools, optional cloud libraries and source
archives out. Reassess this profile when the runtime dependency graph
changes. The approved lock must retain its exact bytes across systems.

From this point onward the procedure needs no network. Run the trusted
installer from the reviewed source, independently of the transfer medium.

```bash
python -I scripts/offline_install.py prepare --kit "$kit"
```

`prepare` checks the distribution identities, wheel tags, approved candidate
version and locked runtime filenames, sizes and hashes. It creates
`manifest.json` once and prints its SHA-256. Have the approver compare the
candidate hash in that manifest with the approved build before distributing
the pin. A new kit requires a new review. Transfer the directory with its
five wheels and manifest in binary mode. Use ordinary files without links.

## Verify and install offline

Set `KIT` to the transferred directory and `APPROVED_MANIFEST_SHA256` to the
independent 64-character lowercase SHA-256. Set `VENV` to a new path under a
trusted existing parent outside the kit. The default lock is `uv.lock` beside
the source tree's project file. Use `--lock` only for a separately approved
copy of the same file. Never source executable code or configuration from
the transferred kit.

```bash
set -eu
python -I scripts/offline_install.py verify --kit "$KIT" \
  --manifest-sha256 "$APPROVED_MANIFEST_SHA256"
python -I scripts/offline_install.py install --kit "$KIT" \
  --manifest-sha256 "$APPROVED_MANIFEST_SHA256" --venv "$VENV"
"$VENV/bin/preflightops" --version
```

On Windows use `Scripts\preflightops.exe` inside the new environment.
`install` repeats verification, snapshots the exact verified bytes in
private temporary storage and invokes pip in a fresh venv with
`--no-index --no-deps --only-binary=:all: --require-hashes`. It finishes
with `pip check`. The base interpreter supplies pip via `ensurepip`.
Network isolation is an operator control. The installer does not change
firewall policy, update a shared environment or download missing artifacts.

For a CI rehearsal, reuse the connected job's exported requirements and
wheel. Run `prepare` once, pass its stdout as the temporary test pin to
`verify` and `install`, then check the installed CLI version. This tests the
mechanics only. Exercise a synthetic assessment outside the checkout before
switching a consumer. Record the platform, pin, version, exit status and
test result. Keep reports and any real change inputs outside the kit.

## Rehearse the 0.6.0 security import

Use the [synthetic examples](../examples/security-inputs/) from the reviewed
source. Set `SOURCE` to its absolute path and run this Bash example outside
the checkout. Use an absolute `VENV` path. No scanner or additional wheel is
required. The installed CLI creates each summary once.

```bash
set -eu
samples="$SOURCE/examples/security-inputs"
summaries="$(mktemp -d)"
"$VENV/bin/preflightops" security --manifest "$samples/clear.json" \
  --output "$summaries/clear.json"
for case_name in review block; do
  status=0
  "$VENV/bin/preflightops" security --manifest "$samples/$case_name.json" \
    --output "$summaries/$case_name.json" || status=$?
  test "$status" -eq 1
done
```

Expect `NONE COMPLETE NO_FINDINGS`, `UNKNOWN PARTIAL REVIEW` and
`CRITICAL PARTIAL BLOCK` in order. Exit 2 indicates an input, command
or output error. Stop the rehearsal if any label or exit code differs.
For real imports, use a fresh private input directory outside the checkout
and follow the [producer contract](SECURITY_EVIDENCE.md#producer-contract).

## Failure and rollback

An altered, missing, extra or incompatible input returns exit code 2 before
installation. A failed environment creation or pip check can leave a
partial, unused directory. Keep the existing consumer on its previous
environment, quarantine the failed kit and discard only the newly created
environment after review. Never recalculate an approval pin on the target.

If the candidate is withdrawn, its approval expires or dependencies change,
stop selecting that kit. Restore the consumer's prior pinned revision and
environment, rerun its synthetic assessment and reconcile the inventory.
If reconstruction is required, use the previous approved source, lock,
installer, wheel set and independent pin. Rotate the pin only after review.
