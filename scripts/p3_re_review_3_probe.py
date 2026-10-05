"""P3 第三轮复审探针：只读源数据，固定夹具，不调用外部模型。"""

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
from app.facts.models import Scope
from app.rag import evaluation, structured
from app.rag.query_analysis import ExplicitConstraints, analyze
from tests import test_rag_evaluation as ev
from tests import test_rag_structured as st


async def inspect_sources() -> dict:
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
            patterns = {
                "duration_en": ("months", "weeks"),
                "subannual_cn": ("季度", "半年", "1-3", "1-6", "1-9"),
                "date_range": ("至", "to "),
            }
            samples = {}
            for name, tokens in patterns.items():
                unique = {}
                for row in rows:
                    header = " ".join(row["header_path"] or [])
                    if any(token in header.lower() for token in tokens):
                        unique.setdefault(header, dict(row))
                samples[name] = list(unique.values())[:25]
            results = []
            for row in rows:
                metric = match_metric(row["row_label"] or "")
                if (
                    row["is_header"]
                    or metric is None
                    or not row["unit"]
                    or not row["scale"]
                    or row["scale"] <= 0
                ):
                    continue
                years = evaluation._header_years(row["header_path"] or ())
                if len(years) != 1 or evaluation._header_period(row["header_path"] or ()):
                    continue
                if evaluation._HEADER_UNPARSED_DATE_RE.search(
                    evaluation._header_text(row["header_path"] or ())
                ):
                    continue
                year = years[0]
                cell = replace(
                    ev._table_row_hydrated().numeric_cells[0],
                    cell_id=row["cell_id"],
                    value=row["value_num"],
                    header_path=tuple(row["header_path"] or ()),
                )
                period = parsed_table(date(year - 1, 1, 1), date(year, 12, 31)).constraints.period
                selected, gap = evaluation._cell_matches_requested_period(cell, period)
                results.append(
                    record(
                        "RRR-04",
                        "real_annual_header_accepts_two_year_window",
                        selected,
                        source=dict(row),
                        requested=period_dict(period),
                        gap=gap,
                        fixture="真实源格仅检验期间选格；不补猜 source 元数据，不代表线上作答",
                    )
                )
                break
            if not results:
                results.append(
                    {
                        "finding": "RRR-04",
                        "case": "real_annual_header_accepts_two_year_window",
                        "probe_completed": False,
                        "error_type": "SourceSampleAbsent",
                    }
                )
            return {"numeric_cells": len(rows), "samples": samples, "real_results": results}
    finally:
        await engine.dispose()


def explicit(**kwargs):
    return ExplicitConstraints(
        allowed_doc_ids={st._DOC},
        entity_id=st._ENTITY,
        metric_code="total_revenue",
        scope=Scope.CONSOLIDATED,
        currency="CNY",
        **kwargs,
    )


async def parsed_probes() -> tuple[list[dict], list[dict]]:
    results, controls = [], []
    cases = (
        (
            "RRR-01",
            "explicit_start_is_ignored",
            "2024年营业收入是多少",
            {"period_start": date(2024, 4, 1)},
            (date(2024, 4, 1), date(2024, 12, 31)),
            (date(2024, 1, 1), date(2024, 12, 31)),
        ),
        (
            "RRR-02",
            "explicit_range_text_reads_first_date",
            "2024年4月1日至2024年6月30日营业收入是多少",
            {},
            (date(2024, 4, 1), date(2024, 6, 30)),
            (date(2024, 1, 1), date(2024, 4, 1)),
        ),
        (
            "RRR-02",
            "invalid_day_is_clamped",
            "2024年2月30日营业收入是多少",
            {},
            None,
            (date(2024, 1, 1), date(2024, 2, 29)),
        ),
        (
            "RRR-03",
            "first_three_quarters_become_third_only",
            "2024年前三季度营业收入是多少",
            {},
            (date(2024, 1, 1), date(2024, 9, 30)),
            (date(2024, 7, 1), date(2024, 9, 30)),
        ),
        (
            "RRR-03",
            "h1_becomes_annual",
            "2024H1 营业收入是多少",
            {},
            (date(2024, 1, 1), date(2024, 6, 30)),
            (date(2024, 1, 1), date(2024, 12, 31)),
        ),
    )
    for finding, case, query, kwargs, expected, actual_window in cases:
        parsed = _parse(
            RetrieveRequest(
                query=query,
                allowed_doc_ids=[st._DOC],
                entity_id=st._ENTITY,
                metric_code="total_revenue",
                scope=Scope.CONSOLIDATED,
                currency="CNY",
                **kwargs,
            )
        )
        facts = [
            st._view(
                period_start=actual_window[0], period_end=actual_window[1], value=Decimal("70")
            )
        ]
        if expected is not None and expected != actual_window:
            facts.append(
                st._view(period_start=expected[0], period_end=expected[1], value=Decimal("180"))
            )
        calls = []
        with patch("app.rag.structured.query_facts_scoped", filtering_query(facts, calls)):
            outcome = await structured.run_structured(None, parsed)
        value = outcome.numeric.value if outcome.numeric else None
        results.append(
            record(
                finding,
                case,
                value == Decimal("70"),
                query=query,
                explicit=kwargs,
                request_schema_accepted=True,
                expected_period=expected,
                parsed=period_dict(parsed.constraints.period),
                expected_value="180" if expected else "应拒绝非法日期或澄清，不应改写为合法日期",
                actual_value=value,
                reason=outcome.reason.value,
                calls=calls,
                fixture="合法期间事实夹具 + 逐维过滤查询替身；并非真实 committed facts 成绩",
            )
        )

    parsed = analyze("2024年下半年营业收入趋势是否异常", explicit=explicit())
    annual = st._view(value=Decimal("120"))
    half = st._view(period_start=date(2024, 7, 1), value=Decimal("50"))
    calls = []
    with patch("app.rag.structured.query_facts_scoped", filtering_query([annual, half], calls)):
        outcome = await structured.run_structured(None, parsed)
    results.append(
        record(
            "RRR-06",
            "diagnostic_loads_annual_outside_half_window",
            annual.fact_id in {fact.fact_id for fact in outcome.facts},
            query=parsed.query,
            requested=period_dict(parsed.constraints.period),
            calls=calls,
            loaded=[
                {"value": fact.value, "start": fact.period_start, "end": fact.period_end}
                for fact in outcome.facts
            ],
            fixture="发生额全年/下半年夹具；辅助事实，不是答案槽",
        )
    )
    parsed = analyze(
        "2024年营业收入是多少",
        explicit=explicit(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30)),
    )
    fact = st._view(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30))
    with patch("app.rag.structured.query_facts_scoped", filtering_query([fact], [])):
        outcome = await structured.run_structured(None, parsed)
    controls.append(
        {
            "case": "control_explicit_both_period_bounds",
            "passed": outcome.numeric is not None and outcome.numeric.value == fact.value,
        }
    )
    return results, controls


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
            "RRR-04",
            "year_only_accepts_reversed_window",
            ("2024年",),
            date(2025, 1, 1),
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
                fixture="现有表格夹具 + 固定测试校准；非业务评分校准",
            )
        )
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
    ):
        row = ev._table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        bundle = table_bundle(row, parsed_table(start, end))
        controls.append({"case": case, "passed": bundle.sufficiency.value == "sufficient"})
    return results, controls


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inspect-source", action="store_true")
    args = parser.parse_args()
    source = await inspect_sources()
    if args.inspect_source:
        payload = source
    else:
        results, controls = await parsed_probes()
        tables, table_controls = table_probes()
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
    return 2 if payload.get("uncompleted", 0) else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
