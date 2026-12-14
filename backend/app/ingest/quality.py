"""抽取质量闸门与报表分类。

两件事放在一起，因为它们的输入相同（一张表的矩阵）、且共同决定"这张表能不能
被信任"：**先分类，再按分类与质量决定是否参与指标抽取**。

## 为什么要质量闸门（ADR-0014 的硬约束）

`find_tables()` 的失败是**静默的**：它总会返回"表"，只是切错了 ——
实测把行背景色斑马纹当成列分隔线，Apple 资产负债表被切成 34 列、文字撕裂，
JPMorgan 单份误报 5275 张表。没有指标的闸门，下游会把脏数据当事实。

所以闸门输出三个可落库的指标（`tables.extract_quality`）：
- `is_rectangular`：行长方差（展开后仍不等长 = 结构处理错了）
- `numeric_ratio`：数字单元格占比（真实财务表 20%~57%，误识别 2%~5%）
- `anchor_hits`：命中的报表锚点，用于分类与"表在但定位不到"的排查

## 关于锚点词表的一条实测教训

第一版锚点用 `total liabilities`（凭印象写的），**Apple 用的是
`Total liabilities and shareholders' equity`** —— 明明表找到了却报"未命中"。
所以锚点词表必须**从真实样本生长**（先 grep 再定），并做字符归一化
（`’` U+2019 → `'`）。这些词是持续维护对象，不是一次性常量。
"""

from __future__ import annotations

import re

from app.ingest.models import Extractor, ExtractQuality, StatementKind, TableData
from app.ingest.normalize import is_blank, normalize_text, parse_number

# ---------------------------------------------------------------------------
# 报表锚点
# ---------------------------------------------------------------------------
#
# 结构：报表类型 -> 若干"必须同时出现"的词组。用词组而不是单个词，
# 是为了避免在正文段落里误命中（正文也会出现 "net income"）。
#
# 每个词都已 lower()，且是从实测样本里抄下来的（见模块 docstring 的教训）。
ANCHORS: dict[StatementKind, tuple[tuple[str, ...], ...]] = {
    StatementKind.BALANCE_SHEET: (
        ("total assets", "total liabilities"),
        ("total assets", "total current liabilities"),
        ("total assets", "stockholders"),  # MSFT: Total stockholders' equity
        ("total assets", "shareholders"),  # AAPL: Total shareholders' equity
        ("total assets", "mezzanine equity"),  # BABA (IFRS): 夹层权益
        ("资产总计", "负债合计"),
        ("资产总额", "负债总额"),
    ),
    StatementKind.INCOME_STATEMENT: (
        ("net income", "total net sales"),  # AAPL
        ("net income", "total revenue"),  # MSFT / JPM
        ("net income", "total revenues"),
        ("net earnings", "total net revenues"),  # GS 主利润表的原始措辞。
        ("net income", "revenue"),  # TSLA
        ("营业收入", "净利润"),
        ("营业总收入", "净利润"),
        # 巨潮季度报告会在页间拆开主表；首屏尚未出现净利润时，以标准报表
        # 表头和营业收入/成本合计共同确认，供续表合并后再做完整抽取。
        ("本期发生额", "上期发生额", "营业总收入", "营业总成本"),
    ),
    StatementKind.CASH_FLOW: (
        ("operating activities", "investing activities"),
        ("cash flows from operating", "cash flows from investing"),
        ("net cash provided by operating", "net cash used in investing"),
        ("net cash from operations", "financing activities"),  # MSFT 用 Operations
        # MSFT FY2025 实测：现金流量表用 "Net cash from operations" + "Net cash used in
        # investing"，而全文档里 "financing activities" 出现 **0 次**（上一组因此永远
        # 匹配不上），"net cash provided by operating" 同样 0 次。这一组是照着真实措辞
        # 补的 —— 词表只能从样本生长，凭印象写的词组会在真实文件上静默失效。
        ("net cash from operations", "net cash used in investing"),
        # 耐克 FY2024 实测措辞：整张表现在标题块之前（HTML 无独立标题可挂），
        # 三段小计都写 "Cash provided (used) by ..."。
        ("cash provided (used) by operations", "cash provided (used) by investing activities"),
        # 强生 FY2024 实测措辞：现金流量表在 HTML 里跨表拆分，末表只剩筹资段小计 +
        # 汇率影响 + 现金净增加 + 期初/期末现金（无独立标题、无经营/投资段）。
        ("net cash used by financing activities", "effect of exchange rate changes on cash"),
        ("经营活动产生的现金流量净额",),
        ("经营活动", "投资活动"),
        # 巨潮现金流量表首屏可能只含经营活动段，尚未出现投资活动段。
        ("本期发生额", "上期发生额", "经营活动产生的现金流量"),
    ),
}

