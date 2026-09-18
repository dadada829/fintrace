"""P0 基线：启用扩展 + 建立 dynamic_config 表。

为什么扩展要在迁移里建而不是只靠 docker-entrypoint-initdb.d：
initdb 脚本**只在数据卷为空时执行一次**。已经有数据卷的开发机/CI 不会重跑，
于是"新同学拉下来能跑、老同学拉下来报 extension does not exist"。
放进迁移后，扩展的创建与版本绑定，任何环境执行 `alembic upgrade head` 都能补齐。

pgvector 在 P2/P3 才会真正使用（chunk_embeddings），这里先建好，
避免后续迁移需要处理"扩展不存在"的时序问题。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250917_1200_p0_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ---- 扩展 ----
    # vector   : 向量检索（P3 混合检索的向量通道）
    # pg_trgm  : 三元组模糊匹配，用于指标别名/正文的降级召回
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # ---- dynamic_config ----
    op.create_table(
        "dynamic_config",
        sa.Column(
            "key",
            sa.String(length=200),
            primary_key=True,
            comment="点号路径，如 logging.level",
        ),
        sa.Column(
            "value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="JSON 值（标量或对象）",
        ),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
            comment="每次修改自增",
        ),
        sa.Column("updated_by", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_dynamic_config_is_active",
        "dynamic_config",
        ["is_active"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_dynamic_config_is_active", table_name="dynamic_config")
    op.drop_table("dynamic_config")
    # 扩展不删除：可能已被其他库对象使用，且删除是破坏性操作。
    # 迁移的 downgrade 应该能安全回退 schema，而不是顺手做危险动作。
