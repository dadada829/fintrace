"""版面块切分（ADR-0018）：把解析结果切成 `blocks` 表的版面块。

两条路径，规则都来自真实样本实测（探针结论见模块尾部的"实测依据"）：

## HTML 路径（`html_blocks`）

SEC 申报的 HTML **几乎没有标题标签**（实测 AAPL/MSFT 的 h1~h6 数量为 0，
JD 20-F 只有 h5），文本分布：AAPL 85% 直含在 `div`、MSFT 81% 在 `p`。
因此规则是：

- `p` → 段落；`h1~h6` → 标题（带层级，JD 的 h5 也能进标题树）
- **`div` 边界即段落边界**（AAPL 的段落形态就是 div 直含文本）
- `<table>` → 一个 table 块（内容在 `tables`/`table_cells`，块内文字抑制；
  嵌套表各得一个块）
- `<img>` → figure 块；`script`/`style`/`ix:header`（含 `ix:hidden`）内容整体抑制
- **不产 header/footer 块**：HTML 没有页的概念，页眉页脚是 PDF 特有形态

## PDF 路径（`pdf_page_blocks`）

`page.get_text("dict")` 的版式块 + `find_tables` 的表格区域，按 (y0, x0)
排序得阅读顺序：

- 图片块 → figure；文字块中心落在表格区域 → 抑制（表格块按区域另发）
- **页眉/页脚**：整块落在页高前/后 8% 区域内（`y1 ≤ 0.08h` / `y0 ≥ 0.92h`）
- **标题**：最大字号 ≥ 1.25×全页字号中位数，或整块加粗且 ≤100 字符——
  实测 Apple PDF 的正文标题（`Supply of Components`）与正文字号相同
  （都是 9.0），字号阈值只对封面/大标题有效，正文中标题大多落在 para

## 已知限制（v1，都不装作没有）

- HTML 标题树只能覆盖带 heading 标签的申报（实测仅 JD 的 h5）；AAPL/MSFT
  的 `parent_block_id` 将为 NULL——段落标题在源里就是普通 div 文本，
  v1 不做"猜标题"的启发式（宁缺勿错，与表头探测同一原则）。
- PDF 表格区域以 find_tables 的 bbox 为准——它误报/漏报时块分类跟着错。
- 单位换算、段落合并（同段跨页）不属于本层。
"""

from __future__ import annotations

import statistics
from html.parser import HTMLParser

from app.ingest.models import BBox, BlockData, BlockKind
from app.ingest.normalize import normalize_text

# 页眉/页脚区域：整块落在页高前/后 8% 内
_HEADER_ZONE = 0.08
_FOOTER_ZONE = 0.92
# 标题字号阈值：≥ 全页字号中位数 × 1.25（实测 Apple 正文 9.0、封面 17.0）
_TITLE_RATIO = 1.25
# 加粗短行也视为标题（span flags 的 bit 4 = bold）
_BOLD_FLAG = 16
_BOLD_TITLE_MAX_CHARS = 100

_BOUNDARY_TAGS = frozenset({"div", "li", "blockquote", "section", "article"})


# ---------------------------------------------------------------------------
# HTML 路径
# ---------------------------------------------------------------------------


