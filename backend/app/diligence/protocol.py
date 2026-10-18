"""P5 输入资源与提交协议。这里校验意图；数据库原子性由接线试验验证。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import FrozenContract, Name, Sha256
from app.workflow.domain import MAX_ACTIONS, MAX_REPLANS, MAX_STATES, Plan, validate_patch


class ResourceLimitError(ValueError):
    """工程资源限制；不能降格为财务缺口或无异常。"""


class ResourcePolicy(FrozenContract):
    schema_version: Literal["p5-resource-policy-v1"] = "p5-resource-policy-v1"
    profile: Name
    basis: tuple[Name, ...] = Field(min_length=1)
    max_documents: int = Field(ge=1, le=100, strict=True)
    max_peer_documents: int = Field(ge=0, le=20, strict=True)
    max_facts: int = Field(ge=1, strict=True)
    max_original_bytes: int = Field(ge=1, strict=True)
    max_text_bytes: int = Field(ge=1, strict=True)
    max_snapshot_bytes: int = Field(ge=1, strict=True)
    max_report_bytes: int = Field(ge=1, strict=True)
    max_hypotheses: int = Field(ge=1, strict=True)
    max_states: int = Field(ge=1, le=MAX_STATES, strict=True)
    max_actions: int = Field(ge=1, le=MAX_ACTIONS, strict=True)
    max_repairs: int = Field(ge=0, le=MAX_REPLANS, strict=True)
    sql_timeout_ms: int = Field(ge=1, strict=True)
    compute_timeout_ms: int = Field(ge=1, strict=True)
    cancellation_batch: int = Field(ge=1, strict=True)

    def check(self, resource: str, amount: int) -> None:
        allowed = {
            "documents",
            "peer_documents",
            "facts",
            "original_bytes",
            "text_bytes",
            "snapshot_bytes",
            "report_bytes",
            "hypotheses",
            "states",
            "actions",
            "repairs",
        }
        if resource not in allowed or type(amount) is not int or amount < 0:
            raise ValueError("未知资源或非法计数")
        if amount > getattr(self, f"max_{resource}"):
            raise ResourceLimitError(f"{resource} 超出冻结资源政策")


class ComputationGuard:
    """纯计算每批检查取消/时限；调用方应在 worker 的线程中执行长计算。"""

    def __init__(self, policy: ResourcePolicy, cancelled: Callable[[], bool]) -> None:
        self._deadline = time.monotonic() + policy.compute_timeout_ms / 1000
        self._cancelled = cancelled
        self.batch = policy.cancellation_batch

    def checkpoint(self) -> None:
        if self._cancelled():
            raise asyncio.CancelledError("尽调计算已取消")
        if time.monotonic() >= self._deadline:
            raise ResourceLimitError("compute_timeout_ms 超出冻结资源政策")


class ArtifactRef(FrozenContract):
    artifact_id: UUID
    kind: Literal["snapshot", "evaluation", "evidence_revision", "evidence_seal", "report"]
    sha256_value: Sha256
    bytes: int = Field(ge=1, strict=True)


class LocalCommitIntent(FrozenContract):
    schema_version: Literal["p5-local-commit-v1"] = "p5-local-commit-v1"
    run_id: UUID
    step_id: UUID
    owner_id: UUID
    fencing: int = Field(ge=1, strict=True)
    workflow_version: int = Field(ge=1, strict=True)
    snapshot_sha256: Sha256
    artifacts: tuple[ArtifactRef, ...] = Field(min_length=1)
    event_key: Name
    atomic_members: Literal["artifacts+domain_rows+step_success+event"] = (
        "artifacts+domain_rows+step_success+event"
    )
    settlement: Literal["local_no_provider_receipt"] = "local_no_provider_receipt"

    @model_validator(mode="after")
    def unique_artifacts(self) -> Self:
        if len({a.artifact_id for a in self.artifacts}) != len(self.artifacts):
            raise ValueError("一次提交不能重复产物身份")
        return self


def validate_evidence_repair(
    old: Plan,
    new: Plan,
    *,
    current: UUID,
    s7: UUID,
    protected: set[UUID],
) -> None:
    """复用 P4 后缀约束，进一步限制为只在当前 S6 与原 S7 间插入 repair。"""
    validate_patch(old, new, current, protected)
    old_ids = [s.state_id for s in old.states]
    if current not in old_ids or s7 not in old_ids or old_ids.index(s7) <= old_ids.index(current):
        raise ValueError("补证必须发生在 S7 前")
    old_set = set(old_ids)
    retained = [s.state_id for s in new.states if s.state_id in old_set]
    if retained != old_ids:
        raise ValueError("补证不得删除原计划成员")
    new_ids = [s.state_id for s in new.states]
    for i, state in enumerate(new.states):
        if state.state_id not in old_set and (
            state.kind != "repair" or not new_ids.index(current) < i < new_ids.index(s7)
        ):
            raise ValueError("只允许在当前 S6 后、S7 前追加补证")


class EvidenceSeal(FrozenContract):
    run_id: UUID
    snapshot_sha256: Sha256
    revisions: tuple[Sha256, ...] = Field(min_length=1)
    unresolved_gaps: tuple[Name, ...]
    business_key: Literal["final-evidence"] = "final-evidence"
    binding: Literal["seal_once_then_bind_s7_id_and_hash"] = "seal_once_then_bind_s7_id_and_hash"


class PublishIntent(FrozenContract):
    run_id: UUID
    report: ArtifactRef
    evidence_seal_sha256: Sha256
    final_verify_sha256: Sha256
    expected_workflow_version: int = Field(ge=1, strict=True)
    unsettled_calls: int = Field(ge=0, strict=True)
    unfinished_actions: int = Field(ge=0, strict=True)
    cancel_requested: bool = Field(strict=True)
    atomic_members: Literal["report_pointer+publish_event+run_success"] = (
        "report_pointer+publish_event+run_success"
    )

    @model_validator(mode="after")
    def publishable(self) -> Self:
        if self.report.kind != "report":
            raise ValueError("发布指针必须指向报告")
        if self.unsettled_calls or self.unfinished_actions or self.cancel_requested:
            raise ValueError("unknown、未完成动作或取消中的 run 不得发布")
        return self
