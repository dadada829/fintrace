"""`POST /retrieve` 端点测试（P3 步骤 8 / ADR-0002 信封 + ADR-0029 §6 出口）。

策略：编排层的每段 DB/外调依赖（探针、四路、rerank、hydration）用假件替身，
**真实的**只有：参数校验、`_guard_channel_failures` 失败映射、`evaluate`
判定、信封与 12 格出口。这样测的是端点自己的编排逻辑，而不是把 DB 桩
铺满整个调用链。

覆盖：422 参数/范围错误、200 事实题/未校准文本题/歧义、502 embedding
契约不兼容、503 全通道不可用、成功信封字段。
"""

from __future__ import annotations

import time
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from hashlib import sha256
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.api.routers import retrieve as retrieve_router
from app.config.models import AShareReport
from app.conversations.turns import _native_comparison_pair
from app.facts.query import FactSource, FactView
from app.rag.evaluation import CalibrationRegistry, ScoreCalibration
from app.rag.facts_scope import ScopedFactView
from app.rag.fanout import ChannelRun, FanoutResult
from app.rag.hydration import (
    HydratedFact,
    HydratedNarrative,
    RankingHydration,
    SourceFragment,
    SourceLocator,
    StructuredHydration,
)
from app.rag.models import (
    ANNUAL_YOY_FORMULA,
    NumericCarrier,
    NumericSlot,
    ProbeReason,
    RouteChannel,
    StructuredOutcome,
)
from app.rag.rerank_stage import RerankStageResult, build_ranking_chain
from app.rag.rrf import RankedCandidate, fuse_channels
from tests.conftest import build_app, make_registry
from tests.test_fintrace_native_statement_audit import native_report
from tests.test_rag_evaluation import _table_row_hydrated

DOC = uuid.UUID(int=0xD0C)
FACT_A = uuid.UUID(int=0xF1)
CHUNK_1 = uuid.UUID(int=0xC1)
HASH = "a" * 64

URL = "/api/v1/retrieve"


# ---------------------------------------------------------------------------
# 假件
# ---------------------------------------------------------------------------


def _fact_view() -> FactView:
    return FactView(
        fact_id=FACT_A,
        entity_id=uuid.UUID(int=0xE1),
        metric_code="revenue",
        scope="consolidated",
        period_type="duration",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        unit="million",
        scale=1000000,
        currency="CNY",
        value=Decimal("416161"),
        label="营业收入",
        extractor="html_table",
        confidence=Decimal("0.99"),
        unit_source="table",
        period_precision="exact",
        xbrl_agreement="no_data",
        source=FactSource(table_ordinal=1, row=3, col=1, cell_id=uuid.UUID(int=0xA), chunk_id=None),
        chosen_reason=None,
        source_authority="audited",
        source_format="html",
    )


def _fragment(parser_version: str = "test-parser-v1") -> SourceFragment:
    return SourceFragment(
        doc_id=DOC,
        document_hash=HASH,
        source_version=1,
        parser_version=parser_version,
        locator_version="locator-v1",
        quote_normalization_version="quote-norm-v1",
        quote="营业收入 416,161 百万元",
        quote_normalized="营业收入 416,161 百万元",
        quote_hash="0" * 64,
        locators=(
            SourceLocator(
                page_no=3, bbox=[1.0, 2.0, 3.0, 4.0], table_ordinal=1, row_idx=3, col_idx=1
            ),
        ),
    )


class _FakeSession:
    async def execute(self, _stmt):
        raise AssertionError("端点测试不应触达真实会话（依赖已替身）")


class _FakeSessionFactory:
    def __call__(self):
        class _Ctx:
            async def __aenter__(self):
                return _FakeSession()

            async def __aexit__(self, *_exc):
                return False

        return _Ctx()


def _fake_deps():
    return retrieve_router.RetrievalDeps(
        session_factory=_FakeSessionFactory(),
        rerank=None,
        embedding=None,
    )


