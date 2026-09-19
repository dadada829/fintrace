"""切片层：把摄取产物切成可检索的 chunk（P1）。

当前已实现（ADR-0017 已采纳的 row_qi 配方，见 tables.py）：
- `chunk_table`：表格 → 行片 + intro 片（全部确定性代码，无 LLM）

待实现：
- `text_chunk`：段落文本切片——输入是 blocks（版面块切分尚未实现）
- 与 chunks / chunk_embeddings / chunk_fts 表的落库（L2 迁移未建）

切片即契约：模板措辞的任何改动 = chunks 全量重建 + 重跑 P3 评测基线，
golden 测试（tests/test_chunking_tables.py）会拦住无意的改动。
"""

from __future__ import annotations

from app.chunking.tables import ChunkType, TableChunk, chunk_table

__all__ = ["ChunkType", "TableChunk", "chunk_table"]
