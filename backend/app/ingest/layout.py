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

- 图片块 → figure；原生 PDF 按文字 span 中心剔除表内文字（表格块按区域另发）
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

# 无结束标签的元素（源锚点栈不成对维护它们；HTMLParser 对自闭合写法
# <br/> 会合成 start+end 两次调用，进这里即被跳过）
_VOID_TAGS = frozenset({"br", "img", "hr", "meta", "link", "input", "source"})


# ---------------------------------------------------------------------------
# HTML 路径
# ---------------------------------------------------------------------------


class HtmlBlockCollector(HTMLParser):
    """把 HTML 流切成版面块。规则见模块 docstring。

    公开（而不是 `_` 私有）是为了 `app/ingest/html_pass.py` 的单遍扫描驱动器
    能把同一个事件流同时喂给它与表格收集器（2026-09-21 优化审查 O-01）。

    `source_anchor`（2026-10-05，ADR-0029 §3 / F-05）：每个块的**可重放
    源锚点** = 完整元素链 + 链内发射序号（`html[1]>body[1]>div[2]>p[7]#3`）。
    可重放性与文档内唯一性由 11 份真实 SEC 样本实测（见
    docs/reviews/2026-10-05-p3-html-anchor-probe.md）；`order_index` 会随
    layout 重构漂移，锚点不会——HTML narrative 的 gold 定位符以它运行时侧
    的身份（PDF 块恒为 NULL：定位走 page+bbox+引文哈希）。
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
        # 源锚点状态：元素栈（tag + 同级序号）、每层子元素计数、链内发射计数
        self._path: list[tuple[str, int]] = []
        self._child_counts: list[dict[str, int]] = [{}]
        self._chain_emits: dict[str, int] = {}

    def _next_anchor(self) -> str:
        """当前开链的可重放锚点（完整链 + 链内发射序号）。

        完整链不能截断：深层嵌套下不同祖先的尾层相同（实测 baba 截断到
        末 6 层时 1393/1839 唯一）。链内序号消歧同链多块（img 的 FIGURE
        与随后文本同链）。
        """
        chain = ">".join(f"{tag}[{ordinal}]" for tag, ordinal in self._path)
        emission = self._chain_emits.get(chain, 0) + 1
        self._chain_emits[chain] = emission
        return f"{chain}#{emission}"

    def _pop_to_tag(self, tag: str) -> None:
        for index in range(len(self._path) - 1, -1, -1):
            if self._path[index][0] == tag:
                del self._path[index:]
                del self._child_counts[index + 1 :]
                return

    def _emit(self, kind: BlockKind, *, text: str = "", level: int | None = None) -> None:
        self.blocks.append(
            BlockData(
                block_type=kind,
                order_index=len(self.blocks),
                text=text,
                heading_level=level,
                source_anchor=self._next_anchor(),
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
        # 元素栈维护先于生产逻辑：被 flush 的文本归属**当前**开链（DOM 语义）。
        # 全部非 void 标签都入栈（含被抑制/表格内的），成对 endtag 保证平衡；
        # 畸形源的未闭合标签由 _pop_to_tag 就近截断，仍确定性。
        if tag not in _VOID_TAGS:
            counts = self._child_counts[-1]
            ordinal = counts.get(tag, 0) + 1
            counts[tag] = ordinal
            self._path.append((tag, ordinal))
            self._child_counts.append({})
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
            # 表格收集器仍为隐藏区域中的真实 table 分配序号。这里不发射
            # 隐藏块，但必须同步消耗序号，否则后续正文会绑定到另一张表。
            if tag == "table":
                self._table_ordinal += 1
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
        # 生产逻辑先跑、栈后出：被 flush/emit 的块必须归属**当前开链**
        # （顺序反了会丢元素——实测 </p> 的文本块锚到 div 上）。
        # 栈维护无条件：starttag 无条件下推，endtag 必须无条件出栈，
        # 否则抑制区/表格内的标签只进不出，链随即失衡（探针实测教训）。
        closing = tag in ("script", "style", "ix:header", "ix:hidden")
        if closing:
            self._suppress = max(0, self._suppress - 1)
        elif not self._suppress:
            if tag == "table":
                self._table_depth = max(0, self._table_depth - 1)
                self._mode = None
            elif self._table_depth:
                pass
            elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._mode == "title":
                self._flush()
                self._mode = None
                self._level = None
            elif tag == "p" and self._mode == "para":
                self._flush()
                self._mode = None
            elif tag in _BOUNDARY_TAGS:
                self._flush()
        if tag not in _VOID_TAGS:
            self._pop_to_tag(tag)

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
    precise_table_text: bool = False,
) -> list[BlockData]:
    """一页的版式 dict（`page.get_text("dict")`）+ 表格区域 → 版面块。

    有表格的页可按 span 剔除表内文字并保留跨表格边界的段落。
    其他调用按文本块中心剔除。表格各发一个 table 块，按 (y0, x0) 排序。
    """
    text_entries: list[tuple[float, float, str, float, bool, BBox]] = []
    figures: list[tuple[float, float, BBox]] = []
    body_sizes: list[float] = []
    blocks = page_dict.get("blocks", [])
    if precise_table_text and table_bboxes:
        blocks = _outside_table_spans(blocks, table_bboxes)
    for block in blocks:
        bbox = BBox(*[float(v) for v in block["bbox"]])
        if block.get("type") == 1:
            figures.append((bbox.y0, bbox.x0, bbox))
            continue
        spans = [s for line in block.get("lines", []) for s in line.get("spans", [])]
        # PostgreSQL text cannot represent a PDF NUL glyph. Keep a visible
        # unknown character so adjacent digits never become a different amount.
        text = normalize_text(" ".join(s["text"] for s in spans).replace("\x00", "\ufffd"))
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
        if not precise_table_text and any(
            tb.x0 <= center_x <= tb.x1 and tb.y0 <= center_y <= tb.y1 for tb in table_bboxes
        ):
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


def _outside_table_spans(blocks: list[dict], regions: list[BBox]) -> list[dict]:
    """混合块逐 span 排除真实表格，只恢复表外连续文本，避免丢字和重复。

    原生 PDF 的一个 block 可能同时包含财务表与其后的正文。仅测 block 中心
    会把两者一起抑制或一起释放；按原 span 坐标拆分连续片段。
    """
    output = []
    for block in blocks:
        if block.get("type") == 1:
            output.append(block)
            continue
        x0, y0, x1, y1 = block["bbox"]
        if not any(x0 <= t.x1 and t.x0 <= x1 and y0 <= t.y1 and t.y0 <= y1 for t in regions):
            output.append(block)
            continue
        spans: list[dict] = []

        def flush(current: list[dict]) -> None:
            if not current:
                return
            boxes = [s["bbox"] for s in current]
            output.append(
                {
                    "type": 0,
                    "bbox": [
                        min(b[0] for b in boxes),
                        min(b[1] for b in boxes),
                        max(b[2] for b in boxes),
                        max(b[3] for b in boxes),
                    ],
                    "lines": [{"spans": list(current)}],
                }
            )
            current.clear()

        for line in block.get("lines", []):
            for span in line.get("spans", []):
                x0, y0, x1, y1 = span["bbox"]
                if any(
                    t.x0 <= (x0 + x1) / 2 <= t.x1 and t.y0 <= (y0 + y1) / 2 <= t.y1 for t in regions
                ):
                    flush(spans)
                else:
                    spans.append(span)
        flush(spans)
    return output


__all__ = ["HtmlBlockCollector", "html_blocks", "pdf_page_blocks"]
