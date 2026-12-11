"""ADR-0073 M3 的联合证据、子需求映射及原子回退。"""

import json
import logging
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import httpx
import pymupdf
import pytest

from app.answer.composite import bind_composite_number
from app.answer.execution import LLM_MAX_MESSAGE_BYTES
from app.answer.grounding import _same_pdf_text, check_pdf_citations
from app.answer.planner import (
    DisclosureAspect,
    Output,
    plan_disclosure,
    split_joint_question,
    validate_steps,
)
from app.api.product_quotes import QuoteDecision, coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.routers.upload_product import ProductAnswerRequest
from app.config.models import AnswerSynthesisSection
from app.conversations.resolver import ResolvedQuestion
from app.conversations.schemas import Focus, SourceIdentity
from app.conversations.turns import _evidence
from app.errors import ValidationError
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.ingest.models import BBox, BlockData, BlockKind, SourceKind
from app.ingest.ocr import OcrPage
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY, COVERAGE_POLICY
from app.rag.evaluation import CalibrationRegistry, ScoreCalibration
from app.rag.hydration import normalize_quote, quote_hash
from app.rag.models import (
    ANNUAL_YOY_FORMULA,
    Comparison,
    ComparisonKind,
    Intent,
    ParsedQuery,
    PeriodWindow,
    QueryConstraints,
)
from tests.test_answer_a_share import _scope
from tests.test_answer_presentation import _case
from tests.test_answer_synthesis import (
    draft_payload,
    fake_provider,
    manager_for,
    text_case,
    verification_payload,
)
from tests.test_upload_product_contracts import bundle

_DISCLOSURE = "公司如何确认收入？"


@pytest.mark.parametrize(
    ("left", "right", "equivalent"),
    [
        ("委员会核 准后确认。", "委员会核准后确认。", True),
        ("第 14 号 -- 收入", "第14号——收入", True),
        (
            "相关资产 (简称“合同成本” )采用相同基础。",
            "相关资产 (简称“合同成本”)采用相同基础。",
            True,
        ),
        ('产品标签("ABC" DEF)', '产品标签("ABC"DEF)', False),
        ("另见五、11 .金融工具。", "另见五、11.金融工具。", True),
        ("报告数值11 .2元。", "报告数值11.2元。", False),
        ("公司不确认收入。", "公司确认收入。", False),
        ("报告金额12 34元", "报告金额1234元", False),
        ("指标ABC DEF", "指标ABCDEF", False),
    ],
)
def test_native_disclosure_keeps_semantic_characters_and_number_boundaries(left, right, equivalent):
    assert _same_pdf_text(normalize_quote(left), normalize_quote(right)) is equivalent


@pytest.mark.parametrize(
    ("native", "equivalent"),
    [
        ("按照合同确认。\n\uf06c\n 采用规定的折现率。", True),
        ("按照合同确认。\n\uf06d\n 采用规定的折现率。", False),
        ("按照合同确认。采用\uf06c规定的折现率。", False),
        ("按照合同确认。\n\uf06c\n 采用不同的折现率。", False),
    ],
)
def test_native_check_ignores_known_pdf_list_glyph_only_at_line_start(
    monkeypatch, native, equivalent
):
    monkeypatch.setattr("app.answer.grounding.read_pdf_boxes", lambda *args, **kwargs: (native,))
    quote = "按照合同确认。采用规定的折现率。"
    citation = {
        "quote": quote,
        "quote_normalized": normalize_quote(quote),
        "quote_hash": quote_hash(normalize_quote(quote)),
        "locators": [{"page_no": 1, "bbox": [0, 0, 10, 10]}],
    }
    assert check_pdf_citations(b"%PDF", "digest", [citation]) is equivalent


def test_native_amount_uses_cell_word_centers_when_a_neighbour_touches_its_box():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((60, 40), "8,901.23")
        page.insert_text((60, 53), "1,234.58")
        prior, target = page.get_text("words")
        area = [target[0] - 2, prior[3] - 0.1, max(prior[2], target[2]) + 2, target[3] + 1]
        assert page.get_textbox(pymupdf.Rect(area)).splitlines() == ["8,901.23", "1,234.58"]
        data = pdf.tobytes()
    digest = sha256(data).hexdigest()

    def citation(quote, bbox):
        return {
            "quote": quote,
            "quote_normalized": quote,
            "quote_hash": quote_hash(quote),
            "locators": [{"page_no": 1, "bbox": bbox, "col_idx": 2}],
        }

    assert check_pdf_citations(data, digest, [citation("1,234.58", area)])
    assert not check_pdf_citations(data, digest, [citation("8,901.23", area)])
    both = [area[0], prior[1] - 1, area[2], area[3]]
    assert not check_pdf_citations(data, digest, [citation("1,234.58", both)])


