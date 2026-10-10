"""公开批准160题的路由回归及真实11项计算输入；不连接在线模型。"""

from __future__ import annotations

import json
import sys
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.calculations import calculate_metric
from app.facts.models import PeriodType, Scope
from app.facts.query import FactSource, FactView
from app.rag.facts_scope import ScopedFactView
from app.rag.models import ComparisonKind, Intent, ProbeReason, RouteChannel
from app.rag.query_analysis import ExplicitConstraints, analyze, match_query_metrics
from app.rag.structured import compute_growth, decide_route

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import Case, GoldManifest  # noqa: E402
from scripts.p3_public_preaccept import public_target_metric  # noqa: E402

GOLD = GoldManifest.model_validate_json(
    (ROOT / "docs/evaluation/p3/public-live-binding-v1/gold.json").read_bytes()
)
DOC = uuid.UUID(int=1)
ENTITY = uuid.UUID(int=2)


def parsed_case(case):
    identity = case.financial_identities[0] if case.financial_identities else None
    return analyze(
        case.query,
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code=public_target_metric(case),
            scope=Scope(identity.scope) if identity else None,
            period_start=date.fromisoformat(identity.period_start)
            if identity and identity.period_start
            else None,
            period_end=date.fromisoformat(identity.period_end) if identity else None,
            period_type=PeriodType(identity.period_type) if identity else None,
            currency=identity.currency if identity else None,
        ),
    )


def input_fact(truth):
    i, src = truth.identity, truth.sources[0]
    return ScopedFactView(
        fact=FactView(
            fact_id=uuid.uuid5(uuid.NAMESPACE_URL, i.model_dump_json()),
            entity_id=ENTITY,
            metric_code=i.metric_code,
            scope=i.scope,
            period_type=PeriodType(i.period_type),
            period_start=date.fromisoformat(i.period_start) if i.period_start else None,
            period_end=date.fromisoformat(i.period_end),
            unit=i.unit,
            scale=i.scale,
            currency=i.currency,
            value=Decimal(truth.value),
            label=src.row_label,
            extractor="rule",
            confidence=Decimal("1"),
            unit_source="table",
            period_precision="exact",
            xbrl_agreement="no_data",
            source=FactSource(
                src.locator.table_ordinal,
                src.locator.row,
                src.locator.col,
                uuid.uuid5(uuid.NAMESPACE_URL, src.quote_sha256),
                None,
            ),
            chosen_reason=None,
        ),
        doc_id=DOC,
        file_hash=src.source_sha256,
    )


@pytest.mark.parametrize("case", GOLD.cases, ids=lambda c: c.gold_id)
def test_every_approved_public_intent_is_parsed_by_rules(case):
    assert len(GOLD.cases) == 160
    parsed = parsed_case(case)
    assert parsed.intent.value == case.intent
    if parsed.intent in (Intent.TEXT_EVIDENCE, Intent.DIAGNOSTIC):
        assert decide_route(parsed, ()).channel.value == case.route


@pytest.mark.parametrize(
    "case", [c for c in GOLD.cases if c.route == "calculation"], ids=lambda c: c.gold_id
)
def test_real_approved_computation_uses_both_complete_inputs_and_correct_formula(case):
    parsed = parsed_case(case)
    expected = case.answer_slots[0]
    inputs = [input_fact(t) for t in expected.calculation.inputs]
    if parsed.comparison:
        assert parsed.comparison.kind is ComparisonKind.ABSOLUTE_DELTA
        assert parsed.comparison.base_period is not None
        assert (
            str(parsed.comparison.base_period.period_end)
            == expected.calculation.inputs[1].identity.period_end
        )
        outcome = decide_route(
            parsed, [inputs[0]], prior_facts=[inputs[1]], comparison_output=parsed.comparison.output
        )
        assert outcome.numeric.calc_formula == "current - base"
    else:
        calc = calculate_metric(parsed.constraints.metric_code, [f.fact for f in inputs])
        outcome = decide_route(parsed, inputs, calc=calc, calc_direct=inputs, calc_inputs=inputs)
    assert outcome.channel is RouteChannel.CALCULATION
    assert outcome.reason is ProbeReason.CALCULATED
    assert set(outcome.numeric.input_fact_ids) == {f.fact_id for f in inputs}
    if parsed.comparison:
        assert outcome.numeric.input_fact_ids == tuple(f.fact_id for f in inputs)
    assert outcome.numeric.calc_formula == expected.calculation.formula
    assert abs(outcome.numeric.value - Decimal(expected.value)) <= Decimal("0.000001")
    assert outcome.numeric.unit == expected.unit and outcome.numeric.scale == expected.scale


