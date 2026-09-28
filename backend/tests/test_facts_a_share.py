"""新浪 A 股期间适配与三家公司真实年报独立来源金标准。"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import cast

import pytest

from app.facts.a_share import normalize_sina_report
from app.facts.extractor import extract_facts
from app.facts.models import Agreement, PeriodPrecision, PeriodType, Scope
from app.facts.validation import OfficialObservation, validate_candidate
from app.ingest.models import StatementKind, TableData

FIXTURES = Path(__file__).parent / "fixtures/p2"
TICKERS = {"000001": "sz000001", "600519": "sh600519", "601318": "sh601318"}
PERIOD_ENDS = {
    date(2023, 3, 31),
    date(2023, 6, 30),
    date(2023, 9, 30),
    date(2023, 12, 31),
    date(2024, 3, 31),
    date(2024, 6, 30),
    date(2024, 9, 30),
    date(2024, 12, 31),
}

GOLDEN_COUNTS = {"000001": 38, "600519": 68, "601318": 44}


def _annual_goldens(ticker: str) -> list[dict[str, object]]:
    path = FIXTURES / "a-share-annual-goldens.json"
    records = cast(list[dict[str, object]], json.loads(path.read_text(encoding="utf-8")))
    return [record for record in records if record["ticker"] == ticker]


def _sina_rows(ticker: str, statement: str) -> list[dict[str, object]]:
    path = FIXTURES / f"sina-{ticker}-{statement}.json"
    return cast(list[dict[str, object]], json.loads(path.read_text(encoding="utf-8")))


def _sina_observations(ticker: str) -> list[OfficialObservation]:
    observations = []
    for statement in ("资产负债表", "利润表", "现金流量表"):
        rows = _sina_rows(ticker, statement)
        refs, diagnostics = normalize_sina_report(rows, ticker=TICKERS[ticker], statement=statement)
        assert diagnostics == []
        observations.extend(refs)
    return observations


def _annual_tables(ticker: str) -> list[TableData]:
    path = FIXTURES / f"{ticker}-annual-financials.json"
    snapshots = json.loads(path.read_text(encoding="utf-8"))
    return [
        TableData(
            grid=raw["grid"],
            ordinal=raw["ordinal"],
            pages=raw["pages"],
            page_no=raw["pages"][0],
            title=raw["title"],
            statement_kind=StatementKind(raw["statement_kind"]),
            header_rows=raw["header_rows"],
            label_column=raw["label_column"],
            period_labels={int(col): label for col, label in raw["period_labels"].items()},
            unit=raw["unit"],
            scale=raw["scale"],
            currency=raw["currency"],
        )
        for raw in snapshots
    ]


@pytest.mark.parametrize(
    ("ticker", "statement"),
    [(ticker, statement) for ticker in TICKERS for statement in ("利润表", "现金流量表")],
)
def test_real_sina_duration_rows_are_year_to_date(ticker: str, statement: str) -> None:
    observations, diagnostics = normalize_sina_report(
        _sina_rows(ticker, statement), ticker=TICKERS[ticker], statement=statement
    )

    assert diagnostics == []
    assert {item.period_end for item in observations} == PERIOD_ENDS
    assert all(item.period_start == date(item.period_end.year, 1, 1) for item in observations)
    assert all(item.period_type == PeriodType.DURATION for item in observations)
    assert all(item.scope == Scope.CONSOLIDATED and item.currency == "CNY" for item in observations)


@pytest.mark.parametrize("ticker", TICKERS)
def test_real_sina_balance_rows_remain_point_in_time(ticker: str) -> None:
    observations, diagnostics = normalize_sina_report(
        _sina_rows(ticker, "资产负债表"), ticker=TICKERS[ticker], statement="资产负债表"
    )

    assert diagnostics == []
    assert {item.period_end for item in observations} == PERIOD_ENDS
    assert all(item.period_start is None for item in observations)
    assert all(item.period_type == PeriodType.POINT_IN_TIME for item in observations)


@pytest.mark.parametrize("ticker", tuple(TICKERS))
def test_real_a_share_annual_facts_match_independent_sina_goldens(ticker: str) -> None:
    candidates, _ = extract_facts(_annual_tables(ticker), blocks=[])
    observations = _sina_observations(ticker)

    goldens = _annual_goldens(ticker)
    assert len(goldens) == GOLDEN_COUNTS[ticker]
    golden_keys = [
        (
            str(golden["metric"]),
            cast(int, golden["table"]),
            tuple(cast(list[int], golden["cell"])),
            str(golden["period_start"]),
            str(golden["period_end"]),
            str(golden["scope"]),
        )
        for golden in goldens
    ]
    assert len(golden_keys) == len(set(golden_keys))
    for golden in goldens:
        assert golden["sample"] == f"{ticker}-annual.pdf"
        metric = str(golden["metric"])
        ordinal = cast(int, golden["table"])
        cell = tuple(cast(list[int], golden["cell"]))
        period_end = date.fromisoformat(str(golden["period_end"]))
        period_start = (
            date.fromisoformat(str(golden["period_start"])) if golden["period_start"] else None
        )
        scope = Scope(str(golden["scope"]))
        matching = [
            candidate
            for candidate in candidates
            if candidate.metric_code == metric
            and candidate.period_end == period_end
            and candidate.period_start == period_start
            and candidate.scope == scope
            and candidate.source_table_ordinal == ordinal
            and candidate.source_cell == cell
        ]
        assert len(matching) == 1, f"{ticker} {metric} {period_end} {cell}: {matching}"
        candidate = matching[0]
        expected = Decimal(str(golden["pdf_value_cny"]))
        assert candidate.value is not None and candidate.scale is not None
        assert candidate.value * candidate.scale == expected
        assert candidate.scope == scope
        assert candidate.currency == str(golden["currency"]) == "CNY"
        assert candidate.period_precision == PeriodPrecision.EXACT
        result = validate_candidate(candidate, observations, entity_key=TICKERS[ticker])
        assert result.agreement == Agreement.MATCH
        assert result.reference_value == Decimal(str(golden["sina_value_cny"]))
