"""统一选择项目解释器并执行提交钩子，检查失败不触发平台回退。"""

from __future__ import annotations

import subprocess
import sys

from dev import BACKEND, lock_check, venv_python

COMMANDS = {
    "lint": [
        "-m",
        "ruff",
        "check",
        "--fix",
        "--exit-non-zero-on-fix",
        "app",
        "tests",
        "migrations",
        "../scripts",
    ],
    "format": ["-m", "ruff", "format", "app", "tests", "migrations", "../scripts"],
    "test": ["-m", "pytest", "-q", "-x", "--no-header", "-m", "not integration"],
}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 1 and args[0] == "lock":
        return lock_check()
    if len(args) != 1 or args[0] not in COMMANDS:
        raise SystemExit("用法：python scripts/precommit_backend.py lock|lint|format|test")
    return subprocess.call([str(venv_python()), *COMMANDS[args[0]]], cwd=BACKEND)


if __name__ == "__main__":
    raise SystemExit(main())
