"""AR-M1 admission and same-budget intent parsing with an offline provider."""

import json
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest

from app import __version__
from app.answer import a_share, generation
from app.api.product_budget import BudgetSender, RequestModelBudget
from app.api.routers import retrieve, upload_product
from app.config.models import AShareProfile, AShareReport
from app.conversations.resolver import (
    AnnualPeriod,
    ResolvedQuestion,
    SelectedDocument,
    resolve_question,
)
from app.conversations.schemas import ConversationContext, SourceIdentity
from app.errors import ForbiddenError, RunStateConflictError, ValidationError
from app.facts.models import PeriodPrecision, PeriodType
from app.ingest.models import SourceKind
from app.rag.hydration import LOCATOR_VERSION
from app.rag.models import Intent, PeriodWindow, ResolutionSource
from app.rag.query_analysis import ExplicitConstraints, analyze
from tests.test_answer_synthesis import manager_for

EXPRESSION = "2024年企业拥有或控制的各项资源的账面金额合计是多少"


def _scope(*, hybrid=True):
    source = SourceIdentity(
        doc_id=uuid4(),
        document_hash="a" * 64,
        source_version=1,
        parser_version=__version__,
        locator_version=LOCATOR_VERSION,
    )
    document = SelectedDocument(
        source,
        uuid4(),
        ("某制造", "600001"),
        True,
        (
            AnnualPeriod(
                2024,
                PeriodWindow(
                    PeriodType.DURATION, date(2024, 1, 1), date(2024, 12, 31), PeriodPrecision.EXACT
                ),
            ),
        ),
    )
    report = AShareReport(
        doc_id=source.doc_id,
        sha256=source.document_hash,
        source_version=source.source_version,
        parser_version=source.parser_version,
        locator_version=source.locator_version,
        entity_id=document.entity_id,
        exchange_namespace="cn-sse",
        ticker="600001",
        fiscal_year=2024,
        official_report_ref="fixture-annual",
        nonfinancial_industry_ref="fixture-sector",
    )
    profile = AShareProfile(
        policy_version="test-v1",
        reports=(report,),
        hybrid_intent_enabled=hybrid,
        metric_codes={"total_assets", "total_liabilities", "cfo_operating"},
    )
    return profile, document


@pytest.mark.parametrize(
    ("enabled", "start", "end", "selected", "reason"),
    [
        (True, 2022, 2024, (2022, 2023, 2024), None),
        (True, 2023, 2024, (2023, 2024), None),
        (False, 2022, 2024, (2022, 2023, 2024), "profile_trend_pending"),
        (True, 2021, 2024, (2022, 2023, 2024), "profile_trend_window"),
        (True, 2022, 2024, (2022, 2024), "profile_trend_reports"),
        (True, 2023, 2024, (2022, 2023, 2024), "profile_trend_reports"),
    ],
)
async def test_annual_trend_binds_only_the_requested_sequence(
    enabled, start, end, selected, reason
):
    profile, template = _scope(hybrid=False)
    docs = tuple(
        replace(template, source=template.source.model_copy(update={"doc_id": uuid4()}))
        for _ in selected
    )
    reports = tuple(
        profile.reports[0].model_copy(update={"doc_id": doc.source.doc_id, "fiscal_year": year})
        for year, doc in zip(selected, docs, strict=True)
    )
    profile = profile.model_copy(update={"reports": reports, "annual_trend_enabled": enabled})
    question = f"{start}年至{end}年合并资产总计的逐年金额和趋势是什么？请引用各年报本期列。"

    def resolve(text):
        return resolve_question(
            text, turn_id=uuid4(), context=ConversationContext(), documents=docs, scope_revision=0
        )

    result = await a_share.resolve_profile_question(
        question, profile, docs, resolve, None, RequestModelBudget(time.monotonic() + 10, None)
    )
    if reason is not None:
        assert result.reason == reason
    else:
        assert isinstance(result, ResolvedQuestion)
        assert result.parsed.annual_trend_reports == tuple(
            (year, r.doc_id) for year, r in zip(selected, reports, strict=True)
        )
        assert result.parsed.query == question and result.parsed.constraints.period is None
        assert result.focus.period is None


