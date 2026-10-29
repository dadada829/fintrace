"""按完整现金流主表冻结SAP六项现金勾稽，不签收组成项或风险标签。"""

import gzip
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.ingest.normalize import parse_number
from scripts.p5_prepare_sap_additional_equations import PARENT, sha
from scripts.p5_prepare_turnover_review import parsed_tables

OUT = ROOT / "docs/review/2026-10-29-p5-sap-cash-equations-evidence"
FLOWS = {
    "operating": "CashFlowsFromUsedInOperatingActivities",
    "investing": "CashFlowsFromUsedInInvestingActivities",
    "financing": "CashFlowsFromUsedInFinancingActivities",
    "fx": "EffectOfExchangeRateChangesOnCashAndCashEquivalents",
}
ROLES = ("closing", "opening", *FLOWS)


def save(name, value):
    encoded = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path = OUT / name
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError("不能覆盖现金勾稽准备证据")
    path.write_bytes(encoded)


def cash_cell(table, loc, contexts, tags, source, role):
    concept = table.cell_concepts[loc]
    context_ref = table.cell_context_refs[loc]
    context = contexts[context_ref]
    value = parse_number(table.grid[loc[0]][loc[1]])
    if value is None:
        raise ValueError("现金源格金额缺失，不补零")
    attrs = tags.get((context_ref, concept, abs(value)), [])
    if (
        table.cell_currencies.get(loc) != "EUR"
        or not re.search(r">0*1000184</xbrli:identifier>", context)
        or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", context, re.I)
        or not attrs
        or any(
            a.get("name") != "ifrs-full:" + concept
            or a.get("scale") != "6"
            or a.get("decimals") != "-6"
            or (a.get("sign") == "-") != (value < 0)
            for a in attrs
        )
    ):
        raise ValueError("现金源格合并范围、符号或精度不合格")
    return {
        "role": role,
        "source_key": source["key"],
        "source_sha256": source["sha256"],
        "table_ordinal": table.ordinal,
        "row": loc[0],
        "col": loc[1],
        "row_text": table.grid[loc[0]],
        "raw_text": table.raw_overrides.get(loc, table.grid[loc[0]][loc[1]]),
        "concept": concept,
        "context_ref": context_ref,
        "context_sha256": sha(context.encode()),
        "period_end_start": list(table.cell_periods[loc]),
        "currency": "EUR",
        "scale": 1000000,
        "value": str(value),
        "ixbrl_matching_occurrences": attrs,
    }


def calculate(cells, period):
    if tuple(c["role"] for c in cells) != ROLES:
        raise ValueError("现金完整组成项缺失、重复或顺序不符")
    if len({(c["source_sha256"], c["currency"], c["scale"]) for c in cells}) != 1:
        raise ValueError("拒绝跨原件或口径拼接")
    end, start = period
    opening_end = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    for cell in cells:
        expected = (
            [end, None]
            if cell["role"] == "closing"
            else [opening_end, None]
            if cell["role"] == "opening"
            else [end, start]
        )
        if cell["period_end_start"] != expected:
            raise ValueError("期初、期末或流量期间不一致")
    values = [Decimal(c["value"]) * c["scale"] for c in cells]
    residual = values[0] - sum(values[1:])
    tolerance = Decimal("0.000001") * max(abs(values[0]), abs(sum(values[1:])))
    return {
        "residual_eur": str(residual),
        "existing_relative_tolerance_eur": str(tolerance),
        "within_existing_tolerance": abs(residual) <= tolerance,
        "review_label": None,
        "composition_receipt": None,
    }


def main():
    OUT.mkdir(exist_ok=True)
    sources = json.loads((PARENT / "sources.json").read_bytes())
    cases, full_tables = [], []
    for source in sources:
        raw = gzip.decompress((PARENT / (source["key"] + ".html.gz")).read_bytes())
        if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("现金来源原件身份变化")
        tables, contexts, tags = parsed_tables(raw)
        matches = [t for t in tables if set(FLOWS.values()) <= set(t.cell_concepts.values())]
        if len(matches) != 1:
            raise ValueError("完整现金流主表缺失或歧义")
        table = matches[0]
        full_tables.append(
            {"source_key": source["key"], "ordinal": table.ordinal, "grid": table.grid}
        )
        columns = sorted(
            {loc[1] for loc, c in table.cell_concepts.items() if c == FLOWS["operating"]}
        )
        for col in columns:
            cells, period = [], None
            for role in ROLES:
                if role in ("opening", "closing"):
                    phrase = "at the beginning" if role == "opening" else "at the end"
                    locs = [
                        loc
                        for loc, c in table.cell_concepts.items()
                        if loc[1] == col
                        and c == "CashAndCashEquivalents"
                        and phrase in table.grid[loc[0]][0]
                    ]
                else:
                    locs = [
                        loc
                        for loc, c in table.cell_concepts.items()
                        if loc[1] == col and c == FLOWS[role]
                    ]
                if len(locs) != 1:
                    raise ValueError("现金组成项缺失或歧义")
                cell = cash_cell(table, locs[0], contexts, tags, source, role)
                cells.append(cell)
                if role == "operating":
                    period = cell["period_end_start"]
            cases.append(
                {
                    "case_id": f"candidate:{source['key']}:R05:{period[0]}",
                    "period_end_start": period,
                    "cells": cells,
                    "calculation": calculate(cells, period),
                    "rounding_notice": source["rounding_notice"],
                    "composition_human_review": None,
                    "runtime_admitted": False,
                    "dependency_group": "entity:1000184:development-consumed",
                }
            )
    save("cases.json", cases)
    save("full-cash-tables.json", full_tables)
    summary = {
        "source_files_reused": len(sources),
        "source_cells": sum(len(c["cells"]) for c in cases),
        "views": len(cases),
        "within_tolerance": sum(c["calculation"]["within_existing_tolerance"] for c in cases),
        "outside_tolerance": sum(not c["calculation"]["within_existing_tolerance"] for c in cases),
        "distinct_rule_periods": len({c["period_end_start"][0] for c in cases}),
        "new_independent_issuers": 0,
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
    }
    save("summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
