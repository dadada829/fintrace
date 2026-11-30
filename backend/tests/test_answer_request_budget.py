"""Shared request limits across real senders and product answer stages."""

import asyncio
import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.api import product_budget
from app.api.product_budget import BudgetSender, RequestModelBudget
from app.api.routers import retrieve, upload_product
from app.config.manager import ConfigManager
from app.db.models.index_jobs import ProductModelCall
from app.errors import RunStateConflictError
from tests.test_answer_composite import _case_request
from tests.test_answer_synthesis import draft_payload, verification_payload


def _meter_calls(session):
    rows = {}

    def add(row):
        if isinstance(row, ProductModelCall):
            rows[row.call_id] = row

    async def get(model, call_id, *, with_for_update):
        return rows[call_id]

    session.add = add
    session.get = get
    return rows


@pytest.mark.parametrize("cap", ["0.30", "0.50"])
async def test_composite_five_roles_share_paid_admission(monkeypatch, cap):
    choose_quotes = upload_product.select_quotes
    case = _case_request(monkeypatch)
    monkeypatch.setattr(upload_product, "select_quotes", choose_quotes)
    case.manager.file.ingest.indexing_price_per_million = Decimal(1)
    case.manager.file.ingest.product_rerank_price_per_million = Decimal(1)
    case.manager.file.llm.model = "fixture-llm"
    case.manager.file.answer_synthesis.model = case.manager.llm_model
    case.manager.file.rerank.model = "fixture-rerank"
    case.manager.file.answer_synthesis.request_budget_cny = Decimal(cap)
    case.manager.file.answer_synthesis.m3a_plan_receipt_enabled = True
    monkeypatch.setattr(ConfigManager, "embedding_api_key", property(lambda _: "fixture"))
    monkeypatch.setattr(ConfigManager, "rerank_api_key", property(lambda _: "fixture"))
    rows = _meter_calls(case.session)
    retrieve_fixture = retrieve.run_evidence_retrieval

    async def retrieve_with_models(deps, *, body, deadline, structured_only=False, parsed=None):
        if not structured_only:
            await deps.embedding.embed_query(body.query)
            await deps.rerank.rerank(body.query, ["同一报告的披露"])
        return await retrieve_fixture(
            deps, body=body, deadline=deadline, structured_only=structured_only, parsed=parsed
        )

    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieve_with_models)
    sends = []

    async def handler(request):
        role = list(rows.values())[-1].role
        sends.append(role)
        if role == "embedding":
            payload = {"data": [{"index": 0, "embedding": [0.1] * case.manager.file.embedding.dim}]}
        elif role == "rerank":
            payload = {"results": [{"index": 0, "relevance_score": 0.95}]}
        else:
            if role == "llm":
                context = json.loads(json.loads(request.content)["messages"][1]["content"])
                (option,) = context["evidence"]
                content = {
                    "ids": [option["id"]],
                    "complete": True,
                    "missing": [],
                    "support": [option],
                }
            elif role == "answer_generation":
                content = draft_payload()
            else:
                content = verification_payload()
            payload = {
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}]
            }
        return httpx.Response(200, json={**payload, "usage": {"prompt_tokens": 3}})

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: client(**{**kw, "transport": httpx.MockTransport(handler)}),
    )
    result = await upload_product.product_answer(case.request, case.body)
    budget = result["analysis"]["request_budget"]
    expected_roles = ["embedding", "rerank", "llm", "answer_generation"]
    if cap == "0.50":
        expected_roles.append("answer_verification")
        assert result["analysis"]["complete"] is True
    else:
        assert result["analysis"]["complete"] is False
        assert result["analysis"]["reason_code"] == "request_budget"
        assert result["answer_mode"] == "fallback"
    assert (
        sends == [row.role for row in rows.values()] == budget["reserved_roles"] == expected_roles
    )
    assert Decimal(budget["reserved_or_known_cny"]) == sum(row.reserved for row in rows.values())


async def test_unknown_cost_retains_reservation_and_blocks_repeat(monkeypatch):
    case = _case_request(monkeypatch)
    rows = _meter_calls(case.session)
    request_budget = RequestModelBudget(asyncio.get_running_loop().time() + 10, Decimal("0.12"))
    metered = BudgetSender(
        case.request.app.state.ingest.factory,
        case.manager.file.ingest,
        "fixture",
        "llm",
        request_budget=request_budget,
    )
    post = AsyncMock(side_effect=httpx.ReadTimeout("simulated provider timeout"))
    send = metered.bind("https://model.invalid", {"model": "fixture", "messages": []})
    with pytest.raises(httpx.ReadTimeout):
        await send(SimpleNamespace(post=post), headers={})
    with pytest.raises(RunStateConflictError, match="已经预留"):
        await send(SimpleNamespace(post=post), headers={})
    verifier = BudgetSender(
        metered.factory,
        metered.config,
        "fixture",
        "answer_verification",
        request_budget=request_budget,
    )
    with pytest.raises(RunStateConflictError, match="全链费用"):
        await verifier.bind("https://model.invalid", {"model": "fixture", "messages": []})(
            SimpleNamespace(post=post), headers={}
        )
    (row,) = rows.values()
    assert row.state == "reserved_unknown" and row.actual is None
    assert request_budget.reserved_for("llm") == row.reserved
    post.assert_awaited_once()


async def test_deadline_rechecked_after_ledger_commit_and_before_provider(monkeypatch):
    case = _case_request(monkeypatch)
    rows = _meter_calls(case.session)
    now = asyncio.get_running_loop().time()
    request_budget = RequestModelBudget(now + 10, Decimal(1))
    clock = SimpleNamespace(monotonic=lambda: now)
    monkeypatch.setattr(product_budget, "time", clock)

    async def commit():
        nonlocal now
        now += 11

    case.session.commit = commit
    metered = BudgetSender(
        case.request.app.state.ingest.factory,
        case.manager.file.ingest,
        "fixture",
        "llm",
        request_budget=request_budget,
    )
    post = AsyncMock()
    with pytest.raises(TimeoutError):
        await metered.bind("https://model.invalid", {"model": "fixture", "messages": []})(
            SimpleNamespace(post=post), headers={}
        )
    post.assert_not_awaited()
    (row,) = rows.values()
    assert row.state == "reserved_unknown"


async def test_provider_overrun_halts_other_roles_and_preserves_actual_charge(monkeypatch):
    case = _case_request(monkeypatch)
    rows = _meter_calls(case.session)
    budget = RequestModelBudget(asyncio.get_running_loop().time() + 10, Decimal(1))
    factory = case.request.app.state.ingest.factory
    config = case.manager.file.ingest
    selection = BudgetSender(factory, config, "fixture", "llm", request_budget=budget)
    verifier = BudgetSender(
        factory, config, "fixture", "answer_verification", request_budget=budget
    )
    post = AsyncMock(return_value=httpx.Response(200, json={"usage": {"prompt_tokens": 200000}}))
    client = SimpleNamespace(post=post)
    body = {"model": "fixture", "messages": []}
    with pytest.raises(RunStateConflictError, match="超过登记上界"):
        await selection.bind("https://model.invalid", body)(client, headers={})
    with pytest.raises(RunStateConflictError, match="超过登记上界"):
        await verifier.bind("https://model.invalid", body)(client, headers={})
    (row,) = rows.values()
    assert row.state == "billing_bound_exceeded" and row.actual > row.reserved
    assert budget.reserved_for("llm") == row.actual
    post.assert_awaited_once()
