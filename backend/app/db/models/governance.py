"""P6 治理持久化模型（ADR-0057 D4~D9）。

这些表是 P4 执行内核的**增量**，不是第二套调度器/账本：

- 执行状态仍以 `runs` / `run_steps` / `budget_ledger` 为唯一真相；
- `tool_calls` 只保存治理关联、脱敏参数投影、结果 digest 与必要回执；
- `approvals` 保存不可变意图绑定与单终态决策；`approval_grants` 单独保存
  “许可是否还能发送”，因此已 approved 的审批不会因许可到期被改写；
- `run_denials` 以 authority run + capability family 为键，防止换 step/别名再提议；
- `governance_effects` 为同一实际效果提供未决占位；`governance_resource_pins`
  在共享资源行锁下阻止“检查无 pin → 另一 run 加 pin → 删除”的竞态；
- `audit_logs` 由数据库函数串行追加（应用角色不可改历史），`audit_heads`
  是预建的稳定链头，`audit_anchor_jobs` 负责提交后的可靠外部锚定。

所有枚举列沿用 `enum_column`（VARCHAR(32)+CHECK），避免 PG 原生 ENUM 的
`ALTER TYPE ... ADD VALUE` 迁移负担。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_column


class RiskLevel(StrEnum):
    """L0 只读自动放行；L1 外读+审计；L2 人工确认；L3 破坏性显式授权。"""

    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"


class ToolCallStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    UNKNOWN = "unknown"
    DENIED = "denied"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"
    INVALIDATED = "invalidated"


class GrantStatus(StrEnum):
    AVAILABLE = "available"
    BOUND = "bound"
    CLOSED = "closed"
    INVALIDATED = "invalidated"


class EffectStatus(StrEnum):
    OPEN = "open"
    EXECUTED = "executed"
    NOT_EXECUTED = "not_executed"
    UNKNOWN = "unknown"


class PinStatus(StrEnum):
    ACTIVE = "active"
    RELEASED = "released"


class ResourceStatus(StrEnum):
    ACTIVE = "active"
    DELETED = "deleted"


class AnchorJobStatus(StrEnum):
    PENDING = "pending"
    SIGNED = "signed"
    FAILED = "failed"


class GovernancePrincipal(Base):
    """操作者主体：服务端只保存令牌摘要与权限版本，不保存明文令牌。"""

    __tablename__ = "governance_principals"

    principal_id: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.text("true")
    )
    permissions: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")
    )
    token_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="操作者令牌的 SHA-256 小写十六进制；明文只由操作者持有",
    )
    credential_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    authorization_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("token_sha256 ~ '^[0-9a-f]{64}$'", name="token_sha256_format"),
        CheckConstraint("credential_version >= 1", name="credential_version_min1"),
        CheckConstraint("authorization_version >= 1", name="authorization_version_min1"),
        CheckConstraint("jsonb_typeof(permissions) = 'array'", name="permissions_array"),
    )


class GovernanceRequest(Base):
    """一次人类/工作流工具意图；独立 run 或来源 run 内的唯一步骤。"""

    __tablename__ = "governance_requests"

    namespace: Mapped[str] = mapped_column(Text, primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_id: Mapped[str] = mapped_column(
        Text, ForeignKey("governance_principals.principal_id"), nullable=False
    )
    tool: Mapped[str] = mapped_column(Text, nullable=False)
    risk: Mapped[RiskLevel] = mapped_column(
        enum_column(RiskLevel, "governance_risk"), nullable=False
    )
    capability_family: Mapped[str] = mapped_column(Text, nullable=False)
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    intent_sha256: Mapped[str] = mapped_column(String(64), nullable=False, comment="完整规范化意图")
    intent_preview: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, comment="脱敏参数投影；完整参数在 run_steps.canonical_args"
    )
    effect_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sa.text("'created'"))
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), nullable=False
    )
    authority_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("request_sha256 ~ '^[0-9a-f]{64}$'", name="request_sha256_format"),
        CheckConstraint("intent_sha256 ~ '^[0-9a-f]{64}$'", name="intent_sha256_format"),
        CheckConstraint("schema_sha256 ~ '^[0-9a-f]{64}$'", name="schema_sha256_format"),
        CheckConstraint("jsonb_typeof(intent_preview) = 'object'", name="intent_preview_object"),
        Index("ix_governance_requests_authority", "authority_run_id", "capability_family"),
        Index("ix_governance_requests_run", "run_id"),
    )


class ToolCall(Base):
    """动作治理关联记录；终态只能与 run_step 同事务修改。"""

    __tablename__ = "tool_calls"

    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id", ondelete="CASCADE"), nullable=False
    )
    step_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    request_namespace: Mapped[str] = mapped_column(Text, nullable=False)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    principal_id: Mapped[str] = mapped_column(
        Text, ForeignKey("governance_principals.principal_id"), nullable=False
    )
    tool: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    capability_family: Mapped[str] = mapped_column(Text, nullable=False)
    risk: Mapped[RiskLevel] = mapped_column(
        enum_column(RiskLevel, "tool_call_risk"), nullable=False
    )
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    action_fingerprint: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="P4 稳定动作四元组派生的请求指纹"
    )
    intent_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    args_preview: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[ToolCallStatus] = mapped_column(
        enum_column(ToolCallStatus, "tool_call_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    attempt: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    result_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    receipt: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    reconcile_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "step_id"],
            ["run_steps.run_id", "run_steps.step_id"],
            name="fk_tool_calls_run_step",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["request_namespace", "request_id"],
            ["governance_requests.namespace", "governance_requests.request_id"],
            name="fk_tool_calls_request",
        ),
        UniqueConstraint("run_id", "step_id", name="uq_tool_calls_run_step"),
        UniqueConstraint("run_id", "call_id", name="uq_tool_calls_run_call"),
        CheckConstraint("action_fingerprint ~ '^[0-9a-f]{64}$'", name="action_fingerprint_format"),
        CheckConstraint("intent_sha256 ~ '^[0-9a-f]{64}$'", name="intent_sha256_format"),
        CheckConstraint("schema_sha256 ~ '^[0-9a-f]{64}$'", name="schema_sha256_format"),
        CheckConstraint("attempt >= 1", name="attempt_min1"),
        CheckConstraint("version >= 1", name="version_min1"),
        CheckConstraint("reconcile_attempts >= 0", name="reconcile_attempts_nonneg"),
        Index("ix_tool_calls_status_deadline", "status", "deadline_at"),
    )


class Approval(Base):
    """不可变意图绑定 + 单终态决策；决策请求 ID 提供重试回读。"""

    __tablename__ = "approvals"

    approval_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    call_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    generation: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    requester_principal_id: Mapped[str] = mapped_column(
        Text, ForeignKey("governance_principals.principal_id"), nullable=False
    )
    requester_authorization_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[ApprovalStatus] = mapped_column(
        enum_column(ApprovalStatus, "approval_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    tool: Mapped[str] = mapped_column(Text, nullable=False)
    risk: Mapped[RiskLevel] = mapped_column(enum_column(RiskLevel, "approval_risk"), nullable=False)
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    intent_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    action_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    impact_summary: Mapped[str] = mapped_column(Text, nullable=False)
    resource_scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    target_scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    budget_scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    call_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_version: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_approval_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("approvals.approval_id")
    )
    renewal_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, unique=True
    )
    decision_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, unique=True
    )
    decided_by: Mapped[str | None] = mapped_column(
        Text, ForeignKey("governance_principals.principal_id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decide_authorization_version: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    renewal_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "call_id"],
            ["tool_calls.run_id", "tool_calls.call_id"],
            name="fk_approvals_run_call",
            ondelete="CASCADE",
        ),
        CheckConstraint("intent_sha256 ~ '^[0-9a-f]{64}$'", name="intent_sha256_format"),
        CheckConstraint("action_fingerprint ~ '^[0-9a-f]{64}$'", name="action_fingerprint_format"),
        CheckConstraint("generation >= 1", name="generation_min1"),
        CheckConstraint("requester_authorization_version >= 1", name="requester_auth_version_min1"),
        CheckConstraint("renewal_count >= 0", name="renewal_count_nonneg"),
        CheckConstraint("expected_version >= 1", name="expected_version_min1"),
        CheckConstraint(
            "decided_by IS NULL OR status IN ('approved', 'denied')",
            name="decided_by_only_decided",
        ),
        Index(
            "uq_approvals_pending_call",
            "call_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_approvals_status_expires", "status", "expires_at"),
    )


class ApprovalGrant(Base):
    """执行许可：available → bound → closed；同一 call 最多一个未闭合许可。"""

    __tablename__ = "approval_grants"

    grant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    approval_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("approvals.approval_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    call_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    generation: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[GrantStatus] = mapped_column(
        enum_column(GrantStatus, "grant_status"),
        nullable=False,
        server_default=sa.text("'available'"),
    )
    intent_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    action_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    authorization_version: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dispatch_ref: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    bound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "call_id"],
            ["tool_calls.run_id", "tool_calls.call_id"],
            name="fk_approval_grants_run_call",
            ondelete="CASCADE",
        ),
        CheckConstraint("generation >= 1", name="generation_min1"),
        CheckConstraint("authorization_version >= 1", name="authorization_version_min1"),
        CheckConstraint("attempts >= 0", name="attempts_nonneg"),
        Index(
            "uq_approval_grants_open_call",
            "call_id",
            unique=True,
            postgresql_where=text("status IN ('available', 'bound')"),
        ),
        Index("ix_approval_grants_status_expires", "status", "expires_at"),
    )


class RunDenial(Base):
    """被拒绝的能力族在 authority 范围内永久禁止再次提议（首个拒绝来源保留）。"""

    __tablename__ = "run_denials"

    authority_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), primary_key=True
    )
    capability_family: Mapped[str] = mapped_column(Text, primary_key=True)
    denied_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), nullable=False
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("approvals.approval_id")
    )
    intent_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("intent_sha256 ~ '^[0-9a-f]{64}$'", name="intent_sha256_format"),
    )


class GovernanceEffect(Base):
    """同一实际效果的未决占位；完成后允许新的显式人类请求再次执行。"""

    __tablename__ = "governance_effects"

    effect_key: Mapped[str] = mapped_column(Text, primary_key=True)
    authority_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), nullable=False
    )
    call_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tool_calls.call_id")
    )
    capability_family: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[EffectStatus] = mapped_column(
        enum_column(EffectStatus, "effect_status"),
        nullable=False,
        server_default=sa.text("'open'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_governance_effects_authority", "authority_run_id", "capability_family"),
    )


class GovernanceResource(Base):
    """资源身份与墓碑；删除后不得复用同一 ID 注册新内容。"""

    __tablename__ = "governance_resources"

    resource_kind: Mapped[str] = mapped_column(Text, primary_key=True)
    resource_id: Mapped[str] = mapped_column(Text, primary_key=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    resource_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=sa.text("1")
    )
    status: Mapped[ResourceStatus] = mapped_column(
        enum_column(ResourceStatus, "governance_resource_status"),
        nullable=False,
        server_default=sa.text("'active'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    tombstoned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("resource_version >= 1", name="resource_version_min1"),
        CheckConstraint(
            "content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'",
            name="content_sha256_format",
        ),
    )


class GovernanceResourcePin(Base):
    """待批/在途/unknown 的资源引用；活动 pin 阻止物理删除。"""

    __tablename__ = "governance_resource_pins"

    pin_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tool_calls.call_id", ondelete="CASCADE"), nullable=False
    )
    resource_kind: Mapped[str] = mapped_column(Text, nullable=False)
    resource_id: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    resource_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[PinStatus] = mapped_column(
        enum_column(PinStatus, "resource_pin_status"),
        nullable=False,
        server_default=sa.text("'active'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["resource_kind", "resource_id"],
            ["governance_resources.resource_kind", "governance_resources.resource_id"],
            name="fk_governance_pins_resource",
        ),
        CheckConstraint("resource_version >= 1", name="resource_version_min1"),
        Index(
            "uq_governance_pins_active_call_resource",
            "call_id",
            "resource_kind",
            "resource_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "ix_governance_pins_active_resource",
            "resource_kind",
            "resource_id",
            postgresql_where=text("status = 'active'"),
        ),
    )


class GovernanceReconciliation(Base):
    """人工对账凭证；不能借此直接发送、释放未知预留或增加预算。"""

    __tablename__ = "governance_reconciliations"

    reconciliation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tool_calls.call_id", ondelete="CASCADE"), nullable=False
    )
    principal_id: Mapped[str] = mapped_column(
        Text, ForeignKey("governance_principals.principal_id"), nullable=False
    )
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "decision IN ('completed', 'not_executed', 'unknown')", name="decision_allowed"
        ),
        CheckConstraint("evidence_digest ~ '^[0-9a-f]{64}$'", name="evidence_digest_format"),
        Index("ix_governance_reconciliations_call", "call_id", "created_at"),
    )


class AuditLog(Base):
    """串行 hash 链；应用角色只读，追加只能经数据库函数。"""

    __tablename__ = "audit_logs"

    chain_id: Mapped[str] = mapped_column(Text, primary_key=True)
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="0 为 genesis")
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    principal_id: Mapped[str | None] = mapped_column(Text)
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    call_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    approval_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)
    canonicalization_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("chain_id", "hash", name="uq_audit_logs_chain_hash"),
        CheckConstraint("seq >= 0", name="seq_nonneg"),
        CheckConstraint("prev_hash ~ '^[0-9a-f]{64}$'", name="prev_hash_format"),
        CheckConstraint("hash ~ '^[0-9a-f]{64}$'", name="hash_format"),
        Index("ix_audit_logs_chain_created", "chain_id", "created_at"),
    )


class AuditHead(Base):
    """每条链一条预建可锁定链头；不是可随意重置的历史真相。"""

    __tablename__ = "audit_heads"

    chain_id: Mapped[str] = mapped_column(Text, primary_key=True)
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)
    anchored_seq: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=sa.text("0")
    )
    anchored_hash: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("seq >= 0", name="seq_nonneg"),
        CheckConstraint("anchored_seq >= 0 AND anchored_seq <= seq", name="anchored_seq_range"),
        CheckConstraint("hash ~ '^[0-9a-f]{64}$'", name="hash_format"),
        CheckConstraint(
            "anchored_hash IS NULL OR anchored_hash ~ '^[0-9a-f]{64}$'",
            name="anchored_hash_format",
        ),
    )


class AuditAnchorJob(Base):
    """提交后的可靠锚定待办；锚定进程失败时保留 degraded 原因。"""

    __tablename__ = "audit_anchor_jobs"

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    chain_id: Mapped[str] = mapped_column(Text, nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    head_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[AnchorJobStatus] = mapped_column(
        enum_column(AnchorJobStatus, "audit_anchor_job_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    receipt: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("seq >= 0", name="seq_nonneg"),
        CheckConstraint("head_hash ~ '^[0-9a-f]{64}$'", name="head_hash_format"),
        Index("ix_audit_anchor_jobs_status", "status", "created_at"),
    )


__all__ = [
    "AnchorJobStatus",
    "Approval",
    "ApprovalGrant",
    "ApprovalStatus",
    "AuditAnchorJob",
    "AuditHead",
    "AuditLog",
    "EffectStatus",
    "GovernanceEffect",
    "GovernancePrincipal",
    "GovernanceReconciliation",
    "GovernanceRequest",
    "GovernanceResource",
    "GovernanceResourcePin",
    "GrantStatus",
    "PinStatus",
    "ResourceStatus",
    "RiskLevel",
    "RunDenial",
    "ToolCall",
    "ToolCallStatus",
]