# 表头/标题里出现这些词时，可以用来辅助定位单位与期间（识别逻辑在 normalize.py）
_TITLE_HINTS: tuple[re.Pattern[str], ...] = (
    re.compile(r"consolidated balance sheet", re.I),
    re.compile(r"consolidated statements? of (income|operations|earnings)\b", re.I),
    re.compile(r"consolidated statements? of cash flows?", re.I),
    re.compile(r"合并资产负债表"),
    re.compile(r"合并(?:年初(?:到|至)(?:本)?报告期末)?(?:利润表|损益表)"),
    re.compile(r"合并(?:年初(?:到|至)(?:本)?报告期末)?现金流量表"),
)


def table_text(table: TableData, *, max_rows: int | None = None) -> str:
    """把表拼成一段用于锚点匹配的归一化小写文本。

    `max_rows` 默认 `None`（整张表），这是**实测改过来的**：曾经默认只看前 40 行，
    理由是"分类只需要表头与首屏行"，但 MSFT FY2025 的现金流量表把
    `Net cash used in investing` 放在第 **50** 行（idx=50，表共 62 行），
    截断后词组被拆散，这张表就永远匹配不上 —— 表现为"表在但定位不到"。
    一个 66×34 的表全量拼文本只有几千字符，不值得为这点开销引入静默漏检。
    """
    rows = table.grid if max_rows is None else table.grid[:max_rows]
    parts: list[str] = []
    for row in rows:
        for cell in row:
            if cell:
                parts.append(cell)
    return normalize_text(" ".join(parts)).lower()


def _specificity(group: tuple[str, ...]) -> int:
    """命中词组的具体程度 = 各词字符数之和。

    用**字符数**而不是"词组里有几个词"：实测 MSFT FY2025 的现金流量表同时命中
    `("net income", "revenue")`（17 字符）与
    `("net cash from operations", "net cash used in investing")`（50 字符），
    按词数算是 2:2 平局，字典序在前的 `income_statement` 会赢 —— 而那张表
    第 6~11 行是 `Operations / Net income / Adjustments to reconcile ... /
    Depreciation ...`，是现金流量表。字符数能区分"泛化词"与"具体行名"。
    """
    return sum(len(word) for word in group)


def match_anchors(
    table: TableData, *, max_rows: int | None = None
) -> tuple[StatementKind, tuple[str, ...]]:
    """按锚点判定报表类型。

    返回 `(类型, 命中的词)`。命中多个类型时取**最具体**的那个
    （见 `_specificity`：更长的词组更具体，例如同时命中资产负债表与现金流量表时，
    现金流量的"经营活动产生的现金流量净额"比"资产总计/负债合计"更可能是主题）。

    `max_rows` 默认整张表：现金流量表的行名可以落在第 50 行（见 `table_text`）。
    """
    if table.title:
        titles = (
            (
                r"(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
                r"(?:年初(?:到|至)(?:本)?报告期末)?资产负债表",
                StatementKind.BALANCE_SHEET,
            ),
            (
                r"(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
                r"(?:年初(?:到|至)(?:本)?报告期末)?(?:利润表|损益表)",
                StatementKind.INCOME_STATEMENT,
            ),
            (
                r"(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
                r"(?:年初(?:到|至)(?:本)?报告期末)?现金流量表",
                StatementKind.CASH_FLOW,
            ),
            (
                r"(?i)(?:consolidated\s+)?(?:balance sheet|statement of financial position)",
                StatementKind.BALANCE_SHEET,
            ),
            (r"(?i)(?:consolidated\s+)?income statement", StatementKind.INCOME_STATEMENT),
            (
                r"(?i)\b(?:consolidated\s+)?statements? of (?:income|operations|earnings)\b",
                StatementKind.INCOME_STATEMENT,
            ),
            (
                r"(?i)(?:consolidated\s+)?statements? of cash flows?",
                StatementKind.CASH_FLOW,
            ),
        )
        for pattern, kind in titles:
            if re.search(pattern, table.title):
                return kind, (table.title,)
    text = table_text(table, max_rows=max_rows)
    # Period-comparison narratives can contain financial-statement row names. They
    # are not statement tables and must not become facts through generic anchors.
    if "变动率" in text and "重大变化说明" in text:
        return StatementKind.OTHER, ()
    best_kind = StatementKind.OTHER
    best_hits: tuple[str, ...] = ()
    for kind, groups in ANCHORS.items():
        for group in groups:
            if all(word in text for word in group) and _specificity(group) > _specificity(
                best_hits
            ):
                best_kind = kind
                best_hits = group
    return best_kind, best_hits


