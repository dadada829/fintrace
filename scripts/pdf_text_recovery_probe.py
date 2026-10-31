"""登记 PDF 正文修复的源码身份、真实原页和表/正文/事实基线，不调用外部模型。"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.chunking.tables import chunk_table
from app.chunking.text import text_chunks
from app.facts.extractor import extract_facts
from app.facts.production import producer_digest
from app.ingest.parser import parse_pdf


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(root: Path, *args: str) -> str:
    executable = shutil.which("git")
    if executable is None:
        raise RuntimeError("未找到 git")
    return subprocess.check_output([executable, "-C", str(root), *args], text=True).strip()


def capture(source_root: Path, *, full_rubrik: bool = False) -> dict:
    sources = []
    fixture = source_root / "backend/tests/fixtures/p3/complete-source-v1"
    for path in sorted(fixture.glob("*.pdf")):
        meta = json.loads(path.with_suffix(".json").read_bytes())
        if digest(path) != meta["fixture_sha256"]:
            raise ValueError(f"原页摘要不符：{path}")
        sources.append((path, None, "已曝光开发原页"))
    answer = json.loads(
        (
            source_root / "docs/review/2026-10-29-context-real-question-evidence/answer.json"
        ).read_bytes()
    )["body"]["data"]
    pages = {
        loc["page_no"]
        for citation in answer["citations"]
        for loc in citation["locators"]
        if loc.get("page_no") is not None
    }
    plan = json.loads(
        (
            source_root / "docs/review/2026-10-29-context-real-question-evidence/plan.json"
        ).read_bytes()
    )
    rubrik = source_root / plan["source"]["source_path"]
    if digest(rubrik) != plan["source"]["source_sha256"]:
        raise ValueError("Rubrik 原件摘要不符")
    sources.append(
        (rubrik, None if full_rubrik else pages, "已曝光实际问答开发回归；目标页码来自旧引用")
    )
    sources.append(
        (
            source_root / "backend/var/samples/a-share/000001-annual.pdf",
            {126, 127, 128},
            "已曝光平安银行真实跨页主表回归",
        )
    )
    documents = []
    for path, selected, purpose in sources:
        parsed = parse_pdf(path.read_bytes(), page_numbers=selected)
        facts, gaps = extract_facts(parsed.tables, parsed.blocks)
        documents.append(
            {
                "path": path.relative_to(source_root).as_posix(),
                "sha256": digest(path),
                "purpose": purpose,
                "selected_pages": sorted(selected) if selected else None,
                "tables": [asdict(t) for t in parsed.tables],
                "blocks": [asdict(b) for b in parsed.blocks],
                "text_chunks": [asdict(c) for c in text_chunks(parsed.blocks)],
                "table_chunks": [asdict(c) for t in parsed.tables for c in chunk_table(t)],
                "facts": [asdict(f) for f in facts],
                "gaps": [asdict(g) for g in gaps],
                "warnings": parsed.warnings,
            }
        )
    code = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for folder in ("backend/app/ingest", "backend/app/chunking", "backend/app/facts")
        for p in sorted((ROOT / folder).glob("*.py"))
    }
    return {
        "head": git(ROOT, "rev-parse", "HEAD"),
        "branch": git(ROOT, "branch", "--show-current"),
        "source_root_head": git(source_root, "rev-parse", "HEAD"),
        "source_root_status": git(source_root, "status", "--short"),
        "worktrees": git(source_root, "worktree", "list", "--porcelain"),
        "p5_ingest_contract_diff": git(
            source_root,
            "diff",
            "e760049",
            "--stat",
            "--",
            "backend/app/ingest",
            "backend/app/chunking",
            "backend/app/facts",
        ),
        "processing_code": code,
        "candidate_app_sha256": producer_digest(),
        "rubrik_actual_question_pages": sorted(pages),
        "rubrik_old_citations": answer["citations"],
        "runtime": {
            "python": sys.version,
            "pymupdf": __import__("pymupdf").VersionBind,
            "uv_lock_sha256": digest(ROOT / "backend/uv.lock"),
        },
        "processing_sha256": hashlib.sha256(json.dumps(code, sort_keys=True).encode()).hexdigest(),
        "identity_limit": "源码摘要为离线候选身份；旧库 parser_version=0.1.0 不追认为此身份",
        "database": "尚未创建隔离数据库；未修改旧库/向量/封存；无模型调用",
        "documents": documents,
    }


def json_safe(value):
    # TableData 的稀疏坐标以 tuple 为键，证据保留字符串形式而不改产品模型。
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--full-rubrik", action="store_true")
    args = parser.parse_args()
    result = json_safe(capture(args.source_root, full_rubrik=args.full_rubrik))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "processing_sha256": result["processing_sha256"],
                "documents": [
                    {
                        "path": d["path"],
                        "pages": d["selected_pages"],
                        "tables": len(d["tables"]),
                        "text_chunks": len(d["text_chunks"]),
                        "facts": len(d["facts"]),
                    }
                    for d in result["documents"]
                ],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
