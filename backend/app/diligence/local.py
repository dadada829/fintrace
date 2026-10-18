"""WP03 最小本地动作接线；只保存候选，尚未接入八 State 或最终发布 API。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.runs import Run, RunStep, StepStatus
from app.db.models.workflow import RunWorkflow
from app.diligence.contracts import FrozenContract, Sha256, SnapshotArtifact
from app.diligence.protocol import ResourcePolicy
from app.diligence.report import OfflineAnalysis, analyze_snapshot, verify_offline_analysis
from app.rules.equations import EquationPolicy
from app.runs import repository
from app.runs.canonical import verify_canonical_args

OPERATION = "p5.analyze_snapshot@1"
LOCAL_VERSION = "p5-local-analysis-v1"


class PreparedArtifact(FrozenContract):
    run_id: UUID
    step_id: UUID
    analysis_sha256: Sha256
    payload_json: str


DomainWriter = Callable[[AsyncSession, PreparedArtifact], Awaitable[None]]


def local_args(
    snapshot: SnapshotArtifact,
    policy: EquationPolicy,
    resources: ResourcePolicy,
) -> dict[str, Any]:
    return {
        "local_version": LOCAL_VERSION,
        "snapshot_sha256": snapshot.snapshot_sha256,
        "policy_sha256": policy.sha256,
        "resource_policy_sha256": resources.sha256,
    }


async def execute_local_analysis(
    factory: repository.Factory,
    run_id: UUID,
    step_id: UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    snapshot: SnapshotArtifact,
    policy: EquationPolicy,
    resources: ResourcePolicy,
    expected_workflow_version: int,
    persist: DomainWriter,
) -> OfflineAnalysis:
    """先恢复已提交结果；新计算在线程内，短提交事务复核版本/owner/输入。"""
    expected = local_args(snapshot, policy, resources)
    async with factory() as session:
        step = await session.get(RunStep, step_id)
        if step is None or step.run_id != run_id or step.operation != OPERATION:
            raise ValueError("本地动作身份不一致")
        verify_canonical_args(
            step.canonical_args,
            step.canonical_args_sha256,
            canonicalization_version=step.canonicalization_version,
        )
        if step.canonical_args != expected:
            raise ValueError("本地动作冻结输入或版本不一致")
        if step.status == StepStatus.SUCCEEDED:
            if not step.result or step.result.get("local_version") != LOCAL_VERSION:
                raise ValueError("已完成本地动作产物缺失或版本不一致")
            restored = OfflineAnalysis.model_validate(step.result["analysis"])
            if restored.sha256 != step.result.get("analysis_sha256"):
                raise ValueError("已完成本地动作产物损坏")
            if restored.policy != policy:
                raise ValueError("恢复的计算政策与冻结输入不同")
            verify_offline_analysis(restored, snapshot)
            return restored
        status = step.status
    if status == StepStatus.PENDING:
        await repository.start_step(
            factory, run_id, step_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
    elif status != StepStatus.RUNNING:
        raise repository.InvalidTransitionError("未知或失败动作不能作为本地动作恢复")
    cancel = asyncio.Event()
    try:
        analysis = await asyncio.to_thread(
            analyze_snapshot, snapshot, policy, resources, cancelled=cancel.is_set
        )
    except asyncio.CancelledError:
        cancel.set()
        raise
    artifact = PreparedArtifact(
        run_id=run_id,
        step_id=step_id,
        analysis_sha256=analysis.sha256,
        payload_json=analysis.model_dump_json(),
    )
    payload = {
        "local_version": LOCAL_VERSION,
        "analysis_sha256": analysis.sha256,
        "analysis": json.loads(artifact.payload_json),
        "publication": "candidate_only",
    }

    async def write(session: AsyncSession, run: Run, locked_step: RunStep) -> dict[str, Any]:
        if locked_step.operation != OPERATION or locked_step.canonical_args != expected:
            raise ValueError("提交时动作范围或版本已改变")
        if run.execution_config.get("p5_local_version") != LOCAL_VERSION:
            raise ValueError("run 未冻结本地动作版本")
        workflow = await session.get(RunWorkflow, run_id, with_for_update=True)
        version = workflow.version if workflow else 0
        if version != expected_workflow_version:
            raise ValueError("提交时工作流版本已改变")
        await persist(session, artifact)
        repository.append_event(
            session,
            run,
            "diligence_candidate_saved",
            {
                "step_id": str(step_id),
                "analysis_sha256": artifact.analysis_sha256,
                "snapshot_sha256": snapshot.snapshot_sha256,
            },
        )
        return payload

    await repository.commit_local_step(
        factory,
        run_id,
        step_id,
        worker_instance=worker_instance,
        fencing_token=fencing_token,
        write_result=write,
    )
    return analysis
