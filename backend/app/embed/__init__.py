"""向量化通道（`app/embed/`，ARCHITECTURE §4）。

- `client.py`：文本 → 向量（OpenAI 兼容 API，带重试与维度校验）
- `store.py` ：向量 → `chunk_embeddings`（幂等 upsert、待向量化查询、KNN 原语）

这里只 re-export 客户端：`store` 需要 SQLAlchemy 会话，让 `import app.embed`
去拖上 SQLAlchemy 没必要 —— 需要落库的调用方显式 `from app.embed.store import ...`，
读代码时能一眼看出"这处在写库"。
"""

from __future__ import annotations

from app.embed.client import (
    EMBEDDING_DIM,
    EmbeddingClient,
    EmbeddingResult,
    get_embedding,
    get_embedding_or_none,
    init_embedding,
    reset_embedding,
)

__all__ = [
    "EMBEDDING_DIM",
    "EmbeddingClient",
    "EmbeddingResult",
    "get_embedding",
    "get_embedding_or_none",
    "init_embedding",
    "reset_embedding",
]