def test_native_financial_context_keeps_words_at_their_original_row():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((60, 40), "2024 annual")
        page.insert_text((60, 53), "2025 annual")
        prior, _, target, last = page.get_text("words")
        area = [target[0] - 2, prior[3] - 0.1, last[2] + 2, target[3] + 1]
        assert page.get_textbox(pymupdf.Rect(area)).splitlines() == ["2024 annual", "2025 annual"]
        data = pdf.tobytes()
    digest = sha256(data).hexdigest()

    def citation(quote, bbox):
        return {
            "quote": quote,
            "quote_normalized": quote,
            "quote_hash": quote_hash(quote),
            "locators": [{"page_no": 1, "bbox": bbox}],
        }

    context = {"metric_code": "total_revenue", "period_end": "2025-12-31"}
    assert check_pdf_citations(data, digest, [citation("2025 annual", area) | context])
    assert not check_pdf_citations(data, digest, [citation("2025 annual", area)])
    assert not check_pdf_citations(data, digest, [citation("2024 annual", area) | context])
    both = [area[0], prior[1] - 1, area[2], area[3]]
    assert not check_pdf_citations(data, digest, [citation("2025 annual", both) | context])


def test_scanned_disclosure_is_recovered_only_at_the_claimed_box(monkeypatch):
    quote = "公司在履行履约义务时确认收入。"
    position = (60, 220, 210, 236)
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 2, 2), 0)
        pixmap.clear_with(200)
        page.insert_image(page.rect, pixmap=pixmap)
        data = pdf.tobytes()

    def fake_ocr(page, *, page_no, start_order, minimum_confidence):
        assert minimum_confidence > 0.5
        block = BlockData(
            BlockKind.PARA,
            start_order,
            text=quote,
            bbox=BBox(*position),
            page_no=page_no,
        )
        return OcrPage([block], 0)

    monkeypatch.setattr("app.ingest.ocr.recognize_page", fake_ocr)
    digest = sha256(data).hexdigest()
    locator = {"page_no": 1, "bbox": position}
    citation = {
        "quote": quote,
        "quote_normalized": quote,
        "quote_hash": quote_hash(quote),
        "locators": [locator],
    }
    assert check_pdf_citations(data, digest, [citation], allow_ocr=True)
    assert not check_pdf_citations(data, digest, [citation])
    assert not check_pdf_citations(data, "0" * 64, [citation], allow_ocr=True)
    for different in (locator | {"bbox": (60, 241, 210, 257)}, locator | {"col_idx": 1}):
        assert not check_pdf_citations(
            data,
            digest,
            [citation | {"locators": [different]}],
            allow_ocr=True,
        )


def _numeric_case(*, formula=None):
    current, slot = _case("fact", "committed_fact", "12.5", "CNY", 1, "CNY")
    current.update(entity_id=str(uuid4()), period_type="annual", fact_id="current")
    fields = {
        "bundle_id": "numeric",
        "query": "2025年收入是多少？",
        "sufficiency": "sufficient",
        "gaps": [],
        "items": [current],
        "answer_slots": [slot],
        "requirements": [{"kind": "numeric_value", "detail": "营业收入", "satisfied": True}],
    }
    if formula:
        prior, _ = _case("fact", "committed_fact", "10", "CNY", 1, "CNY")
        prior.update(
            entity_id=current["entity_id"],
            evidence_id="prior",
            fact_id="prior",
            period_type="annual",
            period_start="2024-01-01",
            period_end="2024-12-31",
        )
        prior["source_fragments"][0]["document_hash"] = "b" * 64
        rate = formula in {"current / base - 1", ANNUAL_YOY_FORMULA}
        slot = {
            "evidence_id": "calculated",
            "source_type": "calc",
            "value_source_tier": "deterministic_calc",
            "value": "0.25" if rate else "2.5",
            "unit": "ratio" if rate else "CNY",
            "currency": None if rate else "CNY",
            "scale": 1,
        }
        calc = {
            **slot,
            "source_fragments": [*current["source_fragments"], *prior["source_fragments"]],
            "calc_formula": formula,
            "input_fact_ids": ["current", "prior"],
        }
        fields.update(
            route="calculation",
            intent="compute",
            query="2025年营业收入同比变化是多少？",
            items=[current, prior, calc],
            answer_slots=[slot],
            requirements=[
                {"kind": "calc_inputs", "detail": "两期事实", "satisfied": True},
                *fields["requirements"],
            ],
        )
    return bundle(**fields)


@pytest.mark.parametrize("defect", [None, "wrong_metric", "reversed_columns", "other_report"])
def test_conversation_publishes_same_report_annual_comparison(defect):
    numeric = _numeric_case(formula=ANNUAL_YOY_FORMULA)
    current, prior, calc = numeric.items
    metric = "total_revenue"
    current.metric_code, prior.metric_code = ANNUAL_COMPARISON_CODES[metric]
    current.period_type = prior.period_type = PeriodType.DURATION
    prior_source = current.source_fragments[0].model_copy(deep=True)
    prior_source.locators[0].col_idx = 3
    if defect == "wrong_metric":
        prior.metric_code = ANNUAL_COMPARISON_CODES["operating_income"][1]
    elif defect == "reversed_columns":
        current.metric_code, prior.metric_code = prior.metric_code, current.metric_code
    elif defect == "other_report":
        prior_source.doc_id = str(uuid4())
    prior.source_fragments = [prior_source]
    calc.source_fragments = [*current.source_fragments, prior_source]
    sources = frozenset(
        SourceIdentity.model_validate(fragment.model_dump(include=set(SourceIdentity.model_fields)))
        for fragment in calc.source_fragments
    )
    period = PeriodWindow(
        PeriodType.DURATION, date(2025, 1, 1), date(2025, 12, 31), PeriodPrecision.EXACT
    )
    base = replace(period, period_start=date(2024, 1, 1), period_end=date(2024, 12, 31))
    assert current.entity_id is not None
    resolved = ResolvedQuestion(
        ParsedQuery(
            "那同比下降了多少？",
            Intent.COMPUTE,
            QueryConstraints(
                frozenset(source.doc_id for source in sources),
                entity_id=UUID(current.entity_id),
                metric_code=metric,
                period=period,
            ),
            Comparison(ComparisonKind.YOY, base),
            a_share_annual_yoy=True,
        ),
        Focus(),
    )
    answer = {"evidence": numeric.model_dump(), "sufficiency": "sufficient"}
    assert bind_composite_number(numeric) is None
    if defect is not None:
        with pytest.raises(ValidationError, match="比较答案缺少可确认的基期证据"):
            _evidence(answer, resolved, sources)
        return
    _, proof = _evidence(answer, resolved, sources)
    assert proof is not None
    assert (proof.metric, proof.period, proof.scope, proof.currency) == (
        metric,
        period,
        Scope.CONSOLIDATED,
        "CNY",
    )


