"""文本切片 golden 测试（ADR-0017 text 片：标题链上下文 + 字数边界）。

断言是**逐字**的——模板即契约，改措辞 = text 片全量重建。
"""

from __future__ import annotations

from app.chunking import MAX_CHARS, text_chunks
from app.ingest.models import BlockData, BlockKind


def _title(text: str, level: int) -> BlockData:
    return BlockData(BlockKind.TITLE, 0, text=text, heading_level=level)


def _para(text: str, order: int) -> BlockData:
    return BlockData(BlockKind.PARA, order, text=text)


class TestSectionPath:
    def test_title_becomes_context_prefix(self):
        blocks = [_title("Item 7. MD&A", 1), _para("第一段。", 1), _para("第二段。", 2)]
        chunks = text_chunks(blocks)
        assert len(chunks) == 1
        assert chunks[0].text == "Item 7. MD&A：第一段。 第二段。"
        assert chunks[0].section_path == ("Item 7. MD&A",)
        assert (chunks[0].first_block, chunks[0].last_block) == (1, 2)

    def test_nested_titles_form_path(self):
        blocks = [
            _title("Item 7", 1),
            _title("Liquidity", 2),
            _para("正文。", 2),
        ]
        chunks = text_chunks(blocks)
        assert chunks[0].text == "Item 7 / Liquidity：正文。"
        assert chunks[0].section_path == ("Item 7", "Liquidity")

    def test_same_level_title_pops_previous(self):
        """同级新标题弹出旧标题——链上不能残留平级旧节。"""
        blocks = [
            _title("Section A", 1),
            _para("A 的正文。", 1),
            _title("Section B", 1),
            _para("B 的正文。", 2),
        ]
        chunks = text_chunks(blocks)
        assert chunks[0].section_path == ("Section A",)
        assert chunks[1].section_path == ("Section B",)
        assert chunks[1].text == "Section B：B 的正文。"


class TestBoundaries:
    def test_title_starts_new_chunk_even_when_buffer_small(self):
        blocks = [
            _title("A", 1),
            _para("甲段。", 1),
            _title("B", 1),
            _para("乙段。", 2),
        ]
        chunks = text_chunks(blocks)
        assert [c.section_path for c in chunks] == [("A",), ("B",)]

    def test_max_chars_flushes_before_oversized_para(self):
        """缓冲超限：下一段开新片，而不是把所有段落糊成一大片。"""
        long_a = "甲" * 600
        long_b = "乙" * 600
        blocks = [_title("T", 1), _para(long_a, 1), _para(long_b, 2)]
        chunks = text_chunks(blocks)
        assert len(chunks) == 2
        assert chunks[0].text == f"T：{long_a}"
        assert chunks[1].text == f"T：{long_b}"

    def test_single_oversized_para_is_kept_intact(self):
        """单段超限独立成片、不硬切——保住句子完整（MAX 只是目标值）。"""
        huge = "字" * (MAX_CHARS + 100)
        blocks = [_para(huge, 0)]
        chunks = text_chunks(blocks)
        assert len(chunks) == 1
        assert chunks[0].text == huge


class TestNoiseFiltering:
    def test_non_para_blocks_are_skipped(self):
        """table/figure/header/footer 不进 text 片（内容各有归属或是噪声）。"""
        blocks = [
            BlockData(BlockKind.TABLE, 0, text=""),
            BlockData(BlockKind.FIGURE, 1, text=""),
            BlockData(BlockKind.HEADER, 2, text="页眉"),
            BlockData(BlockKind.FOOTER, 3, text="页脚"),
            _para("正文。", 4),
        ]
        chunks = text_chunks(blocks)
        assert len(chunks) == 1 and chunks[0].text == "正文。"

    def test_empty_blocks_produce_nothing(self):
        assert text_chunks([]) == []
        assert text_chunks([BlockData(BlockKind.TABLE, 0, text="")]) == []