class HtmlBlockCollector(HTMLParser):
    """把 HTML 流切成版面块。规则见模块 docstring。

    公开（而不是 `_` 私有）是为了 `app/ingest/html_pass.py` 的单遍扫描驱动器
    能把同一个事件流同时喂给它与表格收集器（2026-09-21 优化审查 O-01）。
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[BlockData] = []
        self._buf: list[str] = []
        self._mode: str | None = None  # None | "para" | "title"
        self._level: int | None = None
        self._table_depth = 0
        self._table_ordinal = 0
        self._suppress = 0  # script/style 内容整体抑制

    def _emit(self, kind: BlockKind, *, text: str = "", level: int | None = None) -> None:
        self.blocks.append(
            BlockData(
                block_type=kind,
                order_index=len(self.blocks),
                text=text,
                heading_level=level,
            )
        )

    def _flush(self) -> None:
        text = normalize_text(" ".join(self._buf))
        self._buf = []
        if not text:
            return
        if self._mode == "title":
            self._emit(BlockKind.TITLE, text=text, level=self._level)
        else:
            self._emit(BlockKind.PARA, text=text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._suppress += 1
            return
        if tag in ("ix:header", "ix:hidden"):
            # Inline XBRL 的隐藏头部（display:none）：DEI 事实（ix:hidden）与
            # context/unit 定义（ix:resources，在 </ix:hidden> 之后、</ix:header>
            # 之前）。实测 AAPL 10-K 只抑制 ix:hidden 会漏掉后半段，剩 13k 字符的
            # 'iso4217:USD xbrli:shares …' 垃圾段落；必须把 ix:header 整体抑制
            # （它是超集）。计数式抑制对两层嵌套天然正确：header +1、hidden +1、
            # hidden -1、header -1，中间的 ix:resources 不动计数。
            # 畸形源（未闭合）会一路抑制下去——EDGAR 申报是机器生成的良构 XML，
            # 实际风险可忽略，不值得为此加状态机。
            self._suppress += 1
            return
        if self._suppress:
            return
        if tag == "table":
            self._flush()
            self._table_depth += 1
            self._mode = None
            self._emit(BlockKind.TABLE)
            self.blocks[-1].source_table_ordinal = self._table_ordinal
            self._table_ordinal += 1
            return
        if self._table_depth:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush()
            self._mode = "title"
            self._level = int(tag[1])
        elif tag == "p":
            self._flush()
            self._mode = "para"
        elif tag in _BOUNDARY_TAGS:
            self._flush()
        elif tag == "br":
            self._buf.append(" ")
        elif tag == "img":
            self._flush()
            self._emit(BlockKind.FIGURE)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "ix:header", "ix:hidden"):
            self._suppress = max(0, self._suppress - 1)
            return
        if self._suppress:
            return
        if tag == "table":
            self._table_depth = max(0, self._table_depth - 1)
            self._mode = None
            return
        if self._table_depth:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._mode == "title":
            self._flush()
            self._mode = None
            self._level = None
        elif tag == "p" and self._mode == "para":
            self._flush()
            self._mode = None
        elif tag in _BOUNDARY_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._suppress or self._table_depth:
            return
        self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def html_blocks(html: str) -> list[BlockData]:
    """HTML → 版面块（page_no/bbox 为 None：HTML 源没有页与坐标的概念）。

    只关心版面块时用它；同时要表格与版面块（生产路径）请走
    `app/ingest/html_pass.extract_tables_and_blocks` —— 那是单遍解析。
    """
    collector = HtmlBlockCollector()
    collector.feed(html)
    collector.close()
    return collector.blocks


# ---------------------------------------------------------------------------
# PDF 路径
# ---------------------------------------------------------------------------


def pdf_page_blocks(
    page_dict: dict,
    table_bboxes: list[BBox],
    *,
    page_no: int,
    page_height: float,
    table_ordinals: list[int] | None = None,
) -> list[BlockData]:
    """一页的版式 dict（`page.get_text("dict")`）+ 表格区域 → 版面块。

    文本块中心落在任一表格区域内 → 抑制（内容已在 `table_cells`）；
    表格区域本身各发一个 table 块。最终按 (y0, x0) 排序 = 阅读顺序。
    """
    text_entries: list[tuple[float, float, str, float, bool, BBox]] = []
    figures: list[tuple[float, float, BBox]] = []
    body_sizes: list[float] = []
    for block in page_dict.get("blocks", []):
        bbox = BBox(*[float(v) for v in block["bbox"]])
        if block.get("type") == 1:
            figures.append((bbox.y0, bbox.x0, bbox))
            continue
        spans = [s for line in block.get("lines", []) for s in line.get("spans", [])]
        text = normalize_text(" ".join(s["text"] for s in spans))
        if not text:
            continue
        max_size = max((s["size"] for s in spans), default=0.0)
        bold = bool(spans) and all(s.get("flags", 0) & _BOLD_FLAG for s in spans)
        body_sizes.extend(s["size"] for s in spans)
        text_entries.append((bbox.y0, bbox.x0, text, max_size, bold, bbox))

    body_size = statistics.median(body_sizes) if body_sizes else 0.0

    classified: list[tuple[float, float, BlockData]] = []
    for y0, x0, bbox in figures:
        classified.append((y0, x0, BlockData(BlockKind.FIGURE, 0, bbox=bbox, page_no=page_no)))
    for y0, x0, text, max_size, bold, bbox in text_entries:
        center_y = (bbox.y0 + bbox.y1) / 2
        center_x = (bbox.x0 + bbox.x1) / 2
        if any(tb.x0 <= center_x <= tb.x1 and tb.y0 <= center_y <= tb.y1 for tb in table_bboxes):
            continue  # 表格区域内的文字块 → 内容在 table_cells，跳过
        if bbox.y1 <= _HEADER_ZONE * page_height:
            kind, level = BlockKind.HEADER, None
        elif bbox.y0 >= _FOOTER_ZONE * page_height:
            kind, level = BlockKind.FOOTER, None
        elif (body_size and max_size >= body_size * _TITLE_RATIO) or (
            bold and len(text) <= _BOLD_TITLE_MAX_CHARS
        ):
            # 两条标题规则：字号 ≥ 全页中位数 ×1.25，或加粗短行（阈值见常量注释）
            kind, level = BlockKind.TITLE, 1
        else:
            kind, level = BlockKind.PARA, None
        classified.append(
            (y0, x0, BlockData(kind, 0, bbox=bbox, text=text, page_no=page_no, heading_level=level))
        )
    for index, tb in enumerate(table_bboxes):
        ordinal = table_ordinals[index] if table_ordinals is not None else None
        classified.append(
            (
                tb.y0,
                tb.x0,
                BlockData(
                    BlockKind.TABLE, 0, bbox=tb, page_no=page_no, source_table_ordinal=ordinal
                ),
            )
        )

    classified.sort(key=lambda e: (e[0], e[1]))
    return [
        BlockData(
            block_type=data.block_type,
            order_index=order,
            bbox=data.bbox,
            text=data.text,
            page_no=page_no,
            heading_level=data.heading_level,
            source_table_ordinal=data.source_table_ordinal,
        )
        for order, (_, _, data) in enumerate(classified)
    ]


__all__ = ["HtmlBlockCollector", "html_blocks", "pdf_page_blocks"]
