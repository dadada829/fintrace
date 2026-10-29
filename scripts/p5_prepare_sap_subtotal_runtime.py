"""核对已签收SAP小计源格与当前生产解析定位；不写事实或伪造Doc ID。"""

import gzip
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_document

SOURCE = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-subtotal-review-evidence"


def main():
    decision = json.loads((BASE / "user-decision.json").read_bytes())
    for name, key in (("review-cards.md", "review_card_sha256"), ("cases.json", "cases_sha256")):
        if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != decision[key]:
            raise ValueError("已签收内容变化")
    cases = json.loads((SOURCE / "cases.json").read_bytes())
    sources = json.loads((SOURCE / "sources.json").read_bytes())
    records = []
    for source in sources:
        raw = gzip.decompress((SOURCE / (source["key"] + ".html.gz")).read_bytes())
        if hashlib.sha256(raw).hexdigest() != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("原件身份不符")
        parsed = parse_document(raw, filename=source["key"] + ".html")
        tables = {t.ordinal: t for t in parsed.tables}
        bindings = []
        for case in cases:
            if case["source_key"] != source["key"]:
                continue
            for cell in case["cells_total_current_noncurrent"]:
                table = tables.get(cell["table_ordinal"])
                actual = None
                if (
                    table is not None
                    and cell["row"] < len(table.grid)
                    and cell["col"] < len(table.grid[cell["row"]])
                ):
                    actual = table.grid[cell["row"]][cell["col"]]
                matched = actual is not None and parse_number(actual) == Decimal(cell["value"])
                bindings.append(
                    {
                        "case_id": case["case_id"],
                        "table_ordinal": cell["table_ordinal"],
                        "row": cell["row"],
                        "col": cell["col"],
                        "expected": cell["value"],
                        "actual": actual,
                        "same_coordinate_value": matched,
                    }
                )
        records.append(
            {
                "source_key": source["key"],
                "source_sha256": source["sha256"],
                "parsed_blocks": len(parsed.blocks),
                "parsed_tables": len(parsed.tables),
                "bindings": bindings,
            }
        )
    count = sum(b["same_coordinate_value"] for r in records for b in r["bindings"])
    result = {
        "sources": records,
        "expected_cell_uses": 24,
        "matched_cell_uses": count,
        "unmatched_cell_uses": 24 - count,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
    }
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    path = BASE / "runtime-preparation.json"
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("不得覆盖冻结解析核对")
    path.write_bytes(raw)
    print(json.dumps({k: v for k, v in result.items() if k != "sources"}))


if __name__ == "__main__":
    main()
