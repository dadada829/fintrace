"""Execute the registered M3a revenue and operating cash flow rule."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict, replace
from decimal import localcontext
from typing import Any
from uuid import UUID, uuid4

from app.answer.composite import bind_composite_number
from app.answer.execution import _require_authorized_sources, render_answer
from app.answer.formatting import exact_value, is_currency_amount
from app.answer.planner import Operation, Output, Step, validate_steps
from app.answer.service import present_answer
from app.api.schemas.retrieve import EvidenceBundleModel, RequirementModel
from app.config.models import AnswerR06Policy
from app.diligence.contracts import AnalysisPeriod, DecimalPolicy, FormulaInput, RuleOutcome
from app.embed.jobs import Factory, digest
from app.errors import ValidationError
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

_ROLES = ("current_revenue", "prior_revenue", "current_cfo", "prior_cfo")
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
_STEPS = (
    Step("facts", Operation.FACT, (), Output.FACTS, "committed-facts-v1", ("R06",)),
    Step("rule", Operation.RULE_CHECK, ("facts",), Output.RULE_RESULT, "R06:2", ("R06",)),
    Step("verify", Operation.VERIFY, ("rule", "facts"), Output.VERIFIED_CLAIMS, "r06-v1", ("R06",)),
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
    validate_steps(_STEPS)
    try:
        current, prior = _periods(question, policy)
        async with asyncio.timeout_at(deadline):
            return await _evaluate(
                question, policy, current, prior, docs, factory, fetch, plan_receipt
            )
    except InputUnavailableError as exc:
        return _unassessed(question, exc.reason, exc.detail)
    except TimeoutError:
        return _unassessed(
            question, "request_deadline", "未能在截止时间前核对全部输入。", health="failed"
        )


async def _evaluate(
    question: ParsedQuery,
    policy: AnswerR06Policy,
    current: AnalysisPeriod,
    prior: AnalysisPeriod,
    docs: set[UUID],
    factory: Factory,
    fetch: Callable[[ParsedQuery], Awaitable[EvidenceBundleModel]],
    plan_receipt: bool,
) -> dict[str, Any]:
    bundle = _bundle(question)
    metrics = (policy.revenue_metric, policy.revenue_metric, "cfo_operating", "cfo_operating")
    for role, metric, period in zip(_ROLES, metrics, (current, prior, current, prior), strict=True):
        window = PeriodWindow(period.kind, period.start, period.end, PeriodPrecision.EXACT)
        query = replace(
            question,
            intent=Intent.FACT_QUERY,
            comparison=None,
            looks_numeric=True,
            constraints=replace(question.constraints, metric_code=metric, period=window),
        )
        result = await fetch(query)
        _require_authorized_sources(result, docs)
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
            raise InputUnavailableError("missing_input", f"{role} 缺少合格且可回查的已提交 Fact。")
        item = number.current
        if (
            item.metric_code != metric
            or item.period_type != period.kind
            or period.start is None
            or item.period_start != period.start.isoformat()
            or item.period_end != period.end.isoformat()
            or (
                question.constraints.entity_id
                and item.entity_id != str(question.constraints.entity_id)
            )
            or (question.constraints.scope and item.scope != question.constraints.scope)
            or (question.constraints.currency and item.currency != question.constraints.currency)
        ):
            raise InputUnavailableError("identity_mismatch", f"{role} 与所需 Fact 身份不一致。")
        bundle.items.append(item.model_copy(update={"evidence_id": role}))
        bundle.answer_slots.append(result.answer_slots[0].model_copy(update={"evidence_id": role}))
        if result.retrieval_health == "degraded":
            bundle.retrieval_health = "degraded"

    identities = {(fact.entity_id, fact.scope, fact.currency) for fact in bundle.items}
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
        policy_sha256=digest(
            {**policy.model_dump(mode="json"), "decimal": _DECIMAL.model_dump(mode="json")}
        ),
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
    if plan_receipt:
        analysis["plan"] = {"version": "m3a-r06-v1", "steps": [asdict(step) for step in _STEPS]}
    return {
        **presentation,
        "answer": f"{message}\n{presentation['answer']}",
        "segments": [finding, *presentation["segments"]],
        "analysis": analysis,
    }
