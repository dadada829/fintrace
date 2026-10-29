"""真实权益源格重算：不将口径缺失、额外权益组成项变成新财务异常。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.facts.extractor import extract_facts
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_document
from scripts.p5_register_sap_subtotal_sources import save
from scripts.p5_screen_exposed_equation_sources import sources

BASE = ROOT / "docs/review/2026-10-29-p5-equity-scope-repair-evidence"


def source_value(table, concept, end):
    locs = [
        loc
        for loc, value in table.cell_concepts.items()
        if value == concept and table.cell_periods.get(loc) == (end, None)
    ]
    if len(locs) != 1:
        raise ValueError("源格概念与期间缺失或歧义")
    row, col = locs[0]
    value = parse_number(table.grid[row][col])
    if value is None:
        raise ValueError("源格值缺失，不补零")
    return {
        "concept": concept,
        "row": row,
        "col": col,
        "value": str(value),
        "scale": table.scale,
        "base_value": str(value * table.scale),
        "row_text": table.grid[row],
        "context_ref": table.cell_context_refs[row, col],
    }


def main():
    results = []
    for key, _, raw, document in sources():
        if key not in ("spwr-2022-amendment", "tsla-2024"):
            continue
        parsed = parse_document(raw, filename=key + ".html")
        table = next(
            t for t in parsed.tables if t.ordinal == (27 if key.startswith("spwr") else 22)
        )
        candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
        native = [c for c in candidates if c.source_table_ordinal == table.ordinal]
        ends = sorted({c.period_end.isoformat() for c in native if c.metric_code == "total_assets"})
        for end in ends:
            concepts = ["Assets", "Liabilities", "StockholdersEquity", "MinorityInterest"]
            concepts.append(
                "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
                if key.startswith("spwr")
                else "RedeemableNoncontrollingInterestEquityCarryingAmount"
            )
            cells = [source_value(table, concept, end) for concept in concepts]
            amounts = [parse_number(cell["value"]) * cell["scale"] for cell in cells]
            assets, liabilities, owner, minority, extra = amounts
            complete_residual = (
                assets - liabilities - extra
                if key.startswith("spwr")
                else assets - liabilities - owner - minority - extra
            )
            equity = [
                c
                for c in native
                if c.metric_code == "total_equity" and c.period_end.isoformat() == end
            ]
            if key.startswith("spwr"):
                if len(equity) != 1 or equity[0].value * equity[0].scale != extra:
                    raise ValueError("原生候选未选择原件明确合并权益总额")
                outcome = "native_equation_clear"
            else:
                if equity:
                    raise ValueError("没有披露集团权益总计时不得造值或用母公司权益替代")
                outcome = "unassessed_missing_group_equity"
            if complete_residual != 0:
                raise ValueError("原件完整组成算式仍存在差异，不能按口径问题排除")
            results.append(
                {
                    "source_id": key,
                    "source_sha256": document.file_sha256,
                    "period_end": end,
                    "table_ordinal": table.ordinal,
                    "source_cells": cells,
                    "complete_source_equation_residual": str(complete_residual),
                    "native_outcome": outcome,
                    "scope_gaps": [
                        {"row": g.row, "reason": g.reason}
                        for g in gaps
                        if g.table_ordinal == table.ordinal and "非控股权益" in g.reason
                    ],
                    "financial_error_label": None,
                    "new_gold": 0,
                }
            )
    if len(results) != 4:
        raise ValueError("四个原始差异视图不能遗漏")
    save(BASE / "four-view-source-check.json", results)
    print(json.dumps({"views": len(results), "all_complete_source_residuals_zero": True}))


if __name__ == "__main__":
    main()
