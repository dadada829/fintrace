#!/usr/bin/env python
"""P1 前置验证：三种表格抽取路径的对比实测。

**背景**：第一轮探针（`p1_probe_tables.py`）发现 `find_tables(strategy="lines")`
在真实年报上不可用 —— 以 Apple FY2025 资产负债表那页为例，它把表切成
**34 列**且列内文字被撕裂（"Current assets" → "Crrnt" / "ue asses"）。
根因是 HTML 渲染出的行背景色（`#efefef` 斑马纹）在 PDF 里是
`height=0` 的细长矢量线段，`lines` 策略把它们当成了列分隔线。

所以要回答的问题升级为：**真实年报该走哪条抽取路径？**
本脚本对同一批样本并行跑三条路径，用可比较的指标给出结论：

  A. PDF + `find_tables(lines)`   —— PyMuPDF 原生线框识别
  B. PDF + `find_tables(text)`    —— 无边框、靠文本对齐推断
  C. HTML 表格结构解析             —— 直接读 `<table>` 的 tr/td/colspan

**判定指标**（不只看"找到多少张表"，那会奖励乱识别）：
- `tables`：识别出的表数量
- `col_p95`：列数的 95 分位 —— 异常大的列数说明表格被切碎
- `col_gini`：列数分布的不均衡度 —— 接近 0 说明每张表列数一致（正常），
  接近 1 说明列数乱跳（切碎的特征）
- `numeric_cell_ratio`：含数字的单元格占比 —— 财务表应该高
- `text_intact_ratio`：单元格文本里"完整单词"的比例 —— 切碎会显著降低
- `header_like`：首行像表头（非空且含年份/文字）的表占比

用法：
    python scripts/p1_compare_extractors.py
"""

from __future__ import annotations

import html as html_mod
import json
import re
import statistics
import sys
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "backend" / "var" / "samples"
HTML_DIR = SAMPLES / "html"
PDF_DIR = SAMPLES / "pdf"
OUT = SAMPLES / "extractor-comparison.json"

_NUM_RE = re.compile(r"^[\s$€£¥(]*[\d,]+(?:\.\d+)?[\s%)]*$")
_WORD_RE = re.compile(r"[A-Za-z]{3,}")


@dataclass
class Stats:
    """一条抽取路径在一份样本上的统计。"""

    extractor: str
    sample: str
    tables: int = 0
    cells: int = 0
    numeric_cells: int = 0
    fragmented_cells: int = 0
    col_counts: list[int] = field(default_factory=list)
    header_like: int = 0
    multirow_header: int = 0
    elapsed_s: float = 0.0
    error: str | None = None

    @property
    def numeric_ratio(self) -> float:
        return self.numeric_cells / self.cells if self.cells else 0.0

    @property
    def fragmented_ratio(self) -> float:
        return self.fragmented_cells / self.cells if self.cells else 0.0

    @property
    def col_p95(self) -> int:
        if not self.col_counts:
            return 0
        ordered = sorted(self.col_counts)
        return ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]

    @property
    def col_gini(self) -> float:
        """列数分布的不均衡度（0=完全均匀，1=极不均匀）。

        切碎的表会让列数在 3 ~ 40 之间乱跳，gini 因此显著偏高。
        比"平均列数"更能区分"少数宽表"与"普遍被切碎"。
        """
        if len(self.col_counts) < 2:
            return 0.0
        ordered = sorted(self.col_counts)
        total = sum(ordered)
        if total == 0:
            return 0.0
        n = len(ordered)
        cumulative = sum((i + 1) * v for i, v in enumerate(ordered))
        return (2 * cumulative) / (n * total) - (n + 1) / n


def _is_fragmented(cell: str) -> bool:
    """单元格文本是否像被切碎。

    判据：含 2 个以上"长度>=3 的英文词，但整格没有空格分隔"——
    真实的财务单元格要么短（数字、"Cash and cash equivalents"），
    要么正常分词的句子；被切碎的格子是 "Crrnt" / "ue asses" 这种
    单词被从中间截断的形态。这里用"含 <br> 且词数异常"近似。
    """
    if not cell:
        return False
    if "<br>" in cell:
        # 合并成一格的多行：正常（一个格子里有多行文字）
        parts = [p for p in cell.split("<br>") if p.strip()]
        return all(len(p) <= 4 for p in parts) and len(parts) >= 2
    words = _WORD_RE.findall(cell)
    return len(words) >= 2 and " " not in cell