def _case_request(
    monkeypatch, *, formula=None, calibration=COMPOSITE_COVERAGE_POLICY, disclosure=_DISCLOSURE
):
    numeric = _numeric_case(formula=formula)
    current = numeric.items[0]
    anchor = current.source_fragments[0]
    text, _ = text_case()
    text.bundle_id = "disclosure"
    text.text_coverage = None
    text.constraints = {"entity_id": current.entity_id}
    text.items[0].evidence_id = "text"
    text.items[0].source_fragments[0].doc_id = anchor.doc_id
    text.ranking.config_ref = {"coverage_policy": COMPOSITE_COVERAGE_POLICY}
    doc_id = UUID(anchor.doc_id)
    rows = {
        (
            UUID(fragment.doc_id),
            fragment.document_hash,
            fragment.source_version,
            "报告.pdf",
            SourceKind.NATIVE_PDF,
        )
        for item in numeric.items
        for fragment in item.source_fragments
    }
    session = SimpleNamespace(
        execute=AsyncMock(return_value=rows),
        scalar=AsyncMock(return_value=0),
        add=Mock(),
        commit=AsyncMock(),
    )

    @asynccontextmanager
    async def factory():
        yield session

    manager = manager_for(composite_enabled=True, text_evidence_enabled=False)
    registry = CalibrationRegistry()
    registry.register(
        ScoreCalibration(
            "rerank", min_relevant_score=0.8, config_ref={"coverage_policy": calibration}
        )
    )
    request = SimpleNamespace(
        state=SimpleNamespace(
            product_principal="fixture", allowed_doc_ids={row[0] for row in rows}
        ),
        app=SimpleNamespace(
            state=SimpleNamespace(config=manager, ingest=SimpleNamespace(factory=factory))
        ),
    )
    calls = []

    async def retrieve_bundle(deps, *, body, deadline, structured_only=False, parsed=None):
        calls.append(("numeric" if structured_only else "disclosure", deadline))
        if structured_only:
            assert body.query.rstrip("？") == numeric.query.rstrip("？")
            return numeric
        assert body.query == disclosure
        assert body.allowed_doc_ids == [doc_id]
        assert str(body.entity_id) == current.entity_id
        assert body.manifest.parser_version == anchor.parser_version
        assert deps.calibration_config["coverage_policy"] == COMPOSITE_COVERAGE_POLICY
        return text.model_copy(deep=True)

    async def select_quotes(
        request, model, principal, *, deadline, disclosure_only, request_budget, guard=None
    ):
        assert disclosure_only
        assert request_budget.deadline == deadline
        calls.append(("selection", deadline))
        options = coverage_quote_options(model)
        quotes = {option.option_id: option.fragment.quote for option in options}
        ref = options[0].option_id
        return parse_quote_decision(
            {
                "ids": [ref],
                "complete": True,
                "missing": [],
                "support": [{"id": ref, "quote": quotes[ref]}],
            },
            quotes,
            sent_options=tuple(options),
        )

    monkeypatch.setattr(
        retrieve,
        "_deps",
        lambda request: retrieve.RetrievalDeps(
            request.app.state.ingest.factory, None, None, calibrations=registry
        ),
    )
    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieve_bundle)
    monkeypatch.setattr(retrieve, "bundle_to_model", lambda model: model)
    monkeypatch.setattr(upload_product, "select_quotes", select_quotes)
    body = ProductAnswerRequest(
        query=numeric.query,
        disclosure_query=disclosure,
        allowed_doc_ids=sorted(request.state.allowed_doc_ids),
        entity_id=current.entity_id,
    )
    return SimpleNamespace(
        request=request,
        body=body,
        numeric=numeric,
        text=text,
        calls=calls,
        manager=manager,
        session=session,
    )


