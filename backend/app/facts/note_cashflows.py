"""ADR-0069 B4：完整年度现金支付；保留原格展示符号。"""

from __future__ import annotations

import re

from app.ingest.header import header_path_levels
from app.ingest.models import TableData
from app.ingest.normalize import normalize_text

CASH_FLOW_RULES = {
    "PaymentsToAcquirePropertyPlantAndEquipment": ("capital_expenditure", "duration"),
    "PaymentsOfDividends": ("cash_dividends_paid", "duration"),
    "PaymentsForRepurchaseOfCommonStock": ("share_repurchases", "duration"),
}
CASH_FLOW_METRICS = frozenset(metric for metric, _ in CASH_FLOW_RULES.values())
_LABELS = {
    "capital_expenditure": r"capital expenditures?|"
    r"(?:purchases of|payments to acquire|additions to) "
    r"property(?: plant)? and equipment",
    "cash_dividends_paid": r"(?:cash )?dividends paid|payments of (?:cash )?dividends",
    "share_repurchases": r"(?:cash paid for |payments for )?repurchases? of common stock|"
    r"(?:cash paid for )?share repurchases",
}
_EXCLUDED = re.compile(
    r"\bnon[- ]?cash\b|\bdeclared\b|\bpayable\b|\bauthoriz(?:ed|ation)\b|"
    r"\bremaining\b|\bplanned\b|\bper share\b|\bnet of\b|\bpercentage\b|%",
    re.I,
)


def cashflow_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_metric_contexts
    from app.ingest.periods import source_column_roles

    if source_column_roles(table).get(str(col)) in {"note_reference", "entity_subset"}:
        return False
    if source_metric_contexts(table).get(str(row), {}).get("subset"):
        return False
    # 原始金额绑定划定标签边界，避免把同排零值 dash 拼进回购标签。
    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    first = min(c for r, c in evidence.cells if r == row)
    label = " ".join(
        c
        for c in table.grid[row][table.label_column : first]
        if c and c.strip() not in {"$", "¥", "€", "£"}
    )
    label = normalize_text(label).casefold()
    label = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", label)
    label = re.sub(r"\s*\((?:[a-z]|\d{1,2})\)\s*$", "", label)
    label = " ".join(re.sub(r"[,():*]", " ", label.replace("&", " and ")).split())
    metric = CASH_FLOW_RULES[concept][0]
    if not re.fullmatch(r"(?:total )?(?:" + _LABELS[metric] + r")", label):
        return False
    header = " ".join(header_path_levels(table).get(col, []))
    return not _EXCLUDED.search(" ".join([table.title or "", introduction, header]))
