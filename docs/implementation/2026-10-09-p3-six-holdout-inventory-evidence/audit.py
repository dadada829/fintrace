"""检查当前文档链接与本阶段代码/既有文件摘要；不调用私有访问入口。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def main():
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / "doc-links.json"
    docs = ("README.md", "TODO.md", "ARCHITECTURE.md", "ROADMAP.md", "docs/evaluation/p3/README.md", "docs/implementation/README.md", "docs/implementation/2026-10-09-p3-six-holdout-inventory.md", "docs/evaluation/p3/annotation-guide-v1.md")
    missing = []
    count = 0
    for name in docs:
        path = ROOT / name
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if target.startswith(("#", "http:", "https:", "mailto:", "app:", "codex:")):
                continue
            local = unquote(target.split("#", 1)[0].strip("<>"))
            if not local:
                continue
            count += 1
            if not (path.parent / local).exists():
                missing.append({"file": name, "target": target})
    baseline = json.loads((BASE / "protected-baseline.json").read_text(encoding="utf-8"))
    drift = [name for name, digest in baseline.items() if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    code = json.loads((ROOT / "docs/implementation/2026-10-09-p3-guideline-pilot-50-evidence/verified/quality.json").read_text(encoding="utf-8"))["code_sha256"]
    code_drift = [name for name, digest in code.items() if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    result = {"checked": count, "missing": missing, "protected_files": len(baseline), "protected_drift": drift, "code_drift_since_verification": code_drift, "passed": not missing and not drift and not code_drift}
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
