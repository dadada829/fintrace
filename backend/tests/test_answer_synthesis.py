"""M2 隔离工程回归；模拟供应商输出，不作为独立质量评测。"""

import asyncio
import json
import time
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from app.answer import generation, service
from app.answer.contracts import ClaimDraft, Verification
from app.answer.grounding import GroundingUnavailableError, build_grounding
from app.answer.validation import (
    DraftRejectedError,
    _has_numeric_expression,
    validate_draft,
    validate_verification,
)
from app.api.product_budget import BudgetSender
from app.api.product_quotes import coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.routers.upload_product import render_answer
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.config.models import AnswerSynthesisSection, ConfigFile, IngestSection
from app.rag.hydration import normalize_quote, quote_hash
from tests.conftest import make_env
from tests.test_answer_presentation import _case, _source_db
from tests.test_upload_product_contracts import bundle


def text_case():
    item, _ = _case("narrative", None, None, None, None, None)
    fragment = item["source_fragments"][0]
    fragment["quote"] = "Revenue is recognized when control transfers to the customer."
    fragment["quote_normalized"] = normalize_quote(fragment["quote"])
    fragment["quote_hash"] = quote_hash(fragment["quote_normalized"])
    model = bundle(
        query="公司如何确认收入？",
        intent="text_evidence",
        route="text_retrieval",
        sufficiency="sufficient",
        text_coverage="complete",
        gaps=[],
        items=[item],
        requirements=[{"kind": "text_support", "detail": "收入确认条件", "satisfied": True}],
        ranking={
            "pre_rerank_total": 1,
            "pre_rerank_truncated": 0,
            "rerank_requested": 1,
            "rerank_returned": 1,
            "delivered": 1,
            "dropped": 0,
            "scoring_path": "rerank",
            "scoring_source": "rerank",
            "calibration_ref": "isolated-synthetic-fixture",
        },
    )
    options = tuple(coverage_quote_options(model))
    decision = parse_quote_decision(
        {
            "ids": ["quote-0-0"],
            "complete": True,
            "missing": [],
            "support": [{"id": "quote-0-0", "quote": fragment["quote"]}],
        },
        {option.option_id: option.fragment.quote for option in options},
        sent_options=options,
    )
    return model, decision


def manager_for(**changes):
    ingest = IngestSection(
        product_models_enabled=True,
        product_billing_reference="isolated-fixture",
        product_llm_input_price_per_million="1.5",
        product_llm_output_price_per_million="6",
        indexing_total_budget="10",
    )
    manager = ConfigManager(make_env(), file_config=ConfigFile(ingest=ingest))
    settings = {
        "enabled": True,
        "text_evidence_enabled": True,
        "request_budget_cny": "1",
        "model": manager.llm_model,
        "provider": manager.llm_base_url,
        "billing_reference": ingest.product_billing_reference,
    }
    settings.update(changes)
    manager.file.answer_synthesis = AnswerSynthesisSection(**settings)
    return manager


def draft_payload():
    return {
        "claims": [
            {
                "id": "C01",
                "type": "disclosed_fact",
                "text_template": "公司在控制权转移给客户时确认收入。",
                "quote_refs": ["quote-0-0"],
                "numeric_refs": [],
                "requirement_refs": ["R01"],
                "derivation_ref": None,
                "limitation_ref": None,
            }
        ]
    }


def verification_payload():
    return {
        "claims": [{"claim_id": "C01", "status": "supported"}],
        "requirements": [{"requirement_ref": "R01", "claim_ids": ["C01"], "status": "complete"}],
        "limitations_preserved": True,
    }


def fake_provider(monkeypatch, *, draft=None, verdict=None, fail_at=None, failure=None):
    calls = []

    class Sender(BudgetSender):
        def bind(self, url, body):
            async def send(client, *, headers):
                self.request_budget.reserve(self.role, self.bound(body)[0])
                calls.append((self.role, deepcopy(body)))
                self.call_ids.append(f"isolated-call-{len(calls)}")
                if self.role == fail_at:
                    raise failure
                payload = (
                    (draft or draft_payload())
                    if self.role == "answer_generation"
                    else (verdict or verification_payload())
                )
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", url),
                    json={
                        "choices": [
                            {"finish_reason": "stop", "message": {"content": json.dumps(payload)}}
                        ]
                    },
                )

            return send

    monkeypatch.setattr(generation, "BudgetSender", Sender)
    return calls


