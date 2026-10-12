"""P4-A：编排内核四表（runs / run_steps / run_events / budget_ledger）。

设计依据 [ADR-0034](../../../docs/adr/0034-p4-orchestration-kernel.md) D2；
恢复语义原则来自已采纳的 ADR-0026（PG 为恢复唯一真相、同事务事件、lease/fencing、预算账本）。

与 ORM（app/db/models/runs.py）逐列对齐；枚举统一 VARCHAR(32) + CHECK（enum_column 约定）。
约束名、索引名与 ADR D2 登记名一致，测试按名断言。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261012_1120_p4_runs_kernel"
down_revision: str | None = "20261005_1200_p3_blocks_anchor"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enum(name: str, *values: str) -> sa.Enum:
    """与 app/db/base.py::enum_column 等价：VARCHAR(32) + CHECK，落库存 value。"""
    return sa.Enum(
        *values,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=32,
    )


def upgrade() -> None:
    op.create_table(
        "runs",
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "trace_id",
            sa.String(128),
            nullable=True,
            comment="对齐 P1；恢复时绑定原 run 的观测上下文",
        ),
        sa.Column(
            "kind",
            sa.Text(),
            nullable=False,
            comment="P4-A 固定 linear_audit；P4-B 扩展 due_diligence",
        ),
        sa.Column(
            "status",
            _enum("run_status", "pending", "running", "succeeded", "failed", "canceled"),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "goal",
            postgresql.JSONB(),
            nullable=True,
            comment="P4-A 建列且 CHECK 为 NULL（OQ7 已拍板）；goal_lock 在 P4-B 生效",
        ),
        sa.Column(
            "execution_config",
            postgresql.JSONB(),
            nullable=False,
            comment="创建时冻结：内核/动作注册表版本、lease 参数与有限重试策略；恢复用原版本",
        ),
        sa.Column(
            "budget_limits",
            postgresql.JSONB(),
            nullable=False,
            comment="tokens/tool_calls/replans 三维非负整数上限；创建后不可静默修改",
        ),
        sa.Column(
            "budget_snapshot",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="可重建的三维 spent/reserved/available；真相为固定上限 + ledger",
        ),
        sa.Column(
            "lease_owner",
            sa.Text(),
            nullable=True,
            comment="含进程实例身份，不能只用可复用的 PID",
        ),
        sa.Column(
            "lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="未领取时 NULL；过期边界为数据库时间 <=",
        ),
        sa.Column(
            "fencing_token",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
            comment="首次领取/接管 +1，不因 heartbeat 增加",
        ),
        sa.Column(
            "event_seq",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
            comment="同事务递增的分配器，事件从 1 起始；= max(event_id) = count(*)",
        ),
        sa.Column(
            "cancel_requested_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="持久取消意图；未清理在途动作时不提前宣称 canceled",
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="仅 run 终态设置",
        ),
        # lease 扫描器：服务未领取/过期 run
        sa.Index("ix_runs_status_lease_expires_at", "status", "lease_expires_at"),
        sa.CheckConstraint(
            "(lease_owner IS NULL) = (lease_expires_at IS NULL)",
            name="lease_owner_expires_pair",
        ),
        sa.CheckConstraint("fencing_token >= 0", name="fencing_token_nonneg"),
        sa.CheckConstraint("event_seq >= 0", name="event_seq_nonneg"),
        sa.CheckConstraint(
            "jsonb_typeof(budget_limits) = 'object'"
            " AND budget_limits ? 'tokens'"
            " AND budget_limits ? 'tool_calls'"
            " AND budget_limits ? 'replans'"
            " AND (budget_limits->>'tokens') ~ '^[0-9]+$'"
            " AND (budget_limits->>'tool_calls') ~ '^[0-9]+$'"
            " AND (budget_limits->>'replans') ~ '^[0-9]+$'",
            name="budget_limits_dims",
        ),
        sa.CheckConstraint("goal IS NULL", name="goal_null"),
    )
    op.create_table(
        "run_steps",
        sa.Column(
            "step_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="P4-A 应用不提供 run 删除入口；CASCADE 仅为级联清理",
        ),
        sa.Column(
            "step_seq",
            sa.Integer(),
            nullable=False,
            comment="执行顺序从 0 起始，重试不改；不参与动作身份",
        ),
        sa.Column("logical_step_id", sa.Text(), nullable=False, comment="计划内稳定身份"),
        sa.Column(
            "operation",
            sa.Text(),
            nullable=False,
            comment="注册动作及其版本；恢复不能换成新版本实现",
        ),
        sa.Column(
            "canonical_args",
            postgresql.JSONB(),
            nullable=False,
            comment="可恢复的完整业务参数：文档范围、解析版本、影响调用含义的配置；凭据用引用",
        ),
        sa.Column(
            "canonicalization_version",
            sa.String(64),
            nullable=False,
            comment="参数规范化协议版本：Decimal 字符串、键顺序、缺失/null 与 Unicode 规则",
        ),
        sa.Column(
            "canonical_args_sha256",
            sa.String(64),
            nullable=False,
            comment="对保存参数按登记协议重算 hash；不一致则拒绝执行",
        ),
        sa.Column(
            "status",
            _enum(
                "run_step_status",
                "pending",
                "running",
                "succeeded",
                "failed",
                "unknown",
                "denied",
            ),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "attempt",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
            comment="当前执行尝试，重试调度时 +1；历史尝试写事件，不覆盖历史记录",
        ),
        sa.Column(
            "result",
            postgresql.JSONB(),
            nullable=True,
            comment="步骤结果（可含 request_id/幂等键/结果定位）",
        ),
        sa.Column("receipt", postgresql.JSONB(), nullable=True, comment="供应商对账回执"),
        sa.Column("error", sa.Text(), nullable=True, comment="脱敏诊断"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="当前尝试时间；历史在事件中保留",
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="当前尝试时间；历史在事件中保留",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["runs.run_id"], ondelete="CASCADE", name="fk_run_steps_run_id_runs"
        ),
        # 稳定动作键：不含 attempt —— 同一动作被物化成多行即违约
        sa.UniqueConstraint(
            "run_id",
            "logical_step_id",
            "operation",
            "canonical_args_sha256",
            name="uq_run_steps_action",
        ),
        sa.UniqueConstraint("run_id", "step_seq", name="uq_run_steps_run_id_step_seq"),
        sa.CheckConstraint("step_seq >= 0", name="step_seq_nonneg"),
        sa.CheckConstraint("attempt >= 1", name="attempt_min1"),
    )
    op.create_table(
        "run_events",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_id", sa.BigInteger(), primary_key=True, comment="从 1 起连续"),
        sa.Column(
            "type",
            sa.Text(),
            nullable=False,
            comment="run/步骤/尝试/预算/恢复决策等明确类型",
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            nullable=False,
            comment=(
                "持久 run/trace/动作/尝试身份、迁移前后状态、结果摘要与 ledger ref；公共输出脱敏"
            ),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["runs.run_id"], ondelete="CASCADE", name="fk_run_events_run_id_runs"
        ),
    )
    op.create_table(
        "budget_ledger",
        sa.Column(
            "entry_id",
            sa.BigInteger(),
            primary_key=True,
            autoincrement=True,
            comment="跨 run 顺序不作为业务身份",
        ),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="不级联删除账本；授权管理/迁移另行处理",
        ),
        sa.Column(
            "dimension",
            _enum("budget_dimension", "tokens", "tool_calls", "replans"),
            nullable=False,
        ),
        sa.Column("op", _enum("budget_ledger_op", "reserve", "settle", "release"), nullable=False),
        sa.Column(
            "amount",
            sa.Numeric(),
            nullable=False,
            comment="非负整数；NaN/Infinity 由 numeric 类型本身拒绝，小数由 CHECK 拒绝",
        ),
        sa.Column(
            "detail",
            postgresql.JSONB(),
            nullable=True,
            comment=(
                "tokens 行带 model/provider/usage_schema_version；reserve/release 不编造实际拆分"
            ),
        ),
        sa.Column(
            "ref",
            sa.Text(),
            nullable=False,
            comment=(
                "调用前生成并保存的预留身份，绑定 step_id + attempt + call_id；"
                "回执后补不能作唯一身份"
            ),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["run_id"], ["runs.run_id"], name="fk_budget_ledger_run_id_runs"),
        sa.UniqueConstraint(
            "run_id", "ref", "dimension", "op", name="uq_budget_ledger_run_ref_dimension_op"
        ),
        sa.Index("ix_budget_ledger_run_id_dimension", "run_id", "dimension"),
        sa.CheckConstraint("amount >= 0", name="amount_nonneg"),
        sa.CheckConstraint("amount = trunc(amount)", name="amount_integer"),
    )


def downgrade() -> None:
    # 账本不级联删除，但整表回退时与四表一起下线；P4-A 无生产数据。
    op.drop_table("budget_ledger")
    op.drop_table("run_events")
    op.drop_table("run_steps")
    op.drop_table("runs")
