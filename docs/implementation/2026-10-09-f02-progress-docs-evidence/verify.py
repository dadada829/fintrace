"""F-02 文档与当前代码/封存验收一致性检查；不连接 DB 或读取 Holdout。"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from scripts.p3_protocol_contract import ProtocolGates


def routes(path: Path) -> set[str]:
    result = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in ("get", "post") or not node.args:
            continue
        if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            result.add(node.args[0].value)
    return result


def contradictions(texts: dict[str, str]) -> list[str]:
    markers = {
        "README.md": (
            "P2 可信事实层正在完成阶段验收",
            "P2 整体尚未达到路线图退出标准",
            "完整核心集、事实人工确认与未见保留集仍待补齐",
        ),
        "TODO.md": (
            "## 当前优先：P2",
            "完整恢复链路未交付",
            "当前没有 SSE endpoint",
        ),
        "ROADMAP.md": (
            "query analysis 与结构化路由尚未实现",
            "检索服务尚未组装",
            "核心生产评测尚待完成",
            "当前完整业务复验尚未结束",
        ),
        "ARCHITECTURE.md": ("但阶段验收指标仍未达成；P3 只有",),
    }
    return [f"{path}: {marker}" for path, values in markers.items()
            for marker in values if marker in texts[path]]


def verify() -> dict:
    baseline = json.loads((EVIDENCE / "baseline.json").read_bytes())
    docs = baseline["allowed_docs"]
    texts = {path: (ROOT / path).read_text(encoding="utf-8") for path in docs}
    historical = {
        path: subprocess.check_output(
            ["git", "show", f"{baseline['head']}:{path}"], cwd=ROOT
        ).decode("utf-8")
        for path in ("README.md", "TODO.md", "ROADMAP.md", "ARCHITECTURE.md")
    }
    checks = {}
    checks["original_errors_reproduced"] = bool(contradictions(historical))
    checks["original_errors_removed"] = not contradictions(texts)
    required_routes = {
        "/documents", "/ingest-jobs/{job_id}", "/ingest-jobs/{job_id}/resume",
        "/ingest-events/{job_id}", "/documents/{doc_id}/tables",
    }
    checks["ingest_routes_exist"] = required_routes <= routes(
        ROOT / "backend/app/api/routers/documents.py"
    )
    checks["retrieval_route_exists"] = "/retrieve" in routes(
        ROOT / "backend/app/api/routers/retrieve.py"
    )
    p2 = json.loads((ROOT / "docs/reviews/p2-core-v5-first-run/summary.json").read_bytes())
    checks["p2_formal_archive_passed"] = p2["status"] == "passed"
    checks["p2_closure_cited"] = all(
        "2026-10-04-p2-core-v5-first-run.md" in texts[path]
        for path in ("README.md", "TODO.md", "ROADMAP.md", "ARCHITECTURE.md")
    )
    gates = ProtocolGates.model_validate(
        json.loads((ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json").read_bytes())
    )
    checks["p3_formal_preflight_still_blocked"] = bool(gates.readiness(require_bindings=True))
    checks["p3_business_acceptance_kept_open"] = all(
        re.search(r"正式.*(?:尚未|未完成|仍开放|仍未|仍待)|正式业务验收", texts[path])
        for path in ("README.md", "TODO.md", "ROADMAP.md", "ARCHITECTURE.md")
    )
    modules = {
        "Lexical 通道": "lexical.py", "向量检索应用服务": "vector.py",
        "融合：": "rrf.py", "重排接入检索服务": "rerank_stage.py",
        "**表格行级检索独立通道**": "fanout.py", "`EvidenceBundle` 结构": "evaluation.py",
    }
    checks["implemented_retrieval_tasks_checked"] = all(
        f"- [x] {label}" in texts["ROADMAP.md"]
        and (ROOT / "backend/app/rag" / filename).is_file()
        for label, filename in modules.items()
    )
    checks["rag_listed_as_current_module"] = "├── rag/" in texts["ARCHITECTURE.md"]
    checks["history_index_labelled"] = "阶段（记录时）" in texts["docs/implementation/README.md"]
    checks["next_tasks_agree"] = all(
        "Task 2" in texts[path] and "Task 3" in texts[path]
        for path in ("TODO.md", "ROADMAP.md", "docs/evaluation/p3/README.md")
    )
    missing_links = []
    link_count = 0
    for path in (*docs, "docs/implementation/2026-10-09-f02-progress-docs.md"):
        current = ROOT / path
        for target in re.findall(r"\]\(([^)]+)\)", current.read_text(encoding="utf-8")):
            if target.startswith(("#", "http:", "https:", "mailto:", "app:", "codex:")):
                continue
            local = unquote(target.split("#", 1)[0].strip("<>"))
            if not local:
                continue
            link_count += 1
            if not (current.parent / local).exists():
                missing_links.append({"file": path, "target": target})
    checks["local_links_exist"] = not missing_links
    drift = [
        path for path, digest in baseline["protected"].items()
        if not (ROOT / path).is_file()
        or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest
    ]
    checks["code_history_and_previous_work_unchanged"] = not drift
    checks["head_unchanged"] = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip() == baseline["head"]
    result = {
        "status": "passed" if all(checks.values()) else "failed",
        "checks": checks, "passed": sum(checks.values()), "failed": sum(not v for v in checks.values()),
        "original_contradictions": contradictions(historical),
        "remaining_contradictions": contradictions(texts),
        "checked_local_links": link_count, "missing_links": missing_links,
        "protected_files": len(baseline["protected"]), "protected_drift": drift,
        "business_evaluation_rerun": False,
    }
    (EVIDENCE / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["status"] == "passed" else 1)
