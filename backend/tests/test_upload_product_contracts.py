"""上传产品的授权反例、引用与费用上界契约。"""

import hashlib
import json
import uuid
from decimal import Decimal
from pathlib import Path

import pytest

from app.api.product_access import AccessRegistry
from app.api.product_budget import BudgetSender
from app.api.routers.upload_product import render_answer
from app.api.schemas.retrieve import EvidenceBundleModel
from app.config.models import IngestSection
from app.errors import RunStateConflictError


def test_access_registry_pinned_and_unique(tmp_path):
    path = tmp_path / "access.json"
    path.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "principal": "alice",
                        "token_sha256": hashlib.sha256(b"fixture_token").hexdigest(),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    registry = AccessRegistry.load(path, hashlib.sha256(path.read_bytes()).hexdigest())
    assert registry.authenticate("fixture_token").principal == "alice"
    assert registry.authenticate("actor=alice") is None
    with pytest.raises(ValueError, match="摘要"):
        AccessRegistry.load(path, "0" * 64)


def sender(role):
    return BudgetSender(
        None,
        IngestSection(
            product_models_enabled=True,
            product_billing_reference="user-prices/20261027",
            indexing_price_per_million="0",
            product_rerank_price_per_million=".28",
            product_llm_input_price_per_million="1.5",
            product_llm_output_price_per_million="6",
        ),
        "alice",
        role,
    )


@pytest.mark.parametrize(
    "role,body,expected",
    [
        ("embedding", {"input": ["a"]}, "0"),
        ("rerank", {"query": "a", "documents": ["b", "c"]}, "0.01835008"),
        ("llm", {"messages": [], "max_tokens": 1024}, "0.104448"),
    ],
)
def test_model_upper_bounds(role, body, expected):
    assert sender(role).bound(body)[0] == Decimal(expected)


@pytest.mark.parametrize("query,documents", [("q", ["short", "中" * 40]), ("q", ["x" * 32767])])
def test_qwen_rerank_reservation_uses_input_bytes_and_template(query, documents):
    body = {"model": "Qwen/Qwen3-Reranker-8B", "query": query, "documents": documents}
    tokens = sum(min(32768, len((query + doc).encode()) + 1024) for doc in documents)
    assert sender("rerank").bound(body)[0] == Decimal(tokens) * Decimal(".28") / 1000000
    # 未核对模板的模型继续采用原容量上限。
    body["model"] = "other-reranker"
    assert (
        sender("rerank").bound(body)[0]
        == Decimal(len(documents) * 32768) * Decimal(".28") / 1000000
    )


@pytest.mark.parametrize(
    "role,body",
    [
        ("embedding", {"input": ["x" * 8193]}),
        ("rerank", {"query": "q", "documents": ["x"] * 101}),
        ("llm", {"messages": ["x" * 64001]}),
        ("llm", {"messages": [], "max_tokens": 99999}),
    ],
)
def test_request_capacity_cannot_be_bypassed(role, body):
    with pytest.raises(RunStateConflictError):
        sender(role).bound(body)


@pytest.mark.parametrize("text", ["x" * 63996, "中" * 21332], ids=["ascii", "utf8"])
def test_llm_64k_byte_boundary_and_reservation(text):
    body = {"messages": [text], "max_tokens": 1024}
    assert len(str(body["messages"]).encode()) == 64000
    assert sender("llm").bound(body)[0] == Decimal("0.104448")
    body["messages"] = [text + "x"]
    with pytest.raises(RunStateConflictError, match="输入上界"):
        sender("llm").bound(body)


@pytest.mark.parametrize("text", ["short source", "中" * 21332], ids=["short", "64k"])
def test_deepseek_reserves_actual_input_bytes_and_keeps_original_template_margin(text):
    body = {"model": "deepseek-flash", "messages": [text], "max_tokens": 1024}
    input_bound = len(str(body["messages"]).encode()) + 1536
    expected = (Decimal(input_bound) * Decimal("1.5") + 1024 * Decimal("6")) / 1000000
    assert sender("llm").bound(body)[0] == expected
    assert sender("llm").bound(body)[0] <= Decimal("0.104448")
    body["model"] = "other-model"
    assert sender("llm").bound(body)[0] == Decimal("0.104448")