async def run_case(manager, model=None, decision=None, *, deadline=None):
    if model is None:
        model, decision = text_case()
    baseline = render_answer(model, decision.ids)
    doc_id = UUID(model.items[0].source_fragments[0].doc_id)
    result = await service.synthesize_answer(
        model,
        baseline,
        decision,
        lambda: _source_db((doc_id, "a" * 64, 1, "报告.html")),
        {doc_id},
        manager=manager,
        principal="fixture",
        deadline=deadline or time.monotonic() + 5,
    )
    return result, baseline


async def test_delivers_only_verified_answer_and_keeps_bundle_and_citations(monkeypatch):
    calls = fake_provider(monkeypatch)
    model, decision = text_case()
    before = model.model_dump(mode="json")
    result, baseline = await run_case(manager_for(), model, decision)
    assert result["answer_mode"] == "grounded_generation"
    assert result["synthesis_status"] == "succeeded"
    assert result["answer"] == "\n".join(segment["text"] for segment in result["segments"])
    assert result["citations"] == baseline["citations"]
    assert result["evidence"] == before == model.model_dump(mode="json")
    assert result["sources"][0]["quote_ref"] == "quote-0-0"
    assert [role for role, _ in calls] == ["answer_generation", "answer_verification"]
    verification_input = json.loads(calls[1][1]["messages"][1]["content"])
    assert verification_input["rendered_answer"] == result["answer"]
    assert result["synthesis"]["validated"]
    assert all(step["call_ids"] for step in result["synthesis"]["calls"])


@pytest.mark.parametrize(
    "state",
    [
        "insufficient",
        "conflicting",
        "ambiguous",
        "failed",
        "coverage",
        "unmet",
        "composite",
        "uncalibrated",
        "scoring_path",
        "slots",
    ],
)
async def test_ineligible_evidence_never_calls_model(monkeypatch, state):
    calls = fake_provider(monkeypatch)
    model, decision = text_case()
    if state in {"insufficient", "conflicting", "ambiguous"}:
        model.sufficiency = state
    elif state == "failed":
        model.retrieval_health = "failed"
    elif state == "coverage":
        model.text_coverage = "incomplete"
    elif state == "unmet":
        model.requirements[0].satisfied = False
    elif state == "composite":
        model.route = "composite"
    elif state == "uncalibrated":
        model.ranking.calibration_ref = None
    elif state == "scoring_path":
        model.ranking.scoring_path = "lexical"
    else:
        from app.api.schemas.retrieve import AnswerSlotModel

        model.answer_slots = [
            AnswerSlotModel(
                evidence_id="e1",
                source_type="fact",
                value_source_tier="committed_fact",
                value="1",
                unit="USD",
                scale=1,
                currency="USD",
            )
        ]
    result, baseline = await run_case(manager_for(), model, decision)
    assert result["answer"] == baseline["answer"] and not calls
    assert result["synthesis_status"] == "skipped_evidence"


@pytest.mark.parametrize(
    "settings,status",
    [
        ({"enabled": False}, None),
        ({"text_evidence_enabled": False}, "disabled"),
        ({"request_budget_cny": None}, "skipped_budget"),
        ({"request_budget_cny": ".000001"}, "skipped_budget"),
        ({"model": "not-the-runtime-model"}, "skipped_evidence"),
    ],
)
async def test_disabled_unregistered_and_budget_paths_do_not_send(monkeypatch, settings, status):
    calls = fake_provider(monkeypatch)
    result, baseline = await run_case(manager_for(**settings))
    assert result["answer"] == baseline["answer"] and not calls
    if status:
        assert result["synthesis_status"] == status
    else:
        assert result == baseline


