"""P4-A 最小 API（ADR-0034 D1，OQ4 已拍板保留）。

- `POST /runs`：提交计划创建 run（同事务写 run+步骤+事件），唤醒 worker；
- `GET /runs/{id}`：run 视图 + 步骤列表；
- `GET /runs/{id}/events`：持久 SSE 与断线重放（复用 `app/observability/sse.py`，
  游标校验/Last-Event-ID/心跳/终态收敛与 P1 ingest-events 同构）。

`POST /runs/{id}/resume` 留 P4-B（ADR-0034 D1），不得绕过未过期 lease 或复活终态 run。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from fastapi import Header, Query, Request
from sqlalchemy import select
from starlette.responses import StreamingResponse

from app.api.envelope import make_router
from app.api.schemas.runs import CreateRunRequest, RunView
from app.db.models.runs import Run, RunEvent, RunStep
from app.errors import DatabaseUnavailableError, NotFoundError, ValidationError
from app.observability.context import get_trace_id
from app.observability.sse import SSE_MEDIA_TYPE, format_comment, format_sse
from app.runs import repository
from app.runs.actions import registry_version
from app.runs.runtime import RunsRuntime

router = make_router(tags=["runs"])

_SSE_BATCH = 256


def _runtime(request: Request) -> RunsRuntime:
    runtime = getattr(request.app.state, "runs", None)
    if not isinstance(runtime, RunsRuntime):
        raise DatabaseUnavailableError(
            "编排运行时尚未就绪（应用未初始化 runs 运行时）",
            details={"hint": "检查 FINTRACE_DATABASE_URL 与 /readyz 的 database 检查"},
        )
    return runtime


@router.post("/runs", status_code=202, summary="提交计划创建编排 run")
async def create_run(request: Request, body: CreateRunRequest) -> RunView:
    runtime = _runtime(request)
    plan = [
        repository.PlanStep(
            logical_step_id=item.logical_step_id,
            operation=item.operation,
            canonical_args=item.canonical_args,
        )
        for item in body.plan
    ]
    # ADR D2 创建事务要求"先验证非空、有限计划及预算/动作版本"：未注册的 operation
    # 必须在创建时 422 拒绝，而不是物化出一个 pending run、执行期再判 denied → run failed
    # （把可预防的输入错误变成一次真实的失败运行，污染失败率与"非法迁移 0 例"门禁）。
    for item in body.plan:
        runtime.registry.get(item.operation)
    # 故障注入只在显式开启时接受（生产默认关闭）。注入走进程内侧信道，不落库、
    # 不进 canonical_args（不参与 hash 与动作身份，也不进 digest）。
    if body.inject is not None and not runtime.config.allow_test_inject:
        raise ValidationError(
            "当前部署未开启故障注入（runs.allow_test_inject=false）",
            details={"hint": "注入仅供测试装置与崩溃矩阵驱动使用"},
        )
    # 创建时冻结：动作注册表版本 + 生效的 lease/重试参数（恢复用原版本，D2/D3）
    execution_config = {
        "action_registry_version": registry_version(runtime.registry),
        "lease_ttl_s": runtime.config.lease_ttl_s,
        "heartbeat_interval_s": runtime.config.heartbeat_interval_s,
        "max_attempts": runtime.config.max_attempts,
    }
    run = await repository.create_run(
        runtime.factory,
        kind=body.kind,
        plan=plan,
        budget_limits=body.budget_limits,
        execution_config=execution_config,
        trace_id=get_trace_id(),
    )
    # 注入登记必须在唤醒 worker **之前**：worker 被唤醒后才登记会竞态（步骤已执行）。
    # 侧信道不落库，run 终态后由 worker/运行时清理（InjectionRegistry.forget）。
    if body.inject:
        runtime.register_injection(run.run_id, body.inject)
    runtime.wake_worker(run.run_id)
    return await _run_view(runtime, run.run_id)


@router.get("/runs/{run_id}", summary="查询 run 状态与步骤")
async def get_run(request: Request, run_id: uuid.UUID) -> RunView:
    runtime = _runtime(request)
    await repository.get_run(runtime.factory, run_id)  # 不存在 → RUN_4001
    return await _run_view(runtime, run_id)


@router.get("/runs/{run_id}/events", summary="编排事件 SSE 与断线重放")
async def run_events(
    request: Request,
    run_id: uuid.UUID,
    last_event_id: str | None = Header(default=None),
    after: int = Query(default=0, ge=0),
) -> StreamingResponse:
    runtime = _runtime(request)
    run = await repository.get_run(runtime.factory, run_id)
    cursor = after
    if last_event_id is not None:  # Last-Event-ID 优先于 ?after
        try:
            cursor = int(last_event_id)
        except ValueError as exc:
            raise ValidationError("Last-Event-ID 必须是非负事件序号") from exc
    if cursor < 0 or cursor > run.event_seq:
        raise ValidationError("事件序号超出当前 run 范围")

    async def stream() -> AsyncIterator[str]:
        current = cursor
        heartbeat_at = time.monotonic()
        while not await request.is_disconnected():
            events, state = await _event_batch(runtime, run_id, current)
            for event in events:
                yield format_sse(
                    event.type,
                    event.payload,
                    event_id=str(event.event_id),
                    include_context=False,
                )
                current = event.event_id
            if state.status in repository.TERMINAL_RUN and current >= state.event_seq:
                return  # 终态收敛：追平才收流
            # SSE 心跳/轮询用 runs.sse_* 参数，不复用 lease 心跳间隔（后者改值须重跑
            # lease/崩溃门，不应顺带改变 SSE 节奏；与 P1 ingest 的 sse_poll_s 同构）。
            if time.monotonic() - heartbeat_at >= runtime.config.sse_heartbeat_s:
                yield format_comment("heartbeat")
                heartbeat_at = time.monotonic()
            if not events:
                await asyncio.sleep(runtime.config.sse_poll_s)

    return StreamingResponse(
        stream(),
        media_type=SSE_MEDIA_TYPE,
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _event_batch(
    runtime: RunsRuntime, run_id: uuid.UUID, current: int
) -> tuple[list[RunEvent], Run]:
    from anyio import CancelScope

    # 同 P1：读事务用 shield 保护，避免 ASGI disconnect 反复取消 anyio scope 时
    # 连接不归还；流本身仍可取消。
    with CancelScope(shield=True):
        async with runtime.factory() as session:
            events = list(
                (
                    await session.scalars(
                        select(RunEvent)
                        .where(RunEvent.run_id == run_id, RunEvent.event_id > current)
                        .order_by(RunEvent.event_id)
                        .limit(_SSE_BATCH)
                    )
                ).all()
            )
            run = await session.get(Run, run_id)
    if run is None:  # pragma: no cover - 读取间隙被删（P4-A 无删除入口）
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    return events, run


async def _run_view(runtime: RunsRuntime, run_id: uuid.UUID) -> RunView:
    async with runtime.factory() as session:
        run = await session.get(Run, run_id)
        if run is None:
            raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
        steps = list(
            (
                await session.scalars(
                    select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_seq)
                )
            ).all()
        )
        info: dict[str, Any] = repository.run_info(run)
        return RunView(
            **info,
            steps=[
                {
                    "step_id": step.step_id,
                    "step_seq": step.step_seq,
                    "logical_step_id": step.logical_step_id,
                    "operation": step.operation,
                    "status": step.status.value,
                    "attempt": step.attempt,
                    "error": step.error,
                }
                for step in steps
            ],
        )