@pytest.mark.parametrize(
    ("formula", "shown", "rule", "references"),
    [
        (None, "12.5", None, {"V01": ["C00"], "R01": ["C01"]}),
        (
            "current / base - 1",
            "25%",
            "structured-growth-rate-v1",
            {"V01": ["C00"], "V02": ["C00"], "R01": ["C01"]},
        ),
        (
            "current - base",
            "2.5",
            "structured-period-delta-v1",
            {"V01": ["C00"], "V02": ["C00"], "R01": ["C01"]},
        ),
    ],
)
async def test_joint_answer_binds_subrequirements_and_verifies_the_final_rendering(
    monkeypatch, formula, shown, rule, references
):
    case = _case_request(monkeypatch, formula=formula)
    plan_enabled = formula == "current / base - 1"
    case.manager.file.answer_synthesis.m3a_plan_receipt_enabled = plan_enabled
    model_calls = fake_provider(monkeypatch)
    result = await upload_product.product_answer(case.request, case.body)

    assert [step for step, _ in case.calls] == ["numeric", "disclosure", "selection"]
    assert len({deadline for _, deadline in case.calls}) == 1
    assert [role for role, _ in model_calls] == ["answer_generation", "answer_verification"]
    assert result["answer_mode"] == "grounded_generation"
    assert result["analysis"]["complete"] is True
    assert ("plan" in result["analysis"]) == plan_enabled
    if plan_enabled:
        receipt = result["analysis"]["plan"]
        assert receipt["input_fact_ids"] == ["current", "prior"]
        assert receipt["source"]["doc_id"] == case.numeric.items[0].source_fragments[0].doc_id
        assert [step["id"] for step in receipt["steps"]] == [
            "facts",
            "number",
            "disclosure",
            "draft",
            "verify",
        ]
        assert receipt["steps"][1]["version"] == rule
    assert result["evidence"]["route"] == "composite"
    assert result["evidence"]["sufficiency"] == "sufficient"
    assert len(result["evidence"]["answer_slots"]) == 1
    assert [segment["claim_id"] for segment in result["segments"]] == ["C00", "C01"]
    number, disclosure = result["segments"]
    assert shown in number["text"] and number["numeric_refs"] == ["N01"]
    assert disclosure["text"].startswith("公司披露：") and disclosure["numeric_refs"] == []
    assert result["answer"] == "\n".join(segment["text"] for segment in result["segments"])
    assert {
        entry["requirement_ref"]: entry["claim_ids"] for entry in result["analysis"]["requirements"]
    } == references
    source_refs = {source["source_ref"] for source in result["sources"]}
    assert len(source_refs) == len(result["sources"]) == len(result["citations"])
    assert set(number["source_refs"]) | set(disclosure["source_refs"]) == source_refs
    generation = json.loads(model_calls[0][1]["messages"][1]["content"])
    verification = json.loads(model_calls[1][1]["messages"][1]["content"])
    for (_, body), payload in zip(model_calls, (generation, verification), strict=True):
        assert body["temperature"] == 0
        assert payload["context"]["requirements"] == [["R01", case.body.disclosure_query]]
    assert "deterministic_claim" not in generation
    assert verification["rendered_answer"] == result["answer"]
    assert verification["deterministic_claim"] == number
    if rule is None:
        assert result["analysis"]["derivations"] == []
    else:
        assert "2024-12-31" in number["text"] and "2025-12-31" in number["text"]
        assert number["type"] == "derived_analysis" and number["derivation_ref"] == "D01"
        (derivation,) = result["analysis"]["derivations"]
        assert derivation["rule_version"] == rule and derivation["input_fact_ids"] == [
            "current",
            "prior",
        ]
        assert derivation["source_refs"] == number["source_refs"]


def test_disclosure_plan_rejects_unauthorized_report_and_invalid_dependencies():
    numeric = _numeric_case(formula="current - base")
    number = bind_composite_number(numeric)
    assert number is not None
    allowed = {UUID(fragment.doc_id) for fact in number.facts for fragment in fact.source_fragments}
    with pytest.raises(ValueError, match="outside authorized"):
        plan_disclosure(number, _DISCLOSURE, set())

    plan = plan_disclosure(number, _DISCLOSURE, allowed)
    facts, compute, retrieval, draft, verify = plan.steps
    with pytest.raises(ValueError, match="earlier step"):
        validate_steps((replace(facts, requires=(verify.id,)), compute, retrieval, draft, verify))
    with pytest.raises(ValueError, match="incorrect analysis step type"):
        validate_steps((facts, replace(compute, output=Output.FACTS), retrieval, draft, verify))
    assert plan.receipt() == plan_disclosure(number, _DISCLOSURE, allowed).receipt()
    assert (
        plan.receipt()["plan_sha256"]
        != plan_disclosure(number, "公司在哪些时点确认收入？", allowed).receipt()["plan_sha256"]
    )


def test_plan_rejects_forged_refs_dropped_aspects_and_version_changes():
    numeric = _numeric_case(formula="current - base")
    number = bind_composite_number(numeric)
    assert number is not None
    current_source = number.current.source_fragments[0]
    sources = {UUID(fragment.doc_id) for fact in number.facts for fragment in fact.source_fragments}
    with pytest.raises(ValueError, match="outside authorized"):
        plan_disclosure(number, _DISCLOSURE, {UUID(current_source.doc_id)})
    plan = plan_disclosure(number, "安装合同的确认时点和计量方法是什么？", sources)
    facts, computation, disclosure = plan.requirements
    for malformed in (
        (facts, disclosure),
        (facts, replace(computation, dependencies=("R01",)), disclosure),
        (facts, computation, replace(disclosure, locator_version="new-locator")),
        (facts, computation, replace(disclosure, aspects=(DisclosureAspect.TOPIC,))),
        (facts, computation, replace(disclosure, activation="always")),
    ):
        with pytest.raises(ValueError):
            replace(plan, requirements=malformed)
    with pytest.raises(ValueError, match="steps do not cover"):
        replace(plan, steps=(*plan.steps[:-1], replace(plan.steps[-1], requirement_refs=("R02",))))


