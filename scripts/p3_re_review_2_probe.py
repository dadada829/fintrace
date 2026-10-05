"""P3 第二轮复审探针：真实财年源格与修复边界，只读、不调用模型。

从仓库根运行 backend/.venv/Scripts/python.exe scripts/p3_re_review_2_probe.py。
--output 仅写指定新 JSON；退出码 0 表示完成，缺陷数看 reproduced。
沿用上一轮表格/事实夹具及固定校准，结果不是 gold/holdout 业务成绩。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from p3_re_review_probe import parsed_table, record, table_bundle
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config.settings import EnvSettings
from app.facts.models import PeriodType, Scope
from app.rag import evaluation, structured
from app.rag.models import ComparisonKind
from app.rag.query_analysis import ExplicitConstraints, analyze, yoy_base_dates
from tests import test_rag_evaluation as ev
from tests import test_rag_structured as st


def period_dict(period) -> dict | None:
    if period is None:
        return None
    return {
        "start": period.period_start,
        "end": period.period_end,
        "type": period.period_type,
        "precision": period.precision,
    }


def filtering_query(facts, calls):
    """逐维过滤替身：不将任意事实塞给执行层，不读写业务库。"""

    async def query(_session, **kwargs):
        calls.append({key: str(value) for key, value in kwargs.items()})
        return [
            fact
            for fact in facts
            if fact.doc_id in kwargs["allowed_doc_ids"]
            and all(
                wanted is None or getattr(fact, key) == wanted
                for key, wanted in kwargs.items()
                if key != "allowed_doc_ids"
            )
        ]

    return query


async def quarterly_probes() -> tuple[list[dict], list[dict]]:
    facts = [
        st._view(value=Decimal("120")),
        st._view(
            period_start=date(2023, 1, 1), period_end=date(2023, 12, 31), value=Decimal("100")
        ),
        st._view(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30), value=Decimal("60")),
        st._view(period_start=date(2024, 1, 1), period_end=date(2024, 3, 31), value=Decimal("40")),
    ]
    results, controls = [], []
    for case, query in (
        ("cn_adjacent_q2_becomes_annual", "2024年Q2营业收入环比增长率是多少"),
        ("year_adjacent_q2_becomes_annual", "2024Q2 营业收入环比增长率是多少"),
        ("fy_q2_becomes_annual", "FY2024 Q2 营业收入环比增长率是多少"),
        ("missing_quarter_ordinal_calculates_annual", "2024年季度营业收入同比增长率是多少"),
        ("control_cn_q2", "2024年二季度营业收入环比增长率是多少"),
    ):
        calls = []
        parsed = analyze(
            query,
            explicit=ExplicitConstraints(
                allowed_doc_ids={facts[0].doc_id},
                entity_id=facts[0].entity_id,
                scope=Scope.CONSOLIDATED,
                currency="CNY",
            ),
        )
        with patch("app.rag.structured.query_facts_scoped", filtering_query(facts, calls)):
            outcome = await structured.run_structured(None, parsed)
        value = outcome.numeric.value if outcome.numeric else None
        if case.startswith("control"):
            controls.append({"case": case, "passed": value == Decimal("0.5"), "value": value})
        else:
            expected = None if "missing_quarter" in case else Decimal("0.5")
            results.append(
                record(
                    "RR-01",
                    case,
                    value is not None and value != expected,
                    fixture="现有事实夹具 + 逐维过滤查询替身；非 committed facts 验收",
                    query=query,
                    parsed_period=period_dict(parsed.constraints.period),
                    expected_rate=expected,
                    actual_rate=value,
                    reason=outcome.reason.value,
                    expected_behavior="缺季度序号应澄清" if expected is None else "计算 Q2/Q1",
                    query_calls=calls,
                )
            )
    item = ev._table_row_hydrated()
    item = replace(
        item,
        numeric_cells=(replace(item.numeric_cells[0], header_path=("2024Q1",)),),
        period_headers=("2024Q1",),
    )
    bundle = table_bundle(item, parsed_table(date(2024, 1, 1), date(2024, 12, 31)))
    results.append(
        record(
            "RR-01",
            "compact_q1_header_answers_full_year",
            bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
            fixture="现有表格夹具 + 紧凑季度列头 + 注入校准",
            header="2024Q1",
            requested_start="2024-01-01",
            requested_end="2024-12-31",
            sufficiency=bundle.sufficiency.value,
            slots=len(bundle.answer_slots),
            item_period_start=bundle.items[0].period_start,
            item_period_end=bundle.items[0].period_end,
        )
    )
    return results, controls


async def real_fiscal_probes() -> tuple[list[dict], list[dict]]:
    """真实报告明确 52 周，期末及上一期末也来自同表；不补猜单位。"""
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with AsyncSession(engine) as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            rows = (
                (
                    await session.execute(
                        text(
                            "SELECT d.doc_id,d.file_hash,t.ordinal,t.unit,t.scale,c.cell_id,"
                            "c.row_idx,c.col_idx,c.value_num,c.header_path "
                            "FROM table_cells c JOIN tables t ON t.table_id=c.table_id "
                            "JOIN documents d ON d.doc_id=t.doc_id WHERE c.cell_id IN "
                            "('12c5f740-5afb-4f7c-9a4e-72fbd70e2d77',"
                            "'6ef5d13c-de73-44c0-8a15-13822ae2ebd5') ORDER BY c.col_idx"
                        )
                    )
                )
                .mappings()
                .all()
            )
            if len(rows) != 2:
                raise ValueError("真实源格集合不完整")
            policy = (
                (
                    await session.execute(
                        text(
                            "SELECT order_index,text FROM blocks WHERE doc_id=:doc_id "
                            "AND text ILIKE '%52- or 53-week year%' ORDER BY order_index LIMIT 1"
                        ),
                        {"doc_id": rows[0]["doc_id"]},
                    )
                )
                .mappings()
                .one()
            )
            if "2026, 2025 and 2024 were all 52-week years" not in policy["text"]:
                raise ValueError("真实财年周数声明不匹配")
            cell = replace(
                ev._table_row_hydrated().numeric_cells[0],
                cell_id=rows[0]["cell_id"],
                header_path=tuple(rows[0]["header_path"]),
                value=rows[0]["value_num"],
            )
            previous_dates = evaluation._header_dates(rows[1]["header_path"])
            end = date(2026, 1, 25)
            expected_start = end - timedelta(weeks=52) + timedelta(days=1)
            if previous_dates[-1] + timedelta(days=1) != expected_start:
                raise ValueError("真实上一期末与 52 周窗不一致")
            derived_span = evaluation._header_period(cell.header_path)
            guessed_start = derived_span[0] if derived_span else None
            results = []
            for case, start, expected_selected in (
                ("real_52_week_start_guessed_incorrectly", expected_start, None),
                ("guessed_365_day_start_accepted", date(2025, 1, 26), False),
            ):
                selected, gap = evaluation._select_answer_cell((cell,), parsed_table(start, end))
                actual = selected is not None
                reproduced = (
                    guessed_start is not None and guessed_start != expected_start
                    if expected_selected is None
                    else actual != expected_selected
                )
                results.append(
                    record(
                        "RR-02",
                        case,
                        reproduced,
                        fixture="真实源格/财年声明；unit/scale 缺失，仅验证期间选格",
                        source_rows=[dict(row) for row in rows],
                        fiscal_policy=dict(policy),
                        expected_start=expected_start,
                        guessed_start=guessed_start,
                        requested_start=start,
                        requested_end=end,
                        expected_selected=expected_selected,
                        actual_selected=actual,
                        expected_behavior="不能确认起点时可以拒绝，但不能建立错误的已知起点",
                        gap=gap,
                    )
                )
            selected, _ = evaluation._select_answer_cell((cell,), parsed_table(None, end))
            return results, [{"case": "control_fiscal_end_only", "passed": selected is not None}]
    except Exception as exc:  # noqa: BLE001 — 仅记录类型，不泄露连接参数
        return [
            {"finding": "RR-02", "probe_completed": False, "error_type": type(exc).__name__}
        ], []
    finally:
        await engine.dispose()


def invalid_header_probes() -> list[dict]:
    results = []
    for header in ("2024年2月30日", "2024-13-31"):
        base = ev._table_row_hydrated()
        item = replace(base, numeric_cells=(replace(base.numeric_cells[0], header_path=(header,)),))
        bundle = table_bundle(item, parsed_table(date(2024, 1, 1), date(2024, 12, 31)))
        results.append(
            record(
                "RR-03",
                "invalid_date_accepted_" + header,
                bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
                fixture="现有表格夹具 + 非法年在前日期 + 注入校准",
                header=header,
                parsed_dates=evaluation._header_dates((header,)),
                sufficiency=bundle.sufficiency.value,
                slots=len(bundle.answer_slots),
            )
        )
    return results


def caliber_probes() -> list[dict]:
    results = []
    parsed = parsed_table(date(2024, 1, 1), date(2024, 12, 31))
    for unit in ("", "   "):
        bundle = table_bundle(replace(ev._table_row_hydrated(), unit=unit), parsed)
        results.append(
            record(
                "RR-04",
                "empty_unit" if unit == "" else "blank_unit",
                bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
                fixture="现有表格夹具 + 空单位；scale 仍已知，注入校准",
                source_unit=unit,
                sufficiency=bundle.sufficiency.value,
                answer_unit=bundle.answer_slots[0].unit if bundle.answer_slots else None,
            )
        )
    for scale in (0, -1):
        try:
            bundle = table_bundle(replace(ev._table_row_hydrated(), scale=scale), parsed)
        except ValueError as exc:
            results.append(
                record(
                    "RR-04",
                    "invalid_scale_" + str(scale),
                    "scale" in str(exc),
                    fixture="现有表格夹具 + 非法倍率；验证承诺的显式缺口出口",
                    scale=scale,
                    exception_type=type(exc).__name__,
                    exception_message=str(exc),
                    expected="insufficient + 缺口，保留引文而非异常",
                )
            )
        else:
            results.append(record("RR-04", "invalid_scale_" + str(scale), False))
    return results


async def inverse_leap_probes() -> list[dict]:
    current = st._view(
        period_start=date(2025, 2, 1), period_end=date(2025, 2, 28), value=Decimal("100")
    )
    prior = st._view(
        period_start=date(2024, 2, 1), period_end=date(2024, 2, 29), value=Decimal("80")
    )
    growth = structured.compute_growth(current, prior, ComparisonKind.YOY)
    expected = yoy_base_dates(
        period_type=PeriodType.DURATION,
        period_start=current.period_start,
        period_end=current.period_end,
    )
    result = record(
        "RR-05",
        "nonleap_full_february_rejects_leap_full_february",
        growth.rate is None and growth.reason == "period_incomparable",
        fixture="合法完整二月事实夹具；仅发生额窗，不将时点周年与月末混用",
        current_start=current.period_start,
        current_end=current.period_end,
        prior_start=prior.period_start,
        prior_end=prior.period_end,
        derived_prior=expected,
        expected_rate="0.25",
        actual_rate=growth.rate,
        reason=growth.reason,
    )
    parsed = analyze(
        "同比增长率是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={current.doc_id},
            entity_id=current.entity_id,
            metric_code=current.metric_code,
            period_type=PeriodType.DURATION,
            period_start=current.period_start,
            period_end=current.period_end,
        ),
    )
    calls = []
    with patch("app.rag.structured.query_facts_scoped", filtering_query([current, prior], calls)):
        outcome = await structured.run_structured(None, parsed)
    return [
        result,
        record(
            "RR-05",
            "reverse_leap_loader_misses_valid_month_fact",
            outcome.numeric is None and outcome.reason.value == "missing_prior",
            fixture="相同合法事实夹具 + 逐维过滤替身；非真实 committed facts 验收",
            parsed_base=period_dict(parsed.comparison.base_period if parsed.comparison else None),
            expected_rate="0.25",
            actual_rate=outcome.numeric.value if outcome.numeric else None,
            reason=outcome.reason.value,
            query_calls=calls,
        ),
    ]


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results, controls = await quarterly_probes()
    fiscal, fiscal_controls = await real_fiscal_probes()
    results += fiscal + invalid_header_probes() + caliber_probes() + await inverse_leap_probes()
    controls += fiscal_controls
    annual = table_bundle(
        ev._table_row_hydrated(), parsed_table(date(2024, 1, 1), date(2024, 12, 31))
    )
    controls.append(
        {"case": "control_complete_annual", "passed": annual.sufficiency.value == "sufficient"}
    )
    payload = {
        "date": "2026-10-05",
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
