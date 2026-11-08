"""手续费原件盘点；保留所有费用绑定，不按当前命中生成参考答案。"""

import argparse
import gzip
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


def fields(node):
    local = node["tag"].split(":")[-1]
    result = (
        [(local, node["text"])]
        if local
        in {
            "identifier",
            "instant",
            "startdate",
            "enddate",
            "explicitmember",
            "typedmember",
            "measure",
        }
        else []
    )
    for child in node.get("children", []):
        result.extend(fields(child))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    args = parser.parse_args()
    output = args.batch / "source-inventory-v1.json.gz"
    if output.exists():
        raise ValueError("原始盘点不得覆盖")
    rows = []
    for source in json.loads((args.batch / "registration.json").read_bytes())[
        "independent_sources"
    ]:
        raw = (ROOT / source["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        parsed = parse_html_filing(raw)
        tables = []
        for table in parsed.tables:
            evidence = table.inline_source_evidence
            if evidence is None:
                continue
            for (row, col), bindings in evidence.cells.items():
                for binding in bindings:
                    attrs = dict(binding["attributes"])
                    prefix, _, concept = attrs.get("name", "").partition(":")
                    if not re.search("Fee|Commission", concept, re.IGNORECASE):
                        continue
                    index = next(
                        (
                            i
                            for i, b in enumerate(parsed.blocks)
                            if b.source_table_ordinal == table.ordinal
                        ),
                        0,
                    )
                    preceding = [
                        b.text
                        for b in parsed.blocks[:index]
                        if b.block_type.value != "table" and b.text
                    ]
                    rows.append(
                        {
                            "source": source["path"],
                            "table_ordinal": table.ordinal,
                            "row": row,
                            "col": col,
                            "concept": concept,
                            "namespace": binding["namespaces"].get(prefix),
                            "label": source_row_label(table, row),
                            "raw_text": table.raw_text_at(row, col),
                            "bound_text": binding["text"],
                            "attributes": binding["attributes"],
                            "hidden": binding.get("hidden", False),
                            "bindings_at_cell": len(bindings),
                            "context": [
                                field
                                for node in evidence.contexts.get(attrs.get("contextref"), [])
                                for field in fields(node)
                            ],
                            "unit_resources": [
                                field
                                for node in evidence.units.get(attrs.get("unitref"), [])
                                for field in fields(node)
                            ],
                            "unit": table.unit,
                            "scale": table.scale,
                            "currency": table.currency,
                            "kind": table.statement_kind.value,
                            "authority": table.source_authority,
                            "header": header_path_levels(table).get(col, []),
                            "preceding": preceding[-8:],
                        }
                    )
                    tables.append(table.ordinal)
        print(
            json.dumps(
                {
                    "source": source["ticker"],
                    "inventoried_bindings": sum(r["source"] == source["path"] for r in rows),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    payload = json.dumps(
        {
            "role": "Original binding inventory only; no qualification or expected answers",
            "rows": rows,
        },
        ensure_ascii=False,
        indent=2,
    ).encode()
    with output.open("xb") as handle:
        handle.write(gzip.compress(payload, mtime=0))


if __name__ == "__main__":
    main()
