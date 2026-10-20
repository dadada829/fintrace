"""仅暂存本轮 P6 文档；保留工作区已有 P3 增量。"""
from pathlib import Path
import difflib
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-20-p6-records-evidence"

patches = []
for path in ("TODO.md", "ROADMAP.md", "docs/implementation/README.md"):
    head = subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT).decode("utf-8")
    current = (ROOT / path).read_text(encoding="utf-8")
    kept = []
    for line in current.splitlines(keepends=True):
        unrelated = line.startswith(("- [ ] P3-07", "- [ ] P3-08", "- [x] P3-08", "- [ ] 下一轮语料重建前置：", "| [P3 "))
        if unrelated and line not in head.splitlines(keepends=True):
            continue
        kept.append(line)
    desired = "".join(kept)
    patches.extend(difflib.unified_diff(head.splitlines(keepends=True), desired.splitlines(keepends=True), fromfile=f"a/{path}", tofile=f"b/{path}"))
patch = "".join(patches)
assert "ADR-0059" not in patch and "ADR-0060" not in patch
patch_path = WORK / "p6-docs-only.patch"
patch_path.write_text(patch, encoding="utf-8", newline="\n")
subprocess.run(["git", "apply", "--cached", "--whitespace=error", str(patch_path)], cwd=ROOT, check=True)
subprocess.run(["git", "add", "--", "docs/implementation/2026-10-20-p6-result-records.md", "docs/adr/0057-p6-tool-governance-and-human-approval.md", "docs/evaluation/p6/gateway-v1-result-records-v1", "docs/review/2026-10-20-p6-records-evidence"], cwd=ROOT, check=True)
logs = [str(p.relative_to(ROOT)) for p in RAW.rglob("*.log")]
subprocess.run(["git", "add", "-f", "--", *logs], cwd=ROOT, check=True)
manifest = json.loads((RAW / "SHA256SUMS.json").read_text(encoding="utf-8"))
for row in manifest["files"]:
    path = (RAW / row["path"]).relative_to(ROOT).as_posix()
    blob = subprocess.check_output(["git", "show", f":{path}"], cwd=ROOT)
    assert len(blob) == row["bytes"] and hashlib.sha256(blob).hexdigest() == row["sha256"], path
names = subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=ROOT).decode("utf-8").splitlines()
assert all(p.startswith(("docs/review/2026-10-20-p6-records-evidence/", "docs/evaluation/p6/gateway-v1-result-records-v1/")) or p in ("TODO.md", "ROADMAP.md", "docs/implementation/README.md", "docs/implementation/2026-10-20-p6-result-records.md", "docs/adr/0057-p6-tool-governance-and-human-approval.md") for p in names)
print(json.dumps({"staged_files": len(names), "sealed_index_files_verified": len(manifest["files"]), "forced_raw_logs": len(logs)}, ensure_ascii=False))