def _fact_outcome() -> StructuredOutcome:
    fact = ScopedFactView(fact=_fact_view(), doc_id=DOC, file_hash=HASH)
    return StructuredOutcome(
        channel=RouteChannel.FACTS,
        reason=ProbeReason.UNIQUE_FACT,
        facts=(fact,),
        numeric=NumericSlot(
            value=Decimal("416161"),
            unit="million",
            scale=1000000,
            currency="CNY",
            carrier=NumericCarrier.COMMITTED_FACT,
            doc_id=DOC,
            file_hash=HASH,
            fact_id=FACT_A,
        ),
    )


def _text_outcome() -> StructuredOutcome:
    return StructuredOutcome(RouteChannel.TEXT_RETRIEVAL, ProbeReason.TEXT_EVIDENCE)


def _narrative() -> HydratedNarrative:
    return HydratedNarrative(
        chunk_id=CHUNK_1,
        text="section: 风险提示",
        fragment=_fragment(),
        pre_rerank_rank=1,
        final_rank=1,
        rrf_score=0.03,
        rerank_score=0.91,
        scoring_source="rerank",
    )


def _ok_fanout() -> FanoutResult:
    candidate = RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical")
    runs = (
        ChannelRun(channel="narrative_lexical", status="ok", candidates=(candidate,), requested=40),
        ChannelRun(channel="table_lexical", status="ok", candidates=(), requested=30),
        ChannelRun(channel="narrative_vector", status="ok", candidates=(), requested=40),
        ChannelRun(channel="table_vector", status="ok", candidates=(), requested=30),
    )
    return FanoutResult(runs=runs, embedding_shared=False)


def _failed_fanout(reason: str = "lexical_unavailable") -> FanoutResult:
    runs = tuple(
        ChannelRun(
            channel=channel,
            status="failed",
            error="boom",
            reason_code=reason,
            requested=40,
        )
        for channel in ("narrative_lexical", "table_lexical", "narrative_vector", "table_vector")
    )
    return FanoutResult(runs=runs, embedding_shared=False)


def _install_stubs(monkeypatch, *, outcome, fanout=None, ranking=None, structured=None):
    """替身编排层（保留真实的 guard / evaluate / 信封逻辑）。"""
    monkeypatch.setattr(retrieve_router, "_deps", lambda _request: _fake_deps())

    async def _missing(_session, _allowed):
        return ()

    monkeypatch.setattr(retrieve_router, "_missing_documents", _missing)

    async def _probe(_factory, _parsed, *, deadline=None):
        return outcome

    monkeypatch.setattr(retrieve_router, "_run_structured_probe", _probe)

    if fanout is None:
        fanout = _ok_fanout()

    async def _run_channels(
        _factory,
        *,
        query,
        query_vector,
        model,
        allowed_doc_ids,
        limits,
        embed,
        deadline_monotonic=None,
        lexical_query=None,
        table_statement_metric=None,
        disclosure_metric_code=None,
        original_source=None,
    ):
        del query, query_vector, model, allowed_doc_ids, limits, embed, deadline_monotonic
        del lexical_query, table_statement_metric, disclosure_metric_code, original_source
        return fanout

    monkeypatch.setattr(retrieve_router, "run_four_channels", _run_channels)

    async def _eligible(_session, result, _allowed):
        # 此文件替身数据库编排；原格资格规则由实际空表头回归和实库验证覆盖。
        return result

    monkeypatch.setattr(retrieve_router, "filter_uncitable_intros", _eligible)

    async def _rerank(_deps, rrf, query, *, deadline):
        return _rerank_result(rrf, query)

    monkeypatch.setattr(retrieve_router, "_run_rerank", _rerank)

    async def _hydrate_ranking(
        _deps, _parsed, _chain, parser_version, *, include_fiscal_notes=False
    ):
        assert not include_fiscal_notes
        # 编排层已把真实 chain 传进来；这里只替身 hydration 产物
        return (
            ranking
            if ranking is not None
            else RankingHydration(items=(_narrative(),), dropped=(), requested=1, refilled=False)
        )

    monkeypatch.setattr(retrieve_router, "_hydrate_ranking", _hydrate_ranking)

    async def _hydrate_structured(_deps, _parsed, _outcome, *, parser_version, pdf_pages=None):
        if structured is not None:
            return structured
        # 默认桩：fragment 带上真实解析版本（验证 manifest 透传）
        fact = ScopedFactView(fact=_fact_view(), doc_id=DOC, file_hash=HASH)
        return StructuredHydration(
            items=(HydratedFact(fact=fact, fragment=_fragment(parser_version)),),
            dropped=(),
            requested=1,
        )

    monkeypatch.setattr(retrieve_router, "_hydrate_structured", _hydrate_structured)