def _record(stats: Stats, rows: list[list[str | None]]) -> None:
    """把一张表的单元格计入统计。"""
    if not rows:
        return
    n_cols = max((len(r) for r in rows), default=0)
    stats.col_counts.append(n_cols)
    header = rows[0]
    non_empty = [c for c in header if c and str(c).strip()]
    if non_empty:
        stats.header_like += 1
    if header and 0 < len(non_empty) < len(header):
        stats.multirow_header += 1
    for row in rows:
        for cell in row:
            if cell is None:
                continue
            stats.cells += 1
            text = str(cell).strip()
            if _NUM_RE.match(text):
                stats.numeric_cells += 1
            if _is_fragmented(text):
                stats.fragmented_cells += 1


def extract_pdf(key: str, *, strategy: str, layout: bool = False) -> Stats:
    import pymupdf

    if layout:
        import pymupdf.layout

        pymupdf.layout.activate()

    stats = Stats(extractor=f"pdf:{strategy}" + ("+layout" if layout else ""), sample=key)
    pdf = PDF_DIR / f"{key}.pdf"
    if not pdf.exists():
        stats.error = "PDF 不存在"
        return stats

    import time

    started = time.perf_counter()
    try:
        with pymupdf.open(pdf) as doc:
            for page in doc:
                finder = page.find_tables(strategy=strategy)
                for table in finder.tables:
                    _record(stats, table.extract())
                stats.tables += len(finder.tables)
    except Exception as exc:  # noqa: BLE001 -- 评测必须隔离单个解析器失败后继续比较
        stats.error = f"{type(exc).__name__}: {str(exc)[:120]}"
    stats.elapsed_s = time.perf_counter() - started
    return stats


class _TableGrabber(HTMLParser):
    """从 HTML 里抓表格结构（tr/td/th + colspan/rowspan）。

    **colspan / rowspan 必须展开成真正的矩形矩阵**，这是能不能落库的前提：
    - `colspan=n` → 首格放文本，其余补 `None`（**不能重复填文本**！）
    - `rowspan=n` → 该格的文本要"向下继承" n-1 行

    为什么这两条是硬要求：第一版把 colspan 展开成"重复文本"，结果
    Apple 资产负债表的 `ASSETS:` 在 12 个格里重复出现，而
    "Total liabilities and shareholders' equity" 这种跨格文本被撕裂到多列，
    导致按行文本匹配锚点全部失败。补 `None` 之后同一张表是干净的 12 列矩阵
    （标签在第 0 列、数值在第 4/10 列），这才是 `table_cells(row, col)` 能存的东西。
    """

    # 表头行判定用的数字特征
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str | None]]] = []
        self._table_stack: list[list[list[str | None]]] = []
        self._row: list[str | None] | None = None
        self._cell: list[str] | None = None
        self._colspan = 1
        self._rowspan = 1
        self._col = 0
        # 列号 -> (文本, 还需向下填充的行数)：rowspan 的向下继承
        self._pending: dict[int, tuple[str | None, int]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {name.lower(): value for name, value in attrs}
        if tag == "table":
            self._table_stack.append([])
        elif tag == "tr" and self._table_stack:
            self._row = []
            self._col = 0
            # 新行开始：先把上一行 rowspan 遗留的格子补上（在格子被处理前占位）
            self._flush_pending()
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            self._colspan = self._int_attr(attr.get("colspan"))
            self._rowspan = self._int_attr(attr.get("rowspan"))
            self._flush_pending()
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")
        elif tag == "table" and self._table_stack:
            pass

    @staticmethod
    def _int_attr(value: str | None) -> int:
        if value and value.strip().isdigit():
            return max(1, int(value))
        return 1

    def _flush_pending(self) -> None:
        """把 rowspan 遗留的格子补到当前行（文本继承 + 行数递减）。"""
        if self._row is None:
            return
        for col in sorted(self._pending):
            if col != self._col:
                continue
            text, remaining = self._pending.pop(col)
            self._row.append(text)
            if remaining - 1 > 0:
                self._pending[col] = (text, remaining - 1)
            self._col += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._table_stack:
            self.tables.append(self._table_stack.pop())
        elif tag == "tr" and self._row is not None and self._table_stack:
            # 行尾补齐尚未处理完的 rowspan 继承格
            tail = sorted(c for c in self._pending if c >= self._col)
            for col in tail:
                text, remaining = self._pending.pop(col)
                self._row.append(text)
                if remaining - 1 > 0:
                    self._pending[col] = (text, remaining - 1)
            self._table_stack[-1].append(self._row)
            self._row = None
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            self._row.append(text)
            # colspan：首格文本，其余补 None（**不是重复文本**）
            for _ in range(self._colspan - 1):
                self._row.append(None)
            if self._rowspan > 1:
                for offset in range(self._colspan):
                    self._pending[self._col + offset] = (
                        text if offset == 0 else None,
                        self._rowspan - 1,
                    )
            self._col += self._colspan
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def extract_html(key: str) -> Stats:
    stats = Stats(extractor="html:table-structure", sample=key)
    src = HTML_DIR / f"{key}.htm"
    if not src.exists():
        stats.error = "HTML 不存在"
        return stats

    import time

    started = time.perf_counter()
    raw = src.read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r"<\?xml[^>]*\?>", "", raw, count=1)
    parser = _TableGrabber()
    try:
        parser.feed(raw)
    except Exception as exc:  # noqa: BLE001 -- 评测必须记录任意解析失败而非中断样本集
        stats.error = f"{type(exc).__name__}: {str(exc)[:120]}"
    for rows in parser.tables:
        # 单格表（HTML 排版里大量用于布局）不算数据表
        if len(rows) < 2 or max((len(r) for r in rows), default=0) < 2:
            continue
        stats.tables += 1
        _record(stats, [[html_mod.unescape(c) for c in row] for row in rows])
    stats.elapsed_s = time.perf_counter() - started
    return stats


