"""真实 SEC 数据子集回归；季度/全年、单位、重述与负向差异。"""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.facts.metric_dict import by_code
from app.facts.models import (
    Agreement,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.facts.validation import OfficialObservation, validate_candidate
from app.facts.xbrl import CONCEPT_MAP, parse_companyfacts


def observations():
    path = Path(__file__).parent / "fixtures/p2/320193-companyfacts.json"
    return parse_companyfacts(json.loads(path.read_text(encoding="utf-8")))


def candidate(observation):
    return FactCandidate(
        observation.metric_code,
        observation.value / 1_000_000,
        0,
        (1, 1),
        period_end=observation.period_end,
        period_start=observation.period_start,
        period_type=observation.period_type,
        scope=observation.scope,
        currency=observation.currency,
        unit="million",
        scale=1_000_000,
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource.TABLE,
    )


def test_real_sec_assets_match_and_changed_value_is_mismatch():
    refs = observations()
    reference = next(obs for obs in refs if obs.metric_code == "total_assets")
    c = candidate(reference)
    assert validate_candidate(c, [reference], entity_key="320193").agreement == Agreement.MATCH
    bad = replace(c, value=c.value + Decimal("1000000"))
    assert validate_candidate(bad, [reference], entity_key="320193").agreement == Agreement.MISMATCH


def test_real_durations_do_not_match_different_start_or_scope():
    reference = next(
        obs for obs in observations() if obs.metric_code == "cfo_operating" and obs.period_start
    )
    c = candidate(reference)
    assert validate_candidate(c, [reference], entity_key="320193").agreement == Agreement.MATCH
    assert (
        validate_candidate(
            replace(c, period_start=None), [reference], entity_key="320193"
        ).agreement
        == Agreement.NO_DATA
    )
    assert (
        validate_candidate(
            c, [replace(reference, entity_key="789019")], entity_key="320193"
        ).agreement
        == Agreement.NO_DATA
    )
    assert (
        validate_candidate(c, [replace(reference, currency="CNY")], entity_key="320193").agreement
        == Agreement.NO_DATA
    )


def test_ambiguous_restatement_is_not_chosen_by_order():
    reference = next(obs for obs in observations() if obs.metric_code == "total_assets")
    other = replace(reference, value=reference.value + 1_000_000, accession="restated")
    c = candidate(reference)
    result = validate_candidate(c, [reference, other], entity_key="320193")
    assert result.agreement == Agreement.NO_DATA and "异值" in result.reason
    assert (
        validate_candidate(
            c, [reference, other], entity_key="320193", accession=reference.accession
        ).agreement
        == Agreement.MATCH
    )


def test_bound_filing_keeps_disagreement_between_exact_concept_values():
    ref = next(obs for obs in observations() if obs.metric_code == "total_assets")
    primary = replace(ref, value=Decimal("1294027000"), rounding_quantum=Decimal(1000))
    different = replace(primary, value=Decimal("1294029000"))
    result = validate_candidate(
        candidate(primary), [primary, different], entity_key=ref.entity_key, accession=ref.accession
    )
    assert result.agreement == Agreement.MISMATCH
    assert result.reference_value is None and result.difference is None
    assert result.source_urls == (primary.source_url,)

    for alternative in (
        replace(different, concept="AnotherConcept"),
        replace(different, value=primary.value + 1000),
    ):
        result = validate_candidate(
            candidate(primary),
            [primary, alternative],
            entity_key=ref.entity_key,
            accession=ref.accession,
        )
        assert result.agreement == Agreement.NO_DATA


def test_rounding_and_year_precision_are_distinct():
    reference = replace(
        next(obs for obs in observations() if obs.metric_code == "total_assets"),
        value=Decimal("100000400000"),
    )
    c = replace(candidate(reference), value=Decimal("100000"))
    assert (
        validate_candidate(c, [reference], entity_key="320193").agreement == Agreement.ROUNDING_DIFF
    )
    assert (
        validate_candidate(
            replace(c, period_precision=PeriodPrecision.YEAR), [reference], entity_key="320193"
        ).agreement
        == Agreement.NO_DATA
    )


def test_per_share_precision_does_not_hide_a_material_eps_difference():
    source = next(obs for obs in observations() if obs.metric_code == "basic_eps")
    reference = replace(source, value=Decimal("0.7038"))
    c = replace(candidate(reference), value=Decimal("0.7061"), unit="per_share", scale=1)

    result = validate_candidate(c, [reference], entity_key="320193")

    assert result.agreement == Agreement.MISMATCH
    assert result.difference == Decimal("0.0023")


def test_per_share_rounding_uses_the_reported_decimal_place():
    source = next(obs for obs in observations() if obs.metric_code == "basic_eps")
    reference = replace(source, value=Decimal("0.7038"))
    c = replace(candidate(reference), value=Decimal("0.70"), unit="per_share", scale=1)

    result = validate_candidate(c, [reference], entity_key="320193")

    assert result.agreement == Agreement.ROUNDING_DIFF


def test_reference_reported_precision_is_included_in_rounding_classification():
    reference = OfficialObservation(
        metric_code="total_assets",
        value=Decimal("100000"),
        currency="CNY",
        period_end=date(2024, 12, 31),
        period_start=None,
        scope=Scope.CONSOLIDATED,
        period_type=PeriodType.POINT_IN_TIME,
        entity_key="002594",
        source_url="https://www.cninfo.com.cn/new/snapshot/companyDetailCn?code=002594",
        concept="总资产",
        scale=1_000_000,
        rounding_quantum=Decimal(1),
    )
    candidate = FactCandidate(
        metric_code="total_assets",
        value=Decimal("100000400000"),
        source_table_ordinal=1,
        source_cell=(1, 1),
        period_end=date(2024, 12, 31),
        period_start=None,
        period_type=PeriodType.POINT_IN_TIME,
        scope=Scope.CONSOLIDATED,
        unit="元",
        scale=1,
        currency="CNY",
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource.TABLE,
    )

    rounded = validate_candidate(candidate, [reference], entity_key="002594")
    beyond_source_precision = validate_candidate(
        replace(candidate, value=Decimal("100000600000")), [reference], entity_key="002594"
    )

    assert rounded.agreement == Agreement.ROUNDING_DIFF
    assert beyond_source_precision.agreement == Agreement.MISMATCH


def test_concept_map_has_thirty_supported_core_metrics():
    assert len(CONCEPT_MAP) >= 30
    assert all(by_code(code) is not None for code in CONCEPT_MAP)
    assert all(
        obs.period_type in {PeriodType.DURATION, PeriodType.POINT_IN_TIME} for obs in observations()
    )