def _rerank_result(rrf, query):
    from app.rag.rerank_stage import RerankStageResult

    if not rrf.candidates:
        # 空候选：与真实 run_rerank_stage 一致——不 rerank，RRF-only 链
        chain = build_ranking_chain(rrf, query=query, rerank_items=None)
        return RerankStageResult(
            chain=chain, skipped=True, requested_top_n=0, returned=0, error=None
        )
    chain = build_ranking_chain(rrf, query=query, rerank_items=[(0, 0.91)], model="fake-rerank")
    return RerankStageResult(chain=chain, skipped=False, requested_top_n=1, returned=1, error=None)


@pytest.fixture()
def client(tmp_path):
    app = build_app(tmp_path, registry=make_registry())
    return TestClient(app)


def _body(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "query": "青岛啤酒2024年营业收入是多少",
        "allowed_doc_ids": [str(DOC)],
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize("matching_calibration", [False, True])
def test_a_share_table_route_uses_only_table_lexical_and_its_own_calibration(
    client, monkeypatch, matching_calibration
):
    row = replace(
        _table_row_hydrated(),
        channel_scores={"table_lexical": 0.9},
        scoring_source="rrf",
        rerank_score=None,
    )
    structured = StructuredHydration(items=(), dropped=(), requested=0)
    _install_stubs(
        monkeypatch,
        outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
        structured=structured,
    )
    registry = CalibrationRegistry()
    policy = "a-share-table-lexical-rewrite-native-v3"
    registry.register(
        ScoreCalibration(
            "lexical",
            min_relevant_score=0.8,
            config_ref={
                "retrieval_policy": policy
                if matching_calibration
                else "a-share-table-lexical-rewrite-native-v2"
            },
        )
    )
    monkeypatch.setattr(
        retrieve_router,
        "_deps",
        lambda _: replace(
            _fake_deps(),
            a_share_adaptive=True,
            a_share_rewrite=True,
            calibrations=registry,
        ),
    )
    monkeypatch.setattr(retrieve_router, "corpus_digest", AsyncMock(return_value="a" * 64))
    table = AsyncMock(
        return_value=FanoutResult(
            runs=(
                ChannelRun(
                    "table_lexical",
                    "ok",
                    (RankedCandidate(row.chunk_id, row.text, 0.9, "table_lexical"),),
                ),
            ),
            embedding_shared=False,
        )
    )
    legacy = AsyncMock(side_effect=AssertionError("unexpected hybrid recall"))
    rerank = AsyncMock(side_effect=AssertionError("unexpected rerank"))
    hydrate = AsyncMock(return_value=RankingHydration((row,), (), 1, False))
    monkeypatch.setattr(retrieve_router, "run_table_lexical", table)
    monkeypatch.setattr(retrieve_router, "run_four_channels", legacy)
    monkeypatch.setattr(retrieve_router, "_run_rerank", rerank)
    monkeypatch.setattr(retrieve_router, "_hydrate_ranking", hydrate)

    response = client.post(URL, json=_body(scope="consolidated", currency="CNY"))

    assert response.status_code == 200, response.text
    bundle = response.json()["data"]
    assert bundle["manifest_ref"]["retrieval_policy"] == policy
    assert table.await_args.kwargs["query"] == "营业收入"
    assert table.await_args.kwargs["allowed_doc_ids"] == {DOC}
    assert hydrate.await_args.kwargs["a_share_table_proof"] is True
    assert legacy.await_count == rerank.await_count == 0
    assert bool(bundle["answer_slots"]) == matching_calibration
    if not matching_calibration:
        assert "score_uncalibrated" in bundle["reason_codes"]


def test_a_share_unique_fact_skips_recall_but_keeps_statement_recheck(client, monkeypatch):
    outcome = _fact_outcome()
    _install_stubs(monkeypatch, outcome=outcome)
    monkeypatch.setattr(
        retrieve_router,
        "_deps",
        lambda _: replace(_fake_deps(), a_share_adaptive=True, a_share_rewrite=True),
    )
    recheck = AsyncMock(return_value=None)
    table = AsyncMock(side_effect=AssertionError("unexpected table recall"))
    hybrid = AsyncMock(side_effect=AssertionError("unexpected hybrid recall"))
    rerank = AsyncMock(side_effect=AssertionError("unexpected rerank"))
    monkeypatch.setattr(retrieve_router, "recheck_statement_rows", recheck)
    monkeypatch.setattr(retrieve_router, "run_table_lexical", table)
    monkeypatch.setattr(retrieve_router, "run_four_channels", hybrid)
    monkeypatch.setattr(retrieve_router, "_run_rerank", rerank)

    response = client.post(URL, json=_body(scope="consolidated", currency="CNY"))

    assert response.status_code == 200, response.text
    assert response.json()["data"]["answer_slots"]
    recheck.assert_awaited_once()
    assert recheck.await_args.args[2] is outcome
    assert table.await_count == hybrid.await_count == rerank.await_count == 0


def test_a_share_table_route_requires_one_report(client, monkeypatch):
    _install_stubs(
        monkeypatch,
        outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
        structured=StructuredHydration(items=(), dropped=(), requested=0),
    )
    monkeypatch.setattr(
        retrieve_router,
        "_deps",
        lambda _: replace(_fake_deps(), a_share_adaptive=True),
    )
    recall = AsyncMock(side_effect=AssertionError("unexpected recall"))
    monkeypatch.setattr(retrieve_router, "_run_retrieval_chain", recall)
    response = client.post(
        URL,
        json=_body(
            scope="consolidated",
            currency="CNY",
            allowed_doc_ids=[str(DOC), str(uuid.UUID(int=2))],
        ),
    )

    assert response.status_code == 200, response.text
    assert "identity_ambiguous" in response.json()["data"]["reason_codes"]
    assert response.json()["data"]["answer_slots"] == []
    recall.assert_not_awaited()


def test_a_share_hybrid_rewrite_preserves_the_original_query_and_allowed_scope(client, monkeypatch):
    _install_stubs(
        monkeypatch,
        outcome=_text_outcome(),
        structured=StructuredHydration(items=(), dropped=(), requested=0),
    )
    monkeypatch.setattr(
        retrieve_router,
        "_deps",
        lambda _: replace(
            _fake_deps(),
            a_share_adaptive=True,
            a_share_rewrite=True,
        ),
    )
    hybrid = AsyncMock(return_value=_ok_fanout())
    monkeypatch.setattr(retrieve_router, "run_four_channels", hybrid)
    query = "收入何时确认"
    response = client.post(URL, json=_body(query=query))
    assert response.status_code == 200, response.text
    assert response.json()["data"]["query"] == query
    assert hybrid.await_args.kwargs["allowed_doc_ids"] == {DOC}
    assert hybrid.await_args.kwargs["query"] == query
    assert "确认时点" in hybrid.await_args.kwargs["lexical_query"]


# ---------------------------------------------------------------------------
# 参数与范围错误（422）
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "publish", "status", "sufficiency"),
    [
        ("off", False, None, "insufficient"),
        ("ok", False, "unique_native_cell", "insufficient"),
        ("ok", True, "unique_native_cell", "sufficient"),
        ("same_amount_other_cell", True, "multiple_source_rows", "insufficient"),
        ("other_amount", True, "conflicting_amounts", "conflicting"),
        ("wrong_digest", True, "scan_incomplete", "insufficient"),
        ("missing_page", True, "scan_incomplete", "insufficient"),
        ("prior_year", True, "period_outside_columns", "insufficient"),
    ],
)
async def test_native_statement_audit_and_publication(
    monkeypatch, mode, publish, status, sufficiency
):
    raw = native_report(mode)
    digest = "a" * 64 if mode == "wrong_digest" else sha256(raw).hexdigest()
    report = AShareReport(
        doc_id=DOC,
        sha256=digest,
        entity_id=_fact_view().entity_id,
        source_version=1,
        parser_version="test-parser-v1",
        locator_version="locator-v1",
        fiscal_year=2025,
        exchange_namespace="cn-sse",
        ticker="600001",
        official_report_ref="fixture-report",
        nonfinancial_industry_ref="fixture-industry",
    )
    _install_stubs(
        monkeypatch,
        outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
        structured=StructuredHydration(items=(), dropped=(), requested=0),
    )
    source = AsyncMock(return_value=raw)
    deps = replace(
        _fake_deps(),
        original_source=source,
        authorize_read=AsyncMock(),
        native_statement_audit_report=report if mode != "off" else None,
        native_statement_fallback=publish,
    )
    year = 2022 if mode == "prior_year" else 2025
    body = retrieve_router.RetrieveRequest(
        query=f"{year}年合并货币资金是多少",
        allowed_doc_ids=[DOC],
        entity_id=report.entity_id,
        metric_code="cash_and_equivalents",
        scope="consolidated",
        currency="CNY",
        period_end=date(year, 12, 31),
    )
    bundle = await retrieve_router.run_evidence_retrieval(
        deps, body=body, deadline=time.monotonic() + 12
    )
    assert bundle.sufficiency == sufficiency
    assert bool(bundle.answer_slots) is (sufficiency == "sufficient")
    if publish:
        assert bundle.ranking is None and not bundle.channel_diagnostics
    if bundle.answer_slots:
        (slot,) = bundle.answer_slots
        (item,) = bundle.items
        assert slot.value == Decimal("100.00") and slot.pair == "table/table_cell"
        assert item.evidence_id == slot.evidence_id
        cell = item.source_fragments[0]
        assert cell.quote == "100.00" and cell.document_hash == digest
        assert cell.locators[0].page_no == 2 and item.numeric_cell_locator.startswith("pdf:p2@")
    elif publish:
        assert not bundle.items
    receipt = bundle.manifest_ref.get("native_statement_audit")
    if status is None:
        assert receipt is None
        source.assert_not_awaited()
        return
    source.assert_awaited_once_with(DOC, digest)
    assert isinstance(receipt, dict) and receipt["status"] == status
    if status == "unique_native_cell":
        assert receipt["amount_locator"]["page_no"] == 2
        assert {"amount", "raw", "value"}.isdisjoint(receipt)
    else:
        assert "amount_locator" not in receipt
    if mode == "wrong_digest":
        assert receipt["reason"] == "source_digest_mismatch"


