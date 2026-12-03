"""Same-report supplement through the existing answer and coverage flow."""

import asyncio
import logging
import time
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from unittest.mock import AsyncMock
from uuid import UUID

import pymupdf
import pytest

from app.answer.disclosure_supplement import (
    _adjacent_lines,
    _classification_condition,
    _initial_measurement,
)
from app.answer.planner import DisclosureAspect, DisclosureQuestion, has_disclosure_aspect_cue
from app.api.product_budget import RequestModelBudget
from app.api.product_quotes import coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import SourceLocatorModel
from app.errors import ForbiddenError
from app.rag.hydration import normalize_quote, quote_hash
from app.rag.original_pdf import OriginalPdfRegion
from tests.test_answer_a_share import _scope
from tests.test_answer_composite import _case_request
from tests.test_answer_synthesis import draft_payload, fake_provider, verification_payload

_TIMING = "安装合同在客户验收时确认收入。"
_METHOD = "安装合同按约定的交易价格计量。"
_TOPIC = "同一份报告内安装合同的收入确认时点和计量方法是什么"
_REFS = ("R01.topic", "R01.recognition_timing", "R01.measurement_method")


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("成本仅包括满足资本化条件的时点至无形资产达到预定用途前发生的支出。", False),
        ("本集团在履行了合同中的履约义务，即在客户取得相关商品或服务控制权时确认收入。", True),
        ("买断销售在货物发出并经客户签收后确认收入；", True),
        ("货物实际交付时确认销售收入的实现。", True),
        ("安装合同在客户验收时确认收入。", True),
        ("工程验收时确认相关固定资产。", False),
        ("履约义务尚未完成。相关资产在批准后确认。", False),
    ],
)
def test_recognition_timing_cue_requires_related_wording(quote, expected):
    assert has_disclosure_aspect_cue(DisclosureAspect.RECOGNITION_TIMING, quote) is expected


def test_classification_cue_requires_a_condition_for_the_named_category():
    result = _classification_condition("协议构成租赁的适用条件是什么")
    assert result is not None
    category, condition = result
    assert category == "租赁"
    assert condition.search("如果协议以对价换取已识别资产的使用控制权，则该协议构成租赁。")
    assert not condition.search("如满足下列条件的，作为预计负债。租赁负债按现值计量。")
    assert not condition.search("如果资产符合相关条件，则确认为租赁资产。")
    assert _classification_condition("租赁政策的适用条件是什么") is None


def test_separated_applicability_wording_keeps_the_typed_requirement():
    query = "借款费用适用资本化的条件是什么，核算时如何计量"
    assert DisclosureQuestion.parse(query).aspects == (
        DisclosureAspect.TOPIC,
        DisclosureAspect.MEASUREMENT_METHOD,
        DisclosureAspect.APPLICABILITY,
    )


def test_classification_cue_recognizes_an_explicit_limit_for_the_named_category():
    result = _classification_condition("可抵扣暂时性差异列为递延所得税资产的适用条件是什么")
    assert result is not None
    _, condition = result
    assert condition.search("确认递延所得税资产，以以后期间预计可获得的应纳税所得额为限。")
    assert not condition.search("确认递延所得税负债，以预期清偿金额为限。")
    assert not condition.search("不确认递延所得税资产，以后续复核结果为限。")


def test_initial_measurement_requires_a_policy_for_the_requested_category():
    question = "产品保修列为预计负债的适用条件是什么，预计负债初始计量方法是什么"
    classification = _classification_condition(question)
    assert classification is not None
    category, condition = classification
    assert condition.search("如保修义务需要未来提供劳务且金额能够可靠计量的，确认为预计负债。")
    measurement = _initial_measurement(question, category)
    assert measurement is not None
    assert measurement.search("预计负债按履行现时义务所需支出的最佳估计数进行初始计量。")
    assert not measurement.search("预计负债的余额列示如下。其他资产按公允价值初始计量。")
    assert _initial_measurement("后续计量方法是什么", category) is None


