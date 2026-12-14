"""PDF 候选的行结构校验；质量分只判下限，不证明标签完整。"""

from __future__ import annotations

import re

from app.facts.metric_dict import normalize_label
from app.facts.models import MetricDef
from app.facts.source_semantics import source_metric_contexts
from app.ingest.models import Extractor, StatementKind, TableData
from app.ingest.normalize import CN_INDEXED_NOTE_REFERENCE, is_blank, parse_number
from app.ingest.periods import source_column_roles

_PDF = frozenset({Extractor.PDF_LINES, Extractor.PDF_TEXT})
_ENUMERATION = re.compile(
    r"^(?:[一二三四五六七八九十]+[、.．]|[（(][一二三四五六七八九十]+[）)]|\d+[、.．])"
)
_NOTE = re.compile(r"^(?:\d{1,3}(?:\(\d{1,2}\))?|[()$¥￥])$")
_CN_NOTE = re.compile(
    r"^[一二三四五六七八九十]+(?:、\d{1,3}|\(\d{1,3}\)|（\d{1,3}）)"
    r"(?:[,，][一二三四五六七八九十]+(?:、\d{1,3}|\(\d{1,3}\)|（\d{1,3}）))*$"
)
# 长城汽车 2024 年报实测形态："(六)1" / "（十七）11"——中文数字括注后跟条目号。
# 曾因三种模式都不认它，整行被当"相邻列文字碎片"拒收（20 条 no_data 的直接原因）。
_CN_NOTE_PARENTHESIZED = re.compile(
    r"^[（(][一二三四五六七八九十]+[）)]\s*\d{1,3}"
    r"(?:[,，]\s*[（(][一二三四五六七八九十]+[）)]\s*\d{1,3})*$"
)
_CN_NOTE_SUBITEM = re.compile(
    r"^[一二三四五六七八九十]+、(?:（[一二三四五六七八九十]+）|\([一二三四五六七八九十]+\))$"
)
_CN_NUMBERED_NOTE_SUBITEM = re.compile(
    r"^[一二三四五六七八九十]+、\d{1,3}(?:（\d{1,3}）|\(\d{1,3}\))$"
)
_CN_NOTE_NUMBER = re.compile(r"\d{1,3}[、.]")
_CN_DOTTED_NOTE = re.compile(r"[一二三四五六七八九十百]+[.．]\d{1,3}")
_CN_NESTED_NOTE = re.compile(
    r"[一二三四五六七八九十百]+(?:（[一二三四五六七八九十百]+）|\([一二三四五六七八九十百]+\))"
)
_PER_SHARE_UNIT = re.compile(r"[（(]\s*(?:人民币)?元\s*/\s*(?:股|每股)\s*[）)]$")
_ALLOWANCE_AMOUNT = r"\$(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_RECEIVABLE_NET_ALLOWANCES = re.compile(
    rf"accounts receivable, net of allowances of {_ALLOWANCE_AMOUNT} and {_ALLOWANCE_AMOUNT}"
)


def strip_statement_label_number(text: str) -> str:
    return _ENUMERATION.sub("", text.strip()).strip()


def canonical_label(text: str) -> str:
    """去掉编号/脚注和中文排版空格，保留英文词间边界。"""
    text = strip_statement_label_number(text)
    text = re.sub(r"\s+[$¥￥€£]$", "", text)
    text = re.sub(r"\s*[（(](?:[a-z]|\d{1,2}|亏损[^）)]*|净亏损[^）)]*)[）)]$", "", text)
    normalized = normalize_label(text)
    normalized = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", normalized)
    return normalized.removeprefix("其中：").removeprefix("其中:").strip()


def pdf_label_column(table: TableData, row_idx: int) -> int:
    """用同一行的合并格锚点读取标签，保留金额列和源格坐标。"""
    column = table.label_column
    row = table.grid[row_idx]
    if table.extractor not in _PDF or column >= len(row) or row[column] is not None:
        return column
    for anchor in range(column - 1, -1, -1):
        row_span, col_span = table.spans.get((row_idx, anchor), (1, 1))
        if row_span == 1 and anchor + col_span > column and row[anchor]:
            return anchor
    return column


def is_standalone_pdf_revenue(table: TableData, row_idx: int) -> bool:
    """原主表的首个完整金额行可直接写 Revenue；分部／拆分收入行不享此规则。"""
    from app.facts.authority import table_authority

    if _out_of_grid(table, row_idx, table.label_column):
        return False
    if (
        canonical_label(table.grid[row_idx][table.label_column] or "") != "revenue"
        or table.extractor not in _PDF
        or table.statement_kind is not StatementKind.INCOME_STATEMENT
        or re.fullmatch(
            r"consolidated statements? of (?:operations|income|earnings)",
            (table.title or "").strip(),
            re.I,
        )
        is None
        or table_authority(table) != "statement"
    ):
        return False
    rows = []
    for index, row in enumerate(table.grid):
        if table.label_column >= len(row):
            continue
        label = canonical_label(row[table.label_column] or "")
        if label and any(parse_number(c) is not None for c in row[table.label_column + 1 :]):
            rows.append((index, label))
    return (
        len(rows) >= 3
        and rows[0] == (row_idx, "revenue")
        and rows[1][1] in {"cost of revenue", "cost of revenues", "total cost of revenue"}
        and rows[2][1] == "gross profit"
    )


