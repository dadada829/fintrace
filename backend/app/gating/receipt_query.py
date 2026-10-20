"""回执查询复用 P4 逐次发送协议：独立身份、权限、预留、实际用量与审计。"""

from __future__ import annotations

import hashlib
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import ToolCall
from app.db.models.runs import BudgetDimension, Run, RunStep
from app.errors import ForbiddenError, RunStateConflictError
from app.gating.identity import Permission, load_current_principal
from app.gating.repository import append_audit
from app.mcp.client import McpClientPool, McpError, McpNotSentError
from app.mcp.types import ToolOutput, ToolRegistry
from app.observability.redaction import redact_value
from app.runs import repository as core
from app.runs.canonical import canonical_json

MAX_RECEIPT_QUERIES = 5


def verified_output(
    payload: dict[str, Any], *, tool: str, fingerprint: str, call_id: uuid.UUID
) -> ToolOutput:
    output = ToolOutput.model_validate(payload)
    if (
        not output.ok
        or output.tool != tool
        or output.request_fingerprint != fingerprint
        or output.receipt.get("call_id") != str(call_id)
        or output.receipt.get("request_fingerprint") != fingerprint
    ):
        raise McpError("工具响应成功标志/工具名/动作指纹/回执身份与请求不一致")
    return output


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


async def query_receipt(
    factory: core.Factory,
    *,
    registry: ToolRegistry,
    client: McpClientPool,
    chain_id: str,
    run: Run,
    step: RunStep,
    call: ToolCall,
    owner: core.LeaseOwner,
) -> dict[str, Any]:
    key = f"p6-receipt:{call.call_id}"
    if not (call.receipt or {}).get("ref"):
        raise RunStateConflictError("缺少原预留引用，不发送回执查询")
    async with factory() as session:
        current = await session.get(RunStep, step.step_id)
        if current is None:
            raise RunStateConflictError("来源步骤不存在")
        section = core._model_receipts(current)["metered_retrieval"]["calls"]
        previous = section.get(key, {})
        attempts = previous.get("attempts", [])
        if core.pending_model_calls(current):
            raise RunStateConflictError("已有未确认回执查询，保留预留并转人工，不盲重发")
    args = {"request_fingerprint": call.action_fingerprint, "call_id": str(call.call_id)}
    profile = digest(
        {
            "protocol": "p6-receipt-v1",
            "policy": registry.policy_version,
            "schema": registry.get("get_tool_receipt").schema_sha256,
        }
    )
    if previous and (
        previous["request_hash"] != digest(args) or previous["profile_hash"] != profile
    ):
        raise RunStateConflictError("回执查询能力或请求已变化")
    if attempts and attempts[-1]["state"] == "settled":
        cached = ToolOutput.model_validate(attempts[-1]["response"])
        if cached.result.get("found") is True:
            return cached.result  # 父结算失败后可回放已计费的有效响应，无需再查。
    index = len(attempts)
    if index >= MAX_RECEIPT_QUERIES:
        raise RunStateConflictError("回执查询次数达到上限")
    query_id = uuid.uuid5(call.call_id, f"receipt/{index}")
    fingerprint = digest({"tool": "get_tool_receipt", "args": args, "query_id": str(query_id)})

    async def guard(session: AsyncSession, locked: Run) -> None:
        version = locked.execution_config.get("governance_requester_authorization_version")
        if locked.principal_id != call.principal_id or type(version) is not int:
            raise ForbiddenError("回执查询缺少冻结主体/授权版本")
        await load_current_principal(
            session,
            call.principal_id,
            required_authorization_version=version,
            required_permissions=(Permission.SUBMIT_INTENT,),
        )

    def audit(stage: str) -> core.AuditHook:
        async def append(session: AsyncSession, locked: Run, locked_step: RunStep) -> None:
            row = await session.get(ToolCall, call.call_id, with_for_update=True)
            if row is None or row.run_id != locked.run_id or row.step_id != locked_step.step_id:
                raise RunStateConflictError("回执查询归属不一致")
            if stage == "started":
                row.reconcile_attempts += 1
            await append_audit(
                session,
                chain_id=chain_id,
                event_type=f"governance.receipt_query_{stage}",
                principal_id=row.principal_id,
                run_id=locked.run_id,
                call_id=row.call_id,
                payload={"request_key": key, "attempt_index": index, "query_id": str(query_id)},
            )

        return append

    attempt = await core.begin_model_call(
        factory,
        run.run_id,
        step.step_id,
        **owner,
        request_key=key,
        request_hash=digest(args),
        profile_hash=profile,
        attempt_index=index,
        reservations={BudgetDimension.TOKENS: Decimal(0), BudgetDimension.TOOL_CALLS: Decimal(1)},
        detail={"stage": "p6_receipt_query", "original_call_id": str(call.call_id)},
        guard=guard,
        finalizer=audit("started"),
    )
    if attempt.get("existing"):
        raise RunStateConflictError("已有查询发送意图，不重复发送")
    try:
        response = await client.call_tool(
            "get_tool_receipt", args, request_fingerprint=fingerprint, call_id=str(query_id)
        )
        if response.is_error:
            raise McpError("回执查询返回错误，实际用量未知")
        output = verified_output(
            response.structured, tool="get_tool_receipt", fingerprint=fingerprint, call_id=query_id
        )
        # 缓存同样属于持久记录；回放使用同一份脱敏响应，不能在结算后旁路保存凭据。
        output = ToolOutput.model_validate(redact_value(output.model_dump(mode="json")))
        await core.finish_model_call(
            factory,
            run.run_id,
            step.step_id,
            **owner,
            request_key=key,
            attempt_index=index,
            usage={
                BudgetDimension.TOKENS: Decimal(output.usage.tokens),
                BudgetDimension.TOOL_CALLS: Decimal(output.usage.tool_calls),
            },
            response=output.model_dump(mode="json"),
            detail={"stage": "p6_receipt_query"},
            finalizer=audit("settled"),
        )
        return output.result
    except BaseException as exc:
        # 超时/取消也保留查询自己的未知费用，不能因它是只读操作就释放预留。
        await core.interrupt_model_call(
            factory,
            run.run_id,
            step.step_id,
            **owner,
            request_key=key,
            attempt_index=index,
            reason=f"回执查询未完成：{type(exc).__name__}",
            confirmed_not_sent=isinstance(exc, McpNotSentError),
            finalizer=audit("interrupted"),
        )
        raise