@pytest.mark.parametrize("separator", ["？", "；再请", "，并请"])
def test_joint_question_keeps_full_disclosure_and_parts(separator):
    topic = "同一份年报中安装合同的收入确认时点、计量方法及适用条件是什么"
    question = f"2025年合并营业收入是多少{separator}{topic}？"
    result = split_joint_question(question)
    assert result.numeric_query == "2025年合并营业收入是多少"
    assert result.disclosure.query == topic
    assert result.disclosure.aspects == (
        DisclosureAspect.TOPIC,
        DisclosureAspect.RECOGNITION_TIMING,
        DisclosureAspect.MEASUREMENT_METHOD,
        DisclosureAspect.APPLICABILITY,
    )
    assert split_joint_question(question + "另外给出另外两家公司的收入") is None
    assert split_joint_question(question.replace("同一份年报", "另一份年报")) is None


@pytest.mark.parametrize(
    ("pricing_clause", "expected"),
    [
        ("合同包含重大融资成分时，如何确定交易价格", True),
        ("可变对价计入交易价格时受什么限制", True),
        ("交易价格应怎样估计", True),
        ("纳入交易价格需要满足哪些约束", True),
        ("按年报披露的交易价格核对收入确认时点", False),
    ],
)
def test_joint_question_recognizes_transaction_price_measurement(pricing_clause, expected):
    question = f"2025年合并营业收入是多少？同一份年报中，收入何时确认，{pricing_clause}？"
    result = split_joint_question(question)
    assert result is not None
    assert DisclosureAspect.RECOGNITION_TIMING in result.disclosure.aspects
    assert (DisclosureAspect.MEASUREMENT_METHOD in result.disclosure.aspects) is expected


async def test_profile_answers_split_question_before_retrieval(monkeypatch):
    topic = "同一份报告内安装合同的收入确认时点和计量方法是什么"
    case = _case_request(monkeypatch, disclosure=topic)
    case.text.query = topic
    profile, _ = _scope()
    case.manager.file.answer_synthesis.a_share_profile = profile.model_copy(
        update={"metric_codes": profile.metric_codes | {"total_revenue"}}
    )
    case.manager.file.answer_synthesis.m3a_plan_receipt_enabled = True
    parsed = retrieve._parse(case.body)

    async def guard(_session, _step):
        return None

    prepare = AsyncMock(return_value=(parsed, guard))
    monkeypatch.setattr(upload_product, "_profile_query", prepare)
    models = fake_provider(monkeypatch)
    request = case.body.model_copy(
        update={"query": f"{case.numeric.query}并请{topic}？", "disclosure_query": None}
    )
    result = await upload_product.product_answer(case.request, request)
    assert prepare.await_args.args[1].query == case.numeric.query.rstrip("？")
    assert result["analysis"]["complete"]
    requirements = result["analysis"]["plan"]["requirements"]
    assert [requirement["requirement_ref"] for requirement in requirements] == ["V01", "R01"]
    assert requirements[-1]["aspects"] == ("topic", "recognition_timing", "measurement_method")
    assert [role for role, _ in models] == ["answer_generation", "answer_verification"]


