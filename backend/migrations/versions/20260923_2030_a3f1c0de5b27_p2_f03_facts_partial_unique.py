"""p2_f03_facts_partial_unique

Revision ID: a3f1c0de5b27
Revises: feb081462c5b
Create Date: 2026-09-23 20:30:00.000000

F-03（2026-09-23 审查修复）：`uq_facts_identity` 从**全表唯一约束**改为
**部分唯一索引**（`WHERE superseded_by IS NULL`）。

背景：ADR-0021 §4 的版本链（更正公告场景）要求同一身份同时存在旧行
（`superseded_by` 指向新行）与新行。全表唯一约束下，插入新行的那一刻就与
旧行身份相同 → `UniqueViolationError`（审查探针实测），版本链的写入路径
根本不存在，`query_facts(include_superseded=True)` 对真实数据是死参数。

部分索引让"被取代的旧事实"不参与唯一性，"当前有效值"仍严格唯一 ——
冲突消解（Committer 规则 3）与读侧过滤（`superseded_by IS NULL`）语义不变。

downgrade 注意：若表里已有 superseded 链（同身份多行），恢复全表唯一约束会
失败 —— 那是数据层面在提醒"先处理版本链再降级"，属于预期的 fail-loud。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3f1c0de5b27"
down_revision: str | None = "feb081462c5b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 身份六列：与 app/db/models/facts.py 的 Index 定义保持一致（改一处要改两处，
# alembic check 会抓漂移）。
_IDENTITY_COLUMNS = [
    "entity_id",
    "metric_code",
    "period_end",
    "scope",
    "unit",
    "scale",
]


def upgrade() -> None:
    # 约束名与索引名在 PG 共享命名空间：drop 约束会连它的底层索引一起去掉，
    # 名字随即释放，新的部分索引沿用同一个名字（读 SQL / 看 EXPLAIN 的人
    # 不用重新认识一个新标识）。
    op.drop_constraint("uq_facts_identity", "facts", type_="unique")
    op.create_index(
        "uq_facts_identity",
        "facts",
        _IDENTITY_COLUMNS,
        unique=True,
        postgresql_where=sa.text("superseded_by IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_facts_identity", table_name="facts")
    op.create_unique_constraint("uq_facts_identity", "facts", _IDENTITY_COLUMNS)
