"""重排通道（`app/rerank/`，P3 两段检索的第二段）。

- `client.py`：候选文档 → 按查询重排（OpenAI 兼容风格 `/rerank`，带重试与契约校验）

选型依据见 `docs/reviews/2026-09-20-p3-reranker-ab.md`（四模型两真实案例 A/B）。
与 `app/embed/` 的分工：向量化决定候选集从哪来（摄取期），重排决定候选集内谁排前面
（检索期）；"候选集里没有答案片"归 `app/embed/store.py` 的 `nearest_chunks` 管，
不归这里。
"""

from __future__ import annotations

from app.rerank.client import (
    RerankClient,
    RerankItem,
    get_rerank,
    get_rerank_or_none,
    init_rerank,
    reset_rerank,
)

__all__ = [
    "RerankClient",
    "RerankItem",
    "get_rerank",
    "get_rerank_or_none",
    "init_rerank",
    "reset_rerank",
]
