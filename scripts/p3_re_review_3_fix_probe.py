"""第三轮六项修复验收：复用历史探针，单独记录逆序窗的预期拒绝。

历史 p3_re_review_3_probe.py 保持原样。逆序窗现在在构造期间时抛受控
参数错误，使用本入口完成全部 12 个样例，不把该拒绝当探针崩溃。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from p3_re_review_3_probe import inspect_sources, parsed_probes
from p3_re_review_probe import parsed_table, record, table_bundle

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.errors import ValidationError
from app.rag import evaluation
from tests import test_rag_evaluation as ev


def table_probes() -> tuple[list[dict], list[dict]]:
    results, controls = [], []
    cases = (
        (
            "RRR-03",
            "cumulative_quarters_header_becomes_standalone",
            ("2024年前三季度",),
            date(2024, 7, 1),
            date(2024, 9, 30),
        ),
        ("RRR-03", "h1_header_answers_annual", ("2024H1",), date(2024, 1, 1), date(2024, 12, 31)),
        (
            "RRR-04",
            "year_only_accepts_multi_year",
            ("2024年",),
            date(2023, 1, 1),
            date(2024, 12, 31),
        ),
        (
            "RRR-05",
            "quarter_overrides_conflicting_exact_dates",
            ("FY2024 Q1", "2023年10月1日至2023年12月31日"),
            date(2024, 1, 1),
            date(2024, 3, 31),
        ),
    )
    for finding, case, header, start, end in cases:
        row = ev._table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        bundle = table_bundle(row, parsed_table(start, end))
        results.append(
            record(
                finding,
                case,
                bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
                source_header=header,
                requested_start=start,
                requested_end=end,
                derived=evaluation._header_period(header),
                sufficiency=bundle.sufficiency.value,
                answer_slots=len(bundle.answer_slots),
                gaps=bundle.gaps,
                fixture="沿用第三轮相同夹具、日期及固定测试校准",
            )
        )
    try:
        _parse(
            RetrieveRequest(
                query="营业收入是多少",
                allowed_doc_ids=[ev.DOC],
                period_start=date(2025, 1, 1),
                period_end=date(2024, 12, 31),
            )
        )
    except ValidationError as exc:
        results.append(
            record(
                "RRR-04",
                "year_only_accepts_reversed_window",
                False,
                rejected=True,
                error_type=type(exc).__name__,
                reason=str(exc),
                fixture="实际 API 解析入口受控拒绝，未进入选格或数据库查询",
            )
        )
    else:
        results.append(record("RRR-04", "year_only_accepts_reversed_window", True, rejected=False))

    for case, header, start, end in (
        (
            "control_calendar_annual",
            ("截至2024年12月31日止年度",),
            date(2024, 1, 1),
            date(2024, 12, 31),
        ),
        (
            "control_exact_quarter_range",
            ("2024年4月1日至2024年6月30日",),
            date(2024, 4, 1),
            date(2024, 6, 30),
        ),
        (
            "control_actual_fiscal_quarter_range",
            ("FY2024 Q1", "2023年10月1日至2023年12月31日"),
            date(2023, 10, 1),
            date(2023, 12, 31),
        ),
    ):
        row = ev._table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        bundle = table_bundle(row, parsed_table(start, end))
        controls.append({"case": case, "passed": bundle.sufficiency.value == "sufficient"})
    return results, controls


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results, controls = await parsed_probes()
    tables, table_controls = table_probes()
    source = await inspect_sources()
    results += tables + source["real_results"]
    controls += table_controls
    payload = {
        "results": results,
        "controls": controls,
        "completed": sum(bool(row.get("probe_completed")) for row in results),
        "reproduced": sum(bool(row.get("defect_reproduced")) for row in results),
        "uncompleted": sum(not row.get("probe_completed") for row in results),
        "controls_passed": sum(bool(row["passed"]) for row in controls),
    }
    output = json.dumps(payload, ensure_ascii=False, default=str, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(output, end="")
    return 2 if payload["uncompleted"] else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
