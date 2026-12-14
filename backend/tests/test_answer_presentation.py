"""ADR-0073 展示回归，使用固定证据包和来源元数据。"""

import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import __version__
from app.answer.presentation import with_answer_view
from app.answer.service import _resolve_sources, present_answer
from app.api.routers.upload_product import render_answer
from app.rag.cell_locator import pdf_cell_key
from app.rag.hydration import LOCATOR_VERSION, normalize_quote, quote_hash
from tests.test_upload_product_contracts import bundle, evidence


def _case(source_type, tier, value, unit, scale, currency):
    item = evidence()
    slot = {
        "evidence_id": "e1",
        "source_type": source_type,
        "value_source_tier": tier,
        "value": value,
        "unit": unit,
        "scale": scale,
        "currency": currency,
    }
    item.update(slot, fact_id="f1", period_type="duration")
    fragment = item["source_fragments"][0]
    fragment["quote_normalized"] = normalize_quote(fragment["quote"])
    fragment["quote_hash"] = quote_hash(fragment["quote_normalized"])
    fragment["locators"][0].update(table_ordinal=0, row_idx=1, col_idx=2)
    item.update(
        calc_formula="a / b", input_fact_ids=["f1", "f2"], numeric_cell_locator="table#0@r1c2"
    )
    return item, slot


@asynccontextmanager
async def _source_db(*rows):
    yield SimpleNamespace(execute=AsyncMock(return_value=[(*row, "native_pdf") for row in rows]))


async def test_scan_label_only_applies_to_the_cited_ocr_page():
    doc_id = uuid.uuid4()
    execute = AsyncMock(
        side_effect=[
            [(doc_id, "a" * 64, 1, "年报.pdf", "scanned_pdf")],
            [(doc_id, 2)],
        ]
    )

    @asynccontextmanager
    async def factory():
        yield SimpleNamespace(execute=execute)

    data = evidence()["source_fragments"][0]
    text = normalize_quote(data["quote"])
    base = data | {
        "doc_id": str(doc_id),
        "evidence_id": "e1",
        "quote_normalized": text,
        "quote_hash": quote_hash(text),
    }
    citations = [
        base | {"locators": [{"page_no": page, "bbox": [20, 40, 200, 55]}]} for page in (1, 2)
    ]
    result = await _resolve_sources(factory, citations, {doc_id})
    assert [source["label"] for source in result] == ["年报.pdf", "年报.pdf（OCR 识别）"]


@pytest.mark.parametrize(
    ("route", "source", "tier", "value", "unit", "scale", "currency", "shown"),
    [
        (
            "facts",
            "fact",
            "committed_fact",
            "123.45678912",
            "百万",
            10**6,
            "CNY",
            "约 1.23 亿元人民币",
        ),
        ("facts", "fact", "committed_fact", "-40", "million", 10**6, "USD", "-4000 万美元"),
        (
            "facts",
            "fact",
            "committed_fact",
            "0.0000000123",
            "元",
            1,
            "CNY",
            "0.0000000123 元人民币",
        ),
        ("facts", "fact", "committed_fact", "0", "元", 1, "CNY", "0 元人民币"),
        ("calculation", "calc", "deterministic_calc", "0.125", "ratio", 1, None, "12.5%"),
        (
            "calculation",
            "calc",
            "deterministic_calc",
            "0.5",
            "percentage_point",
            1,
            None,
            "0.5 个百分点",
        ),
        ("table_fallback", "table", "table_cell", "1.25", "percent", 1, None, "1.25%"),
        ("table_fallback", "table", "table_cell", "1.25", "shares", 1000, None, "1250 股"),
        ("table_fallback", "table", "table_cell", "1.25", "USD/share", 1, None, "1.25 USD/share"),
        ("facts", "fact", "committed_fact", "2.10", "per_share", 1, "USD", "2.1 美元/股"),
    ],
)
async def test_presents_verified_slot_with_exact_value(
    route, source, tier, value, unit, scale, currency, shown
):
    item, slot = _case(source, tier, value, unit, scale, currency)
    model = bundle(route=route, sufficiency="sufficient", items=[item], answer_slots=[slot])
    doc = uuid.UUID(item["source_fragments"][0]["doc_id"])
    result = await present_answer(
        model,
        render_answer(model, []),
        lambda: _source_db((doc, "a" * 64, 1, "报告.html")),
        {doc},
    )
    assert result["answer_mode"] == "deterministic"
    assert shown in result["answer"]
    numeric = result["segments"][0]["numeric"]
    assert Decimal(numeric["exact_value"]) == Decimal(value) * scale
    assert result["sources"][0]["label"] == "报告.html"
    assert result["sources"][0]["locators"][0]["col_idx"] == 2


@pytest.mark.parametrize(
    "failure", ["wrong_slot", "wrong_version", "wrong_document", "failed", "conflicting", "clarify"]
)
async def test_unsafe_numeric_does_not_fall_back_to_legacy_number(failure):
    item, slot = _case("fact", "committed_fact", "123.45", "元", 1, "CNY")
    doc = uuid.UUID(item["source_fragments"][0]["doc_id"])
    model = bundle(
        route="clarify" if failure == "clarify" else "facts",
        sufficiency="conflicting" if failure == "conflicting" else "sufficient",
        retrieval_health="failed" if failure == "failed" else "normal",
        items=[item],
        answer_slots=[dict(slot, value="123.46") if failure == "wrong_slot" else slot],
    )
    result = await present_answer(
        model,
        render_answer(model, []),
        lambda: _source_db((doc, "a" * 64, 2 if failure == "wrong_version" else 1, None)),
        set() if failure == "wrong_document" else {doc},
    )
    assert result["answer_mode"] == ("clarification" if failure == "clarify" else "fallback")
    assert "123.45" not in result["answer"]
    assert "123.46" not in result["answer"]
    assert "numeric" not in result["segments"][0]


