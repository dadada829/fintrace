"""ADR-0069 B2.1：递延收入的合计、流动和非流动证据。"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from app.ingest.models import TableData

MATURITY_RULES = {
    root + suffix: (f"deferred_revenue_{maturity}", "point_in_time")
    for root in ("DeferredRevenue", "ContractWithCustomerLiability")
    for suffix, maturity in (("", "total"), ("Current", "current"), ("Noncurrent", "noncurrent"))
}
METRIC_MATURITIES = {
    f"deferred_revenue_{maturity}": maturity for maturity in ("total", "current", "noncurrent")
}

_REVENUE = r"(?:deferred|unearned) revenues?"
_CURRENT = r"(?:current|short[- ]term)(?: portion)?"
_NONCURRENT = r"(?:non[- ]?current|long[- ]term)(?: portion)?"
_ENDING_REVENUE = rf"{_REVENUE}(?:[, ]+(?:at (?:the )?)?end(?:ing)? of (?:the )?(?:period|year))?"


def _clean(text: str) -> str:
    return " ".join(text.casefold().replace("\u2011", "-").replace("\u2013", "-").split()).strip(
        " :,.()"
    )


def maturity_label_matches(table: TableData, row: int, concept: str, introduction: str) -> bool:
    """概念指明口径，原标签及直接引言独立佐证；不从扩展概念名猜口径。"""
    from app.facts.source_semantics import source_row_label

    label = _clean(source_row_label(table, row))
    topic = _clean(introduction)
    metric = MATURITY_RULES[concept][0]
    expected = METRIC_MATURITIES[metric]
    if re.fullmatch(_ENDING_REVENUE, label):
        return True
    # 引言可说明按业务分解，但不能把其他主题中的裸 Total 收进来。
    has_topic = bool(re.search(rf"\b{_REVENUE}\b", topic))
    if expected == "total":
        if re.fullmatch(rf"(?:total )?{_REVENUE}(?:[, ]+total)?", label):
            return True
        return has_topic and bool(
            re.fullmatch(
                r"total|(?:balance[, ]+)?(?:at (?:the )?)?end(?:ing)?"
                r"(?: of (?:the )?(?:period|year))?(?: balance)?",
                label,
            )
        )
    role = _CURRENT if expected == "current" else _NONCURRENT
    if re.fullmatch(rf"(?:{role} (?:of )?{_REVENUE}|{_REVENUE}[, ]+{role})", label):
        return True
    return has_topic and bool(re.fullmatch(role, label))


def maturity_primary_required(table: TableData, row: int, concept: str) -> bool:
    from app.facts.source_semantics import source_row_label

    return METRIC_MATURITIES[MATURITY_RULES[concept][0]] != "total" and bool(
        re.fullmatch(_ENDING_REVENUE, _clean(source_row_label(table, row)))
    )


def maturity_primary_proven(table: TableData, concept: str, end: date, amount: Decimal) -> bool:
    from app.facts.note_balances import primary_balance_proven
    from app.facts.source_semantics import source_row_label

    expected = METRIC_MATURITIES[MATURITY_RULES[concept][0]]

    def classified_revenue(original: TableData, row: int) -> bool:
        label = _clean(source_row_label(original, row))
        role = _CURRENT if expected == "current" else _NONCURRENT
        if re.fullmatch(rf"(?:{role} (?:of )?{_REVENUE}|{_REVENUE}[, ]+{role})", label):
            return True
        if expected != "current" or not re.fullmatch(_REVENUE, label):
            return False
        current = False
        for index in range(row):
            heading = _clean(source_row_label(original, index))
            if heading == "current liabilities":
                current = True
            elif heading.startswith("total current liabilities"):
                current = False
        return current

    return primary_balance_proven(
        table,
        end,
        amount,
        concepts={
            c for c, (metric, _) in MATURITY_RULES.items() if METRIC_MATURITIES[metric] == expected
        },
        label_proven=classified_revenue,
    )
