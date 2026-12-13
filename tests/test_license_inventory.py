import hashlib
import tomllib
from importlib.metadata import PathDistribution
from zipfile import ZipFile

import pytest

from scripts import license_inventory as inventory

HEADER = "Name: Demo\nVersion: 1\nLicense-Expression: MIT\n"


@pytest.fixture
def lock():
    return {
        "package": [
            {"name": "preflightops", "source": {"editable": "."}},
            {"name": "demo", "version": "1", "source": {"registry": "https://pypi.org/simple"}},
        ]
    }


@pytest.fixture
def dist(tmp_path):
    info = tmp_path / "demo-1.dist-info"
    (info / "licenses").mkdir(parents=True)
    (info / "METADATA").write_text(HEADER, encoding="utf-8")
    (info / "RECORD").write_text("demo-1.dist-info/licenses/LICENSE,,\n", encoding="utf-8")
    (info / "licenses/LICENSE").write_bytes(b"private license text")
    return PathDistribution(info)


def test_exact_installation_and_notice_fingerprint(lock, dist):
    report = inventory.render(lock, [dist])
    assert "demo | 1 | Expression MIT | 1 |" in report
    assert "preflightops" not in report and "private" not in report
    assert report == inventory.render(lock, [dist])
    dist.locate_file("demo-1.dist-info/licenses/LICENSE").write_bytes(b"amended")
    assert report != inventory.render(lock, [dist])
    lock["package"][1]["version"] = "2"
    assert "demo | 2 | Missing metadata" in inventory.render(lock, [dist])


def test_withhold_unknown_labels_and_missing_files(lock, dist):
    info = dist.locate_file("demo-1.dist-info")
    (info / "METADATA").write_text(
        "Name: Demo\nVersion: 1\nLicense: private\nClassifier: License :: BSD License\n",
        encoding="utf-8",
    )
    (info / "RECORD").write_bytes(b"")
    report = inventory.render(lock, [dist])
    assert "Legacy BSD License, unresolved | 0 | Inspect artifact" in report
    assert "private" not in report


def test_ambiguous_and_unsafe_sources_are_rejected(lock, dist):
    with pytest.raises(ValueError, match="Ambiguous installed"):
        inventory.render(lock, [dist, dist])
    dist.locate_file("LICENSE").write_bytes(b"outside")
    dist.locate_file("demo-1.dist-info/RECORD").write_bytes(b"demo-1.dist-info/../LICENSE,,\n")
    with pytest.raises(ValueError, match="Unsafe notice"):
        inventory.render(lock, [dist])
    lock["package"][1]["source"] = {"editable": "."}
    with pytest.raises(ValueError, match="non-registry"):
        inventory.render(lock, [])


def make_wheel(tmp_path, lock, header=HEADER):
    path = tmp_path / "demo-1-py3-none-any.whl"
    with ZipFile(path, "w") as archive:
        archive.writestr("demo-1.dist-info/METADATA", header)
        archive.writestr("demo-1.dist-info/licenses/LICENSE", b"private license text")
        archive.writestr("demo.py", "raise RuntimeError")
    lock["package"][1]["wheels"] = [
        {
            "url": f"https://files.pythonhosted.org/{path.name}",
            "size": path.stat().st_size,
            "hash": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    ]
    return path


def test_offline_wheel_bound_to_lock(tmp_path, lock, dist):
    path = make_wheel(tmp_path, lock)
    report = inventory.render(lock, [], tmp_path)
    assert report.splitlines()[-1] == inventory.render(lock, [dist]).splitlines()[-1]
    assert "1 verified wheels, 0 unavailable" in report
    assert path.name in report and "private" not in report
    assert not (tmp_path / "demo.py").exists()
    with pytest.raises(ValueError, match="Ambiguous wheel"):
        inventory.render(lock, [dist], tmp_path)
    path.write_bytes(b"X" + path.read_bytes()[1:])
    with pytest.raises(ValueError, match="digest"):
        inventory.render(lock, [], tmp_path)
    path.write_bytes(b"")
    with pytest.raises(ValueError, match="size"):
        inventory.render(lock, [], tmp_path)


def test_identity_mismatch_and_off_lock_archive(tmp_path, lock):
    make_wheel(tmp_path, lock, HEADER.replace("Demo", "Other"))
    with pytest.raises(ValueError, match="identity"):
        inventory.render(lock, [], tmp_path)
    lock["package"][1]["wheels"] = []
    with pytest.raises(ValueError, match="absent from lock"):
        inventory.render(lock, [], tmp_path)


def test_checked_inventory_matches_locked_external_identities():
    lock = tomllib.loads((inventory.ROOT / "uv.lock").read_text("utf-8"))
    report = (inventory.ROOT / "docs/LICENSE_INVENTORY.md").read_text("utf-8")
    rows = [line.split(" | ")[0:2] for line in report.splitlines() if line.startswith("| ")]
    assert rows[2:] == sorted(
        [
            [f"| {pkg['name']}", pkg["version"]]
            for pkg in lock["package"]
            if "registry" in pkg["source"]
        ]
    )
