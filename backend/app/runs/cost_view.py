"""模型用量、费用与预算账本的读取投影。

真相分层（不能混成一张“已花费”表）：

- `budget_ledger`：预算 reserve/settle/release 的 append-only 账本，按 ref 闭合；
- `run_steps.receipt.metered_retrieval`：每次实际模型发送的尝试、回执与用量；
- `run_steps.result.actual_cost`：P5 归因按冻结单价从**实际用量**算出的费用；
- `report_authorities`/调用回执：未来真实账单对账的权威来源，本模块不伪造。

因此本视图把“已计算费用”“无价格用量”“未知调用/预算敞口”分列，不用 token
估算冒充账单；不同币种不合计，缺价格显示 unknown，零模型必须有完整记录证明。
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    CostBudgetView,
    CostCallView,
    CostCurrencyTotal,
    CostRelatedRun,
    CostStateView,
    CostUsageView,
    CostView,
)
from app.db.models.runs import BudgetDimension, BudgetLedger, Run, RunStep
from app.db.models.workflow import RunPlanRevision
from app.gating.identity import Principal
from app.gating.run_access import load_run_for_view, run_visibility_clause

_DIMENSIONS = tuple(item.value for item in BudgetDimension)


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def _fmt(value: Decimal) -> str:
    return format(value, "f")


def _int(value: Any) -> int | None:
    if type(value) is int and value >= 0:
        return value
    return None


def _usage(attempt: dict[str, Any]) -> CostUsageView:
    response = attempt.get("response")
    payload = response.get("payload") if isinstance(response, dict) else None
    raw: dict[str, Any] = {}
    if isinstance(payload, dict):
        if isinstance(payload.get("usage"), dict):
            raw = payload["usage"]
        elif isinstance(payload.get("meta"), dict) and isinstance(
            payload["meta"].get("tokens"), dict
        ):
            raw = payload["meta"]["tokens"]
    prompt = _int(raw.get("prompt_tokens", raw.get("input_tokens")))
    completion = _int(raw.get("completion_tokens", raw.get("output_tokens")))
    details = raw.get("completion_tokens_details")
    reasoning = _int(
        details.get("reasoning_tokens")
        if isinstance(details, dict)
        else raw.get("reasoning_tokens")
    )
    total = _int(raw.get("total_tokens"))
    return CostUsageView(
        prompt_tokens=prompt,
        completion_tokens=completion,
        reasoning_tokens=reasoning,
        total_tokens=total,
    )


def _ledger_totals(
    ledger: list[BudgetLedger],
) -> tuple[
    dict[str, dict[str, Decimal]],
    dict[str, dict[str, dict[str, Decimal]]],
    dict[str, Any],
    list[str],
]:
    totals: dict[str, dict[str, Decimal]] = {
        dimension: {"reserve": Decimal(0), "settle": Decimal(0), "release": Decimal(0)}
        for dimension in _DIMENSIONS
    }
    by_ref: dict[str, dict[str, dict[str, Decimal]]] = {}
    details: dict[str, Any] = {}
    notes: list[str] = []
    for row in ledger:
        dimension = str(row.dimension)
        operation = str(row.op)
        amount = _decimal(row.amount)
        if amount is None:
            notes.append(f"账本条目 {row.entry_id} 金额不可解析，已跳过")
            continue
        totals.setdefault(
            dimension, {"reserve": Decimal(0), "settle": Decimal(0), "release": Decimal(0)}
        )
        bucket = totals[dimension]
        bucket[operation] = bucket.get(operation, Decimal(0)) + amount
        ref_state = by_ref.setdefault(row.ref, {"settle": {}, "release": {}, "reserve": {}})
        ref_state.setdefault(operation, {})
        ref_state[operation][dimension] = ref_state[operation].get(dimension, Decimal(0)) + amount
        if row.detail and row.ref not in details:
            details[row.ref] = row.detail
    return totals, by_ref, details, notes


def _outstanding(ref_state: dict[str, dict[str, Decimal]]) -> dict[str, Decimal]:
    result: dict[str, Decimal] = {}
    for dimension in (
        set(ref_state.get("reserve", {}))
        | set(ref_state.get("settle", {}))
        | set(ref_state.get("release", {}))
    ):
        outstanding = (
            ref_state.get("reserve", {}).get(dimension, Decimal(0))
            - ref_state.get("settle", {}).get(dimension, Decimal(0))
            - ref_state.get("release", {}).get(dimension, Decimal(0))
        )
        if outstanding > 0:
            result[dimension] = outstanding
    return result


def _step_cost(
    step: RunStep, settled_calls: int, notes: list[str]
) -> tuple[Decimal, str, str | None] | None:
    result = step.result if isinstance(step.result, dict) else {}
    raw = result.get("actual_cost")
    if raw is None:
        return None
    cost = _decimal(raw)
    if cost is None or cost < 0:
        notes.append(f"步骤 {step.logical_step_id} 的 actual_cost 不可解析，未计入费用")
        return None
    currency = result.get("cost_currency")
    if not isinstance(currency, str) or not currency:
        notes.append(f"步骤 {step.logical_step_id} 的费用缺少币种，未计入合计")
        return None
    if settled_calls == 0:
        notes.append(f"步骤 {step.logical_step_id} 有费用但无已结算调用，未归属")
        return None
    if settled_calls > 1:
        notes.append(
            f"步骤 {step.logical_step_id} 有 {settled_calls} 个已结算调用但只有一个步骤费用，"
            "无法唯一归属"
        )
        return None
    price_basis = result.get("price_basis_sha256")
    if not isinstance(price_basis, str) or re.fullmatch(r"[0-9a-f]{64}", price_basis) is None:
        notes.append(f"步骤 {step.logical_step_id} 的费用缺少有效冻结价格身份，未计入合计")
        return None
    return cost, currency, price_basis


def build_cost_view(
    run: Run,
    steps: list[RunStep],
    ledger: list[BudgetLedger],
    state_by_action: dict[str, uuid.UUID],
    *,
    related_runs: list[CostRelatedRun] | None = None,
) -> CostView:
    notes: list[str] = []
    totals, by_ref, ledger_details, ledger_notes = _ledger_totals(ledger)
    notes.extend(ledger_notes)
    calls: list[CostCallView] = []
    unknown_notes: list[str] = []

    for step in steps:
        receipt = step.receipt if isinstance(step.receipt, dict) else {}
        section = receipt.get("metered_retrieval")
        if section is None:
            continue
        if not isinstance(section, dict) or section.get("version") != 1:
            notes.append(f"步骤 {step.logical_step_id} 的模型回执版本不兼容，未展开")
            continue
        raw_calls = section.get("calls")
        if not isinstance(raw_calls, dict):
            notes.append(f"步骤 {step.logical_step_id} 的模型回执 calls 非对象，未展开")
            continue
        attempts: list[dict[str, Any]] = []
        for request_key, call in raw_calls.items():
            if not isinstance(call, dict) or not isinstance(call.get("attempts"), list):
                notes.append(f"步骤 {step.logical_step_id} 的模型回执尝试结构非法，未展开")
                continue
            for index, attempt in enumerate(call["attempts"]):
                if not isinstance(attempt, dict):
                    notes.append(f"步骤 {step.logical_step_id} 的模型尝试非对象，未展开")
                    continue
                attempts.append(
                    {
                        "request_key": request_key,
                        "attempt_index": index,
                        "profile_hash": call.get("profile_hash"),
                        **attempt,
                    }
                )
        settled = [
            attempt_item for attempt_item in attempts if attempt_item.get("state") == "settled"
        ]
        step_cost = _step_cost(step, len(settled), notes)
        for attempt_item in attempts:
            state = str(attempt_item.get("state", "unknown"))
            if state not in {"settled", "intent", "unknown", "not_sent"}:
                notes.append(f"步骤 {step.logical_step_id} 出现未知模型尝试状态 {state}")
                state = "unknown"
            ref = attempt_item.get("ref")
            ref = ref if isinstance(ref, str) else ""
            ref_state = by_ref.get(ref, {"reserve": {}, "settle": {}, "release": {}})
            outstanding = _outstanding(ref_state)
            raw_detail = ledger_details.get(ref)
            detail: dict[str, Any] = raw_detail if isinstance(raw_detail, dict) else {}
            usage = _usage(attempt_item)
            billable = ref_state.get("settle", {}).get("tokens")
            if state == "settled" and billable is None:
                unknown_notes.append(
                    f"步骤 {step.logical_step_id} 的调用 {ref or '(缺 ref)'} 已结算但账本缺 tokens"
                )
            usage = usage.model_copy(
                update={"billable_tokens": _fmt(billable) if billable is not None else None}
            )
            cost: Decimal | None = None
            currency: str | None = None
            price_basis: str | None = None
            cost_status: Literal["computed", "unknown_price", "unknown", "not_sent"]
            if state == "not_sent":
                cost_status = "not_sent"
            elif state == "settled" and step_cost is not None and attempt_item is settled[0]:
                cost, currency, price_basis = step_cost
                cost_status = "computed"
            elif state == "settled":
                cost_status = "unknown_price"
                unknown_notes.append(
                    f"步骤 {step.logical_step_id} 的调用 {ref or '(缺 ref)'} 已结算但缺适用价格"
                )
            else:
                cost_status = "unknown"
                unknown_notes.append(
                    f"步骤 {step.logical_step_id} 的调用 {ref or '(缺 ref)'} 仍为 {state}"
                )
            calls.append(
                CostCallView(
                    step_id=step.step_id,
                    logical_step_id=step.logical_step_id,
                    step_seq=step.step_seq,
                    state_id=state_by_action.get(str(step.step_id)),
                    attempt=step.attempt,
                    attempt_index=int(attempt_item.get("attempt_index", 0)),
                    ref=ref,
                    status=state,
                    usage=usage,
                    computed_cost=_fmt(cost) if cost is not None else None,
                    currency=currency,
                    cost_status=cost_status,
                    price_basis_sha256=price_basis,
                    profile_sha256=(
                        attempt_item.get("profile_hash")
                        if isinstance(attempt_item.get("profile_hash"), str)
                        else None
                    ),
                    model=detail.get("model") if isinstance(detail.get("model"), str) else None,
                    provider=detail.get("provider")
                    if isinstance(detail.get("provider"), str)
                    else None,
                    reason=(
                        attempt_item.get("reason")
                        if isinstance(attempt_item.get("reason"), str)
                        else None
                    ),
                    budget_settled={
                        key: _fmt(value) for key, value in ref_state.get("settle", {}).items()
                    },
                    budget_outstanding={key: _fmt(value) for key, value in outstanding.items()},
                )
            )

    notes.extend(dict.fromkeys(unknown_notes))
    calls.sort(key=lambda call_view: (call_view.step_seq, call_view.attempt_index))
    unknown_calls = sum(
        1 for call_view in calls if call_view.cost_status in ("unknown_price", "unknown")
    )

    def currency_totals(items: list[CostCallView]) -> list[CostCurrencyTotal]:
        grouped: dict[str, dict[str, Any]] = {}
        for call_view in items:
            if call_view.computed_cost is None or call_view.currency is None:
                continue
            bucket = grouped.setdefault(
                call_view.currency, {"cost": Decimal(0), "calls": 0, "unknown": 0}
            )
            bucket["cost"] += Decimal(call_view.computed_cost)
            bucket["calls"] += 1
            if call_view.cost_status in ("unknown_price", "unknown"):
                bucket["unknown"] += 1
        return [
            CostCurrencyTotal(
                currency=currency,
                computed_cost=_fmt(value["cost"]),
                call_count=value["calls"],
                unknown_calls=value["unknown"],
            )
            for currency, value in sorted(grouped.items())
        ]

    by_state: dict[uuid.UUID | None, list[CostCallView]] = {}
    for call_view in calls:
        by_state.setdefault(call_view.state_id, []).append(call_view)
    states = [
        CostStateView(
            state_id=state_id,
            call_count=len(items),
            unknown_calls=sum(
                1 for call_view in items if call_view.cost_status in ("unknown_price", "unknown")
            ),
            currency_totals=currency_totals(items),
        )
        for state_id, items in by_state.items()
        if state_id is not None
    ]
    states.sort(key=lambda item: str(item.state_id))
    unallocated_items = by_state.get(None, [])
    unallocated = CostStateView(
        state_id=None,
        call_count=len(unallocated_items),
        unknown_calls=sum(
            1 for item in unallocated_items if item.cost_status in ("unknown_price", "unknown")
        ),
        currency_totals=currency_totals(unallocated_items),
    )

    limits = {dimension: str(value) for dimension, value in (run.budget_limits or {}).items()}
    spent: dict[str, str] = {}
    reserved: dict[str, str] = {}
    available: dict[str, str] = {}
    for dimension in _DIMENSIONS:
        bucket = totals.get(
            dimension, {"reserve": Decimal(0), "settle": Decimal(0), "release": Decimal(0)}
        )
        limit = _decimal(limits.get(dimension)) or Decimal(0)
        dim_spent = bucket.get("settle", Decimal(0))
        dim_reserved = (
            bucket.get("reserve", Decimal(0))
            - bucket.get("settle", Decimal(0))
            - bucket.get("release", Decimal(0))
        )
        spent[dimension] = _fmt(dim_spent)
        reserved[dimension] = _fmt(dim_reserved)
        available[dimension] = _fmt(limit - dim_spent - dim_reserved)

    unknown_refs = {ref: ref_state for ref, ref_state in by_ref.items() if _outstanding(ref_state)}
    exposure: dict[str, str] = {}
    for ref_state in unknown_refs.values():
        for dimension, amount in _outstanding(ref_state).items():
            exposure[dimension] = _fmt((_decimal(exposure.get(dimension)) or Decimal(0)) + amount)
    for dimension in _DIMENSIONS:
        exposure.setdefault(dimension, "0")

    budget = CostBudgetView(
        limits=limits,
        spent=spent,
        reserved=reserved,
        available=available,
        reserve_total={
            dimension: _fmt(totals.get(dimension, {}).get("reserve", Decimal(0)))
            for dimension in _DIMENSIONS
        },
        settle_total={
            dimension: _fmt(totals.get(dimension, {}).get("settle", Decimal(0)))
            for dimension in _DIMENSIONS
        },
        release_total={
            dimension: _fmt(totals.get(dimension, {}).get("release", Decimal(0)))
            for dimension in _DIMENSIONS
        },
        unknown_ref_count=len(unknown_refs),
        exposure=exposure,
    )
    settled_tokens = totals.get("tokens", {}).get("settle", Decimal(0))
    zero_model_confirmed = (
        not notes
        and settled_tokens == 0
        and len(unknown_refs) == 0
        and all(
            item.status == "not_sent"
            and bool(by_ref.get(item.ref, {}).get("reserve"))
            and by_ref[item.ref]["reserve"] == by_ref[item.ref]["release"]
            and not by_ref[item.ref]["settle"]
            for item in calls
        )
    )
    if zero_model_confirmed:
        notes.append("完整调用记录证明本次运行未发生可计费模型调用")
    related = list(related_runs or [])
    authority_run_id = getattr(run, "authority_run_id", None)
    cross_run_note: str | None = None
    if authority_run_id is not None:
        cross_run_note = (
            "本任务是受治理执行 run，费用归属本 run；来源报告只显示关联信息，"
            "不把本 run 费用重复累加到来源报告。"
        )
    if related:
        cross_run_note = "关联执行任务的费用只在其自身 run 计列；本页展示关联关系，不重复累加。"
    return CostView(
        run_id=run.run_id,
        calls=calls,
        currency_totals=currency_totals(calls),
        states=states,
        unallocated=unallocated,
        budget=budget,
        unknown_calls=unknown_calls,
        zero_model_confirmed=zero_model_confirmed,
        notes=list(dict.fromkeys(notes)),
        authority_run_id=authority_run_id,
        related_runs=related,
        cross_run_note=cross_run_note,
    )


async def cost_view(session: AsyncSession, principal: Principal, run_id: uuid.UUID) -> CostView:
    run = await load_run_for_view(session, principal, run_id)
    steps = list(
        (
            await session.scalars(
                select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_seq)
            )
        ).all()
    )
    ledger = list(
        (
            await session.scalars(
                select(BudgetLedger)
                .where(BudgetLedger.run_id == run_id)
                .order_by(BudgetLedger.entry_id)
            )
        ).all()
    )
    revisions = list(
        (
            await session.scalars(select(RunPlanRevision).where(RunPlanRevision.run_id == run_id))
        ).all()
    )
    state_by_action: dict[str, uuid.UUID] = {}
    for revision in revisions:
        plan = revision.plan if isinstance(revision.plan, dict) else {}
        for state in plan.get("states", []):
            if not isinstance(state, dict):
                continue
            try:
                state_id = uuid.UUID(str(state["state_id"]))
            except (KeyError, ValueError, TypeError):
                continue
            for group in state.get("groups", []):
                if not isinstance(group, list):
                    continue
                for action in group:
                    if not isinstance(action, dict) or "action_id" not in action:
                        continue
                    try:
                        state_by_action[str(action["action_id"])] = state_id
                    except (ValueError, TypeError):
                        continue
    related_runs: list[CostRelatedRun] = []
    if run.authority_run_id is not None:
        source = await session.scalar(
            select(Run).where(
                Run.run_id == run.authority_run_id,
                run_visibility_clause(principal),
            )
        )
        if source is not None:
            related_runs.append(
                CostRelatedRun(
                    run_id=source.run_id,
                    relationship="source",
                    kind=source.kind,
                    status=source.status.value,
                )
            )
    else:
        executors = list(
            (
                await session.scalars(
                    select(Run)
                    .where(
                        Run.authority_run_id == run.run_id,
                        run_visibility_clause(principal),
                    )
                    .order_by(Run.created_at)
                )
            ).all()
        )
        related_runs.extend(
            CostRelatedRun(
                run_id=row.run_id,
                relationship="executor",
                kind=row.kind,
                status=row.status.value,
            )
            for row in executors
        )
    return build_cost_view(run, steps, ledger, state_by_action, related_runs=related_runs)


__all__ = ["build_cost_view", "cost_view"]
