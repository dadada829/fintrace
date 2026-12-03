"""Execute the registered M3a revenue and operating cash flow rule."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import localcontext
from typing import Any
from uuid import UUID, uuid4

from app.answer.composite import bind_composite_number
from app.answer.execution import _require_authorized_sources, render_answer
from app.answer.formatting import exact_value, is_currency_amount
from app.answer.planner import R06_INPUT_REFS, R06Plan, ReportSource, plan_r06
from app.answer.service import present_answer
from app.api.schemas.retrieve import EvidenceBundleModel, EvidenceItemModel, RequirementModel
from app.config.models import AnswerR06Policy, AShareProfile
from app.diligence.contracts import AnalysisPeriod, DecimalPolicy, FormulaInput, RuleOutcome
from app.embed.jobs import Factory, digest
from app.errors import ValidationError
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES
from app.facts.models import PeriodPrecision, PeriodType
from app.rag.models import ComparisonKind, Intent, ParsedQuery, PeriodWindow
from app.rag.query_analysis import match_r06_question, yoy_base_dates
from app.rules.engine import (
    InputUnavailableError,
    Measure,
    RuleResult,
    r06_growth,
    require_adjacent_periods,
)
from app.rules.equations import decimal_context

_ROLES = R06_INPUT_REFS
_REVENUE_LABELS = {
    "营业收入": "total_revenue",
    "总收入": "total_revenue",
    "营业总收入": "total_operating_revenue",
    "净销售额": "net_sales",
    "销售收入": "net_sales",
}
_DECIMAL = DecimalPolicy(
    precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
)


def _periods(question: ParsedQuery, policy: AnswerR06Policy) -> tuple[AnalysisPeriod, ...]:
    window = question.constraints.period
    if (
        window is None
        or window.period_start is None
        or window.period_type is not PeriodType.DURATION
        or window.period_start.year < 2
        or question.unsupported_expression
        or (question.comparison is not None and question.comparison.kind != ComparisonKind.YOY)
    ):
        raise InputUnavailableError("period_incomparable", "请指定一个可用于同比的完整期间")
    if window.has_annual_week_length and policy.max_period_day_difference >= 7:
        raise InputUnavailableError("period_incomparable", "比较政策允许两个财年长度，基期尚未明确")
    start, end = yoy_base_dates(
        period_type=window.period_type,
        period_start=window.period_start,
        period_end=window.period_end,
    )
    current = AnalysisPeriod(
        kind=PeriodType.DURATION, start=window.period_start, end=window.period_end
    )
    prior = AnalysisPeriod(kind=PeriodType.DURATION, start=start, end=end)
    require_adjacent_periods(current, prior, policy.max_period_day_difference)
    return current, prior


def _bundle(question: ParsedQuery, *, health: str = "normal") -> EvidenceBundleModel:
    return EvidenceBundleModel(
        schema_version="evidence-bundle-v1",
        bundle_id=str(uuid4()),
        query=question.query,
        intent="diagnostic",
        route="facts",
        probe_reason="diagnostic",
        constraints={},
        requirements=[],
        items=[],
        answer_slots=[],
        sufficiency="insufficient",
        retrieval_health=health,
        reason_codes=[],
        gaps=[],
        warnings=[],
        channel_diagnostics=[],
    )


def _unassessed(
    question: ParsedQuery,
    reason: str,
    detail: str,
    *,
    health: str = "normal",
    sufficiency: str = "insufficient",
) -> dict[str, Any]:
    message = f"无法评估收入与经营现金流增速是否背离。{detail}"
    bundle = _bundle(question, health=health).model_copy(
        update={
            "sufficiency": sufficiency,
            "reason_codes": [reason],
            "gaps": [detail],
            "requirements": [
                RequirementModel(kind="rule_check", detail="R06", satisfied=False, gap=detail)
            ],
        }
    )
    return {
        **render_answer(bundle, []),
        "presentation_version": "answer-presentation-v1",
        "answer": message,
        "answer_mode": "fallback",
        "synthesis_status": "not_required",
        "sources": [],
        "segments": [{"text": message, "source_refs": []}],
        "analysis": {
            "version": "answer-r06-v1",
            "complete": False,
            "rule": {
                "code": "R06",
                "version": "2",
                "outcome": "unassessed",
                "reason": reason,
                "explanation": detail,
                "inputs": [],
                "measures": [],
            },
        },
    }


async def execute_r06(
    question: ParsedQuery,
    policy: AnswerR06Policy | None,
    *,
    allowed: set[UUID],
    deadline: float,
    factory: Factory,
    fetch: Callable[[ParsedQuery], Awaitable[EvidenceBundleModel]],
    requested_metric: str | None = None,
    plan_receipt: bool = False,
    profile: AShareProfile | None = None,
) -> dict[str, Any]:
    """Read exactly four Fact slots, evaluate the frozen rule, and verify every source."""
    docs = set(question.constraints.allowed_doc_ids)
    if not docs or not docs <= allowed:
        raise ValidationError("R06 需要可信服务端文档授权")
    if policy is None:
        return _unassessed(question, "policy_unconfigured", "尚未登记 R06 的收入口径和比较政策。")
    phrased_metric = _REVENUE_LABELS.get(match_r06_question(question.query) or "")
    if any(
        metric not in {None, policy.revenue_metric} for metric in (requested_metric, phrased_metric)
    ):
        return _unassessed(
            question, "revenue_basis_mismatch", "所问收入口径与当前 R06 政策不一致。"
        )
    plan = None
    try:
        current, prior = _periods(question, policy)
        report = None
        policy_identity = {
            **policy.model_dump(mode="json"),
            "decimal": _DECIMAL.model_dump(mode="json"),
        }
        if profile is not None:
            year = current.end.year
            report = next(
                (r for r in profile.reports if docs == {r.doc_id} and r.fiscal_year == year), None
            )
            if (
                report is None
                or current.start != date(year, 1, 1)
                or current.end != date(year, 12, 31)
            ):
                raise InputUnavailableError(
                    "same_report_required", "请选择该年度的一份已审核年报。"
                )
            policy_identity["input_basis"] = "same_report_annual_statement_columns"
        plan = plan_r06(
            question.constraints,
            policy.revenue_metric,
            current,
            prior,
            digest(policy_identity),
            same_report=report is not None,
        )
        source = (
            ReportSource(
                str(report.doc_id),
                report.sha256,
                report.source_version,
                report.parser_version,
                report.locator_version,
            )
            if report is not None
            else None
        )
        async with asyncio.timeout_at(deadline):
            result = await _evaluate(
                question, policy, current, prior, docs, factory, fetch, plan, source
            )
    except InputUnavailableError as exc:
        result = _unassessed(question, exc.reason, exc.detail)
    except TimeoutError:
        result = _unassessed(
            question, "request_deadline", "未能在截止时间前核对全部输入。", health="failed"
        )
    if plan_receipt and plan is not None:
        result["analysis"]["plan"] = plan.receipt()
    return result


async def _evaluate(
    question: ParsedQuery,
    policy: AnswerR06Policy,
    current: AnalysisPeriod,
    prior: AnalysisPeriod,
    docs: set[UUID],
    factory: Factory,
    fetch: Callable[[ParsedQuery], Awaitable[EvidenceBundleModel]],
    plan: R06Plan,
    source: ReportSource | None,
) -> dict[str, Any]:
    bundle = _bundle(question)

    async def fetch_period(metric: str, period: AnalysisPeriod) -> EvidenceBundleModel:
        window = PeriodWindow(period.kind, period.start, period.end, PeriodPrecision.EXACT)
        query = replace(
            question,
            intent=Intent.FACT_QUERY,
            comparison=None,
            looks_numeric=True,
            a_share_report_column_fact=source is not None,
            constraints=replace(question.constraints, metric_code=metric, period=window),
        )
        result = await fetch(query)
        _require_authorized_sources(result, docs)
        return result

    for requirement in plan.inputs:
        role, metric, period = (
            requirement.requirement_ref,
            requirement.metric_code,
            requirement.period,
        )
        stored_metric = metric
        if requirement.source_column is not None:
            current_code, comparative_code = ANNUAL_COMPARISON_CODES[metric]
            stored_metric = (
                current_code if requirement.source_column == "current" else comparative_code
            )
        result = await fetch_period(stored_metric, period)
        if result.retrieval_health == "failed":
            return _unassessed(question, "retrieval_failed", f"{role} 检索失败。", health="failed")
        if result.sufficiency in {"conflicting", "ambiguous"}:
            return _unassessed(
                question,
                "source_conflict" if result.sufficiency == "conflicting" else "ambiguous",
                f"{role} 缺少唯一一致的 Fact。",
                health=result.retrieval_health,
                sufficiency=result.sufficiency,
            )
        number = bind_composite_number(result) if result.route == "facts" else None
        if number is None:
            # An adjacent fiscal year with the other week count can explain a missing
            # equal-length base. It can never be used as an input to this rule.
            window = question.constraints.period
            if (
                source is None
                and role in {"prior_revenue", "prior_cfo"}
                and window is not None
                and window.has_annual_week_length
                and prior.start is not None
            ):
                days = (prior.end - prior.start).days + 1
                other_weeks = 53 if days == 52 * 7 else 52
                alternative = prior.model_copy(
                    update={"start": prior.end - timedelta(days=other_weeks * 7 - 1)}
                )
                other = await fetch_period(metric, alternative)
                other_number = bind_composite_number(other) if other.route == "facts" else None
                current_item = bundle.items[-1]
                if (
                    other_number is not None
                    and _input_matches(other_number.current, metric, alternative, question)
                    and _fact_identity(other_number.current) == _fact_identity(current_item)
                ):
                    require_adjacent_periods(current, alternative, policy.max_period_day_difference)
            raise InputUnavailableError("missing_input", f"{role} 缺少合格且可回查的已提交 Fact。")
        item = number.current
        if not _input_matches(item, stored_metric, period, question):
            raise InputUnavailableError("identity_mismatch", f"{role} 与所需 Fact 身份不一致。")
        bundle.items.append(item.model_copy(update={"evidence_id": role, "metric_code": metric}))
        bundle.answer_slots.append(result.answer_slots[0].model_copy(update={"evidence_id": role}))
        if result.retrieval_health == "degraded":
            bundle.retrieval_health = "degraded"

    identities = {_fact_identity(fact) for fact in bundle.items}
    if (
        len(identities) != 1
        or any(
            not fact.currency
            or not (fact.unit == "currency" or is_currency_amount(fact.unit or "", fact.currency))
            for fact in bundle.items
        )
        or len({fact.fact_id for fact in bundle.items}) != len(_ROLES)
    ):
        raise InputUnavailableError("identity_mismatch", "四项 Fact 必须属于同一主体、口径和币种。")
    if source is not None:
        _require_same_report_rows(bundle.items, source)
    bundle.sufficiency = "sufficient"
    bundle.requirements = [RequirementModel(kind="rule_check", detail="R06", satisfied=True)]
    presentation = await present_answer(bundle, render_answer(bundle, []), factory, docs)
    if presentation["answer_mode"] != "deterministic":
        raise InputUnavailableError(
            "source_identity_unavailable", "未能核对四项 Fact 的原文版本和定位。"
        )

    current_revenue, prior_revenue, current_cfo, prior_cfo = (
        exact_value(slot) for slot in bundle.answer_slots
    )
    with localcontext(decimal_context(_DECIMAL)):
        triggered, measures = r06_growth(
            current_revenue, prior_revenue, current_cfo, prior_cfo, policy.divergence_threshold
        )
    inputs = tuple(
        FormulaInput.model_validate({"role": fact.evidence_id, "fact_id": fact.fact_id})
        for fact in bundle.items
    )
    message = (
        "收入增速高于经营现金流增速，差值超过 R06 政策阈值。"
        if triggered
        else "收入增速减去经营现金流增速的差值未超过 R06 政策阈值。"
    )
    rule = RuleResult(
        code="R06",
        period=current,
        input_sha256=digest([fact.model_dump(mode="json") for fact in bundle.items]),
        policy_sha256=plan.policy_sha256,
        outcome=RuleOutcome.TRIGGERED if triggered else RuleOutcome.CLEAR,
        reason=None,
        explanation=message,
        inputs=inputs,
        measures=tuple(
            Measure(name=name, value=value, unit="ratio", inputs=inputs) for name, value in measures
        ),
    )
    refs = [source["source_ref"] for source in presentation["sources"]]
    finding = {
        "claim_id": "C00",
        "type": "derived_analysis",
        "text": message,
        "source_refs": refs,
        "requirement_refs": ["R06"],
        "derivation_ref": "R06",
    }
    analysis = {
        "version": "answer-r06-v1",
        "complete": True,
        "rule": {
            **rule.model_dump(mode="json"),
            "source_refs": refs,
            "policy": policy.model_dump(mode="json"),
        },
    }
    return {
        **presentation,
        "answer": f"{message}\n{presentation['answer']}",
        "segments": [finding, *presentation["segments"]],
        "analysis": analysis,
    }


def _fact_identity(item: EvidenceItemModel) -> tuple[str | None, str | None, str | None]:
    return item.entity_id, item.scope, item.currency


def _require_same_report_rows(items: list[EvidenceItemModel], source: ReportSource) -> None:
    for current, prior in zip(items[::2], items[1::2], strict=True):
        first, second = current.source_fragments[0], prior.source_fragments[0]
        if (
            any(ReportSource.from_fragment(fragment) != source for fragment in (first, second))
            or len(first.locators) != 1
            or len(second.locators) != 1
            or (current.unit, current.scale) != (prior.unit, prior.scale)
            or current.scope != "consolidated"
            or current.currency != "CNY"
        ):
            raise InputUnavailableError(
                "source_identity_unavailable", "年度输入缺少同版合并报表依据。"
            )
        a, b = first.locators[0], second.locators[0]
        if (
            None in (a.table_ordinal, a.row_idx, a.col_idx, b.table_ordinal, b.row_idx, b.col_idx)
            or (a.table_ordinal, a.row_idx) != (b.table_ordinal, b.row_idx)
            or a.col_idx == b.col_idx
        ):
            raise InputUnavailableError(
                "source_identity_unavailable", "年度本期和比较期须来自同一报表行。"
            )


def _input_matches(
    item: EvidenceItemModel, metric: str, period: AnalysisPeriod, question: ParsedQuery
) -> bool:
    constraints = question.constraints
    return (
        item.metric_code == metric
        and item.period_type == period.kind
        and period.start is not None
        and item.period_start == period.start.isoformat()
        and item.period_end == period.end.isoformat()
        and (constraints.entity_id is None or item.entity_id == str(constraints.entity_id))
        and (constraints.scope is None or item.scope == constraints.scope)
        and (constraints.currency is None or item.currency == constraints.currency)
    )
