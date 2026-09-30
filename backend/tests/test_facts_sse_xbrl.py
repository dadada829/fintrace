"""SSE XBRL adapter and its cross-check contract are fail-closed and deterministic."""

from __future__ import annotations

import asyncio
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import p2_sse_xbrl_probe  # noqa: E402

from app.facts.models import (  # noqa: E402
    Agreement,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.facts.sse_xbrl import (  # noqa: E402
    SSE_FIELDS,
    SSEReportUnavailableError,
    fetch_sse_xbrl_observations,
)
from app.facts.validation import (  # noqa: E402
    OfficialObservation,
    validate_candidate,
)


def _payload(sql_id: str) -> dict[str, object]:
    fields = {
        "COMMON_MAP_INCOMESTATEMENT_C": {
            "S2020_0020": "100.25",
            "S2020_0010": "120.5",
            "S2020_0300": "30.25",
            "S2020_0330": "2.5",
            "S2020_0340": "2.4",
        },
        "COMMON_MAP_BALANCESHEET_C": {
            "S2010_0380": "1000",
            "S2010_0690": "400",
        },
        "COMMON_MAP_CASHFLOW_C": {"S2030_0250": "28.75"},
    }
    return {
        "sqlId": sql_id,
        "result": [
            {
                "STOCK_ID": "600519.SS",
                "REPORT_YEAR": "2024",
                **fields[sql_id],
            }
        ],
    }


def test_sse_adapter_fetches_exact_stock_period_and_maps_supported_fields() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        sql_id = request.url.params["sqlId"]
        if sql_id == "COMMON_MAP_MAXYEAR_L":
            return httpx.Response(
                200,
                json={"sqlId": sql_id, "result": [{"REPORT_YEAR": "2024"}]},
            )
        return httpx.Response(200, json=_payload(sql_id))

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            observations = await fetch_sse_xbrl_observations("600519", 2024, 4000, client=client)
        return observations

    observations = asyncio.run(scenario())

    assert len(requests) == 4
    statement_requests = [
        request for request in requests if request.url.params["sqlId"] != "COMMON_MAP_MAXYEAR_L"
    ]
    assert {request.url.params["REPORT_YEAR"] for request in statement_requests} == {"2024"}
    assert {request.url.params["REPORT_PERIOD_ID"] for request in requests} == {"4000"}
    assert {request.url.params["STOCK_ID"] for request in requests} == {"600519"}
    assert sum(request.url.params["sqlId"] == "COMMON_MAP_MAXYEAR_L" for request in requests) == 1
    assert {item.metric_code for item in observations} == set(SSE_FIELDS)
    assert {item.period_end for item in observations} == {date(2024, 3, 31)}
    assert all(item.currency == "CNY" and item.scope == Scope.CONSOLIDATED for item in observations)
    durations = [item for item in observations if item.period_type == PeriodType.DURATION]
    points = [item for item in observations if item.period_type == PeriodType.POINT_IN_TIME]
    assert all(item.period_start == date(2024, 1, 1) for item in durations)
    assert all(item.period_start is None for item in points)
    assert next(
        item for item in observations if item.metric_code == "total_revenue"
    ).value == Decimal("100.25")


@pytest.mark.parametrize(
    ("stock_code", "year", "period_id"),
    [("SH600519", 2024, 4000), ("600519", 2024, 3000), ("600519", 2200, 4000)],
)
def test_sse_adapter_rejects_invalid_identity_before_network(
    stock_code: str, year: int, period_id: int
) -> None:
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: pytest.fail("network must not be called"))
        ) as client:
            await fetch_sse_xbrl_observations(stock_code, year, period_id, client=client)

    with pytest.raises(ValueError):
        asyncio.run(scenario())


