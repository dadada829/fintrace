"""P6 治理运行时：工具注册表、MCP 客户端、Gateway、到期扫描与唤醒。

API 进程与独立 worker 进程各自构造本运行时；权限政策始终从 PG 读取，
不把“启动配置里的缓存”当作即时撤权依据。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config.models import GovernanceSection, RunsSection
from app.db.models.runs import Run
from app.gating.approvals import (
    decide_approval,
    expire_due,
    record_reconciliation,
    renew_approval,
)
from app.gating.gateway import Gateway, GovernedToolAction
from app.gating.identity import Principal, load_principal_by_token
from app.gating.repository import (
    GovernedRequestResult,
    ensure_chain,
    list_approvals,
    list_tool_calls,
)
from app.gating.verification import verify_audit_chain
from app.mcp.client import McpClientPool
from app.mcp.types import build_default_registry
from app.observability.logging import get_logger
from app.runs.actions import ActionRegistry, registry_version
from app.runs.repository import LeaseOwner

_logger = get_logger("fintrace.gating.runtime")

BACKEND_DIR = Path(__file__).resolve().parents[2]


def backend_path(value: str | None) -> str | None:
    if value is None:
        return None
    path = Path(value)
    return str(path if path.is_absolute() else BACKEND_DIR / path)


class GovernanceRuntime:
    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        config: GovernanceSection,
        runs_config: RunsSection,
        *,
        client: McpClientPool | None = None,
    ) -> None:
        self.factory = factory
        self.config = config
        self.runs_config = runs_config
        report_config = config.report_export
        self.report_manifest = report_config.model_dump(mode="json") if report_config else None
        if report_config is not None and self.report_manifest is not None:
            from app.mcp.report_types import MAX_WIRE_BYTES, build_report_registry

            self.report_manifest["database_file"] = backend_path(
                self.report_manifest["database_file"]
            )
            self.registry = build_report_registry(self.report_manifest)
            command = [
                sys.executable,
                "-m",
                "app.mcp.report_server",
                "--manifest",
                json.dumps(self.report_manifest),
            ]
            message_bytes = MAX_WIRE_BYTES
            call_timeout = report_config.call_timeout_s
        else:
            self.registry = build_default_registry(policy_prefix=config.policy_version)
            command = list(config.mcp_command)
            message_bytes = config.mcp_max_message_bytes
            call_timeout = config.mcp_call_timeout_s
        self.client = client or McpClientPool(
            registry=self.registry,
            command=command,
            cwd=backend_path(config.mcp_cwd),
            handshake_timeout_s=config.mcp_handshake_timeout_s,
            call_timeout_s=call_timeout,
            max_message_bytes=message_bytes,
            max_tools=config.mcp_max_tools,
            max_pages=config.mcp_max_pages,
            stderr_limit_bytes=config.mcp_stderr_limit_bytes,
            enabled=config.mcp_enabled,
        )
        self.gateway = Gateway(
            factory,
            registry=self.registry,
            client=self.client,
            chain_id=config.audit_chain_id,
            approval_ttl_s=config.approval_ttl_s,
            grant_ttl_s=config.grant_ttl_s,
            call_deadline_s=config.call_deadline_s,
            max_renewals=config.approval_max_renewals,
            report_manifest=self.report_manifest,
        )
        self.action = GovernedToolAction(self.gateway)
        # 默认只含治理动作；装配方应调用 bind_action_registry(full_registry)，
        # 让创建 run 时冻结的版本与 worker 的完整注册表一致。
        self.action_registry_version = registry_version(ActionRegistry([self.action]))
        self._expiry_task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()
        self._waker: Callable[[UUID], None] | None = None

    def set_waker(self, waker: Callable[[UUID], None] | None) -> None:
        self._waker = waker

    def bind_action_registry(self, registry: ActionRegistry) -> None:
        self.action_registry_version = registry_version(registry)

    def wake(self, run_id: UUID) -> None:
        if self._waker is not None:
            self._waker(run_id)

    async def start(self) -> None:
        if self.report_manifest is not None:
            from app.errors import ConfigError
            from app.gating.report_recovery import verify_recovery_history

            try:
                await asyncio.wait_for(
                    verify_recovery_history(self.factory, self.report_manifest),
                    timeout=self.report_manifest["call_timeout_s"],
                )
            except TimeoutError:
                raise ConfigError("报告历史回执核对超时，停止接入") from None
            await self.client.ensure()
        async with self.factory() as session:
            await ensure_chain(session, self.config.audit_chain_id)
            await session.commit()
        if self.config.expiry_scan_enabled and self._expiry_task is None:
            self._expiry_task = asyncio.create_task(self._expiry_loop(), name="p6-expiry-scanner")

    async def close(self) -> None:
        self._stopping.set()
        task = self._expiry_task
        self._expiry_task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self.client.close()

    async def _expiry_loop(self) -> None:
        while not self._stopping.is_set():
            try:
                result = await expire_due(
                    self.factory,
                    chain_id=self.config.audit_chain_id,
                )
                if result["expired"]:
                    _logger.info("治理到期扫描", extra=result)
            except Exception:
                _logger.exception("治理到期扫描失败")
            try:
                await asyncio.wait_for(
                    self._stopping.wait(), timeout=self.config.expiry_scan_poll_s
                )
            except TimeoutError:
                continue

    def execution_config(self) -> dict[str, Any]:
        return {
            **({"report_export": self.report_manifest} if self.report_manifest is not None else {}),
            "action_registry_version": self.action_registry_version,
            "lease_ttl_s": self.runs_config.lease_ttl_s,
            "heartbeat_interval_s": self.runs_config.heartbeat_interval_s,
            "max_attempts": self.runs_config.max_attempts,
            "suspect_after_missed_heartbeats": self.runs_config.suspect_after_missed_heartbeats,
        }

    async def principal_for_token(self, token: str) -> Principal:
        async with self.factory() as session:
            return await load_principal_by_token(session, token)

    async def create_request(
        self,
        principal: Principal,
        *,
        create_request_id: UUID,
        tool: str,
        tool_input: dict[str, Any],
        budget_limits: dict[str, Any],
        trace_id: str | None,
        authority_run_id: UUID | None = None,
        trusted_internal: bool = False,
    ) -> GovernedRequestResult:
        result = await self.gateway.create_request(
            principal,
            namespace=self.config.namespace,
            create_request_id=create_request_id,
            tool=tool,
            tool_input=tool_input,
            budget_limits=budget_limits,
            execution_config=self.execution_config(),
            trace_id=trace_id,
            authority_run_id=authority_run_id,
            trusted_internal=trusted_internal,
            max_pending_approvals=self.config.approval_max_pending,
        )
        self.wake(result.run.run_id)
        return result

    async def invoke(
        self,
        principal: Principal,
        *,
        run_id: UUID,
        create_request_id: UUID,
        tool: str,
        tool_input: dict[str, Any],
        budget_limits: dict[str, Any],
        trace_id: str | None,
        step_id: UUID | None = None,
        owner: LeaseOwner | None = None,
    ) -> GovernedRequestResult:
        """供既有工作流步骤调用；不能由模型自报 authority。

        `create_request_id` 必须由工作流动作键稳定派生，恢复时重复调用回读原
        run/审批，不能每次恢复生成新的随机请求。
        """
        result = await self.gateway.invoke(
            principal,
            run_id=run_id,
            create_request_id=create_request_id,
            namespace=f"{self.config.namespace}:inline" if step_id else self.config.namespace,
            tool=tool,
            tool_input=tool_input,
            budget_limits=budget_limits,
            execution_config=self.execution_config(),
            trace_id=trace_id,
            step_id=step_id,
            owner=owner,
        )
        self.wake(result.run.run_id)
        return result

    async def create_diligence(
        self,
        principal: Principal,
        *,
        input_sha256: str,
        request_id: UUID,
        intents: list[dict[str, Any]],
        budget_limits: dict[str, Any],
        trace_id: str | None = None,
    ) -> Run:
        """受信任业务接线：冻结已准备输入和工具意图，身份来自认证，不来自模型。"""
        from app.diligence.creation import create_diligence
        from app.gating.workflow import WorkflowToolIntent

        if not 1 <= len(intents) <= 16:
            from app.errors import ValidationError

            raise ValidationError("流程工具意图数量必须为 1～16")
        parsed = [WorkflowToolIntent.model_validate(v) for v in intents]
        for intent in parsed:
            self.registry.get(intent.tool).validate_input(intent.input)
        # 在创建事务之前校验业务资源限额和阶段接线，失败不留下挂起任务。
        from app.diligence.plan import initial_plan
        from app.diligence.store import load_inputs
        from app.gating.workflow import install_intents

        async with self.factory() as session:
            prepared = await load_inputs(session, input_sha256)
        install_intents(
            initial_plan(UUID(int=0), prepared, extra_actions=len(parsed)),
            [v.model_dump(mode="json") for v in parsed],
        )
        run = await create_diligence(
            self.factory,
            input_sha256=input_sha256,
            request_id=request_id,
            namespace=f"{self.config.namespace}:workflow:{principal.principal_id}",
            budget_limits=budget_limits,
            execution_config={
                **self.execution_config(),
                "workflow_governance": {
                    "schema_version": "p6-workflow-intents-v1",
                    "principal_id": principal.principal_id,
                    "authorization_version": principal.authorization_version,
                    "policy_version": self.registry.policy_version,
                    "chain_id": self.config.audit_chain_id,
                    "namespace": f"{self.config.namespace}:inline",
                    "max_pending_approvals": self.config.approval_max_pending,
                    "approval_ttl_s": self.config.approval_ttl_s,
                    "call_deadline_s": self.config.call_deadline_s,
                    "intents": [v.model_dump(mode="json") for v in parsed],
                },
            },
            trace_id=trace_id,
        )
        self.wake(run.run_id)
        return run

    async def decide(
        self,
        principal: Principal,
        *,
        approval_id: UUID,
        decision: str,
        reason: str,
        expected_version: int,
        intent_sha256: str,
        decision_request_id: UUID,
        confirm_target: str | None,
    ) -> dict[str, Any]:
        result = await decide_approval(
            self.factory,
            principal=principal,
            approval_id=approval_id,
            decision=decision,
            reason=reason,
            expected_version=expected_version,
            intent_sha256=intent_sha256,
            decision_request_id=decision_request_id,
            confirm_target=confirm_target,
            grant_ttl_s=self.config.grant_ttl_s,
            chain_id=self.config.audit_chain_id,
        )
        if decision == "approve":
            self.wake(UUID(result["run_id"]))
        return result

    async def renew(
        self,
        principal: Principal,
        *,
        call_id: UUID,
        renewal_request_id: UUID,
        expected_call_version: int,
    ) -> dict[str, Any]:
        return await renew_approval(
            self.factory,
            principal=principal,
            call_id=call_id,
            renewal_request_id=renewal_request_id,
            expected_call_version=expected_call_version,
            approval_ttl_s=self.config.approval_ttl_s,
            max_renewals=self.config.approval_max_renewals,
            chain_id=self.config.audit_chain_id,
        )

    async def approvals(
        self,
        principal: Principal,
        *,
        statuses: tuple[str, ...] = ("pending",),
        offset: int = 0,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        from app.db.models.governance import ApprovalStatus

        parsed = tuple(ApprovalStatus(value) for value in statuses)
        rows = await list_approvals(
            self.factory,
            principal.principal_id,
            statuses=parsed,
            offset=offset,
            limit=limit,
        )
        return [
            {
                "approval_id": str(row.approval_id),
                "run_id": str(row.run_id),
                "call_id": str(row.call_id),
                "status": row.status.value,
                "tool": row.tool,
                "risk": row.risk.value,
                "generation": row.generation,
                "intent_sha256": row.intent_sha256,
                "impact_summary": row.impact_summary,
                "resource_scope": row.resource_scope,
                "target_scope": row.target_scope,
                "budget_scope": row.budget_scope,
                "expires_at": row.expires_at.isoformat(),
                "expected_version": row.expected_version,
                "renewal_count": row.renewal_count,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]

    async def tool_calls(
        self, run_id: UUID, *, offset: int = 0, limit: int = 50
    ) -> list[dict[str, Any]]:
        rows = await list_tool_calls(self.factory, run_id, offset=offset, limit=limit)
        return [
            {
                "call_id": str(row.call_id),
                "run_id": str(row.run_id),
                "step_id": str(row.step_id),
                "tool": row.tool,
                "risk": row.risk.value,
                "capability_family": row.capability_family,
                "status": row.status.value,
                "version": row.version,
                "intent_sha256": row.intent_sha256,
                "action_fingerprint": row.action_fingerprint,
                "args_preview": row.args_preview,
                "result_digest": row.result_digest,
                "receipt": row.receipt,
                "error": row.error,
                "created_at": row.created_at.isoformat(),
                "finished_at": row.finished_at.isoformat() if row.finished_at else None,
            }
            for row in rows
        ]

    async def reconcile(
        self,
        principal: Principal,
        *,
        call_id: UUID,
        decision: str,
        evidence_digest: str,
        evidence_scope: dict[str, Any],
        reason: str,
    ) -> dict[str, Any]:
        return await record_reconciliation(
            self.factory,
            principal=principal,
            call_id=call_id,
            decision=decision,
            evidence_digest=evidence_digest,
            evidence_scope=evidence_scope,
            reason=reason,
            chain_id=self.config.audit_chain_id,
        )

    async def verify_audit(self, *, max_events: int | None = None) -> dict[str, Any]:
        public_key = self.config.audit_public_key_file
        if public_key is None:
            public_key = str(
                Path(backend_path(self.config.audit_anchor_dir) or ".") / "public_key.json"
            )
        else:
            public_key = backend_path(public_key)
        return await verify_audit_chain(
            self.factory,
            chain_id=self.config.audit_chain_id,
            anchor_dir=backend_path(self.config.audit_anchor_dir) or ".",
            public_key_file=public_key,
            max_events=min(
                max_events or self.config.audit_verify_max_events,
                self.config.audit_verify_max_events,
            ),
        )


__all__ = ["GovernanceRuntime", "backend_path"]
