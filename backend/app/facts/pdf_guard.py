"""PDF 候选的行结构校验；质量分只判下限，不证明标签完整。"""

from __future__ import annotations

import re

from app.facts.metric_dict import normalize_label
from app.facts.models import MetricDef
from app.ingest.models import Extractor, TableData
from app.ingest.normalize import is_blank, parse_number

_PDF = frozenset({Extractor.PDF_LINES, Extractor.PDF_TEXT})
_ENUMERATION = re.compile(
    r"^(?:[一二三四五六七八九十]+[、.]|[（(][一二三四五六七八九十]+[）)]|\d+[、.])"
)
_NOTE = re.compile(r"^(?:\d{1,3}(?:\(\d{1,2}\))?|[()$¥￥])$")


def canonical_label(text: str) -> str:
    """去掉编号/脚注和中文排版空格，保留英文词间边界。"""
    text = _ENUMERATION.sub("", text.strip())
    text = re.sub(r"\s*[（(](?:[a-z]|\d{1,2}|亏损[^）)]*|净亏损[^）)]*)[）)]$", "", text)
    normalized = normalize_label(text)
    normalized = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", normalized)
    return normalized.removeprefix("其中：").removeprefix("其中:").strip()


def pdf_row_error(
    table: TableData, row_idx: int, metric: MetricDef, value_cols: set[int]
) -> str | None:
    """只接受完整指标标签及独立数值；无法证明完整就记录缺口。"""
    if table.extractor not in _PDF:
        return None
    if table.quality.is_low_quality:
        return "PDF 质量闸门未通过"
    row = table.grid[row_idx]
    label = canonical_label(row[table.label_column] or "")
    aliases = {canonical_label(alias) for alias in metric.aliases}
    aliases |= {f"total {alias}" for alias in tuple(aliases)}
    if label not in aliases:
        return "PDF 标签不完整或含未验证的限定词"
    # 附注号、货币符号可单独占列；非标签列出现正文碎片意味着标签被横切。
    for col, cell in enumerate(row[table.label_column + 1 :], start=table.label_column + 1):
        if is_blank(cell) or (cell is not None and _NOTE.fullmatch(cell.strip())):
            continue
        if parse_number(cell) is None:
            return "PDF 行含相邻列文字碎片"
        if col in value_cols and cell is not None and cell.count("(") != cell.count(")"):
            return "PDF 数值括号跨列，无法确认完整数值"
    return None
