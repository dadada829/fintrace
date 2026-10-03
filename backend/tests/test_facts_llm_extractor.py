"""LLM 补充通道的响应契约、坐标与数值锚定测试。"""

import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.facts.llm_extractor import SuggestionBatch, extract_table_llm, ground_suggestions
from app.facts.models import Scope
from app.ingest.models import StatementKind, TableData
from app.ingest.quality import compute_quality
from app.llm.client import LLMClient
from app.utils.http_pool import SharedHttpClient


def real_table():
    raw = json.loads(
        (Path(__file__).parent / "fixtures/p2/msft-10k-tables.json").read_text(encoding="utf-8")
    )[0]
    table = TableData(
        grid=raw["grid"],
        header_rows=raw["header_rows"],
        ordinal=23,
        statement_kind=StatementKind.INCOME_STATEMENT,
        unit="million",
        scale=1_000_000,
        currency="USD",
        cell_periods={
            tuple(map(int, k.split(","))): tuple(v) for k, v in raw["cell_periods"].items()
        },
    )
    table.quality = compute_quality(table)
    return table


def test_model_cannot_supply_value_or_scope_and_extra_fields_fail():
    with pytest.raises(ValidationError):
        SuggestionBatch.model_validate_json(
            '{"suggestions":[{"metric_code":"net_income","row":36,"col":3,"value":999}]}'
        )


def test_real_cell_is_value_anchor_and_invalid_coordinates_are_gaps():
    suggestions = SuggestionBatch.model_validate(
        {
            "suggestions": [
                {"metric_code": "net_income", "row": 36, "col": 3},
                {"metric_code": "net_income", "row": 999, "col": 3},
                {"metric_code": "net_income", "row": 36, "col": 1},
            ]
        }
    )
    candidates, gaps = ground_suggestions(real_table(), suggestions, scope=Scope.CONSOLIDATED)
    assert len(candidates) == 1 and len(gaps) == 2
    assert candidates[0].value == Decimal("101832")
    assert candidates[0].source_cell == (36, 3)
    assert candidates[0].period_start.isoformat() == "2024-07-01"


async def test_only_message_content_is_parsed_and_truncation_is_a_gap():
    def handle(request):
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"
        prompt = json.loads(body["messages"][1]["content"])
        row = next(r for r in prompt["rows"] if r["row"] == 36)
        assert {c["col"]: c["text"] for c in row["cells"]}[3] == "101,832"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "reasoning_content": '{"suggestions":[{"metric_code":"total_revenue",'
                            '"row":99,"col":99}]}',
                            "content": '{"suggestions":[{"metric_code":"net_income",'
                            '"row":36,"col":3}]}',
                        },
                    }
                ]
            },
        )

    client = LLMClient(
        base_url="https://fixture.invalid/v1", api_key="fixture-key", model="fixture"
    )
    client._http = SharedHttpClient(timeout_s=1, transport=httpx.MockTransport(handle))
    try:
        candidates, gaps = await extract_table_llm(
            real_table(), scope=Scope.CONSOLIDATED, client=client
        )
        assert len(candidates) == 1 and not gaps
    finally:
        await client.close()
    client._http = SharedHttpClient(
        timeout_s=1,
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200, json={"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]}
            )
        ),
    )
    try:
        candidates, gaps = await extract_table_llm(
            real_table(), scope=Scope.CONSOLIDATED, client=client
        )
        assert not candidates and "失败" in gaps[0].reason
    finally:
        await client.close()
