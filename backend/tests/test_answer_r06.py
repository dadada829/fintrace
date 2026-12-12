"""R06 contract checks through the shared product answer path."""

import time
from contextlib import asynccontextmanager
from decimal import Decimal, localcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest

from app.api.routers import conversations, retrieve, upload_product
from app.config.models import AnswerR06Policy
from app.conversations.resolver import ResolvedQuestion, SelectedDocument, resolve_question
from app.conversations.schemas import ConversationContext, SourceIdentity
from app.conversations.turns import _evidence
from app.errors import ValidationError
from app.rules.engine import r06_growth
from tests.test_answer_presentation import _case
from tests.test_answer_synthesis import manager_for
from tests.test_upload_product_contracts import bundle

_QUESTION = "2025年合并营业收入与经营现金流增速是否背离？"
_WEEK_YEAR = "2024-09-29 至 2025-09-27合并营业收入与经营现金流增速是否背离？"


@pytest.mark.parametrize(
    ("cash", "triggered"),
    [
        ("97.000000000000000000000000001", False),
        ("97", False),
        ("96.999999999999999999999999999", True),
    ],
    ids=["below_threshold", "at_threshold", "above_threshold"],
)
def test_r06_threshold_uses_unrounded_growth_gap(cash, triggered):
    with localcontext() as ctx:
        ctx.prec = 28
        actual, _ = r06_growth(Decimal(5), Decimal(3), Decimal(cash), Decimal(60), Decimal("0.05"))
    assert actual is triggered


def _request(monkeypatch, *, cash="50", defect=None, fiscal_week_year=False):
    first, _ = _case("fact", "committed_fact", "120", "万元", 10000, "CNY")
    source = SourceIdentity.model_validate(
        {field: first["source_fragments"][0][field] for field in SourceIdentity.model_fields}
    )
    doc, entity = source.doc_id, uuid4()
    manager = manager_for()
    manager.file.answer_synthesis.r06_policy = AnswerR06Policy(
        revenue_metric="total_revenue", max_period_day_difference=1, divergence_threshold="0.1"
    )
    manager.file.answer_synthesis.m3a_plan_receipt_enabled = True
    metadata = (doc, source.document_hash, source.source_version, "报告.pdf", "native_pdf")
    if defect == "source_changed":
        metadata = (doc, "b" * 64, source.source_version, "报告.pdf", "native_pdf")
    session = SimpleNamespace(
        execute=AsyncMock(return_value=[metadata]),
        scalar=AsyncMock(return_value=0),
        add=Mock(),
        commit=AsyncMock(),
    )

    @asynccontextmanager
    async def factory():
        yield session

    request = SimpleNamespace(
        state=SimpleNamespace(product_principal="fixture", allowed_doc_ids={doc}),
        app=SimpleNamespace(
            state=SimpleNamespace(config=manager, ingest=SimpleNamespace(factory=factory))
        ),
        headers={},
    )
    calls = []
    values = {
        ("total_revenue", 2025): "120",
        ("total_revenue", 2024): "100",
        ("cfo_operating", 2025): cash,
        ("cfo_operating", 2024): "0" if defect == "zero" else "50",
    }

    async def fetch(deps, *, body, deadline, structured_only, parsed):
        assert structured_only and parsed.comparison is None
        assert parsed.constraints.allowed_doc_ids == {doc}
        period = parsed.constraints.period
        key = parsed.constraints.metric_code, period.period_end.year
        calls.append((key, deadline))
        if fiscal_week_year:
            if key[1] == 2024 and (
                defect == "missing_week"
                or (defect == "other_week" and period.period_start.isoformat() == "2023-10-01")
            ):
                return bundle(sufficiency="insufficient")
            expected = {
                2025: ("2024-09-29", "2025-09-27"),
                2024: ("2023-09-24" if defect == "other_week" else "2023-10-01", "2024-09-28"),
            }
            assert (period.period_start.isoformat(), period.period_end.isoformat()) == expected[
                key[1]
            ]
        if len(calls) == 4 and defect in {"missing", "conflict"}:
            return bundle(sufficiency="conflicting" if defect == "conflict" else "insufficient")
        item, slot = _case("fact", "committed_fact", values[key], "万元", 10000, "CNY")
        item["source_fragments"][0]["doc_id"] = str(doc)
        item.update(
            entity_id=str(entity),
            fact_id=str(uuid4()),
            metric_code=key[0],
            period_start=period.period_start.isoformat(),
            period_end=period.period_end.isoformat(),
        )
        if len(calls) == 4 and defect == "currency":
            item["currency"] = slot["currency"] = "USD"
        if len(calls) == 4 and defect == "outside_doc":
            item["source_fragments"][0]["doc_id"] = str(uuid4())
        return bundle(
            sufficiency="sufficient",
            items=[item],
            answer_slots=[slot],
            requirements=[{"kind": "numeric_value", "detail": "Fact", "satisfied": True}],
        )

    monkeypatch.setattr(retrieve, "_deps", lambda _: retrieve.RetrievalDeps(factory, None, None))
    monkeypatch.setattr(retrieve, "run_evidence_retrieval", fetch)
    monkeypatch.setattr(retrieve, "bundle_to_model", lambda result: result)
    body = upload_product.ProductAnswerRequest(
        query=_WEEK_YEAR if fiscal_week_year else _QUESTION, entity_id=entity, allowed_doc_ids=[doc]
    )
    return request, body, source, calls


