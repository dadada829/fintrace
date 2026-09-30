"""运行只读检查，并将命令、退出码和完整输出追加到 Markdown 记录。"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("必须在 -- 后提供检查命令")
    executable = Path(command[0])
    if not executable.is_absolute() and ("/" in command[0] or "\\" in command[0]):
        command[0] = str((args.cwd / executable).resolve())

    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    started = datetime.now(UTC).isoformat(timespec="seconds")
    try:
        result = subprocess.run(
            command,
            cwd=args.cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        result = subprocess.CompletedProcess(command, 127, f"{type(exc).__name__}: {exc}\n")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    # Keep reports LF-only even when this helper runs on Windows.  The default
    # text-mode translation would reintroduce mixed endings after pre-commit
    # normalises an existing report.
    with args.report.open("a", encoding="utf-8", newline="\n") as report:
        report.write(
            f"\n## {args.label}\n\n"
            f"- 开始时间（UTC）：`{started}`\n"
            f"- 工作目录：`{args.cwd.resolve()}`\n"
            f"- 命令（参数按 POSIX 引号展示）：`{shlex.join(command)}`\n"
            f"- 退出码：`{result.returncode}`\n\n```text\n{result.stdout}\n```\n"
        )
    sys.stdout.write(result.stdout)
    print(f"\n检查输出已追加到 {args.report.resolve()}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
