"""Assembly for the fixed acquisition execution profile.

The application supplies its independent MCP pool and domain actions. This module
does not silently enable a source or fall back to fake acquisition actions.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any, cast
from uuid import UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition.actions import build_actions
from app.acquisition.contracts import AcquisitionRequest, IssuerRecord, SourcePolicy, digest
from app.acquisition.directory import IssuerDirectory
from app.acquisition.http import QualifiedReportDownloader, SourceHTTP, source_client
from app.acquisition.repository import create_acquisition
from app.acquisition.source_store import SourceStore
from app.acquisition.tools import build_tool_registry
from app.config.models import ConfigFile, RunsSection
from app.config.settings import resolve_backend_path
from app.db.models.acquisition import AcquisitionJob
from app.db.models.runs import Run, RunStep
from app.gating.gateway import Gateway, GovernedToolAction
from app.gating.identity import Principal
from app.gating.repository import ensure_chain, register_governed_step_locked
from app.mcp.client import McpClientPool
from app.runs import repository as core
from app.runs.actions import Action, ActionRegistry, registry_version


class AcquisitionRuntime:
    def __init__(
        self,
        factory: core.Factory,
        *,
        policy: SourcePolicy,
        client: McpClientPool,
        actions: list[Action],
        runs_config: RunsSection,
        chain_id: str = "report-acquisition",
        source: SourceStore | None = None,
        directory: IssuerDirectory | None = None,
    ) -> None:
        self.factory, self.policy, self.client = factory, policy, client
        self.runs_config, self.chain_id = runs_config, chain_id
        self.source = source
        self.directory = directory
        self.directory_sha256: str | None = None
        self._source_http: SourceHTTP | None = None
        self.tools = build_tool_registry(policy)
        self.gateway = Gateway(factory, registry=self.tools, client=client, chain_id=chain_id)
        action = GovernedToolAction(
            self.gateway,
            execution_fingerprint=digest(
                {
                    "profile": "acquisition-v1",
                    "policy": self.tools.policy_version,
                    "chain": chain_id,
                }
            ),
        )
        self.registry = ActionRegistry([action, *actions])
        self._wake: Callable[[UUID], None] | None = None

    @classmethod
    def from_source(
        cls,
        factory: core.Factory,
        source: SourceStore,
        *,
        runs_config: RunsSection,
        wake_ingest: Callable[[UUID], None] | None = None,
    ) -> AcquisitionRuntime:
        policy = source.manifest.policy
        http = SourceHTTP(source, source_client())
        client = McpClientPool(
            registry=build_tool_registry(policy),
            command=[
                sys.executable,
                "-m",
                "app.mcp.acquisition_server",
                "--manifest",
                str(source.path),
                "--sha256",
                source.expected_sha256,
            ],
            call_timeout_s=(policy.timeout_s + policy.request_interval_s) * policy.max_http_requests
            + 5,
        )
        runtime = cls(
            factory,
            policy=policy,
            client=client,
            actions=build_actions(QualifiedReportDownloader(http), wake_ingest=wake_ingest),
            runs_config=runs_config,
            source=source,
        )
        runtime._source_http = http
        return runtime

    def set_waker(self, wake: Callable[[UUID], None]) -> None:
        self._wake = wake

    def wake_worker(self, run_id: UUID) -> None:
        if self._wake is not None:
            self._wake(run_id)

    async def start(self) -> None:
        async with self.factory() as session:
            await ensure_chain(session, self.chain_id)
            await session.commit()

    async def close(self) -> None:
        await self.registry.close()
        await self.client.close()
        if self._source_http is not None:
            await self._source_http.client.aclose()

    def execution_config(self) -> dict[str, Any]:
        result = {
            "execution_profile": "acquisition-v1",
            "action_registry_version": registry_version(self.registry),
            "acquisition_tool_policy": self.tools.policy_version,
            "audit_chain_id": self.chain_id,
            "lease_ttl_s": self.runs_config.lease_ttl_s,
            "heartbeat_interval_s": self.runs_config.heartbeat_interval_s,
            "max_attempts": self.runs_config.max_attempts,
            "suspect_after_missed_heartbeats": self.runs_config.suspect_after_missed_heartbeats,
        }
        if self.source is not None:
            result.update(
                source_deployment_id=self.source.manifest.deployment_id,
                source_manifest_sha256=self.source.expected_sha256,
                source_manifest_file=str(self.source.path),
            )
        if self.directory is not None:
            result.update(
                issuer_directory_version=self.directory.version,
                issuer_directory_sha256=self.directory_sha256,
            )
        return result

    async def create_request(
        self,
        *,
        creator: str,
        principal: Principal,
        request: AcquisitionRequest,
        issuer: IssuerRecord,
        trace_id: str | None = None,
    ) -> AcquisitionJob:
        async def register(session: AsyncSession, run: Run, step: RunStep) -> None:
            await register_governed_step_locked(
                session,
                run,
                step,
                registry=self.tools,
                principal=principal,
                namespace=f"acquisition:{creator}",
                create_request_id=uuid5(request.request_id, "discover"),
                authority_run_id=None,
                budget_limits=run.budget_limits,
                chain_id=self.chain_id,
                approval_ttl_s=self.gateway.approval_ttl_s,
                call_deadline_s=self.gateway.call_deadline_s,
                max_pending_approvals=100,
            )

        job = await create_acquisition(
            self.factory,
            creator=creator,
            principal=principal,
            request=request,
            policy=self.policy,
            issuer=issuer,
            registry=self.registry,
            execution_config=self.execution_config(),
            on_create=register,
            trace_id=trace_id,
        )
        self.wake_worker(job.run_id)
        return job


async def assemble_acquisition(
    factory: core.Factory,
    config: ConfigFile,
    *,
    wake_ingest: Callable[[UUID], None] | None = None,
) -> AcquisitionRuntime | None:
    """API 与独立 worker 使用同一不可变清单；启动绝不新建来源账目。"""
    cfg = config.acquisition
    if not cfg.enabled:
        return None
    directory = IssuerDirectory.load(
        resolve_backend_path(cast(str, cfg.issuer_directory_file)),
        cast(str, cfg.issuer_directory_sha256),
    )
    source = SourceStore(
        resolve_backend_path(cast(str, cfg.source_manifest_file)),
        cast(str, cfg.source_manifest_sha256),
    )
    runtime = AcquisitionRuntime.from_source(
        factory, source, runs_config=config.runs, wake_ingest=wake_ingest
    )
    runtime.directory = directory
    runtime.directory_sha256 = cfg.issuer_directory_sha256
    try:
        await runtime.start()
    except BaseException:
        await runtime.close()
        raise
    return runtime
