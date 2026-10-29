"""复用已曝光SAP原件，冻结R01/R04真实源格；不代签开发标签。"""

import gzip
import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.ingest.normalize import parse_number
from scripts.p5_prepare_turnover_review import parsed_tables

PARENT = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence"
OUT = ROOT / "docs/review/2026-10-29-p5-sap-additional-equations-evidence"
NOTICE = (
    "Certain amounts that appear in this report may not add up "
    "because of differences due to rounding."
)
RULES = {
    "R01": ("Assets", "Liabilities", "Equity"),
    "R04": ("Revenue", "CostOfSales", "GrossProfit"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path = OUT / name
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("不能覆盖冻结研究证据")
    path.write_bytes(raw)


def source_cell(table, location, contexts, tags, source):
    row, col = location
    concept = table.cell_concepts[location]
    context_ref = table.cell_context_refs[location]
    context = contexts[context_ref]
    displayed = parse_number(table.grid[row][col])
    # SAP损益表将成本展示为负数，iXBRL金额语义为正成本。
    normalized = -displayed if concept == "CostOfSales" else displayed
    attrs = tags.get((context_ref, concept, normalized), [])
    if (
        normalized is None
        or normalized < 0
        or table.cell_currencies.get(location) != "EUR"
        or not re.search(r">0*1000184</xbrli:identifier>", context)
        or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", context, re.I)
        or not attrs
        or any(
            a.get("name") != "ifrs-full:" + concept
            or a.get("scale") != "6"
            or a.get("decimals") != "-6"
            or a.get("sign")
            for a in attrs
        )
    ):
        raise ValueError("源格合并范围、金额符号、币种或精度不合格")
    return {
        "source_key": source["key"],
        "source_sha256": source["sha256"],
        "table_ordinal": table.ordinal,
        "row": row,
        "col": col,
        "row_text": table.grid[row],
        "raw_text": table.raw_overrides.get(location, table.grid[row][col]),
        "concept": concept,
        "context_ref": context_ref,
        "context_sha256": sha(context.encode()),
        "period_end_start": list(table.cell_periods[location]),
        "currency": "EUR",
        "scale": 1000000,
        "decimals": -6,
        "displayed_value": str(displayed),
        "normalized_value": str(normalized),
        "normalization": "negative_expense_display_to_positive_cost"
        if concept == "CostOfSales"
        else "identity",
        "ixbrl_matching_occurrences": attrs,
        "table_sha256": sha(json.dumps(table.grid, ensure_ascii=False).encode()),
    }


def calculate(code, cells):
    if (
        len(cells) != 3
        or tuple(c["concept"] for c in cells) != RULES[code]
        or len({tuple(c["period_end_start"]) for c in cells}) != 1
        or len({(c["source_sha256"], c["currency"], c["scale"]) for c in cells}) != 1
    ):
        raise ValueError("拒绝跨版本、期间或口径拼接")
    a, b, c = [Decimal(cell["normalized_value"]) * cell["scale"] for cell in cells]
    residual = a - b - c
    tolerance = Decimal("0.000001") * max(abs(a), abs(b + c))
    return {
        "residual_eur": str(residual),
        "existing_relative_tolerance_eur": str(tolerance),
        "within_existing_tolerance": abs(residual) <= tolerance,
        "financial_error_judgment": None,
        "review_label": None,
    }


def main():
    OUT.mkdir(exist_ok=True)
    sources = json.loads((PARENT / "sources.json").read_bytes())
    cases = []
    for source in sources:
        raw = gzip.decompress((PARENT / (source["key"] + ".html.gz")).read_bytes())
        if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("完整原件身份变化")
        if NOTICE not in re.sub("<[^>]+>", "", raw.decode("utf-8")):
            raise ValueError("原件舍入说明丢失")
        tables, contexts, tags = parsed_tables(raw)
        for code, concepts in RULES.items():
            eligible = []
            for table in tables:
                if not set(concepts) <= set(table.cell_concepts.values()):
                    continue
                locations = {
                    loc: co
                    for loc, co in table.cell_concepts.items()
                    if co in concepts
                    and not re.search(
                        r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b",
                        contexts.get(table.cell_context_refs.get(loc), ""),
                        re.I,
                    )
                }
                if set(concepts) <= set(locations.values()):
                    eligible.append((table, locations))
            if len(eligible) != 1:
                raise ValueError("完整合并主表缺失或歧义")
            table, locations = eligible[0]
            periods = sorted({table.cell_periods[loc] for loc in locations})
            for period in periods:
                cells = []
                for concept in concepts:
                    locs = [
                        loc
                        for loc, co in locations.items()
                        if co == concept and table.cell_periods[loc] == period
                    ]
                    if len(locs) != 1:
                        raise ValueError("同概念期间源格缺失或歧义")
                    cells.append(source_cell(table, locs[0], contexts, tags, source))
                cases.append(
                    {
                        "case_id": f"candidate:{source['key']}:{code}:{period[0]}",
                        "rule": code,
                        "period_end_start": list(period),
                        "cells": cells,
                        "calculation": calculate(code, cells),
                        "rounding_notice": source["rounding_notice"],
                        "dependency_group": "entity:1000184:development-consumed",
                        "human_review": None,
                        "runtime_admitted": False,
                    }
                )
    save("cases.json", cases)
    summary = {
        "source_files_reused": len(sources),
        "source_cells": sum(len(c["cells"]) for c in cases),
        "views": len(cases),
        "within_tolerance": sum(c["calculation"]["within_existing_tolerance"] for c in cases),
        "outside_tolerance": sum(not c["calculation"]["within_existing_tolerance"] for c in cases),
        "distinct_rule_periods": len({(c["rule"], c["period_end_start"][0]) for c in cases}),
        "new_independent_issuers": 0,
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
    }
    save("summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
