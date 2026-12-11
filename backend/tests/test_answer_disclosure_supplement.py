"""Same-report supplement through the existing answer and coverage flow."""

import asyncio
import logging
import time
from dataclasses import replace
from decimal import Decimal
from functools import partial
from hashlib import sha256
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import pymupdf
import pytest
from anyio import BrokenWorkerProcess, to_process

from app.answer.disclosure_policy_cues import disclosure_policy_cues
from app.answer.disclosure_supplement import (
    _adjacent_lines,
    _classification_condition,
    _initial_measurement,
    retrieve_disclosure_supplement,
)
from app.answer.grounding import check_pdf_citations
from app.answer.planner import (
    DisclosureAspect,
    DisclosureQuestion,
    DisclosureRequirement,
    has_disclosure_aspect_cue,
)
from app.api.product_budget import RequestModelBudget
from app.api.product_quotes import coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import SourceLocatorModel
from app.errors import ForbiddenError
from app.rag.hydration import normalize_quote, quote_hash
from app.rag.original_pdf import OriginalPdfRegion, read_pdf_neighbors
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
        return bytes(doc.tobytes())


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
        ("worker_failure", "reader_unavailable", 1),
        ("worker_wrong_original", "source_identity_conflict", 1),
        ("worker_revoked", None, 1),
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
    case.session.execute.return_value = {
        (doc_id, digest, final_anchor.source_version, "报告.pdf", "native_pdf"),
    }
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
            if mode in {"revoked", "worker_revoked"} and len(read_guards) == 2:
                raise ForbiddenError("测试：原件读取后权限变化")

    original_data = (
        None
        if mode == "missing_original"
        else _pdf("其他原件")
        if mode in {"conflict", "worker_wrong_original"}
        else raw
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
    if mode in {"worker_failure", "worker_wrong_original", "worker_revoked"}:
        monkeypatch.setattr(
            to_process, "run_sync", AsyncMock(side_effect=BrokenWorkerProcess("fixture worker"))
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
    if mode in {"revoked", "worker_revoked", "cancelled"}:
        with pytest.raises(asyncio.CancelledError if mode == "cancelled" else ForbiddenError):
            await upload_product.product_answer(case.request, case.body)
        assert not calls and not selections
    else:
        result = await upload_product.product_answer(case.request, case.body)
        assert result["analysis"]["complete"] is (mode == "verified")
        failed_source = mode in {"conflict", "missing_original", "worker_wrong_original"}
        assert len(selections) == (0 if failed_source or mode == "worker_failure" else 1)
        if failed_source:
            assert not result["evidence"]["items"] and not result["evidence"]["answer_slots"]
        if mode == "worker_failure":
            assert result["analysis"]["reason_code"] == "composite_disclosure_unavailable"
            assert result["analysis"]["requirements"][0]["satisfied"] is True
            assert len(read_guards) == 2
            assert [item["source_type"] for item in result["evidence"]["items"]] == ["fact"]
            assert not result["evidence"]["answer_slots"] and not result["citations"]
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


def _supplement_case(monkeypatch, raw, quote, *, question=_TOPIC, page=1):
    digest = sha256(raw).hexdigest()
    case = _case_request(monkeypatch, disclosure=_TOPIC)
    primary = case.text.items[0].source_fragments[0]
    primary.document_hash = digest
    primary.locators = [SourceLocatorModel(page_no=page, bbox=[45, 60, 400, 95])]
    primary.quote = quote
    primary.quote_normalized = normalize_quote(quote)
    primary.quote_hash = quote_hash(primary.quote_normalized)
    requirement = DisclosureRequirement(
        requirement_ref="R01",
        entity_id=case.numeric.items[0].entity_id,
        doc_id=primary.doc_id,
        source_sha256=digest,
        source_version=primary.source_version,
        parser_version=primary.parser_version,
        locator_version=primary.locator_version,
        topic_sha256=sha256(question.encode()).hexdigest(),
        aspects=DisclosureQuestion.parse(question).aspects,
        dependencies=(),
        policy="test",
    )
    return case, requirement


def _add_narrative(case, quote, page):
    item = case.text.items[0].model_copy(deep=True)
    item.evidence_id = str(UUID(int=100 + len(case.text.items)))
    item.source_fragments[0] = item.source_fragments[0].model_copy(
        update={
            "quote": quote,
            "quote_normalized": normalize_quote(quote),
            "quote_hash": quote_hash(normalize_quote(quote)),
            "locators": [SourceLocatorModel(page_no=page, bbox=[45, 60, 400, 115])],
        }
    )
    case.text.items.append(item)


async def _read_supplement(case, requirement, question, raw):
    deadline = time.monotonic() + 5
    return await retrieve_disclosure_supplement(
        case.text,
        requirement,
        question=question,
        factory=case.request.app.state.ingest.factory,
        authorize_read=AsyncMock(),
        original_source=AsyncMock(return_value=raw),
        budget=RequestModelBudget(deadline, Decimal("1")),
        deadline=deadline,
    )


@pytest.mark.parametrize("markers", [("A.", "B."), ("（ａ）", "（ｂ）"), ("1．", "2．")])
async def test_research_policy_alias_allows_different_continued_ordinals(monkeypatch, markers):
    question = "同一份年报中，研发支出资本化必须同时满足哪些适用条件"
    lead = "开发阶段支出满足下列条件时可以资本化："
    first = markers[0] + "技术上可行；"
    second = markers[1] + "有足够资源完成开发。"
    with pymupdf.open() as pdf:
        policy = pdf.new_page()
        policy.insert_text((50, 728), lead, fontname="china-s")
        policy.insert_text((50, 745), first, fontname="china-s")
        pdf.new_page().insert_text((50, 80), second, fontname="china-s")
        raw = pdf.tobytes()
    case, requirement = _supplement_case(monkeypatch, raw, lead + "\n" + first, question=question)
    result = await _read_supplement(case, requirement, question, raw)
    assert result.reason == "candidates_found"
    fragment = result.items[0].source_fragments[0]
    assert fragment.quote == second
    assert fragment.locators[0].page_no == 2
    assert check_pdf_citations(raw, requirement.source_sha256, [fragment.model_dump(mode="json")])


@pytest.mark.parametrize("has_target", [True, False])
async def test_weak_measurement_cue_must_attach_to_the_named_policy(monkeypatch, has_target):
    question = "同一份年报中，专项政府补助的初始计量方法是什么"
    unrelated = "本年度收到专项政府补助。投资性房地产按公允价值计量。"
    native = "专项政府补助采用收到或应收的款项计量。"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 80), unrelated, fontname="china-s")
        pdf.new_page().insert_text(
            (50, 80), native if has_target else unrelated, fontname="china-s"
        )
        raw = pdf.tobytes()
    case, requirement = _supplement_case(monkeypatch, raw, unrelated, question=question)
    result = await _read_supplement(case, requirement, question, raw)
    assert result.anchor_page == 1
    assert result.reason == ("candidates_found" if has_target else "no_new_candidate")
    if has_target:
        assert result.items[0].source_fragments[0].quote == native


