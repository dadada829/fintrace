"""`governed_tools` 专用单工具组 run 的有限推进器。

它使用原生 `RunWorkflow.phase` 表达等待：审批/对账期间 phase=suspended，
普通 scanner 不领取；批准后由 API/扫描器唤醒，worker 重新取得 lease。
不进入 P5 八 State 的线性分支，也不复制 P4 的步骤/预算状态机。
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Protocol

from sqlalchemy import select

from app.db.models.runs import RunStep
from app.db.models.workflow import RunWorkflow
from app.gating import constants as c
from app.gating.repository import close_unsent_workflow_calls_locked
from app.runs import repository as core


class StepExecutor(Protocol):
    async def execute(
        self,
        run_id: uuid.UUID,
        fencing_token: int,
        step: RunStep,
        *,
        max_attempts: int,
        lease_uncertain: asyncio.Event,
    ) -> None: ...


class GovernedRunEngine:
    def __init__(self, factory: core.Factory, executor: StepExecutor) -> None:
        self.factory, self.executor = factory, executor

    async def run(
        self,
        run_id: uuid.UUID,
        *,
        owner: core.LeaseOwner,
        max_attempts: int,
        lease_uncertain: asyncio.Event,
        stopping: asyncio.Event,
    ) -> None:
        while not stopping.is_set() and not lease_uncertain.is_set():
            run = await core.get_run(self.factory, run_id)
            if run.status in core.TERMINAL_RUN:
                return
            async with self.factory() as session:
                workflow = await session.get(RunWorkflow, run_id)
                if workflow is None:
                    return
                phase = workflow.phase
            if phase == c.PHASE_DONE:
                return
            if run.cancel_requested_at is not None:
                async with self.factory() as session:
                    run = await core.lock_run(session, run_id, **owner)
                    workflow = await session.get(RunWorkflow, run_id, with_for_update=True)
                    if workflow is None:
                        return
                    await close_unsent_workflow_calls_locked(session, run)
                    await session.flush()
                    active = await session.scalar(
                        select(RunStep.step_id)
                        .where(
                            RunStep.run_id == run_id,
                            RunStep.status.in_((core.StepStatus.RUNNING, core.StepStatus.UNKNOWN)),
                        )
                        .limit(1)
                    )
                    if active is not None or await core._open_refs(session, run_id):
                        workflow.block_reason = "unconfirmed_calls"
                    else:
                        run.status, run.finished_at = core.RunStatus.CANCELED, core._now()
                        workflow.phase, workflow.block_reason = c.PHASE_DONE, "canceled"
                        core.append_event(session, run, "run_canceled", {})
                    await session.commit()
                return
            if phase == c.PHASE_SUSPENDED:
                return
            try:
                step = await core.get_next_step(
                    self.factory,
                    run_id,
                    worker_instance=owner["worker_instance"],
                    fencing_token=owner["fencing_token"],
                )
            except core.LeaseLostError:
                return
            if step is None:
                # 没有可领取步骤但 workflow 仍未 done：保留当前状态，避免伪造成功。
                return
            try:
                await self.executor.execute(
                    run_id,
                    owner["fencing_token"],
                    step,
                    max_attempts=max_attempts,
                    lease_uncertain=lease_uncertain,
                )
            except (core.InvalidTransitionError, core.StepRejectedError):
                return
            # 单工具组最多一个业务步骤；下一轮只用于观察挂起/终态。


__all__ = ["GovernedRunEngine"]
