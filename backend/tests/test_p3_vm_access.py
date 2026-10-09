"""真实 root 旁路的修复回归与关键防锁出条件。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from scripts.p3_vm_access import forwarding_denied, root_denied, ssh_args  # noqa: E402

REMOTE = ROOT / "scripts/p3_vm_access_remote.py"
KEY = {"key_type": "ssh-ed25519", "key_blob": "AAAATESTPUBLIC"}


def local_remote(action, request):
    run = subprocess.run(  # noqa: S603 -- 固定仓库脚本，只执行无副作用的 fixture 分支。
        [sys.executable, str(REMOTE), action],
        input=json.dumps(request),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return run, json.loads(run.stdout)


@pytest.mark.parametrize("prefix", ["", "restrict ", 'command="echo hello world",no-pty '])
def test_exact_engineering_key_removed_without_other_key_changes(prefix):
    # 复现原 root authorized_keys 中未经角色限制的工程密钥；涵盖带选项的同一密钥。
    original = (
        "# owner keys\r\n"
        + prefix
        + "ssh-ed25519 AAAATESTPUBLIC engineer's key\r\n"
        + "ssh-rsa DIFFERENTPUBLIC comment ssh-ed25519 AAAATESTPUBLIC\n"
    )
    run, result = local_remote("filter", {**KEY, "text": original})
    assert run.returncode == 0
    assert result == {
        "removed": 1,
        "text": "# owner keys\r\nssh-rsa DIFFERENTPUBLIC comment ssh-ed25519 AAAATESTPUBLIC\n",
    }


def test_all_copies_removed_but_empty_and_malformed_lines_retained():
    text = "\nmalformed '\nssh-ed25519 AAAATESTPUBLIC\nssh-ed25519 AAAATESTPUBLIC duplicate\n"
    _, result = local_remote("filter", {**KEY, "text": text})
    assert result == {"removed": 2, "text": "\nmalformed '\n"}


def test_match_override_precedes_old_root_exception_and_keeps_other_users():
    original = (
        "PasswordAuthentication yes\nMatch User root\n PermitRootLogin yes\n"
        "Match User owner\n X11Forwarding yes\n"
    )
    run, result = local_remote("config", {"text": original})
    assert run.returncode == 0
    text = result["text"]
    assert text.startswith("# fintrace-vm-access-v1\nPermitRootLogin no\n")
    assert text.index("Match User root\n    PermitRootLogin no") < text.index(
        "Match User root\n PermitRootLogin yes"
    )
    assert "Match User owner\n X11Forwarding yes\n" in text
    assert "    PasswordAuthentication no\n" in text
    assert "    AllowTcpForwarding no\n" in text


def test_reapplying_managed_policy_refused():
    _, first = local_remote("config", {"text": "PasswordAuthentication yes\n"})
    run, result = local_remote("config", {"text": first["text"]})
    assert run.returncode == 1
    assert result["error_type"] == "ValueError"


@pytest.mark.parametrize(
    "stderr", ["Connection timed out", "Host key verification failed", "Connection refused"]
)
def test_transport_failure_is_not_successful_root_denial(monkeypatch, stderr):
    monkeypatch.setattr(
        subprocess, "run", lambda *_a, **_kw: subprocess.CompletedProcess([], 255, "", stderr)
    )
    assert root_denied(Path("known-engineering-key"))["authentication_denied"] is False


def test_only_explicit_authentication_denial_counts(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_a, **_kw: subprocess.CompletedProcess(
            [], 255, "", "root@192.168.100.128: Permission denied (publickey,password)."
        ),
    )
    assert root_denied(Path("known-engineering-key"))["authentication_denied"] is True


def test_probe_never_reuses_existing_root_control_session():
    args = ssh_args("root", Path("known-engineering-key"))
    assert "ControlMaster=no" in args and "ControlPath=none" in args
    assert "StrictHostKeyChecking=yes" in args and "IdentitiesOnly=yes" in args


def test_unknown_target_role_refused():
    with pytest.raises(ValueError):
        ssh_args("other-admin", Path("known-engineering-key"))


def test_centos_74_challenge_auth_stays_global():
    original = "ChallengeResponseAuthentication no\nPasswordAuthentication yes\n"
    _, result = local_remote("config", {"text": original})
    text = result["text"]
    assert text.count("ChallengeResponseAuthentication") == 1
    assert text.index("ChallengeResponseAuthentication no") < text.index("Match User root")


@pytest.mark.parametrize(
    "stderr,denied",
    [
        ("remote port forwarding failed for listen port 0", True),
        ("Permission denied (publickey,password).", False),
        ("Connection refused", False),
    ],
)
def test_forwarding_denial_distinguished_from_auth_and_transport(monkeypatch, stderr, denied):
    monkeypatch.setattr(
        subprocess, "run", lambda *_a, **_kw: subprocess.CompletedProcess([], 255, "", stderr)
    )
    assert forwarding_denied(Path("known-engineering-key"))["channel_denied"] is denied