@pytest.mark.parametrize("right_section", [True, False])
async def test_impairment_reversal_uses_only_the_named_policy_section(monkeypatch, right_section):
    question = "同一份年报中，长期资产计提减值准备的适用条件是什么，已确认减值的后续计量方法是什么"
    unrelated = "20、生物资产。上述资产减值损失一经确认不得转回。"
    heading = "22、非流动非金融资产减值"
    trigger = "可收回金额低于账面价值时，确认资产减值损失。"
    reversal = "上述资产减值损失一经确认，以后年度不予转回。"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 80), unrelated, fontname="china-s")
        page = pdf.new_page()
        page.insert_text((50, 80), heading, fontname="china-s")
        page.insert_text((50, 98), trigger, fontname="china-s")
        page = pdf.new_page()
        if not right_section:
            page.insert_text((50, 78), "23、存货", fontname="china-s")
        page.insert_text((50, 100), reversal, fontname="china-s")
        raw = pdf.tobytes()
    case, requirement = _supplement_case(monkeypatch, raw, unrelated, question=question)
    _add_narrative(case, heading + "\n" + trigger, 2)
    result = await _read_supplement(case, requirement, question, raw)
    assert result.anchor_page == 2
    assert result.reason == ("candidates_found" if right_section else "no_new_candidate")
    if right_section:
        assert result.aspect_refs == ("R01.measurement_method",)
        assert result.items[0].source_fragments[0].quote == reversal


def test_significant_influence_candidate_requires_a_complete_policy_clause():
    cues = disclosure_policy_cues("对被投资单位具有重大影响的适用条件是什么")
    assert cues is not None
    clipped = "重大影响指有权参与财务和经营政策决策，但不能控制或共同控制这些"
    assert not cues.matches(DisclosureAspect.APPLICABILITY, clipped)
    assert cues.matches(DisclosureAspect.APPLICABILITY, clipped + "政策的制定。")