def _out_of_grid(table: TableData, row: int, col: int) -> bool:
    """坐标是否落在表格之外。**负坐标同样算越界**。

    只写 `row >= len(grid)` 是不够的：Python 的负下标是合法的（`grid[-1]` 取
    最后一行），于是 `row=-1` 会静默通过守卫、把最后一行的格当成目标行——
    比 IndexError 更糟，因为它产出的是一个**看起来合理的错误答案**。
    """
    if not isinstance(row, int) or not isinstance(col, int):
        return True
    if row < 0 or col < 0:
        return True
    if row >= len(table.grid):
        return True
    return col >= len(table.grid[row])


def pdf_value_error(table: TableData, row: int, col: int) -> str | None:
    """PDF 独立金额不得由空白分隔的多段数字拼接，按格拒收并保留其他期间。"""
    if table.extractor not in _PDF:
        return None
    # 越界坐标返回拒收原因而不是 IndexError：`row`/`col` 可能来自通道 B 的模型
    # 建议（`llm_extractor.py`），坐标越界正是"这条建议不可用"的一种形态。
    # 放在 extractor 判断之后，非 PDF 路径的行为与以前逐字一致（短路，不取格）。
    if _out_of_grid(table, row, col):
        return f"源格坐标越界：({row}, {col}) 不在表格范围内"
    if re.search(r"\d\s+\d", table.grid[row][col] or ""):
        return "PDF 数值格包含多个独立数字片段，无法确认唯一金额"
    return None


def pdf_row_error(
    table: TableData,
    row_idx: int,
    metric: MetricDef,
    value_cols: set[int],
    *,
    label: str | None = None,
) -> str | None:
    """只接受完整指标标签及独立数值；无法证明完整就记录缺口。"""
    if table.extractor not in _PDF:
        return None
    if table.quality.is_low_quality:
        return "PDF 质量闸门未通过"
    if not isinstance(row_idx, int) or row_idx < 0 or row_idx >= len(table.grid):
        return f"源行越界：row {row_idx} 不在表格 {len(table.grid)} 行范围内"
    if row_idx in table.clipped_label_rows:
        return "原页同一行证实 PDF 标签左侧被截断"
    row = table.grid[row_idx]
    raw_label = label if label is not None else row[pdf_label_column(table, row_idx)] or ""
    label = canonical_label(raw_label)
    if (
        metric.code == "deferred_revenue_current"
        and label == "deferred revenue"
        and source_metric_contexts(table).get(str(row_idx), {}).get("maturity") == "current"
    ):
        label = "current deferred revenue"
    if metric.code == "accounts_receivable_net" and _RECEIVABLE_NET_ALLOWANCES.fullmatch(label):
        # 原件明确为净额，准备金额只在完整标签中；原标签与金额源格仍原样保留。
        label = "accounts receivable, net"
    if metric.code in {"basic_eps", "diluted_eps"}:
        label = _PER_SHARE_UNIT.sub("", label)
    aliases = {canonical_label(alias) for alias in metric.aliases}
    aliases |= {f"total {alias}" for alias in tuple(aliases)}
    if metric.code == "total_revenue" and is_standalone_pdf_revenue(table, row_idx):
        aliases.add("revenue")
    if label not in aliases:
        return "PDF 标签不完整或含未验证的限定词"
    # 期间映射以外的尾列可能把未选期间（例如 1–9 月两年值）粘成一格；
    # 它不能改变当前已识别数值列的标签完整性。
    last_value_column = max(value_cols, default=table.label_column)
    first_value_column = min(value_cols, default=table.n_cols)
    for col, cell in enumerate(row[table.label_column + 1 :], start=table.label_column + 1):
        if col > last_value_column:
            break
        if cell is None or is_blank(cell):
            continue
        if _NOTE.fullmatch(cell.strip()):
            continue
        if (
            col < first_value_column
            and re.fullmatch(r"\d{1,3}\s*\(", cell.strip())
            and any(p["row"] == row_idx and p["col"] > col for p in table.numeric_cell_repairs)
        ):
            # 例如“43 (”：括号被抽表边界带进附注格，但本行原页完整金额已单独证明。
            continue
        if col < first_value_column and (
            _CN_NOTE.fullmatch(cell.strip())
            or _CN_NOTE_PARENTHESIZED.fullmatch(cell.strip())
            or _CN_NOTE_SUBITEM.fullmatch(re.sub(r"\s+", "", cell))
        ):
            continue
        if (
            col < first_value_column
            and any(
                pattern.fullmatch(re.sub(r"\s+", "", cell))
                for pattern in (
                    _CN_NOTE_NUMBER,
                    _CN_DOTTED_NOTE,
                    _CN_NESTED_NOTE,
                    _CN_NOTE_PARENTHESIZED,
                    _CN_NUMBERED_NOTE_SUBITEM,
                    CN_INDEXED_NOTE_REFERENCE,
                )
            )
            and source_column_roles(table).get(str(col)) == "note_reference"
        ):
            continue
        if parse_number(cell) is None and cell.strip() not in normalize_label(raw_label):
            return "PDF 行含相邻列文字碎片"
        if col in value_cols and cell is not None and cell.count("(") != cell.count(")"):
            return "PDF 数值括号跨列，无法确认完整数值"
    return None
