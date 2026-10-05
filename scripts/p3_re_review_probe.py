"""P3 修复复审：只读真实源格与补充边界探针，不调用模型、不写业务库。

运行：backend/.venv/Scripts/python.exe scripts/p3_re_review_probe.py --output <新 JSON>
真实源格只用于期间门检查；其余使用现有单测夹具，不是 gold/holdout 成绩。
退出码 0 表示探针完成，2 表示未完成；缺陷数以 JSON 的 reproduced 为准。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config.settings import EnvSettings
from app.facts.metric_dict import match_metric
from app.facts.models import PeriodType, Scope
from app.rag import evaluation, fanout, hydration, structured
from app.rag.evaluation import PATH_RERANK, EvaluationInput, ScoreCalibration, evaluate
from app.rag.models import ComparisonKind, ProbeReason, RouteChannel, StructuredOutcome
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.rrf import RankedCandidate, fuse_channels
from tests import test_rag_evaluation as ev
from tests import test_rag_fanout as fo
from tests import test_rag_structured as st


def record(finding: str, case: str, reproduced: bool, **details: object) -> dict:
    return {
        "finding": finding,
        "case": case,
        "probe_completed": True,
        "defect_reproduced": reproduced,
        **details,
    }


def parsed_table(start: date | None, end: date):
    return analyze(
        "营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={ev.DOC},
            entity_id=ev.ENTITY,
            metric_code="total_revenue",
            scope=Scope.CONSOLIDATED,
            currency="CNY",
            period_type=PeriodType.DURATION,
            period_start=start,
            period_end=end,
        ),
    )


def table_bundle(item, parsed):
    rrf = fuse_channels(
        {"table_lexical": [RankedCandidate(item.chunk_id, item.text, 0.88, "table_lexical")]}
    )
    chain = ev._chain(rrf, rerank_items=[(0, 0.88)])
    with patch(
        "app.rag.evaluation.lookup_calibration",
        return_value=ScoreCalibration(
            PATH_RERANK, min_relevant_score=0.8, trained_on="re-review-fixture"
        ),
    ):
        return evaluate(
            EvaluationInput(
                parsed=parsed,
                outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
                ranking_hydration=ev._ranking_hydration([item]),
                chain=chain,
            )
        )


def table_probes() -> tuple[list[dict], list[dict]]:
    results = []
    controls = []
    item = ev._table_row_hydrated()
    annual_cell = replace(item.numeric_cells[0], header_path=("截至2024年12月31日止年度",))
    annual = replace(item, numeric_cells=(annual_cell,))
    for case, start in (
        ("annual_answers_q4", date(2024, 10, 1)),
        ("annual_answers_h2", date(2024, 7, 1)),
    ):
        parsed = parsed_table(start, date(2024, 12, 31))
        bundle = table_bundle(annual, parsed)
        results.append(
            record(
                "R-01",
                case,
                bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
                fixture="现有表格夹具 + 同一期末不同起点 + 注入校准（非业务验收）",
                requested_start=start,
                requested_end="2024-12-31",
                header=annual_cell.header_path,
                sufficiency=bundle.sufficiency.value,
                slots=len(bundle.answer_slots),
                source_period_start=bundle.items[0].period_start,
            )
        )
    for case, changes in (
        ("unresolved_label_answers_known_metric", {"row_label": "员工培训支出"}),
        ("unknown_currency_answers_cny", {"currency": None}),
    ):
        candidate = replace(item, **changes)
        bundle = table_bundle(candidate, parsed_table(date(2024, 1, 1), date(2024, 12, 31)))
        label_metric = match_metric(candidate.row_label or "")
        results.append(
            record(
                "R-03",
                case,
                bundle.sufficiency.value == "sufficient" and bool(bundle.answer_slots),
                fixture="现有表格夹具，分别注入未识别指标或缺币种；注入校准",
                requested_metric="total_revenue",
                row_label=candidate.row_label,
                resolved_metric=label_metric.code if label_metric else None,
                requested_currency="CNY",
                source_currency=candidate.currency,
                sufficiency=bundle.sufficiency.value,
                slots=len(bundle.answer_slots),
            )
        )
    for case, candidate, start in (
        ("annual_matches_full_year", annual, date(2024, 1, 1)),
        (
            "explicit_interval_matches_q4",
            replace(
                item,
                numeric_cells=(
                    replace(annual_cell, header_path=("2024年10月1日至2024年12月31日",)),
                ),
            ),
            date(2024, 10, 1),
        ),
    ):
        bundle = table_bundle(candidate, parsed_table(start, date(2024, 12, 31)))
        controls.append({"case": case, "passed": bundle.sufficiency.value == "sufficient"})
    unknown_unit = table_bundle(
        replace(item, unit=None), parsed_table(date(2024, 1, 1), date(2024, 12, 31))
    )
    results.append(
        record(
            "R-07",
            "missing_unit_becomes_empty_unit_answer",
            unknown_unit.sufficiency.value == "sufficient"
            and bool(unknown_unit.answer_slots)
            and unknown_unit.answer_slots[0].unit == "",
            fixture="现有表格夹具去掉单位，保留已知 scale；注入校准",
            source_unit=None,
            sufficiency=unknown_unit.sufficiency.value,
            slots=len(unknown_unit.answer_slots),
            answer_unit=unknown_unit.answer_slots[0].unit if unknown_unit.answer_slots else None,
        )
    )
    return results, controls


async def real_header_probes() -> list[dict]:
    """已落库 NVIDIA Revenue 源格；不补猜缺失单位，不构造真实答案槽。"""
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with AsyncSession(engine) as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            row = (
                await session.execute(
                    text(
                        "SELECT d.doc_id,d.file_hash,d.version,t.ordinal,t.unit,t.scale,t.currency,"
                        "c.cell_id,c.row_idx,c.col_idx,c.raw_text,c.value_num,c.header_path "
                        "FROM table_cells c JOIN tables t ON t.table_id=c.table_id "
                        "JOIN documents d ON d.doc_id=t.doc_id WHERE c.cell_id=:cell_id"
                    ),
                    {"cell_id": uuid.UUID("12c5f740-5afb-4f7c-9a4e-72fbd70e2d77")},
                )
            ).one()
            cell = replace(
                ev._table_row_hydrated().numeric_cells[0],
                cell_id=row.cell_id,
                row_idx=row.row_idx,
                col_idx=row.col_idx,
                value=row.value_num,
                raw_text=row.raw_text,
                header_path=tuple(row.header_path),
                locator=hydration.SourceLocator(
                    table_ordinal=row.ordinal, row_idx=row.row_idx, col_idx=row.col_idx
                ),
            )
            results = []
            for case, end, expected in (
                ("english_date_downgraded_to_year", date(2026, 12, 31), False),
                ("english_exact_end_rejected", date(2026, 1, 25), True),
            ):
                start = date(2026, 1, 1) if not expected else None
                parsed = parsed_table(start, end)
                selected, gap = evaluation._select_answer_cell((cell,), parsed)
                actual = selected is not None
                results.append(
                    record(
                        "R-02",
                        case,
                        actual != expected,
                        fixture=(
                            "真实库源格的期间选择门；源表 unit/scale 缺失，"
                            "不声称真实 Bundle 已产出答案"
                        ),
                        doc_id=row.doc_id,
                        file_hash=row.file_hash,
                        source_cell_id=row.cell_id,
                        source_table_ordinal=row.ordinal,
                        source_row=row.row_idx,
                        source_col=row.col_idx,
                        source_value=row.value_num,
                        source_unit=row.unit,
                        source_scale=row.scale,
                        header=cell.header_path,
                        requested_start=start,
                        requested_end=end,
                        expected_selected=expected,
                        actual_selected=actual,
                        gap=gap,
                    )
                )
            fragment = hydration._fragment(
                hydration.LoadedDocument(row.doc_id, row.file_hash, row.version),
                hydration.HydrationContext(frozenset({row.doc_id}), "re-review-fixture"),
                quote=row.raw_text,
                locators=(cell.locator,),
            )
            candidate = replace(
                ev._table_row_hydrated(),
                table_ordinal=row.ordinal,
                row_label="Revenue",
                numeric_cells=(cell,),
                unit=row.unit,
                scale=row.scale,
                currency=row.currency,
                fragment=fragment,
            )
            parsed = analyze(
                "营业收入是多少",
                explicit=ExplicitConstraints(
                    allowed_doc_ids={row.doc_id}, entity_id=ev.ENTITY, metric_code="total_revenue"
                ),
            )
            try:
                bundle = table_bundle(candidate, parsed)
            except ValueError as exc:
                results.append(
                    record(
                        "R-07",
                        "real_missing_scale_raises_in_answer_slot",
                        row.scale is None and "无数值槽可取" in str(exc),
                        fixture=(
                            "真实源格/表元数据 + 构造水合输入 + 注入校准；未跑共享库上的完整 API 链"
                        ),
                        source_cell_id=row.cell_id,
                        source_unit=row.unit,
                        source_scale=row.scale,
                        exception_type=type(exc).__name__,
                        exception_message=str(exc),
                        expected="insufficient + 缺口，无答案数值槽",
                    )
                )
            else:
                results.append(
                    record(
                        "R-07",
                        "real_missing_scale_raises_in_answer_slot",
                        False,
                        sufficiency=bundle.sufficiency.value,
                    )
                )
            return results
    except Exception as exc:  # noqa: BLE001 — 只记录失败类型，不打印连接参数
        return [{"finding": "R-02", "probe_completed": False, "error_type": type(exc).__name__}]
    finally:
        await engine.dispose()


async def query_period_probes() -> list[dict]:
    facts = [
        st._view(value=Decimal("120")),
        st._view(
            period_start=date(2023, 1, 1), period_end=date(2023, 12, 31), value=Decimal("100")
        ),
        st._view(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30), value=Decimal("60")),
        st._view(period_start=date(2024, 1, 1), period_end=date(2024, 3, 31), value=Decimal("40")),
        st._view(period_start=date(2024, 1, 1), period_end=date(2024, 6, 30), value=Decimal("50")),
        st._view(period_start=date(2023, 1, 1), period_end=date(2023, 6, 30), value=Decimal("40")),
    ]
    calls = []

    async def scoped_query(_session, **kwargs):
        calls.append({key: str(value) for key, value in kwargs.items()})
        selected = []
        for fact in facts:
            if fact.doc_id not in kwargs["allowed_doc_ids"]:
                continue
            if all(
                wanted is None or getattr(fact, key) == wanted
                for key, wanted in kwargs.items()
                if key != "allowed_doc_ids"
            ):
                selected.append(fact)
        return selected

    results = []
    for case, query, expected in (
        ("natural_q2_becomes_annual", "2024年二季度营业收入环比增长率是多少", Decimal("0.5")),
        ("natural_h1_becomes_annual", "2024年上半年营业收入同比增长率是多少", Decimal("0.25")),
    ):
        calls.clear()
        parsed = analyze(
            query,
            explicit=ExplicitConstraints(
                allowed_doc_ids={facts[0].doc_id},
                entity_id=facts[0].entity_id,
                scope=Scope.CONSOLIDATED,
                currency="CNY",
            ),
        )
        with patch("app.rag.structured.query_facts_scoped", scoped_query):
            outcome = await structured.run_structured(None, parsed)
        actual = outcome.numeric.value if outcome.numeric else None
        results.append(
            record(
                "R-04",
                case,
                actual is not None and actual != expected,
                fixture=(
                    "现有 ScopedFactView 夹具，范围查询替身逐维过滤；非真实 committed facts 验收"
                ),
                query=query,
                parsed_period=parsed.constraints.period,
                parsed_base=parsed.comparison.base_period if parsed.comparison else None,
                expected_rate=expected,
                actual_rate=actual,
                outcome_reason=outcome.reason.value,
                query_calls=list(calls),
            )
        )
    return results


async def concurrency_probes() -> list[dict]:
    results = []
    for use_embedding in (True, False):
        lexical_ready = asyncio.Event()
        embedding_ready = asyncio.Event()
        release = asyncio.Event()
        calls = {"lexical": 0, "vector": 0}

        async def lexical(
            _session, _query, _calls=calls, _ready=lexical_ready, _release=release, **kwargs
        ):
            _calls["lexical"] += 1
            if _calls["lexical"] == 2:
                _ready.set()
            await _release.wait()
            return fo._lexical_result(kwargs["space"])

        async def vector(_session, _vector, _calls=calls, **kwargs):
            _calls["vector"] += 1
            return fo._vector_result(kwargs["space"])

        async def embed(_query, _ready=embedding_ready):
            _ready.set()
            return [0.0]

        with (
            patch.object(fanout, "retrieve_lexical_channel", lexical),
            patch.object(fanout, "retrieve_vector_channel", vector),
        ):
            task = asyncio.create_task(
                fanout.run_four_channels(
                    fo._CountingFactory(),
                    query="风险",
                    allowed_doc_ids={ev.DOC},
                    model="m",
                    query_vector=None if use_embedding else [0.0],
                    embed=embed if use_embedding else None,
                )
            )
            try:
                await asyncio.wait_for(lexical_ready.wait(), timeout=1)
                if use_embedding:
                    await asyncio.wait_for(embedding_ready.wait(), timeout=1)
                await asyncio.sleep(0.02)
                before_release = dict(calls)
            finally:
                release.set()
                result = await asyncio.wait_for(task, timeout=1)
        results.append(
            record(
                "R-05",
                "vector_waits_lexical_with_embed"
                if use_embedding
                else "vector_waits_lexical_with_vector",
                before_release["vector"] == 0 and calls["vector"] == 2,
                fixture="事件屏障阻塞词法；嵌入/向量立即成功，不调用模型/数据库",
                before_lexical_release=before_release,
                after_lexical_release=dict(calls),
                completed_channels=len(result.runs),
                expected_vectors_before_release=2,
            )
        )
    return results


def leap_probes() -> list[dict]:
    results = []
    for point in (False, True):
        current = st._view(
            metric_code="total_assets" if point else "total_revenue",
            period_type=PeriodType.POINT_IN_TIME if point else PeriodType.DURATION,
            period_start=None if point else date(2024, 2, 1),
            period_end=date(2024, 2, 29),
            value=Decimal("100"),
        )
        prior = st._view(
            metric_code=current.metric_code,
            period_type=PeriodType.POINT_IN_TIME if point else PeriodType.DURATION,
            period_start=None if point else date(2023, 2, 1),
            period_end=date(2023, 2, 28),
            value=Decimal("80"),
        )
        parsed = analyze(
            "同比增长率是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids={current.doc_id},
                entity_id=current.entity_id,
                metric_code=current.metric_code,
                period_type=PeriodType(current.period_type),
                period_start=current.period_start,
                period_end=current.period_end,
            ),
        )
        growth = structured.compute_growth(current, prior, ComparisonKind.YOY)
        results.append(
            record(
                "R-06",
                "leap_day_point_yoy_rejected" if point else "leap_february_duration_yoy_rejected",
                growth.rate is None and growth.reason == "period_incomparable",
                fixture="现有事实夹具，合法精确期间/来源/币种；非业务 gold",
                derived_base=parsed.comparison.base_period if parsed.comparison else None,
                current_end=current.period_end,
                prior_end=prior.period_end,
                expected_rate="0.25",
                actual_rate=growth.rate,
                reason=growth.reason,
            )
        )
    return results


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    table_results, controls = table_probes()
    results = table_results + await real_header_probes() + await query_period_probes()
    results += await concurrency_probes() + leap_probes()
    git_executable = shutil.which("git")
    if git_executable is None:
        raise RuntimeError("找不到 git，无法记录审查版本")
    head = await asyncio.to_thread(
        subprocess.check_output, [git_executable, "rev-parse", "HEAD"], cwd=ROOT, text=True
    )
    payload = {
        "head": head.strip(),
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
