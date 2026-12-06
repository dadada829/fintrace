"""Trusted prepared-input reference -> atomic idempotent run creation."""

import hashlib
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from pydantic import ValidationError as ContractValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.diligence import DiligenceCreateRequest
from app.db.models.runs import Run
from app.diligence import store
from app.diligence.plan import business_goal
from app.errors import RunStateConflictError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.runs import repository as core
from app.runs.budget import parse_limits
from app.runs.canonical import canonical_args_sha256
from app.workflow.domain import Phase, WorkflowRequest


async def existing_request(
    session: AsyncSession, namespace: str, request_id: UUID, sha: str
) -> Run | None:
    # Collision only serializes unrelated requests; uniqueness remains the exact compound key.
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": namespace + ":" + str(request_id)},
    )
    row = await session.get(DiligenceCreateRequest, (namespace, request_id))
    if row is None:
        return None
    if row.request_sha256 != sha:
        raise RunStateConflictError("创建请求身份已绑定不同输入或预算")
    run = await session.get(Run, row.run_id)
    if run is None:
        raise RunStateConflictError("创建去重记录缺少原任务")
    return run


async def create_diligence(
    factory: core.Factory,
    *,
    input_sha256: str,
    request_id: UUID,
    namespace: str,
    budget_limits: dict[str, Any],
    execution_config: dict[str, Any],
    trace_id: str | None = None,
    creator: Principal | None = None,
    input_precondition: Callable[[AsyncSession], Awaitable[None]] | None = None,
) -> Run:
    if creator is not None:
        # 创建幂等键按认证主体隔离；匿名旧入口保留原命名空间。
        namespace = (
            "p7-"
            + hashlib.sha256((namespace + "\0" + creator.principal_id).encode("utf-8")).hexdigest()
        )
    if creator is not None:
        execution_config = {**execution_config, "run_creator_id": creator.principal_id}
    async with factory() as session:
        inputs = await store.load_inputs(session, input_sha256)
    if (
        inputs.retrieval_manifest_sha256 is not None
        and execution_config.get("retrieval_manifest_sha256") != inputs.retrieval_manifest_sha256
    ):
        raise ValidationError("创建时没有装配冻结的检索运行时")
    if inputs.attribution is not None and not inputs.attribution.profile.verified:
        raise ValidationError("创建时归因供应商能力仍未验证")
    try:
        body = WorkflowRequest(goal=business_goal(inputs), diligence_input_sha256=inputs.sha256)
    except ContractValidationError as exc:
        raise ValidationError("尽调分析范围不符合工作流约束，请缩小文档或期间范围") from exc
    digest = canonical_args_sha256(
        {
            "input_sha256": input_sha256,
            "budget_limits": {d.value: str(a) for d, a in parse_limits(budget_limits).items()},
            **(
                {"workflow_governance": execution_config["workflow_governance"]}
                if execution_config.get("workflow_governance") is not None
                else {}
            ),
        }
    )

    async def authorized_existing(session: AsyncSession) -> Run | None:
        if creator is not None:
            await load_current_principal(
                session,
                creator.principal_id,
                required_authorization_version=creator.authorization_version,
                required_permissions=(Permission.CREATE_RUN,),
            )
        return await existing_request(session, namespace, request_id, digest)

    async def authorized_create(session: AsyncSession) -> None:
        if creator is None:
            return
        from app.diligence import input_access

        await input_access.authorize_create_in_transaction(
            session,
            principal=creator,
            input_sha256=input_sha256,
            budget_limits=budget_limits,
            expected_inputs=inputs,
        )
        if input_precondition is not None:
            await input_precondition(session)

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
        create_request=(namespace, request_id, digest),
        existing_request=authorized_existing if creator is not None else None,
        precondition=authorized_create,
    )