@pytest.mark.parametrize(
    "case_kind",
    [
        "complete",
        "wrong_scope",
        "unknown",
        "context_limited",
        "wrong_granularity",
        "near_topic",
        "source_version",
        "missing_ref",
        "wrong_claim_quote",
        "unverified_output",
    ],
)
async def test_a_share_requirement_coverage_end_to_end(monkeypatch, caplog, case_kind):
    monkeypatch.setattr("app.answer.service.verify_native_citations", AsyncMock(return_value=True))
    topic = "同一份报告内安装合同的收入确认时点和计量方法是什么"
    real_selector = upload_product.select_quotes
    case = _case_request(monkeypatch, disclosure=topic)
    fixture_deps = retrieve._deps
    monkeypatch.setattr(
        retrieve,
        "_deps",
        lambda request: replace(fixture_deps(request), original_source=AsyncMock()),
    )
    case.text.query = topic
    profile, _ = _scope()
    case.manager.file.answer_synthesis.a_share_profile = profile.model_copy(
        update={
            "metric_codes": profile.metric_codes | {"total_revenue"},
            "requirement_coverage_enabled": True,
        },
    )
    parsed = retrieve._parse(case.body)
    monkeypatch.setattr(upload_product, "_profile_query", AsyncMock(return_value=(parsed, None)))
    monkeypatch.setattr(upload_product, "select_quotes", real_selector)
    caplog.set_level(logging.INFO, logger="app.answer.requirement_diagnostics")

    quotes = (
        "安装合同在客户验收时确认收入。",
        "公司根据合同约定履行服务。",
        "安装合同按合同约定的交易价格计量。",
    )
    if case_kind == "complete":
        case.text.constraints["metric_code"] = "total_revenue"
        quotes = (*quotes, "营业收入主要来自商品销售。")
    if case_kind == "context_limited":
        quotes = (*quotes[:2], quotes[2] + "计量" * LLM_MAX_MESSAGE_BYTES)
    template = case.text.items[0]
    case.text.items = []
    for index, quote in enumerate(quotes):
        normalized = normalize_quote(quote)
        fragment = template.source_fragments[0].model_copy(
            update={
                "quote": quote,
                "quote_normalized": normalized,
                "quote_hash": quote_hash(normalized),
            }
        )
        case.text.items.append(
            template.model_copy(
                update={
                    "evidence_id": f"text-{index}",
                    "source_fragments": [fragment],
                }
            )
        )
    if case_kind == "source_version":
        case.text.items[2].source_fragments[0].source_version += 1

    topic_ref, timing, method = "R01.topic", "R01.recognition_timing", "R01.measurement_method"
    refs = (topic_ref, timing, method)
    support = [
        {"id": "quote-0-0", "quote": quotes[0], "aspect": topic_ref},
        {"id": "quote-0-0", "quote": quotes[0], "aspect": timing},
        {"id": "quote-2-0", "quote": quotes[2], "aspect": method},
    ]
    selector = {
        "ids": ["quote-0-0", "quote-2-0"],
        "complete": True,
        "missing": [],
        "support": support,
        "aspects": [{"ref": ref, "status": "covered", "reason": None} for ref in refs],
    }
    gaps = {
        "wrong_scope": ("missing", "scope_mismatch"),
        "wrong_granularity": ("missing", "granularity_mismatch"),
        "near_topic": ("missing", "topic_mismatch"),
        "unknown": ("unknown", "semantic_unknown"),
        "context_limited": ("missing", "missing_witness"),
    }
    if case_kind in gaps:
        status, gap = gaps[case_kind]
        selector.update(ids=["quote-0-0"], complete=False, missing=[gap])
        selector["aspects"][-1].update(status=status, reason=gap)
        support.pop()
    elif case_kind == "missing_ref":
        selector["aspects"].pop()

    calls = []

    class SelectionSender(upload_product.BudgetSender):
        def bind(self, url, body):
            async def send(client, *, headers):
                self.request_budget.reserve(self.role, self.bound(body)[0])
                calls.append(json.loads(body["messages"][1]["content"]))
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", url),
                    json={
                        "choices": [
                            {"finish_reason": "stop", "message": {"content": json.dumps(selector)}}
                        ]
                    },
                )

            return send

    monkeypatch.setattr(upload_product, "BudgetSender", SelectionSender)
    first = draft_payload()["claims"][0]
    first.update(text_template=quotes[0], requirement_refs=[topic_ref, timing])
    second = {
        **first,
        "id": "C02",
        "text_template": quotes[2],
        "requirement_refs": [method],
        "quote_refs": ["quote-0-0" if case_kind == "wrong_claim_quote" else "quote-2-0"],
    }
    verdict = verification_payload()
    verdict["claims"].append({"claim_id": "C02", "status": "supported"})
    verdict["requirements"] = [
        {"requirement_ref": ref, "claim_ids": [claim], "status": "complete"}
        for ref, claim in zip(refs, ("C01", "C01", "C02"), strict=True)
    ]
    if case_kind == "unverified_output":
        verdict["requirements"][-1].update(status="incomplete", claim_ids=[])
    models = fake_provider(monkeypatch, draft={"claims": [first, second]}, verdict=verdict)
    result = await upload_product.product_answer(case.request, case.body)
    (receipt,) = [
        record.requirement_diagnostics
        for record in caplog.records
        if record.name == "app.answer.requirement_diagnostics"
    ]
    assert result["analysis"]["complete"] is (case_kind == "complete")
    if case_kind == "source_version":
        assert not calls
        assert receipt["results"][-1]["reason"] == "source_identity_mismatch"
    else:
        assert len(calls) == 1
        assert tuple(calls[0]["required_aspects"]) == refs
        expected = (
            ["quote-0-0"]
            if case_kind == "context_limited"
            else [
                "quote-0-0",
                "quote-2-0",
                "quote-1-0",
            ]
        )
        if case_kind == "complete":
            expected.append("quote-3-0")
        assert [option["id"] for option in calls[0]["evidence"]] == expected
    if case_kind in gaps:
        expected_gap = (
            "candidate_context_limited" if case_kind == "context_limited" else gaps[case_kind][1]
        )
        assert receipt["selection"]["aspects"][-1]["reason"] == expected_gap
        disclosed = result["analysis"]["disclosure_aspects"][-1]
        assert disclosed["ref"] == method and disclosed["reason"] == expected_gap
        if disclosed["selection_status"] == "missing":
            assert "同报告原文未能支持计量方法。" in result["gaps"]
            assert result["answer"].endswith("计量方法。")
    if case_kind in {"complete", "unverified_output"}:
        assert [role for role, _ in models] == ["answer_generation", "answer_verification"]
        generation = json.loads(models[0][1]["messages"][1]["content"])
        assert [ref for ref, _ in generation["context"]["aspect_witnesses"]] == list(refs)
        assert len(receipt["output_coverage"]) == 3
    elif case_kind == "wrong_claim_quote":
        assert [role for role, _ in models] == ["answer_generation"]
        assert result["synthesis"]["reason_code"] == "claim_aspect_witness_missing"
    else:
        assert not models
    if case_kind == "complete":
        assert [claim["requirement_refs"] for claim in result["segments"][1:]] == [["R01"], ["R01"]]
        assert result["analysis"]["requirements"][-1]["claim_ids"] == ["C01", "C02"]
    else:
        assert not result["segments"][0].get("claim_id")


