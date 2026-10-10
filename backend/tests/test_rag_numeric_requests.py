"""公开实测的 12 条错误金额请求直接回归，另验原单位及未调参措辞。"""

from __future__ import annotations

import json
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.models import PeriodType
from app.facts.query import FactSource, FactView
from app.rag.evaluation import EvaluationInput, Sufficiency, evaluate
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import HydratedFact, SourceFragment, SourceLocator, StructuredHydration
from app.rag.models import Intent, ProbeReason, RouteChannel
from app.rag.numeric_requests import numeric_request_gap
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.structured import decide_route, run_structured

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "docs/evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json"
CONTROLS = [
    p
    for p in json.loads(PACKET.read_bytes())["proposals"]
    if p["control"]["category"] in ("zero_denominator", "unknown_unit")
]


def actual_input(proposal):
    truths = json.loads(
        (ROOT / "backend/tests/fixtures/p3/public-live-seed-truths-v1.json").read_bytes()
    )
    truth = truths[proposal["precondition"]["seed_case_ids"][0]]
    identity, source = truth["identity"], truth["sources"][0]
    entity, doc, fact_id, cell = (
        uuid.uuid5(uuid.NAMESPACE_URL, k)
        for k in (
            identity["entity_key"],
            identity["document_id"],
            proposal["control"]["control_id"],
            source["quote_sha256"],
        )
    )
    fact = ScopedFactView(
        fact=FactView(
            fact_id=fact_id,
            entity_id=entity,
            metric_code=identity["metric_code"],
            scope=identity["scope"],
            period_type=PeriodType(identity["period_type"]),
            period_start=date.fromisoformat(identity["period_start"])
            if identity["period_start"]
            else None,
            period_end=date.fromisoformat(identity["period_end"]),
            unit=identity["unit"],
            scale=identity["scale"],
            currency=identity["currency"],
            value=Decimal(truth["value"]),
            label=source["row_label"],
            extractor="rule",
            confidence=Decimal("1"),
            unit_source="table",
            period_precision="exact",
            xbrl_agreement="no_data",
            source=FactSource(1, 2, 3, cell, None),
            chosen_reason=None,
        ),
        doc_id=doc,
        file_hash=source["source_sha256"],
    )
    locator = source["locator"]
    fragment = SourceFragment(
        doc_id=doc,
        document_hash=source["source_sha256"],
        source_version=1,
        parser_version="public-live-regression-v1",
        locator_version="locator-v1",
        quote_normalization_version="quote-norm-v1",
        quote=source["quote"],
        quote_normalized=source["quote"],
        quote_hash=source["quote_sha256"],
        locators=(
            SourceLocator(
                page_no=locator["page"],
                bbox=locator["bbox"],
                table_ordinal=locator["table_ordinal"],
                row_idx=locator["row"],
                col_idx=locator["col"],
            ),
        ),
    )
    parsed = analyze(
        proposal["control"]["query"],
        explicit=ExplicitConstraints(allowed_doc_ids=[doc], entity_id=entity),
    )
    hydration = StructuredHydration(
        items=(HydratedFact(fact=fact, fragment=fragment),), dropped=(), requested=1
    )
    return parsed, fact, hydration


@pytest.mark.parametrize("proposal", CONTROLS, ids=lambda p: p["control"]["control_id"])
def test_real_failed_request_cannot_answer_with_original_asset_value(proposal):
    parsed, fact, hydration = actual_input(proposal)
    outcome = decide_route(parsed, [fact])
    expected_reason = (
        ProbeReason.UNSUPPORTED_EXPRESSION
        if proposal["control"]["category"] == "zero_denominator"
        else ProbeReason.OUTPUT_UNIT_UNKNOWN
    )
    assert outcome.reason is expected_reason
    assert outcome.numeric is None
    bundle = evaluate(
        EvaluationInput(parsed=parsed, outcome=outcome, structured_hydration=hydration)
    )
    assert bundle.sufficiency is Sufficiency.INSUFFICIENT
    assert not bundle.answer_slots
    assert expected_reason.value in bundle.reason_codes
    assert bundle.gaps
    # 与原故障相同的唯一资产事实确实可输出；测试不能靠缺失水合/无值来“通过”。
    original = replace(
        parsed, unsupported_expression=False, requested_output_unit=None, intent=Intent.FACT_QUERY
    )
    old_outcome = decide_route(original, [fact])
    old_bundle = evaluate(
        EvaluationInput(parsed=original, outcome=old_outcome, structured_hydration=hydration)
    )
    assert old_bundle.sufficiency is Sufficiency.SUFFICIENT
    assert old_bundle.answer_slots[0].value == fact.value
    # 即使上层误传旧探针的数值，交付层也不能放行。
    stale = evaluate(
        EvaluationInput(parsed=parsed, outcome=old_outcome, structured_hydration=hydration)
    )
    assert stale.sufficiency is Sufficiency.INSUFFICIENT
    assert not stale.answer_slots


@pytest.mark.asyncio
async def test_rejected_expression_does_not_load_facts_or_call_models():
    parsed, _, _ = actual_input(CONTROLS[0])

    class ForbiddenSession:
        async def execute(self, *args, **kwargs):
            raise AssertionError("拒绝的变换不应查询事实")

    outcome = await run_structured(ForbiddenSession(), parsed)
    assert outcome.channel is RouteChannel.CALCULATION
    assert outcome.numeric is None


@pytest.mark.parametrize(
    "query",
    [
        "Divide total assets by two.",
        "Multiply total assets by three.",
        "Subtract total assets from liabilities.",
        "资产总计除以该金额减去自身。",
    ],
)
def test_other_explicit_arithmetic_cannot_silently_become_a_fact_query(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids=[uuid.UUID(int=1)]))
    assert parsed.intent is Intent.COMPUTE
    assert numeric_request_gap(parsed)[0] is ProbeReason.UNSUPPORTED_EXPRESSION