def test_direct_policy_question_keeps_classification_and_initial_measurement():
    query = "同一份报告里，公司如何认定融资租赁，又如何初始计量融资租赁负债"
    assert DisclosureQuestion.parse(query).aspects == (
        DisclosureAspect.TOPIC,
        DisclosureAspect.MEASUREMENT_METHOD,
        DisclosureAspect.APPLICABILITY,
    )
    classification = _classification_condition(query)
    assert classification is not None
    category, condition = classification
    assert category == "融资租赁"
    assert condition.search("如果转移了所有权的主要风险和报酬，则合同为融资租赁。")
    measurement = _initial_measurement(query, category)
    assert measurement is not None
    assert measurement.search("融资租赁负债按未支付款项的现值进行初始计量。")
    assert not measurement.search("融资租赁资产按成本进行初始计量。")


def test_native_condition_can_join_aligned_lines_from_more_open_layout():
    first = OriginalPdfRegion(1, (60, 100, 500, 110), "如果", "line", 1)
    second = OriginalPdfRegion(1, (60, 123, 410, 133), "则该合同", "line", 2)
    assert _adjacent_lines(first, second)
    assert not _adjacent_lines(first, replace(second, bbox=(185, 123, 410, 133)))
    assert not _adjacent_lines(first, replace(second, bbox=(60, 140, 410, 150)))
    assert not _adjacent_lines(first, replace(second, page_no=2))


def _pdf(method: str) -> bytes:
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 80), _TIMING, fontname="china-s")
        doc.new_page().insert_text((50, 80), method, fontname="china-s")
        doc.new_page().insert_text((50, 80), _METHOD, fontname="china-s")
        return doc.tobytes()


