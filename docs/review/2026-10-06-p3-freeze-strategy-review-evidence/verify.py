"""核验本轮文档和原稿、保护原工作树；不访问数据库/模型。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
ALLOWED = {
    "docs/adr/0031-p3-eval-corpus-and-freeze-strategy.md",
    "docs/implementation/2026-10-06-p3-freeze-bootstrap.md",
    "docs/adr/README.md",
    "docs/implementation/README.md",
    "docs/review/README.md",
}
REPORT = "docs/review/2026-10-06-p3-freeze-strategy-review.md"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    git = shutil.which("git")
    if git is None:
        raise SystemExit("git 不可用")
    baseline = json.loads((EVIDENCE / "baseline.json").read_text("utf-8"))
    changed = [
        name
        for name, expected in baseline["files"].items()
        if not (ROOT / name).is_file() or sha(ROOT / name) != expected
    ]
    output = EVIDENCE / "verification.json"
    # 本核验必产出此文件，保证首次核验自己的证据链接也能解析。
    output.touch(exist_ok=True)
    bad_links, local_count, bad_fences = [], 0, []
    for name in sorted(ALLOWED | {REPORT}):
        path = ROOT / name
        body = path.read_text("utf-8")
        if len(re.findall(r"^```", body, re.MULTILINE)) % 2:
            bad_fences.append(name)
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)\n]+)\)", body):
            target = match.group(1).strip().strip("<>")
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            local_count += 1
            if not (path.parent / unquote(target.split("#", 1)[0])).exists():
                bad_links.append({"file": name, "target": target})
    files = set(
        subprocess.check_output(  # noqa: S603 — 固定只读 Git 命令，不使用 shell
            [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
        )
        .decode("utf-8")
        .strip("\0")
        .split("\0")
    )
    unexpected_new = [
        name
        for name in sorted(files - baseline["files"].keys())
        if name != REPORT and not (ROOT / name).is_relative_to(EVIDENCE)
    ]
    checks = []
    ruff = ROOT / "backend/.venv/Scripts/ruff.exe"
    for arguments in ("check", "format --check"):
        command = [
            str(ruff),
            *arguments.split(),
            "--config",
            str(ROOT / "backend/pyproject.toml"),
            str(EVIDENCE / "probe.py"),
            str(EVIDENCE / "verify.py"),
        ]
        run = subprocess.run(  # noqa: S603 — 固定项目工具和参数列表，不使用 shell
            command, cwd=ROOT, capture_output=True, encoding="utf-8", check=False
        )
        checks.append(
            {
                "arguments": arguments,
                "exit_code": run.returncode,
                "stdout": run.stdout,
                "stderr": run.stderr,
            }
        )
    originals = {
        name: sha(EVIDENCE / item["snapshot"]) == item["sha256"]
        for name, item in baseline["originals"].items()
    }
    findings = re.findall(r"^\| (FS-\d{2}) \|", (ROOT / REPORT).read_text("utf-8"), re.MULTILINE)
    head = subprocess.check_output(  # noqa: S603 — 固定只读 Git 命令，不使用 shell
        [git, "rev-parse", "HEAD"], cwd=ROOT, encoding="utf-8"
    ).strip()
    result = {
        "head": head,
        "baseline_file_count": len(baseline["files"]),
        "changed_existing_files": changed,
        "unexpected_existing_changes": sorted(set(changed) - ALLOWED),
        "protected_existing_file_count": len(baseline["files"].keys() - ALLOWED),
        "unexpected_new_files": unexpected_new,
        "original_snapshots_preserved": originals,
        "markdown_file_count": len(ALLOWED | {REPORT}),
        "local_link_count": local_count,
        "broken_local_links": bad_links,
        "unbalanced_fences": bad_fences,
        "finding_count": len(findings),
        "quality_checks": checks,
        "document_sha256": {name: sha(ROOT / name) for name in sorted(ALLOWED | {REPORT})},
    }
    result["passed"] = (
        head == baseline["head"]
        and not result["unexpected_existing_changes"]
        and not unexpected_new
        and all(originals.values())
        and not bad_links
        and not bad_fences
        and len(findings) == len(set(findings)) == 12
        and all(check["exit_code"] == 0 for check in checks)
    )
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