@pytest.mark.parametrize("mode", ["ok", "blank_amount", "known_conflict", "known_match"])
async def test_missing_yoy_facts_require_two_original_cells(monkeypatch, mode):
    raw = native_report("blank_amount" if mode == "blank_amount" else "ok")
    digest = sha256(raw).hexdigest()
    seed = _fact_view()
    report = AShareReport(
        doc_id=DOC,
        sha256=digest,
        entity_id=seed.entity_id,
        source_version=1,
        parser_version="test-parser-v1",
        locator_version="locator-v1",
        fiscal_year=2025,
        exchange_namespace="cn-sse",
        ticker="600001",
        official_report_ref="fixture-report",
        nonfinancial_industry_ref="fixture-industry",
    )
    known = ()
    if mode.startswith("known"):
        known = (
            ScopedFactView(
                replace(
                    seed,
                    metric_code="cash_and_equivalents",
                    period_type="point_in_time",
                    period_end=date(2025, 12, 31),
                    period_start=None,
                    unit="元",
                    scale=1,
                    currency="CNY",
                    value=Decimal("101" if mode == "known_conflict" else "100"),
                ),
                DOC,
                digest,
                source_version=1,
            ),
        )
    _install_stubs(
        monkeypatch,
        outcome=StructuredOutcome(RouteChannel.CALCULATION, ProbeReason.FACT_ABSENT, facts=known),
        structured=StructuredHydration(items=(), dropped=(), requested=0),
    )
    source = AsyncMock(return_value=raw)
    deps = replace(
        _fake_deps(),
        original_source=source,
        authorize_read=AsyncMock(),
        native_statement_audit_report=report,
        native_statement_fallback=True,
    )
    body = retrieve_router.RetrieveRequest(
        query="2025年合并货币资金同比增长率",
        allowed_doc_ids=[DOC],
        entity_id=report.entity_id,
        metric_code="cash_and_equivalents",
        scope="consolidated",
        currency="CNY",
        period_end=date(2025, 12, 31),
    )
    parsed = replace(retrieve_router._parse(body), a_share_annual_yoy=True)
    bundle = await retrieve_router.run_evidence_retrieval(
        deps,
        body=body,
        parsed=parsed,
        deadline=time.monotonic() + 12,
        prefer_current_report=True,
    )
    if mode not in {"ok", "known_match"}:
        assert bundle.sufficiency == ("conflicting" if mode == "known_conflict" else "insufficient")
        assert not bundle.answer_slots
        return
    assert bundle.sufficiency == "sufficient"
    source.assert_awaited_once_with(DOC, digest)
    wire = retrieve_router.bundle_to_model(bundle)
    (slot,) = wire.answer_slots
    calc = next(item for item in wire.items if item.evidence_id == slot.evidence_id)
    assert Decimal(slot.value) == Decimal(10) / Decimal(90)
    assert len(calc.input_evidence_ids) == 2 and not calc.input_fact_ids
    pair = _native_comparison_pair(wire, calc, "cash_and_equivalents", ANNUAL_YOY_FORMULA)
    assert pair is not None and [one.value for one in pair] == ["100.00", "90.00"]
    assert (
        _native_comparison_pair(
            wire,
            calc.model_copy(update={"value": "0"}),
            "cash_and_equivalents",
            ANNUAL_YOY_FORMULA,
        )
        is None
    )


