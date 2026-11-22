"""ADR-0069 三原件全分母来源资格；不把离线候选计作已写入事实。"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.facts.extractor import extract_facts
from app.facts.production import PRODUCER_VERSION, producer_digest
from app.ingest.parser import parse_html_filing


def main() -> None:
    plan = json.loads(
        (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
    )
    rows, totals = [], []
    for document in plan["documents"]:
        parsed = parse_html_filing((ROOT / document["path"]).read_bytes())
        candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
        notes = [c for c in candidates if c.source_authority == "note"]
        totals.append(
            {
                "document_id": document["document_id"],
                "tables": len(parsed.tables),
                "all_candidates": len(candidates),
                "note_candidates": len(notes),
                "extraction_gaps": len(gaps),
            }
        )
        for reference in document["references"]:
            matches = [
                c
                for c in notes
                if c.source_table_ordinal == reference["table_ordinal"]
                and c.source_cell == (reference["row"], reference["col"])
            ]
            if len(matches) != 1:
                raise ValueError("参考格未取得唯一附注候选")
            c = matches[0]
            if (
                c.metric_code,
                c.value,
                c.period_end.isoformat(),
                c.period_start.isoformat() if c.period_start else None,
                c.unit,
                c.scale,
                c.currency,
            ) != (
                reference["metric_code"],
                Decimal(reference["value"]),
                reference["period_end"],
                reference["period_start"],
                reference["unit"],
                reference["scale"],
                reference["currency"],
            ):
                raise ValueError("候选口径不符")
            rows.append(
                {
                    "document_id": document["document_id"],
                    "expected": reference,
                    "candidate": asdict(c),
                    "qualification": "passed",
                    "database_disposition": "not_executed",
                }
            )
    result = {
        "app_sha256": producer_digest(),
        "producer_version": PRODUCER_VERSION,
        "qualified_reference_cells": len(rows),
        "documents": totals,
        "database_calls": 0,
        "model_calls": 0,
        "rows": rows,
    }
    out = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c2-qualification.json"
    out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
