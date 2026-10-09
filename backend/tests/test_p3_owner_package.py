"""负责人部署包保密/摘要/可重放与工程入口拒绝回归。"""

from __future__ import annotations

import io
import json
import sys
import tarfile
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_build_seal_owner_package import (  # noqa: E402
    PUBLIC,
    archive,
    build,
    requirements,
    sha,
    source_files,
)
from scripts.p3_owner_role_probe import probe, roles  # noqa: E402


def test_archive_deterministic_and_regular_members_only():
    first = archive({"z/file.py": b"pass\n", "a.json": b"{}\n"})
    second = archive({"a.json": b"{}\n", "z/file.py": b"pass\n"})
    assert first == second
    with tarfile.open(fileobj=io.BytesIO(first), mode="r:gz") as tar:
        assert [item.name for item in tar] == ["a.json", "z/file.py"]
        assert all(
            item.isfile() and item.uid == 0 and item.gid == 0 and item.mtime == 0 for item in tar
        )


@pytest.mark.parametrize("path", ["../escape", "/etc/passwd", "dir/../../escape", "dir\\escape"])
def test_unsafe_archive_path_refused(path):
    with pytest.raises(ValueError):
        archive({path: b"unsafe"})


def test_source_allowlist_excludes_credentials_private_data_and_user_owner_package():
    files = source_files(ROOT)
    assert all(not name.endswith(".env") for name in files)
    assert "docs/evaluation/p3/source-roster-draft-v1.json" not in files
    assert "scripts/p3_build_owner_package.py" not in files
    assert {name for name in files if name.endswith(".json")} == set(PUBLIC)
    access = json.loads(files["backend/tests/fixtures/p3/public-gold-v2.access.json"])
    assert access["visibility"] == "public_train_dev"
    assert access["prepared_by"] == "engineer"


def test_dependency_versions_and_hashes_come_from_current_lock():
    lock = tomllib.loads((ROOT / "backend/uv.lock").read_text(encoding="utf-8"))
    raw, chosen = requirements(lock)
    packages = {package["name"]: package for package in lock["package"]}
    for name, version in chosen.items():
        assert version == packages[name]["version"]
        line = next(line for line in raw.decode().splitlines() if line.startswith(name + "=="))
        assert "--hash=sha256:" in line
    assert "greenlet" in chosen and "pydantic-core" in chosen and "httpx" in chosen


def test_package_manifest_matches_every_archive_byte_and_refuses_overwrite(tmp_path):
    output = tmp_path / "owner"
    result = build(ROOT, output)
    raw = (output / "owner-runtime.tar.gz").read_bytes()
    assert result["archive_sha256"] == sha(raw)
    assert result["host_isolation_verified"] is False
    assert result["task4_formal_ready"] is False
    assert result["owner_deployment_executed"] is False
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        manifest = json.load(tar.extractfile("package-manifest.json"))
        for name, digest in manifest["source_sha256"].items():
            assert sha(tar.extractfile(name).read()) == digest
    with pytest.raises(FileExistsError):
        build(ROOT, output)


def test_engineer_refused_before_public_gold_or_files_are_opened(monkeypatch, tmp_path):
    import scripts.p3_owner_role_probe as module

    def denied():
        raise PermissionError("真实身份未通过")

    monkeypatch.setattr(module, "roles", denied)
    with pytest.raises(PermissionError):
        probe(tmp_path / "not-created")
    assert not (tmp_path / "not-created").exists()


def test_windows_is_not_a_posix_owner_environment():
    if sys.platform == "win32":
        with pytest.raises(PermissionError):
            roles()


def test_public_pipeline_real_contract_apis_with_explicit_permission_stub(monkeypatch, tmp_path):
    # 这里只验证真实公开 Gold/quote 与账本 API；身份/权限为受控桩，不能当作 VM 证明。
    import scripts.p3_owner_role_probe as module

    principals = {
        "fintrace-engineer": (1000, 1000),
        "fintrace-runner": (1001, 1001),
        "fintrace-scorer": (1002, 1002),
    }
    root = tmp_path / "pilot"
    root.mkdir()
    original_stat = Path.stat
    monkeypatch.setattr(module, "roles", lambda: principals)

    def fake_stat(self, **kwargs):
        if self == root:
            return type("Info", (), {"st_uid": 0, "st_mode": 0o40700})()
        return original_stat(self, **kwargs)

    monkeypatch.setattr(module.Path, "stat", fake_stat)

    def fake_publish(_namespace, batch, name, data, _uid):
        (batch / name / "input.json").write_bytes(data)

    def fake_access(uid, _gid, paths):
        return [
            path.exists()
            and (
                (uid == 1001 and "runner" in path.parts) or (uid == 1002 and "scorer" in path.parts)
            )
            for path in paths
        ]

    monkeypatch.setattr(module, "publish", fake_publish)
    monkeypatch.setattr(module, "role_access", fake_access)
    result = module.probe(root)
    assert result["ledger"]["purpose"] == "pilot"
    assert result["ledger"]["events"] == 5
    assert result["committed_consumptions"] == 1
    assert result["formal_holdout_consumptions"] == 0
    assert result["task4_formal_ready"] is False
    with pytest.raises(FileExistsError):
        module.probe(root)