class TestParameterErrors:
    def test_missing_allowed_doc_ids_is_422(self, client):
        response = client.post(URL, json={"query": "营业收入是多少"})
        assert response.status_code == 422
        payload = response.json()
        assert payload["code"] == "SYS_1001"
        assert payload["data"] is None
        assert payload["trace_id"]

    def test_empty_allowed_doc_ids_is_422(self, client):
        response = client.post(URL, json=_body(allowed_doc_ids=[]))
        assert response.status_code == 422
        assert response.json()["code"] == "SYS_1001"

    def test_missing_query_is_422(self, client):
        response = client.post(URL, json={"allowed_doc_ids": [str(DOC)]})
        assert response.status_code == 422
        assert response.json()["code"] == "SYS_1001"

    def test_nonexistent_documents_are_422(self, client, monkeypatch):
        _install_stubs(monkeypatch, outcome=_fact_outcome())

        async def _missing(_session, allowed):
            return tuple(sorted(set(allowed), key=str))

        monkeypatch.setattr(retrieve_router, "_missing_documents", _missing)
        response = client.post(URL, json=_body())
        assert response.status_code == 422
        payload = response.json()
        assert payload["code"] == "SYS_1001"
        assert payload["details"]["missing_doc_ids"] == [str(DOC)]


# ---------------------------------------------------------------------------
# 合法 200 结果
# ---------------------------------------------------------------------------


