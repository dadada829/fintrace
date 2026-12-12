"""Read the committed original and comparative rows for an admitted annual series."""

from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import InternalInvariantError
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES, by_code
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.facts_scope import ScopedFactView, query_facts_scoped
from app.rag.models import ParsedQuery


async def read_annual_trend_facts(
    session: AsyncSession, parsed: ParsedQuery, *, deadline: float, report_id: UUID | None = None
) -> tuple[ScopedFactView, ...]:
    constraints = parsed.constraints
    metric = by_code(constraints.metric_code or "")
    if metric is None or constraints.entity_id is None:
        raise InternalInvariantError("年度趋势缺少已准入的科目或主体")
    current, comparative = ANNUAL_COMPARISON_CODES[metric.code]
    results = []
    for offset, code in enumerate((current, comparative)):
        reports = tuple(
            (year, doc)
            for year, doc in parsed.annual_trend_reports[offset:]
            if report_id is None or doc == report_id
        )
        if not reports:
            continue
        candidates = await query_facts_scoped(
            session,
            allowed_doc_ids=(
                constraints.allowed_doc_ids if report_id is None else frozenset({report_id})
            ),
            entity_id=constraints.entity_id,
            metric_code=code,
            period_type=metric.period_type.value,
            scope=Scope.CONSOLIDATED.value,
            currency="CNY",
            deadline_monotonic=deadline,
        )
        for year, doc in reports:
            fiscal_year = year - offset
            start = date(fiscal_year, 1, 1) if metric.period_type is PeriodType.DURATION else None
            end = date(fiscal_year, 12, 31)
            matches = [
                fact
                for fact in candidates
                if fact.doc_id == doc
                and fact.period_precision == PeriodPrecision.EXACT
                and (fact.period_start, fact.period_end) == (start, end)
                and fact.fact.xbrl_agreement != "mismatch"
            ]
            if len(matches) == 1:
                results.append(matches[0])
    return tuple(results)
