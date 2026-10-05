"""P3 HTML 源锚点落地测试（ADR-0029 §3 / F-05；2026-10-05）。

两层：单测用**真实 SEC 样本**验证生产收集器输出的锚点（非空/唯一/可
重放/与 build_block_rows 一致），不连库；集成测在隔离 schema 验证迁移
双向执行（模式同 test_facts_migration_integration.py，不降级开发库）。
"""

from __future__ import annotations

import uuid
from pathlib import Path

from app.ingest.layout import HtmlBlockCollector, html_blocks
from app.ingest.models import BlockKind
from app.ingest.store import build_block_rows

_SAMPLE = Path(__file__).parents[1] / "var/samples/html/aapl-10k.htm"


def _collect(html: str) -> list:
    collector = HtmlBlockCollector()
    collector.feed(html)
    collector.close()
    return collector.blocks


class TestAnchorOnRealSample:
    def test_anchors_present_unique_replayable(self) -> None:
        html = _SAMPLE.read_text(encoding="utf-8", errors="replace")
        blocks = _collect(html)
        narrative = [b for b in blocks if b.block_type is not BlockKind.TABLE]
        assert blocks and narrative
        # ① 非空
        assert all(block.source_anchor for block in blocks)
        # ② 文档内唯一
        anchors = [block.source_anchor for block in blocks]
        assert len(set(anchors)) == len(anchors)
        # ③ 可重放：第二遍逐字一致
        replay = _collect(html)
        assert [b.source_anchor for b in replay] == anchors
        assert [b.text for b in replay] == [b.text for b in blocks]
        # ④ 锚点与 order_index 同构（运行时映射 = 构造顺序一一对应）
        assert [b.order_index for b in blocks] == list(range(len(blocks)))

    def test_build_block_rows_carries_anchor(self) -> None:
        html = "<html><body><div><p>第一段。</p><p>第二段。</p></div></body></html>"
        rows = build_block_rows(html_blocks(html), doc_id=uuid.uuid4())
        assert rows, "应有 narrative 块"
        assert all(row["source_anchor"] for row in rows)
        assert len({row["source_anchor"] for row in rows}) == len(rows)


class TestAnchorExactness:
    def test_synthetic_structure_exact_anchors(self) -> None:
        html = "<html><body><div><p>a</p><p>b</p></div></body></html>"
        blocks = html_blocks(html)
        assert [b.source_anchor for b in blocks] == [
            "html[1]>body[1]>div[1]>p[1]#1",
            "html[1]>body[1]>div[1]>p[2]#1",
        ]

    def test_same_chain_multiple_emits_disambiguated(self) -> None:
        # img 的 FIGURE 与同链后续文本同链 —— 链内发射序号消歧
        html = "<html><body><div>文字<img src='x.png'/>更多文字</div></body></html>"
        blocks = html_blocks(html)
        anchors = [b.source_anchor for b in blocks]
        assert all(anchor is not None for anchor in anchors)
        non_null = [anchor for anchor in anchors if anchor is not None]
        assert len(set(non_null)) == len(non_null)  # 同链多块也被消歧
        assert all("#" in anchor for anchor in non_null)

    def test_pdf_block_data_defaults_to_none(self) -> None:
        from app.ingest.models import BlockData

        block = BlockData(block_type=BlockKind.PARA, order_index=0, text="x")
        assert block.source_anchor is None  # PDF 路径不产锚点