def bundle(**changes):
    body = {
        "schema_version": "evidence-bundle-v1",
        "bundle_id": "fixture",
        "query": "revenue",
        "intent": "fact_query",
        "route": "facts",
        "probe_reason": "fixture",
        "constraints": {},
        "requirements": [],
        "items": [],
        "answer_slots": [],
        "sufficiency": "insufficient",
        "retrieval_health": "normal",
        "reason_codes": [],
        "gaps": ["缺少准确年度"],
        "warnings": [],
        "channel_diagnostics": [],
    }
    body.update(changes)
    return EvidenceBundleModel.model_validate(body)


def evidence():
    return {
        "evidence_id": "e1",
        "source_type": "fact",
        "value": "12.34",
        "unit": "CNY",
        "scale": 1,
        "currency": "CNY",
        "metric_code": "revenue",
        "scope": "consolidated",
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "xbrl_agreement": "no_data",
        "source_fragments": [
            {
                "doc_id": str(uuid.uuid4()),
                "document_hash": "a" * 64,
                "source_version": 1,
                "parser_version": "v1",
                "locator_version": "v1",
                "quote_normalization_version": "v1",
                "quote": "原文收入 12.34",
                "quote_normalized": "原文收入 12.34",
                "quote_hash": "b" * 64,
                "locators": [{"page_no": 1, "bbox": [0, 0, 100, 100]}],
            }
        ],
    }


def test_missing_and_conflicting_never_render_numeric_answer():
    for status in ("insufficient", "conflicting", "ambiguous"):
        result = render_answer(bundle(sufficiency=status, items=[evidence()]), ["quote-0-0"])
        assert "12.34" not in result["answer"]
        assert "缺少准确年度" in result["gaps"]


def test_numeric_answer_keeps_period_scope_currency_scale_and_no_data():
    item = evidence()
    result = render_answer(
        bundle(
            sufficiency="sufficient",
            gaps=[],
            items=[item],
            answer_slots=[
                {
                    "evidence_id": "e1",
                    "source_type": "fact",
                    "value_source_tier": "committed_fact",
                    "value": "12.34",
                    "unit": "CNY",
                    "scale": 1,
                    "currency": "CNY",
                }
            ],
        ),
        ["quote-0-0"],
    )
    for value in ("12.34", "CNY", "2025-01-01", "2025-12-31", "consolidated", "no_data", "[e1]"):
        assert value in result["answer"]
    assert result["citations"][0]["quote"] == item["source_fragments"][0]["quote"]


def test_text_answer_only_uses_exact_bound_fragments():
    item = evidence()
    result = render_answer(
        bundle(sufficiency="sufficient", gaps=[], items=[item]), ["quote-0-0", "invented"]
    )
    assert result["answer"] == "原文收入 12.34\n[e1]"


def test_upload_page_remains_html_with_configured_api_prefix(client):
    response = client.get("/upload")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "文档工作台" in response.text
    assert "__API_PREFIX__" not in response.text
    assert 'const API="/api/v1"' in response.text


def test_uncalibrated_text_shows_original_without_upgrading_sufficiency():
    first = evidence()
    second = evidence()
    second["evidence_id"] = "e2"
    result = render_answer(
        bundle(
            intent="text_evidence",
            items=[first, second],
            gaps=["score_uncalibrated"],
            sufficiency="insufficient",
        ),
        ["quote-0-0"],
    )
    assert result["sufficiency"] == "insufficient"
    assert result["gaps"] == ["score_uncalibrated"]
    assert "仅供核对" in result["answer"] and "原文收入 12.34" in result["answer"]
    assert {c["evidence_id"] for c in result["citations"]} == {"e1"}
    assert len(result["evidence"]["items"]) == 2


def test_browser_probe_rejects_insufficient_and_partial_fiscal_period(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from scripts.upload_processing_browser import validate_numeric_answer

    with pytest.raises(ValueError, match="充分"):
        validate_numeric_answer(
            {
                "sufficiency": "insufficient",
                "citations": [evidence()],
                "answer": "现有证据不足 2026-01-31",
                "evidence": {"answer_slots": []},
            }
        )
    item = evidence()
    item["metric_code"] = "total_revenue"
    payload = {
        "sufficiency": "sufficient",
        "evidence": {"items": [item], "answer_slots": [{"evidence_id": "e1"}]},
    }
    with pytest.raises(ValueError, match="财政期间"):
        validate_numeric_answer(payload)
    item.update(period_start="2025-02-01", period_end="2026-01-31")
    validate_numeric_answer(payload)