@pytest.mark.parametrize(
    "change", ["unsupported", "unknown", "missing_claim", "missing_requirement", "limitations"]
)
async def test_semantic_rejection_returns_original_atomically(monkeypatch, change):
    verdict = verification_payload()
    if change in {"unsupported", "unknown"}:
        verdict["claims"][0]["status"] = change
    elif change == "missing_claim":
        verdict["claims"][0]["claim_id"] = "C02"
    elif change == "missing_requirement":
        verdict["requirements"][0]["requirement_ref"] = "R02"
    else:
        verdict["limitations_preserved"] = False
    calls = fake_provider(monkeypatch, verdict=verdict)
    result, baseline = await run_case(manager_for())
    assert result["synthesis_status"] == "failed"
    assert result["answer"] == baseline["answer"] and len(calls) == 2
    assert result["health"] == baseline["health"]


@pytest.mark.parametrize(
    "text",
    [
        "收入增长12%。",
        "收入增长１２％。",
        "收入增加三倍。",
        "收入增加Ⅻ倍。",
        "收入增加²倍。",
        "收入增加 two percent。",
        "收入减半。",
        "公司在2026年确认收入。",
        "{{N01}}",
        "<b>收入</b>",
        "见 https://example.com。",
    ],
)
async def test_unbound_numbers_and_non_plain_text_rejected_before_verifier(monkeypatch, text):
    draft = draft_payload()
    draft["claims"][0]["text_template"] = text
    calls = fake_provider(monkeypatch, draft=draft)
    result, baseline = await run_case(manager_for())
    assert result["synthesis_status"] == "failed" and len(calls) == 1
    assert result["answer"] == baseline["answer"]


@pytest.mark.parametrize(
    "text",
    [
        "公司一般在控制权转移时确认收入。",
        "公司一致采用收入确认政策。",
        "公司在满足条件时一并确认收入。",
        "公司在销售时计提保修所需零件的预计成本。",
        "预计维修成本包括零部件和零配件。",
        "该政策适用于零售业务。",
        "公司在某一时点确认收入。",
        "公司在同一时点转移控制权。",
        "该类服务是唯一随时间确认收入的业务。",
        "公司无合理预期收回金融资产全部或其一部分时核销。",
        "公司预计收回一部分金融资产。",
    ],
)
async def test_non_numeric_chinese_words_can_be_semantically_verified(monkeypatch, text):
    draft = draft_payload()
    draft["claims"][0]["text_template"] = text
    calls = fake_provider(monkeypatch, draft=draft)
    result, _ = await run_case(manager_for())
    assert result["synthesis_status"] == "succeeded" and len(calls) == 2


@pytest.mark.parametrize(
    ("text", "numeric"),
    [
        ("从一个第三方配送中心运至另一第三方配送中心。", False),
        ("使用完工百分比衡量履约进度。", False),
        ("合同存续期间任一时点按已发生成本比例计量进度。", False),
        ("任意一时点均适用该披露的确认政策。", False),
        ("折扣在销售发生的同一期间冲减净销售额。", False),
        ("抵减额应在同一报告期间记录。", False),
        ("同一会计期间返还十万美元。", True),
        ("任一时点累计收入为百分之四十。", True),
        ("第一时点适用该确认政策。", True),
        ("归属于三个第三方配送中心。", True),
        ("只有一个第三方配送中心承担退货。", True),
        ("第三方合计有十家公司。", True),
        ("使用完工百分比百分之五。", True),
        ("完工百分比为百分之一百。", True),
        ("完工百分比为１００％。", True),
    ],
)
def test_disclosure_terms_preserve_the_numeric_boundary(text, numeric):
    assert _has_numeric_expression(text, disclosure_only=True) is numeric


@pytest.mark.parametrize(
    "text",
    [
        "一般摊销四年。",
        "一致使用 twenty years。",
        "统一增长３％。",
        "零件共五件。",
        "零售收入为零。",
        "计入一个组成部分。",
        "这是其中之一。",
        "同一时点计入一百元。",
        "控制权由一项或多项条件表明。",
        "这是第一部分。",
        "这是第 一部分。",
        "这是第\u3000一部分。",
        "这是十一部分。",
        "这是其一部分之一。",
        "一部分共三项。",
        "这是唯一五类成本。",
    ],
)
async def test_lexical_words_do_not_exempt_accompanying_numbers(monkeypatch, text):
    draft = draft_payload()
    draft["claims"][0]["text_template"] = text
    calls = fake_provider(monkeypatch, draft=draft)
    result, baseline = await run_case(manager_for())
    assert result["synthesis_status"] == "failed" and len(calls) == 1
    assert result["answer"] == baseline["answer"]