def test_derived_metric_request_is_not_overridden_with_its_first_input():
    case = next(c for c in GOLD.cases if c.gold_id == "guide50-debt-to-assets-apple")
    assert case.financial_identities[0].metric_code == "total_liabilities"
    assert public_target_metric(case) == "debt_to_assets"
    raw = case.model_dump()
    raw["query"] = "What is consolidated total liabilities?"
    assert public_target_metric(Case.model_validate(raw)) == "total_liabilities"


@pytest.mark.parametrize(
    "mutator,reason",
    [
        (
            lambda f: replace(f, fact=replace(f.fact, metric_code="operating_income")),
            ProbeReason.IDENTITY_MISMATCH,
        ),
        (
            lambda f: replace(f, fact=replace(f.fact, period_type=PeriodType.DURATION)),
            ProbeReason.PERIOD_INCOMPARABLE,
        ),
        (lambda f: replace(f, fact=replace(f.fact, currency="EUR")), ProbeReason.IDENTITY_MISMATCH),
    ],
)
def test_two_dates_do_not_allow_incompatible_inputs(mutator, reason):
    case = next(c for c in GOLD.cases if c.gold_id == "public160-delta-amzn-2025")
    current, base = [input_fact(t) for t in case.answer_slots[0].calculation.inputs]
    growth = compute_growth(current, mutator(base), ComparisonKind.ABSOLUTE_DELTA, output="delta")
    assert growth.reason == reason.value
    assert growth.delta is None


def test_delta_does_not_require_division_by_the_base_value():
    case = next(c for c in GOLD.cases if c.gold_id == "public160-delta-amzn-2025")
    current, base = [input_fact(t) for t in case.answer_slots[0].calculation.inputs]
    zero = replace(base, fact=replace(base.fact, value=Decimal("0")))
    delta = compute_growth(current, zero, ComparisonKind.ABSOLUTE_DELTA, output="delta")
    assert delta.reason is None and delta.delta_in_unit == current.value
    assert delta.rate is None
    rate = compute_growth(current, zero, ComparisonKind.ABSOLUTE_DELTA, output="rate")
    assert rate.reason == ProbeReason.ZERO_DENOMINATOR.value


@pytest.mark.parametrize(
    "query",
    [
        "资产总计从2024-12-31到2023-12-31的变化额是多少？",
        "资产总计从2023-12-31到2024-12-31到2025-12-31的变化额是多少？",
        "资产总计从2023-02-30到2024-12-31的变化额是多少？",
    ],
)
def test_invalid_or_unselected_comparison_dates_cannot_choose_a_fact_value(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids=[DOC], entity_id=ENTITY))
    outcome = decide_route(parsed, ())
    assert outcome.numeric is None
    assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY


@pytest.mark.parametrize("label", ["total-assets-acquired", "total-assets-measured-at-fair-value"])
def test_hyphen_variants_preserve_existing_acquisition_and_fair_value_exclusions(label):
    assert match_query_metrics(f"What is consolidated {label}?") == ()


def test_main_computed_target_precedes_later_input_aliases_without_explicit_metric():
    case = next(c for c in GOLD.cases if c.gold_id == "guide50-debt-to-assets-apple")
    parsed = analyze(
        case.query, explicit=ExplicitConstraints(allowed_doc_ids=[DOC], entity_id=ENTITY)
    )
    assert parsed.constraints.metric_code == "debt_to_assets"
    assert parsed.intent is Intent.COMPUTE


@pytest.mark.parametrize(
    "proposal",
    [
        p
        for p in json.loads(
            (
                ROOT
                / "docs/evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json"
            ).read_bytes()
        )["proposals"]
        if p["control"]["category"] == "ambiguous"
    ],
    ids=lambda p: p["control"]["control_id"],
)
def test_actual_unselected_date_request_is_not_a_which_disclosure_question(proposal):
    parsed = analyze(
        proposal["control"]["query"],
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
        ),
    )
    outcome = decide_route(parsed, ())
    assert parsed.intent is Intent.FACT_QUERY
    assert outcome.channel is RouteChannel.CLARIFY
    assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY
    assert outcome.numeric is None