@pytest.mark.parametrize("matches", [True, False])
async def test_native_pdf_amount_links_only_to_its_verified_box(matches):
    item, slot = _case("table", "table_cell", "12.34", "万元", 10_000, "CNY")
    fragment = item["source_fragments"][0]
    fragment["parser_version"] = __version__
    fragment["locator_version"] = LOCATOR_VERSION
    locator = fragment["locators"][0]
    bbox = [10.0, 20.0, 35.0, 30.0]
    locator.update(page_no=78, bbox=bbox, table_ordinal=None, row_idx=None, col_idx=None)
    item["numeric_cell_locator"] = pdf_cell_key(78 if matches else 79, bbox)
    model = bundle(
        route="table_fallback", sufficiency="sufficient", items=[item], answer_slots=[slot]
    )
    doc = uuid.UUID(fragment["doc_id"])
    result = with_answer_view(
        await present_answer(
            model,
            render_answer(model, []),
            lambda: _source_db((doc, "a" * 64, 1, "年报.pdf")),
            {doc},
        )
    )
    if matches:
        assert result["answer_mode"] == "deterministic"
        assert Decimal(result["segments"][0]["numeric"]["exact_value"]) == Decimal("123400")
        assert result["answer_view"]["pdf_source_refs"] == ["S1"]
        assert result["answer_view"]["preferred_locators"] == {"S1": 0}
    else:
        assert result["answer_mode"] == "fallback" and not result["sources"]
        assert result["answer_view"]["numeric_segment_indexes"] == []


async def test_multiple_slots_keep_individual_periods_and_sources():
    first, first_slot = _case("fact", "committed_fact", "100", "元", 1, "CNY")
    second, second_slot = _case("fact", "committed_fact", "120", "元", 1, "CNY")
    second.update(
        evidence_id="e2", fact_id="f2", period_start="2024-07-01", period_end="2025-06-30"
    )
    second_slot["evidence_id"] = "e2"
    doc1, doc2 = (uuid.UUID(item["source_fragments"][0]["doc_id"]) for item in (first, second))
    model = bundle(
        sufficiency="sufficient", items=[first, second], answer_slots=[first_slot, second_slot]
    )
    result = await present_answer(
        model,
        render_answer(model, []),
        lambda: _source_db((doc1, "a" * 64, 1, "一"), (doc2, "a" * 64, 1, "二")),
        {doc1, doc2},
    )
    assert [s["numeric"]["period_end"] for s in result["segments"]] == ["2025-12-31", "2025-06-30"]
    assert [s["source_refs"] for s in result["segments"]] == [["S1"], ["S2"]]


@pytest.mark.parametrize(
    ("currency", "label"),
    [
        ("AUD", "澳元"),
        ("BRL", "巴西雷亚尔"),
        ("CAD", "加元"),
        ("CHF", "瑞士法郎"),
        ("CLP", "智利比索"),
        ("CNY", "元人民币"),
        ("DKK", "丹麦克朗"),
        ("EUR", "欧元"),
        ("GBP", "英镑"),
        ("HKD", "港元"),
        ("INR", "印度卢比"),
        ("JPY", "日元"),
        ("KRW", "韩元"),
        ("MXN", "墨西哥比索"),
        ("NOK", "挪威克朗"),
        ("NZD", "新西兰元"),
        ("SEK", "瑞典克朗"),
        ("SGD", "新加坡元"),
        ("TWD", "新台币"),
        ("USD", "美元"),
        ("ZAR", "南非兰特"),
        ("XTS", "XTS"),
    ],
)
async def test_currency_label_preserves_currency_and_exact_value(currency, label):
    item, slot = _case("fact", "committed_fact", "123.456789", "million", 10**6, currency)
    share, share_slot = _case("fact", "committed_fact", "0.125", "per_share", 1, currency)
    share.update(evidence_id="e2", fact_id="f2", metric_code="basic_eps")
    share_slot["evidence_id"] = "e2"
    doc1, doc2 = (uuid.UUID(one["source_fragments"][0]["doc_id"]) for one in (item, share))
    model = bundle(sufficiency="sufficient", items=[item, share], answer_slots=[slot, share_slot])
    result = await present_answer(
        model,
        render_answer(model, []),
        lambda: _source_db((doc1, "a" * 64, 1, "一"), (doc2, "a" * 64, 1, "二")),
        {doc1, doc2},
    )
    amount, per_share = result["segments"]
    assert f"约 1.23 亿{label}" in amount["text"]
    assert f"0.125 {label}/股" in per_share["text"]
    assert [s["numeric"]["currency"] for s in result["segments"]] == [currency, currency]
    assert [Decimal(s["numeric"]["exact_value"]) for s in result["segments"]] == [
        Decimal("123456789"),
        Decimal("0.125"),
    ]