class TestSuccessResponses:
    def test_fact_query_bundle(self, client, monkeypatch):
        _install_stubs(monkeypatch, outcome=_fact_outcome())
        response = client.post(URL, json=_body())
        assert response.status_code == 200
        payload = response.json()
        assert payload["code"] == "OK"
        assert payload["message"] == "success"
        bundle = payload["data"]
        assert bundle["schema_version"] == "evidence-bundle-v1"
        assert bundle["route"] == "facts"
        assert bundle["sufficiency"] == "sufficient"
        assert bundle["retrieval_health"] == "normal"
        assert bundle["reason_codes"] == []
        assert len(bundle["answer_slots"]) == 1
        slot = bundle["answer_slots"][0]
        assert (slot["source_type"], slot["value_source_tier"]) == ("fact", "committed_fact")
        assert slot["value"] == "416161"
        assert slot["currency"] == "CNY"
        assert bundle["channel_diagnostics"] == []  # 直接事实题不调概率通道
        assert bundle["ranking"] is None
        # manifest：parser_version 未显式传入 → 按应用版本绑定 + warning
        assert bundle["manifest_ref"]["parser_version_binding"] == "app-version"
        assert any("parser_version" in w for w in bundle["warnings"])

    def test_explicit_parser_version_in_manifest(self, client, monkeypatch):
        _install_stubs(monkeypatch, outcome=_fact_outcome())
        response = client.post(
            URL,
            json=_body(
                manifest={"parser_version": "p1-layout-v3", "evaluation_schema_id": "eval-v1"}
            ),
        )
        assert response.status_code == 200
        bundle = response.json()["data"]
        assert bundle["manifest_ref"]["parser_version_binding"] == "explicit"
        assert bundle["manifest_ref"]["parser_version"] == "p1-layout-v3"
        assert bundle["warnings"] == []
        assert bundle["evaluation_schema_ref"]["schema_id"] == "eval-v1"
        item = bundle["items"][0]
        assert item["source_fragments"][0]["parser_version"] == "p1-layout-v3"

    def test_text_query_uncalibrated_is_insufficient(self, client, monkeypatch):
        _install_stubs(monkeypatch, outcome=_text_outcome())
        response = client.post(URL, json=_body(query="公司治理结构有什么风险"))
        assert response.status_code == 200
        bundle = response.json()["data"]
        assert bundle["route"] == "text_retrieval"
        assert bundle["sufficiency"] == "insufficient"
        assert bundle["reason_codes"] == ["score_uncalibrated"]
        assert bundle["retrieval_health"] == "normal"
        assert bundle["items"][0]["source_type"] == "narrative"

    def test_text_query_calibrated_is_sufficient(self, client, monkeypatch):
        from app.rag import evaluation as ev

        registry = ev.CalibrationRegistry()
        registry.register(
            ev.ScoreCalibration(
                scoring_path="rerank",
                min_relevant_score=0.5,
                model="fake-rerank",
                config_ref={"rrf_k": 60, "deliver_top_n": 8},
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        _install_stubs(monkeypatch, outcome=_text_outcome())
        response = client.post(URL, json=_body(query="公司治理结构有什么风险"))
        assert response.status_code == 200
        bundle = response.json()["data"]
        assert bundle["sufficiency"] == "sufficient"
        assert bundle["ranking"]["calibration_ref"] is not None
        assert bundle["ranking"]["scoring_path"] == "rerank"

    def test_ambiguous_returns_candidates_without_answer_slot(self, client, monkeypatch):
        outcome = StructuredOutcome(
            channel=RouteChannel.CLARIFY,
            reason=ProbeReason.AMBIGUOUS_IDENTITY,
            candidates=("scope=parent value=1", "scope=consolidated value=2"),
            reason_detail="多个合法事实（口径身份不完整），不擅自补默认口径",
        )
        _install_stubs(monkeypatch, outcome=outcome)
        response = client.post(URL, json=_body())
        assert response.status_code == 200
        bundle = response.json()["data"]
        assert bundle["sufficiency"] == "ambiguous"
        assert bundle["answer_slots"] == []
        assert "identity_ambiguous" in bundle["reason_codes"]


# ---------------------------------------------------------------------------
# 失败出口（502 / 503）
# ---------------------------------------------------------------------------


class TestFailureResponses:
    def test_embedding_model_mismatch_is_502_not_retryable(self, client, monkeypatch):
        fanout = FanoutResult(
            runs=(
                ChannelRun(channel="narrative_lexical", status="ok", candidates=(), requested=40),
                ChannelRun(
                    channel="narrative_vector",
                    status="failed",
                    error="缺模型 bge-m3 的向量",
                    reason_code="embedding_model_mismatch",
                    requested=40,
                ),
                ChannelRun(channel="table_lexical", status="ok", candidates=(), requested=30),
                ChannelRun(
                    channel="table_vector",
                    status="failed",
                    error="缺模型 bge-m3 的向量",
                    reason_code="embedding_model_mismatch",
                    requested=30,
                ),
            ),
            embedding_shared=False,
        )
        _install_stubs(monkeypatch, outcome=_text_outcome(), fanout=fanout)
        response = client.post(URL, json=_body(query="风险提示"))
        assert response.status_code == 502
        payload = response.json()
        assert payload["code"] == "INF_2008"
        assert payload["data"] is None
        assert len(payload["details"]["channels"]) == 2

    def test_all_channels_failed_is_503_db(self, client, monkeypatch):
        _install_stubs(monkeypatch, outcome=_text_outcome(), fanout=_failed_fanout())
        response = client.post(URL, json=_body(query="风险提示"))
        assert response.status_code == 503
        payload = response.json()
        assert payload["code"] == "INF_2001"  # 含词法失败 → 数据库不可用
        assert payload["data"] is None

    def test_vector_failure_with_ok_lexical_is_degraded_200(self, client, monkeypatch):
        fanout = FanoutResult(
            runs=(
                ChannelRun(channel="narrative_lexical", status="ok", candidates=(), requested=40),
                ChannelRun(channel="table_lexical", status="ok", candidates=(), requested=30),
                ChannelRun(
                    channel="narrative_vector",
                    status="failed",
                    error="embedding down",
                    reason_code="embedding_unavailable",
                    requested=40,
                ),
                ChannelRun(
                    channel="table_vector",
                    status="failed",
                    error="embedding down",
                    reason_code="embedding_unavailable",
                    requested=30,
                ),
            ),
            embedding_shared=False,
        )
        _install_stubs(monkeypatch, outcome=_text_outcome(), fanout=fanout)
        response = client.post(URL, json=_body(query="风险提示"))
        assert response.status_code == 200
        bundle = response.json()["data"]
        assert bundle["retrieval_health"] == "degraded"
        assert bundle["sufficiency"] == "insufficient"


def test_request_model_rejects_bad_scope(client, monkeypatch):
    _install_stubs(monkeypatch, outcome=_fact_outcome())
    response = client.post(URL, json=_body(scope="segment"))
    assert response.status_code == 422


class TestDependencyNotReady:
    """数据库未就绪必须报 INF_2001，不能报 SYS_1001。

    `SYS_1001` 的对外约定是"调用方改输入就能好"；而这里是后端没连上库，
    调用方改什么请求都没用。错误码的类别决定调用方与监控的动作——
    INF_2xxx 该稍后重试，SYS_1001 该修请求（errors/codes.py 的分段表）。
    """

    def test_retrieve_without_engine_is_503_inf(self, tmp_path):
        app = build_app(tmp_path, registry=make_registry())
        # 模拟应用未初始化数据库引擎（resources 缺失 / engine 为 None）
        app.state.resources = None
        response = TestClient(app).post(URL, json=_body())
        assert response.status_code == 503
        payload = response.json()
        assert payload["code"] == "INF_2001"
        assert payload["trace_id"]
        assert "数据库" in payload["message"]


class TestRerankDegradationIsVisible:
    """rerank 降级的原因码必须出现在对外 Bundle 里（ADR-0029 §6）。"""

    def test_degraded_rerank_reports_reason_code(self, client, monkeypatch):
        # 文本路由才会走四路 + rerank（事实题按设计不调概率通道）
        _install_stubs(monkeypatch, outcome=_text_outcome())

        rrf = fuse_channels(
            {
                "narrative_lexical": [
                    RankedCandidate(
                        chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"
                    )
                ]
            },
            top_n=100,
        )
        degraded_chain = build_ranking_chain(
            rrf, query="q", rerank_items=None, degraded=True, reason_code="rerank_timeout"
        )
        degraded = RerankStageResult(
            chain=degraded_chain,
            skipped=False,
            requested_top_n=1,
            returned=0,
            error="rerank 外调超出子预算",
        )

        async def _rerank(*_args, **_kwargs):
            return degraded

        monkeypatch.setattr(retrieve_router, "_run_rerank", _rerank)
        response = client.post(URL, json=_body())
        assert response.status_code == 200
        ranking = response.json()["data"]["ranking"]
        assert ranking["rerank_reason_code"] == "rerank_timeout"
        assert ranking["rerank_error"] == "rerank 外调超出子预算"
        assert ranking["scoring_source"] == "rrf"
