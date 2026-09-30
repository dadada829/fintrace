"""L2 检索层：`chunk_embeddings` 表（切片向量）。

与 `chunks` 是**一对一**（ARCHITECTURE 的 ER 图：`chunks ||--o| chunk_embeddings`）：
一个切片在当前模型下只有一条向量，所以主键就是 `chunk_id` —— "这个切片有没有向量"
是一次主键查找，"重算向量"是一次 upsert，不需要额外的唯一约束或状态列。

三处必须一致的数字：本文件的列类型 = `app/embed/client.py` 的 `EMBEDDING_DIM`
= `config.yaml` 的 `embedding.dim` = 迁移里的 `Vector(1024)`。

维度只有一个**代码内**来源（本文件从客户端模块 import 常量），迁移则**必须**写
字面量：迁移要能在模型继续演进之后照旧跑起来，不能依赖会变的代码（迁移基本纪律，
同 L1/L2 的其余迁移）。所以"迁移与模型是否等价"靠 `alembic check` 实测，
"三处数字是否一致"靠测试钉死（tests/test_embedding_client.py）。

为什么要 `model` 列（而不是"反正只有 bge-m3"）：换模型后必须能分辨"哪些向量是
新模型产的"，否则重建只能盲删全表；而"维度对了但模型不同"的污染是看不出来的
（检索质量下降但没有任何报错）。`created_at` 在 upsert 时刷新，表示"这条向量
是什么时候算的"。

索引：HNSW + `vector_cosine_ops`。BGE-M3 的向量是归一化的，余弦距离与内积排序
等价，但显式写 cosine 让"距离算子"这件事在 schema 上可见 —— 换距离算子是要重建
索引的动作，不该藏在查询代码里。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.embed.constants import EMBEDDING_DIM


class ChunkEmbedding(Base):
    """切片向量（一行 = 一个切片在一个模型下的向量）。"""

    __tablename__ = "chunk_embeddings"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chunks.chunk_id", ondelete="CASCADE"),
        primary_key=True,
        comment="切片 ID（一对一）；切片可重建，向量跟随删除",
    )
    model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="产生该向量的模型标识；换模型 = 按此列筛选重建",
    )
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_DIM),
        nullable=False,
        comment="dense 向量（BGE-M3 1024 维，余弦距离）",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="本条向量的生成时间（upsert 时刷新）",
    )

    __table_args__ = (
        Index("ix_chunk_embeddings_model", "model"),
        # 近似最近邻索引：m / ef_construction 取 pgvector 的默认推荐值。
        # 单份年报的切片量在数万级，建索引是秒级；而**先建索引再灌数据**比
        # "灌完再建"省事（不阻塞写入路径，也不需要记着补建）。
        Index(
            "ix_chunk_embeddings_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )


__all__ = ["EMBEDDING_DIM", "ChunkEmbedding"]
