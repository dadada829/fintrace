"""重放真实原页快照及四份完整原件的输入资格证据，不写运行事实。"""

from __future__ import annotations

import argparse
import json
import runpy
import socket
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-25-p5-r10-comparability-evidence"
probe = runpy.run_path(str(BASE / "probe_native.py"))
encoded, sha = probe["encoded"], probe["sha"]


def build():
    initial = probe["bindings"]()
    sources = json.loads((BASE / "sources.json").read_bytes())
    if sources != json.loads((PRIOR / "sources.json").read_bytes()):
        raise ValueError("固定原件清单变化")
    fixture_path = ROOT / "backend/tests/fixtures/p2/pdf-text-alignment.json"
    captured = runpy.run_path(str(BASE / "capture.py"))["capture"]()
    if encoded(captured) != fixture_path.read_bytes():
        raise ValueError("回归快照与完整原件原页不一致")
    expected = json.loads((PRIOR / "financial-source-cells.json").read_bytes())
    records = []
    for source in sources:
        ticker = source["ticker"]
        result = json.loads((BASE / f"native-{ticker.lower()}.json").read_bytes())
        if (
            result["implementation_sha256"] != initial
            or result["source_sha256"] != source["sha256"]
        ):
            raise ValueError("完整原件测量的代码或原件绑定漂移")
        if result["production_input"] or result["database_writes"] or result["model_send_attempts"]:
            raise ValueError("离线证据不能混入实际写入或发送")
        financial = next(c for c in expected if c["ticker"] == ticker)
        tables = {t["ordinal"]: t for t in result["statement_page_tables"]}
        if any(t["pages"] != [source["statement_page"]] for t in tables.values()):
            raise ValueError("已验证的独立主表不能混入相邻报表页")
        all_primary = [
            c
            for c in result["candidates"]
            if c["source_authority"] == "statement"
            and c["source_table_ordinal"] in tables
            and not c["missing"]
        ]
        for candidate in all_primary:
            year = int(candidate["period_end"][:4])
            if (
                year not in (2026, 2025, 2024)
                or candidate["period_end"] != f"{year}-01-31"
                or candidate["period_start"] != f"{year - 1}-02-01"
                or candidate["scale"] != source["statement_scale"]
                or candidate["currency"] != "USD"
                or candidate["scope"] != "consolidated"
                or candidate["period_precision"] != "exact"
                or Decimal(candidate["value"])
                != Decimal(
                    financial["metrics"][candidate["metric_code"]]["annual_columns"][2026 - year]
                )
            ):
                raise ValueError("年度归属、倍率或源表金额不一致")
        annual_slots = {(c["metric_code"], c["period_end"]) for c in all_primary}
        if len(annual_slots) != 9:
            raise ValueError("三年度主表唯一输入未齐全")
        current = [
            c
            for c in result["candidates"]
            if (c["period_start"], c["period_end"]) == probe["PERIOD"]
            and c["source_authority"] == "statement"
            and c["source_table_ordinal"] in tables
            and not c["missing"]
        ]
        for candidate in current:
            if (
                candidate["scale"] != source["statement_scale"]
                or candidate["currency"] != "USD"
                or candidate["scope"] != "consolidated"
                or candidate["period_precision"] != "exact"
                or Decimal(candidate["value"])
                != Decimal(financial["metrics"][candidate["metric_code"]]["current_value"])
            ):
                raise ValueError("候选金额、倍率、币种或主表口径不一致")
            row, col = candidate["source_cell"]
            table = tables[candidate["source_table_ordinal"]]
            if candidate["raw_source_cell"] != table["grid"][row][col]:
                raise ValueError("候选没有绑定同一表视图的源格")
        identities = {(c["metric_code"], c["value"], c["scale"]) for c in current}
        if len(identities) != 3 or {k[0] for k in identities} != probe["METRICS"]:
            raise ValueError("三指标唯一输入未齐全")
        values = {c["metric_code"]: Decimal(c["value"]) for c in current}
        residual = values["total_revenue"] - values["cost_of_revenue"] - values["gross_profit"]
        if residual:
            raise ValueError("毛利算式残差非零")
        # 新增视图不取代旧视图，且必须把实际参数传递到质量 JSON。
        fallbacks = [t for t in tables.values() if t["quality"].get("extraction_parameters")]
        if ticker != "RBRK" and not fallbacks:
            raise ValueError("新对齐视图没有留下参数记录")
        baseline = None
        if ticker != "RBRK":
            old = json.loads((PRIOR / f"native-{ticker.lower()}.json").read_bytes())
            baseline = sum(old["complete_primary_candidates"].values())
        records.append(
            {
                "ticker": ticker,
                "source_sha256": source["sha256"],
                "baseline_complete_current_primary_candidates": baseline,
                "full_document_tables": result["tables"],
                "parser_warnings": result["parser_warnings"],
                "current_primary_candidates": len(current),
                "unique_current_primary_inputs": len(identities),
                "same_value_duplicate_candidates": len(current) - len(identities),
                "all_years_unique_primary_inputs": len(annual_slots),
                "gross_profit_residual": str(residual),
                "current_candidates": current,
                "statement_view_parameters": [
                    t["quality"]["extraction_parameters"] for t in fallbacks
                ],
            }
        )
    if probe["bindings"]() != initial:
        raise ValueError("重放期间源码或夹具变化")
    new_records = [r for r in records if r["ticker"] != "RBRK"]
    summary = {
        "full_documents_measured": len(records),
        "source_pages_recaptured": sum(1 + ("following_page" in c) for c in captured),
        "baseline_new_cases_complete_primary_candidates": sum(
            r["baseline_complete_current_primary_candidates"] for r in new_records
        ),
        "new_cases_complete_primary_candidates": sum(
            r["current_primary_candidates"] for r in new_records
        ),
        "new_cases_unique_primary_inputs": sum(
            r["unique_current_primary_inputs"] for r in new_records
        ),
        "rubrik_control_unique_primary_inputs": next(
            r["unique_current_primary_inputs"] for r in records if r["ticker"] == "RBRK"
        ),
        "all_current_primary_candidates": sum(r["current_primary_candidates"] for r in records),
        "all_current_unique_primary_inputs": sum(
            r["unique_current_primary_inputs"] for r in records
        ),
        "all_document_tables": sum(r["full_document_tables"] for r in records),
        "parser_warning_count": sum(len(r["parser_warnings"]) for r in records),
        "zero_residual_equations": sum(Decimal(r["gross_profit_residual"]) == 0 for r in records),
        "all_years_unique_primary_inputs": sum(
            r["all_years_unique_primary_inputs"] for r in records
        ),
        "new_runtime_facts": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
        "business_peers_admitted": 0,
        "new_gold": 0,
        "production_enabled": False,
    }
    artifacts = [BASE / "capture.py", BASE / "verify.py", BASE / "sources.json", fixture_path]
    artifacts += [BASE / f"native-{r['ticker'].lower()}.json" for r in records]
    bindings = {
        "product_runtime": initial,
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in artifacts},
    }
    return {
        name: encoded(value)
        for name, value in {
            "results.json": records,
            "summary.json": summary,
            "bindings.json": bindings,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("重放禁止网络")):
        results = build()
    for name, raw in results.items():
        if args.write:
            (BASE / name).write_bytes(raw)
        elif (BASE / name).read_bytes() != raw:
            raise ValueError(f"后继证据漂移：{name}")
    sys.stdout.write(results["summary.json"].decode())


if __name__ == "__main__":
    main()
