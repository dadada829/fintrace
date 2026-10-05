"""核验本轮文档、快照和修改范围；不访问数据库或模型。"""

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
GIT = shutil.which("git")
ALLOWED = {
    "docs/implementation/2026-10-05-p3-lexical-ab-plan.md",
    "docs/implementation/README.md",
    "docs/review/README.md",
}
REPORT = "docs/review/2026-10-05-p3-lexical-ab-plan-review.md"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if GIT is None:
        raise SystemExit("git 不可用，无法核验工作树")
    baseline = json.loads((EVIDENCE / "baseline.json").read_text("utf-8"))
    changes = [
        name
        for name, expected in baseline["files"].items()
        if not (ROOT / name).is_file() or sha(ROOT / name) != expected
    ]
    files = set(
        subprocess.check_output(  # noqa: S603 — 固定 Git 子命令、参数列表，不使用 shell
            [GIT, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
            encoding="utf-8",
        )
        .strip("\0")
        .split("\0")
    )
    unexpected_new = [
        name
        for name in sorted(files - baseline["files"].keys())
        if name != REPORT and not (ROOT / name).is_relative_to(EVIDENCE)
    ]
    # 初始快照用逐行 Git 输出，带中文的路径被 Git 引号转义而未被哈希。
    # 不事后伪造初始哈希；这些额外文件必须逐字节等于未变的 HEAD。
    head_checked = []
    for name in unexpected_new[:]:
        frozen = subprocess.run(  # noqa: S603 — 路径来自 Git，作为单一 rev:path 参数传入
            [GIT, "show", f"{baseline['head']}:{name}"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if frozen.returncode == 0 and (ROOT / name).read_bytes() == frozen.stdout:
            head_checked.append(name)
            unexpected_new.remove(name)
    links, bad_links = [], []
    bad_fences = []
    for name in sorted(ALLOWED | {REPORT}):
        path = ROOT / name
        body = path.read_text("utf-8")
        if len(re.findall(r"^```", body, re.MULTILINE)) % 2:
            bad_fences.append(name)
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)\n]+)\)", body):
            target = match.group(1).strip().strip("<>")
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            resolved = path.parent / unquote(target.split("#", 1)[0])
            links.append({"file": name, "target": target, "exists": resolved.exists()})
            if not resolved.exists():
                bad_links.append(links[-1])
    findings = re.findall(r"^\| (F-\d{2}) \|", (ROOT / REPORT).read_text("utf-8"), re.MULTILINE)
    plan = (ROOT / "docs/implementation/2026-10-05-p3-lexical-ab-plan.md").read_text("utf-8")
    required = [
        "待 Phase A 契约落盘与冻结",
        "文档级 Holdout ≥20%",
        "quote-norm-v1",
        "LIMIT 前匹配关系",
        "Train/Dev 文档参考语料",
        "generated_at",
        "reference_version",
        "baseline 与 winner",
        "不可逆消费事件",
        "Recall@10 ≥90%",
        "MRR@10 ≥0.70",
        "Recall@5 ≥85%",
        "59/60",
        "Acceptance Incomplete",
        "P2 正式关闭",
    ]
    missing = [marker for marker in required if marker not in plan]
    result = {
        "head": subprocess.check_output(  # noqa: S603 — 固定 Git 子命令，不使用 shell
            [GIT, "rev-parse", "HEAD"], cwd=ROOT, encoding="utf-8"
        ).strip(),
        "original_snapshot_preserved": sha(EVIDENCE / "original-plan.md")
        == baseline["original_plan_sha256"],
        "baseline_file_count": len(baseline["files"]),
        "changed_existing_files": changes,
        "unexpected_existing_changes": sorted(set(changes) - ALLOWED),
        "protected_existing_file_count": len(baseline["files"].keys() - ALLOWED),
        "extra_files_verified_identical_to_head": head_checked,
        "unexpected_new_files": unexpected_new,
        "checked_markdown_files": len(ALLOWED | {REPORT}),
        "local_link_count": len(links),
        "broken_local_links": bad_links,
        "unbalanced_fence_files": bad_fences,
        "finding_count": len(findings),
        "unique_finding_count": len(set(findings)),
        "missing_plan_contract_markers": missing,
        "document_sha256": {name: sha(ROOT / name) for name in sorted(ALLOWED | {REPORT})},
    }
    result["passed"] = (
        result["head"] == baseline["head"]
        and result["original_snapshot_preserved"]
        and not result["unexpected_existing_changes"]
        and not unexpected_new
        and not bad_links
        and not bad_fences
        and not missing
        and len(findings) == len(set(findings)) == 12
    )
    (EVIDENCE / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
