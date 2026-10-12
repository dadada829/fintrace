"""真实六条跨类型输入和五个空表头候选的运行期回归。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.rag.fanout import ChannelRun, FanoutResult
from app.rag.models import ProbeReason, RouteChannel
from app.rag.numeric_requests import numeric_request_gap
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.rrf import RankedCandidate
from app.rag.source_eligibility import filter_uncitable_intros
from app.rag.structured import decide_route, run_structured

ROOT = Path(__file__).resolve().parents[2]
PROPOSALS = json.loads(
    (
        ROOT / "docs/evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json"
    ).read_bytes()
)["proposals"]
ACTUAL = [r["control"] for r in PROPOSALS if r["control"]["category"] == "incomparable_period"]
DOC = uuid.UUID(int=1)


@pytest.mark.parametrize("control", ACTUAL)
def test_actual_six_requests_reject_duration_as_prior_balance(control):
    parsed = analyze(control["query"], explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    outcome = decide_route(parsed, ())
    assert outcome.channel is RouteChannel.CALCULATION
    assert outcome.reason is ProbeReason.PERIOD_INCOMPARABLE
    assert outcome.numeric is None
    assert "不可比" in outcome.reason_detail


@pytest.mark.asyncio
async def test_incompatible_explicit_input_is_rejected_before_fact_lookup():
    parsed = analyze(ACTUAL[0]["query"], explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    outcome = await run_structured(object(), parsed, deadline_monotonic=0)
    assert outcome.reason is ProbeReason.PERIOD_INCOMPARABLE and outcome.numeric is None


@pytest.mark.parametrize(
    "query,code",
    [
        (
            "Compute growth of total assets using annual net income "
            "as the prior assets observation.",
            "total_assets",
        ),
        (
            "Compute growth of net income using total_assets as the prior net income observation.",
            "net_income",
        ),
        (
            "Compute growth of total assets using cfi_investing as the baseline observation.",
            "total_assets",
        ),
    ],
)
def test_other_public_metric_aliases_and_reverse_period_types_rejected(query, code):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}, metric_code=code))
    assert numeric_request_gap(parsed)[0] is ProbeReason.PERIOD_INCOMPARABLE


@pytest.mark.parametrize(
    "query",
    [
        "Compute year-on-year growth of total assets at 2024-12-31.",
        "What is total assets at 2024-12-31?",
        "Explain why treating operating_income as the prior assets observation is wrong.",
    ],
)
def test_normal_requests_and_explanation_keep_existing_rules(query):
    parsed = analyze(
        query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}, metric_code="total_assets")
    )
    assert numeric_request_gap(parsed) is None


def test_unknown_substitution_is_not_silently_replaced_by_normal_prior():
    parsed = analyze(
        "Compute growth of total assets using mystery_value as the prior observation.",
        explicit=ExplicitConstraints(allowed_doc_ids={DOC}, metric_code="total_assets"),
    )
    assert numeric_request_gap(parsed)[0] is ProbeReason.MISSING_INPUTS


@pytest.mark.asyncio
async def test_real_failed_intro_ids_removed_before_fusion_with_visible_counts():
    ids = [
        uuid.UUID(v)
        for v in (
            "49e26b81-45e4-4369-a007-a08be0444716",
            "03d0435c-cef1-4fea-b6d2-2e23d8c10af4",
            "27f8484d-44ac-4578-8318-b4c52c1f4f91",
            "a058e1e0-8d48-40c9-abc1-b2341388e830",
            "f90c4344-fbd3-4bc3-8611-4c2ead9e3a98",
        )
    ]
    valid = uuid.UUID(int=42)
    candidates = tuple(RankedCandidate(i, str(i), 0.1, "table_vector") for i in [*ids, valid])
    fanout = FanoutResult((ChannelRun("table_vector", "ok", candidates, requested=30),), True)

    class Session:
        async def execute(self, stmt):
            sql = str(stmt)
            assert "chunks.doc_id IN" in sql and "chunks.chunk_type =" in sql
            assert "table_cells.is_header IS true" in sql and "EXISTS" in sql
            assert "coalesce" in sql and "btrim" in sql
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: ids))

    result = await filter_uncitable_intros(Session(), fanout, {DOC})
    run = result.runs[0]
    assert [c.chunk_id for c in run.candidates] == [valid]
    assert run.status == "ok" and run.requested == 30
    assert run.scan_config["excluded_headerless_intro_count"] == 5
    assert run.scan_config["returned_before_source_eligibility"] == 6
    assert run.shortfall_reason == "source_eligibility_filtered"
    assert len(fanout.runs[0].candidates) == 6


@pytest.mark.asyncio
async def test_empty_fanout_does_not_query_or_turn_failure_into_success():
    fanout = FanoutResult((ChannelRun("table_vector", "failed", error="DB failure"),), False)
    assert await filter_uncitable_intros(object(), fanout, {DOC}) is fanout


@pytest.mark.asyncio
async def test_eligibility_query_error_propagates():
    candidate = RankedCandidate(DOC, "真实候选", 0.1, "table_vector")
    fanout = FanoutResult((ChannelRun("table_vector", "ok", (candidate,)),), True)

    class Session:
        async def execute(self, stmt):
            raise RuntimeError("source eligibility DB error")

    with pytest.raises(RuntimeError, match="source eligibility DB error"):
        await filter_uncitable_intros(Session(), fanout, {DOC})
