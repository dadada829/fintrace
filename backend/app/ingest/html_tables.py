"""结构化表格抽取：解析申报文件（HTML）里的 `<table>` 结构。

这是 ADR-0014 的**主路径**。实测（5 份真实年报 × 1530 页）：
- 三大表定位命中 **14~15/15**（PDF `find_tables` 为 0/5）
- 全 5 份共 4.9 秒（PDF 路径单份就要 1~5 分钟）

## 两条硬要求（第一版没做对，导致锚点全部匹配失败）

| 属性 | 正确处理 | 错误做法的后果 |
|---|---|---|
| `colspan=n` | 首格放文本、**其余补 `None`** | 重复填文本 → `ASSETS:` 被填满 12 格、长文本被撕裂 |
| `rowspan=n` | 该格文本**向下继承** n-1 行 | 忽略 → 列号错位，数值落到错误的列 |

修正后 Apple 资产负债表还原为干净的 42×12 矩阵，且
`Total assets 359,241 = Total liabilities + equity 359,241` 校验通过 ——
这个等式成立才说明列对齐是对的（rowspan 处理错则数值会落错列）。

`spans` 与文本矩阵**同时**产出：矩阵给检索/计算用（矩形、可直接下标访问），
`spans` 保留原始合并结构（ADR-0012 语义澄清第 1 条要求两种视图都在）。

## 已知限制（不装作没有）

1. HTML 申报文件**没有 PDF 坐标**，所以本 provider 产出的 `TableData`
   `cell_bboxes` / `page_no` 为空（`bbox=None`）。高亮的替代方案是
   "表序号（`ordinal`）+ (row, col) + 原始 HTML"。这条已记入
   [TODO.md](../../../TODO.md)，不要在 P1 验收时当作"已支持坐标级高亮"。
2. **嵌套表**：内层表独立成表，栈上保存并恢复外层行与 rowspan 状态。
   外层宿主格保留自己的文本；内层内容只进入内层表，不重复塞进宿主格。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from app.ingest.inline_evidence import InlineEvidenceCollector
from app.ingest.models import Extractor, TableData
from app.ingest.normalize import normalize_text

# HTML 里用于**布局**的单格表极多（SEC 申报里常占 80%+），它们不是数据表。
# 用"至少 2 行 × 2 列"作为最低门槛，更精细的判定交给质量闸门（quality.py），
# 而不是在这里堆启发式 —— 门槛太聪明会把真实的小表也筛掉。
MIN_ROWS = 2
MIN_COLS = 2


@dataclass
class _RawTable:
    """解析出的原始表：矩阵 + 合并信息 + 归一化改写记录。"""

    ordinal: int = 0
    rows: list[list[str | None]] = field(default_factory=list)
    # (row, col) -> (row_span, col_span)，只记跨度 > 1 的锚点格
    spans: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    # 归一化**改写过的**格子的原文，{(row, col): 原文}（稀疏，见 TableData.raw_overrides）
    raw_overrides: dict[tuple[int, int], str] = field(default_factory=dict)
    # 是否发生过程序性补齐（说明源结构不规整），交给质量闸门标记
    padded: bool = False
    unit_refs: dict[tuple[int, int], str] = field(default_factory=dict)
    context_refs: dict[tuple[int, int], str] = field(default_factory=dict)
    concepts: dict[tuple[int, int], str] = field(default_factory=dict)
    inline_bindings: dict[tuple[int, int], list[dict[str, Any]]] = field(default_factory=dict)
    hidden_rows: set[int] = field(default_factory=set)


class TableCollector(HTMLParser):
    """把 HTML 里的表格收集成"展开后的矩形矩阵"。

    实现要点：
    - `colspan` 展开为 `[文本, None, None]`（**不是重复文本**）
    - `rowspan` 通过 `_pending` 向下继承文本，并在后续行相应列位补上
    - 嵌套表格（申报文件里常见）用栈处理：内层表独立成表，不污染外层

    公开（而不是 `_` 私有）是为了 `app/ingest/html_pass.py` 的单遍扫描驱动器
    能把同一个事件流同时喂给它与版面块收集器（2026-09-21 优化审查 O-01）。
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.inline = InlineEvidenceCollector()
        self.tables: list[_RawTable] = []
        self._stack: list[_RawTable] = []
        self._row: list[str | None] | None = None
        self._cell: list[str] | None = None
        self._colspan = 1
        self._rowspan = 1
        self._col = 0
        self._row_index = 0
        # 列号 -> (归一化文本, 被改写前的原文, 还需向下继承的行数)
        self._pending: dict[int, tuple[str | None, str | None, int]] = {}
        self._ordinal = 0
        self._parents: list[tuple] = []

    # ---- HTMLParser 回调 ----

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.inline.start(tag, attrs)
        if (
            tag.endswith(":nonfraction")
            and self.inline.fact is not None
            and self._cell is not None
            and self._stack
        ):
            self._stack[-1].inline_bindings.setdefault((self._row_index, self._col), []).append(
                self.inline.fact
            )
        attr = {name.lower(): value for name, value in attrs}
        if tag == "table":
            self._parents.append(
                (
                    self._row,
                    self._cell,
                    self._colspan,
                    self._rowspan,
                    self._col,
                    self._row_index,
                    self._pending,
                )
            )
            self._stack.append(_RawTable(ordinal=self._ordinal))
            self._ordinal += 1
            self._row = None
            self._cell = None
            self._col = 0
            self._pending = {}
            self._row_index = 0
        elif tag == "tr" and self._stack:
            self._row = []
            self._col = 0
            self._row_index = len(self._stack[-1].rows)
            if self.inline.hidden:
                self._stack[-1].hidden_rows.add(self._row_index)
            # 新行开头可能有上一行 rowspan 继承下来的格子（占据第 0 列起）
            self._emit_inherited_at_current_col()
        elif tag in ("td", "th") and self._row is not None and self._stack:
            self._cell = []
            self._colspan = _positive_int(attr.get("colspan"))
            self._rowspan = _positive_int(attr.get("rowspan"))
            # 源单元格落到"当前列"，但如果当前列已被继承格占据，
            # 必须先把它吐出来，否则源单元格会盖在继承格的位置上
            self._emit_inherited_at_current_col()
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")
        elif tag == "ix:nonfraction" and self._cell is not None and self._stack:
            at = (self._row_index, self._col)
            if attr.get("unitref"):
                self._stack[-1].unit_refs[at] = str(attr["unitref"])
            if attr.get("contextref"):
                self._stack[-1].context_refs[at] = str(attr["contextref"])
            if attr.get("name"):
                self._stack[-1].concepts[at] = str(attr["name"]).split(":")[-1]

    def handle_endtag(self, tag: str) -> None:
        self.inline.end(tag)
        if tag == "table" and self._stack:
            self.tables.append(self._stack.pop())
            (
                self._row,
                self._cell,
                self._colspan,
                self._rowspan,
                self._col,
                self._row_index,
                self._pending,
            ) = self._parents.pop()
        elif tag == "tr" and self._row is not None and self._stack:
            # 行尾仍可能有来自上一行的 rowspan：没有下一个 td 触发继承时，
            # 必须在当前列消费它，否则剩余次数不减，下一行会错位。
            # 本行新登记的 rowspan 在 _col 之前，不会被再次消费。
            self._emit_inherited_at_current_col()
            # SEC 的隐藏排版列有时在续行中省略，尾部继承列因而并不连续。
            # 保留列位并显式标记补齐，不能把继承格左移或留到下一行。
            while trailing := [col for col in self._pending if col >= self._col]:
                next_col = min(trailing)
                self._row.extend([""] * (next_col - self._col))
                self._col = next_col
                self._stack[-1].padded = True
                self._emit_inherited_at_current_col()
            self._stack[-1].rows.append(self._row)
            self._row = None
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            raw = "".join(self._cell)
            text = normalize_text(raw)
            anchor_col = self._col
            self._row.append(text)
            if raw != text:
                # 原文与归一化文本不同：记下原文（落库 raw_text 用，ADR-0012 要求保真）
                self._stack[-1].raw_overrides[(self._row_index, anchor_col)] = raw
            for _ in range(self._colspan - 1):
                self._row.append(None)
            # 跨度信息挂到锚点格上（ADR-0012：span 只写在锚点格）
            if self._colspan > 1 or self._rowspan > 1:
                self._stack[-1].spans[(self._row_index, anchor_col)] = (
                    self._rowspan,
                    self._colspan,
                )
            if self._rowspan > 1:
                # 锚点格的文本已写进本行；这里登记的是"接下来 N-1 行该列occupied"
                for offset in range(self._colspan):
                    self._pending[anchor_col + offset] = (
                        text if offset == 0 else None,
                        raw if offset == 0 and raw != text else None,
                        self._rowspan - 1,
                    )
            self._col += self._colspan
            self._cell = None

    def handle_data(self, data: str) -> None:
        self.inline.data(data)
        if self._cell is not None:
            self._cell.append(data)

    # ---- rowspan 继承 ----
    #
    # `_pending[col] = (text, raw, remaining)` 的语义是"**接下来的 remaining 行**
    # 第 col 列由这个格占据"，不包含当前行（当前行已经写过了）。
    # 第一版混淆了这两者，导致行尾又把锚点文本追加一遍 —— 行长变成 4 而矩阵是 3 列。

    def _emit_inherited_at_current_col(self) -> None:
        """把占据当前列位的继承格写进本行，并推进列号。

        用"`_col in _pending`"作为条件（精确列位），而不是"扫描所有 pending"——
        后者会在列号不匹配时静默跳过，表现为"继承的文本出现在错误的列上"。
        """
        if self._row is None or not self._stack:
            return
        while self._col in self._pending:
            text, raw, remaining = self._pending.pop(self._col)
            self._row.append(text)
            if raw is not None:
                self._stack[-1].raw_overrides[(self._row_index, self._col)] = raw
            if remaining - 1 > 0:
                self._pending[self._col] = (text, raw, remaining - 1)
            self._col += 1


