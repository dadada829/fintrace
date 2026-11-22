"""Check explicit annual disclosure premises against the report's committed facts."""

import asyncio
import re
import unicodedata
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.api.schemas.retrieve import EvidenceBundleModel
from app.conversations.materials import current_sources, load_selected
from app.embed.jobs import Factory
from app.facts.metric_dict import by_code
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.models import (
    Comparison,
    ComparisonKind,
    Intent,
    ParsedQuery,
    PeriodWindow,
    QueryConstraints,
)
from app.rag.query_analysis import yoy_base_dates
from app.rag.structured import run_structured

_ANNUAL_PREMISE = re.compile(
    r"公司为(?:什么|何)在(\d{4})-01-01\s*至\s*\1-12-31出现"
    r"(合并|母公司)([^？?]+?)(增长|下降)[？?]?"
)
_SCOPES = {"合并": Scope.CONSOLIDATED, "母公司": Scope.PARENT}
_CASH_AMOUNT = r"([0-9][0-9,]*(?:\.[0-9]+)?)(?:亿元|万元|千元|元)"
_CASH_REVERSAL = re.compile(
    r"经营活动(?:(?:产生|使用)的)?现金净流([入出])"
    rf"{_CASH_AMOUNT},上年同期(?:为)?(?:现金)?净流([入出]){_CASH_AMOUNT}"
)


def contradicts_selected_cash_direction(query: str, witnesses: tuple[tuple[str, str], ...]) -> bool:
    """A witnessed reversal in the opposite direction cannot support the premise."""
    question = _ANNUAL_PREMISE.fullmatch(query.strip())
    if question is None or question[3] != "经营活动现金流量净额":
        return False
    directions = set()
    for _, witness in witnesses:
        compact = "".join(unicodedata.normalize("NFKC", witness).split())
        for current, current_amount, prior, prior_amount in _CASH_REVERSAL.findall(compact):
            if current != prior and all(
                Decimal(value.replace(",", "")) > 0 for value in (current_amount, prior_amount)
            ):
                directions.add("增长" if current == "入" else "下降")
    opposite = "下降" if question[4] == "增长" else "增长"
    return directions == {opposite}


async def contradicts_annual_direction(
    bundle: EvidenceBundleModel, factory: Factory, *, deadline: float | None
) -> bool:
    question = _ANNUAL_PREMISE.fullmatch(bundle.query.strip())
    constraints = bundle.constraints
    documents = constraints.get("allowed_doc_ids", [])
    scope = constraints.get("scope")
    metric_code = constraints.get("metric_code")
    metric = by_code(metric_code) if metric_code else None
    start_date = constraints.get("period_start")
    end_date = constraints.get("period_end")
    if (
        question is None
        or len(documents) != 1
        or scope != _SCOPES[question[2]]
        or metric is None
        or metric.name_cn != question[3]
        or not start_date
        or not end_date
        or constraints.get("period_type") != PeriodType.DURATION
    ):
        return False
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    year = int(question[1])
    if start != date(year, 1, 1) or end != date(year, 12, 31):
        return False
    doc_id = UUID(documents[0])
    period = PeriodWindow(PeriodType.DURATION, start, end, PeriodPrecision.EXACT)
    prior_start, prior_end = yoy_base_dates(
        period_type=period.period_type, period_start=start, period_end=end
    )
    base = replace(period, period_start=prior_start, period_end=prior_end)
    async with asyncio.timeout_at(deadline), factory() as db:
        sources = await current_sources(db, {doc_id})
        selected = await load_selected(db, sources)
        if not selected or selected[0].entity_id is None:
            return False
        entity_id = selected[0].entity_id
        explicit_entity = constraints.get("entity_id")
        if explicit_entity is not None and explicit_entity != str(entity_id):
            return False
        parsed = ParsedQuery(
            query=bundle.query,
            constraints=QueryConstraints(
                allowed_doc_ids=frozenset({doc_id}),
                entity_id=entity_id,
                metric_code=metric.code,
                scope=Scope(scope),
                period=period,
                currency=constraints.get("currency"),
            ),
            intent=Intent.COMPUTE,
            comparison=Comparison(ComparisonKind.YOY, base, output="delta"),
            looks_numeric=True,
        )
        outcome = await run_structured(db, parsed, deadline_monotonic=deadline)
    if outcome.numeric is None:
        return False
    delta = outcome.numeric.value
    return delta <= 0 if question[4] == "增长" else delta >= 0
