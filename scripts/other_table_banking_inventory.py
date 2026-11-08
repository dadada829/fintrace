"""B5 原件盘点；只读取行列和绑定，不调用事实资格或生成参考答案。"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.note_regions import balance_header
from app.facts.source_semantics import source_row_label
from app.ingest.parser import parse_html_filing


def fields(node):
    local = node["tag"].split(":")[-1]
    result = (
        [(local, node["text"])]
        if local
        in {"identifier", "instant", "startdate", "enddate", "explicitmember", "typedmember"}
        else []
    )
    for child in node.get("children", []):
        result.extend(fields(child))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--registration", default="registration.json")
    parser.add_argument("--output", default="source-inventory-v1.json")
    args = parser.parse_args()
    output = args.batch / args.output
    rows = []
    for source in json.loads((args.batch / args.registration).read_bytes())["independent_sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        parsed = parse_html_filing(raw)
        for table in parsed.tables:
            evidence = table.inline_source_evidence
            if table.statement_kind != "other" or evidence is None:
                continue
            for (row, col), bindings in evidence.cells.items():
                for binding in bindings:
                    attrs = dict(binding["attributes"])
                    concept = attrs.get("name", "").split(":")[-1]
                    if not re.search(r"Loan|Deposit|FinancingReceivable", concept, re.I):
                        continue
                    rows.append(
                        {
                            "source": source["path"],
                            "table_ordinal": table.ordinal,
                            "row": row,
                            "col": col,
                            "concept": concept,
                            "label": source_row_label(table, row),
                            "raw_text": table.grid[row][col],
                            "title": table.title,
                            "authority": table.source_authority,
                            "column_header": balance_header(table, col, row=row),
                            "headers": table.grid[: table.header_rows],
                            "attributes": binding["attributes"],
                            "binding_text": binding["text"],
                            "context": [
                                f
                                for n in evidence.contexts.get(attrs.get("contextref", ""), [])
                                for f in fields(n)
                            ],
                            "unit": table.unit,
                            "currency": table.currency,
                            "scale": table.scale,
                        }
                    )
    with output.open("x", encoding="utf-8") as handle:
        json.dump(
            {"role": "Original inventory; no qualification or expected answers", "rows": rows},
            handle,
            ensure_ascii=False,
            indent=2,
        )
        handle.write("\n")
    print(json.dumps({"source_cells": len(rows)}))


if __name__ == "__main__":
    main()
