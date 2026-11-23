"""Check annual disclosure premises against committed facts and quoted disclosures."""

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
_AMOUNT = r"[0-9][0-9,]*(?:\.[0-9]+)?"
_UNIT = r"(?:亿元|百万元|万元|千元|元)"
_CASH_REVERSAL = re.compile(
    r"经营活动(?:(?:产生|使用)的)?现金净流([入出])"
    rf"({_AMOUNT}){_UNIT},上年同期(?:为)?(?:现金)?净流([入出])({_AMOUNT}){_UNIT}"
)
_STATEMENT_BOUNDARY = re.compile(r"[。；;！？!?]")
_YOY_METRICS = {
    "经营活动现金流量净额": r"经营活动(?:(?:产生|使用)的)?现金流(?:量)?净额",
    "营业收入": "营业收入",
}
_REPORT_PERIOD = r"(?:(?P<year>[0-9]{4})年(?:度)?|(?:本)?报告期(?:内)?|本期|本年度)"
_SCOPE = r"(?P<scope>本集团|集团|合并|母公司|本公司|公司)"
_YOY_CHANGE = (
    r"(?P<direction>上升|增长|增加|下降|减少|下滑)"
    r"(?=$|[0-9,]|[了至][+-]?[0-9]|的(?:主要)?原因)"
)
_YOY_DIRECTION = {
    topic: re.compile(
        rf"(?:{metric}(?:变动|变化)原因说明:)?"
        rf"(?:{_REPORT_PERIOD},?)?{_SCOPE}?{metric}"
        rf"(?:(?:为|达)?[+-]?{_AMOUNT}{_UNIT})?,?同比{_YOY_CHANGE}"
    )
    for topic, metric in _YOY_METRICS.items()
}
_CASH_TOPIC = "经营活动现金流量净额"
_OPERATING_INFLOW = r"经营活动(?:产生的)?现金净流入"
_HEADED_CASH_YOY = re.compile(
    rf"(?:\([0-9]+\))?{_YOY_METRICS[_CASH_TOPIC]}:{_REPORT_PERIOD}"
    rf"(?:{_SCOPE}?{_OPERATING_INFLOW}|(?:现金)?净流入)(?:为|:)?{_AMOUNT}{_UNIT}"
    rf"(?:\((?P<prior>[0-9]{{4}})年(?:度)?(?:现金)?净流入(?:为|:)?{_AMOUNT}{_UNIT}\)"
    rf"|,较上年(?:同期)?(?:增加|减少)净流入{_AMOUNT}{_UNIT})?,"
    rf"同比{_YOY_CHANGE}"
)
_INCREASE = {"上升", "增长", "增加"}


def contradicts_selected_direction(query: str, witnesses: tuple[tuple[str, str], ...]) -> bool:
    """Reject a premise when the quoted overall metric moves in the opposite direction."""
    question = _ANNUAL_PREMISE.fullmatch(query.strip())
    if question is None or (yoy := _YOY_DIRECTION.get(question[3])) is None:
        return False
    year, scope, topic, requested = question.groups()
    patterns = (yoy, _HEADED_CASH_YOY) if topic == _CASH_TOPIC else (yoy,)
    directions: set[str] = set()
    for _, witness in witnesses:
        compact = "".join(unicodedata.normalize("NFKC", witness).split())
        for statement in _STATEMENT_BOUNDARY.split(compact):
            for pattern in patterns:
                change = pattern.match(statement)
                if change is None:
                    continue
                fields = change.groupdict()
                if (
                    fields["year"] in (None, year)
                    and fields.get("prior") in (None, str(int(year) - 1))
                    and (
                        fields["scope"] == scope
                        or (scope == "合并" and fields["scope"] != "母公司")
                    )
                ):
                    directions.add("增长" if fields["direction"] in _INCREASE else "下降")
        if topic == _CASH_TOPIC:
            for current, current_amount, prior, prior_amount in _CASH_REVERSAL.findall(compact):
                if current != prior and all(
                    Decimal(value.replace(",", "")) > 0 for value in (current_amount, prior_amount)
                ):
                    directions.add("增长" if current == "入" else "下降")
    opposite = "下降" if requested == "增长" else "增长"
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
