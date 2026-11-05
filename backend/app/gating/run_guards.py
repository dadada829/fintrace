"""既有运行入口的资源授权适配。

为什么需要这一层：P4 的 run 查询/SSE/取消/恢复和创建入口原本没有认证。
只在新的 `/p7` 路由上加权限，会让知道 UUID 的调用方绕过 P7 直接读旧接口——
这正是 P7 总方案 F-01 要求关闭的旁路。

开关语义：
- `p7.enabled=false`：完全保持 P4/P6 既有行为（P6 的旧测试与旧部署不受影响）。
- `p7.enabled=true`：旧端点复用 P7 的 `view_run`/`operate_run`/`create_run`
  授权；报告端点复用 `view_report_content` + 报告 read 授权。
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Request
from sqlalchemy import text

from app.api.schemas.runs import CreateRunRequest
from app.errors import ConfigError, ValidationError
from app.gating.api import current_principal, same_origin
from app.gating.identity import Permission, Principal
from app.gating.run_access import (
    authorize_published_report,
    load_run_for_operate,
    load_run_for_view,
    operate_precondition,
)
from app.gating.runtime import GovernanceRuntime


def _enabled(request: Request) -> bool:
    return bool(getattr(request.app.state, "p7_enabled", False))


def _runtime(request: Request) -> GovernanceRuntime:
    runtime = getattr(request.app.state, "governance", None)
    if not isinstance(runtime, GovernanceRuntime):
        raise ConfigError("P7 已启用但缺少 P6 治理运行时，拒绝提供旧端点内容")
    return runtime


@asynccontextmanager
async def _read_transaction(runtime: GovernanceRuntime) -> AsyncIterator[Any]:
    async with runtime.factory() as session:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        yield session


async def protect_legacy_run_view(request: Request, run_id: uuid.UUID) -> None:
    if not _enabled(request):
        return
    runtime = _runtime(request)
    principal = await current_principal(request)
    async with _read_transaction(runtime) as session:
        await load_run_for_view(session, principal, run_id)


async def protect_legacy_run_operate(request: Request, run_id: uuid.UUID) -> Any:
    if not _enabled(request):
        return None
    runtime = _runtime(request)
    principal = await current_principal(request)
    async with _read_transaction(runtime) as session:
        await load_run_for_operate(session, principal, run_id)
    return operate_precondition(principal)


async def protect_legacy_create(request: Request, body: CreateRunRequest) -> Principal | None:
    if not _enabled(request):
        return None
    # P7 开启后，旧创建入口同样是写路径；不能让知道旧 URL 的跨来源请求绕过同源检查。
    same_origin(request)
    runtime = _runtime(request)
    principal = await current_principal(request)
    principal.require(Permission.CREATE_RUN)
    if body.kind != "due_diligence" or body.diligence is None:
        raise ValidationError("P7 创建只接受服务端已登记输入的尽调引用")
    from app.diligence.store import load_inputs

    async with _read_transaction(runtime) as session:
        # 知道 input_sha256 不等于获得创建许可；至少证明输入已在服务端登记。
        await load_inputs(session, body.diligence.input_sha256)
    return principal


async def protect_legacy_report(request: Request, run_id: uuid.UUID) -> None:
    if not _enabled(request):
        return
    runtime = _runtime(request)
    principal = await current_principal(request)
    async with _read_transaction(runtime) as session:
        await authorize_published_report(session, principal, run_id)


__all__ = [
    "protect_legacy_create",
    "protect_legacy_report",
    "protect_legacy_run_operate",
    "protect_legacy_run_view",
]
