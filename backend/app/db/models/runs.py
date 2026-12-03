"""P4 编排内核的四张表：`runs` / `run_steps` / `run_events` / `budget_ledger`。

决策与取舍见 [ADR-0034](../../../docs/adr/0034-p4-orchestration-kernel.md)（D2：四张表与恢复事务）。
与 P1 的 `ingest_jobs` / `ingest_events` 的关系：**共享事件序号、同事务状态、SSE 重放等格式先例，
不共享业务执行路径** —— 摄取状态机与尽调状态机是两套状态机，见表头「P1 可复用的先例与边界」。

恢复语义的三条主线（ADR-0026 已定原则，本文件具体化）：

1. **PG 是恢复唯一真相**：没有独立 checkpoint 表。持久参数（`canonical_args`）、步骤结果、
   事件和预算账本就是步骤 checkpoint；游标由 `run_steps` 推导，不另设 `runs.cursor`。
2. **状态与事件同事务**：每次 run/步骤/预算状态迁移都在同一事务追加事件；`runs.event_seq`
   是该事务内递增的分配器，`event_seq = max(event_id) = count(*)`，从 1 起连续、不因恢复重置。
3. **动作身份稳定**：`(run_id, logical_step_id, operation, canonical_args_sha256)` 四元组
   **不含 attempt** —— 重试不制造新逻辑动作、不改 `step_seq`、不改供应商幂等键；
   历史尝试写事件，不覆盖 `run_steps` 行。

预算账本（append-only）：真相是「固定上限 + ledger」，`budget_snapshot` 只是可重建的缓存；
对每个预留 `ref`：`outstanding = R - S - L >= 0`、`spent = sum(S)`、
`reserved = sum(outstanding)`、`available = limits - spent - reserved >= 0`。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_column


class RunStatus(StrEnum):
    """run 级状态机（ADR-0034 D2「步骤与 run 的迁移规则」）。

    `pending → running → succeeded | failed | canceled`；**终态不回退、不原地复活**。
    `unknown` 只存在于步骤级：外部结果或用量不可确认时步骤转 `unknown`，
    run 保持 `running` 并停止推进，先对账再收敛。
    """

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


class StepStatus(StrEnum):
    """步骤级状态机。比 run 多两个终态：

    - `unknown`：已登记发送意图，但外部结果或用量不可确认 —— **必须阻断后续步骤**，
      保留预留与待对账原因，不能释放预算、不能盲重试（L2/L3 高风险动作不自动重试）。
    - `denied`：授权/预算/动作能力检查拒绝，未发起调用。
    """

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    UNKNOWN = "unknown"
    DENIED = "denied"


class BudgetDimension(StrEnum):
    """预算三维：`tokens` / `tool_calls` / `replans`（P4-A 的 replans 上限为 0）。"""

    TOKENS = "tokens"
    TOOL_CALLS = "tool_calls"
    REPLANS = "replans"


class LedgerOp(StrEnum):
    """账本操作：调用前 `reserve`、完成后按真实用量 `settle`、未发送/收尾 `release`。

    P4-A 每个 ref/维度只允许一次 reserve、一次最终 settle 和一次最终 release，
    不做分批结算（由 `uq_budget_ledger_run_ref_dimension_op` 保证）。
    """

    RESERVE = "reserve"
    SETTLE = "settle"
    RELEASE = "release"


QUESTION_RUN_KIND = "annual_report_question"


class Run(Base):
    """一次编排运行。P4-A 的 `kind` 为 `linear_audit`（P4-B 扩展 `due_diligence`）。"""

    __tablename__ = "runs"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )
    trace_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="对齐 P1；恢复时绑定原 run 的观测上下文"
    )
    kind: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="linear_audit / due_diligence；P6 增加专用 governed_tools",
    )
    principal_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("governance_principals.principal_id"),
        nullable=True,
        comment="P6 治理动作的所属主体；历史 P4 run 为 NULL，不能冒认为当前用户",
    )
    authority_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("runs.run_id"),
        nullable=True,
        comment="服务端固定的拒绝/未决效果继承范围；模型不能自报 parent/authority",
    )
    status: Mapped[RunStatus] = mapped_column(
        enum_column(RunStatus, "run_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    # none_as_null=True：SQLAlchemy 2.0 的 JSONB 默认把 Python None 序列化成 JSON
    # 文本 'null'（jsonb null），不是 SQL NULL —— 可空 JSONB 列显式关掉这个行为，
    # 否则 CHECK (goal IS NULL) 会对 jsonb 'null' 误报（真库集成测试抓到的）。
    goal: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
        comment="P4-A 建列且 CHECK 为 NULL（OQ7 已拍板）；goal_lock 在 P4-B 生效",
    )
    goal_locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    goal_sha256: Mapped[str | None] = mapped_column(String(64))
    consumption_stopped: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.text("false")
    )
    execution_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="创建时冻结：内核/动作注册表版本、lease 参数与有限重试策略；恢复用原版本",
    )
    budget_limits: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="tokens/tool_calls/replans 三维非负整数上限；创建后不可静默修改",
    )
    budget_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=sa.text("'{}'::jsonb"),
        comment="可重建的三维 spent/reserved/available；真相为固定上限 + ledger",
    )
    lease_owner: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="含进程实例身份，不能只用可复用的 PID"
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="未领取时 NULL；过期边界为数据库时间 <="
    )
    fencing_token: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        server_default=sa.text("0"),
        comment="首次领取/接管 +1，不因 heartbeat 增加",
    )
    event_seq: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        server_default=sa.text("0"),
        comment="同事务递增的分配器，事件从 1 起始；= max(event_id) = count(*)",
    )
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="持久取消意图；未清理在途动作时不提前宣称 canceled",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="仅 run 终态设置"
    )

    __table_args__ = (
        # lease 扫描器：服务未领取/过期 run（status, lease_expires_at）
        Index("ix_runs_status_lease_expires_at", "status", "lease_expires_at"),
        # owner 与 expires 同空/同非空：半租约状态没有意义
        CheckConstraint(
            "(lease_owner IS NULL) = (lease_expires_at IS NULL)",
            name="lease_owner_expires_pair",
        ),
        CheckConstraint("fencing_token >= 0", name="fencing_token_nonneg"),
        CheckConstraint("event_seq >= 0", name="event_seq_nonneg"),
        # 三维上限必须齐全且为非负整数字符串（应用层的 pydantic 做完整 schema 校验）
        CheckConstraint(
            "jsonb_typeof(budget_limits) = 'object'"
            " AND budget_limits ? 'tokens'"
            " AND budget_limits ? 'tool_calls'"
            " AND budget_limits ? 'replans'"
            " AND (budget_limits->>'tokens') ~ '^[0-9]+$'"
            " AND (budget_limits->>'tool_calls') ~ '^[0-9]+$'"
            " AND (budget_limits->>'replans') ~ '^[0-9]+$'",
            name="budget_limits_dims",
        ),
        # ADR D2「JSON schema 校验三维上限和冻结配置」的后半句：冻结配置至少必须是对象
        # 且带动作注册表版本。缺了它，绕过 create_run 的写入（运维脚本、P4-B resume）
        # 可以落一个残缺配置，而恢复恰恰要按原版本执行。
        CheckConstraint(
            "jsonb_typeof(execution_config) = 'object'"
            " AND execution_config ? 'action_registry_version'",
            name="execution_config_shape",
        ),
        # OQ7（2026-10-12 拍板）：P4-A goal 恒为 NULL；P4-B 定义 goal_lock 时替换本约束。
        # P6 的 governed_tools run 是“专用单工具组模板”，不冒充 P5 八 State，也不带
        # 业务 goal；report_acquisition 使用独立获取意图，三列同样保持 NULL。
        CheckConstraint(
            "(kind IN ('linear_audit', 'governed_tools', 'report_acquisition', "
            "'annual_report_question') AND goal IS NULL "
            "AND goal_locked_at IS NULL AND goal_sha256 IS NULL)"
            " OR (kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
            name="goal_by_kind",
        ),
        CheckConstraint("(goal_locked_at IS NULL) = (goal_sha256 IS NULL)", name="goal_lock_pair"),
        # 仅独立治理 run 和显式冻结治理上下文的业务流程可以绑定主体。
        # 历史 P4/P5 run 保持 NULL，不能自动冒认为当前用户。
        CheckConstraint(
            "principal_id IS NULL OR kind = 'governed_tools' OR "
            "(kind = 'report_acquisition' AND "
            "coalesce(execution_config->>'execution_profile', '') = 'acquisition-v1') OR "
            "(kind = 'due_diligence' AND "
            "coalesce(jsonb_typeof(execution_config->'workflow_governance'), '') = 'object')",
            name="principal_requires_governance",
        ),
    )


class RunStep(Base):
    """一个逻辑动作一行；重试不新建步骤行（attempt +1，历史写事件）。

    稳定动作键：`(run_id, logical_step_id, operation, canonical_args_sha256)` ——
    attempt、worker 和展示序号 `step_seq` 均**不参与**供应商幂等键。
    """

    __tablename__ = "run_steps"

    step_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("runs.run_id", ondelete="CASCADE"),
        nullable=False,
        comment="P4-A 应用不提供 run 删除入口；CASCADE 仅为级联清理",
    )
    step_seq: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="执行顺序从 0 起始，重试不改；不参与动作身份"
    )
    logical_step_id: Mapped[str] = mapped_column(Text, nullable=False, comment="计划内稳定身份")
    operation: Mapped[str] = mapped_column(
        Text, nullable=False, comment="注册动作及其版本；恢复不能换成新版本实现"
    )
    canonical_args: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="可恢复的完整业务参数：文档范围、解析版本、影响调用含义的配置；凭据用引用",
    )
    canonicalization_version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="参数规范化协议版本：Decimal 字符串、键顺序、缺失/null 与 Unicode 规则",
    )
    canonical_args_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="对保存参数按登记协议重算 hash；不一致则拒绝执行",
    )
    status: Mapped[StepStatus] = mapped_column(
        enum_column(StepStatus, "run_step_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    attempt: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=sa.text("1"),
        comment="当前执行尝试，重试调度时 +1；历史尝试写事件，不覆盖历史记录",
    )
    result: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
        comment="步骤结果（可含 request_id/幂等键/结果定位）",
    )
    receipt: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True), nullable=True, comment="供应商对账回执"
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True, comment="脱敏诊断")
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="当前尝试时间；历史在事件中保留"
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="当前尝试时间；历史在事件中保留"
    )

    __table_args__ = (
        # 稳定动作键：不含 attempt —— 同一动作被物化成多行即违约；
        # hash 匹配时仍复核保存参数与规范化版本（见仓库层）。
        UniqueConstraint(
            "run_id",
            "logical_step_id",
            "operation",
            "canonical_args_sha256",
            name="uq_run_steps_action",
        ),
        # 展示/执行顺序唯一；(run_id, step_seq) 已提供完整 B-tree 索引，游标查询先复用
        UniqueConstraint("run_id", "step_seq", name="uq_run_steps_run_id_step_seq"),
        UniqueConstraint("run_id", "step_id", name="uq_run_steps_run_id_step_id"),
        CheckConstraint("step_seq >= 0", name="step_seq_nonneg"),
        CheckConstraint("attempt >= 1", name="attempt_min1"),
    )


class RunEvent(Base):
    """持久事件；与状态迁移同事务，序号仅在一个 run 内递增。

    P4-A 保留全部事件，应用角色禁止 UPDATE/DELETE；heartbeat/诊断等不改变 status 的事件
    也走本表，**不能用「事件总数 == 状态迁移数」代替验证** —— 按动作/尝试身份逐次核对。
    """

    __tablename__ = "run_events"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("runs.run_id", ondelete="CASCADE"),
        primary_key=True,
    )
    event_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="从 1 起连续")
    type: Mapped[str] = mapped_column(
        Text, nullable=False, comment="run/步骤/尝试/预算/恢复决策等明确类型"
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="持久 run/trace/动作/尝试身份、迁移前后状态、结果摘要与 ledger ref；公共输出脱敏",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BudgetLedger(Base):
    """append-only 预算账本；应用角色禁止 UPDATE/DELETE。

    `uq_budget_ledger_run_ref_dimension_op` 保证同一 ref/维度不重复记账；
    相同身份且相同内容重放返回原结果，相同身份不同金额/内容报冲突
    （不能用 ON CONFLICT DO NOTHING 掩盖）。
    """

    __tablename__ = "budget_ledger"

    entry_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True, comment="跨 run 顺序不作为业务身份"
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("runs.run_id"),
        nullable=False,
        comment="不级联删除账本；授权管理/迁移另行处理",
    )
    dimension: Mapped[BudgetDimension] = mapped_column(
        enum_column(BudgetDimension, "budget_dimension"), nullable=False
    )
    op: Mapped[LedgerOp] = mapped_column(enum_column(LedgerOp, "budget_ledger_op"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(
        Numeric,
        nullable=False,
        comment=(
            "非负整数；NaN/Infinity 在 PG 14+ 的 numeric 里是合法值且 >= 0 为真，"
            "必须由 CHECK 显式排除；小数同样由 CHECK 拒绝"
        ),
    )
    detail: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="tokens 行带 model/provider/usage_schema_version；reserve/release 不编造实际拆分",
    )
    ref: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment=(
            "调用前生成并保存的预留身份，绑定 step_id + attempt + call_id；回执后补不能作唯一身份"
        ),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "run_id", "ref", "dimension", "op", name="uq_budget_ledger_run_ref_dimension_op"
        ),
        Index("ix_budget_ledger_run_id_dimension", "run_id", "dimension"),
        # amount 必须 >= 0 且为整数：不用定标舍入代替拒绝小数。
        # PG 14+ 的 numeric 支持 NaN/Infinity，且 'NaN'::numeric >= 0 为真、
        # 'NaN'::numeric = trunc('NaN') 也为真（PG 16.15 实测），所以光靠上面两条
        # CHECK 挡不住毒值 —— NaN 进账本后 SUM 变 NaN、outstanding > 0 恒真、
        # 该 ref 永不闭合，必须显式排除（ADR-0034 D2「CHECK 排除 NaN/Infinity」）。
        CheckConstraint("amount >= 0", name="amount_nonneg"),
        CheckConstraint("amount = trunc(amount)", name="amount_integer"),
        CheckConstraint(
            "amount NOT IN ('NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric)",
            name="amount_finite",
        ),
    )


__all__ = [
    "BudgetDimension",
    "BudgetLedger",
    "LedgerOp",
    "Run",
    "RunEvent",
    "RunStatus",
    "RunStep",
    "StepStatus",
]
