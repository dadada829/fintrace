"""P3 只读审查探针：真实库来源回查 + 现有测试夹具的边界故障注入。

从仓库根运行 backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py。
默认结果写 stdout；--output 指定独立 JSON。不会修改业务库或生产代码。
probe_completed 表示探针完成，defect_reproduced 表示缺陷仍可复现。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from contextlib import suppress
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.routers import retrieve as retrieve_router
from app.config.settings import EnvSettings
from app.facts.models import PeriodType, Scope
from app.rag import fanout, structured
from app.rag.evaluation import (
    PATH_RERANK,
    EvaluationInput,
    ScoreCalibration,
    evaluate,
)
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import (
    HydrationContext,
    hydrate_ranking_chain,
    hydrate_structured_facts,
    load_hydration_snapshot,
)
from app.rag.models import ProbeReason, RouteChannel, StructuredOutcome
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.rerank_stage import build_ranking_chain, run_rerank_stage
from app.rag.rrf import NARRATIVE_LEXICAL, RankedCandidate, fuse_channels
from app.rag.vector import (
    EvidenceSpace,
    check_embedding_contract,
    classify_shortfall,
)
from app.rerank.client import RerankItem
from tests import test_rag_evaluation as ev
from tests import test_rag_fanout as fo
from tests import test_rag_hydration as hyd
from tests import test_rag_structured as st


def record(finding: str, case: str, reproduced: bool, **details: object) -> dict[str, object]:
    return {
        "finding": finding,
        "case": case,
        "probe_completed": True,
        "defect_reproduced": reproduced,
        **details,
    }


def parsed_for(fact: ScopedFactView, query: str, **kwargs: object):
    return analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids={fact.doc_id},
            entity_id=fact.entity_id,
            metric_code=fact.metric_code,
            **kwargs,
        ),
    )


async def source_probe() -> list[dict[str, object]]:
    """真实已落库源格；事实视图按匹配源格构造，开发库本身 facts=0。"""
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with AsyncSession(engine) as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            row = (
                await session.execute(
                    text(
                        "SELECT d.doc_id, d.file_hash, d.version, t.table_id, t.ordinal, "
                        "t.unit, t.scale, t.currency, c.cell_id, c.row_idx, c.col_idx, "
                        "c.raw_text, c.value_num FROM table_cells c "
                        "JOIN tables t ON t.table_id=c.table_id "
                        "JOIN documents d ON d.doc_id=t.doc_id "
                        "WHERE c.value_num IS NOT NULL AND t.scale IS NOT NULL "
                        "AND t.currency IS NOT NULL "
                        "ORDER BY t.doc_id,t.ordinal,c.row_idx,c.col_idx LIMIT 1"
                    )
                )
            ).one()
            base = hyd._fact_view(
                cell_id=row.cell_id,
                row=row.row_idx,
                col=row.col_idx,
                table_ordinal=row.ordinal,
            )
            fact = ScopedFactView(
                fact=replace(
                    base,
                    value=row.value_num,
                    unit=row.unit,
                    scale=row.scale,
                    currency=row.currency,
                ),
                doc_id=row.doc_id,
                file_hash=row.file_hash,
            )
            snapshot = await load_hydration_snapshot(
                session,
                chunk_ids=(),
                fact_cell_ids={row.cell_id},
                doc_ids={row.doc_id},
            )
            result = hydrate_structured_facts(
                snapshot,
                [fact],
                HydrationContext(frozenset({row.doc_id}), "review-v1"),
            )
            first = record(
                "F-01",
                "fact_only_snapshot_on_real_source_cell",
                len(snapshot.tables) == 0 and not result.items and bool(result.dropped),
                fixture="真实库源格 + 构造查询视图（不是已提交事实验收）",
                doc_id=str(row.doc_id),
                document_hash=row.file_hash,
                source_cell_id=str(row.cell_id),
                source_table_id=str(row.table_id),
                source_table_exists=True,
                loaded_cells=len(snapshot.cells),
                loaded_tables=len(snapshot.tables),
                hydrated=len(result.items),
                drop_reason=result.dropped[0].failure.value if result.dropped else None,
            )
            model_row = (
                await session.execute(
                    text(
                        "SELECT ce.model,c.doc_id FROM chunk_embeddings ce JOIN chunks c "
                        "ON c.chunk_id=ce.chunk_id WHERE c.chunk_type='text' "
                        "ORDER BY c.doc_id,ce.model LIMIT 1"
                    )
                )
            ).one()
            contract = await check_embedding_contract(
                session,
                model=model_row.model,
                allowed_doc_ids={model_row.doc_id},
                space=EvidenceSpace.NARRATIVE,
            )
            expected = contract.requested_rows_in_space
            total = contract.in_scope_total
            _, reason = classify_shortfall(
                requested=expected + 1, returned=expected, in_scope_total=total
            )
            return [
                first,
                record(
                    "F-09",
                    "vector_space_corpus_count_on_real_db",
                    total > expected and reason == "ann_scan_shortfall",
                    fixture="真实开发库，只读模型覆盖计数；耗尽判断使用明确边界",
                    model=model_row.model,
                    requested_rows_in_space=expected,
                    reported_in_scope_total=total,
                    returned_at_exhaustion=expected,
                    actual_reason=reason,
                    expected_reason="corpus_exhausted",
                ),
            ]
    except Exception as exc:  # noqa: BLE001 — 探针必须明确记录数据库不可用
        return [
            {
                "finding": "DB",
                "probe_completed": False,
                "error_type": type(exc).__name__,
            }
        ]
    finally:
        await engine.dispose()


def fallback_probe() -> dict[str, object]:
    chunk = hyd._text_chunk()
    candidate = RankedCandidate(chunk.chunk_id, chunk.text, 0.8, NARRATIVE_LEXICAL)
    rrf = fuse_channels({NARRATIVE_LEXICAL: [candidate]})
    chain = build_ranking_chain(
        rrf,
        query="风险",
        rerank_items=None,
        degraded=True,
        reason_code="rerank_timeout",
    )
    snapshot = hyd._snapshot(
        chunks=[chunk], blocks=hyd.PDF_BLOCKS, documents=[hyd.Doc(hyd.DOC, hyd.HASH, 1)]
    )
    hydration = hydrate_ranking_chain(snapshot, chain, hyd._ctx())
    return record(
        "F-02",
        "rrf_fallback_loses_hydration_candidates",
        len(chain.delivered_ids) == 1 and not hydration.items,
        rrf_candidates=len(chain.pre_rerank),
        fallback_delivered_ids=len(chain.delivered_ids),
        reranked_candidates=len(chain.reranked),
        hydration_requested=hydration.requested,
        hydrated=len(hydration.items),
    )


async def structured_probes() -> list[dict[str, object]]:
    fact = st._view()
    calls: list[dict[str, object]] = []

    async def query(_session, **kwargs):
        calls.append(kwargs)
        return [fact]

    parsed = parsed_for(
        fact,
        "营业收入是多少",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 7, 1),
        period_type=PeriodType.DURATION,
    )
    with patch.object(structured, "query_facts_scoped", query):
        outcome = await structured.run_structured(None, parsed)
    results = [
        record(
            "F-03",
            "direct_fact_drops_explicit_period_start",
            "period_start" not in calls[0] and outcome.numeric is not None,
            requested_period_start=str(parsed.constraints.period.period_start),
            returned_period_start=str(outcome.facts[0].period_start),
            query_filters=sorted(calls[0]),
            route=outcome.channel.value,
        )
    ]
    calc_facts = [
        st._view(metric_code="gross_profit", value=Decimal(40)),
        st._view(metric_code="total_revenue", value=Decimal(100)),
    ]
    calc_parsed = parsed_for(
        replace(fact, fact=replace(fact.fact, metric_code="gross_margin")),
        "计算毛利率",
        period_end=date(2023, 12, 31),
        period_start=date(2023, 1, 1),
        period_type=PeriodType.DURATION,
    )
    with patch.object(structured, "query_facts_scoped", AsyncMock(return_value=calc_facts)):
        calc_outcome = await structured.run_structured(None, calc_parsed)
    results.append(
        record(
            "F-03",
            "formula_uses_other_year",
            calc_outcome.numeric is not None,
            requested_period_end=str(calc_parsed.constraints.period.period_end),
            actual_input_period_ends=[str(f.period_end) for f in calc_outcome.input_facts],
            value=str(calc_outcome.numeric.value) if calc_outcome.numeric else None,
        )
    )
    current = fact
    prior = st._view(
        value=Decimal(80),
        period_start=date(2023, 1, 1),
        period_end=date(2023, 12, 31),
    )
    growth_parsed = parsed_for(current, "2024年营业收入同比增长率是多少")
    conflicting = replace(
        current, fact=replace(current.fact, fact_id=uuid.uuid4(), value=Decimal(200))
    )

    async def growth_query(_session, **kwargs):
        return [current, conflicting] if kwargs.get("period_end") == date(2024, 12, 31) else [prior]

    with patch.object(structured, "query_facts_scoped", growth_query):
        growth_outcome = await structured.run_structured(None, growth_parsed)
    results.append(
        record(
            "F-04",
            "growth_discards_conflicting_input",
            growth_outcome.numeric is not None
            and conflicting.fact_id not in growth_outcome.numeric.input_fact_ids,
            current_candidates=[str(current.value), str(conflicting.value)],
            retained_fact_values=[str(f.value) for f in growth_outcome.facts],
            route=growth_outcome.channel.value,
            reason=growth_outcome.reason.value,
            value=str(growth_outcome.numeric.value) if growth_outcome.numeric else None,
        )
    )
    invalid = replace(
        current,
        fact=replace(current.fact, period_precision="year", xbrl_agreement="mismatch"),
    )
    growth = structured.compute_growth(invalid, prior, growth_parsed.comparison.kind)
    results.append(
        record(
            "F-04",
            "growth_accepts_imprecise_authority_mismatch",
            growth.rate is not None and growth.reason is None,
            input_period_precision=invalid.period_precision,
            input_xbrl_agreement=invalid.fact.xbrl_agreement,
            rate=str(growth.rate),
            rejection_reason=growth.reason,
        )
    )
    qoq = parsed_for(
        current,
        "营业收入环比增长率是多少",
        period_start=date(2024, 4, 1),
        period_end=date(2024, 6, 30),
        period_type=PeriodType.DURATION,
    )
    base = qoq.comparison.base_period
    results.append(
        record(
            "F-05",
            "qoq_uses_previous_year",
            base.period_end == date(2023, 6, 30),
            current_window=["2024-04-01", "2024-06-30"],
            actual_base=[str(base.period_start), str(base.period_end)],
            expected_base=["2024-01-01", "2024-03-31"],
        )
    )

    async def delta_query(_session, **kwargs):
        return [current] if kwargs.get("period_end") == date(2024, 12, 31) else [prior]

    with patch.object(structured, "query_facts_scoped", delta_query):
        delta_outcome = await structured.run_structured(
            None, parsed_for(current, "2024年营业收入同比增长额是多少")
        )
    results.append(
        record(
            "F-06",
            "growth_amount_returns_ratio",
            delta_outcome.numeric.unit == "ratio",
            expected_value="20",
            expected_unit=current.unit,
            actual_value=str(delta_outcome.numeric.value),
            actual_unit=delta_outcome.numeric.unit,
        )
    )
    scaled_current = replace(current, fact=replace(current.fact, unit="million", scale=1000000))
    scaled_prior = replace(prior, fact=replace(prior.fact, unit="million", scale=1000000))
    scaled_growth = structured.compute_growth(
        scaled_current, scaled_prior, growth_parsed.comparison.kind, output="delta"
    )
    scaled_slot = structured._growth_slot(scaled_growth, scaled_current, output="delta")
    results.append(
        record(
            "F-06",
            "amount_slot_applies_scale_twice",
            scaled_slot.value * scaled_slot.scale != scaled_growth.delta,
            expected_absolute_delta=str(scaled_growth.delta),
            actual_slot_value=str(scaled_slot.value),
            actual_slot_scale=scaled_slot.scale,
            actual_absolute_delta=str(scaled_slot.value * scaled_slot.scale),
        )
    )
    return results


async def budget_probes() -> list[dict[str, object]]:
    class SlowRerank:
        max_documents = 100
        model = "probe"

        async def rerank(self, _query, _docs, *, top_n=None):
            await asyncio.sleep(0.1)
            return [RerankItem(0, 0.9)]

    candidate = RankedCandidate(uuid.UUID(int=1), "已有证据", 0.8, NARRATIVE_LEXICAL)
    rrf = fuse_channels({NARRATIVE_LEXICAL: [candidate]})
    deadline = time.monotonic() + 0.01
    stage = await run_rerank_stage(SlowRerank(), rrf, "风险", deadline_monotonic=deadline)
    results = [
        record(
            "F-07",
            "rerank_ignores_inflight_subdeadline",
            time.monotonic() > deadline and not stage.chain.degraded,
            budget_ms=10,
            provider_delay_ms=100,
            returned_after_deadline=time.monotonic() > deadline,
            degraded=stage.chain.degraded,
            reason=stage.chain.reason_code,
        )
    ]
    events: list[str] = []

    async def hanging_embed(_query):
        events.append("embedding_started")
        await asyncio.Event().wait()

    async def lexical(*_args, **kwargs):
        events.append("lexical_started")
        return fanout.ChannelRun(channel="narrative_lexical", status="ok")

    with patch.object(fanout, "_run_lexical", lexical), suppress(TimeoutError):
        await asyncio.wait_for(
            fanout.run_four_channels(
                None,
                query="风险",
                query_vector=None,
                model="probe",
                allowed_doc_ids={uuid.UUID(int=1)},
                embed=hanging_embed,
            ),
            timeout=0.05,
        )
    results.append(
        record(
            "F-08",
            "embedding_stall_prevents_lexical_start",
            events == ["embedding_started"],
            timeout_ms=50,
            events=events,
            lexical_started="lexical_started" in events,
        )
    )
    return results


async def diagnostic_probes() -> list[dict[str, object]]:
    result = replace(
        fo._vector_result(EvidenceSpace.NARRATIVE),
        shortfall=True,
        shortfall_reason="ann_scan_shortfall",
    )
    with patch.object(fanout, "retrieve_vector_channel", AsyncMock(return_value=result)):
        run = await fanout._run_vector(
            fo._CountingFactory(),
            query_vector=[1.0] * 1024,
            model="m",
            allowed_doc_ids=frozenset({ev.DOC}),
            space=EvidenceSpace.NARRATIVE,
            limit=40,
        )
    probes = [
        record(
            "F-09",
            "fanout_drops_vector_shortfall_diagnostics",
            run.status == "ok" and run.reason_code is None,
            original_shortfall_reason=result.shortfall_reason,
            channel_status=run.status,
            channel_reason_code=run.reason_code,
        )
    ]
    sentinel = "review_probe_synthetic_secret"

    async def embed_error(_query):
        raise RuntimeError(f"provider failed; password={sentinel}")

    with patch.object(
        fanout,
        "_run_lexical",
        AsyncMock(return_value=fanout.ChannelRun(channel="narrative_lexical", status="ok")),
    ):
        runs = await fanout.run_four_channels(
            None,
            query="风险",
            query_vector=None,
            model="m",
            allowed_doc_ids={ev.DOC},
            embed=embed_error,
        )
    bundle = evaluate(
        EvaluationInput(
            parsed=analyze("风险", explicit=ExplicitConstraints(allowed_doc_ids={ev.DOC})),
            outcome=ev._text_outcome(),
            channel_runs=runs.by_channel(),
        )
    )
    app = FastAPI()
    app.include_router(retrieve_router.router, prefix="/api/v1")
    with (
        patch.object(retrieve_router, "_deps", return_value=None),
        patch.object(retrieve_router, "run_evidence_retrieval", AsyncMock(return_value=bundle)),
        TestClient(app) as client,
    ):
        response = client.post(
            "/api/v1/retrieve", json={"query": "风险", "allowed_doc_ids": [str(ev.DOC)]}
        )
    probes.append(
        record(
            "F-12",
            "raw_exception_reaches_success_http_body",
            response.status_code == 200 and sentinel in response.text,
            fixture="只注入虚构密码标记；未使用任何真实秘密",
            http_status=response.status_code,
            envelope_code=response.json()["code"],
            error_contains_synthetic_secret=sentinel in response.text,
            error_field=response.json()["data"]["channel_diagnostics"][-1]["error"],
        )
    )
    return probes


def table_probe() -> dict[str, object]:
    item = ev._table_row_hydrated()
    changed_cell = replace(item.numeric_cells[0], header_path=("截至2024年12月31日止年度",))
    item = replace(item, numeric_cells=(changed_cell,))
    parsed = analyze(
        "一季度营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={ev.DOC},
            entity_id=ev.ENTITY,
            metric_code="total_revenue",
            scope=Scope.CONSOLIDATED,
            currency="CNY",
            period_type=PeriodType.DURATION,
            period_start=date(2024, 1, 1),
            period_end=date(2024, 3, 31),
        ),
    )
    rrf = fuse_channels(
        {"table_lexical": [RankedCandidate(item.chunk_id, item.text, 0.8, "table_lexical")]}
    )
    chain = ev._chain(rrf, rerank_items=[(0, 0.88)])
    with patch(
        "app.rag.evaluation.lookup_calibration",
        return_value=ScoreCalibration(
            PATH_RERANK, min_relevant_score=0.8, trained_on="review-probe"
        ),
    ):
        bundle = evaluate(
            EvaluationInput(
                parsed=parsed,
                outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
                ranking_hydration=ev._ranking_hydration([item]),
                chain=chain,
            )
        )
    return record(
        "F-10",
        "table_annual_cell_answers_quarter_after_calibration",
        bundle.sufficiency.value == "sufficient" and len(bundle.answer_slots) == 1,
        fixture="现有表格夹具 + 显式季度边界 + 注入校准；不是金标准成绩",
        requested_period_end="2024-03-31",
        source_header=changed_cell.header_path,
        sufficiency=bundle.sufficiency.value,
        answer_slots=len(bundle.answer_slots),
        returned_period_end=bundle.items[0].period_end,
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = await source_probe()
    results.append(fallback_probe())
    results.extend(await structured_probes())
    results.extend(await budget_probes())
    results.append(table_probe())
    results.extend(await diagnostic_probes())
    from tests.test_p3_blocks_anchor_migration_integration import _MIGRATION

    results.append(
        record(
            "F-11",
            "anchor_migration_test_references_deleted_filename",
            not _MIGRATION.exists(),
            referenced_path=_MIGRATION.relative_to(ROOT).as_posix(),
            referenced_file_exists=_MIGRATION.exists(),
            actual_file_exists=(
                ROOT / "backend/migrations/versions/20261005_1200_p3_blocks_anchor.py"
            ).exists(),
        )
    )
    payload = {
        "date": "2026-10-05",
        "results": results,
        "completed": sum(bool(row.get("probe_completed")) for row in results),
        "reproduced": sum(bool(row.get("defect_reproduced")) for row in results),
        "uncompleted": sum(not row.get("probe_completed") for row in results),
    }
    output = json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n"
    if args.output is not None:
        args.output.write_text(output, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(output, end="")
    return 0 if not payload["uncompleted"] else 2


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
