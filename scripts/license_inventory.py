"""Print review evidence from the lock and installed distributions, entirely offline."""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import stat
import sysconfig
import tomllib
from email.parser import BytesParser
from importlib.metadata import Distribution, distributions
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NOTICE = re.compile(r"(^|[._-])(licen[cs]e|copying|copyright|notice|authors)([._-]|$)", re.I)
# Restrict output to recognized metadata labels. Never reproduce free text or local paths.
LABELS = {
    "Apache License 2.0",
    "Apache Software License",
    "Apache 2.0",
    "Apache-2.0",
    "BSD",
    "BSD License",
    "3-Clause BSD License",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "Dual License",
    "GNU General Public License (GPL)",
    "MIT",
    "MIT License",
    "Mozilla Public License 2.0 (MPL 2.0)",
    "MPL-2.0",
    "PSFL",
    "Public Domain",
    "Python Software Foundation License",
}
TOKENS = set(
    "MIT MIT-CMU MIT-0 0BSD Apache-2.0 BSD-2-Clause BSD-3-Clause CC0-1.0 PSF-2.0 Zlib AND OR".split()
)


def identity(name: str, version: str) -> tuple[str, str]:
    if not all(
        isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", v)
        for v in (name, version)
    ):
        raise ValueError("Invalid distribution identity.")
    return re.sub(r"[-_.]+", "-", name).lower(), version


def declaration(metadata) -> str:
    expression = metadata.get("License-Expression")
    if expression:
        tokens = expression.split()
        return "Expression " + (
            " ".join(tokens)
            if tokens and len(tokens) <= 20 and set(tokens) <= TOKENS
            else "unresolved"
        )
    labels = {
        value.split(" :: ")[-1]
        for value in metadata.get_all("Classifier", [])
        if value.startswith("License :: ")
    }
    legacy = metadata.get("License")
    if legacy:
        labels.add(legacy)
    if not labels:
        return "Undeclared"
    return "Legacy " + ", ".join(sorted({v if v in LABELS else "unresolved" for v in labels}))


def _candidate(path: PurePosixPath) -> bool:
    return ".dist-info/licenses/" in path.as_posix() or (
        bool(NOTICE.search(path.name)) and path.suffix.lower() not in {".py", ".pyc", ".about"}
    )


def _fingerprint(notices: dict[str, str]) -> tuple[int, str]:
    if not notices:
        return 0, "Inspect artifact"
    manifest = "".join(f"{notices[name]}  {name}\n" for name in sorted(notices))
    return len(notices), hashlib.sha256(manifest.encode("utf-8")).hexdigest()


