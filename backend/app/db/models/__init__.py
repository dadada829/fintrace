"""ORM 模型的导入汇总点。

Alembic 的 autogenerate 通过导入 Base.metadata 来发现表，所以新增模型
必须在这里 import 一次，否则迁移脚本会"看不到"新表。
"""

from __future__ import annotations

from app.chunking.tables import ChunkType
from app.db.base import Base
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.dynamic_config import DynamicConfig
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.models.jobs import IngestJob, JobStage, JobStatus

__all__ = [
    "Base",
    "Block",
    "Chunk",
    "ChunkEmbedding",
    "ChunkType",
    "Document",
    "DynamicConfig",
    "IngestJob",
    "JobStage",
    "JobStatus",
    "Page",
    "Table",
    "TableCell",
]