async def test_missing_numeric_keeps_disclosure_unassessed_in_trace(monkeypatch, caplog):
    case = _case_request(monkeypatch, disclosure="收入确认时点是什么？")
    case.manager.file.answer_synthesis.rag_requirement_diagnostics_enabled = True
    case.numeric.answer_slots.clear()
    caplog.set_level(logging.INFO, logger="app.answer.requirement_diagnostics")

    result = await upload_product.product_answer(case.request, case.body)

    assert result["analysis"]["reason_code"] == "composite_numeric_unavailable"
    assert [step for step, _ in case.calls] == ["numeric"]
    (receipt,) = [
        record.requirement_diagnostics
        for record in caplog.records
        if record.name == "app.answer.requirement_diagnostics"
    ]
    numeric, disclosure = receipt["results"]
    assert numeric["status"] == disclosure["status"] == "unassessed"
    assert disclosure["requirement_ref"] == "R01"
    assert disclosure["reason"] == "numeric_dependency_unavailable"
    assert disclosure["unassessed_aspects"] == ("topic", "recognition_timing")


@pytest.mark.parametrize("selector_complete", [True, False])
async def test_requirement_diagnostics_leave_answer_and_outbound_payloads_unchanged(
    monkeypatch, caplog, selector_complete
):
    question = "公司对安装合同的收入确认时点、计量方法和适用条件是什么？"
    caplog.set_level(logging.INFO, logger="app.answer.requirement_diagnostics")
    case = _case_request(monkeypatch, disclosure=question)
    case.manager.file.answer_synthesis.m3a_plan_receipt_enabled = True
    choose_quotes = upload_product.select_quotes
    if not selector_complete:

        async def incomplete(*args, **kwargs):
            decision = await choose_quotes(*args, **kwargs)
            return replace(decision, coverage="incomplete", witnesses=())

        monkeypatch.setattr(upload_product, "select_quotes", incomplete)
    responses = []
    dispatches = []
    for enabled in (False, True):
        case.manager.file.answer_synthesis.rag_requirement_diagnostics_enabled = enabled
        case.calls.clear()
        model_calls = fake_provider(monkeypatch)
        result = await upload_product.product_answer(case.request, case.body)
        result["evidence"].pop("bundle_id")
        if "synthesis" in result:
            result["synthesis"].pop("bundle_id")
            for call in result["synthesis"]["calls"]:
                call.pop("elapsed_ms")
        responses.append(result)
        dispatches.append(([step for step, _ in case.calls], model_calls))
    assert responses[0] == responses[1]
    assert dispatches[0] == dispatches[1]
    (receipt,) = [
        record.requirement_diagnostics
        for record in caplog.records
        if record.name == "app.answer.requirement_diagnostics"
    ]
    assert receipt["joint_complete"] is selector_complete
    assert receipt["stage"] == ("joint_validation" if selector_complete else "quote_selection")
    number, disclosure = receipt["results"]
    assert number["witness_refs"] == ("current",)
    assert disclosure["status"] == ("verified" if selector_complete else "incomplete")
    assert disclosure["attempt_ref"] == "disclosure"
    assert set(disclosure["unassessed_aspects"]) == {
        "topic",
        "recognition_timing",
        "measurement_method",
        "applicability",
    }
    serialized = json.dumps(receipt, ensure_ascii=False)
    assert question not in serialized
    assert case.text.items[0].source_fragments[0].quote not in serialized