@pytest.mark.parametrize(("cash", "outcome"), [("50", "triggered"), ("55", "clear")])
async def test_product_r06_rule_and_all_original_references(monkeypatch, cash, outcome):
    request, body, source, calls = _request(monkeypatch, cash=cash)
    result = await upload_product.product_answer(request, body)
    rule = result["analysis"]["rule"]
    assert rule["outcome"] == outcome
    assert len(calls) == 4 and len({deadline for _, deadline in calls}) == 1
    assert len(rule["inputs"]) == len(result["evidence"]["answer_slots"]) == 4
    fact_ids = {item["fact_id"] for item in result["evidence"]["items"]}
    assert {item["fact_id"] for item in rule["inputs"]} == fact_ids
    assert {item["doc_id"] for item in result["sources"]} == {str(source.doc_id)}
    assert rule["source_refs"] == result["segments"][0]["source_refs"]
    assert [step["operation"] for step in result["analysis"]["plan"]["steps"]] == [
        "fact",
        "rule_check",
        "verify",
    ]
    *inputs, rule_requirement = result["analysis"]["plan"]["requirements"]
    assert [(item["metric_code"], item["period"]["end"][:4]) for item in inputs] == [
        (metric, str(year)) for (metric, year), _ in calls
    ]
    assert rule_requirement["dependencies"] == [item["requirement_ref"] for item in inputs]


@pytest.mark.parametrize(
    ("defect", "reason"),
    [
        ("missing", "missing_input"),
        ("conflict", "source_conflict"),
        ("currency", "identity_mismatch"),
        ("zero", "nonpositive_denominator"),
        ("source_changed", "source_identity_unavailable"),
        ("policy", "policy_unconfigured"),
        ("period", "period_incomparable"),
    ],
)
async def test_r06_gaps_never_publish_rule_numbers(monkeypatch, defect, reason):
    request, body, _, calls = _request(monkeypatch, defect=defect)
    if defect == "policy":
        request.app.state.config.file.answer_synthesis.r06_policy = None
    if defect == "period":
        body.query = body.query.replace("2025年", "2025年上半年")
    answer = await upload_product.product_answer(request, body)
    rule = answer["analysis"]["rule"]
    assert rule["outcome"] == "unassessed" and rule["reason"] == reason
    assert (
        not rule["measures"] and not answer["citations"] and not answer["evidence"]["answer_slots"]
    )
    if defect in {"policy", "period"}:
        assert not calls


async def test_r06_denies_unauthorized_fact_source(monkeypatch):
    request, body, _, _ = _request(monkeypatch, defect="outside_doc")
    with pytest.raises(ValidationError, match="证据引用超出"):
        await upload_product.product_answer(request, body)


@pytest.mark.parametrize("max_day_difference", [1, 7])
async def test_r06_week_based_year_uses_an_adjacent_unique_window(monkeypatch, max_day_difference):
    request, body, _, calls = _request(monkeypatch, fiscal_week_year=True)
    request.app.state.config.file.answer_synthesis.r06_policy.max_period_day_difference = (
        max_day_difference
    )
    rule = (await upload_product.product_answer(request, body))["analysis"]["rule"]
    if max_day_difference == 1:
        assert rule["outcome"] == "triggered" and len(calls) == 4
    else:
        assert rule["outcome"] == "unassessed" and rule["reason"] == "period_incomparable"
        assert not calls


@pytest.mark.parametrize(
    ("defect", "reason"), [("other_week", "period_incomparable"), ("missing_week", "missing_input")]
)
async def test_r06_distinguishes_a_different_week_count_from_missing_facts(
    monkeypatch, defect, reason
):
    request, body, _, calls = _request(monkeypatch, defect=defect, fiscal_week_year=True)
    answer = await upload_product.product_answer(request, body)
    rule = answer["analysis"]["rule"]
    assert rule["outcome"] == "unassessed" and rule["reason"] == reason
    assert len(calls) == 3 and not rule["inputs"] and not answer["evidence"]["answer_slots"]


async def test_conversation_r06_resolves_and_publishes_four_fact_identity(monkeypatch):
    request, body, source, _ = _request(monkeypatch)
    resolution = resolve_question(
        body.query,
        turn_id=uuid4(),
        context=ConversationContext(),
        scope_revision=1,
        documents=(SelectedDocument(source, UUID(str(body.entity_id)), calendar_year_end=True),),
    )
    assert isinstance(resolution, ResolvedQuestion) and resolution.r06
    result = await conversations._run_turn(
        request, resolution, uuid4(), time.monotonic() + 10, AsyncMock()
    )
    persisted, identity = _evidence(result, resolution, frozenset({source}))
    assert result["analysis"]["rule"]["outcome"] == "triggered"
    assert len(persisted.answer_slots) == 4 and identity is None