def main() -> int:
    keys = sorted(p.stem for p in HTML_DIR.glob("*.htm"))
    if not keys:
        print("未找到样本", file=sys.stderr)
        return 2

    runs: list[Stats] = []
    for key in keys:
        print(f"\n{'=' * 80}\n{key}\n{'=' * 80}")
        for stats in (
            extract_html(key),
            extract_pdf(key, strategy="lines"),
            extract_pdf(key, strategy="text"),
        ):
            runs.append(stats)
            if stats.error:
                print(f"  {stats.extractor:26} ERROR {stats.error}")
                continue
            print(
                f"  {stats.extractor:26} 表 {stats.tables:4}  单元格 {stats.cells:6}  "
                f"数字占比 {stats.numeric_ratio:5.1%}  碎格 {stats.fragmented_ratio:5.1%}  "
                f"列p95 {stats.col_p95:3}  列gini {stats.col_gini:.2f}  "
                f"有表头 {stats.header_like:4}  多级表头 {stats.multirow_header:3}  "
                f"{stats.elapsed_s:5.1f}s"
            )

    print(f"\n{'=' * 80}\n按抽取路径汇总（跨样本）\n{'=' * 80}")
    by_extractor: dict[str, list[Stats]] = {}
    for stats in runs:
        by_extractor.setdefault(stats.extractor, []).append(stats)

    print(
        f"{'extractor':26} {'表数':>6} {'数字占比':>9} {'碎格占比':>9} {'列p95':>6} "
        f"{'列gini':>7} {'耗时':>8}"
    )
    for name, group in by_extractor.items():
        cells = sum(g.cells for g in group)
        numeric = sum(g.numeric_cells for g in group) / cells if cells else 0.0
        frag = sum(g.fragmented_cells for g in group) / cells if cells else 0.0
        cols = [c for g in group for c in g.col_counts]
        p95 = sorted(cols)[int(len(cols) * 0.95)] if cols else 0
        gini = statistics.mean([g.col_gini for g in group]) if group else 0.0
        print(
            f"{name:26} {sum(g.tables for g in group):6} {numeric:9.1%} {frag:9.1%} "
            f"{p95:6} {gini:7.2f} {sum(g.elapsed_s for g in group):7.1f}s"
        )

    OUT.write_text(
        json.dumps(
            [{**asdict(s), "col_counts": s.col_counts} for s in runs],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n明细：{OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
