"""ADR-0069 B3：完整年度费用/收益；组成、资本化与中期金额不升级为全年合计。"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.facts.note_balances import balance_topic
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
}
DURATION_METRICS = frozenset(metric for metric, _ in DURATION_RULES.values())
EXPENSE_METRICS = DURATION_METRICS - {"interest_income", "investment_income"}
_LABELS = {
    "research_and_development": r"research and development(?: expenses?| costs?)?",
    "marketing": r"(?:selling|sales) and marketing(?: expenses?| costs?)?",
    "general_and_administrative": r"general and administrative(?: expenses?| costs?)?",
    "interest_income": r"interest income",
    "interest_expense": r"interest expenses?(?: non[- ]?operating)?",
    "investment_income": r"investment (?:income(?: (?:and|or) losses?)?|and interest income)"
    r"(?: net)?",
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


def expense_source_sign_conflict(
    metric: str, visible: Decimal | None, bindings: list[dict[str, Any]]
) -> bool:
    """只证明负展示格不能直接作负费用；不据此准入或修改主表金额。"""
    if metric not in EXPENSE_METRICS or visible is None or visible >= 0:
        return False
    if len(bindings) != 1:
        return False
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    prefix, _, concept = attrs.get("name", "").partition(":")
    if (
        len(attrs) != len(binding["attributes"])
        or binding.get("hidden")
        or attrs.get("continuedat")
        or attrs.get("sign", "") != ""
        or any(k.endswith(":nil") and v in {"true", "1"} for k, v in attrs.items())
        or DURATION_RULES.get(concept) != (metric, "duration")
        or not re.fullmatch(
            r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
        )
        or not re.fullmatch(r"-?\d{1,2}", attrs.get("scale", "0"))
    ):
        return False
    if fmt := attrs.get("format"):
        prefix, _, local = fmt.partition(":")
        if local != "num-dot-decimal" or not re.fullmatch(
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
    label = normalize_text(source_row_label(table, row)).casefold()
    label = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", label)
    label = re.sub(r"\s*\((?:[a-z]|\d{1,2})\)\s*$", "", label)
    # 空白组成格的破折号可被旧行标签拼入；不吞掉实际限定词。
    label = re.sub(r"(?:\s+[-–—])+$", "", label)
    label = " ".join(re.sub(r"[,():]", " ", label.replace("&", " and ")).split())
    if not re.fullmatch(r"(?:total )?" + _LABELS[DURATION_RULES[concept][0]], label):
        return False
    header = " ".join(header_path_levels(table).get(col, []))
    context = " ".join([table.title or "", balance_topic(table), introduction, header])
    return not _SUBSET.search(context) and not re.search(
        r"%|\b(?:percentage|percent|rate|capitalized)\b", header, re.I
    )


def duration_period_matches(
    table: TableData, col: int, start: date, end: date, *, annual_source_matches: bool
) -> bool:
    """局部中期声明优先拒绝；同原件全年主表不能覆盖冲突列头。"""
    header = " ".join(header_path_levels(table).get(col, []))
    headings = " ".join(c for line in table.grid[: table.header_rows] for c in line if c)
    if _INTERIM.search(header):
        return False
    local_annual = bool(_ANNUAL.search(header))
    if not local_annual and _INTERIM.search(headings):
        return False
    return 350 <= (end - start).days <= 372 and (
        local_annual or bool(_ANNUAL.search(headings)) or annual_source_matches
    )
