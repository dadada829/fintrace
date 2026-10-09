"""CentOS VM 工程访问修复：先验证普通账号，再撤销 root SSH；保留控制台恢复。"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

TARGET = "192.168.100.128"
ENGINEER = "fintrace-engineer"
REMOTE = Path(__file__).with_name("p3_vm_access_remote.py")


def ssh_args(user: str, key: Path) -> list[str]:
    if user not in ("root", ENGINEER):
        raise ValueError("不接受未知操作角色")
    return [
        "ssh",
        "-i",
        str(key),
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=8",
        "-o",
        "ConnectionAttempts=1",
        "-o",
        "ForwardAgent=no",
        "-o",
        "ControlMaster=no",
        "-o",
        "ControlPath=none",
        user + "@" + TARGET,
    ]


def remote_call(action: str, user: str, key: Path, request: dict[str, Any]) -> dict[str, Any]:
    if action not in ("prepare", "revoke", "probe"):
        raise ValueError("未知远端动作")
    program = (
        "__name__ = 'p3_vm_access_remote'\n"
        + REMOTE.read_text(encoding="utf-8")
        + "\nmain(json.loads("
        + repr(json.dumps(request, ensure_ascii=True))
        + "))\n"
    )
    run = subprocess.run(
        [*ssh_args(user, key), "python - " + action],
        input=program,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
    )
    if run.returncode != 0:
        raise RuntimeError("远端动作失败：" + action + "，退出码 " + str(run.returncode))
    result = json.loads(run.stdout)
    if not isinstance(result, dict):
        raise ValueError("远端收据格式不符")
    return result


def root_denied(key: Path) -> dict[str, Any]:
    run = subprocess.run(
        [*ssh_args("root", key), "id"],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    # 只把服务器明确拒绝认证判作成功，网络故障不算隔离通过。
    denied = run.returncode == 255 and "Permission denied" in run.stderr
    return {"exit": run.returncode, "stderr": run.stderr.strip(), "authentication_denied": denied}


def forwarding_denied(key: Path) -> dict[str, Any]:
    args = ssh_args(ENGINEER, key)
    run = subprocess.run(
        [
            *args[:-1],
            "-N",
            "-o",
            "ExitOnForwardFailure=yes",
            "-R",
            "127.0.0.1:0:127.0.0.1:15433",
            args[-1],
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    return {
        "exit": run.returncode,
        "stderr": run.stderr.strip(),
        "channel_denied": run.returncode == 255 and "remote port forwarding failed" in run.stderr,
    }


def fresh_engineer_probe(key: Path) -> dict[str, Any]:
    result = remote_call("probe", ENGINEER, key, {})
    if not result.get("denial_checks_passed"):
        raise ValueError("工程账号仍有越权路径")
    # CentOS sudo 可能要求 TTY，额外验证有 TTY 时仍拒绝，避免把无终端误当成无权限。
    args = ssh_args(ENGINEER, key)
    tty = subprocess.run(
        [*args[:-1], "-tt", args[-1], "sudo -n true"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    result["sudo_with_tty"] = {
        "exit": tty.returncode,
        "stdout": tty.stdout.strip(),
        "stderr": tty.stderr.strip(),
    }
    if tty.returncode != 1:
        raise ValueError("有终端的 sudo 未被拒绝，或 SSH 探针失败")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "revoke", "verify"))
    parser.add_argument("--key", type=Path, default=Path.home() / ".ssh/fintrace_vm")
    parser.add_argument("--owner-console-confirmed", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    # 所有输出均为新收据，先预留文件；不会先撤销访问再发现无法记录。
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        result: dict[str, Any] = {"stage": args.action}
        try:
            if args.action in ("prepare", "revoke") and not args.owner_console_confirmed:
                raise ValueError("必须先确认独立控制台入口")
            if args.action == "prepare":
                fields = args.key.with_suffix(".pub").read_text(encoding="utf-8").split()
                result["prepared"] = remote_call(
                    "prepare",
                    "root",
                    args.key,
                    {
                        "owner_console_confirmed": True,
                        "key_type": fields[0],
                        "key_blob": fields[1],
                    },
                )
            elif args.action == "revoke":
                result["before_revoke_engineer_probe"] = fresh_engineer_probe(args.key)
                result["revoked"] = remote_call(
                    "revoke",
                    "root",
                    args.key,
                    {
                        "owner_console_confirmed": True,
                        "engineering_login_verified": True,
                    },
                )
                result["after_revoke_engineer_probe"] = fresh_engineer_probe(args.key)
                result["root_login"] = root_denied(args.key)
                if not result["root_login"]["authentication_denied"]:
                    raise ValueError("root 新连接未被明确拒绝")
            else:
                result["engineer_probe"] = fresh_engineer_probe(args.key)
                result["root_login"] = root_denied(args.key)
                if not result["root_login"]["authentication_denied"]:
                    raise ValueError("root 新连接未被明确拒绝")
                result["forwarding"] = forwarding_denied(args.key)
                if not result["forwarding"]["channel_denied"]:
                    raise ValueError("端口转发未被服务器明确拒绝")
            result["passed"] = True
            result["host_isolation_verified"] = False
            result["task4_formal_ready"] = False
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            result["passed"] = False
            result["error_type"] = type(error).__name__
            print(str(error))
        finally:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(json.dumps({"stage": args.action, "passed": result["passed"]}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