@pytest.mark.parametrize(
    ("defect", "expected_steps", "reason"),
    [
        ("missing_number", ["numeric"], "composite_numeric_unavailable"),
        ("missing_prior", ["numeric"], "composite_numeric_unavailable"),
        ("conflicting", ["numeric"], "composite_numeric_unavailable"),
        ("text_only_calibration", ["numeric"], "composite_calibration_unavailable"),
        ("wrong_scoring_policy", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
        ("other_version", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
        ("other_locator", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
        ("other_period", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
        ("incomplete", ["numeric", "disclosure"], "composite_disclosure_unavailable"),
    ],
)
async def test_unmet_inputs_do_not_generate_or_return_a_partial_analysis(
    monkeypatch, defect, expected_steps, reason
):
    case = _case_request(
        monkeypatch,
        formula="current / base - 1" if defect == "missing_prior" else None,
        calibration=COVERAGE_POLICY
        if defect == "text_only_calibration"
        else COMPOSITE_COVERAGE_POLICY,
    )
    if defect == "missing_number":
        case.numeric.answer_slots = []
    elif defect == "missing_prior":
        del case.numeric.items[1]
    elif defect == "conflicting":
        case.numeric.sufficiency = "conflicting"
    elif defect == "wrong_scoring_policy":
        case.text.ranking.config_ref["coverage_policy"] = COVERAGE_POLICY
    elif defect == "other_version":
        case.text.items[0].source_fragments[0].source_version = 2
    elif defect == "other_locator":
        case.text.items[0].source_fragments[0].locator_version = "other-locator"
    elif defect == "other_period":
        case.text.constraints["period_end"] = "2023-12-31"
    elif defect == "incomplete":
        monkeypatch.setattr(
            upload_product, "select_quotes", AsyncMock(return_value=QuoteDecision([], "incomplete"))
        )
    model_calls = fake_provider(monkeypatch)

    result = await upload_product.product_answer(case.request, case.body)

    assert [step for step, _ in case.calls] == expected_steps
    assert model_calls == []
    assert result["answer_mode"] == "fallback"
    assert result["analysis"]["reason_code"] == reason
    assert result["analysis"]["complete"] is False
    assert result["citations"] == result["sources"] == result["evidence"]["answer_slots"] == []
    assert any(not requirement["satisfied"] for requirement in result["analysis"]["requirements"])


async def test_semantic_rejection_does_not_publish_either_claim(monkeypatch):
    case = _case_request(monkeypatch)
    verdict = verification_payload()
    verdict["claims"][0]["status"] = "unsupported"
    model_calls = fake_provider(monkeypatch, verdict=verdict)

    result = await upload_product.product_answer(case.request, case.body)

    assert [role for role, _ in model_calls] == ["answer_generation", "answer_verification"]
    assert result["synthesis_status"] == "failed"
    assert result["analysis"]["reason_code"] == "semantic_support_rejected"
    assert result["analysis"]["complete"] is False
    assert result["evidence"]["sufficiency"] == "sufficient"
    assert result["citations"] == result["sources"] == result["evidence"]["answer_slots"] == []
    assert "12.5" not in result["answer"]
    assert all(not entry["claim_ids"] for entry in result["analysis"]["requirements"])


@pytest.mark.parametrize(
    ("claim_ids", "status", "reason"),
    [
        ([], "incomplete", "composite_disclosure_unavailable"),
        (["C01"], "incomplete", "composite_disclosure_unavailable"),
        (["C02"], "incomplete", "semantic_support_rejected"),
        (["C99"], "incomplete", "output_coverage_rejected"),
        ([], "complete", "output_coverage_rejected"),
    ],
)
async def test_verified_disclosure_gap_survives_an_unsupported_claim(
    monkeypatch, claim_ids, status, reason
):
    from tests.test_answer_synthesis import draft_payload

    case = _case_request(monkeypatch)
    draft = draft_payload()
    draft["claims"].append(
        {**draft["claims"][0], "id": "C02", "text_template": "报告列有逐合同履约进度。"}
    )
    verdict = verification_payload()
    verdict["claims"].append({"claim_id": "C02", "status": "unsupported"})
    verdict["requirements"][0].update(status=status, claim_ids=claim_ids)
    model_calls = fake_provider(monkeypatch, draft=draft, verdict=verdict)

    result = await upload_product.product_answer(case.request, case.body)

    assert [role for role, _ in model_calls] == ["answer_generation", "answer_verification"]
    assert result["analysis"]["reason_code"] == reason
    assert result["answer_mode"] == "fallback" and not result["analysis"]["complete"]
    assert result["citations"] == result["sources"] == result["evidence"]["answer_slots"] == []
    assert not any(segment.get("claim_id") for segment in result["segments"])
    if reason == "composite_disclosure_unavailable":
        assert result["synthesis_status"] == "skipped_evidence"
        assert result["sufficiency"] == "insufficient"
        assert result["evidence"]["text_coverage"] == "incomplete"
        assert not result["analysis"]["requirements"][-1]["satisfied"]
        assert any("未完整覆盖" in gap for gap in result["gaps"])
    else:
        assert result["synthesis_status"] == "failed"


async def test_composite_can_be_disabled_independently_of_text_generation(monkeypatch):
    case = _case_request(monkeypatch)
    assert AnswerSynthesisSection().composite_enabled is True
    case.manager.file.answer_synthesis.composite_enabled = False
    case.manager.file.answer_synthesis.text_evidence_enabled = True
    with pytest.raises(ValidationError, match="尚未启用"):
        await upload_product.product_answer(case.request, case.body)
    assert not case.calls
    case.session.add.assert_not_called()


async def test_server_limitations_are_preserved_outside_disclosure_verdicts(monkeypatch):
    from tests.test_answer_synthesis import draft_payload

    case = _case_request(monkeypatch)
    warning = "解析器版本按应用版本绑定。"
    case.text.warnings = [warning]
    draft = draft_payload()
    draft["claims"].append(
        {
            "id": "C02",
            "type": "limitation",
            "text_template": warning,
            "quote_refs": [],
            "numeric_refs": [],
            "requirement_refs": [],
            "derivation_ref": None,
            "limitation_ref": "L01",
        }
    )
    calls = fake_provider(monkeypatch, draft=draft)
    result = await upload_product.product_answer(case.request, case.body)
    assert result["analysis"]["complete"]
    assert result["answer"].count(warning) == 1
    payload = json.loads(calls[1][1]["messages"][1]["content"])
    assert [claim["id"] for claim in payload["draft"]["claims"]] == ["C01"]
    assert payload["context"]["limitations"] == [["L01", warning]]
    assert result["analysis"]["requirements"][-1]["claim_ids"] == ["C01"]


@pytest.mark.parametrize(
    ("text", "rejected"),
    [
        ("前一期的经营现金流增加。", False),
        ("二手设备需求增加。", False),
        ("二手设备增长百分之二。", True),
        ("第前一期", True),
        ("九十天或以下", True),
        ("三个月或更短", True),
    ],
)
def test_disclosure_numeric_word_boundaries(text, rejected):
    from app.answer.validation import _has_numeric_expression

    assert _has_numeric_expression(text, disclosure_only=True) is rejected
