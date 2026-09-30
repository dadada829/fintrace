"""执行质量门并追加不可覆盖的 Markdown 实测记录。"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="执行探针，将简要结论写入 P2 记录。")
    parser.add_argument("--summary", required=True, help="写入 Markdown 运行记录的一句话结果")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="命令；可用 -- 与记录参数分隔")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("需要提供要运行的命令")
    sys.stdout.reconfigure(encoding="utf-8")
    result = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT / "backend",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = result.stdout + result.stderr
    record = ROOT / "docs/reviews/2026-09-28-p2-validation-results.md"
    log_dir = ROOT / "backend/var/p2-runs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    log = log_dir / f"{stamp}.log"
    log.write_text(output, encoding="utf-8")
    record.parent.mkdir(parents=True, exist_ok=True)
    if not record.exists():
        record.write_text(
            "# P2 真实验证结果\n\n仅记录有具体数据的测试与探针结果。"
            "阶段实现说明见 docs/implementation/2026-09-28-p2-completion.md。\n\n## 运行记录\n\n"
            "| 日期 | 代码版本 | 策略或配置 | 结论 |\n|---|---|---|---|\n",
            encoding="utf-8",
        )
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("找不到 git")
    revision = subprocess.run(
        [git, "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    summary = " ".join(args.summary.splitlines()).replace("|", "\\|")
    with record.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(
            f"\n| {datetime.now().astimezone().isoformat(timespec='seconds')} | "
            f"{revision} + 工作树 | "
            f"`{' '.join(command)}` | {summary}；"
            f"exit={result.returncode}；原始输出见 `{log.relative_to(ROOT).as_posix()}` |\n"
        )
    print(output)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
