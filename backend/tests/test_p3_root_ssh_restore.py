"""root SSH 恢复须同时撤销全局/Match 禁令，保留工程限制与新增管理员密钥。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p3_root_ssh_restore import access, restored_config, restored_keys  # noqa: E402

# Python 2.7 兼容模块通过运行脚本的动态依赖加载，保持与 CentOS 实际执行一致。
hardened_config = access.hardened_config


def test_restore_global_and_match_policy_preserves_engineer_restrictions():
    original = (
        b"PasswordAuthentication yes\nPermitRootLogin yes\n"
        b"Match Address 10.1.1.1\n    X11Forwarding no\n"
    )
    result = restored_config(hardened_config(original))
    assert result.startswith(
        b"# fintrace-vm-access-v1\n# user-requested-root-ssh-restore-v1\nPermitRootLogin yes\n"
    )
    assert (
        b"Match User root\n    PermitRootLogin yes\n    PubkeyAuthentication yes\n"
        b"    PasswordAuthentication yes\n"
    ) in result
    assert b"Match User fintrace-engineer\n    AllowTcpForwarding no\n" in result
    assert b"    PasswordAuthentication no\n" in result
    assert result.endswith(b"Match Address 10.1.1.1\n    X11Forwarding no\n")
    assert b"PermitRootLogin no" not in result


def test_drift_or_repeated_restore_refused():
    with pytest.raises(ValueError):
        restored_config(b"PermitRootLogin no\n")
    with pytest.raises(ValueError):
        restored_config(restored_config(hardened_config(b"PermitRootLogin yes\n")))


def test_restore_only_revoked_key_preserves_other_admin_keys_and_original_options():
    existing = b"ssh-ed25519 OTHER new-admin"
    original = b'from="192.168.100.1" ssh-ed25519 OLD old-admin\nssh-ed25519 OTHER older-admin\n'
    result = restored_keys(existing, original, "ssh-ed25519", "OLD")
    assert result == existing + b"\n" + original.splitlines(True)[0]
    assert restored_keys(result, original, "ssh-ed25519", "OLD") == result


def test_missing_original_key_refused():
    with pytest.raises(ValueError):
        restored_keys(b"", b"ssh-ed25519 OTHER other\n", "ssh-ed25519", "OLD")


def test_failed_reload_restores_both_files_and_reloads_original_policy(monkeypatch):
    import scripts.p3_root_ssh_restore as module

    access = module.access
    original_config = hardened_config(b"PermitRootLogin yes\nPasswordAuthentication yes\n")
    original_keys = b"ssh-ed25519 OTHER current-admin\n"
    files = {
        access.CONFIG: original_config,
        access.KEYS: original_keys,
        access.BACKUP + "/authorized_keys.before": b"ssh-ed25519 OLD revoked-admin\n",
        access.BACKUP + "/prepared.json": json.dumps(
            {
                "config_candidate_sha256": access.digest(original_config),
                "key_type": "ssh-ed25519",
                "key_blob": "OLD",
            }
        ).encode(),
    }
    monkeypatch.setattr(module.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(module.os, "mkdir", lambda *_args: None)
    monkeypatch.setattr(access, "no_symlinks", lambda _path: None)
    monkeypatch.setattr(access, "read_root_file", lambda path: files[path])

    def write(path, data, expected=None):
        if expected is not None:
            assert access.digest(files[path]) == expected
        files[path] = data

    reloads = []

    def checked(args):
        if args == ["systemctl", "reload", "sshd"]:
            reloads.append(args)
            if len(reloads) == 1:
                raise RuntimeError("reload_failed")
        return {"exit": 0}

    monkeypatch.setattr(access, "atomic_write", write)
    monkeypatch.setattr(access, "checked", checked)
    with pytest.raises(RuntimeError, match="reload_failed"):
        module.restore()
    assert files[access.CONFIG] == original_config
    assert files[access.KEYS] == original_keys
    assert len(reloads) == 2