@pytest.mark.parametrize("inside_window", [True, False])
async def test_classification_uses_named_list_and_skips_other_policy(monkeypatch, inside_window):
    question = "同一份报告中，可抵扣差异列为递延所得税资产的适用条件是什么"
    lead = "满足下列条件时，将其列为递延所得税资产："
    condition = "（1）预期有充足应纳税所得额；"
    known = "（2）递延所得税资产可于预计转回期间抵扣。"
    with pymupdf.open() as pdf:
        previous = pdf.new_page()
        previous.insert_text((50, 730), lead, fontname="china-s")
        previous.insert_text((50, 747), condition, fontname="china-s")
        if not inside_window:
            pdf.new_page()
        current = pdf.new_page()
        current.insert_text((50, 80), known, fontname="china-s")
        current.insert_text(
            (50, 132), "满足下列条件时，将其划分为预计负债类别：", fontname="china-s"
        )
        current.insert_text((50, 149), "（1）能够可靠地计量有关金额。", fontname="china-s")
        raw = pdf.tobytes()
    page = 2 if inside_window else 3
    case, requirement = _supplement_case(monkeypatch, raw, known, question=question, page=page)
    deadline = time.monotonic() + 5
    result = await retrieve_disclosure_supplement(
        case.text,
        requirement,
        question=question,
        factory=case.request.app.state.ingest.factory,
        authorize_read=AsyncMock(),
        original_source=AsyncMock(return_value=raw),
        budget=RequestModelBudget(deadline, Decimal("1")),
        deadline=deadline,
    )
    assert result.anchor_page == page
    if not inside_window:
        assert result.reason == "no_new_candidate" and not result.items
        return
    assert result.reason == "candidates_found"
    (item,) = result.items
    (fragment,) = item.source_fragments
    assert "预期有充足应纳税所得额" in fragment.quote
    assert [loc.page_no for loc in fragment.locators] == [1]
    assert check_pdf_citations(raw, requirement.source_sha256, [fragment.model_dump(mode="json")])


@pytest.mark.parametrize("wrapped_clause", [False, True])
async def test_required_conditions_prefer_policy_page_over_numeric_anchor(
    monkeypatch, wrapped_clause
):
    question = "同一份报告中，请说明合同履约成本资本化必须同时满足哪些适用条件"
    unrelated = "当期资本化合同履约成本为100万元。"
    lead = "合同履约成本同时满足下列条件时予以资本化："
    first = "①成本与当前合同直接相关"
    second = "②成本预期能够收回。"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 80), unrelated, fontname="china-s")
        pdf.new_page()
        policy = pdf.new_page()
        policy.insert_text((50, 730), lead, fontname="china-s")
        ending = "，" if wrapped_clause else "；"
        policy.insert_text((50, 747), first + ending, fontname="china-s")
        continuation = pdf.new_page()
        if wrapped_clause:
            continuation.insert_text((50, 80), "且有可核验的合同明细；", fontname="china-s")
        continuation.insert_text((50, 97), second, fontname="china-s")
        continuation.insert_text((50, 154), "③这是后续章节中无关的经营事项。", fontname="china-s")
        raw = pdf.tobytes()
    case, requirement = _supplement_case(monkeypatch, raw, unrelated, question=question)
    policy_item = case.text.items[0].model_copy(deep=True)
    policy_item.evidence_id = str(UUID(int=51))
    policy_quote = lead if wrapped_clause else lead + "\n" + first + ending
    policy_item.source_fragments[0] = policy_item.source_fragments[0].model_copy(
        update={
            "quote": policy_quote,
            "quote_normalized": normalize_quote(policy_quote),
            "quote_hash": quote_hash(normalize_quote(policy_quote)),
            "locators": [SourceLocatorModel(page_no=3, bbox=[45, 715, 400, 752])],
        }
    )
    case.text.items.append(policy_item)
    deadline = time.monotonic() + 5
    result = await retrieve_disclosure_supplement(
        case.text,
        requirement,
        question=question,
        factory=case.request.app.state.ingest.factory,
        authorize_read=AsyncMock(),
        original_source=AsyncMock(return_value=raw),
        budget=RequestModelBudget(deadline, Decimal("1")),
        deadline=deadline,
    )
    assert result.reason == "candidates_found"
    assert result.anchor_page == 3
    fragments = [fragment for item in result.items for fragment in item.source_fragments]
    assert any("成本预期能够收回" in fragment.quote for fragment in fragments)
    assert all("后续章节" not in fragment.quote for fragment in fragments)
    assert [loc.page_no for loc in fragments[0].locators] == ([3, 4] if wrapped_clause else [4])
    assert check_pdf_citations(
        raw, requirement.source_sha256, [frag.model_dump(mode="json") for frag in fragments]
    )


