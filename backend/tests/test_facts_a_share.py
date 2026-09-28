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

# metric, table ordinal, source cell, period end, period start, CNY value
GOLDENS: dict[str, list[tuple[str, int, tuple[int, int], str, str | None, str]]] = {
    "000001": [
        ("total_assets", 264, (25, 2), "2024-12-31", None, "5769270000000"),
        ("total_assets", 264, (25, 3), "2023-12-31", None, "5587116000000"),
        ("total_liabilities", 264, (45, 2), "2024-12-31", None, "5274428000000"),
        ("total_liabilities", 264, (45, 3), "2023-12-31", None, "5114788000000"),
        ("net_income", 268, (41, 2), "2024-12-31", "2024-01-01", "44508000000"),
        ("net_income", 268, (41, 3), "2023-12-31", "2023-01-01", "46455000000"),
        ("cfo_operating", 276, (27, 2), "2024-12-31", "2024-01-01", "63336000000"),
        ("cfo_operating", 276, (97, 2), "2024-12-31", "2024-01-01", "63336000000"),
        ("cfo_operating", 276, (27, 3), "2023-12-31", "2023-01-01", "92461000000"),
        ("cfo_operating", 276, (97, 3), "2023-12-31", "2023-01-01", "92461000000"),
    ],
    "600519": [
        ("total_assets", 123, (48, 2), "2024-12-31", None, "298944579918.70"),
        ("total_assets", 123, (48, 3), "2023-12-31", None, "272699660092.25"),
        ("total_liabilities", 123, (84, 2), "2024-12-31", None, "56933264798.10"),
        ("total_liabilities", 123, (84, 3), "2023-12-31", None, "49043190797.43"),
        ("total_operating_revenue", 134, (1, 2), "2024-12-31", "2024-01-01", "174144069958.25"),
        ("total_operating_revenue", 134, (1, 3), "2023-12-31", "2023-01-01", "150560330316.45"),
        ("total_revenue", 134, (2, 2), "2024-12-31", "2024-01-01", "170899152276.34"),
        ("total_revenue", 134, (2, 3), "2023-12-31", "2023-01-01", "147693604994.14"),
        ("net_income", 134, (37, 2), "2024-12-31", "2024-01-01", "89334728025.90"),
        ("net_income", 134, (37, 3), "2023-12-31", "2023-01-01", "77521476277.80"),
        ("cfo_operating", 142, (27, 2), "2024-12-31", "2024-01-01", "92463692168.43"),
        ("cfo_operating", 142, (27, 3), "2023-12-31", "2023-01-01", "66593247721.09"),
        ("cfi_investing", 142, (41, 2), "2024-12-31", "2024-01-01", "-1785202630.71"),
        ("cfi_investing", 142, (41, 3), "2023-12-31", "2023-01-01", "-9724414015.16"),
        ("cff_financing", 142, (53, 2), "2024-12-31", "2024-01-01", "-71067506484.81"),
        ("cff_financing", 142, (53, 3), "2023-12-31", "2023-01-01", "-58889101991.94"),
    ],
    "601318": [
        ("total_assets", 79, (60, 3), "2024-12-31", None, "12957827000000"),
        ("total_assets", 79, (60, 4), "2023-12-31", None, "11583417000000"),
        ("total_liabilities", 79, (107, 3), "2024-12-31", None, "11653115000000"),
        ("total_liabilities", 79, (107, 4), "2023-12-31", None, "10354453000000"),
        ("total_equity", 79, (132, 3), "2024-12-31", None, "1304712000000"),
        ("total_equity", 79, (132, 4), "2023-12-31", None, "1228964000000"),
        ("net_income", 82, (76, 2), "2024-12-31", "2024-01-01", "146733000000"),
        ("net_income", 82, (76, 3), "2023-12-31", "2023-01-01", "109274000000"),
        ("cfo_operating", 86, (60, 2), "2024-12-31", "2024-01-01", "382474000000"),
        ("cfo_operating", 86, (60, 3), "2023-12-31", "2023-01-01", "360403000000"),
    ],
}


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


@pytest.mark.parametrize("ticker", tuple(GOLDENS))
def test_real_a_share_annual_facts_match_independent_sina_goldens(ticker: str) -> None:
    candidates, _ = extract_facts(_annual_tables(ticker), blocks=[])
    observations = _sina_observations(ticker)

    for metric, ordinal, cell, end_text, start_text, value in GOLDENS[ticker]:
        period_end = date.fromisoformat(end_text)
        period_start = date.fromisoformat(start_text) if start_text else None
        matching = [
            candidate
            for candidate in candidates
            if candidate.metric_code == metric
            and candidate.period_end == period_end
            and candidate.period_start == period_start
            and candidate.scope == Scope.CONSOLIDATED
            and candidate.source_table_ordinal == ordinal
            and candidate.source_cell == cell
        ]
        assert len(matching) == 1, f"{ticker} {metric} {period_end} {cell}: {matching}"
        candidate = matching[0]
        expected = Decimal(value)
        assert candidate.value is not None and candidate.scale is not None
        assert candidate.value * candidate.scale == expected
        assert candidate.currency == "CNY"
        assert candidate.period_precision == PeriodPrecision.EXACT
        result = validate_candidate(candidate, observations, entity_key=TICKERS[ticker])
        assert result.agreement == Agreement.MATCH
        assert result.reference_value is not None
        assert abs(result.reference_value - expected) <= Decimal("0.001")