def _db_result(rows):
    class Rows(list):
        def tuples(self):
            return self

        def all(self):
            return self

    return Rows(rows)


def test_disclosure_topic_does_not_admit_unregistered_numeric_metric():
    profile, doc = _scope()
    docs = {doc.source.doc_id}
    question = "同一份年报中，商超模式的销售收入确认时点如何披露？"
    parsed = analyze(question, explicit=ExplicitConstraints(allowed_doc_ids=docs))
    assert parsed.intent is Intent.TEXT_EVIDENCE and parsed.constraints.metric_code == "net_sales"
    scoped = a_share.constrain_query(profile, parsed, disclosure_topic=True)
    assert scoped.query == question and scoped.constraints.metric_code is None
    assert scoped.constraints.allowed_doc_ids == frozenset(docs)

    numeric = analyze("2024年销售收入是多少？", explicit=ExplicitConstraints(allowed_doc_ids=docs))
    explicit = analyze(
        question, explicit=ExplicitConstraints(allowed_doc_ids=docs, metric_code="net_sales")
    )
    for disallowed in (numeric, explicit):
        with pytest.raises(ValidationError):
            a_share.constrain_query(profile, disallowed, disclosure_topic=True)


@pytest.mark.parametrize("defect", [None, "kind", "issuer", "hash", "version", "calendar"])
@pytest.mark.parametrize("pdf_kind", [SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF])
async def test_reviewed_report_requires_current_original_and_issuer(defect, pdf_kind):
    profile, doc = _scope()
    if defect == "hash":
        doc = replace(doc, source=doc.source.model_copy(update={"document_hash": "b" * 64}))
    if defect == "version":
        doc = replace(doc, source=doc.source.model_copy(update={"source_version": 2}))
    if defect == "calendar":
        doc = replace(doc, calendar_year_end=False)
    kind = SourceKind.HTML_FILING if defect == "kind" else pdf_kind
    namespace = "sec-cik" if defect == "issuer" else "cn-sse"
    db = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                _db_result([(doc.source.doc_id, kind)]),
                _db_result([(doc.source.doc_id, doc.entity_id, namespace, "600001", "a" * 64)]),
            ]
        )
    )
    if defect is None:
        assert await a_share.admit_reports(db, profile, (doc,)) == (
            replace(doc, reviewed_fiscal_year=profile.reports[0].fiscal_year),
        )
    else:
        with pytest.raises(ValidationError):
            await a_share.admit_reports(db, profile, (doc,))