def test_sse_adapter_rejects_api_row_for_another_security() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        sql_id = request.url.params["sqlId"]
        if sql_id == "COMMON_MAP_MAXYEAR_L":
            return httpx.Response(
                200,
                json={"sqlId": sql_id, "result": [{"REPORT_YEAR": "2024"}]},
            )
        payload = _payload(sql_id)
        payload["result"] = [{"STOCK_ID": "600000.SS", "REPORT_YEAR": "2024", "S2020_0020": "1"}]
        return httpx.Response(200, json=payload)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await fetch_sse_xbrl_observations("600519", 2024, 4000, client=client)

    with pytest.raises(ValueError, match="恰好 1 条"):
        asyncio.run(scenario())


def test_sse_adapter_marks_years_beyond_official_coverage_as_unavailable() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={"sqlId": "COMMON_MAP_MAXYEAR_L", "result": [{"REPORT_YEAR": "2023"}]},
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await fetch_sse_xbrl_observations("600519", 2024, 5000, client=client)

    with pytest.raises(SSEReportUnavailableError, match="最新年份为 2023"):
        asyncio.run(scenario())
    assert len(requests) == 1


def test_sse_values_do_not_fill_a_candidates_missing_currency() -> None:
    observation = OfficialObservation(
        metric_code="total_revenue",
        value=Decimal("100"),
        currency="CNY",
        period_end=date(2024, 3, 31),
        period_start=date(2024, 1, 1),
        scope=Scope.CONSOLIDATED,
        period_type=PeriodType.DURATION,
        entity_key="600519",
        source_url="https://query.sse.com.cn/commonQuery.do",
        concept="S2020_0020",
    )
    candidate = FactCandidate(
        metric_code="total_revenue",
        value=Decimal("100"),
        source_table_ordinal=1,
        source_cell=(2, 1),
        period_end=date(2024, 3, 31),
        period_start=date(2024, 1, 1),
        period_type=PeriodType.DURATION,
        scope=Scope.CONSOLIDATED,
        unit="元",
        scale=1,
        currency=None,
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource.TABLE,
    )

    result = validate_candidate(candidate, [observation], entity_key="600519")

    assert result.agreement == Agreement.NO_DATA
    assert result.reference_value is None


def test_sse_probe_compares_only_the_target_period_and_fails_on_no_data() -> None:
    observation = OfficialObservation(
        metric_code="total_revenue",
        value=Decimal("100"),
        currency="CNY",
        period_end=date(2024, 3, 31),
        period_start=date(2024, 1, 1),
        scope=Scope.CONSOLIDATED,
        period_type=PeriodType.DURATION,
        entity_key="600519",
        source_url="https://query.sse.com.cn/commonQuery.do",
        concept="S2020_0020",
    )
    report = {
        "sample": "600519-q1-2024.pdf",
        "facts": [
            {
                "metric": "total_revenue",
                "value": "100",
                "label": "营业收入",
                "period": "2024-03-31",
                "period_start": "2024-01-01",
                "precision": "exact",
                "scope": "consolidated",
                "currency": "CNY",
                "unit": "元",
                "scale": 1,
                "table": 1,
                "cell": [2, 1],
            },
            {
                "metric": "total_revenue",
                "value": "95",
                "label": "上年营业收入",
                "period": "2023-03-31",
                "period_start": "2023-01-01",
                "precision": "exact",
                "scope": "consolidated",
                "currency": "CNY",
                "unit": "元",
                "scale": 1,
                "table": 1,
                "cell": [2, 2],
            },
        ],
    }

    async def fetcher(stock_code, year, period_id, *, client):
        assert (stock_code, year, period_id) == ("600519", 2024, 4000)
        return [observation]

    async def scenario():
        async with httpx.AsyncClient() as client:
            return await p2_sse_xbrl_probe.evaluate_reports(
                [report], fetcher=fetcher, client=client
            )

    results, failures = asyncio.run(scenario())

    assert failures == 0
    assert results[0]["comparison_count"] == 1
    assert results[0]["comparisons"][0]["agreement"] == "match"
    assert results[0]["comparisons"][0]["official_field"] == "S2020_0020"
