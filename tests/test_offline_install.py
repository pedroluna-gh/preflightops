"""Exercise the installer with isolated synthetic wheels and no package downloads."""

import hashlib
import json
import os
import subprocess
import tomllib
import zipfile
from pathlib import Path

import pytest

from scripts import offline_install as offline


def _wheel(kit, name, version, *, declared=None):
    archive = kit / f"{name}-{version}-py3-none-any.whl"
    info = f"{name}-{version}.dist-info"
    with zipfile.ZipFile(archive, "w") as wheel:
        wheel.writestr(f"{name}/__init__.py", 'ORIGIN = "synthetic"\n')
        wheel.writestr(
            f"{info}/METADATA",
            f"Metadata-Version: 2.1\nName: {declared or name}\nVersion: {version}\n",
        )
        wheel.writestr(
            f"{info}/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        )
        files = [*wheel.namelist(), f"{info}/RECORD"]
        wheel.writestr(files[-1], "".join(f"{item},,\n" for item in files))
    return archive


@pytest.fixture
def kit(tmp_path):
    root = tmp_path / "offline kit"
    root.mkdir()
    lock = tmp_path / "uv.lock"
    records = []
    for name, children in offline.PROFILE.items():
        version = offline._version() if name == "preflightops" else "1.0"
        wheel = _wheel(root, name, version)
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        edges = ", ".join(f'{{name="{child}"}}' for child in sorted(children))
        records.append(
            f'[[package]]\nname = "{name}"\nversion = "{version}"\n'
            f"dependencies = [{edges}]\n"
            'source = {registry="https://pypi.org/simple"}\n'
            f'wheels = [{{url="https://example.invalid/{wheel.name}", '
            f'size={wheel.stat().st_size}, hash="sha256:{digest}"}}]\n'
        )
    lock.write_text("".join(records), encoding="utf-8")
    return root, lock


def _args(kit):
    root, lock = kit
    return ["--kit", str(root), "--lock", str(lock)]


def _seal(kit):
    assert offline.main(["prepare", *_args(kit)]) == 0
    digest = hashlib.sha256((kit[0] / offline.MANIFEST).read_bytes()).hexdigest()
    return [*_args(kit), "--manifest-sha256", digest]


def test_production_lock_covers_exact_runtime_and_excludes_extras():
    lock = (offline.ROOT / "uv.lock").read_bytes()
    packages = offline._runtime(lock)
    assert set(packages) == {"preflightops", "cryptography", "cffi", "pycparser", "pyyaml"}
    assert len(tomllib.loads(lock.decode())["package"]) > len(packages)
    tags = set(offline.sys_tags())
    for name, package in packages.items():
        if name != "preflightops":
            assert any(
                offline.parse_wheel_filename(Path(wheel["url"]).name)[3] & tags
                for wheel in package["wheels"]
            )


def test_real_offline_pip_in_a_fresh_environment(kit, tmp_path, monkeypatch, capsys):
    args = _seal(kit)
    assert capsys.readouterr().out.strip() == args[-1]
    assert offline.main(["verify", *args]) == 0
    assert offline.main(["prepare", *_args(kit)]) == 2
    destination = tmp_path / "new cli"
    monkeypatch.setenv("PIP_TARGET", str(tmp_path / "wrong-location"))
    assert offline.main(["install", *args, "--venv", str(destination)]) == 0
    assert not (tmp_path / "wrong-location").exists()
    python = destination / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(
        [str(python), "-I", "-c", "import preflightops; assert preflightops.ORIGIN == 'synthetic'"],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
    assert offline.main(["install", *args, "--venv", str(destination)]) == 2


@pytest.mark.parametrize(
    "failure",
    ["missing", "wheel", "extra", "manifest", "pin", "lock", "platform", "link", "directory"],
)
def test_invalid_kit_never_starts_install(kit, failure, tmp_path, monkeypatch):
    args = _seal(kit)
    root, lock = kit
    candidate = next(root.glob("preflightops-*.whl"))
    manifest = root / offline.MANIFEST
    if failure == "missing":
        candidate.unlink()
    elif failure == "wheel":
        candidate.write_bytes(candidate.read_bytes() + b"changed")
    elif failure == "extra":
        _wheel(root, "pytest", "1.0")
    elif failure == "manifest":
        manifest.write_bytes(manifest.read_bytes() + b"\n")
    elif failure == "pin":
        args[-1] = "0" * 64
    elif failure == "lock":
        lock.write_bytes(lock.read_bytes() + b"\n")
    elif failure == "platform":
        monkeypatch.setattr(offline.sysconfig, "get_platform", lambda: "different")
    elif failure == "link":
        if os.name == "nt":
            # Restricted Windows runners cannot always create links.
            original = Path.is_symlink
            monkeypatch.setattr(Path, "is_symlink", lambda p: p == candidate or original(p))
        else:
            (tmp_path / "duplicate").hardlink_to(candidate)
    else:
        (root / "unexpected").mkdir()
    monkeypatch.setattr(offline, "_install", lambda *_: pytest.fail("unsafe install"))
    assert offline.main(["install", *args, "--venv", str(tmp_path / "new")]) == 2


@pytest.mark.parametrize("failure", ["runtime", "candidate", "name", "abi", "source", "graph"])
def test_prepare_cannot_bless_unlocked_or_unsupported_wheels(kit, failure):
    root, lock = kit
    runtime = next(root.glob("cffi-*.whl"))
    candidate = next(root.glob("preflightops-*.whl"))
    if failure == "runtime":
        runtime.write_bytes(runtime.read_bytes() + b"not approved")
    elif failure == "candidate":
        candidate.rename(root / "preflightops-0.0.0-py3-none-any.whl")
    elif failure == "name":
        _wheel(root, "preflightops", offline._version(), declared="different")
    elif failure == "abi":
        runtime.rename(root / "cffi-1.0-cp27-cp27m-win32.whl")
    elif failure == "source":
        runtime.rename(root / "cffi-1.0.tar.gz")
    else:
        lock.write_bytes(lock.read_bytes().replace(b'name="cffi"', b'name="other"'))
    assert offline.main(["prepare", *_args(kit)]) == 2
    assert not (root / offline.MANIFEST).exists()


def test_external_pin_blocks_replacement_of_both_manifest_and_candidate(kit):
    args = _seal(kit)
    root, _ = kit
    manifest = root / offline.MANIFEST
    original = json.loads(manifest.read_bytes())
    assert original["version"] == offline._version()
    assert len(original["wheels"]) == 5
    candidate = next(root.glob("preflightops-*.whl"))
    candidate.write_bytes(candidate.read_bytes() + b"substituted")
    manifest.unlink()
    replacement = _seal(kit)
    assert replacement[-1] != args[-1]
    assert offline.main(["verify", *args]) == 2
