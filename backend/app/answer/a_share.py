"""AR-M1 scope admission and bounded intent parsing for reviewed A-share reports."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Never
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as InvalidProposal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.generation import (
    SynthesisRunner,
    SynthesisUnavailableError,
    registered_synthesis_model,
)
from app.api.product_budget import RequestModelBudget
from app.config.models import AShareProfile
from app.conversations.resolver import (
    Resolution,
    ResolvedQuestion,
    SelectedDocument,
    UnsupportedQuestion,
)
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.errors import ValidationError
from app.facts.metric_dict import by_code
from app.facts.models import PeriodType, Scope
from app.ingest.models import SourceKind
from app.rag.models import ComparisonKind, ParsedQuery, PeriodWindow, ResolutionSource
from app.rag.query_analysis import (
    has_month_range_period,
    has_sub_annual_period,
    match_query_metrics,
)


def reject_profile(reason: str, message: str) -> Never:
    raise ValidationError(message, details={"reason": reason})


async def admit_reports(
    db: AsyncSession, profile: AShareProfile, documents: tuple[SelectedDocument, ...]
) -> tuple[SelectedDocument, ...]:
    """Bind reviewed declarations to the current source identities and proven issuer."""
    registered = {report.doc_id: report for report in profile.reports}
    ids = {doc.source.doc_id for doc in documents}
    if not ids or len(ids) != len(documents):
        reject_profile("profile_scope_unverified", "A_SHARE_V1 缺少可核验的报告范围")
    kinds = dict(
        (
            await db.execute(
                select(Document.doc_id, Document.source_kind).where(Document.doc_id.in_(ids))
            )
        )
        .tuples()
        .all()
    )
    issuer_rows = await db.execute(
        select(
            FactProductionJob.doc_id,
            FactProductionJob.entity_id,
            FactProductionJob.entity_namespace,
            FactProductionJob.entity_value,
            FactProductionJob.source_file_sha256,
        ).where(FactProductionJob.doc_id.in_(ids), FactProductionJob.status == "succeeded")
    )
    proven = set(issuer_rows.tuples())
    years: set[tuple[UUID, int]] = set()
    for document in documents:
        source = document.source
        if kinds.get(source.doc_id) != SourceKind.NATIVE_PDF or document.calendar_year_end is False:
            reject_profile("unsupported_profile", "A_SHARE_V1 仅支持自然年度中文 PDF 年报")
        report = registered.get(source.doc_id)
        if (
            report is None
            or (
                report.sha256,
                report.source_version,
                report.parser_version,
                report.locator_version,
                report.entity_id,
            )
            != (
                source.document_hash,
                source.source_version,
                source.parser_version,
                source.locator_version,
                document.entity_id,
            )
            or (
                report.doc_id,
                report.entity_id,
                report.exchange_namespace,
                report.ticker,
                report.sha256,
            )
            not in proven
        ):
            reject_profile("profile_source_unverified", "缺少有效的原件版本及发行人行业审核记录")
        key = (report.entity_id, report.fiscal_year)
        if key in years:
            reject_profile("profile_version_ambiguous", "同一发行人年度的报告版本需要确认")
        years.add(key)
    if len({entity for entity, _ in years}) != 1:
        reject_profile("profile_scope_ambiguous", "请为 A_SHARE_V1 问题选定一个发行人")
    return tuple(replace(doc, calendar_year_end=True) for doc in documents)


def check_expression(question: str) -> None:
    if (
        has_sub_annual_period(question)
        or has_month_range_period(question)
        or re.search(
            r"环比|母公司(?:口径|报表)|单体(?:口径|报表)"
            r"|(?:换算|折算|换成|以)(?:为)?(?:美元|港元|欧元|USD|HKD|EUR)",
            question,
            re.I,
        )
    ):
        reject_profile("unsupported_profile", "该问法超出自然年度人民币合并报表范围")


def _calendar_window(period: PeriodWindow | None) -> bool:
    if period is None:
        return True
    end = period.period_end
    starts: dict[PeriodType | None, set[date | None]] = {
        PeriodType.DURATION: {date(end.year, 1, 1)},
        PeriodType.POINT_IN_TIME: {None},
        None: {None, date(end.year, 1, 1)},
    }
    return (end.month, end.day) == (12, 31) and period.period_start in starts[period.period_type]


def constrain_query(profile: AShareProfile, parsed: ParsedQuery) -> ParsedQuery:
    constraints = parsed.constraints
    if (
        constraints.scope not in {None, Scope.CONSOLIDATED}
        or (constraints.currency is not None and constraints.currency.upper() != "CNY")
        or (
            constraints.metric_code is not None
            and constraints.metric_code not in profile.metric_codes
        )
        or not _calendar_window(constraints.period)
        or (parsed.comparison is not None and parsed.comparison.kind is not ComparisonKind.YOY)
        or (parsed.comparison is not None and not _calendar_window(parsed.comparison.base_period))
    ):
        reject_profile("unsupported_profile", "指标、期间、币种或口径超出 A_SHARE_V1")
    if parsed.comparison is not None:
        reject_profile(
            "profile_comparison_pending", "该比较须通过 A_SHARE_V1 的可比性政策后才能执行"
        )
    # These are retrieval predicates. They never supply missing source evidence.
    return replace(
        parsed, constraints=replace(constraints, scope=Scope.CONSOLIDATED, currency="CNY")
    )


# Complete, affirmative value questions with a registered semantic anchor. A match
# proposes one missing metric only. Entity aliases and the year are preserved verbatim.
_VALUE_EXPRESSIONS = {
    "由日常经营带来的现金净流入": "cfo_operating",
    "企业拥有或控制的各项资源的账面金额合计": "total_assets",
    "企业承担的各项现时义务的账面金额合计": "total_liabilities",
}
_VALUE_QUESTION = re.compile(
    r"(?P<year>(?:19|20)\d{2})\s*年(?:度)?\s*(?:的\s*)?"
    r"(?P<scope>合并(?:口径|报表)?\s*(?:的\s*)?)?"
    rf"(?P<expression>{'|'.join(map(re.escape, _VALUE_EXPRESSIONS))})"
    r"\s*(?:是多少|有多少|多少)[？?。]?"
)


class IntentProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    candidate: str | None


async def propose_value_question(
    question: str,
    profile: AShareProfile,
    documents: tuple[SelectedDocument, ...],
    runner: SynthesisRunner,
    budget: RequestModelBudget,
) -> tuple[str, str] | None:
    if (
        not profile.hybrid_intent_enabled
        or budget.limit_cny is None
        or not runner.manager.file.ingest.product_models_enabled
        or not registered_synthesis_model(runner.manager)
    ):
        return None
    entities = {doc.entity_id for doc in documents}
    if len(entities) != 1 or None in entities:
        return None
    original = question.strip().removeprefix("请问").strip()
    aliases = {alias for doc in documents for alias in doc.aliases}
    prefix = max((alias for alias in aliases if original.startswith(alias)), key=len, default="")
    suffix = original[len(prefix) :].strip().removeprefix("的").strip() if prefix else original
    match = _VALUE_QUESTION.fullmatch(suffix)
    if match is None or match_query_metrics(match["expression"]):
        return None
    selected = {doc.source.doc_id for doc in documents}
    years = {report.fiscal_year for report in profile.reports if report.doc_id in selected}
    years.update(
        period.fiscal_year
        for doc in documents
        for period in doc.annual_periods
        if _calendar_window(period.window)
    )
    if int(match["year"]) not in years:
        return None
    expected = _VALUE_EXPRESSIONS[match["expression"]]
    concepts = {
        f"M{i}": code
        for i, code in enumerate(sorted(profile.metric_codes & set(_VALUE_EXPRESSIONS.values())), 1)
    }
    if expected not in concepts.values():
        return None
    labels = {key: metric.name_cn for key, code in concepts.items() if (metric := by_code(code))}
    try:
        raw = await runner.propose_intent(match["expression"], labels)
        proposal = IntentProposal.model_validate_json(raw)
    except (InvalidProposal, SynthesisUnavailableError):
        return None
    if proposal.candidate is None or concepts.get(proposal.candidate) != expected:
        return None
    scope = "合并" if match["scope"] else ""
    return f"{prefix}{match['year']}年{scope}{labels[proposal.candidate]}是多少", expected


def mark_model_resolution(resolution: ResolvedQuestion, question: str) -> ResolvedQuestion:
    parsed = resolution.parsed
    metric = resolution.focus.metric
    return replace(
        resolution,
        parsed=replace(
            parsed,
            query=question,
            sources={**parsed.sources, "metric_code": ResolutionSource.MODEL_CANDIDATE},
        ),
        focus=resolution.focus.model_copy(
            update={
                "metric": metric.model_copy(
                    update={"origin": "derived", "confirmation": "unresolved"}
                )
                if metric is not None
                else None,
            }
        ),
    )


async def resolve_profile_question(
    question: str,
    profile: AShareProfile,
    documents: tuple[SelectedDocument, ...],
    resolve: Callable[[str], Resolution],
    runner: SynthesisRunner,
    budget: RequestModelBudget,
    *,
    clarification_reply: bool = False,
) -> Resolution:
    check_expression(question)
    result = resolve(question)
    if (
        isinstance(result, UnsupportedQuestion)
        and result.reason == "unsupported_expression"
        and not clarification_reply
    ):
        suggestion = await propose_value_question(question, profile, documents, runner, budget)
        if suggestion is not None:
            canonical, metric_code = suggestion
            parsed = resolve(canonical)
            if (
                isinstance(parsed, ResolvedQuestion)
                and parsed.parsed.constraints.metric_code == metric_code
            ):
                result = mark_model_resolution(parsed, question)
    if isinstance(result, ResolvedQuestion):
        growth = result.growth_requirement
        if growth is not None:
            growth = replace(growth, numeric_query=constrain_query(profile, growth.numeric_query))
        result = replace(
            result,
            parsed=constrain_query(profile, result.parsed),
            growth_requirement=growth,
        )
    return result
