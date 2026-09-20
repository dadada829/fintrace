"""P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。

决策依据 [ADR-0019](../../../docs/adr/0019-embedding-via-cloud-api.md)：向量走
云端 OpenAI 兼容 embedding 服务（BGE-M3，1024 维），落库仍是 pgvector（ADR-0009）。

与 ORM（`app/db/models/chunk_embeddings.py`）必须保持一致、也**刻意不 import 它**的点
（迁移基本纪律，同 L1/L2 其余迁移）：

1. **主键 = 外键 = `chunk_id`**：与 `chunks` 一对一（ARCHITECTURE 的 ER 图
   `chunks ||--o| chunk_embeddings`）。一个切片在当前模型下只有一条向量，
   于是"有没有向量"是一次主键查找，"重算"是一次 upsert。
2. **`Vector(1024)` 写字面量**：维度来自 `EMBEDDING_DIM`，但迁移不能 import 会变的
   代码 —— 等价性由 `alembic check` 实测，维度一致性由测试钉死。
3. **HNSW 索引在 `upgrade` 里一次建好**（`vector_cosine_ops`，m=16/ef_construction=64）：
   pgvector 允许空表建 HNSW，先建索引之后灌数据不必再回来补建。

`downgrade` 删表：向量是**可重建层**（由 chunks 重算即可），无"保留数据"的回退语义。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "20260920_1200_chunk_embeddings"
down_revision: str | None = "20260920_1000_p1_chunk_type_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 与 app/embed/client.py 的 EMBEDDING_DIM / config.yaml 的 embedding.dim 是同一个数字
_EMBEDDING_DIM = 1024


def upgrade() -> None:
    op.create_table(
        "chunk_embeddings",
        sa.Column(
            "chunk_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            comment="切片 ID（一对一）；切片可重建，向量跟随删除",
        ),
        sa.Column(
            "model",
            sa.String(length=100),
            nullable=False,
            comment="产生该向量的模型标识；换模型 = 按此列筛选重建",
        ),
        sa.Column(
            "embedding",
            Vector(_EMBEDDING_DIM),
            nullable=False,
            comment="dense 向量（BGE-M3 1024 维，余弦距离）",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="本条向量的生成时间（upsert 时刷新）",
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["chunks.chunk_id"],
            name="fk_chunk_embeddings_chunk_id_chunks",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_chunk_embeddings_model", "chunk_embeddings", ["model"])
    op.create_index(
        "ix_chunk_embeddings_embedding_hnsw",
        "chunk_embeddings",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_chunk_embeddings_embedding_hnsw", table_name="chunk_embeddings")
    op.drop_index("ix_chunk_embeddings_model", table_name="chunk_embeddings")
    op.drop_table("chunk_embeddings")
