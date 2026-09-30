"""CNINFO public snapshot is rounded, mapped explicitly, and fail-closed."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.facts.cninfo_snapshot import (  # noqa: E402
    CNINFO_FIELDS,
    CNINFOReportUnavailableError,
    fetch_cninfo_snapshot_observations,
)
from app.facts.models import (  # noqa: E402
    Agreement,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.facts.validation import validate_candidate  # noqa: E402


def _finance_payload(*, latest_year: str = "2024") -> dict[str, object]:
    values = {
        "assetsData": {
            "总资产": "100001",
            "总负债": "60000",
        },
        "profitsData": {
            "营业收入": "120000",
            "营业成本": "70000",
            "营业利润": "20000",
            "利润总额": "19000",
            "净利润": "15000",
        },
        "cashFlowData": {"经营活动产生的现金流量净额": "21000"},
    }
    return {
        group_name: [{"index": label, latest_year: value} for label, value in group_values.items()]
        for group_name, group_values in values.items()
    }


def test_cninfo_adapter_parses_jsonp_and_maps_rounded_consolidated_values() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            text=f"fintraceCallback({json.dumps(_finance_payload())})",
            headers={"Content-Type": "application/javascript"},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await fetch_cninfo_snapshot_observations("002594", 2024, client=client)

    observations = asyncio.run(scenario())

    assert len(requests) == 1
    assert requests[0].url.params["scode"] == "002594"
    assert requests[0].url.params["mergerMark"] == "financeData"
    assert requests[0].url.params["jsonpCallback"] == "fintraceCallback"
    assert {observation.metric_code for observation in observations} == set(CNINFO_FIELDS)
    assert {observation.period_end for observation in observations} == {date(2024, 12, 31)}
    assert all(observation.currency == "CNY" for observation in observations)
    assert all(observation.scope == Scope.CONSOLIDATED for observation in observations)
    assert all(observation.scale == 1_000_000 for observation in observations)
    assert all(observation.rounding_quantum == Decimal(1) for observation in observations)
    duration = next(item for item in observations if item.metric_code == "total_revenue")
    point = next(item for item in observations if item.metric_code == "total_assets")
    assert duration.period_start == date(2024, 1, 1)
    assert point.period_start is None


def test_cninfo_snapshot_does_not_fill_missing_candidate_currency() -> None:
    observation = next(
        item
        for item in asyncio.run(_fetch_with_mock("002594", 2024, _finance_payload()))
        if item.metric_code == "total_revenue"
    )
    candidate = FactCandidate(
        metric_code="total_revenue",
        value=Decimal("120000000000"),
        source_table_ordinal=1,
        source_cell=(2, 1),
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        period_type=PeriodType.DURATION,
        scope=Scope.CONSOLIDATED,
        unit="元",
        scale=1,
        currency=None,
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource.TABLE,
    )

    result = validate_candidate(candidate, [observation], entity_key="002594")

    assert result.agreement == Agreement.NO_DATA
    assert result.reference_value is None


async def _fetch_with_mock(stock_code: str, year: int, payload: dict[str, object]):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(
                200,
                text=f"fintraceCallback({json.dumps(payload)})",
            )
        )
    ) as client:
        return await fetch_cninfo_snapshot_observations(stock_code, year, client=client)


def test_cninfo_adapter_reports_missing_year_instead_of_empty_success() -> None:
    async def scenario():
        await _fetch_with_mock("002594", 2024, _finance_payload(latest_year="2023"))

    with pytest.raises(CNINFOReportUnavailableError, match="002594 2024 年财务数据"):
        asyncio.run(scenario())


def test_cninfo_adapter_rejects_non_jsonp_response() -> None:
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, text='{"assetsData":[]}'))
        ) as client:
            await fetch_cninfo_snapshot_observations("002594", 2024, client=client)

    with pytest.raises(ValueError, match="callback 包装"):
        asyncio.run(scenario())
