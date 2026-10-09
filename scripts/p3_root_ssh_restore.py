# -*- coding: utf-8 -*-  # noqa: UP009 -- CentOS 系统 Python 2.7 必需。
"""用户明确要求恢复原 root SSH；CentOS Python 2.7/3 兼容，仅读写 SSH 配置。"""

import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
access = importlib.import_module("p3_vm_access_remote")

RESTORE_BACKUP = "/root/fintrace-root-ssh-restore-20261009-v1"


def restored_config(data):
    prefix = (access.MARKER + "\nPermitRootLogin no\n").encode("ascii")
    root_block = b"\nMatch User root\n    PermitRootLogin no\nMatch User fintrace-engineer\n"
    if not data.startswith(prefix) or data.count(root_block) != 1:
        raise ValueError("managed_root_policy_changed")
    enabled = (
        access.MARKER + "\n# user-requested-root-ssh-restore-v1\n"
        "PermitRootLogin yes\nPubkeyAuthentication yes\nPasswordAuthentication yes\n"
    ).encode("ascii")
    enabled_root = (
        b"\nMatch User root\n    PermitRootLogin yes\n"
        b"    PubkeyAuthentication yes\n    PasswordAuthentication yes\n"
        b"Match User fintrace-engineer\n"
    )
    return enabled + data[len(prefix) :].replace(root_block, enabled_root, 1)


def restored_keys(current, original, key_type, blob):
    _, present = access.filter_key(current, key_type, blob)
    if present:
        return current
    recovered = []
    for line in original.splitlines(True):
        _, removed = access.filter_key(line, key_type, blob)
        if removed:
            recovered.append(line)
    if not recovered:
        raise ValueError("original_root_key_missing")
    separator = b"\n" if current and not current.endswith(b"\n") else b""
    result = current + separator + b"".join(recovered)
    if not result.endswith(b"\n"):
        result += b"\n"
    return result


def restore():
    if os.geteuid() != 0:
        raise RuntimeError("execute_in_owner_root_console")
    prepared = json.loads(access.read_root_file(access.BACKUP + "/prepared.json").decode("ascii"))
    current_config = access.read_root_file(access.CONFIG)
    current_keys = access.read_root_file(access.KEYS)
    if access.digest(current_config) != prepared["config_candidate_sha256"]:
        raise ValueError("current_config_changed_review_before_restore")
    candidate = restored_config(current_config)
    keys = restored_keys(
        current_keys,
        access.read_root_file(access.BACKUP + "/authorized_keys.before"),
        prepared["key_type"],
        prepared["key_blob"],
    )
    access.no_symlinks(RESTORE_BACKUP)
    os.mkdir(RESTORE_BACKUP, 0o700)
    access.atomic_write(RESTORE_BACKUP + "/sshd_config.before", current_config)
    access.atomic_write(RESTORE_BACKUP + "/authorized_keys.before", current_keys)
    access.atomic_write(RESTORE_BACKUP + "/sshd_config.candidate", candidate)
    access.checked(["/usr/sbin/sshd", "-t", "-f", RESTORE_BACKUP + "/sshd_config.candidate"])
    keys_written = False
    config_written = False
    try:
        access.atomic_write(access.KEYS, keys, expected=access.digest(current_keys))
        keys_written = True
        access.atomic_write(access.CONFIG, candidate, expected=access.digest(current_config))
        config_written = True
        access.checked(["restorecon", access.CONFIG, access.KEYS])
        access.checked(["/usr/sbin/sshd", "-t"])
        access.checked(["systemctl", "reload", "sshd"])
        root = access.effective("root")
        for name in ("permitrootlogin", "passwordauthentication"):
            if root[name] != "yes":
                raise ValueError("root_effective_policy_not_enabled")
    except Exception:
        if config_written:
            access.atomic_write(access.CONFIG, current_config, expected=access.digest(candidate))
        if keys_written:
            access.atomic_write(access.KEYS, current_keys, expected=access.digest(keys))
        if config_written or keys_written:
            access.checked(["restorecon", access.CONFIG, access.KEYS])
            access.checked(["/usr/sbin/sshd", "-t"])
            access.checked(["systemctl", "reload", "sshd"])
        raise
    receipt = {
        "purpose": "user_requested_root_ssh_restore",
        "root_policy": root,
        "config_sha256": access.digest(candidate),
        "keys_sha256": access.digest(keys),
        "password_changed": False,
        "engineering_root_key_restored": True,
        "vm_engineering_isolation_verified": False,
        "host_isolation_verified": False,
        "task4_formal_ready": False,
    }
    access.atomic_write(RESTORE_BACKUP + "/receipt.json", json.dumps(receipt).encode("ascii"))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    try:
        restore()
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "failed", "error": str(error)}))
        sys.exit(1)
