"""P4 runs 的应用内运行时（与 P1 的 IngestRuntime 同风格）。

持有：session 工厂、runs 配置、动作注册表、持久假供应商，以及可选的**进程内
worker**（默认关闭：`runs.inline_worker=false`，worker 由独立进程
`python -m app.runs.worker` 承担；同进程部署时由创建接口唤醒）。

API 只依赖本运行时做创建/查询/SSE，不直接碰 worker 内部状态。
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config.models import RunsSection
from app.observability.logging import get_logger
from app.runs.actions import ActionRegistry
from app.runs.fake_provider import FakeProvider
from app.runs.injection import InjectionRegistry
from app.runs.worker import RunWorker

_logger = get_logger("fintrace.runs.runtime")


class RunsRuntime:
    """应用级的 runs 编排入口。"""

    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        config: RunsSection,
        *,
        registry: ActionRegistry | None = None,
        acquisition_registry: ActionRegistry | None = None,
        provider: FakeProvider | None = None,
        worker_workflow_enabled: bool | None = None,
    ) -> None:
        self.factory = factory
        self.config = config
        self.registry = registry or ActionRegistry()
        self.acquisition_registry = acquisition_registry
        # P6 的 governed_tools 也走原生 RunWorkflow，但不必因此开放 P4-B
        # due_diligence 的 API 入口；允许调用方单独覆盖 worker 的工作流开关。
        self.worker_workflow_enabled = (
            config.workflow_enabled if worker_workflow_enabled is None else worker_workflow_enabled
        )
        # worker 按 run 在 provider_root 下建独立回执文件（崩溃矩阵隔离）
        self.provider_root = config.fake_provider_dir
        # 不预先构造共享 receipts.jsonl 的 provider：指纹已含 run_id，且该字段无人读取，
        # 留着就是一个"跨 run 串回执"的陷阱。
        self.provider = provider
        # 故障注入侧信道：进程内、不落库、不进 hash/动作身份。inline worker 共享同一个
        # 登记表，创建接口在唤醒 worker **之前**完成登记，避免"已执行才注册"的竞态。
        self.injections = InjectionRegistry()
        self._worker: RunWorker | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._closed = False

    def register_injection(self, run_id: uuid.UUID, mapping: dict[str, Any]) -> None:
        """按 logical_step_id 批量登记故障注入（仅供测试装置/矩阵驱动调用）。

        必须在唤醒 worker 之前调用：worker 被唤醒后才登记会竞态失败。
        """
        self.injections.register_many(run_id, mapping)

    def start_inline_worker(self) -> None:
        """进程内启动 worker（runs.inline_worker=true 时由 lifespan 调用）。"""
        if self._closed or self._worker is not None:
            return
        self._worker = RunWorker(
            self.factory,
            registry=self.registry,
            acquisition_registry=self.acquisition_registry,
            provider_root=self.provider_root,
            lease_ttl_s=self.config.lease_ttl_s,
            heartbeat_interval_s=self.config.heartbeat_interval_s,
            scanner_poll_s=self.config.scanner_poll_s,
            max_attempts=self.config.max_attempts,
            suspect_after_missed_heartbeats=self.config.suspect_after_missed_heartbeats,
            injections=self.injections,
            workflow_enabled=self.worker_workflow_enabled,
        )
        self._worker_task = asyncio.create_task(self._worker.serve(), name="p4-runs-worker")
        _logger.info("p4 inline worker 已启动", extra={"instance": self._worker.instance_id})

    def wake_worker(self, run_id: uuid.UUID) -> None:
        """创建接口提交计划后唤醒 worker（不等 scanner 下一轮轮询）。"""
        if self._worker is not None:
            self._worker.notify_new_run()

    async def close(self) -> None:
        self._closed = True
        if self._worker is not None:
            self._worker.stop()
        task = self._worker_task
        if task is not None:
            try:
                await asyncio.wait_for(task, timeout=10.0)
            except TimeoutError:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            except asyncio.CancelledError:
                pass
        self._worker = None
        self._worker_task = None
        await self.registry.close()


__all__ = ["RunsRuntime"]