def notice_set(dist: Distribution) -> tuple[int, str]:
    """Fingerprint a deterministic set of installed notice files listed in RECORD."""
    root = Path(str(dist.locate_file("")))
    notices = {}
    for entry in dist.files or ():
        if not _candidate(entry):
            continue
        path = root
        for part in entry.parts:
            if part in {".", ".."} or not re.fullmatch(r"[a-zA-Z0-9_.+-]+", part):
                raise ValueError("Unsafe notice reference.")
            path = path / part
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Linked notice reference.")
        if not path.is_file():
            raise ValueError("Invalid notice file.")
        with path.open("rb") as stream:
            notices[entry.as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return _fingerprint(notices)


def _wheel(path: Path, locked: dict, key: tuple[str, str]) -> tuple[str, int, str]:
    """Inspect authenticated archive bytes without importing, extracting or installing."""
    if not re.fullmatch(r"[a-zA-Z0-9_.+-]+\.whl", path.name) or path.is_symlink():
        raise ValueError("Unsafe wheel path.")
    if not path.is_file() or path.stat().st_size != locked["size"] or locked["size"] > 64 << 20:
        raise ValueError("Wheel size differs from lock or exceeds budget.")
    data = path.read_bytes()
    if "sha256:" + hashlib.sha256(data).hexdigest() != locked["hash"]:
        raise ValueError("Wheel digest differs from lock.")
    with ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        headers = [name for name in names if re.fullmatch(r"[^/]+\.dist-info/METADATA", name)]
        if len(headers) != 1 or len(set(names)) != len(names):
            raise ValueError("Missing or ambiguous wheel metadata.")
        candidates = [n for n in names if not n.endswith("/") and _candidate(PurePosixPath(n))]
        if sum(archive.getinfo(n).file_size for n in headers + candidates) > 16 << 20:
            raise ValueError("Notice files exceed budget.")
        metadata = BytesParser().parsebytes(archive.read(headers[0]), headersonly=True)
        if identity(metadata["Name"], metadata["Version"]) != key:
            raise ValueError("Wheel identity differs from lock.")
        notices = {n: hashlib.sha256(archive.read(n)).hexdigest() for n in candidates}
        return declaration(metadata), *_fingerprint(notices)


def render(lock: dict, installed, wheels: Path | None = None) -> str:
    expected = {}
    for package in lock["package"]:
        source = package["source"]
        if package["name"] == "preflightops" and source == {"editable": "."}:
            continue
        name, version = identity(package["name"], package.get("version"))
        if "registry" not in source or (name, version) in expected:
            raise ValueError("Ambiguous or non-registry dependency.")
        expected[name, version] = package.get("wheels", [])
    if not expected:
        raise ValueError("Missing registry dependencies.")
    found = {}
    for dist in installed:
        key = identity(dist.name, dist.version)
        if key in found:
            raise ValueError("Ambiguous installed distribution.")
        if key in expected:
            found[key] = dist
    archives = {}
    if wheels is not None:
        if not wheels.is_dir() or wheels.is_symlink():
            raise ValueError("Select a local wheel directory.")
        locked = {w["url"].rsplit("/", 1)[-1]: (k, w) for k in expected for w in expected[k]}
        for path in sorted(wheels.glob("*.whl")):
            if path.name not in locked:
                raise ValueError("Wheel absent from lock.")
            key, artifact = locked[path.name]
            if key in archives or key in found:
                raise ValueError("Ambiguous wheel sample.")
            archives[key] = (path.name, _wheel(path, artifact, key))
    rows = []
    total = empty = 0
    for name, version in sorted(expected):
        dist = found.get((name, version))
        if (name, version) in archives:
            _, (label, count, digest) = archives[name, version]
        elif dist is None:
            rows.append(f"| {name} | {version} | Missing metadata | - | Inspect artifact |")
            continue
        else:
            count, digest = notice_set(dist)
            label = declaration(dist.metadata)
        total += count
        empty += int(count == 0)
        rows.append(f"| {name} | {version} | {label} | {count} | {digest} |")
    return "\n".join(
        [
            "# Dependency license and notice inventory",
            "",
            "See the [review status and distribution scope](LICENSE_REVIEW.md) for this lock.",
            "",
            f"{len(expected)} external identities, {len(found)} installed metadata matches, "
            f"{len(archives)} verified wheels, {len(expected) - len(found) - len(archives)} unavailable. "
            f"Found {total} candidate notice files. "
            f"{empty} matching distributions had no candidate files.",
            "",
            "Expressions are package declarations. Legacy labels may conflict or lack precision.",
            "Notice counts and hashes describe only the artifacts in this sample.",
            "",
            "## Supplemental wheels verified against the lock",
            "",
            *([f"- `{archives[k][0]}`" for k in sorted(archives)] or ["None supplied."]),
            "",
            "| Package | Version | Metadata | Files | Notice set SHA-256 |",
            "| --- | --- | --- | ---: | --- |",
            *rows,
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--wheels", type=Path, help="Local supplemental wheels for missing identities."
    )
    parser.add_argument(
        "--check", type=Path, help="Compare an existing report in the same environment."
    )
    args = parser.parse_args()
    paths = sorted({sysconfig.get_path(key) for key in ("purelib", "platlib")})
    report = render(
        tomllib.loads((ROOT / "uv.lock").read_text("utf-8")), distributions(path=paths), args.wheels
    )
    if args.check:
        if args.check.read_text("utf-8") != report:
            parser.error("Review inventory differs from this installation.")
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
