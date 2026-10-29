"""固定双层流程的原子迁移。所有 worker 写入先锁 run，再校验进度版本。"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.runs import BudgetDimension, LedgerOp, Run, RunStatus, RunStep, StepStatus
from app.db.models.workflow import RunPlanRevision, RunState, RunWorkflow
from app.errors import RunStateConflictError, ValidationError
from app.prompts.registry import DEFAULT_TEMPLATE_ID, TemplateSnapshot, freeze_template
from app.runs import repository as core
from app.runs.budget import BudgetError
from app.runs.canonical import CANONICALIZATION_VERSION, canonical_json, prepare_canonical_args
from app.runs.crash_hook import crash
from app.workflow.domain import (
    ENGINE_VERSION,
    GOVERNED_WORKFLOW_ENGINE_VERSION,
    MAX_REPLANS,
    Goal,
    InnerPhase,
    Phase,
    Plan,
    WorkflowRequest,
    merge_results,
    validate_patch,
)
from app.workflow.nodes import initial_plan, repair_plan


@dataclass(frozen=True)
class DispatchGroup:
    group_id: uuid.UUID
    revision: int
    version: int
    members: tuple[uuid.UUID, ...]


async def initialize_locked(session: AsyncSession, run: Run, request: dict[str, Any]) -> None:
    body = WorkflowRequest.model_validate(request)
    business = body.diligence_input_sha256 is not None
    if body.diligence_input_sha256 is not None:
        from app.diligence.plan import business_goal
        from app.diligence.store import load_inputs

        inputs = await load_inputs(session, body.diligence_input_sha256)
        if body.goal != business_goal(inputs) or body.scenario != "pass":
            raise ValidationError("尽调目标必须从服务端冻结输入生成")
    template = await freeze_template(session, DEFAULT_TEMPLATE_ID)
    if Decimal(run.budget_limits["replans"]) > MAX_REPLANS:
        raise ValidationError("重规划上限不得超过 2 次")
    run.goal = body.goal.model_dump(mode="json")
    run.execution_config = {
        **run.execution_config,
        "workflow_engine_version": ENGINE_VERSION,
        "workflow_schema_version": "workflow-progress-v1",
        "workflow_scenario": body.scenario,
        "workflow_template": template.model_dump(mode="json"),
        "workflow_max_parallel": 2,
        "workflow_allowed_operations": ["p5.local@2", "p5.attribute@1", "p3.retrieve@1"]
        if business
        else ["fake.noop@1"],
        "workflow_business_mode": "diligence-v2" if business else "fixture",
        **({"diligence_input_sha256": body.diligence_input_sha256} if business else {}),
    }
    governance = run.execution_config.get("workflow_governance")
    if governance is not None:
        if not business:
            raise ValidationError("流程内工具意图只支持已冻结的真实尽调输入")
        from app.gating.identity import Permission, load_current_principal

        principal = await load_current_principal(
            session,
            governance["principal_id"],
            required_authorization_version=governance["authorization_version"],
            required_permissions=(Permission.SUBMIT_INTENT,),
        )
        run.principal_id = principal.principal_id
        run.authority_run_id = run.run_id
        run.execution_config = {
            **run.execution_config,
            "workflow_engine_version": GOVERNED_WORKFLOW_ENGINE_VERSION,
            "workflow_allowed_operations": [
                *run.execution_config["workflow_allowed_operations"],
                "p6.tool@1",
            ],
            "governance_policy_version": governance["policy_version"],
            "governance_requester_authorization_version": principal.authorization_version,
        }
    session.add(
        RunWorkflow(
            run_id=run.run_id, phase=Phase.INIT, version=0, progress_keys=[], resume_requests={}
        )
    )
    core.append_event(
        session,
        run,
        "workflow_created",
        {"engine_version": run.execution_config["workflow_engine_version"]},
    )


async def create_workflow(
    factory: core.Factory,
    body: WorkflowRequest,
    *,
    budget_limits: dict[str, Any],
    execution_config: dict[str, Any],
    trace_id: str | None = None,
) -> Run:
    return await core.create_run(
        factory,
        kind="due_diligence",
        plan=[
            core.PlanStep(
                logical_step_id="workflow/bootstrap",
                operation="workflow.control@1",
                canonical_args={"phase": Phase.INIT.value},
            )
        ],
        budget_limits=budget_limits,
        execution_config=execution_config,
        trace_id=trace_id,
        workflow_request=body.model_dump(mode="json"),
    )


async def load_progress(factory: core.Factory, run_id: uuid.UUID) -> dict[str, Any]:
    async with factory() as session:
        return await read_progress(session, run_id)


async def read_progress(session: AsyncSession, run_id: uuid.UUID) -> dict[str, Any]:
    """供 GET 与引擎读取；调用方可与 run/动作视图共用一致性事务。"""
    wf = await session.get(RunWorkflow, run_id)
    if wf is None:
        raise RunStateConflictError("工作流进度不存在")
    states = list((await session.scalars(select(RunState).where(RunState.run_id == run_id))).all())
    plan = await _plan(session, wf) if wf.active_plan_revision is not None else None
    order = [state.state_id for state in plan.states] if plan else []
    return {
        "schema_version": "workflow-progress-v1",
        "phase": wf.phase,
        "current_state_id": str(wf.current_state_id) if wf.current_state_id else None,
        "cursor": order.index(wf.current_state_id) if wf.current_state_id in order else None,
        "active_plan_revision": wf.active_plan_revision,
        "version": wf.version,
        "block_reason": wf.block_reason,
        "summary": wf.summary,
        "states": [
            {
                "state_id": str(state.state_id),
                "kind": state.kind,
                "status": state.status,
                "inner_phase": state.inner_phase,
                "group_id": str(state.group_id) if state.group_id else None,
                "assessment": state.assessment,
            }
            for state in sorted(states, key=lambda s: str(s.state_id))
        ],
    }


async def _plan(session: AsyncSession, wf: RunWorkflow) -> Plan:
    row = await session.get(RunPlanRevision, (wf.run_id, wf.active_plan_revision))
    if row is None:
        raise RunStateConflictError("当前计划修订不存在")
    plan = Plan.model_validate(row.plan)
    if plan.fingerprint != row.plan_sha256:
        raise RunStateConflictError("持久计划 hash 不一致")
    return plan


async def _new_step(
    session: AsyncSession,
    run: Run,
    logical_id: str,
    args: dict[str, Any],
    *,
    operation: str = "workflow.control@1",
    step_id: uuid.UUID | None = None,
) -> RunStep:
    await session.flush()
    seq = (
        int(
            await session.scalar(
                select(func.coalesce(func.max(RunStep.step_seq), -1)).where(
                    RunStep.run_id == run.run_id
                )
            )
        )
        + 1
    )
    stored, _, digest = prepare_canonical_args(args)
    step = RunStep(
        step_id=step_id or uuid.uuid5(run.run_id, logical_id),
        run_id=run.run_id,
        step_seq=seq,
        logical_step_id=logical_id,
        operation=operation,
        canonical_args=stored,
        canonical_args_sha256=digest,
        canonicalization_version=CANONICALIZATION_VERSION,
        status=StepStatus.PENDING,
        attempt=1,
    )
    session.add(step)
    core.append_event(
        session,
        run,
        "step_created",
        {
            "step_id": str(step.step_id),
            "operation": operation,
            "logical_step_id": logical_id,
            "step_seq": seq,
        },
    )
    return step


async def _control(
    session: AsyncSession, run: Run, wf: RunWorkflow, result: dict[str, Any]
) -> RunStep:
    if wf.phase == Phase.INIT:
        step = await session.scalar(
            select(RunStep).where(
                RunStep.run_id == run.run_id, RunStep.logical_step_id == "workflow/bootstrap"
            )
        )
        if step is None or step.status is not StepStatus.PENDING:
            raise RunStateConflictError("bootstrap 动作不一致")
    else:
        step = await _new_step(
            session,
            run,
            f"workflow/{wf.phase}/{wf.version}",
            {"phase": wf.phase, "version": wf.version},
        )
    step.status = StepStatus.SUCCEEDED
    step.result = result
    step.started_at = step.finished_at = core._now()
    core.append_event(
        session, run, "step_succeeded", {"step_id": str(step.step_id), "local_control": True}
    )
    return step


async def _install_plan(
    session: AsyncSession, run: Run, wf: RunWorkflow, plan: Plan, action_id: uuid.UUID
) -> None:
    allowed = set(run.execution_config["workflow_allowed_operations"])
    goal = Goal.model_validate(run.goal)
    for state in plan.states:
        if await session.get(RunState, (run.run_id, state.state_id)) is None:
            session.add(
                RunState(
                    run_id=run.run_id,
                    state_id=state.state_id,
                    kind=state.kind,
                    status="pending",
                    inner_phase=InnerPhase.SCREEN,
                    completed_groups={},
                )
            )
        for group in state.groups:
            for action in group:
                if action.operation not in allowed:
                    raise ValidationError("计划动作超出冻结能力")
                scope = action.canonical_args.get("doc_scope", {}).get("allowed_doc_ids", [])
                if not set(scope).issubset({str(value) for value in goal.allowed_doc_ids}):
                    raise ValidationError("计划文档范围超出锁定目标")
                existing = await session.get(RunStep, action.action_id)
                if existing is None:
                    await _new_step(
                        session,
                        run,
                        str(action.action_id),
                        action.canonical_args,
                        operation=action.operation,
                        step_id=action.action_id,
                    )
                elif (
                    existing.run_id != run.run_id
                    or existing.operation != action.operation
                    or existing.canonical_args != action.canonical_args
                ):
                    raise RunStateConflictError("计划引用的动作身份/参数冲突")
    revision = (wf.active_plan_revision or 0) + 1
    session.add(
        RunPlanRevision(
            run_id=run.run_id,
            revision=revision,
            parent_revision=wf.active_plan_revision,
            plan=plan.model_dump(mode="json"),
            plan_sha256=plan.fingerprint,
            patch_sha256=hashlib.sha256(
                canonical_json(
                    {"parent": wf.active_plan_revision, "plan": plan.fingerprint}
                ).encode()
            ).hexdigest(),
            replan_action_id=action_id,
        )
    )
    await session.flush()
    wf.active_plan_revision = revision
    core.append_event(
        session, run, "plan_committed", {"revision": revision, "plan_sha256": plan.fingerprint}
    )


async def _consume_replan(session: AsyncSession, run: Run, action: RunStep) -> None:
    core._reject_cancel_and_failure(run)
    state = await core._load_budget_state(session, run)
    ref = core.make_ref(action.step_id, 1, "local-replan")
    amount = {BudgetDimension.REPLANS: Decimal(1)}
    state.reserve(ref, amount)
    state.settle(ref, amount)
    for op in (LedgerOp.RESERVE, LedgerOp.SETTLE):
        await core._write_ledger(
            session,
            run,
            dimension=BudgetDimension.REPLANS,
            op=op,
            amount=Decimal(1),
            ref=ref,
            detail={"provider": "local", "usage_schema_version": "replan-v1"},
        )
    core._refresh_snapshot(session, run, state)
    core.append_event(session, run, "budget_settled", {"ref": ref, "usage": {"replans": "1"}})


async def _stop_if_needed(session: AsyncSession, run: Run, wf: RunWorkflow) -> bool:
    steps = list((await session.scalars(select(RunStep).where(RunStep.run_id == run.run_id))).all())
    active = [step for step in steps if step.status in (StepStatus.RUNNING, StepStatus.UNKNOWN)]
    if run.cancel_requested_at is not None or run.consumption_stopped:
        if run.execution_config.get("workflow_governance"):
            from app.gating.repository import close_unsent_workflow_calls_locked

            await close_unsent_workflow_calls_locked(session, run)
        if active or await core._open_refs(session, run.run_id):
            wf.block_reason = "unconfirmed_calls"
            return True
        run.status = RunStatus.CANCELED if run.cancel_requested_at else RunStatus.FAILED
        run.finished_at = core._now()
        wf.phase = Phase.DONE
        wf.block_reason = (
            "canceled"
            if run.cancel_requested_at
            else (wf.termination_reason or "execution_failure")
        )
        wf.summary = {
            "protocol_fixture_only": run.execution_config.get("workflow_business_mode")
            == "fixture",
            "completed": False,
            "reason": wf.block_reason,
            "budget": run.budget_snapshot,
            "errors": [step.error for step in steps if step.error],
        }
        core.append_event(session, run, "run_" + run.status.value, {"reason": wf.block_reason})
        return True
    return False


async def advance(
    factory: core.Factory, run_id: uuid.UUID, *, owner: core.LeaseOwner, expected_version: int
) -> DispatchGroup | None:
    """提交一个控制迁移，或返回已持久登记的唯一并行组。没有网络 IO。"""
    async with factory() as session:
        run = await core.lock_run(session, run_id, **owner)
        wf = await session.get(RunWorkflow, run_id, with_for_update=True)
        if wf is None or run.kind != "due_diligence" or wf.version != expected_version:
            raise RunStateConflictError("工作流进度版本冲突")
        stage = wf.phase
        if wf.phase == Phase.EXECUTE:
            stage = (await _state(session, wf)).inner_phase
        # 取消只做对账/收敛，不依赖旧引擎业务实现，也不能借取消恢复业务执行。
        if run.cancel_requested_at is not None:
            await _stop_if_needed(session, run, wf)
        elif run.execution_config.get("workflow_engine_version") != (
            GOVERNED_WORKFLOW_ENGINE_VERSION
            if run.execution_config.get("workflow_governance")
            else ENGINE_VERSION
        ):
            wf.resume_phase = wf.phase
            wf.phase, wf.block_reason = Phase.SUSPENDED, "engine_version_unavailable"
        elif wf.phase != Phase.SUSPENDED:
            stopped = await _stop_if_needed(session, run, wf)
            if not stopped:
                dispatch = await _advance_locked(session, run, wf)
                if dispatch is not None:
                    await session.rollback()
                    return dispatch
        wf.version += 1
        core.append_event(
            session,
            run,
            "workflow_progress",
            {
                "phase": wf.phase,
                "version": wf.version,
                "state_id": str(wf.current_state_id) if wf.current_state_id else None,
                "plan_revision": wf.active_plan_revision,
                "block_reason": wf.block_reason,
            },
        )
        await session.flush()
        crash(
            "P4B_progress_flushed_before_commit",
            run_id=str(run_id),
            phase=wf.phase,
            version=wf.version,
            stage=stage,
        )
        await session.commit()
        crash(
            "P4B_progress_committed",
            run_id=str(run_id),
            phase=wf.phase,
            version=wf.version,
            stage=stage,
        )
    return None


async def yield_suspended_lease(
    factory: core.Factory, run_id: uuid.UUID, *, owner: core.LeaseOwner
) -> None:
    """本 owner 等协程收尾后主动交还挂起 run；不缩短在途请求的租约。"""
    async with factory() as session:
        run = await core.lock_run(session, run_id, **owner)
        wf = await session.get(RunWorkflow, run_id)
        if wf is None or wf.phase != Phase.SUSPENDED:
            return
        if run.cancel_requested_at is not None and wf.block_reason == "unconfirmed_calls":
            # 保留自然租约，避免扫描器立即重复领取未决取消、形成无等待的重试循环。
            return
        run.lease_owner, run.lease_expires_at = None, None
        core.append_event(session, run, "lease_released_for_suspend", {"reason": wf.block_reason})
        await session.commit()


async def suspend_unavailable_registry(
    factory: core.Factory, run_id: uuid.UUID, *, owner: core.LeaseOwner
) -> None:
    async with factory() as session:
        run = await core.lock_run(session, run_id, **owner)
        wf = await session.get(RunWorkflow, run_id, with_for_update=True)
        if wf is None:
            raise RunStateConflictError("工作流进度不存在")
        if wf.phase != Phase.SUSPENDED:
            wf.resume_phase = wf.phase
        wf.phase, wf.block_reason = Phase.SUSPENDED, "registry_version_unavailable"
        wf.version += 1
        core.append_event(
            session, run, "workflow_suspended", {"reason": wf.block_reason, "version": wf.version}
        )
        await session.commit()


async def _advance_locked(session: AsyncSession, run: Run, wf: RunWorkflow) -> DispatchGroup | None:
    business = run.execution_config.get("workflow_business_mode") == "diligence-v2"
    goal = Goal.model_validate(run.goal)
    template = TemplateSnapshot.model_validate(run.execution_config["workflow_template"])
    if wf.phase not in (Phase.INIT, Phase.INGEST, Phase.ENTITY, Phase.GOAL) and (
        run.goal_sha256 != goal.fingerprint or run.goal_locked_at is None
    ):
        raise RunStateConflictError("锁定目标/hash 不一致")
    linear = {Phase.INIT: Phase.INGEST, Phase.INGEST: Phase.ENTITY, Phase.ENTITY: Phase.GOAL}
    if wf.phase in linear:
        await _control(session, run, wf, {"protocol_fixture_only": not business, "phase": wf.phase})
        wf.phase = linear[Phase(wf.phase)]
    elif wf.phase == Phase.GOAL:
        run.goal_sha256, run.goal_locked_at = goal.fingerprint, core._now()
        await _control(session, run, wf, {"goal_sha256": goal.fingerprint})
        wf.phase = Phase.PLAN
    elif wf.phase == Phase.PLAN:
        if business:
            from app.diligence import plan as diligence_plan
            from app.diligence import store

            inputs = await store.load_inputs(
                session, run.execution_config["diligence_input_sha256"]
            )
            intents = run.execution_config.get("workflow_governance", {}).get("intents", [])
            plan = diligence_plan.initial_plan(run.run_id, inputs, extra_actions=len(intents))
        else:
            plan = initial_plan(
                run.run_id, goal, template, run.execution_config["workflow_scenario"]
            )
        if run.execution_config.get("workflow_governance"):
            from app.gating.workflow import install_intents

            plan = install_intents(plan, run.execution_config["workflow_governance"]["intents"])
        action = await _control(session, run, wf, {"plan_sha256": plan.fingerprint})
        await _install_plan(session, run, wf, plan, action.step_id)
        wf.current_state_id, wf.phase = plan.states[0].state_id, Phase.CURSOR
    elif wf.phase == Phase.CURSOR:
        plan = await _plan(session, wf)
        spec = next(state for state in plan.states if state.state_id == wf.current_state_id)
        for dependency in spec.depends_on:
            row = await session.get(RunState, (run.run_id, dependency))
            if row is None or row.status not in ("passed", "repaired"):
                raise RunStateConflictError("State 依赖尚未满足")
        if business:
            primary = next(a for g in spec.groups for a in g if a.operation == "p5.local@2")
            if primary.canonical_args["stage"] == "evidence":
                from app.diligence.store import artifact, load_inputs

                bundle = await load_inputs(session, run.execution_config["diligence_input_sha256"])
                draft = (await artifact(session, run.run_id, "screen/0")).payload["draft"]
                ids = {h["hypothesis_id"] for h in draft["hypotheses"]}
                queries = bundle.evidence_revisions[
                    primary.canonical_args["revision"]
                ].retrieval_requests
                if any(str(q.hypothesis_id) not in ids for q in queries):
                    run.consumption_stopped = True
                    wf.termination_reason = "invalid_retrieval_hypothesis"
                    core.append_event(
                        session, run, "diligence_query_rejected", {"reason": wf.termination_reason}
                    )
                    return None
        if business and primary.canonical_args["stage"] == "rank":
            from app.diligence.store import seal_evidence

            await seal_evidence(session, run)
        wf.phase = Phase.EXECUTE
    elif wf.phase == Phase.EXECUTE:
        return await _inner(session, run, wf)
    elif wf.phase == Phase.EVALUATE:
        plan = await _plan(session, wf)
        spec = next(state for state in plan.states if state.state_id == wf.current_state_id)
        row = await _state(session, wf)
        decision = spec.evaluation
        if business:
            results = list((row.merged or {}).values())
            if len(results) != sum(len(group) for group in spec.groups):
                raise RunStateConflictError("尽调 State 已提交结果成员数不符")
            # 工具输出是数据；只有确定性业务动作可提出补证，不能让外部结果改流程。
            local_ids = {
                str(a.action_id)
                for group in spec.groups
                for a in group
                if a.operation == "p5.local@2"
            }
            decision = (
                "repair"
                if any((row.merged or {})[key].get("repair_needed") for key in local_ids)
                else "pass"
            )
        if decision == "approval" and row.approval_grant is None:
            row.status = "awaiting_approval"
            wf.resume_phase, wf.phase, wf.block_reason = (
                Phase.EVALUATE,
                Phase.SUSPENDED,
                "approval_required",
            )
        elif decision == "repair":
            row.status, row.assessment = (
                "repair_needed",
                {"outcome": "repair_needed", "progress_key": spec.progress_key},
            )
            wf.phase = Phase.REPLAN
        else:
            row.status, row.assessment = (
                "passed",
                {"outcome": "pass", "protocol_fixture_only": not business},
            )
            wf.phase = Phase.ADVANCE
    elif wf.phase == Phase.REPLAN:
        row = await _state(session, wf)
        plan = await _plan(session, wf)
        spec = next(state for state in plan.states if state.state_id == row.state_id)
        if spec.progress_key in wf.progress_keys:
            run.consumption_stopped, wf.block_reason = True, "replan_without_progress"
            wf.termination_reason = wf.block_reason
            return None
        if business:
            from app.diligence import plan as diligence_plan
            from app.diligence import store

            inputs = await store.load_inputs(
                session, run.execution_config["diligence_input_sha256"]
            )
            new_plan = diligence_plan.repair_plan(run.run_id, inputs, plan, row.state_id)
        else:
            new_plan = repair_plan(run.run_id, goal, template, plan, row.state_id)
        steps = list(
            (await session.scalars(select(RunStep).where(RunStep.run_id == run.run_id))).all()
        )
        protected = {step.step_id for step in steps if step.status is not StepStatus.PENDING}
        open_refs = await core._open_refs(session, run.run_id)
        protected.update(
            step.step_id
            for step in steps
            if core.pending_model_calls(step)
            or any(ref.startswith(str(step.step_id) + ":") for ref in open_refs)
        )
        # 控制步骤不属于业务计划的动作成员。
        protected &= {action.action_id for s in plan.states for g in s.groups for action in g}
        validate_patch(plan, new_plan, row.state_id, protected)
        action = await _control(session, run, wf, {"plan_sha256": new_plan.fingerprint})
        try:
            await _consume_replan(session, run, action)
        except BudgetError:
            run.consumption_stopped, wf.block_reason = True, "replan_budget_exhausted"
            wf.termination_reason = wf.block_reason
            action.result = {"outcome": "budget_exhausted", "protocol_fixture_only": True}
            return None
        await _install_plan(session, run, wf, new_plan, action.step_id)
        wf.progress_keys = [*wf.progress_keys, spec.progress_key]
        row.status = "repaired"
        row.assessment = {"outcome": "repair_scheduled", "revision": wf.active_plan_revision}
        wf.phase = Phase.ADVANCE
    elif wf.phase == Phase.ADVANCE:
        plan = await _plan(session, wf)
        index = next(
            i for i, state in enumerate(plan.states) if state.state_id == wf.current_state_id
        )
        if index + 1 == len(plan.states):
            wf.phase = Phase.VERIFY
        else:
            wf.current_state_id, wf.phase = plan.states[index + 1].state_id, Phase.CURSOR
    elif wf.phase == Phase.VERIFY:
        plan = await _plan(session, wf)
        for spec in plan.states:
            state = await session.get(RunState, (run.run_id, spec.state_id))
            if (
                state is None
                or state.status not in ("passed", "repaired")
                or state.inner_phase != InnerPhase.DONE
            ):
                raise RunStateConflictError("final_verify 发现未完成 State")
            for group in spec.groups:
                for member in group:
                    step = await session.get(RunStep, member.action_id)
                    if (
                        step is None
                        or step.run_id != run.run_id
                        or step.status is not StepStatus.SUCCEEDED
                    ):
                        raise RunStateConflictError("final_verify 发现未完成动作")
        if await core._open_refs(session, run.run_id):
            raise RunStateConflictError("final_verify 发现未结预留")
        if business:
            from app.diligence.store import artifact

            report = await artifact(session, run.run_id, "report/0")
            verification = await artifact(session, run.run_id, "verified-report")
            if verification.payload["artifact_sha256"] != report.sha256:
                raise RunStateConflictError("final_verify 的报告核验版本不一致")
        await _control(session, run, wf, {"outcome": "pass", "protocol_fixture_only": not business})
        wf.phase = Phase.REPORT
    elif wf.phase == Phase.REPORT:
        if business:
            from app.diligence.store import publish_locked

            wf.summary = await publish_locked(session, run, wf)
            run.finished_at = core._now()
            await _control(session, run, wf, wf.summary)
            core.append_event(session, run, "run_succeeded", {"report": wf.summary})
            return None
        wf.summary = {
            "protocol_fixture_only": True,
            "completed": True,
            "goal_sha256": run.goal_sha256,
            "plan_revision": wf.active_plan_revision,
            "budget": run.budget_snapshot,
            "financial_conclusion": None,
        }
        await _control(session, run, wf, wf.summary)
        wf.phase, run.status, run.finished_at = Phase.DONE, RunStatus.SUCCEEDED, core._now()
        core.append_event(session, run, "run_succeeded", {"report": wf.summary})
    else:
        raise RunStateConflictError(f"不支持的工作流阶段：{wf.phase}")
    return None


async def _state(session: AsyncSession, wf: RunWorkflow) -> RunState:
    row = await session.get(RunState, (wf.run_id, wf.current_state_id), with_for_update=True)
    if row is None:
        raise RunStateConflictError("当前 State 不存在")
    return row


async def _inner(session: AsyncSession, run: Run, wf: RunWorkflow) -> DispatchGroup | None:
    state = await _state(session, wf)
    plan = await _plan(session, wf)
    spec = next(value for value in plan.states if value.state_id == state.state_id)
    if state.inner_phase in (InnerPhase.EXECUTE, InnerPhase.JOIN):
        expected_group = next(
            (
                group
                for index, group in enumerate(spec.groups)
                if uuid.uuid5(state.state_id, f"group/{index}") == state.group_id
            ),
            None,
        )
        expected_manifest = (
            {
                "group_id": str(state.group_id),
                "plan_revision": wf.active_plan_revision,
                "member_ids": [str(action.action_id) for action in expected_group],
            }
            if expected_group
            else None
        )
        if expected_manifest is None or state.group_manifest != expected_manifest:
            raise RunStateConflictError("持久组成员与当前计划的精确集合不一致")
    if state.inner_phase == InnerPhase.SCREEN:
        state.status, state.inner_phase = "running", InnerPhase.PLAN
    elif state.inner_phase == InnerPhase.PLAN:
        state.inner_phase = InnerPhase.ROUTER
    elif state.inner_phase == InnerPhase.ROUTER:
        remaining = [
            (uuid.uuid5(state.state_id, f"group/{index}"), group)
            for index, group in enumerate(spec.groups)
            if str(uuid.uuid5(state.state_id, f"group/{index}")) not in state.completed_groups
        ]
        if not remaining:
            state.inner_phase = InnerPhase.EVALUATE
        else:
            state.group_id, group = remaining[0]
            state.group_manifest = {
                "group_id": str(state.group_id),
                "plan_revision": wf.active_plan_revision,
                "member_ids": [str(action.action_id) for action in group],
            }
            state.inner_phase = InnerPhase.EXECUTE
            core.append_event(session, run, "parallel_group_registered", state.group_manifest)
    elif state.inner_phase == InnerPhase.EXECUTE:
        manifest = state.group_manifest
        if (
            manifest is None
            or manifest["plan_revision"] != wf.active_plan_revision
            or state.group_id is None
        ):
            raise RunStateConflictError("并行组版本/身份不一致")
        members = tuple(uuid.UUID(value) for value in manifest["member_ids"])
        steps = [await session.get(RunStep, member) for member in members]
        if any(step is None or step.run_id != run.run_id for step in steps):
            raise RunStateConflictError("并行成员不属于当前 run")
        if any(step.status in (StepStatus.RUNNING, StepStatus.UNKNOWN) for step in steps if step):
            wf.block_reason = "unconfirmed_calls"
        elif any(step.status in (StepStatus.FAILED, StepStatus.DENIED) for step in steps if step):
            run.consumption_stopped = True
        elif all(step.status is StepStatus.SUCCEEDED for step in steps if step):
            state.inner_phase, wf.block_reason = InnerPhase.JOIN, None
        else:
            if wf.active_plan_revision is None:
                raise RunStateConflictError("缺少活动计划版本")
            return DispatchGroup(
                state.group_id,
                int(wf.active_plan_revision),
                wf.version,
                tuple(step.step_id for step in steps if step and step.status is StepStatus.PENDING),
            )
    elif state.inner_phase == InnerPhase.JOIN:
        if state.group_manifest is None or state.group_id is None:
            raise RunStateConflictError("join 缺少成员登记")
        members = tuple(uuid.UUID(value) for value in state.group_manifest["member_ids"])
        steps = [await session.get(RunStep, member) for member in members]
        if any(
            step is None
            or step.run_id != run.run_id
            or step.status is not StepStatus.SUCCEEDED
            or step.result is None
            for step in steps
        ):
            raise RunStateConflictError("join 尚未齐备")
        joined = merge_results(
            members,
            [(step.step_id, step.result) for step in steps if step and step.result is not None],
        )
        state.completed_groups = {**state.completed_groups, str(state.group_id): joined}
        core.append_event(
            session,
            run,
            "parallel_group_joined",
            {"group_id": str(state.group_id), "members": list(joined)},
        )
        state.group_id, state.group_manifest, state.inner_phase = None, None, InnerPhase.ROUTER
    elif state.inner_phase == InnerPhase.EVALUATE:
        all_results = [
            (uuid.UUID(key), value)
            for group in state.completed_groups.values()
            for key, value in group.items()
        ]
        expected = tuple(action.action_id for group in spec.groups for action in group)
        state.merged = merge_results(expected, all_results)
        state.inner_phase, wf.phase = InnerPhase.DONE, Phase.EVALUATE
    else:
        raise RunStateConflictError("非法内层阶段")
    return None


async def resume(
    factory: core.Factory,
    run_id: uuid.UUID,
    *,
    request_id: uuid.UUID,
    expected_version: int,
    precondition: Callable[[AsyncSession, Run], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        if run is None:
            raise RunStateConflictError("工作流不存在")
        if precondition is not None:
            await precondition(session, run)
        wf = await session.get(RunWorkflow, run_id, with_for_update=True)
        if wf is None:
            raise RunStateConflictError("工作流不存在")
        previous = wf.resume_requests.get(str(request_id))
        if previous is not None:
            if previous["expected_version"] != expected_version:
                raise RunStateConflictError("相同 resume 请求身份对应不同版本")
            return dict(previous)
        now = await core._db_now(session)
        if run.status in core.TERMINAL_RUN or (
            run.lease_expires_at is not None and run.lease_expires_at > now
        ):
            raise RunStateConflictError("终态或有效 lease 不接受 resume")
        if (
            wf.version != expected_version
            or wf.block_reason == "approval_required"
            or run.consumption_stopped
        ):
            raise RunStateConflictError("版本冲突、等待审批或已停止消耗，不能公开 resume")
        if len(wf.resume_requests) >= 100:
            raise RunStateConflictError("resume 请求次数达到上限")
        if wf.phase == Phase.SUSPENDED:
            if wf.resume_phase is None:
                raise RunStateConflictError("挂起缺少恢复阶段")
            wf.phase, wf.resume_phase = wf.resume_phase, None
        wf.block_reason = None
        wf.version += 1
        accepted = {
            "request_id": str(request_id),
            "expected_version": expected_version,
            "accepted_version": wf.version,
        }
        wf.resume_requests = {**wf.resume_requests, str(request_id): accepted}
        core.append_event(session, run, "resume_requested", accepted)
        await session.commit()
        return accepted


async def grant_fixture_approval(
    factory: core.Factory, run_id: uuid.UUID, *, expected_version: int, decision_id: uuid.UUID
) -> None:
    """仅供受信任的假审批源调用；没有公开 HTTP 入口，不能代表 P6 的实际授权。"""
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        wf = await session.get(RunWorkflow, run_id, with_for_update=True)
        if run is None or wf is None or run.status in core.TERMINAL_RUN:
            raise RunStateConflictError("工作流不可审批")
        now = await core._db_now(session)
        if run.lease_expires_at is not None and run.lease_expires_at > now:
            raise RunStateConflictError("有效 lease 期间不改变审批状态")
        if (
            wf.version != expected_version
            or wf.block_reason != "approval_required"
            or run.execution_config.get("workflow_business_mode") != "fixture"
        ):
            raise RunStateConflictError("假审批来源/阶段/版本不匹配")
        state = await _state(session, wf)
        state.approval_grant = {
            "source": "fixture",
            "decision_id": str(decision_id),
            "goal_sha256": run.goal_sha256,
        }
        wf.phase, wf.resume_phase, wf.block_reason = Phase.EVALUATE, None, None
        wf.version += 1
        core.append_event(
            session,
            run,
            "fixture_approval_granted",
            {"state_id": str(state.state_id), "decision_id": str(decision_id)},
        )
        await session.commit()
