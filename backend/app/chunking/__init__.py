"""切片层：把摄取产物切成可检索的 chunk（P1）。

当前已实现（ADR-0017 已采纳的 row_qi 配方，见 tables.py 与 text.py）：
- `chunk_table`：表格 → 行片 + intro 片（全部确定性代码，无 LLM）
- `text_chunks`：版面段落 → text 片（标题链上下文 + 字数边界，输入为 blocks）

当前向量落库已由 `app.embed.store` 写入 `chunk_embeddings`；仍待实现的是
`chunk_fts` 全文索引和 P3 检索应用服务，不能把两者合写成“向量化未实现”。

切片即契约：模板措辞的任何改动 = chunks 全量重建 + 重跑 P3 评测基线，
golden 测试（tests/test_chunking_tables.py）会拦住无意的改动。
"""

from __future__ import annotations

from app.chunking.tables import ChunkType, TableChunk, chunk_table
from app.chunking.text import MAX_CHARS, TextChunk, text_chunks

__all__ = ["MAX_CHARS", "ChunkType", "TableChunk", "TextChunk", "chunk_table", "text_chunks"]