@pytest.mark.parametrize(
    "unit,scale,currency,reason",
    [
        ("millions", 1000000, "USD", None),
        ("USD millions", 1000000, "USD", None),
        ("人民币百万元", 1000000, "CNY", None),
        ("billions", 1000000, "USD", ProbeReason.OUTPUT_UNIT_CONVERSION_UNSUPPORTED),
        ("EUR millions", 1000000, "USD", ProbeReason.OUTPUT_UNIT_CONVERSION_UNSUPPORTED),
        ("credits", 1000000, "USD", ProbeReason.OUTPUT_UNIT_UNKNOWN),
        ("millions of credits", 1000000, "USD", ProbeReason.OUTPUT_UNIT_UNKNOWN),
        ("dollars", 1, "CNY", ProbeReason.OUTPUT_UNIT_UNKNOWN),
        ("EUR dollars", 1, "EUR", ProbeReason.OUTPUT_UNIT_UNKNOWN),
        ("RMB dollars", 1, "CNY", ProbeReason.OUTPUT_UNIT_UNKNOWN),
        ("USD dollars", 1, "USD", None),
        ("HKD dollars", 1, "HKD", None),
    ],
)
def test_units_require_exact_definition_scale_and_currency(unit, scale, currency, reason):
    parsed = analyze(
        f"Express total assets in {unit}.",
        explicit=ExplicitConstraints(allowed_doc_ids=[uuid.UUID(int=1)]),
    )
    gap = numeric_request_gap(parsed, scale=scale, currency=currency)
    assert (gap[0] if gap else None) is reason


@pytest.mark.parametrize("unit", ["billions", "EUR millions"])
def test_final_delivery_rejects_a_known_unit_without_performing_conversion(unit):
    parsed, fact, hydration = actual_input(CONTROLS[0])
    parsed = replace(
        parsed, unsupported_expression=False, requested_output_unit=unit, intent=Intent.FACT_QUERY
    )
    outcome = decide_route(parsed, [fact])
    assert outcome.numeric is not None  # 原生事实仍可核验；它不是请求的换算结果。
    bundle = evaluate(
        EvaluationInput(parsed=parsed, outcome=outcome, structured_hydration=hydration)
    )
    assert bundle.sufficiency is Sufficiency.INSUFFICIENT
    assert not bundle.answer_slots
    assert ProbeReason.OUTPUT_UNIT_CONVERSION_UNSUPPORTED.value in bundle.reason_codes
    assert bundle.gaps


@pytest.mark.parametrize("unit", ["millions", "USD millions", "the report's original units"])
def test_matching_native_unit_keeps_original_fact_answer(unit):
    parsed, fact, hydration = actual_input(CONTROLS[0])
    parsed = analyze(
        f"Express total assets in {unit}.",
        explicit=ExplicitConstraints(
            allowed_doc_ids=parsed.constraints.allowed_doc_ids,
            entity_id=parsed.constraints.entity_id,
        ),
    )
    bundle = evaluate(
        EvaluationInput(
            parsed=parsed, outcome=decide_route(parsed, [fact]), structured_hydration=hydration
        )
    )
    assert bundle.sufficiency is Sufficiency.SUFFICIENT
    assert bundle.answer_slots[0].value == fact.value


def test_every_approved_public_query_keeps_native_units_and_has_no_arithmetic_guard():
    gold = json.loads(
        (ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json").read_bytes()
    )
    assert len(gold["cases"]) == 160
    for case in gold["cases"]:
        parsed = analyze(
            case["query"], explicit=ExplicitConstraints(allowed_doc_ids=[uuid.UUID(int=1)])
        )
        assert not parsed.unsupported_expression, case["gold_id"]
        assert parsed.requested_output_unit is None, case["gold_id"]


@pytest.mark.parametrize(
    "query,intent",
    [
        (
            "Why divide operating income by total revenue when discussing profitability?",
            Intent.TEXT_EVIDENCE,
        ),
        ("为什么把营业利润除以营业收入？请提供原文说明。", Intent.TEXT_EVIDENCE),
        (
            "Explain why management may express total assets in different units.",
            Intent.TEXT_EVIDENCE,
        ),
        ("分析资产总计乘以杠杆系数的风险。", Intent.DIAGNOSTIC),
    ],
)
def test_discussion_of_an_expression_is_not_a_request_to_execute_it(query, intent):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids=[uuid.UUID(int=1)]))
    assert parsed.intent is intent
    assert not parsed.unsupported_expression
    assert parsed.requested_output_unit is None


def test_real_maotai_cny_fact_cannot_answer_an_unspecified_dollars_request():
    proposal = next(
        p for p in CONTROLS if p["control"]["control_id"] == "proposal-dev-unknown_unit-3"
    )
    parsed, fact, hydration = actual_input(proposal)
    assert fact.currency == "CNY" and fact.scale == 1
    parsed = analyze(
        parsed.query.replace("undefined_credit_units", "dollars"),
        explicit=ExplicitConstraints(
            allowed_doc_ids=parsed.constraints.allowed_doc_ids,
            entity_id=parsed.constraints.entity_id,
        ),
    )
    outcome = decide_route(parsed, [fact])
    bundle = evaluate(
        EvaluationInput(parsed=parsed, outcome=outcome, structured_hydration=hydration)
    )
    assert outcome.reason is ProbeReason.OUTPUT_UNIT_UNKNOWN
    assert bundle.sufficiency is Sufficiency.INSUFFICIENT
    assert not bundle.answer_slots
    assert bundle.gaps
