"""Prepare, verify and install an approved CPython CLI wheel set without a resolver."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

try:
    from packaging.tags import sys_tags
    from packaging.utils import canonicalize_name, parse_wheel_filename
except ImportError:  # Stock CPython with pip, outside a development environment.
    if not TYPE_CHECKING:
        from pip._vendor.packaging.tags import sys_tags
        from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "manifest.json"
# Re-review this profile when the CLI gains runtime dependencies or platforms.
PROFILE = {
    "preflightops": {"cryptography", "pyyaml"},
    "cryptography": {"cffi"},
    "cffi": {"pycparser"},
    "pyyaml": set(),
    "pycparser": set(),
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _linked(path: Path) -> bool:
    return path.is_symlink() or bool(
        getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _read(path: Path, limit: int) -> bytes:
    if _linked(path) or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a regular, unlinked file.")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Empty or oversized file.")
    return data


def _version() -> str:
    source = (ROOT / "preflightops" / "_version.py").read_text(encoding="utf-8")
    versions = re.findall(r'^__version__ = "([0-9][0-9a-z.]+)"$', source, re.MULTILINE)
    if len(versions) != 1:
        raise ValueError("Expected one version from the approved source.")
    return versions[0]


def _runtime(lock: bytes) -> dict[str, dict]:
    packages = {}
    for package in tomllib.loads(lock.decode("utf-8"))["package"]:
        name = package["name"]
        if name not in PROFILE:
            continue
        if name in packages or PROFILE[name] != {
            d["name"] for d in package.get("dependencies", [])
        }:
            raise ValueError("Review the changed CLI dependency graph.")
        if name != "preflightops" and package["source"] != {"registry": "https://pypi.org/simple"}:
            raise ValueError("Unexpected runtime source.")
        packages[name] = package
    if packages.keys() != PROFILE.keys():
        raise ValueError("Incomplete CLI dependency graph.")
    return packages


def _identity(data: bytes, name: str, version: str) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as wheel:
        entries = [x for x in wheel.infolist() if x.filename.endswith(".dist-info/METADATA")]
        if len(entries) != 1 or entries[0].file_size > 512 * 1024:
            raise ValueError("Expected one bounded wheel metadata record.")
        meta = BytesParser().parsebytes(wheel.read(entries[0]), headersonly=True)
        if (
            len(meta.get_all("Name", [])) != 1
            or canonicalize_name(str(meta["Name"])) != name
            or meta.get_all("Version") != [version]
        ):
            raise ValueError("Wheel metadata and filename disagree.")


def _inventory(kit: Path, lock: Path, *, sealed: bool) -> tuple[bytes, dict[str, bytes]]:
    if sys.implementation.name != "cpython" or not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise ValueError("Use the reviewed CPython 3.11–3.13 profile.")
    if _linked(kit) or not kit.is_dir():
        raise ValueError("Expected a regular kit directory.")
    locked = _read(lock, 16 * 1024 * 1024)
    runtime = _runtime(locked)
    version = _version()
    supported = set(sys_tags())
    wheels: dict[str, bytes] = {}
    for item in kit.iterdir():
        if sealed and item.name == MANIFEST:
            continue
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,220}\.whl", item.name):
            raise ValueError("Only runtime wheels are allowed in the kit.")
        name, release, _, tags = parse_wheel_filename(item.name)
        if name not in runtime or not tags.intersection(supported):
            raise ValueError("Unexpected, duplicate or incompatible wheel.")
        package = runtime.pop(name)
        data = _read(item, 32 * 1024 * 1024)
        if name == "preflightops":
            if item.name != f"preflightops-{version}-py3-none-any.whl":
                raise ValueError("Candidate version differs from approved source.")
        elif str(release) != package["version"] or not any(
            Path(urlsplit(w["url"]).path).name == item.name
            and w["size"] == len(data)
            and w["hash"] == "sha256:" + _sha(data)
            for w in package["wheels"]
        ):
            raise ValueError("Runtime binary differs from the approved lock.")
        wheels[item.name] = data
    if runtime:
        raise ValueError("Incomplete runtime wheel set.")
    metadata = {
        "schema": "preflightops-offline-cli-v1",
        "version": version,
        "python": sys.implementation.cache_tag,
        "platform": sysconfig.get_platform(),
        "abi": sysconfig.get_config_var("SOABI"),
        "lock_sha256": _sha(locked),
        "wheels": {name: _sha(raw) for name, raw in wheels.items()},
    }
    manifest = (json.dumps(metadata, sort_keys=True, indent=2) + "\n").encode()
    return manifest, wheels


def _install(destination: Path, wheels: dict[str, bytes]) -> None:
    # Snapshot the verified bytes, never re-open files on the transfer medium.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PIP_", "PYTHON"))}
    env["PIP_CONFIG_FILE"] = os.devnull
    with tempfile.TemporaryDirectory(prefix="preflightops-kit-") as work:
        stage = Path(work)
        lines = []
        for name, raw in sorted(wheels.items()):
            (stage / name).write_bytes(raw)
            lines.append(f"./{name} --hash=sha256:{_sha(raw)}\n")
        (stage / "requirements.txt").write_text("".join(lines), encoding="ascii")
        destination.mkdir()  # Exclusive creation, including against dangling links.
        subprocess.run(
            [sys.executable, "-I", "-m", "venv", str(destination)],
            cwd=stage,
            env=env,
            check=True,
            timeout=180,
        )
        python = destination / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        pip = [
            str(python),
            "-I",
            "-m",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            "--no-cache-dir",
        ]
        subprocess.run(
            [
                *pip,
                "install",
                "--no-index",
                "--no-deps",
                "--only-binary=:all:",
                "--require-hashes",
                "-r",
                "requirements.txt",
            ],
            cwd=stage,
            env=env,
            check=True,
            timeout=180,
        )
        subprocess.run([*pip, "check"], cwd=stage, env=env, check=True, timeout=60)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for name in ("prepare", "verify", "install"):
        command = commands.add_parser(name)
        command.add_argument("--kit", type=Path, required=True)
        command.add_argument("--lock", type=Path, default=ROOT / "uv.lock")
        if name != "prepare":
            command.add_argument("--manifest-sha256", required=True)
        if name == "install":
            command.add_argument("--venv", type=Path, required=True)
    args = parser.parse_args(argv)
    sealed = args.mode != "prepare"
    path = args.kit / MANIFEST
    try:
        if sealed and _sha(_read(path, 65536)) != args.manifest_sha256:
            raise ValueError("Manifest differs from independent SHA-256.")
        manifest, wheels = _inventory(args.kit, args.lock, sealed=sealed)
        if sealed and _sha(manifest) != args.manifest_sha256:
            raise ValueError("Kit, host or lock differs from approved manifest.")
        for filename, raw in wheels.items():
            name, release, _, _ = parse_wheel_filename(filename)
            _identity(raw, name, str(release))
        if not sealed:
            with path.open("xb") as stream:
                stream.write(manifest)
            print(_sha(manifest))
        if args.mode == "install":
            destination = args.venv.absolute()
            if destination.resolve().is_relative_to(args.kit.resolve()):
                raise ValueError("Choose a new environment outside the kit.")
            _install(destination, wheels)
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as exc:
        print(f"Offline kit rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
