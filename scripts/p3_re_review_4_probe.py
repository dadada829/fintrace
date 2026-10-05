"""P3 第四轮只读复审：期间合并、月份问句、多日期表头与截至语义。

--output 写新的证据 JSON；退出码 0 表示完成，缺陷数看 reproduced。
数据库仅 SELECT 且事务只读；夹具沿用现有测试并逐维过滤，不调用模型。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from p3_re_review_2_probe import filtering_query, period_dict
from p3_re_review_probe import parsed_table, record, table_bundle
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.config.settings import EnvSettings
from app.facts.metric_dict import match_metric
from app.facts.models import PeriodType, Scope
from app.rag import evaluation, structured
from tests import test_rag_evaluation as ev
from tests import test_rag_structured as st


def parse(query: str, *, table: bool = False, **kwargs):
    return _parse(
        RetrieveRequest(
            query=query,
            allowed_doc_ids=[ev.DOC if table else st._DOC],
            entity_id=ev.ENTITY if table else st._ENTITY,
            metric_code=kwargs.pop("metric_code", "total_revenue"),
            scope=Scope.CONSOLIDATED,
            currency="CNY",
            **kwargs,
        )
    )


async def fact_result(query: str, facts, **kwargs) -> dict:
    parsed = parse(query, **kwargs)
    calls = []
    with patch("app.rag.structured.query_facts_scoped", filtering_query(facts, calls)):
        outcome = await structured.run_structured(None, parsed)
    return {
        "query": query,
        "explicit": kwargs,
        "parsed_period": period_dict(parsed.constraints.period),
        "channel": outcome.channel.value,
        "reason": outcome.reason.value,
        "value": outcome.numeric.value if outcome.numeric else None,
        "query_calls": calls,
        "fixture": "既有事实夹具，实际 API 解析入口和装载层，查询逐维过滤；非线上 committed facts",
    }


async def fact_probes() -> tuple[list[dict], list[dict]]:
    results, controls = [], []
    annual = st._view(value=Decimal("120"))
    q4 = st._view(period_start=date(2024, 10, 1), value=Decimal("30"))
    q1 = st._view(period_end=date(2024, 3, 31), value=Decimal("40"))
    half = st._view(period_end=date(2024, 6, 30), value=Decimal("180"))
    query = "2024Q4 营业收入是多少"
    row = await fact_result(query, [annual], period_end=date(2024, 12, 31))
    results.append(
        record(
            "R4-01",
            "explicit_end_loads_annual_for_q4",
            row["value"] == Decimal("120"),
            expected="仅有全年事实时不能回答 Q4，应保留 10 月 1 日起点并报告季度缺席",
            **row,
        )
    )
    for case, kwargs in (
        ("control_rule_q4", {}),
        (
            "control_explicit_full_q4",
            {"period_start": date(2024, 10, 1), "period_end": date(2024, 12, 31)},
        ),
    ):
        row = await fact_result(query, [annual, q4], **kwargs)
        controls.append({"case": case, "passed": row["value"] == Decimal("30"), **row})

    for case, query, wrong_fact in (
        (
            "hyphen_month_range_becomes_january_third",
            "2024年1-3月营业收入是多少",
            st._view(period_end=date(2024, 1, 3), value=Decimal("10")),
        ),
        (
            "hyphen_month_range_becomes_april_sixth",
            "2024年4-6月营业收入是多少",
            st._view(
                period_start=date(2024, 1, 1),
                period_end=date(2024, 4, 6),
                value=Decimal("11"),
            ),
        ),
        ("chinese_month_range_becomes_annual", "2024年1至3月营业收入是多少", annual),
    ):
        row = await fact_result(query, [wrong_fact, q1])
        results.append(
            record(
                "R4-02",
                case,
                row["value"] == wrong_fact.value,
                expected="匹配所述月份范围；不支持时澄清，不能读日号或全年值",
                **row,
            )
        )
    row = await fact_result("2024年第一季度营业收入是多少", [annual, q1])
    controls.append({"case": "control_quarter_question", "passed": row["value"] == 40, **row})

    row = await fact_result("截至2024年上半年营业收入是多少", [half, annual])
    results.append(
        record(
            "R4-04",
            "until_half_year_hides_valid_duration_fact",
            row["parsed_period"]["type"] is PeriodType.POINT_IN_TIME and row["value"] is None,
            expected_value=Decimal("180"),
            expected_type="duration",
            **row,
        )
    )
    row = await fact_result("2024年上半年营业收入是多少", [half, annual])
    controls.append({"case": "control_duration_half", "passed": row["value"] == 180, **row})
    assets = st._view(
        metric_code="total_assets",
        period_type=PeriodType.POINT_IN_TIME,
        period_start=None,
        period_end=date(2024, 6, 30),
        value=Decimal("300"),
    )
    row = await fact_result("截至2024年上半年总资产是多少", [assets], metric_code="total_assets")
    controls.append({"case": "control_point_assets", "passed": row["value"] == 300, **row})
    return results, controls


def table_result(header: tuple[str, ...], parsed) -> dict:
    item = ev._table_row_hydrated()
    item = replace(item, numeric_cells=(replace(item.numeric_cells[0], header_path=header),))
    bundle = table_bundle(item, parsed)
    return {
        "query": parsed.query,
        "source_header": header,
        "parsed_period": period_dict(parsed.constraints.period),
        "derived_header_period": evaluation._header_period(header),
        "sufficiency": bundle.sufficiency.value,
        "answer_slots": len(bundle.answer_slots),
        "value": bundle.answer_slots[0].value if bundle.answer_slots else None,
        "gaps": bundle.gaps,
        "fixture": "既有表格夹具，替换列头；固定测试校准，非生产业务验收",
    }


def answered(row: dict) -> bool:
    return row["sufficiency"] == "sufficient" and row["answer_slots"] > 0


def table_probes() -> tuple[list[dict], list[dict]]:
    results, controls = [], []
    row = table_result(
        ("2024年",),
        parse("2024Q4 营业收入是多少", table=True, period_end=date(2024, 12, 31)),
    )
    results.append(
        record("R4-01", "explicit_end_gives_annual_table_a_q4_slot", answered(row), **row)
    )
    for case, header, start in (
        (
            "reversed_header_dates_are_sorted_into_annual",
            ("2024年12月31日至2024年1月1日",),
            date(2024, 1, 1),
        ),
        (
            "disjunction_header_dates_become_interval",
            ("2024年1月1日或2024年12月31日",),
            date(2024, 1, 1),
        ),
        (
            "three_independent_dates_become_outer_interval",
            ("2024年2月1日、2024年6月30日和2024年12月31日",),
            date(2024, 2, 1),
        ),
    ):
        row = table_result(header, parsed_table(start, date(2024, 12, 31)))
        results.append(
            record("R4-03", case, answered(row), expected="无合法起止关系时不授予数值资格", **row)
        )
    for case, query, header in (
        (
            "until_annual_question_accepts_q4_table",
            "截至2024年12月31日止年度营业收入是多少",
            ("2024年第四季度",),
        ),
        (
            "until_half_question_accepts_q2_table",
            "截至2024年上半年营业收入是多少",
            ("2024年第二季度",),
        ),
    ):
        row = table_result(header, parse(query, table=True))
        results.append(
            record("R4-04", case, answered(row), expected="年度/半年发生额不能用单季度值", **row)
        )
    for case, header, parsed, expected_answer in (
        (
            "control_ordered_exact_header_range",
            ("2024年1月1日至2024年12月31日",),
            parsed_table(date(2024, 1, 1), date(2024, 12, 31)),
            True,
        ),
        (
            "control_actual_fiscal_range",
            ("FY2024 Q1", "2023年10月1日至2023年12月31日"),
            parsed_table(date(2023, 10, 1), date(2023, 12, 31)),
            True,
        ),
        (
            "control_annual_question_rejects_q4",
            ("2024年第四季度",),
            parse("2024年全年营业收入是多少", table=True),
            False,
        ),
    ):
        row = table_result(header, parsed)
        controls.append({"case": case, "passed": answered(row) == expected_answer, **row})
    return results, controls


async def source_probe() -> dict:
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with AsyncSession(engine) as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            rows = (
                (
                    await session.execute(
                        text(
                            "SELECT d.doc_id,d.file_hash,t.ordinal,t.unit,t.scale,t.currency,"
                            "c.cell_id,c.row_idx,c.col_idx,c.value_num,c.header_path,c.is_header,"
                            "(SELECT x.norm_text FROM table_cells x WHERE x.table_id=c.table_id "
                            "AND x.row_idx=c.row_idx AND x.norm_text IS NOT NULL "
                            "AND x.norm_text<>'' ORDER BY x.col_idx LIMIT 1) AS row_label "
                            "FROM table_cells c JOIN tables t ON t.table_id=c.table_id "
                            "JOIN documents d ON d.doc_id=t.doc_id WHERE c.value_num IS NOT NULL "
                            "ORDER BY d.doc_id,t.ordinal,c.row_idx,c.col_idx"
                        )
                    )
                )
                .mappings()
                .all()
            )
        counts = {
            "numeric_cells": len(rows),
            "multi_date_cells": sum(
                len(set(evaluation._header_dates(row["header_path"] or ()))) > 1 for row in rows
            ),
            "month_range_cells": sum(
                evaluation._HEADER_MONTH_RANGE_RE.search(
                    evaluation._header_text(row["header_path"] or ())
                )
                is not None
                for row in rows
            ),
        }
        for row in rows:
            header = tuple(row["header_path"] or ())
            years = evaluation._header_years(header)
            metric = match_metric(row["row_label"] or "")
            if (
                row["is_header"]
                or metric is None
                or metric.code != "total_revenue"
                or not row["unit"]
                or not row["scale"]
                or row["scale"] <= 0
                or len(years) != 1
                or header != (str(years[0]),)
            ):
                continue
            year = years[0]
            parsed = _parse(
                RetrieveRequest(
                    query=f"{year}Q4 营业收入是多少",
                    allowed_doc_ids=[row["doc_id"]],
                    metric_code=metric.code,
                    period_end=date(year, 12, 31),
                    currency=row["currency"],
                )
            )
            cell = replace(
                ev._table_row_hydrated().numeric_cells[0],
                cell_id=row["cell_id"],
                row_idx=row["row_idx"],
                col_idx=row["col_idx"],
                value=row["value_num"],
                header_path=header,
            )
            selected, gap = evaluation._cell_matches_requested_period(
                cell, parsed.constraints.period
            )
            return {
                "counts": counts,
                "result": record(
                    "R4-01",
                    "real_annual_revenue_cell_passes_q4_period_gate",
                    selected,
                    source=dict(row),
                    query=parsed.query,
                    parsed_period=period_dict(parsed.constraints.period),
                    expected_start=date(year, 10, 1),
                    selected=selected,
                    gap=gap,
                    fixture="真实源格仅检查期间门；未补猜主体/口径或调用完整在线 API",
                ),
            }
        return {
            "counts": counts,
            "result": {
                "finding": "R4-01",
                "case": "real_annual_revenue_cell_passes_q4_period_gate",
                "probe_completed": False,
                "error_type": "SourceSampleAbsent",
            },
        }
    finally:
        await engine.dispose()


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results, controls = await fact_probes()
    tables, table_controls = table_probes()
    source = await source_probe()
    results.extend(tables)
    results.append(source["result"])
    controls += table_controls
    payload = {
        "results": results,
        "controls": controls,
        "source_counts": source["counts"],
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
