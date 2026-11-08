"""ADR-0069 B3：完整年度费用/收益；组成、资本化与中期金额不升级为全年合计。"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.facts.note_balances import balance_topic
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_NAMESPACE, FEE_RULES
from app.facts.note_net_interest import NET_INTEREST
from app.facts.note_regions import balance_header, row_dates, standalone_label
from app.ingest.header import header_path_levels
from app.ingest.models import TableData
from app.ingest.normalize import normalize_text, parse_number

DURATION_RULES = {
    "ResearchAndDevelopmentExpense": ("research_and_development", "duration"),
    "SellingAndMarketingExpense": ("marketing", "duration"),
    "GeneralAndAdministrativeExpense": ("general_and_administrative", "duration"),
    "InvestmentIncomeInterest": ("interest_income", "duration"),
    "InterestExpense": ("interest_expense", "duration"),
    "InterestExpenseNonoperating": ("interest_expense", "duration"),
    "InvestmentIncomeNet": ("investment_income", "duration"),
    "DepreciationDepletionAndAmortization": ("depreciation_amortization", "duration"),
    NET_INTEREST: ("net_interest_income", "duration"),
}
DURATION_METRICS = frozenset(metric for metric, _ in DURATION_RULES.values())
EXPENSE_METRICS = DURATION_METRICS - {"interest_income", "investment_income", "net_interest_income"}
_LABELS = {
    "research_and_development": r"(?:research and (?:product )?development|"
    r"research development and engineering|"
    r"engineering research and development|product development)(?: expenses?| costs?)?(?: net)?",
    "marketing": r"(?:(?:selling|sales) and marketing|sales and operations)(?: expenses?| costs?)?",
    "general_and_administrative": r"general and administrative(?: expenses?| costs?)?",
    "interest_income": r"interest income",
    "interest_expense": r"interest expenses?(?: non[- ]?operating)?",
    "investment_income": r"(?:(?:investment income(?: (?:and|or) losses?)?|"
    r"(?:investment and interest|interest and investment|interest and dividend) income)(?: net)?|"
    r"net investment income|interest and dividends)",
    "depreciation_amortization": r"depreciation(?: depletion)? and amortization(?: expenses?)?",
}
_ANNUAL = re.compile(r"\byears? ended\b|\bfiscal years?\b|\b(?:twelve|12) months ended\b", re.I)
_INTERIM = re.compile(
    r"\bquarter|\b(?:three|six|nine|3|6|9) months?\b|\binterim\b|"
    r"\byear[- ]to[- ]date\b|\bytd\b|\bhalf[- ]year\b|\bsemi[- ]annual\b",
    re.I,
)
_SUBSET = re.compile(
    r"stock[- ]based compensation|share[- ]based compensation|capitalized|"
    r"cash (?:paid|payments)|interest paid|future amortization|"
    r"accumulated (?:depreciation|amortization)",
    re.I,
)


def duration_header(table: TableData, col: int, *, row: int | None = None) -> str:
    """只从原始金额前的表头补唯一年度，不从目标 context 反推列年。"""
    header = balance_header(table, col)
    if row is not None:
        # 全列复用的日期分区只替换同样排版的原始日期；不从 context 选年。
        markers = [
            standalone_label(table, r)
            for r in range(row)
            if re.fullmatch(r"[A-Za-z]+ \d{1,2},? \d{4}", standalone_label(table, r))
            and len(row_dates(standalone_label(table, r))) == 1
        ]
        if markers and markers[0] in header and len(set(re.findall(r"\b\d{4}\b", header))) == 1:
            header = header.replace(markers[0], markers[-1])
    if re.search(r"\b(?:19|20)\d{2}\b", header):
        return header
    evidence = table.inline_source_evidence
    first = min((r for r, _ in evidence.cells), default=table.header_rows) if evidence else 0
    raw = " ".join(c for row in table.grid[: min(first, table.header_rows)] for c in row if c)
    years: set[str] = set(re.findall(r"\b(?:19|20)\d{2}\b", raw))
    if len(years) == 1:
        return header + " " + next(iter(years))
    if years:
        return header
    proof = (evidence.scope_context or {}).get("duration_header") if evidence else None
    if proof and proof["n_cols"] == table.n_cols:
        view = TableData(grid=proof["grid"], header_rows=len(proof["grid"]))
        headers = header_path_levels(view)
        left = [
            c
            for c, levels in headers.items()
            if c <= col and re.search(r"\b(?:19|20)\d{2}\b", " ".join(levels))
        ]
        if left:
            return header + " " + " ".join(headers[max(left)])
    return header


def capture_duration_headers(parsed: Any) -> dict[int, dict[str, Any]]:
    """连续原表可重复省略列年；只封存相同列宽的紧邻原表头，正文立即截断。"""
    tables = {t.ordinal: t for t in parsed.tables}
    previous: TableData | None = None
    result = {}
    for block in parsed.blocks:
        if block.block_type.value != "table":
            text = (block.text or "").strip()
            footnote = (
                text.startswith("*")
                and len(text) < 200
                and not re.search(
                    r"\b(?:year|month|quarter|period|column|table|currency|million|thousand|billion)s?\b"
                    r"|\b(?:19|20)\d{2}\b",
                    text,
                    re.I,
                )
            )
            if re.sub(r"[\s\u200b\u200c\u200d\ufeff]", "", text) and not footnote:
                previous = None
            continue
        table = tables.get(block.source_table_ordinal)
        if (
            previous is not None
            and table is not None
            and previous.n_cols == table.n_cols
            and previous.inline_source_evidence is not None
            and previous.currency == table.currency
            and (previous.unit, previous.scale) == (table.unit, table.scale)
        ):
            grid = previous.grid[: previous.header_rows]
            if re.search(r"\b(?:19|20)\d{2}\b", " ".join(c for r in grid for c in r if c)):
                result[table.ordinal] = {
                    "ordinal": previous.ordinal,
                    "n_cols": previous.n_cols,
                    "grid": grid,
                }
        previous = table
    return result


def _duration_label(label: str) -> str:
    label = normalize_text(label).casefold()
    label = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", label)
    label = re.sub(r"\s*\((?:[a-z]|\d{1,2})\)\s*$", "", label)
    label = re.sub(r"(?:\s+[-–—])+$", "", label)
    return " ".join(re.sub(r"[,():*]", " ", label.replace("&", " and ")).split())


def _duration_total_topic(
    table: TableData, row: int, col: int, metric: str, introduction: str
) -> bool:
    # 原金额列的完整指标标题，或最近的独立区域标题；不向前跳过其他标题。
    header = re.sub(r"\b(?:19|20)\d{2}\b", "", " ".join(header_path_levels(table).get(col, [])))
    if re.fullmatch(_LABELS[metric], _duration_label(header)):
        return True
    if re.fullmatch(
        r"the components of "
        + _LABELS[metric]
        + r" reported for the years ended [a-z]+ \d{1,2} included the following",
        _duration_label(introduction),
    ):
        return True
    for r in range(row - 1, -1, -1):
        if text := standalone_label(table, r):
            return re.fullmatch(_LABELS[metric], _duration_label(text)) is not None
    return False


def _duration_column_topic(table: TableData, col: int, metric: str) -> bool:
    """年度子列可能在完整标题右侧的空白格；以相邻原标题划定组边界。"""
    header = " ".join(header_path_levels(table).get(col, []))
    if re.fullmatch(_LABELS[metric], _duration_label(re.sub(r"\b\d{4}\b", "", header))):
        return True
    for line in table.grid[: table.header_rows]:
        captions = [(c, text) for c, text in enumerate(line) if text and text.strip()]
        preceding = [(c, text) for c, text in captions if c <= col]
        following = [(c, text) for c, text in captions if c > col]
        if not preceding or not following:
            continue
        start, label = preceding[-1]
        if not re.fullmatch(_LABELS[metric], _duration_label(label)):
            continue
        # 至少两个原始年份子列，不能跨过下一个非空标题。
        for years in table.grid[: table.header_rows]:
            columns = [
                c
                for c, text in enumerate(years)
                if start <= c < following[0][0] and text and re.fullmatch(r"(?:19|20)\d{2}", text)
            ]
            if len(columns) >= 2 and columns[0] <= col and columns[-1] <= col:
                return True
    return False


def expense_source_sign_conflict(
    metric: str, visible: Decimal | None, bindings: list[dict[str, Any]]
) -> bool:
    """只证明负展示格不能直接作负费用；不据此准入或修改主表金额。"""
    if (
        (metric not in EXPENSE_METRICS and metric != FEE_EXPENSE_METRIC)
        or visible is None
        or visible >= 0
    ):
        return False
    if len(bindings) != 1:
        return False
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    prefix, _, concept = attrs.get("name", "").partition(":")
    fee = metric == FEE_EXPENSE_METRIC
    namespace = binding["namespaces"].get(prefix, "")
    rule = (FEE_RULES if fee else DURATION_RULES).get(concept)
    namespace_valid = (
        namespace == FEE_NAMESPACE
        if fee
        else bool(re.fullmatch(r"https?://fasb.org/us-gaap/[^/]+", namespace))
    )
    if (
        len(attrs) != len(binding["attributes"])
        or binding.get("hidden")
        or attrs.get("continuedat")
        or attrs.get("sign", "") != ""
        or any(k.endswith(":nil") and v in {"true", "1"} for k, v in attrs.items())
        or rule != (metric, "duration")
        or not namespace_valid
        or not re.fullmatch(r"-?\d{1,2}", attrs.get("scale", "0"))
    ):
        return False
    if fmt := attrs.get("format"):
        prefix, _, local = fmt.partition(":")
        if local not in {"num-dot-decimal", "numdotdecimal"} or not re.fullmatch(
            r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
            binding["namespaces"].get(prefix, ""),
        ):
            return False
    raw = parse_number(binding["text"])
    return raw is not None and raw > 0 and raw == -visible


def duration_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_metric_contexts, source_row_label
    from app.ingest.periods import source_column_roles

    if source_column_roles(table).get(str(col)) in {"note_reference", "entity_subset"}:
        return False
    if source_metric_contexts(table).get(str(row), {}).get("subset"):
        return False
    label = _duration_label(source_row_label(table, row))
    metric = DURATION_RULES[concept][0]
    statement_total = label == (
        "total presented in consolidated income statements that includes effects of hedging below"
    ) and _duration_column_topic(table, col, metric)
    if not (
        re.fullmatch(r"(?:total )?" + _LABELS[metric], label)
        or (label == "total" and _duration_total_topic(table, row, col, metric, introduction))
        or statement_total
    ):
        return False
    header = " ".join(header_path_levels(table).get(col, []))
    context = " ".join([table.title or "", balance_topic(table), introduction, header])
    if metric == "depreciation_amortization" and re.search(
        r"\b(?:related|relating|attributable) to (?:property|plant|equipment|intangible)\b",
        introduction,
        re.I,
    ):
        return False
    if metric == "interest_expense" and re.match(
        r"the table below reconciles interest incurred to interest expense as presented "
        r"on our consolidated income statements\.",
        introduction,
        re.I,
    ):
        # 完整最终费用与被减资本化组成可共处一表；其余上下文拒绝仍生效。
        context = " ".join([table.title or "", balance_topic(table), header])
    return not _SUBSET.search(context) and not re.search(
        r"%|\b(?:percentage|percent|rate|capitalized)\b", header, re.I
    )


def duration_period_matches(
    table: TableData,
    col: int,
    start: date,
    end: date,
    *,
    annual_source_matches: bool,
    local_period: str | None = None,
) -> bool:
    """局部中期声明优先拒绝；同原件全年主表不能覆盖冲突列头。"""
    header = local_period or " ".join(header_path_levels(table).get(col, []))
    headings = local_period or " ".join(
        c for line in table.grid[: table.header_rows] for c in line if c
    )
    if _INTERIM.search(header):
        return False
    local_annual = bool(_ANNUAL.search(header))
    if not local_annual and _INTERIM.search(headings):
        return False
    return 350 <= (end - start).days <= 372 and (
        local_annual or bool(_ANNUAL.search(headings)) or annual_source_matches
    )
