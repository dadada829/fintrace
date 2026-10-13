"""P4-A 审查修复：账本 amount 排除非有限值 + canonicalization_version 改 Text

ADR-0034 D2 对 `budget_ledger.amount` 的要求是「CHECK **排除 NaN/Infinity**、要求
amount >= 0 且 amount = trunc(amount)」。前两条在 PG 14 之前靠 numeric 类型本身成立，
但 **PG 14+ 的 numeric 支持 NaN 与 Infinity**，且实测（PG 16.15）：

    'NaN'::numeric >= 0                  → true
    'NaN'::numeric = trunc('NaN')        → true
    'Infinity'::numeric                  → 可正常入库

于是原有的 `amount_nonneg` + `amount_integer` 两条 CHECK 挡不住毒值。NaN 进账本后
`SUM()` 变 NaN、`outstanding > 0` 对 NaN 恒真，该 ref 永不闭合 —— `mark_step_succeeded`
永久抛「存在未闭合预留」、run 永不 succeeded。因此本迁移显式补一条非有限值排除。

同时把 `run_steps.canonicalization_version` 从 VARCHAR(64) 改回 ADR D2 登记的 `text`
（同表 logical_step_id/operation/error 都是 text；64 字符上限没有意义）。

并给 `runs.execution_config` 补 DB 级形状 CHECK：ADR D2「JSON schema 校验三维上限和
**冻结配置**」的后半句此前只落实在应用层 create_run，绕过它的写入（运维脚本、P4-B
resume）可以落一个残缺配置，而恢复恰恰要按原版本执行。

Revision ID: 20261013_1330_p4_ledger_finite
Revises: 20261012_1120_p4_runs_kernel
Create Date: 2026-10-13 13:30:00

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20261013_1330_p4_ledger_finite"
down_revision: str | None = "20261012_1120_p4_runs_kernel"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# 非有限值排除：PG 14+ 的 numeric 支持 NaN/Infinity，且 >= 0 与 = trunc() 都拦不住
_AMOUNT_FINITE_SQL = (
    "amount NOT IN ('NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric)"
)
# 冻结配置形状：必须是对象且带动作注册表版本（恢复按原版本执行的依据）
_EXECUTION_CONFIG_SQL = (
    "jsonb_typeof(execution_config) = 'object'"
    " AND execution_config ? 'action_registry_version'"
)


def upgrade() -> None:
    # 1) 账本金额排除 NaN/Infinity（新约束需 create，不能用 replace —— 原约束仍有效）
    op.create_check_constraint("amount_finite", "budget_ledger", sa.text(_AMOUNT_FINITE_SQL))
    # 2) canonicalization_version：VARCHAR(64) → text（对齐 ADR D2 登记值）
    op.alter_column(
        "run_steps",
        "canonicalization_version",
        existing_type=sa.VARCHAR(length=64),
        type_=sa.Text(),
        existing_comment="参数规范化协议版本：Decimal 字符串、键顺序、缺失/null 与 Unicode 规则",
        existing_nullable=False,
    )
    # 3) 冻结配置的 DB 级形状校验
    op.create_check_constraint("execution_config_shape", "runs", sa.text(_EXECUTION_CONFIG_SQL))
    # 4) 修正 amount 列注释：原注释声称"NaN/Infinity 由 numeric 类型本身拒绝"，
    #    该前提在 PG 14+ 不成立，留着就是虚假的安全感。
    op.alter_column(
        "budget_ledger",
        "amount",
        existing_type=sa.NUMERIC(),
        comment=(
            "非负整数；NaN/Infinity 在 PG 14+ 的 numeric 里是合法值且 >= 0 为真，"
            "必须由 CHECK 显式排除；小数同样由 CHECK 拒绝"
        ),
        existing_comment="非负整数；NaN/Infinity 由 numeric 类型本身拒绝，小数由 CHECK 拒绝",
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "budget_ledger",
        "amount",
        existing_type=sa.NUMERIC(),
        comment="非负整数；NaN/Infinity 由 numeric 类型本身拒绝，小数由 CHECK 拒绝",
        existing_comment=(
            "非负整数；NaN/Infinity 在 PG 14+ 的 numeric 里是合法值且 >= 0 为真，"
            "必须由 CHECK 显式排除；小数同样由 CHECK 拒绝"
        ),
        existing_nullable=False,
    )
    op.drop_constraint("execution_config_shape", "runs", type_="check")
    op.alter_column(
        "run_steps",
        "canonicalization_version",
        existing_type=sa.Text(),
        type_=sa.VARCHAR(length=64),
        existing_comment="参数规范化协议版本：Decimal 字符串、键顺序、缺失/null 与 Unicode 规则",
        existing_nullable=False,
    )
    op.drop_constraint("amount_finite", "budget_ledger", type_="check")
