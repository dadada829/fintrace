"""逐格核对已签收SAP三规则的原生抽取资格；缺项不手工造事实。"""

import gzip
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from scripts.p5_prepare_sap_additional_equations import PARENT, sha

PACKETS = (
    ROOT / "docs/review/2026-10-29-p5-sap-additional-equations-evidence",
    ROOT / "docs/review/2026-10-29-p5-sap-cash-equations-evidence",
)
OUT = ROOT / "docs/review/2026-10-29-p5-sap-signed-fact-readiness-evidence"


def reviewed_cases():
    decision_raw = (PACKETS[1] / "user-decision.json").read_bytes()
    decision = json.loads(decision_raw)
    if decision["exact_answer"] != "签收本轮16视图及现金完整组成项，仅开发":
        raise ValueError("签收范围变化")
    cases = []
    for path, packet in zip(PACKETS, decision["reviewed_packets"], strict=True):
        if (
            sha((path / "review.md").read_bytes()) != packet["review_card_sha256"]
            or sha((path / "cases.json").read_bytes()) != packet["cases_sha256"]
        ):
            raise ValueError("独立签收的卡片或源格清单变化")
        cases.extend(json.loads((path / "cases.json").read_bytes()))
    if {c["case_id"] for c in cases} != {c["case_id"] for c in decision["labels"]}:
        raise ValueError("签收标签范围不完整")
    return cases, decision, sha(decision_raw)


def main():
    cases, _, receipt = reviewed_cases()
    results = []
    for source in json.loads((PARENT / "sources.json").read_bytes()):
        key = source["key"]
        raw = gzip.decompress((PARENT / (key + ".html.gz")).read_bytes())
        if sha(raw) != source["sha256"]:
            raise ValueError("来源字节变化")
        parsed = parse_document(raw, filename=key + ".html")
        candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
        for case in cases:
            if case["cells"][0]["source_key"] != key:
                continue
            found = []
            for cell in case["cells"]:
                matched = [
                    c
                    for c in candidates
                    if (c.source_table_ordinal, c.source_cell)
                    == (cell["table_ordinal"], (cell["row"], cell["col"]))
                ]
                table = next(t for t in parsed.tables if t.ordinal == cell["table_ordinal"])
                found.append(
                    {
                        "role": cell.get("role", cell["concept"]),
                        "table_ordinal": table.ordinal,
                        "row": cell["row"],
                        "col": cell["col"],
                        "table_statement_kind": table.statement_kind.value,
                        "table_context_error": table.context_error,
                        "candidates": [asdict(c) for c in matched],
                        "gaps": [
                            asdict(g)
                            for g in gaps
                            if g.table_ordinal == table.ordinal
                            and (g.row is None or g.row == cell["row"])
                        ],
                    }
                )
            results.append(
                {
                    "case_id": case["case_id"],
                    "source_sha256": source["sha256"],
                    "all_cells_have_unique_native_candidate": all(
                        len(row["candidates"]) == 1 for row in found
                    ),
                    "cells": found,
                }
            )
    output = {
        "decision_sha256": receipt,
        "views": len(results),
        "views_with_native_candidates": sum(
            r["all_cells_have_unique_native_candidate"] for r in results
        ),
        "source_cells": sum(len(r["cells"]) for r in results),
        "cells_with_native_candidates": sum(
            len(c["candidates"]) == 1 for r in results for c in r["cells"]
        ),
        "cases": results,
        "model_calls": 0,
        "database_writes": 0,
        "new_gold": 0,
    }
    OUT.mkdir(exist_ok=True)
    target = OUT / "result.json"
    raw = (json.dumps(output, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    if target.exists() and target.read_bytes() != raw:
        raise ValueError("不能覆盖原生抽取现场")
    target.write_bytes(raw)
    print(json.dumps({k: v for k, v in output.items() if k != "cases"}))


if __name__ == "__main__":
    main()
