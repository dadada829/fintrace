"""文本切片：按标题树 + 字数边界把版面段落切成 `text` 片（ADR-0017）。

输入是 layout 层的版面块（`BlockData` 列表），规则：

1. **只有 PARA 块产文本**——title 是边界与上下文，table/figure/header/footer
   的内容各有归属（table_cells / 无文本 / 噪声），不进 text 片。
2. **标题即边界**：遇到标题先落盘当前缓冲，再更新标题链（栈语义，
   层级与 `heading_level` 一致，与 store 的 `parent_block_id` 推导同构）。
3. **字数边界**：缓冲累计超过 `MAX_CHARS` 后，下一段落开新片
   （`MAX_CHARS = 800`，约等于 500~800 token 的常见 RAG 片长上限；
   单段超限时独立成片不硬切，保住句子完整）。
4. **自包含**：片首带上标题链（`H1 / H2：正文…`）——embedding 看不到
   邻近片，与表格片带段落前缀是同一原则（ADR-0017）。

格式与选型评测同源（`scripts/p1_chunk_eval.py` 的 row_qi 实验把 text 片
作为对照基线）；**模板即契约**：改措辞 = text 片全量重建，golden 测试钉死。
"""

from __future__ import annotations

from dataclasses import dataclass

from app.ingest.models import BlockData, BlockKind

# 单片正文的目标字数上限（中文字符≈token 的量级估算）
MAX_CHARS = 800


@dataclass(frozen=True)
class TextChunk:
    """一个文本切片。`section_path` 为标题链（可空——文首无标题的段落）。

    `first_block` / `last_block` 是本片覆盖的版面块 `order_index` 范围，
    供后续"小块检索、大块喂模型"（small-to-big）的扩展使用。
    """

    text: str
    section_path: tuple[str, ...]
    first_block: int
    last_block: int


def text_chunks(blocks: list[BlockData], *, max_chars: int = MAX_CHARS) -> list[TextChunk]:
    """版面块 → text 片。只消费 PARA（正文）与 TITLE（边界+上下文）。"""
    chunks: list[TextChunk] = []
    buf: list[str] = []
    buf_start = buf_end = 0
    total = 0
    stack: list[tuple[int, str]] = []   # (层级, 标题文本)

    def flush() -> None:
        nonlocal buf, total
        if not buf:
            return
        path = tuple(title for _, title in stack)
        prefix = f"{' / '.join(path)}：" if path else ""
        chunks.append(
            TextChunk(
                text=f"{prefix}{' '.join(buf)}",
                section_path=path,
                first_block=buf_start,
                last_block=buf_end,
            )
        )
        buf = []
        total = 0

    for block in blocks:
        if block.block_type is BlockKind.TITLE and block.heading_level is not None:
            flush()
            while stack and stack[-1][0] >= block.heading_level:
                stack.pop()
            stack.append((block.heading_level, block.text))
            continue
        if block.block_type is not BlockKind.PARA or not block.text:
            continue
        if total + len(block.text) > max_chars and buf:
            flush()
            buf_start = block.order_index
        if not buf:
            buf_start = block.order_index
        buf.append(block.text)
        buf_end = block.order_index
        total += len(block.text)
    flush()
    return chunks


__all__ = ["MAX_CHARS", "TextChunk", "text_chunks"]
