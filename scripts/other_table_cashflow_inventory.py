"""B4 已登记来源盘点：仅输出原格和原始 context，不调用资格门或生成答案。"""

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


def context_fields(node):
    selected = {"identifier", "startdate", "enddate", "instant", "explicitmember", "typedmember"}
    tag = node["tag"].split(":")[-1]
    result = [(tag, node["text"])] if tag in selected else []
    for child in node.get("children", []):
        result.extend(context_fields(child))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--output", default="source-inventory-v1.json")
    args = parser.parse_args()
    output = args.batch / args.output
    if output.exists():
        raise ValueError("保留原盘点；请使用新的输出名")
    rows = []
    registration = json.loads((args.batch / "registration.json").read_bytes())
    for source in registration["independent_sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("原件摘要漂移")
        parsed = parse_html_filing(raw)
        for table in parsed.tables:
            evidence = table.inline_source_evidence
            if table.statement_kind.value != "other" or evidence is None:
                continue
            headers = header_path_levels(table)
            for (row, col), bindings in evidence.cells.items():
                for binding in bindings:
                    attrs = dict(binding["attributes"])
                    name = attrs.get("name", "").split(":")[-1]
                    if not re.search(
                        r"Dividend|Repurchas|PaymentsToAcquireProperty|CapitalExpend|"
                        r"AdditionToLongLived",
                        name,
                        re.I,
                    ):
                        continue
                    contexts = evidence.contexts.get(attrs.get("contextref", ""), [])
                    rows.append(
                        {
                            "source": source["path"],
                            "source_authority": table.source_authority,
                            "table_ordinal": table.ordinal,
                            "row": row,
                            "col": col,
                            "concept": name,
                            "label": source_row_label(table, row),
                            "raw_text": table.grid[row][col],
                            "title": table.title,
                            "headers": table.grid[: table.header_rows],
                            "column_header": headers.get(col, []),
                            "attributes": binding["attributes"],
                            "binding_text": binding["text"],
                            "context": [
                                field for node in contexts for field in context_fields(node)
                            ],
                            "currency": table.currency,
                            "unit": table.unit,
                            "scale": table.scale,
                        }
                    )
    output.write_text(
        json.dumps(
            {
                "role": "Original source inventory; not qualification output or expected answers",
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"original_source_cells": len(rows)}))


if __name__ == "__main__":
    main()
