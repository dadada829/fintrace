"""单 owner 内的固定流程路由与有限 TaskGroup；进度始终重新从 PG 读取。"""

from __future__ import annotations

import asyncio
import uuid
from typing import Protocol

from app.db.models.runs import RunStep, StepStatus
from app.runs import repository as core
from app.runs.crash_hook import crash
from app.workflow import repository
from app.workflow.domain import Phase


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


class MemberFailedError(RuntimeError):
    """组内已确认失败；TaskGroup 取消其余协程并等待收尾。"""


class WorkflowEngine:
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
        while not lease_uncertain.is_set() and not stopping.is_set():
            run = await core.get_run(self.factory, run_id)
            if run.status in core.TERMINAL_RUN:
                return
            progress = await repository.load_progress(self.factory, run_id)
            if progress["phase"] == Phase.DONE or (
                progress["phase"] == Phase.SUSPENDED and run.cancel_requested_at is None
            ):
                return
            dispatch = await repository.advance(
                self.factory, run_id, owner=owner, expected_version=progress["version"]
            )
            if dispatch is None:
                latest = await repository.load_progress(self.factory, run_id)
                if latest["block_reason"] == "unconfirmed_calls":
                    return
                continue
            crash("P4B_group_before_dispatch", run_id=str(run_id), group_id=str(dispatch.group_id))

            async def execute_member(step_id: uuid.UUID, group_id: uuid.UUID) -> None:
                steps = await core.list_steps(self.factory, run_id)
                step = next(value for value in steps if value.step_id == step_id)
                if step.status is StepStatus.SUCCEEDED:
                    return
                if step.status is not StepStatus.PENDING:
                    raise MemberFailedError("成员尚未完成恢复")
                try:
                    await self.executor.execute(
                        run_id,
                        owner["fencing_token"],
                        step,
                        max_attempts=max_attempts,
                        lease_uncertain=lease_uncertain,
                    )
                except (core.InvalidTransitionError, core.StepRejectedError) as exc:
                    raise MemberFailedError(str(exc)) from exc
                updated = next(
                    value
                    for value in await core.list_steps(self.factory, run_id)
                    if value.step_id == step_id
                )
                if updated.status in (StepStatus.FAILED, StepStatus.DENIED, StepStatus.UNKNOWN):
                    raise MemberFailedError("成员失败或待对账，停止本组其余协程")
                crash(
                    "P4B_member_completed",
                    run_id=str(run_id),
                    group_id=str(group_id),
                    step_id=str(step_id),
                )

            try:
                async with asyncio.TaskGroup() as group:
                    for step_id in dispatch.members:
                        group.create_task(execute_member(step_id, dispatch.group_id))
            except* MemberFailedError:
                pass  # 下轮在父锁内按持久状态生成摘要或保持 unknown。