@pytest.mark.parametrize("recognition_page", [2, 3])
async def test_two_neighbor_slots_prioritize_different_missing_aspects(
    monkeypatch, recognition_page
):
    topic = "本公司开展安装合同业务。"
    second_method = "安装合同亦可按照合同约定的价款进行初始计量。"
    with pymupdf.open() as pdf:
        anchor = pdf.new_page()
        for y, quote in [(80, topic), (130, _METHOD), (180, second_method)]:
            anchor.insert_text((50, y), quote, fontname="china-s")
        if recognition_page == 3:
            pdf.new_page().insert_text((50, 80), topic, fontname="china-s")
        pdf.new_page().insert_text((50, 80), _TIMING, fontname="china-s")
        raw = pdf.tobytes()
    case, requirement = _supplement_case(monkeypatch, raw, topic)
    digest = requirement.source_sha256
    deadline = time.monotonic() + 5
    budget = RequestModelBudget(deadline, Decimal("1"))
    guard = AsyncMock()
    loader = AsyncMock(return_value=raw)

    supplement = await retrieve_disclosure_supplement(
        case.text,
        requirement,
        question=_TOPIC,
        factory=case.request.app.state.ingest.factory,
        authorize_read=guard,
        original_source=loader,
        budget=budget,
        deadline=deadline,
    )

    assert supplement.reason == "candidates_found"
    assert supplement.anchor_page == 1
    assert supplement.aspect_refs == _REFS[1:]
    second = (_TIMING, 2, digest) if recognition_page == 2 else (second_method, 1, digest)
    assert [
        (fragment.quote, fragment.locators[0].page_no, fragment.document_hash)
        for item in supplement.items
        for fragment in item.source_fragments
    ] == [(_METHOD, 1, digest), second]
    loader.assert_awaited_once_with(UUID(requirement.doc_id), digest)
    assert guard.await_count == 2
    assert budget.reserve_disclosure_supplement() == "attempt_limit"


def _delayed_pdf_read(
    started: Path, finished: Path, delay: float, raw: bytes, digest: str, page: int
) -> tuple[OriginalPdfRegion, ...]:
    started.touch()
    # Perform a real PDF read if the worker is allowed to complete.
    time.sleep(delay)
    result = read_pdf_neighbors(raw, digest, page)
    finished.touch()
    return result


@pytest.mark.parametrize("cancelled", [False, True])
async def test_running_pdf_read_can_be_interrupted(monkeypatch, tmp_path, cancelled):
    raw = _pdf(_METHOD)
    case, requirement = _supplement_case(monkeypatch, raw, _TIMING)
    await to_process.run_sync(
        _delayed_pdf_read,
        tmp_path / "warm-start",
        tmp_path / "warm-finish",
        0,
        raw,
        requirement.source_sha256,
        1,
    )
    started = tmp_path / "started"
    finished = tmp_path / "finished"
    monkeypatch.setattr(
        "app.answer.disclosure_supplement.read_pdf_neighbors",
        partial(_delayed_pdf_read, started, finished, 5),
    )
    begin = time.monotonic()
    deadline = begin + 8
    budget_deadline = deadline if cancelled else begin + 0.8
    guard = AsyncMock()
    task = asyncio.create_task(
        retrieve_disclosure_supplement(
            case.text,
            requirement,
            question=_TOPIC,
            factory=case.request.app.state.ingest.factory,
            authorize_read=guard,
            original_source=AsyncMock(return_value=raw),
            budget=RequestModelBudget(budget_deadline, Decimal("1")),
            deadline=deadline,
        )
    )
    async with asyncio.timeout(2):
        # The marker is created by the subprocess.
        while not started.exists():  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    if cancelled:
        queued_deadline = time.monotonic() + 0.08
        queued_loader = AsyncMock(return_value=raw)
        queued = await retrieve_disclosure_supplement(
            case.text,
            requirement,
            question=_TOPIC,
            factory=case.request.app.state.ingest.factory,
            authorize_read=guard,
            original_source=queued_loader,
            budget=RequestModelBudget(queued_deadline, Decimal("1")),
            deadline=deadline,
        )
        assert queued.reason == "request_deadline" and not queued.items
        queued_loader.assert_not_awaited()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        result = await task
        assert result.reason == "request_deadline" and not result.items
    assert time.monotonic() - begin < 3
    assert not finished.exists()
    assert guard.await_count == 1
    # A subsequent request can acquire the slot and read the original normally.
    monkeypatch.setattr("app.answer.disclosure_supplement.read_pdf_neighbors", read_pdf_neighbors)
    result = await retrieve_disclosure_supplement(
        case.text,
        requirement,
        question=_TOPIC,
        factory=case.request.app.state.ingest.factory,
        authorize_read=guard,
        original_source=AsyncMock(return_value=raw),
        budget=RequestModelBudget(deadline, Decimal("1")),
        deadline=deadline,
    )
    assert result.reason == "candidates_found" and result.items
