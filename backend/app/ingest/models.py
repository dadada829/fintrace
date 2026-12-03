"""摄取层的数据结构（ADR-0008 要求的"可替换接口层"）。

为什么单独定义这一层：PyMuPDF 是 AGPL，若未来要闭源分发必须能整体替换。
所以 `parser.py` 对外只暴露本文件的结构，**不把 pymupdf / fitz 的类型泄漏到
业务代码**。替换实现时只要这些结构不变，上层无感。

关于 `TableData.grid` 的选择（重要，决定了内存与查询语义）：

矩阵用 `list[list[str | None]]` 而不是"每格一个对象"：
- 真实的 500 页年报实测可达 12 万单元格（JPMorgan），每格一个 pydantic 对象
  会带来上百 MB 的额外开销，而我们只需要"文本 + 位置"
- 单元格的**行/列合并**用单独的 `spans` 稀疏字典表达（只有锚点格有条目）

三种"空"必须区分清楚，否则下游无法判断"表格是否缺数据"：

| 表示 | 含义 | 落库为 |
|---|---|---|
| `None` | 该位置**被合并覆盖**（物理上属于锚点格） | `value_type = covered` |
| `""` | 源表里这一格**确实为空** | `value_type = empty` |
| 非空字符串 | 真实文本 | 按内容判定 number/text/date/percent |

这就是 ADR-0012 里 `covered` 与 `empty` 必须区分的原因 —— 实测发现
HTML 报表里存在大量**排版占位列**（Apple 利润表 18 列里只有 7 列有内容），
把它们与"数据缺失"混为一谈会让质量判定完全失真。
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from app.ingest.normalize import parse_number

# 抽取质量闸门的阈值（ADR-0014）。**这是政策值，不是魔法数字**：
# 实测真实财务表的数字占比在 20%~57%，而被误识别的正文/占位块在 2%~5%，
# 取两者之间留出余量。改动它必须同步改 ADR-0014 的表格。
MIN_NUMERIC_RATIO = 0.15


class CellKind(StrEnum):
    """单元格的逻辑类型。

    `covered` 与 `empty` 必须区分（见模块 docstring 的三态表格）。
    """

    NUMBER = "number"
    TEXT = "text"
    DATE = "date"
    PERCENT = "percent"
    EMPTY = "empty"
    COVERED = "covered"


class SourceKind(StrEnum):
    """文档来源类型 —— 决定走哪条抽取路径（ADR-0014）。

    判据是"有没有可解析的表格结构"，不是文件扩展名：
    一份 `.htm` 申报与一份 `.pdf` 年报的区别，本质是前者带结构、后者只有版式。
    """

    HTML_FILING = "html_filing"  # 结构化申报源（SEC 10-K / 20-F）→ 主路径
    NATIVE_PDF = "native_pdf"  # 原生 PDF（A 股 / 港股年报）→ 回退路径
    SCANNED_PDF = "scanned_pdf"  # 含扫描页，经显式 OCR 识别的回退路径
    UNKNOWN = "unknown"


class Extractor(StrEnum):
    """实际使用的抽取器。落库到 `tables.extractor`。

    必须记录：主路径与回退路径的质量差异显著（实测三大表命中 14~15/15 vs 0/5），
    指标统计与回归必须能按来源区分，否则低质量数据会污染整体数字。
    """

    HTML_TABLE = "html_table"
    HTML_TEXT = "html_text"
    PDF_LINES = "pdf_lines"
    PDF_TEXT = "pdf_text"
    RAPIDOCR = "rapidocr"


class StatementKind(StrEnum):
    """财务报表分类。落库到 `tables.statement_kind`。

    为什么需要它：实测表头深度**无法单靠行结构推断** —— 封面页、目录页会被
    误判成 4~6 级表头的"表"。必须先按语义锚点定位到已知报表，再在表内定表头
    （见 ADR-0012 的语义澄清第 3 条）。
    """

    BALANCE_SHEET = "balance_sheet"
    INCOME_STATEMENT = "income_statement"
    CASH_FLOW = "cash_flow"
    OTHER = "other"


class BlockKind(StrEnum):
    """版面块类型。落库到 `blocks.block_type`（ARCHITECTURE §5.3 的七类）。

    切分阶段按它决定"哪些块进入检索"：`header` / `footer` 是页眉页脚噪声，
    `figure` 只有图注可检索，`table` 的正文交给 `tables` 而不是块文本。
    """

    TITLE = "title"
    PARA = "para"
    TABLE = "table"
    FIGURE = "figure"
    FOOTNOTE = "footnote"
    HEADER = "header"
    FOOTER = "footer"


@dataclass(frozen=True)
class BBox:
    """矩形坐标（PDF 点单位，原点左上）。

    存在意义是"引用高亮"：任意单元格都要能反查到一处坐标供前端画框，
    所以被合并覆盖的格也要带上锚点格的 bbox（见 TableData.iter_cells）。
    """

    x0: float
    y0: float
    x1: float
    y1: float

    def as_list(self) -> list[float]:
        return [self.x0, self.y0, self.x1, self.y1]

    @property
    def area(self) -> float:
        return max(0.0, self.x1 - self.x0) * max(0.0, self.y1 - self.y0)


@dataclass
class ExtractQuality:
    """抽取质量标志（ADR-0014 的硬约束）。

    **为什么必须有**：`find_tables()` 的失败是静默的 —— 它总会返回"表"，
    只是切错了（实测把行背景斑马纹当列分隔线，Apple 资产负债表被切成 34 列）。
    没有这组指标的下游会把脏数据当事实。

    阈值见模块级 `MIN_NUMERIC_RATIO`。
    """

    is_rectangular: bool = True
    numeric_ratio: float = 0.0
    anchor_hits: tuple[str, ...] = ()
    # 源结构不规整、由抽取层补齐成矩形时为 True（见 TableData.padded）。
    # 它让"展开后是矩形"恢复成可审计的信号：没有它，补齐会把源结构的参差
    # 静默抹平，is_rectangular 永远为 True。
    # 刻意**不**参与 is_low_quality 判定：轻微参差（补一两个格）不该把整张表
    # 拦在指标抽取之外；是否降级由下游按 extractor + 该标记复核。
    padded: bool = False
    source_fragments: tuple[dict[str, Any], ...] = ()
    extraction_parameters: dict[str, str | int] = field(default_factory=dict)

    @property
    def is_low_quality(self) -> bool:
        """是否应被排除在指标抽取之外（ADR-0014：照常入库但标记）。"""
        return (not self.is_rectangular) or self.numeric_ratio < MIN_NUMERIC_RATIO

    @property
    def needs_review(self) -> bool:
        """P1 表级闸门：密度下限或可证实的源词碎裂都要求复核。

        P2 仍逐行验证完整标签和数值，不因一处页脚碎裂丢弃已验证的其他行。
        """
        return self.is_low_quality or bool(self.source_fragments)

    @property
    def rejection_reasons(self) -> list[str]:
        reasons = []
        if not self.is_rectangular:
            reasons.append("non_rectangular")
        if self.numeric_ratio < MIN_NUMERIC_RATIO:
            reasons.append(f"numeric_ratio_below_{MIN_NUMERIC_RATIO}")
        if self.source_fragments:
            reasons.append("source_word_fragment")
        return reasons

    def as_dict(self) -> dict[str, Any]:
        """落库为 `tables.extract_quality`（jsonb）。"""
        result: dict[str, Any] = {
            "is_rectangular": self.is_rectangular,
            "numeric_ratio": round(self.numeric_ratio, 4),
            "anchor_hits": list(self.anchor_hits),
            "is_low_quality": self.is_low_quality,
            "padded": self.padded,
            "needs_review": self.needs_review,
            "rejection_reasons": self.rejection_reasons,
            "source_fragments": list(self.source_fragments),
        }
        if self.extraction_parameters:
            result["extraction_parameters"] = dict(self.extraction_parameters)
        return result


@dataclass
class InlineSourceEvidence:
    """ADR-0069 原始来源证据；采集不等于通过附注资格判断。"""

    schema_version: str = "inline-source-v1"
    source_sha256: str = ""
    cells: dict[tuple[int, int], list[dict[str, Any]]] = field(default_factory=dict)
    contexts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    units: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    scope_context: dict[str, Any] | None = None


@dataclass
class TableData:
    """一张逻辑表（跨页合并后）。

    `grid` 的行列是**展开后的矩形矩阵**（ADR-0012 语义澄清第 1 条）：
    被合并覆盖的位置存 `None`，锚点格存文本并在 `spans` 里登记跨度。
    这样"取逻辑坐标 (r,c) 的值"是一次下标访问，而不是范围查询。
    """

    grid: list[list[str | None]]
    # (row, col) -> (row_span, col_span)，只记录跨度 > 1 的锚点格
    spans: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    # 单元格 bbox，(row, col) -> BBox；仅锚点格有条目（被覆盖格取锚点格的）
    cell_bboxes: dict[tuple[int, int], BBox] = field(default_factory=dict)
    # 归一化**改写过的**格子的原文，{(row, col): 原文}（稀疏）
    #
    # 为什么需要它：`grid` 存的是归一化后的文本，而 ADR-0012 要求 `raw_text` 保真 ——
    # 弯引号那条教训（`stockholders’ equity` 匹配不上）就是靠"原文 vs 归一化文本"
    # 的对照才复现出来的。全量存两份会让 12 万格的表内存翻倍（见模块 docstring），
    # 所以只记不同的那些：**相同的格子，原文就等于归一化文本**。
    raw_overrides: dict[tuple[int, int], str] = field(default_factory=dict)
    title: str | None = None
    page_no: int | None = None
    preceding_statement_page: int | None = None
    # 该表在**源文档**中的序号（0 起）。
    # 存在意义：结构化申报源没有 PDF 坐标，高亮只能靠"表序号 + (row, col)
    # + 原始 HTML"，这个序号就是那个寻址键。PDF 路径下它也用于跨页合并排错。
    ordinal: int = 0
    # 跨页表的页码列表；单页表为 [page_no]
    pages: list[int] = field(default_factory=list)
    # 逻辑行到原始页的映射。一个逻辑行可跨多个页；每个元素是该行涉及的
    # 页码集合。HTML 源没有页，因此保持为空。
    row_pages: list[list[int]] = field(default_factory=list)
    # 逻辑行在原始页上的包围框。索引与 row_pages 对齐；跨页行可有多个 bbox，
    # 顺序与对应页码一致。解析器无法提供坐标时使用 None。
    row_bboxes: list[list[BBox | None]] = field(default_factory=list)
    header_rows: int = 0
    statement_kind: StatementKind = StatementKind.OTHER
    extractor: Extractor = Extractor.HTML_TABLE
    quality: ExtractQuality = field(default_factory=ExtractQuality)
    # 源 HTML 行长不齐、由 _pad_to_rectangle 补齐成矩形时为 True。
    # 落库时经由 ExtractQuality.padded 进入 extract_quality（补齐会把
    # is_rectangular 抹成 True，这个字段是"源结构本就参差"的唯一证据）。
    padded: bool = False
    # 口径来源（由 normalize 层识别）
    unit: str | None = None
    scale: int | None = None
    currency: str | None = None
    period_hint: str | None = None
    # 明确的中国季报期末，或 DEI 财年末＋完整年度 context 证明的公历年报期末。
    # 后者用于多层英文季度表头；缺少财年日历证明时不按 Q1/Q4 猜季度日期。
    filing_period_end: date | None = None
    # 单位来源（F-06）：`"table"` = 表自有（表头/单位行），`"inherited"` =
    # `apply_unit_inheritance` 从阅读顺序上更早的声明补来的。默认 "table"：
    # 解析产出时就带着自己单位的表是常态，只有被继承填值的表才改这个标记。
    # 抽取层把它带进 `FactCandidate.unit_source`，落库后参与冲突消解降权。
    # （此前 committer 用 confidence<0.8 反推，月份兜底与单位继承被混成一个数。）
    unit_source: str = "table"
    # PDF 原始文字坐标提供的列标签，与被切碎的表格网格分开保存。
    period_labels: dict[int, str] = field(default_factory=dict)
    note_reference_columns: set[int] = field(default_factory=set)
    invalid_period_columns: set[int] = field(default_factory=set)
    numeric_column_edges: dict[int, float] = field(default_factory=dict)
    label_column: int = 0
    table_bbox: BBox | None = None
    row_origins: list[dict[str, object]] = field(default_factory=list)
    context_error: str | None = None
    source_authority: str = "unknown"
    cell_unit_refs: dict[tuple[int, int], str] = field(default_factory=dict)
    cell_context_refs: dict[tuple[int, int], str] = field(default_factory=dict)
    # context 中的轴／成员原始 QName；逐格保留，不能用发行人 CIK 代替报告范围。
    cell_dimensions: dict[tuple[int, int], tuple[tuple[str, str], ...]] = field(
        default_factory=dict
    )
    cell_periods: dict[tuple[int, int], tuple[str, str | None]] = field(default_factory=dict)
    cell_currencies: dict[tuple[int, int], str] = field(default_factory=dict)
    cell_concepts: dict[tuple[int, int], str] = field(default_factory=dict)
    inline_source_evidence: InlineSourceEvidence | None = None
    source_fragments: list[dict[str, Any]] = field(default_factory=list)
    # 原页完整金额词元证明的括号修复；原格文本仍由 raw_overrides 保留。
    numeric_cell_repairs: list[dict[str, Any]] = field(default_factory=list)
    clipped_label_rows: set[int] = field(default_factory=set)

    @property
    def n_rows(self) -> int:
        return len(self.grid)

    @property
    def n_cols(self) -> int:
        return max((len(r) for r in self.grid), default=0)

    def numeric_column_counts(self) -> list[int]:
        """每列含**数值**的单元格数（判据与质量闸门同源：`parse_number`）。

        这是"哪几列是数据列"的精确答案：实测 aapl 利润表 18 列里只有
        `[3, 4, 9, 10, 15, 16]` 有数字，其余是标签列与排版占位列。
        """
        counts = [0] * self.n_cols
        for row in self.grid:
            for col, cell in enumerate(row):
                if cell is not None and parse_number(cell) is not None:
                    counts[col] += 1
        return counts

    def data_col_range(self) -> tuple[int, int]:
        """**数值列**范围 `[start, end)`，用于落库 `data_col_start/end`。

        为什么不是"有内容的列"（第一版的做法）：实测 aapl 利润表 18 列里，
        有内容的列是 `[0, 3, 4, 9, 10, 15, 16]`（含标签列与排版占位列），取首尾得到
        `(0, 18)` —— 而它的**数值列**是 `[3, 4, 9, 10, 15, 16]`，取首尾是 `(3, 17)`。
        ADR-0012 引入这个字段的初衷是"下游取第 2 个数值列时不会落到空列"，
        按内容取首尾做不到（它把标签列也算进来，同时又把中间的空列算进范围）。

        没有数值列的表返回 `(0, 0)`（语义：无数据列），调用方据此判定
        "这张表没有可抽取的数字"。**逐列选数值列**请用 `numeric_column_counts()`，
        它才是"哪几列是数据列"的精确答案（范围只给首尾，跨不过中间的空列）。
        """
        filled = [index for index, count in enumerate(self.numeric_column_counts()) if count > 0]
        if not filled:
            return 0, 0
        return filled[0], filled[-1] + 1

    def iter_cells(self) -> Iterator[tuple[int, int, str | None, int, int, BBox | None]]:
        """产出行/列/文本/跨度/bbox，供落库 `table_cells` 使用。

        产出六元组 `(row_idx, col_idx, text, row_span, col_span, bbox)`：
        - `text is None` → 该格被合并覆盖（落库 `value_type=covered`）
        - `text == ""`   → 源表该格为空（落库 `value_type=empty`）
        - 被覆盖格的 bbox 取**锚点格**的坐标，保证任何格都能反查到一处坐标

        为什么不在这里直接构造 ORM 对象：解析层不该依赖 db 层（ADR-0008 的
        可替换接口约定），落库由 repository 负责。

        `n_cols` 在行循环外取一次：它是 `max(len(r) for r in grid)`，写在循环里
        会随行数二次放大（O(行数²)）。
        """
        n_cols = self.n_cols
        for row_idx, row in enumerate(self.grid):
            for col_idx in range(n_cols):
                text = row[col_idx] if col_idx < len(row) else None
                row_span, col_span = self.spans.get((row_idx, col_idx), (1, 1))
                bbox = self.cell_bboxes.get((row_idx, col_idx))
                if bbox is None and text is None:
                    bbox = self._anchor_bbox_of(row_idx, col_idx)
                yield row_idx, col_idx, text, row_span, col_span, bbox

    def raw_text_at(self, row_idx: int, col_idx: int) -> str | None:
        """该格的**原文**（落库 `table_cells.raw_text`）。

        归一化改写过的格取 `raw_overrides` 里的原文，其余格原文与归一化文本相同。
        被合并覆盖的格是 `None`（没有自己的文本）。
        """
        row = self.grid[row_idx] if row_idx < len(self.grid) else []
        text = row[col_idx] if col_idx < len(row) else None
        if text is None:
            return None
        return self.raw_overrides.get((row_idx, col_idx), text)

    def _anchor_bbox_of(self, row_idx: int, col_idx: int) -> BBox | None:
        """找一个覆盖 (row_idx, col_idx) 的锚点格，返回它的 bbox。

        先短路：只有 PDF 路径会填 `cell_bboxes`（HTML 路径没有坐标，见模块 docstring），
        而没有 bbox 时下面那次全 span 扫描的结果**必然是 None**。实测一份真实年报
        （GS 10-K，493 表 / 68,532 格）在 HTML 路径上触发 32,869 次这种注定无果的扫描
        （2026-09-21 优化审查 O-02）—— 短路把它降为一次字典真值判断。
        """
        if not self.cell_bboxes:
            return None
        for (anchor_r, anchor_c), (row_span, col_span) in self.spans.items():
            if (
                anchor_r <= row_idx < anchor_r + row_span
                and anchor_c <= col_idx < anchor_c + col_span
            ):
                return self.cell_bboxes.get((anchor_r, anchor_c))
        return None


@dataclass
class BlockData:
    """版面块。`bbox` 与阅读顺序供切片与高亮使用。

    `heading_level`：标题块的层级（h1~h6 → 1~6；PDF 标题恒为 1），
    非标题块为 None——`parent_block_id` 的标题树由它在落库时推导。

    `source_anchor`：HTML 路径的可重放源锚点（完整元素链 + 链内发射序号，
    2026-10-05，ADR-0029 §3）；PDF 路径恒为 None（定位走 page+bbox+引文
    哈希）。`order_index` 会随 layout 重构漂移，锚点不会。
    """

    block_type: BlockKind
    order_index: int
    bbox: BBox | None = None
    text: str = ""
    page_no: int | None = None
    heading_level: int | None = None
    source_table_ordinal: int | None = None
    source_anchor: str | None = None


@dataclass
class PageData:
    """一页的抽取结果。"""

    page_no: int
    width: float = 0.0
    height: float = 0.0
    text: str = ""
    text_layer_ok: bool = True
    blocks: list[BlockData] = field(default_factory=list)
    tables: list[TableData] = field(default_factory=list)


@dataclass
class ParseResult:
    """一次文档解析的完整结果 —— `parser.py` 的对外返回类型。

    `warnings` 刻意保留：抽取过程中的降级（例如"结构化源里没找到表，
    退回 PDF 路径"）必须留痕，否则"质量为什么低"永远查不出来。
    """

    source_kind: SourceKind
    # 实际使用的抽取器。None = 来源未知（UNKNOWN 分支）——
    # 落库 documents.extractor 可空正是为它准备的，写 html_table 是在撒谎
    extractor: Extractor | None = None
    pages: list[PageData] = field(default_factory=list)
    blocks: list[BlockData] = field(default_factory=list)  # 版面块（layout 层产出）
    warnings: list[str] = field(default_factory=list)

    @property
    def tables(self) -> list[TableData]:
        return [table for page in self.pages for table in page.tables]

    def low_quality_tables(self) -> list[TableData]:
        """被质量闸门拦下的表（入库但不参与指标抽取）。"""
        return [table for table in self.tables if table.quality.is_low_quality]


__all__ = [
    "MIN_NUMERIC_RATIO",
    "BBox",
    "BlockData",
    "BlockKind",
    "CellKind",
    "ExtractQuality",
    "Extractor",
    "PageData",
    "ParseResult",
    "SourceKind",
    "StatementKind",
    "TableData",
]
