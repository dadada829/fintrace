"""只按预登记样本和独立冻结预期测量；不修改规则或选择替代样本。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.facts.extractor import extract_facts
from app.facts.note_semantics import qualify_note
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing


def main() -> None:
    output = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/wf2"
    expected_bytes = (output / "expected.json").read_bytes()
    expected = json.loads(expected_bytes)
    registration = json.loads((output / "registration.json").read_bytes())
    raw = (ROOT / registration["source"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected["source_sha256"]:
        raise ValueError("泛化原件摘要漂移")
    if (output / "result.json").exists():
        raise ValueError("测量已完成；原结果不得覆盖")
    parsed = parse_html_filing(raw)
    tables = {t.ordinal: t for t in parsed.tables}
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    notes = [c for c in candidates if c.source_authority == "note"]
    rows = []
    for ref in expected["references"]:
        table = tables[ref["table_ordinal"]]
        value, reason = qualify_note(table, ref["row"], ref["col"])
        rows.append({"reference": ref, "qualified": value is not None, "reason": reason})
    for negative in expected["negative_tables"]:
        if any(c.source_table_ordinal == negative["ordinal"] for c in notes):
            raise ValueError("范围外税率调节表被放行")
    qualified = sum(r["qualified"] for r in rows)
    result = {
        "app_sha256": producer_digest(),
        "expected_sha256": hashlib.sha256(expected_bytes).hexdigest(),
        "sample_count": 1,
        "expected_reference_cells": len(rows),
        "qualified": qualified,
        "missing": len(rows) - qualified,
        "note_candidates": len(notes),
        "rows": rows,
        "negative_table_rejected": True,
        "inventory_coverage": False,
        "conclusion": "泛化未通过，实际补缺价值未证明"
        if qualified != len(rows)
        else "来源资格通过，实际写入另验",
        "database_calls": 0,
        "model_calls": 0,
        "formal_unseen": False,
    }
    (output / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
