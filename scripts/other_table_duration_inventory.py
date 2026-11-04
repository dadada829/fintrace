"""B3：盘点已登记财报的年度费用/收益源格，不运行资格门或生成参考答案。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.source_semantics import source_row_label
from app.ingest.header import header_path_levels
from app.ingest.parser import parse_html_filing

TOPIC = re.compile(
    r"ResearchAndDevelopment|SellingAndMarketing|GeneralAndAdministrative|"
    r"Interest(?:Income|Expense)|InvestmentIncome|Depreciation|Amortization"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("保留原始盘点；请使用新输出路径")
    registration_bytes = args.registration.read_bytes()
    registration = json.loads(registration_bytes)
    tables = []
    for source in registration["independent_sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("登记原件摘要漂移")
        parsed = parse_html_filing(raw)
        for table in parsed.tables:
            evidence = table.inline_source_evidence
            if table.statement_kind.value != "other" or evidence is None:
                continue
            cells = []
            for (row, col), bindings in evidence.cells.items():
                concepts = [dict(b["attributes"]).get("name", "") for b in bindings]
                if any(TOPIC.search(concept) for concept in concepts):
                    cells.append(
                        {
                            "row": row,
                            "col": col,
                            "label": source_row_label(table, row),
                            "text": table.grid[row][col],
                            "bindings": bindings,
                        }
                    )
            if cells:
                tables.append(
                    {
                        "source": source["path"],
                        "table_ordinal": table.ordinal,
                        "title": table.title,
                        "header_rows": table.header_rows,
                        "headers": header_path_levels(table),
                        "grid": table.grid,
                        "unit": table.unit,
                        "scale": table.scale,
                        "currency": table.currency,
                        "cells": cells,
                        "contexts": evidence.contexts,
                        "units": evidence.units,
                    }
                )
    result = {
        "registration_sha256": hashlib.sha256(registration_bytes).hexdigest(),
        "purpose": "raw financial source inventory; not qualification or reference answers",
        "tables": tables,
        "database_calls": 0,
        "model_calls": 0,
    }
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"tables": len(tables), "cells": sum(len(t["cells"]) for t in tables)}))


if __name__ == "__main__":
    main()