def compute_quality(table: TableData, *, anchor_hits: tuple[str, ...] = ()) -> ExtractQuality:
    """计算质量指标。

    `numeric_ratio` 只统计**源单元格**（`None` 是被合并覆盖，不算数；
    `""` 是源表为空，算入分母）—— 否则"合并格子多的表"会被人为压低比例，
    把好表误判成低质量。这正是第一版"列数 > 15 视为切碎"那条启发式犯的错：
    真实表格本身就有大量排版占位列，判据必须来自数据而不是直觉。

    整列全空的列是**网格伪影**，不计入密度分母：2026-10-03 首次正式验收实测，
    海尔智家 2024 年报合并资产负债表被 find_tables 切成 12 列，其中 4 列
    105 行全空（拆分日期表头"2024/12/31"被当作独立 x 簇），numeric_ratio
    从 0.44 稀释到 0.115 撞上 MIN_NUMERIC_RATIO，整表 38 条事实被质量门
    拦在抽取之外。伪影列不是源表的空列，度量它等于度量切分工具；
    网格本身不动（原格坐标是冻结金标准的引用键）。
    """
    n_cols = table.n_cols
    rectangular = all(len(row) == n_cols for row in table.grid)
    content_columns = {
        col
        for row in table.grid
        for col, cell in enumerate(row)
        if cell is not None and not is_blank(cell)
    }
    total = 0
    numeric = 0
    native_statement_layout = (
        table.extractor in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        and table.currency == "CNY"
        and table.unit is not None
        and table.unit_source == "table"
        and (table.title or "").startswith("合并")
        and len(table.period_labels) >= 2
        and not table.context_error
    )
    for row_idx, row in enumerate(table.grid):
        # A native statement can contain inserted spacer rows between every
        # printed line. Keep their locators without treating them as data cells.
        if native_statement_layout and all(cell is None or is_blank(cell) for cell in row):
            continue
        # 续页投影到较宽的表头时，未映射的位置是合并器填充的空串，
        # 不是 PDF 中的空单元格。保留网格、原格坐标和真实空格的权重。
        origin = table.row_origins[row_idx] if row_idx < len(table.row_origins) else {}
        columns = origin.get("columns")
        for col, cell in enumerate(row):
            if col not in content_columns or cell is None:
                continue
            if cell == "" and isinstance(columns, dict) and columns and str(col) not in columns:
                continue
            total += 1
            if not is_blank(cell) and parse_number(cell) is not None:
                numeric += 1
    return ExtractQuality(
        is_rectangular=rectangular,
        numeric_ratio=(numeric / total) if total else 0.0,
        anchor_hits=anchor_hits,
        padded=table.padded,
        source_fragments=tuple(table.source_fragments),
        extraction_parameters=dict(table.quality.extraction_parameters),
    )


def classify_and_score(table: TableData) -> TableData:
    """就地补全 `statement_kind` 与 `quality`（返回同一个对象，便于链式调用）。

    顺序不能反：`anchor_hits` 是 `statement_kind` 的判定依据，而
    `quality` 要把它一起落库（用于"表在但定位不到"的排查）。
    """
    kind, hits = match_anchors(table)
    table.statement_kind = kind
    table.quality = compute_quality(table, anchor_hits=hits)
    return table


def guess_title(table: TableData, *, max_rows: int = 3) -> str | None:
    """从表前几行里找一个像标题的单元格。

    只做保守识别：命中已知报表标题模式才返回，否则 None ——
    财务表的第一行常常是单位声明（`(In millions)`）或空行，
    把它们当标题会让 `tables.title` 变成噪音。
    """
    for row in table.grid[:max_rows]:
        for cell in row:
            if not cell:
                continue
            for pattern in _TITLE_HINTS:
                if pattern.search(cell):
                    return normalize_text(cell)
    return None


__all__ = [
    "ANCHORS",
    "classify_and_score",
    "compute_quality",
    "guess_title",
    "match_anchors",
    "table_text",
]