@pytest.mark.parametrize(
    "defect", ["unknown_quote", "duplicate_claim", "extra_field", "derivation", "unmapped"]
)
async def test_claim_contract_rejection_does_not_invoke_verifier(monkeypatch, defect):
    draft = draft_payload()
    claim = draft["claims"][0]
    if defect == "unknown_quote":
        claim["quote_refs"] = ["e1"]
    elif defect == "duplicate_claim":
        draft["claims"].append(deepcopy(claim))
    elif defect == "extra_field":
        claim["ignored"] = True
    elif defect == "derivation":
        claim["derivation_ref"] = "D01"
    else:
        claim["requirement_refs"] = []
    calls = fake_provider(monkeypatch, draft=draft)
    result, baseline = await run_case(manager_for())
    assert result["synthesis_status"] == "failed" and len(calls) == 1
    assert result["answer"] == baseline["answer"]


async def test_deadline_expiration_and_cancellation(monkeypatch):
    calls = fake_provider(monkeypatch)
    result, baseline = await run_case(manager_for(), deadline=time.monotonic() - 1)
    assert result["synthesis_status"] == "skipped_deadline" and not calls
    assert result["answer"] == baseline["answer"]
    fake_provider(monkeypatch, fail_at="answer_generation", failure=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await run_case(manager_for())


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("fixture"), ValueError("broken-code")])
async def test_provider_failure_falls_back_but_programming_error_propagates(monkeypatch, failure):
    calls = fake_provider(monkeypatch, fail_at="answer_verification", failure=failure)
    if isinstance(failure, ValueError):
        with pytest.raises(ValueError, match="broken-code"):
            await run_case(manager_for())
    else:
        result, baseline = await run_case(manager_for())
        assert result["synthesis_status"] == "failed" and result["answer"] == baseline["answer"]
    assert len(calls) == 2


async def test_second_step_budget_exhaustion_keeps_original_and_first_call(monkeypatch):
    calls = fake_provider(monkeypatch)
    result, baseline = await run_case(manager_for(request_budget_cny=".15"))
    assert result["synthesis_status"] == "skipped_budget" and len(calls) == 1
    assert result["answer"] == baseline["answer"]
    assert Decimal(result["synthesis"]["request_reserved_cny"]) > 0


async def test_context_capacity_stops_without_silently_truncating(monkeypatch):
    calls = fake_provider(monkeypatch)
    model, decision = text_case()
    fragment = model.items[0].source_fragments[0]
    fragment.quote = "x" * 64000
    fragment.quote_normalized = normalize_quote(fragment.quote)
    fragment.quote_hash = quote_hash(fragment.quote_normalized)
    options = tuple(coverage_quote_options(model))
    decision = replace(decision, sent_options=options, witnesses=(("quote-0-0", "x"),))
    result, baseline = await run_case(manager_for(), model, decision)
    assert result["synthesis"]["reason_code"] == "context_capacity" and not calls
    assert result["answer"] == baseline["answer"]


async def test_degraded_retrieval_preserves_server_limitations(monkeypatch):
    fake_provider(monkeypatch)
    model, decision = text_case()
    model.retrieval_health = "degraded"
    model.warnings = ["正文向量通道超时"]
    result, _ = await run_case(manager_for(), model, decision)
    assert result["synthesis_status"] == "succeeded" and result["health"] == "degraded"
    assert "正文向量通道超时" in result["answer"] and "检索存在降级" in result["answer"]


async def test_invalid_document_version_removes_citations_before_generation(monkeypatch):
    calls = fake_provider(monkeypatch)
    model, decision = text_case()
    model.items[0].source_fragments[0].source_version = 2
    result, _ = await run_case(manager_for(), model, decision)
    assert result["answer_mode"] == "fallback" and result["citations"] == [] and not calls


