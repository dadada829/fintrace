"""P4-A 最小 API（ADR-0034 D1，OQ4 已拍板保留）。

- `POST /runs`：提交计划创建 run（同事务写 run+步骤+事件），唤醒 worker；
- `GET /runs/{id}`：run 视图 + 步骤列表；
- `POST /runs/{id}/cancel`：持久取消意图，由 worker 对账并收敛；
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
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from app.api.envelope import make_router
from app.api.schemas.runs import CreateRunRequest, ResumeRunRequest, RunView
from app.db.models.runs import QUESTION_RUN_KIND, BudgetDimension, Run, RunEvent, RunStep
from app.errors import (
    DatabaseUnavailableError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from app.observability.context import get_trace_id
from app.observability.sse import SSE_MEDIA_TYPE, format_comment, format_sse
from app.runs import repository
from app.runs.actions import registry_version
from app.runs.retrieval import RetrievalAction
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


def _context_audit_config(runtime: RunsRuntime) -> dict[str, Any]:
    return {
        "enabled": runtime.config.context_audit_enabled,
        "policy_version": runtime.config.context_audit_policy_version,
    }


@router.post("/runs", status_code=202, summary="提交计划创建编排 run")
async def create_run(request: Request, body: CreateRunRequest) -> RunView:
    from app.gating.run_guards import protect_legacy_create

    creator = await protect_legacy_create(request, body)
    runtime = _runtime(request)
    if body.kind == "due_diligence":
        if not runtime.config.workflow_enabled:
            raise ValidationError("P4-B 当前未启用")
        if body.workflow is None and body.diligence is None:
            raise ValidationError("尽调请求缺少 workflow")
        from app.workflow.repository import create_workflow

        execution_config = {
            "action_registry_version": registry_version(runtime.registry),
            "lease_ttl_s": runtime.config.lease_ttl_s,
            "heartbeat_interval_s": runtime.config.heartbeat_interval_s,
            "max_attempts": runtime.config.max_attempts,
            "suspect_after_missed_heartbeats": runtime.config.suspect_after_missed_heartbeats,
            "p7_context_audit": _context_audit_config(runtime),
        }
        # 只有显式给了模型预算的任务才进入真实成文路径；零预算历史演示保持规则报告，
        # 两者在任务/报告元数据中可辨认。
        from app.diligence.report_writing import writer_settings
        from app.runs.budget import parse_limits

        manager = getattr(request.app.state, "config", None)
        limits = parse_limits(body.budget_limits)
        if (
            manager is not None
            and limits[BudgetDimension.TOKENS] > 0
            and limits[BudgetDimension.TOOL_CALLS] > 0
        ):
            settings = writer_settings(manager)
            if settings is not None:
                execution_config["p7_report_writer"] = settings.model_dump(mode="json")
        if body.diligence is not None:
            if not runtime.config.diligence_enabled:
                raise ValidationError("P5 尽调能力当前未启用")
            from app.db.models.diligence import DiligenceInput
            from app.diligence.creation import create_diligence
            from app.diligence.store import load_inputs
            from app.diligence.upload_input import (
                UPLOAD_INPUT,
                UploadedDocumentRequest,
                annual_analysis_periods,
                authorize_document,
                reviewed_source,
            )

            async with runtime.factory() as session:
                prepared = await load_inputs(session, body.diligence.input_sha256)

            async def verify_uploaded_input(session: AsyncSession) -> None:
                row = await session.get(
                    DiligenceInput, prepared.sha256, with_for_update={"read": True}
                )
                if row is None or row.prepared_by != UPLOAD_INPUT:
                    return
                if (
                    creator is None
                    or manager is None
                    or not manager.file.p7.upload_input_policy_file
                ):
                    raise ForbiddenError("当前部署未开放上传材料尽调")
                scope = prepared.target.snapshot.analysis
                (document,) = scope.documents
                await authorize_document(session, request, creator, document.doc_id)
                reviewed = await reviewed_source(
                    session,
                    request,
                    UploadedDocumentRequest(
                        doc_id=document.doc_id,
                        source_sha256=document.file_sha256,
                        source_version=document.version,
                    ),
                )
                if scope.entity_id != reviewed.entity_id or set(scope.periods) != set(
                    annual_analysis_periods(reviewed.fiscal_year)
                ):
                    raise ValidationError("冻结分析主体或期间与原件审核不符，请重新登记")
                writer = execution_config.get("p7_report_writer")
                if writer is None:
                    raise ValidationError("上传年报的尽调需要成文配置、模型用量及调用额度")
                required_tokens = writer["profile"]["tokens_per_input"]
                if limits[BudgetDimension.TOKENS] < required_tokens:
                    raise ValidationError(
                        f"模型用量上限至少需要 {required_tokens} tokens，才能预留本次成文调用"
                    )

            if (
                prepared.attribution is not None
                and not runtime.config.diligence_attribution_enabled
            ):
                raise ValidationError("该输入包需要尚未启用的在线归因出口")
            if prepared.retrieval_manifest_sha256 is not None:
                retrieval = runtime.registry.get("p3.retrieve@1")
                if (
                    not isinstance(retrieval, RetrievalAction)
                    or retrieval.manifest.fingerprint != prepared.retrieval_manifest_sha256
                ):
                    raise ValidationError("检索运行时与冻结输入不一致")
                for revision in prepared.evidence_revisions:
                    for query in revision.retrieval_requests:
                        retrieval.validate_args(query.request().model_dump(mode="json"))
                execution_config.update(retrieval.frozen_config())

            run = await create_diligence(
                runtime.factory,
                input_sha256=body.diligence.input_sha256,
                request_id=body.diligence.create_request_id,
                namespace=runtime.config.diligence_namespace,
                budget_limits=body.budget_limits,
                execution_config=execution_config,
                trace_id=get_trace_id(),
                creator=creator,
                input_precondition=verify_uploaded_input,
            )
        else:
            if body.workflow is None:
                raise ValidationError("缺少工作流请求")
            run = await create_workflow(
                runtime.factory,
                body.workflow,
                budget_limits=body.budget_limits,
                execution_config=execution_config,
                trace_id=get_trace_id(),
            )
        runtime.wake_worker(run.run_id)
        return await _run_view(runtime, run.run_id)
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
        if item.operation.startswith("p5."):
            raise ValidationError("P5 业务动作只能由服务端尽调计划生成")
        action = runtime.registry.get(item.operation)
        if isinstance(action, RetrievalAction):
            action.validate_args(item.canonical_args)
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
        "suspect_after_missed_heartbeats": runtime.config.suspect_after_missed_heartbeats,
        "p7_context_audit": _context_audit_config(runtime),
    }
    for item in body.plan:
        action = runtime.registry.get(item.operation)
        if isinstance(action, RetrievalAction):
            execution_config.update(action.frozen_config())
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


@router.get("/runs/{run_id}/report", summary="读取同一版本的最终报告与渲染")
async def diligence_report(request: Request, run_id: uuid.UUID) -> dict[str, Any]:
    from app.diligence.store import published_report
    from app.gating.report_api import protect_legacy_report

    await protect_legacy_report(request, run_id)
    async with _runtime(request).factory() as session:
        return await published_report(session, run_id)


@router.get("/runs/{run_id}/findings", summary="读取已发布报告的稳定风险次序")
async def diligence_findings(
    request: Request,
    run_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    result = await diligence_report(request, run_id)
    findings = result["report"]["findings"]
    return {
        "sha256": result["sha256"],
        "total": len(findings),
        "offset": offset,
        "items": findings[offset : offset + limit],
    }


@router.get("/runs/{run_id}/citations/{citation_id}", summary="读取当前报告内的完整来源定位")
async def diligence_citation(
    request: Request, run_id: uuid.UUID, citation_id: uuid.UUID
) -> dict[str, Any]:
    result = await diligence_report(request, run_id)
    citation = next(
        (c for c in result["report"]["citations"] if c["citation_id"] == str(citation_id)), None
    )
    if citation is None:
        raise NotFoundError("引用不属于该 run 的已发布报告")
    return {"sha256": result["sha256"], "citation": citation}


@router.post("/runs/{run_id}/resume", status_code=202, summary="登记工作流恢复意图")
async def resume_run(request: Request, run_id: uuid.UUID, body: ResumeRunRequest) -> dict[str, Any]:
    from app.gating.run_guards import protect_legacy_run_operate

    guard = await protect_legacy_run_operate(request, run_id)
    runtime = _runtime(request)
    if not runtime.config.workflow_enabled:
        raise ValidationError("P4-B 当前未启用")
    from app.workflow.repository import resume

    result = await resume(
        runtime.factory,
        run_id,
        request_id=body.request_id,
        expected_version=body.expected_version,
        precondition=guard,
    )
    runtime.wake_worker(run_id)
    return result


@router.post("/runs/{run_id}/cancel", status_code=202, summary="登记编排取消意图")
async def cancel_run(request: Request, run_id: uuid.UUID) -> RunView:
    from app.gating.run_guards import protect_legacy_run_operate

    guard = await protect_legacy_run_operate(request, run_id)
    runtime = _runtime(request)
    await _legacy_resource(runtime, run_id)
    await repository.request_cancel(runtime.factory, run_id, precondition=guard)
    runtime.wake_worker(run_id)
    return await _run_view(runtime, run_id)


@router.get("/runs/{run_id}", summary="查询 run 状态与步骤")
async def get_run(request: Request, run_id: uuid.UUID) -> RunView:
    from app.gating.run_guards import protect_legacy_run_view

    await protect_legacy_run_view(request, run_id)
    runtime = _runtime(request)
    await _legacy_resource(runtime, run_id)
    return await _run_view(runtime, run_id)


@router.get("/runs/{run_id}/events", summary="编排事件 SSE 与断线重放")
async def run_events(
    request: Request,
    run_id: uuid.UUID,
    last_event_id: str | None = Header(default=None),
    after: int = Query(default=0, ge=0),
) -> StreamingResponse:
    from app.gating.run_guards import protect_legacy_run_view

    await protect_legacy_run_view(request, run_id)
    runtime = _runtime(request)
    run = await _legacy_resource(runtime, run_id)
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
            # P7 开启时逐批重验；关闭时是空操作，保持 P4 旧行为。
            try:
                await protect_legacy_run_view(request, run_id)
            except (UnauthorizedError, ForbiddenError, NotFoundError):
                return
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


async def _legacy_resource(runtime: RunsRuntime, run_id: uuid.UUID) -> Run:
    run = await repository.get_run(runtime.factory, run_id)
    if run.kind == QUESTION_RUN_KIND:
        raise NotFoundError("任务不存在")
    return run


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
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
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
        if run.kind == "due_diligence":
            from app.workflow.repository import read_progress

            info["workflow"] = await read_progress(session, run_id)
            info.update(
                goal=run.goal,
                goal_sha256=run.goal_sha256,
                goal_locked_at=run.goal_locked_at.isoformat() if run.goal_locked_at else None,
            )
        elif run.kind == "governed_tools":
            from app.db.models.workflow import RunWorkflow

            workflow = await session.get(RunWorkflow, run_id)
            info["workflow"] = (
                {
                    "phase": workflow.phase,
                    "block_reason": workflow.block_reason,
                    "version": workflow.version,
                }
                if workflow is not None
                else None
            )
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
