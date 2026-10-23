"""报告执行端启动前核对独立 PG 调用事实；恢复旧库不能抹去已发送调用。"""

from __future__ import annotations

import asyncio
import sqlite3
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.governance import ToolCall, ToolCallStatus
from app.db.models.runs import Run, RunStep
from app.errors import ConfigError, RunStateConflictError
from app.gating.report_execution import verified_result
from app.gating.results import result_digest, safe_value
from app.mcp.report_store import ReportStore, ReportStoreError
from app.mcp.report_types import CAPABILITY


async def verify_recovery_history(
    factory: async_sessionmaker[AsyncSession], manifest: dict[str, Any]
) -> int:
    """只读核对当前部署已发送/已结算事实，不解挂、不修改账本、不重新发送。

    恢复时须先停止发送方。PG 完好的前提下，缺失或不符的历史回执阻止启动；
    PG 与执行端一起回滚、同账户在线替换文件不属于这个启动边界。
    """
    try:
        store = await asyncio.to_thread(ReportStore, manifest, readonly=True)
        statement = (
            select(ToolCall, RunStep, Run)
            .join(Run, Run.run_id == ToolCall.run_id)
            .join(RunStep, RunStep.step_id == ToolCall.step_id)
            .where(
                ToolCall.capability_family == CAPABILITY,
                ToolCall.dispatched_at.is_not(None),
                Run.execution_config["report_export"]["deployment_id"].astext
                == manifest["deployment_id"],
                Run.execution_config["report_export"]["storage_id"].astext
                == manifest["storage_id"],
                or_(
                    ToolCall.result_digest.is_not(None),
                    ToolCall.status.in_(
                        (ToolCallStatus.RUNNING, ToolCallStatus.UNKNOWN, ToolCallStatus.SUCCEEDED)
                    ),
                ),
            )
            .execution_options(yield_per=64)
        )
        checked = 0
        async with factory() as session:
            rows = await session.stream(statement)
            async for call, step, run in rows:
                if run.execution_config.get("report_export") != manifest:
                    raise ReportStoreError("历史调用使用不同的冻结部署清单")
                output = await asyncio.to_thread(
                    store.lookup, str(call.call_id), call.action_fingerprint
                )
                if output is None:
                    raise ReportStoreError("已发送调用的持久回执缺失")
                verified_result(output["result"], call=call, step=step, run=run)
                if (
                    call.result_digest is not None
                    and result_digest(safe_value(output["result"])) != call.result_digest
                ):
                    raise ReportStoreError("已结算调用的持久结果不一致")
                checked += 1
        return checked
    except (ReportStoreError, sqlite3.Error, SQLAlchemyError, ValueError, RunStateConflictError):
        # 不输出驱动参数、正文或内部异常链；失败不能退化为空的新执行端。
        raise ConfigError("报告存储未通过历史回执核对，停止接入并处理在途调用") from None