def test_grounding_cannot_use_unchecked_or_changed_fragments():
    model, decision = text_case()
    baseline = render_answer(model, decision.ids)
    sources = [{"source_ref": "S1"}]
    context = build_grounding(model, decision, baseline["citations"], sources)
    assert context.quotes[0].quote_ref == "quote-0-0"
    for invalid in (replace(decision, sent_options=()), replace(decision, witnesses=())):
        with pytest.raises(GroundingUnavailableError):
            build_grounding(model, invalid, baseline["citations"], sources)
    model.items[0].source_fragments[0].quote += " Different text."
    with pytest.raises(GroundingUnavailableError):
        build_grounding(model, decision, baseline["citations"], sources)


def test_verifier_requirement_mapping_must_match_its_own_claims():
    model, decision = text_case()
    baseline = render_answer(model, decision.ids)
    context = build_grounding(model, decision, baseline["citations"], [{"source_ref": "S1"}])
    draft = ClaimDraft.model_validate(draft_payload())
    validate_draft(draft, context, max_claims=6, max_claim_chars=600)
    verdict = verification_payload()
    verdict["requirements"][0]["claim_ids"] = ["C02"]
    with pytest.raises(DraftRejectedError):
        validate_verification(draft, context, Verification.model_validate(verdict))


@pytest.mark.parametrize(
    "settings",
    [
        {"max_generation_calls": 2},
        {"max_verification_calls": 0},
        {"max_output_tokens": 2048},
        {"request_budget_cny": "NaN"},
        {"model": "unbound"},
    ],
)
def test_config_rejects_unsupported_capacity_or_partial_registration(settings):
    with pytest.raises(ValidationError):
        AnswerSynthesisSection(**settings)


async def test_answers_route_uses_one_deadline_and_closed_flag_restores_baseline(monkeypatch):
    from contextlib import asynccontextmanager

    model, decision = text_case()
    doc_id = UUID(model.items[0].source_fragments[0].doc_id)
    session = SimpleNamespace(
        execute=AsyncMock(), scalar=AsyncMock(return_value=0), add=Mock(), commit=AsyncMock()
    )

    @asynccontextmanager
    async def factory():
        yield session

    manager = manager_for()
    # 路由接线检查隔离检索客户端；合成开关由真实配置控制。
    manager.file.ingest.product_models_enabled = False
    manager.file.answer_presentation.enabled = False
    deadlines = []

    async def retrieval_call(deps, *, body, deadline, parsed=None):
        deadlines.append(deadline)
        return object()

    async def selection(request, model, principal, *, deadline, request_budget, guard=None):
        assert deadline == deadlines[0]
        assert request_budget.deadline == deadline
        return decision

    async def synthesis(model, baseline, decision, factory, allowed, **kwargs):
        assert kwargs["deadline"] == deadlines[0]
        return {**baseline, "answer": "verified-fixture"}

    monkeypatch.setattr(retrieve, "_deps", lambda _: retrieve.RetrievalDeps(factory, None, None))
    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieval_call)
    monkeypatch.setattr(retrieve, "bundle_to_model", lambda _: model)
    monkeypatch.setattr(upload_product, "bundle_exit", lambda _: None)
    monkeypatch.setattr(upload_product, "select_quotes", selection)
    monkeypatch.setattr(upload_product, "synthesize_answer", synthesis)
    request = SimpleNamespace(
        state=SimpleNamespace(product_principal="fixture", allowed_doc_ids={doc_id}),
        app=SimpleNamespace(
            state=SimpleNamespace(config=manager, ingest=SimpleNamespace(factory=factory))
        ),
    )
    body = RetrieveRequest(query=model.query, allowed_doc_ids=[doc_id], entity_name="fixture")
    result = await upload_product.answer(request, body)
    assert result["answer"] == "verified-fixture"
    deadlines.clear()
    manager.file.answer_synthesis.enabled = False
    baseline = await upload_product.answer(request, body)
    assert baseline == render_answer(model, decision.ids)