def _positive_int(value: str | None) -> int:
    if value and value.strip().isdigit():
        return max(1, int(value))
    return 1


def _pad_to_rectangle(table: _RawTable) -> list[list[str | None]]:
    """把不等长的行补齐成矩形。

    补齐用 `""`（源表为空）而不是 `None`（被合并覆盖）—— 两者语义不同
    （ADR-0012 的 `empty` vs `covered`），下游与质量闸门都依赖这个区别。
    一旦发生补齐，说明源结构本身不规整：`padded` 标记会经 `TableData`
    传进 `ExtractQuality`（落库为 extract_quality.padded）——补齐会把
    is_rectangular 抹成 True，这个字段是"源结构参差"的唯一证据。
    """
    width = max((len(row) for row in table.rows), default=0)
    grid: list[list[str | None]] = []
    for row in table.rows:
        if len(row) < width:
            table.padded = True
            row = row + [""] * (width - len(row))
        grid.append(row)
    return grid


def tables_from(
    collector: TableCollector, *, min_rows: int = MIN_ROWS, min_cols: int = MIN_COLS
) -> list[TableData]:
    """把**已经喂好**的收集器转成 `TableData` 列表（过滤 + 补齐 + 序号）。

    与 `extract_tables` 拆开是为了支持单遍扫描：驱动器一次 `feed` 同时喂表格与
    版面块两个收集器，收尾时各取各的结果（2026-09-21 优化审查 O-01）。
    """
    tables: list[TableData] = []
    for raw in sorted(collector.tables, key=lambda table: table.ordinal):
        if len(raw.rows) < min_rows:
            continue
        if max((len(r) for r in raw.rows), default=0) < min_cols:
            continue
        grid = _pad_to_rectangle(raw)
        tables.append(
            TableData(
                grid=grid,
                spans=dict(raw.spans),
                raw_overrides=dict(raw.raw_overrides),
                cell_unit_refs=dict(raw.unit_refs),
                cell_context_refs=dict(raw.context_refs),
                cell_concepts=dict(raw.concepts),
                inline_source_evidence=collector.inline.evidence(raw.inline_bindings),
                extractor=Extractor.HTML_TABLE,
                # 补齐标记透传：落库时经 ExtractQuality.padded 进 extract_quality。
                # 没有它，"源结构本就参差"会被补齐抹平成 is_rectangular=True。
                padded=raw.padded,
                # HTML 无坐标：bbox/page_no 留空，高亮走 ordinal + (row, col)
                ordinal=raw.ordinal,
            )
        )
    return tables


def extract_tables(
    html: str, *, min_rows: int = MIN_ROWS, min_cols: int = MIN_COLS
) -> list[TableData]:
    """从 HTML 文本抽取所有数据表（只做"结构 → 矩阵"，不做质量判定与报表分类）。

    不做质量判定是刻意的分工：单测可以只关心矩阵还原是否正确，
    不必构造完整的 TableData；质量与分类在 quality.py / anchors.py 里做。

    只关心表格时用它；同时要表格与版面块（生产路径）请走
    `app/ingest/html_pass.extract_tables_and_blocks` —— 那是单遍解析。
    """
    collector = TableCollector()
    collector.feed(html)
    collector.close()
    return tables_from(collector, min_rows=min_rows, min_cols=min_cols)


__all__ = ["MIN_COLS", "MIN_ROWS", "TableCollector", "extract_tables", "tables_from"]
