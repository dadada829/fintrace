"""ADR-0073 M3 的联合证据、子需求映射及原子回退。"""

import json
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest

from app.answer.composite import bind_composite_number
from app.answer.planner import Output, plan_disclosure, validate_steps
from app.api.product_quotes import QuoteDecision, coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.routers.upload_product import ProductAnswerRequest
from app.config.models import AnswerSynthesisSection
from app.errors import ValidationError
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY, COVERAGE_POLICY
from app.rag.evaluation import CalibrationRegistry, ScoreCalibration
from tests.test_answer_presentation import _case
from tests.test_answer_synthesis import fake_provider, manager_for, text_case, verification_payload
from tests.test_upload_product_contracts import bundle

_DISCLOSURE = "公司如何确认收入？"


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
        rate = formula == "current / base - 1"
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


def _case_request(monkeypatch, *, formula=None, calibration=COMPOSITE_COVERAGE_POLICY):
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
        (UUID(fragment.doc_id), fragment.document_hash, fragment.source_version, "报告.pdf")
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

    async def retrieve_bundle(deps, *, body, deadline, structured_only=False):
        calls.append(("numeric" if structured_only else "disclosure", deadline))
        if structured_only:
            assert body.query == numeric.query
            return numeric
        assert body.query == _DISCLOSURE
        assert body.allowed_doc_ids == [doc_id]
        assert str(body.entity_id) == current.entity_id
        assert body.manifest.parser_version == anchor.parser_version
        assert deps.calibration_config["coverage_policy"] == COMPOSITE_COVERAGE_POLICY
        return text

    async def select_quotes(
        request, model, principal, *, deadline, disclosure_only, request_budget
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
        lambda _: retrieve.RetrievalDeps(factory, None, None, calibrations=registry),
    )
    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieve_bundle)
    monkeypatch.setattr(retrieve, "bundle_to_model", lambda model: model)
    monkeypatch.setattr(upload_product, "select_quotes", select_quotes)
    body = ProductAnswerRequest(
        query=numeric.query,
        disclosure_query=_DISCLOSURE,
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


@pytest.mark.parametrize(
    ("defect", "expected_steps", "reason"),
    [
        ("missing_number", ["numeric"], "composite_numeric_unavailable"),
        ("missing_prior", ["numeric"], "composite_numeric_unavailable"),
        ("conflicting", ["numeric"], "composite_numeric_unavailable"),
        ("text_only_calibration", ["numeric"], "composite_calibration_unavailable"),
        ("wrong_scoring_policy", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
        ("other_version", ["numeric", "disclosure"], "composite_disclosure_ineligible"),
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
