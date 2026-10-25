"""B1.0 只读准备：绑定所审阅的冻结记录、代码位置及既有公开页，不修改候选。"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import BASE, ROOT, encoded, sha, write_new


def main():
    reviewed = [
        ROOT / "docs/implementation/2026-10-23-p2-p5-completion-plan.md",
        ROOT / "docs/adr/0059-p3-pdf-table-demotion-before-corpus-rebuild.md",
        ROOT / "docs/implementation/2026-10-20-p3-hybrid-chain-followup.md",
        ROOT / "docs/implementation/2026-10-20-p3-hybrid-next-step.md",
    ]
    memory = Path(
        "C:/Users/wyh30/.zcode/cli/memories/projects/fintrace-ccc2fdc89ec0ee71/"
        "memory/p3-note-table-demotion-plan.md"
    )
    documents = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in reviewed}
    plan = reviewed[0].read_text(encoding="utf-8")
    adr = reviewed[1].read_text(encoding="utf-8")
    if "B1.0 窗口核对" not in plan or "目前只登记前置任务" not in adr:
        raise ValueError("当前窗口记录已变化，应重新人工核对，不自动推断解冻")
    fixtures = []
    for stem in (
        "ashare-000333-2024-page58",
        "ashare-002594-2024-page28",
        "ashare-600519-2024-page7",
    ):
        path = ROOT / "backend/tests/fixtures/p3/complete-source-v1" / (stem + ".pdf")
        meta = json.loads(path.with_suffix(".json").read_bytes())
        raw = path.read_bytes()
        if sha(raw) != meta["fixture_sha256"]:
            raise ValueError("既有公开页与登记摘要不符")
        fixtures.append(
            {"path": path.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": sha(raw)}
        )
    code = ROOT / "backend/app/ingest/pdf_tables.py"
    text = code.read_text(encoding="utf-8")
    function = next(
        n
        for n in ast.walk(ast.parse(text))
        if isinstance(n, ast.FunctionDef) and n.name == "extract_pages"
    )
    value = {
        "status": "b1_0_preparation_only_pending_explicit_freeze_release",
        "reviewed_documents_sha256": documents,
        "reviewed_memory": {"path": str(memory), "sha256": sha(memory.read_bytes())},
        "freeze_release_evidence_in_reviewed_documents": None,
        "implementation_started": False,
        "corpus_rebuilt": False,
        "model_send_attempts": 0,
        "insertion_point": {
            "file": code.relative_to(ROOT).as_posix(),
            "sha256": sha(code.read_bytes()),
            "function": "extract_pages",
            "line": function.lineno,
        },
        "registered_public_pages": fixtures,
        "required_compatibility": [
            "先核对明确解除冻结记录及新候选/重建范围",
            "非矩形及 numeric_ratio<0.15；恰为0.15不因密度降级",
            "表及bbox同步处理；缺失/重叠bbox、顺序、重复和ordinal",
            "三份公开原页目标文字完整进入TEXT片",
            "续表合并后重算质量，须验证提前过滤不损失事实与源格",
            "代码验收与语料重建/校准验收分别关闭",
        ],
        "tests_executed_for_b1": 0,
    }
    write_new(BASE / "b1-readiness.json", encoded(value))
    sys.stdout.write(
        encoded(
            {"b1": "preparation_only", "public_pages_verified": 3, "code_changed": False}
        ).decode()
    )


if __name__ == "__main__":
    main()