@pytest.mark.parametrize(
    ("mode", "receipt_reason", "reads"),
    [
        ("off", None, 0),
        ("verified", "verified_progress", 1),
        ("semantic_gap", "no_verified_progress", 1),
        ("semantic_conflict", "no_verified_progress", 1),
        ("out_of_window", "no_new_candidate", 1),
        ("duplicate", "no_actionable_gap", 0),
        ("budget", "request_budget", 0),
        ("conflict", "source_identity_conflict", 1),
        ("missing_original", "source_unavailable", 1),
        ("revoked", None, 1),
        ("cancelled", None, 1),
    ],
)
async def test_bounded_supplement_uses_original_report_and_one_selector(
    monkeypatch, caplog, mode, receipt_reason, reads
):
    monkeypatch.setattr("app.answer.service.verify_native_citations", AsyncMock(return_value=True))
    case = _case_request(monkeypatch, disclosure=_TOPIC)
    case.text.query = _TOPIC
    profile, _ = _scope()
    case.manager.file.answer_synthesis.a_share_profile = profile.model_copy(
        update={
            "requirement_coverage_enabled": True,
            "gap_retrieval_enabled": mode != "off",
            "metric_codes": profile.metric_codes | {"total_revenue"},
        }
    )
    raw = _pdf(_TIMING if mode == "out_of_window" else _METHOD)
    digest = sha256(raw).hexdigest()
    final_anchor = case.numeric.items[0].source_fragments[0]
    final_anchor.document_hash = digest
    doc_id = UUID(final_anchor.doc_id)
    case.session.execute.return_value = {(doc_id, digest, final_anchor.source_version, "报告.pdf")}
    primary = case.text.items[0].source_fragments[0]
    primary.document_hash = digest
    primary.locators = [SourceLocatorModel(page_no=1, bbox=[45, 60, 400, 95])]
    primary.quote = _TIMING + (_METHOD if mode == "duplicate" else "")
    primary.quote_normalized = normalize_quote(primary.quote)
    primary.quote_hash = quote_hash(primary.quote_normalized)

    read_guards = []

    async def guard(_, step):
        if step == "profile_read":
            read_guards.append(step)
            if mode == "revoked" and len(read_guards) == 2:
                raise ForbiddenError("测试：原件读取后权限变化")

    original_data = (
        None if mode == "missing_original" else _pdf("其他原件") if mode == "conflict" else raw
    )
    loader = AsyncMock(return_value=original_data)
    if mode == "cancelled":
        loader.side_effect = asyncio.CancelledError()
    original_deps = retrieve._deps
    monkeypatch.setattr(
        retrieve, "_deps", lambda request: replace(original_deps(request), original_source=loader)
    )
    parsed = retrieve._parse(case.body)
    monkeypatch.setattr(upload_product, "_profile_query", AsyncMock(return_value=(parsed, guard)))
    if mode == "budget":
        monkeypatch.setattr(
            RequestModelBudget, "reserve_disclosure_supplement", lambda _: "request_budget"
        )

    selections = []

    async def choose(request, bundle, principal, *, requirement, **kwargs):
        selections.append(bundle)
        options = tuple(coverage_quote_options(bundle, disclosure_only=True))
        quotes = {option.option_id: option.fragment.quote for option in options}
        ref = options[0].option_id
        ok = mode == "verified"
        method_ref = "quote-1-0"
        support = [{"id": ref, "quote": _TIMING, "aspect": aspect} for aspect in _REFS[:2]]
        aspects = [{"ref": aspect, "status": "covered", "reason": None} for aspect in _REFS]
        if ok:
            assert quotes[method_ref] == _METHOD
            support.append({"id": method_ref, "quote": _METHOD, "aspect": _REFS[-1]})
        else:
            reason = "evidence_conflict" if mode == "semantic_conflict" else "scope_mismatch"
            aspects[-1].update(status="missing", reason=reason)
        return parse_quote_decision(
            {
                "ids": [ref, method_ref] if ok else [ref],
                "complete": ok,
                "missing": [] if ok else [reason],
                "support": support,
                "aspects": aspects,
            },
            quotes,
            sent_options=options,
            required_aspects=requirement.aspect_refs,
        )

    monkeypatch.setattr(upload_product, "select_quotes", choose)
    draft = draft_payload()
    claim = draft["claims"][0]
    claim.update(text_template=_TIMING, requirement_refs=list(_REFS[:2]))
    draft["claims"].append(
        {
            **claim,
            "id": "C02",
            "text_template": _METHOD,
            "quote_refs": ["quote-1-0"],
            "requirement_refs": [_REFS[-1]],
        }
    )
    verification = verification_payload()
    verification["claims"].append({"claim_id": "C02", "status": "supported"})
    verification["requirements"] = [
        {"requirement_ref": aspect, "claim_ids": [claim_id], "status": "complete"}
        for aspect, claim_id in zip(_REFS, ("C01", "C01", "C02"), strict=True)
    ]
    calls = fake_provider(monkeypatch, draft=draft, verdict=verification)
    caplog.set_level(logging.INFO, logger="app.answer.requirement_diagnostics")
    if mode in {"revoked", "cancelled"}:
        with pytest.raises(ForbiddenError if mode == "revoked" else asyncio.CancelledError):
            await upload_product.product_answer(case.request, case.body)
        assert not calls and not selections
    else:
        result = await upload_product.product_answer(case.request, case.body)
        assert result["analysis"]["complete"] is (mode == "verified")
        assert len(selections) == (0 if mode in {"conflict", "missing_original"} else 1)
        if mode in {"conflict", "missing_original"}:
            assert not result["evidence"]["items"] and not result["evidence"]["answer_slots"]
        if mode == "semantic_conflict":
            assert result["sufficiency"] == "conflicting"
            assert result["analysis"]["reason_code"] == "composite_disclosure_conflicting"
        if mode == "verified":
            assert [role for role, _ in calls] == ["answer_generation", "answer_verification"]
            assert any(
                source["quote"] == _METHOD and source["locators"][0]["page_no"] == 2
                for source in result["citations"]
            )
        else:
            assert not calls and all(
                fragment["quote"] != _METHOD
                for item in result["evidence"]["items"]
                for fragment in item["source_fragments"]
            )
    assert loader.await_count == reads
    if reads:
        loader.assert_awaited_once_with(doc_id, digest)
    (receipt,) = [
        record.requirement_diagnostics
        for record in caplog.records
        if record.name == "app.answer.requirement_diagnostics"
    ]
    supplement = receipt.get("supplement")
    assert (supplement["reason"] if supplement else None) == receipt_reason
    if mode == "verified":
        assert supplement["verified_aspects"] == [_REFS[-1]]
    if mode in {"semantic_gap", "semantic_conflict"}:
        assert supplement["candidate_refs"] and supplement["verified_aspects"] == []


def test_supplement_uses_shared_request_ceiling():
    assert RequestModelBudget(0, Decimal("1")).reserve_disclosure_supplement() == "request_deadline"
    budget = RequestModelBudget(time.monotonic() + 5, Decimal("1"))
    assert budget.reserve_disclosure_supplement() is None
    assert budget.reserve_disclosure_supplement() == "attempt_limit"
    budget.reserve("rerank", Decimal("1"))
    assert budget.reserve_disclosure_supplement() == "request_budget"
    assert budget.receipt()["reserved_roles"] == ["rerank"]
