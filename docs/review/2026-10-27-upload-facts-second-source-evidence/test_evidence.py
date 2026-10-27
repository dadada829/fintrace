"""只用冻结的真实事实与SEC响应验证比较边界；不联网、不写库。"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.models import (
    Agreement,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.facts.production import producer_digest
from app.facts.validation import OfficialObservation, validate_candidate


def load(name):
    return json.loads((BASE / name).read_bytes())


def candidate(raw):
    return FactCandidate(
        metric_code=raw["metric_code"],
        value=Decimal(raw["value"]),
        source_table_ordinal=raw["source_table_ordinal"],
        source_cell=tuple(raw["source_cell"]),
        label=raw["label"],
        period_end=date.fromisoformat(raw["period_end"]),
        period_start=date.fromisoformat(raw["period_start"]) if raw["period_start"] else None,
        period_type=PeriodType(raw["period_type"]),
        scope=Scope(raw["scope"]),
        unit=raw["unit"],
        scale=raw["scale"],
        currency=raw["currency"],
        period_precision=PeriodPrecision(raw["period_precision"]),
        unit_source=UnitSource(raw["unit_source"]),
        source_concept=raw["source_concept"],
    )


@pytest.fixture(scope="module")
def data():
    observations = []
    for raw in load("official-observations.json"):
        fields = {k: v for k, v in raw.items() if k != "ticker"}
        for key in ("value", "rounding_quantum"):
            if fields[key] is not None:
                fields[key] = Decimal(fields[key])
        for key in ("period_end", "period_start", "filed_at"):
            if fields[key]:
                fields[key] = date.fromisoformat(fields[key])
        fields["scope"] = Scope(fields["scope"])
        fields["period_type"] = PeriodType(fields["period_type"])
        observations.append(OfficialObservation(**fields))
    return load("comparisons.json"), observations


def matched(data, code, ticker="CVX", end="2025-12-31"):
    raw = next(
        x
        for x in data[0]
        if x["ticker"] == ticker
        and x["candidate"]["metric_code"] == code
        and x["candidate"]["period_end"] == end
        and x["validation"]["agreement"] == "match"
    )
    return (
        candidate(raw["candidate"]),
        raw["accession"],
        ("93410" if ticker == "CVX" else "1943896"),
    )


@pytest.mark.parametrize("ticker", ["CVX", "RBRK"])
def test_raw_official_archive_identity_hash_and_bound_accession(ticker):
    archive = next(x for x in load("source-archives.json") if x["ticker"] == ticker)
    compressed = (BASE / archive["file"]).read_bytes()
    assert hashlib.sha256(compressed).hexdigest() == archive["compressed_sha256"]
    body = gzip.decompress(compressed)
    assert hashlib.sha256(body).hexdigest() == archive["body_sha256"]
    payload = json.loads(body)
    binding = load("version-bindings.json")[ticker]
    assert str(int(payload["cik"])) == binding["cik"]
    selected = [
        r
        for concept in payload["facts"]["us-gaap"].values()
        for rows in concept.get("units", {}).values()
        for r in rows
        if r.get("accn") == binding["accessionNumber"]
    ]
    assert selected and all(
        r["form"] == "10-K" and r["filed"] == binding["filingDate"] for r in selected
    )


def test_all_191_results_replay_from_frozen_references(data):
    counts = Counter()
    for raw in data[0]:
        cik = "93410" if raw["ticker"] == "CVX" else "1943896"
        result = validate_candidate(
            candidate(raw["candidate"]), data[1], entity_key=cik, accession=raw["accession"]
        )
        assert result.agreement.value == raw["validation"]["agreement"]
        assert (str(result.reference_value) if result.reference_value is not None else None) == raw[
            "validation"
        ]["reference_value"]
        counts[result.agreement.value] += 1
    assert dict(counts) == {"match": 106, "no_data": 85}


def test_wrong_entity_never_matches(data):
    c, accession, _ = matched(data, "total_assets")
    assert (
        validate_candidate(c, data[1], entity_key="1943896", accession=accession).agreement
        == Agreement.NO_DATA
    )


def test_every_actual_match_uses_one_eligible_concept_after_source_binding(data):
    for raw in data[0]:
        if raw["validation"]["agreement"] != "match":
            continue
        c = candidate(raw["candidate"])
        cik = "93410" if raw["ticker"] == "CVX" else "1943896"
        matched = [
            o
            for o in data[1]
            if o.entity_key == cik
            and o.accession == raw["accession"]
            and (o.metric_code, o.currency, o.scope, o.period_type, o.period_start, o.period_end)
            == (c.metric_code, c.currency, c.scope, c.period_type, c.period_start, c.period_end)
            and (c.source_concept is None or o.concept == c.source_concept)
        ]
        assert len({o.concept for o in matched}) == 1


def test_wrong_filing_version_never_matches(data):
    c, _, cik = matched(data, "total_assets")
    other = load("version-bindings.json")["RBRK"]["accessionNumber"]
    assert (
        validate_candidate(c, data[1], entity_key=cik, accession=other).agreement
        == Agreement.NO_DATA
    )


def test_wrong_currency_is_not_converted_or_guessed(data):
    c, accession, cik = matched(data, "total_assets")
    assert (
        validate_candidate(
            replace(c, currency="EUR"), data[1], entity_key=cik, accession=accession
        ).agreement
        == Agreement.NO_DATA
    )


def test_wrong_duration_start_does_not_borrow_annual_number(data):
    c, accession, cik = matched(data, "cfo_operating")
    assert (
        validate_candidate(
            replace(c, period_start=date(2025, 4, 1)), data[1], entity_key=cik, accession=accession
        ).agreement
        == Agreement.NO_DATA
    )


def test_wrong_scale_produces_mismatch(data):
    c, accession, cik = matched(data, "total_assets")
    assert c.scale == 1000000
    assert (
        validate_candidate(
            replace(c, scale=1), data[1], entity_key=cik, accession=accession
        ).agreement
        == Agreement.MISMATCH
    )


def test_distinct_total_and_parent_income_are_not_chosen_by_equal_value(data):
    c, accession, cik = matched(data, "net_income")
    assert c.source_concept == "ProfitLoss"
    original = validate_candidate(c, data[1], entity_key=cik, accession=accession)
    assert original.reference_value == Decimal("12485000000")
    ambiguous = validate_candidate(
        replace(c, source_concept=None), data[1], entity_key=cik, accession=accession
    )
    assert ambiguous.agreement == Agreement.NO_DATA and "异值" in ambiguous.reason


def test_other_accessions_remain_unverified(data):
    restricted = [
        x
        for x in data[0]
        if x.get("no_data_category") == "only_other_accessions_or_restated_records_available"
    ]
    assert len(restricted) == 6 and all(
        x["validation"]["agreement"] == "no_data" for x in restricted
    )


def test_frozen_original_facts_and_default_product_state_are_preserved():
    facts = load("facts-before-validation.json")
    summary = load("summary.json")
    assert len(facts) == 191 and {x["xbrl_agreement"] for x in facts} == {"no_data"}
    assert summary["reader_identity"]["can_update"] is False
    assert summary["reader_identity"]["transaction_read_only"] == "on"
    assert summary["fact_writes"] == summary["model_calls"] == summary["gold_delta"] == 0
    assert not summary["production_enabled"]
    assert producer_digest() == summary["producer_app_sha256"]