@pytest.mark.parametrize(
    ("question", "hybrid", "reply", "budget", "reason", "expected_calls"),
    [
        ("2024年合并资产总计是多少", True, None, "1", None, 0),
        (EXPRESSION, True, {"candidate": "M2"}, "1", None, 1),
        (EXPRESSION, False, None, "1", "unsupported_expression", 0),
        (EXPRESSION, True, {"candidate": "M3"}, "1", "unsupported_expression", 1),
        (EXPRESSION, True, {"candidate": "M99"}, "1", "unsupported_expression", 1),
        (EXPRESSION, True, {"candidate": "M2", "year": 2023}, "1", "unsupported_expression", 1),
        (EXPRESSION, True, {"candidate": None}, None, "unsupported_expression", 0),
        (EXPRESSION.replace("2024", "2001"), True, None, "1", "unsupported_expression", 0),
        (EXPRESSION, True, {"candidate": "M2"}, "0.000000001", "unsupported_expression", 0),
        ("2024年第一季度资产总计是多少", True, None, "1", "unsupported_profile", 0),
        ("2024年母公司报表资产总计是多少", True, None, "1", "unsupported_profile", 0),
        ("2024年合并资产总计同比多少", True, None, "1", "profile_comparison_pending", 0),
        ("2024年2023年资产总计是多少", True, None, "1", "conflicting_period", 0),
        ("别的发行人" + EXPRESSION, True, None, "1", "unsupported_expression", 0),
    ],
)
async def test_stateless_candidate_admission(
    monkeypatch, question, hybrid, reply, budget, reason, expected_calls
):
    profile, doc = _scope(hybrid=hybrid)
    manager = manager_for(composite_enabled=False)
    manager.file.answer_synthesis.a_share_profile = profile
    authorization = AsyncMock(return_value={doc.source.doc_id})
    sources = AsyncMock(return_value=frozenset({doc.source}))
    monkeypatch.setattr(upload_product, "current_sources", sources)
    monkeypatch.setattr(upload_product, "load_selected", AsyncMock(return_value=(doc,)))
    monkeypatch.setattr(upload_product, "admit_reports", AsyncMock(return_value=(doc,)))
    db = SimpleNamespace()

    @asynccontextmanager
    async def factory():
        yield db

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(config=manager, ingest=SimpleNamespace(factory=factory))
        ),
        state=SimpleNamespace(current_product_documents=authorization),
    )
    observed = []
    request_budget = RequestModelBudget(
        time.monotonic() + 20,
        Decimal(budget) if budget is not None else None,
        intent_parsing=hybrid,
    )

    class Sender(BudgetSender):
        def bind(self, url, body):
            async def send(client, *, headers):
                await self.guard(db, self.role)
                reserved, _, _ = self.bound(body)
                request_budget.reserve(self.role, reserved)
                observed.append(json.loads(body["messages"][1]["content"]))
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", url),
                    json={
                        "choices": [
                            {"finish_reason": "stop", "message": {"content": json.dumps(reply)}}
                        ]
                    },
                )

            return send

    monkeypatch.setattr(generation, "BudgetSender", Sender)
    body = retrieve.RetrieveRequest(query=question, allowed_doc_ids=[doc.source.doc_id])
    if reason:
        with pytest.raises(ValidationError) as error:
            await upload_product._profile_query(request, body, profile, request_budget, "fixture")
        assert error.value.details["reason"] == reason
    else:
        parsed, guard = await upload_product._profile_query(
            request, body, profile, request_budget, "fixture"
        )
        assert parsed.query == question
        assert parsed.constraints.entity_id == doc.entity_id
        assert parsed.constraints.metric_code == "total_assets"
        assert parsed.constraints.currency == "CNY"
        assert parsed.constraints.period.period_end == date(2024, 12, 31)
        if expected_calls:
            assert parsed.sources["metric_code"] is ResolutionSource.MODEL_CANDIDATE
        authorization.return_value = set()
        with pytest.raises(ForbiddenError):
            await guard(db, "publication")
        authorization.return_value = {doc.source.doc_id}
        sources.return_value = frozenset({doc.source.model_copy(update={"source_version": 2})})
        with pytest.raises(ForbiddenError):
            await guard(db, "profile_read")
    assert len(observed) == expected_calls
    for sent in observed:
        assert set(sent) == {"expression", "candidates"}
        assert str(doc.source.doc_id) not in json.dumps(sent)


def test_intent_role_needs_explicit_budget_registration_and_reserves_once():
    baseline = RequestModelBudget(time.monotonic() + 5, Decimal("1"))
    qualified = RequestModelBudget(time.monotonic() + 5, Decimal("1"), intent_parsing=True)
    with pytest.raises(RunStateConflictError):
        baseline.reserve("intent_parsing", Decimal("0.1"))
    qualified.reserve("intent_parsing", Decimal("0.1"))
    with pytest.raises(RunStateConflictError):
        qualified.reserve("intent_parsing", Decimal("0.1"))
