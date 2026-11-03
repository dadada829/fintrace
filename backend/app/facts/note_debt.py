"""ADR-0069 B2.3：借款账面余额；分类和减项符号须由原件证明。"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from app.ingest.models import TableData

DEBT_RULES = {
    "ShortTermBorrowings": ("short_term_borrowings", "point_in_time"),
    "LongTermDebt": ("long_term_debt_total", "point_in_time"),
    "LongTermDebtCurrent": ("long_term_debt_current", "point_in_time"),
    "LongTermDebtNoncurrent": ("long_term_debt", "point_in_time"),
}
DEBT_METRICS = frozenset(metric for metric, _ in DEBT_RULES.values())
_DEBT = r"long[- ]term (?:debt|borrowings|loans)"
_PARTIAL = re.compile(
    r"fair value|face (?:value|amount)|principal|notional|"
    r"gross (?:carrying|amount|value)|interest|lease|contractual|"
    r"scheduled|future|payments|maturities\s+(?:by|of)|due (?:in|after|within)|"
    r"beginning|opening|proceeds|repayments|issuance costs|discount|premium|"
    r"secured|unsecured|revolving|commercial paper|convertible|senior notes",
    re.I,
)


def debt_value_view(table: TableData) -> TableData:
    """空的同义数字装饰节点不构成第二金额；原始证据仍原样保存。"""
    from dataclasses import replace

    from app.ingest.normalize import parse_number

    evidence = table.inline_source_evidence
    if evidence is None:
        return table
    cells = dict(evidence.cells)
    changed = False
    for at, bindings in evidence.cells.items():
        if len(bindings) <= 1:
            continue
        numeric = [b for b in bindings if parse_number(b["text"]) is not None]
        if len(numeric) != 1:
            continue
        value = numeric[0]
        attrs = [(k, v) for k, v in value["attributes"] if k != "id"]
        concept = dict(attrs).get("name", "").partition(":")[2]
        if concept not in DEBT_RULES or dict(attrs).get("format", "").endswith(":fixed-zero"):
            continue
        if all(
            b is value
            or (
                not b["text"].strip()
                and not b.get("hidden")
                and [(k, v) for k, v in b["attributes"] if k != "id"] == attrs
                and b["namespaces"] == value["namespaces"]
                and b.get("tag_namespace") == value.get("tag_namespace")
            )
            for b in bindings
        ):
            cells[at] = [value]
            changed = True
    return (
        replace(table, inline_source_evidence=replace(evidence, cells=cells)) if changed else table
    )


def debt_text(text: str) -> str:
    text = text.translate({ord(c): None for c in "\u200b\u200c\u200d\ufeff"})
    text = text.replace("\u2011", "-").replace("\u2013", "-")
    text = re.sub(r"\s*\([a-z0-9*, ]+\)\s*$", "", text, flags=re.I)
    text = re.sub(r"\bdebts\b", "debt", text, flags=re.I)
    text = re.sub(r"(?<=[A-Za-z])\d{1,2}$", "", text)
    text = re.sub(r"\s+\d{1,2}(?:,\d{1,2})+$", "", text)
    return " ".join(text.casefold().split()).strip(" :,.()-")


def debt_label_boundary(label: str) -> str | None:
    text = debt_text(label)
    text = re.sub(r"^less[: ,]+", "", text)
    text = re.sub(r" and related unamortized debt premium and issuance costs$", "", text)
    if re.fullmatch(
        r"current maturities of long[- ]term loans and series [a-z](?:, [a-z])* and [a-z] notes",
        text,
    ):
        return "long_term_debt_current"
    if re.fullmatch(rf"{_DEBT} due within one year", text):
        return "long_term_debt_current"
    if re.fullmatch(rf"current (?:portion|maturities) of {_DEBT}(?:,? net)?", text):
        return "long_term_debt_current"
    if re.fullmatch(
        rf"(?:total )?{_DEBT},? including current (?:maturities|installments of {_DEBT})", text
    ):
        return "long_term_debt_total"
    if re.fullmatch(rf"{_DEBT},? due beyond one year", text):
        return "long_term_debt"
    if re.fullmatch(r"(?:total )?long[- ]term portion of debt", text):
        return "long_term_debt"
    if re.fullmatch(r"total long[- ]term debt, carrying (?:amount|value)", text):
        return "long_term_debt"
    if _PARTIAL.search(text):
        return None
    if re.fullmatch(
        r"total (?:(?:carrying (?:amount|value) of )?debt"
        r"(?:,? (?:carrying (?:amount|value)|net))?)",
        text,
    ):
        return "long_term_debt_total"
    if re.fullmatch(r"(?:total )?short[- ]term (?:borrowings|loans|debt)", text):
        return "short_term_borrowings"
    if re.fullmatch(
        rf"(?:current (?:portion|maturities) of {_DEBT}|{_DEBT}[, ]+current(?: portion)?)",
        text,
    ):
        return "long_term_debt_current"
    if re.fullmatch(
        rf"(?:non[- ]?current (?:portion of )?{_DEBT}|"
        rf"{_DEBT}[, ]+(?:non[- ]?current|net of current (?:portion|maturities)|"
        rf"excluding current (?:portion|maturities)))",
        text,
    ):
        return "long_term_debt"
    if re.fullmatch(rf"(?:total )?{_DEBT}(?:[, ]+(?:total|net))?", text):
        return "long_term_debt_total"  # 裸长期债务不自行解释为非流动部分。
    return None


def debt_label_matches(table: TableData, row: int, col: int, concept: str) -> bool:
    from app.facts.note_regions import balance_header
    from app.facts.source_semantics import source_row_label

    label = debt_text(source_row_label(table, row))
    if _future_debt_table(table, row) and not debt_bridge_proven(table, row, col):
        return False
    header = balance_header(table, col, row=row)
    if _debt_partial_column(header) or _debt_column_conflict(header, DEBT_RULES[concept][0]):
        return False
    if concept == "ShortTermBorrowings" and borrowing_rate_summary(table, row, col):
        return True
    if concept == "ShortTermBorrowings" and label == "":
        return _short_term_total_proven(table, row, col)
    if concept in {"LongTermDebt", "LongTermDebtNoncurrent"} and label == "":
        return debt_bridge_proven(table, row, col) or (
            concept == "LongTermDebt" and _lease_exclusion_proven(table, row, col)
        )
    boundary = debt_label_boundary(label)
    expected = DEBT_RULES[concept][0]
    if concept == "LongTermDebtCurrent" and _generic_current(label):
        return True
    if concept == "LongTermDebtCurrent" and label == "short-term debt":
        return _reported_debt_proven(table, row, col)
    if boundary == expected:
        return True
    if concept == "LongTermDebtCurrent" and label in {
        "less amounts due within one year",
        "less short-term portion",
        "less current portion",
        "less current maturities",
        "less: current maturities",
        "current portion",
    }:
        return True
    if concept == "LongTermDebtNoncurrent" and re.fullmatch(
        rf"(?:total )?{_DEBT}(?:,? net)?", label
    ):
        return True
    if concept == "LongTermDebtNoncurrent" and label in {
        "total long-term portion",
        "total long-term debt, net",
        "total long-term debt",
        "total long-term debt, carrying value",
        "net long-term debt",
        "total, net",
    }:
        return True
    if concept == "ShortTermBorrowings" and re.fullmatch(
        r"(?:total )?notes payable(?: and (?:bank )?overdrafts)?", label
    ):
        return True
    if concept == "ShortTermBorrowings" and label == "total":
        from app.facts.note_balances import balance_topic
        from app.facts.note_semantics import _local_introduction

        return bool(
            re.search(
                r"short[- ]term (?:loans|borrowings|debt)",
                balance_topic(table) + " " + _local_introduction(table),
                re.I,
            )
        )
    if label in {
        "total debt, carrying value",
        "total debt, net",
        "total debt",
        "total",
        "net carrying amount",
        "long-term debt",
        "long-term debt, net",
    }:
        # 裸合计和裸长期债务必须另经原主表分类或同表完整余额桥接证明。
        return concept in {"LongTermDebt", "LongTermDebtNoncurrent"}
    return False


def debt_primary_proven(
    table: TableData, concept: str, end: date, amount: Decimal, *, header_year: int | None = None
) -> bool:
    from app.facts.note_balances import primary_balance_proven
    from app.facts.source_semantics import source_row_label

    expected = DEBT_RULES[concept][0]

    def classified(original: TableData, row: int) -> bool:
        label = source_row_label(original, row)
        boundary = debt_label_boundary(label)
        if concept == "ShortTermBorrowings" and re.fullmatch(
            r"notes payable(?: and (?:bank )?overdrafts)?", debt_text(label)
        ):
            headings = [debt_text(source_row_label(original, r)) for r in range(row)]
            return "current liabilities" in headings and "total current liabilities" not in headings
        if concept == "LongTermDebt" and debt_text(label) in {
            "long-term debt",
            "long-term debt, net",
            "long term debt",
            "long term debt, net",
        }:
            return False
        if concept == "LongTermDebtNoncurrent" and re.fullmatch(
            rf"(?:total )?{_DEBT}(?:,? net)?", debt_text(label)
        ):
            # 主表的裸长期债务仍要位于流动负债之后的非流动区。
            headings = [debt_text(source_row_label(original, r)) for r in range(row)]
            return any(h == "total current liabilities" for h in headings)
        return boundary == expected

    def dated_column(original: TableData, row: int, col: int) -> bool:
        import unicodedata

        from app.facts.note_regions import balance_header, balance_row_days, row_dates

        header = balance_header(original, col, row=row)
        years = set(re.findall(r"\b(?:19|20)\d{2}\b", header))
        if not years:
            # 仅原主表日期列可用与原 context 同年的脚注连缀年份补证。
            years = set(
                re.findall(
                    r"(?<!\d)((?:19|20)\d{2})[1-9]\d?(?!\d)",
                    unicodedata.normalize("NFKC", header),
                )
            )
        dates = row_dates(header)
        days = balance_row_days(header)
        return (
            years == {str(header_year)}
            and (not dates or dates == {end})
            and (not days or days == {(end.month, end.day)})
        )

    return primary_balance_proven(
        table,
        end,
        amount,
        concepts={concept},
        label_proven=classified,
        column_proven=dated_column if header_year is not None else None,
    )


def debt_bridge_proven(table: TableData, row: int, col: int) -> bool:
    """同 context/unit/scale 的原总额减流动等于非流动；不生成推算金额。"""
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    values: dict[str, list[Decimal]] = {}
    for (r, c), bindings in evidence.cells.items():
        if len(bindings) != 1:
            continue
        concept = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        if concept not in {"LongTermDebt", "LongTermDebtCurrent", "LongTermDebtNoncurrent"}:
            continue
        label = debt_text(source_row_label(table, r))
        boundary = debt_label_boundary(label)
        expected = DEBT_RULES[concept][0]
        from app.facts.note_regions import balance_header

        if _debt_partial_column(balance_header(table, c, row=r)):
            continue
        generic = {
            "LongTermDebt": {
                "",
                "total",
                "total debt",
                "total debt, net",
                "net carrying amount",
                "total carrying value of debt",
            },
            "LongTermDebtCurrent": {
                "less amounts due within one year",
                "less short-term portion",
                "less current portion",
                "less current maturities",
                "less: current maturities",
                "current portion",
            },
            "LongTermDebtNoncurrent": {
                "long-term debt",
                "long-term debt, net",
                "total long-term debt",
                "total long-term debt, net",
                "total long-term portion",
                "net long-term debt",
                "total, net",
            },
        }
        if (
            boundary != expected
            and label not in generic[concept]
            and not (concept == "LongTermDebtCurrent" and _generic_current(label))
        ):
            continue
        value = _debt_component(table, r, c, concept, reference)
        if value is None:
            continue
        if concept == "LongTermDebtCurrent":
            # 括号是桥接表减项；原标签值仍须为非负余额。
            if dict(bindings[0]["attributes"]).get("sign", "") == "-":
                continue
            value = abs(value)
        bucket = values.setdefault(concept, [])
        if value not in bucket:
            bucket.append(value)
    return (
        len(values) == 3
        and all(len(v) == 1 for v in values.values())
        and all(v[0] >= 0 for v in values.values())
        and abs(
            values["LongTermDebt"][0]
            - values["LongTermDebtCurrent"][0]
            - values["LongTermDebtNoncurrent"][0]
        )
        <= _debt_rounding(table, reference)
    )


def debt_scope_proven(
    table: TableData, row: int, col: int, concept: str, end: date, amount: Decimal
) -> bool:
    from app.facts.source_semantics import source_row_label

    boundary = debt_label_boundary(source_row_label(table, row))
    expected = DEBT_RULES[concept][0]
    if concept == "ShortTermBorrowings" and _short_term_combines_current(table, row, col):
        return False
    if concept == "LongTermDebt" and _carrying_conflict(table, row, col):
        return False
    explicit = boundary == expected and debt_text(source_row_label(table, row)) not in {
        "long-term debt",
        "long-term debt, net",
        "long term debt",
        "long term debt, net",
    }
    if concept == "ShortTermBorrowings" and debt_text(source_row_label(table, row)) == "total":
        return debt_label_matches(table, row, col, concept)
    return (
        explicit
        or (concept == "ShortTermBorrowings" and _short_term_total_proven(table, row, col))
        or (concept == "ShortTermBorrowings" and borrowing_rate_summary(table, row, col))
        or (concept == "LongTermDebt" and _lease_exclusion_proven(table, row, col))
        or (concept == "LongTermDebtNoncurrent" and _noncurrent_after_deduction(table, row, col))
        or _classified_debt_pair(table, row, col, concept)
        or _reported_debt_proven(table, row, col)
        or debt_primary_proven(table, concept, end, amount)
        or debt_bridge_proven(table, row, col)
    )


def debt_deduction_proven(
    table: TableData,
    row: int,
    col: int,
    end: date,
    amount: Decimal,
    *,
    concept: str = "LongTermDebtCurrent",
) -> bool:
    """原正标签的括号减项；初始短期借款另须同原件完整主表余额。"""
    from app.facts.source_semantics import source_row_label

    if concept == "ShortTermBorrowings":
        return debt_primary_proven(table, concept, end, amount)
    label = debt_text(source_row_label(table, row))
    explicit_less = (
        bool(re.match(r"^less[: ]", label))
        and debt_label_boundary(label) == "long_term_debt_current"
    )
    return (
        explicit_less
        or debt_primary_proven(table, concept, end, amount)
        or debt_bridge_proven(table, row, col)
        or _classified_debt_pair(table, row, col, concept)
    )


def _short_term_combines_current(table: TableData, row: int, col: int) -> bool:
    from app.facts.note_balances import _matching_component
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    target = _matching_component(table, row, col, "ShortTermBorrowings", reference)
    following = [r for r in range(row + 1, table.n_rows) if (r, col) in evidence.cells]
    if len(following) < 2 or target is None:
        return False
    short_row, current_row = following[:2]
    if debt_label_boundary(source_row_label(table, short_row)) != "short_term_borrowings":
        return False
    if debt_label_boundary(source_row_label(table, current_row)) != "long_term_debt_current":
        return False
    short = _matching_component(table, short_row, col, None, reference)
    current = _matching_component(table, current_row, col, "LongTermDebtCurrent", reference)
    return short is not None and current is not None and short + current == target


def _carrying_conflict(table: TableData, row: int, col: int) -> bool:
    from app.facts.note_balances import _matching_component

    evidence = table.inline_source_evidence
    if evidence is None:
        return True
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    noncurrent_rows = [
        r
        for (r, c), bs in evidence.cells.items()
        if len(bs) == 1
        and dict(bs[0]["attributes"]).get("name", "").partition(":")[2] == "LongTermDebtNoncurrent"
        and dict(bs[0]["attributes"]).get("contextref") == reference.get("contextref")
    ]
    ending = min((r for r in noncurrent_rows if r > row), default=row)
    for (r, c), bs in evidence.cells.items():
        if not row < r < ending or len(bs) != 1:
            continue
        concept = dict(bs[0]["attributes"]).get("name", "").partition(":")[2]
        if not (concept.startswith("DebtInstrumentUnamortized") or "DebtIssuanceCost" in concept):
            continue
        amount = _debt_component(table, r, c, concept, reference)
        if amount is not None and amount != 0:
            return True  # 已明确列出的扣除不能当成四舍五入误差吞掉。
    values: dict[str, list[Decimal]] = {}
    for (r, c), bindings in evidence.cells.items():
        if len(bindings) != 1:
            continue
        concept = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        if concept not in {"LongTermDebt", "LongTermDebtCurrent", "LongTermDebtNoncurrent"}:
            continue
        value = _matching_component(table, r, c, concept, reference)
        if value is not None:
            values.setdefault(concept, []).append(abs(value))
    if len(values) != 3 or any(len(v) != 1 for v in values.values()):
        return False
    return abs(
        values["LongTermDebt"][0]
        - values["LongTermDebtCurrent"][0]
        - values["LongTermDebtNoncurrent"][0]
    ) > Decimal(1)


def _reported_debt_proven(table: TableData, row: int, col: int) -> bool:
    """Reported as 分类区域：两项标准余额同 context 勾稽原完整长期债务行。"""
    from app.facts.note_balances import _matching_component
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    start = next(
        (
            r
            for r in range(row - 1, -1, -1)
            if debt_text(source_row_label(table, r)) == "reported as"
        ),
        None,
    )
    if start is None or row - start > 2:
        return False
    total_row = start - 1
    if debt_text(source_row_label(table, total_row)) != "total long-term debt":
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    total_values = []
    classified: dict[str, list[Decimal]] = {}
    for (r, c), bindings in evidence.cells.items():
        if len(bindings) != 1:
            continue
        concept = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        if r == total_row:
            amount = _matching_component(table, r, c, None, reference)
            if amount is not None:
                total_values.append(amount)
        elif start < r <= start + 2 and concept in {
            "LongTermDebtCurrent",
            "LongTermDebtNoncurrent",
        }:
            label = debt_text(source_row_label(table, r))
            if (concept == "LongTermDebtCurrent" and label != "short-term debt") or (
                concept == "LongTermDebtNoncurrent" and label != "long-term debt"
            ):
                continue
            amount = _matching_component(table, r, c, concept, reference)
            if amount is not None:
                classified.setdefault(concept, []).append(amount)
    return (
        len(total_values) == 1
        and len(classified) == 2
        and all(len(v) == 1 and v[0] >= 0 for v in classified.values())
        and sum((v[0] for v in classified.values()), Decimal(0)) == total_values[0]
    )


def _noncurrent_after_deduction(table: TableData, row: int, col: int) -> bool:
    from app.facts.note_balances import _matching_component
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    label = debt_text(source_row_label(table, row))
    if not re.fullmatch(r"(?:total )?long[- ]term debt(?:,? (?:net|carrying value))?", label):
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    for (r, c), bindings in evidence.cells.items():
        if r >= row or len(bindings) != 1:
            continue
        concept = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        if concept != "LongTermDebtCurrent":
            continue
        if debt_label_boundary(source_row_label(table, r)) != "long_term_debt_current":
            continue
        if _matching_component(table, r, c, concept, reference) is not None:
            return True
    return False


def _debt_component(
    table: TableData, row: int, col: int, concept: str, reference: dict[str, str]
) -> Decimal | None:
    from app.facts.note_balances import _matching_component
    from app.ingest.inline_evidence import inline_fixed_zero

    value = _matching_component(table, row, col, concept, reference)
    if value is not None:
        return value
    evidence = table.inline_source_evidence
    bindings = evidence.cells.get((row, col), []) if evidence else []
    if len(bindings) != 1:
        return None
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    prefix, _, local = attrs.get("name", "").partition(":")
    if (
        len(attrs) != len(binding["attributes"])
        or binding.get("hidden")
        or attrs.get("continuedat")
        or attrs.get("sign", "") not in {"", "-"}
        or any(k.endswith(":nil") and v in {"true", "1"} for k, v in attrs.items())
        or local != concept
        or not re.fullmatch(
            r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
        )
        or any(attrs.get(k) != reference.get(k) for k in ("contextref", "unitref", "scale"))
        or not inline_fixed_zero(binding, table.grid[row][col])
    ):
        return None
    return Decimal(0)


def _short_term_total_proven(table: TableData, row: int, col: int) -> bool:
    """同表完整短期借款分类之和只佐证无维度总额；不产出维度事实。"""
    import copy

    from app.facts.note_regions import balance_header
    from app.facts.note_semantics import _nodes, _plain_context, _single

    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return False
    bindings = evidence.cells.get((row, col), [])
    if len(bindings) != 1 or _PARTIAL.search(balance_header(table, col, row=row)):
        return False
    reference = dict(bindings[0]["attributes"])
    contexts = evidence.contexts.get(reference.get("contextref", ""), [])
    if len(contexts) != 1 or not _plain_context(contexts[0]):
        return False
    instant = _single(contexts[0], "instant")
    total = _debt_component(table, row, col, "ShortTermBorrowings", reference)
    if instant is None or total is None or total < 0:
        return False
    parts: dict[str, list[Decimal]] = {}
    for (r, c), original in evidence.cells.items():
        if r >= row or len(original) != 1:
            continue
        attrs = dict(original[0]["attributes"])
        resources = evidence.contexts.get(attrs.get("contextref", ""), [])
        if len(resources) != 1:
            continue
        context = copy.deepcopy(resources[0])
        segments = _nodes(context, "segment")
        if len(segments) != 1 or len(segments[0].get("children", [])) != 1:
            continue
        member = segments[0]["children"][0]
        if (
            member.get("namespace") != "http://xbrl.org/2006/xbrldi"
            or member["tag"].split(":")[-1] != "explicitmember"
        ):
            continue
        dimension = dict(member["attributes"]).get("dimension", "")
        axis_prefix, _, axis = dimension.partition(":")
        prefix, _, name = member["text"].strip().partition(":")
        if (
            axis != "ShortTermDebtTypeAxis"
            or name
            not in {
                "CommercialPaperMember",
                "BankLoanObligationsMember",
                "NotesPayableToBanksMember",
            }
            or not all(
                re.fullmatch(r"https?://fasb.org/us-gaap/[^/]+", member["namespaces"].get(p, ""))
                for p in (axis_prefix, prefix)
            )
        ):
            continue
        entity = _single(context, "entity")
        if entity is None:
            continue
        entity["children"] = [n for n in entity.get("children", []) if n is not segments[0]]
        identifier = _single(context, "identifier")
        ending = _single(context, "instant")
        if (
            not _plain_context(context)
            or identifier is None
            or ending is None
            or ending["text"] != instant["text"]
            or identifier["text"].strip().lstrip("0") != evidence.scope_context["cik"]
            or dict(identifier["attributes"]).get("scheme") != "http://www.sec.gov/CIK"
        ):
            continue
        amount = _debt_component(
            table,
            r,
            c,
            "ShortTermBorrowings",
            {**reference, "contextref": attrs.get("contextref", "")},
        )
        if amount is not None and amount >= 0:
            parts.setdefault(name, []).append(amount)
    return (
        bool(parts)
        and all(len(v) == 1 for v in parts.values())
        and sum((v[0] for v in parts.values()), Decimal(0)) == total
    )


def _debt_rounding(table: TableData, reference: dict[str, str]) -> Decimal:
    """原 decimals 给出显示精度；最多一个显示单位，未知精度不作容差。"""
    evidence = table.inline_source_evidence
    if evidence is None:
        return Decimal(0)
    quantum = Decimal(0)
    for bindings in evidence.cells.values():
        if len(bindings) != 1:
            continue
        attrs = dict(bindings[0]["attributes"])
        if any(attrs.get(k) != reference.get(k) for k in ("contextref", "unitref", "scale")):
            continue
        if attrs.get("name", "").partition(":")[2] not in {
            "LongTermDebt",
            "LongTermDebtCurrent",
            "LongTermDebtNoncurrent",
        }:
            continue
        decimals = attrs.get("decimals", "")
        if not re.fullmatch(r"-?\d{1,2}", decimals):
            continue
        quantum = max(quantum, Decimal(10) ** (-int(decimals) - int(attrs.get("scale", "0"))))
    return min(Decimal(1), quantum)


def _future_debt_table(table: TableData, row: int) -> bool:
    from app.facts.note_semantics import _local_introduction
    from app.ingest.normalize import parse_number

    if re.search(
        r"aggregate (?:annual )?maturities|scheduled (?:maturities|principal)|"
        r"future (?:maturities|principal)",
        _local_introduction(table),
        re.I,
    ):
        return True
    return (
        sum(
            bool(
                line
                and re.fullmatch(r"(?:19|20)\d{2}", str(line[table.label_column] or ""))
                and any(parse_number(c) is not None for c in line[table.label_column + 1 :] if c)
            )
            for line in table.grid[:row]
        )
        >= 2
    )


def debt_header(table: TableData, row: int, col: int, concept: str, end: date) -> str:
    """缺失/不可读的附注年份仅由原主表同指标完整余额日期补证。"""
    from app.facts.note_regions import balance_header
    from app.ingest.normalize import parse_number

    if concept == "ShortTermBorrowings" and borrowing_rate_summary(table, row, col):
        from dataclasses import replace

        # 唯一余额行之前已经验证只含年份表头；保留原始列关系，
        # 不让弱表头的零深度或行内利率说明遮住真正的年度列。
        table = replace(table, header_rows=row)
    header = balance_header(table, col, row=row)
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", header))
    if years:
        # 弱表头可能包含第一个未来付款桶；不得将真实日期列的冲突抹掉。
        bucket_years: set[str] = set()
        declared_years: set[str] = set()
        for line in table.grid[: table.header_rows]:
            first = str(line[table.label_column] or "")
            bucket = re.fullmatch(r"(?:19|20)\d{2}", first) and any(
                parse_number(c) is not None for c in line[table.label_column + 1 :] if c
            )
            target = bucket_years if bucket else declared_years
            target.update(re.findall(r"\b(?:19|20)\d{2}\b", " ".join(c for c in line if c)))
        if (
            years <= bucket_years
            and not (years & declared_years)
            and _future_debt_table(table, row)
            and debt_bridge_proven(table, row, col)
        ):
            header = re.sub(r"\b(?:19|20)\d{2}\b", "", header)
        else:
            return header
    evidence = table.inline_source_evidence
    if evidence is None or table.scale is None:
        return header
    number = parse_number(table.grid[row][col])
    if number is None:
        from app.ingest.inline_evidence import inline_fixed_zero

        bindings = evidence.cells.get((row, col), [])
        if len(bindings) == 1 and inline_fixed_zero(bindings[0], table.grid[row][col]):
            number = Decimal(0)
    if number is None:
        return header
    import unicodedata

    annotated = set(
        re.findall(
            r"(?<!\d)((?:19|20)\d{2})[1-9]\d?(?!\d)",
            unicodedata.normalize("NFKC", header),
        )
    )
    fiscal = int(next(iter(annotated))) if len(annotated) == 1 else end.year
    if len(annotated) > 1 or (annotated and not debt_fiscal_year_proven(table, fiscal, end)):
        return header
    if debt_fiscal_year_proven(table, fiscal, end) and (
        debt_primary_proven(table, concept, end, abs(number) * table.scale)
        or debt_bridge_proven(table, row, col)
    ):
        return header + " " + end.strftime("%B %d, %Y")
    if debt_primary_proven(table, concept, end, abs(number) * table.scale, header_year=end.year):
        return header + " " + end.strftime("%B %d, %Y")
    if not debt_bridge_proven(table, row, col):
        return header
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    for (r, c), bindings in evidence.cells.items():
        if len(bindings) != 1:
            continue
        original = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        if original not in {"LongTermDebtCurrent", "LongTermDebtNoncurrent"}:
            continue
        value = _debt_component(table, r, c, original, reference)
        if value is not None and debt_primary_proven(
            table, original, end, abs(value) * table.scale, header_year=end.year
        ):
            return header + " " + end.strftime("%B %d, %Y")
    return header


def debt_fiscal_year_proven(table: TableData, year: int, end: date) -> bool:
    """同原件合并年度主表的显示财年与真实年度 context 共同证明跨年财年标签。"""
    from app.facts.note_semantics import _annual_source_matches, _plain_context, _single

    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return False
    scope = evidence.scope_context
    starts = set()
    for source in scope.get("annual_sources", []):
        for contexts in source["contexts"].values():
            if len(contexts) != 1 or not _plain_context(contexts[0]):
                continue
            first, last = _single(contexts[0], "startdate"), _single(contexts[0], "enddate")
            if first is None or last is None or last["text"].strip() != end.isoformat():
                continue
            try:
                start = date.fromisoformat(first["text"].strip())
            except ValueError:
                continue
            if 350 <= (end - start).days <= 372:
                starts.add(start)
    return any(_annual_source_matches(scope, start, end, header_year=year) for start in starts)


def _lease_exclusion_proven(table: TableData, row: int, col: int) -> bool:
    """租赁另列的原始完整桥接只证明不含租赁的长期债务总额，不接收组合指标。"""
    from app.facts.note_semantics import _local_introduction
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or not re.search(
        r"long[- ]?term debt and (?:finance|capital) leases", _local_introduction(table), re.I
    ):
        return False
    bindings = evidence.cells.get((row, col), [])
    if len(bindings) != 1:
        return False
    reference = dict(bindings[0]["attributes"])
    total = _debt_component(table, row, col, "LongTermDebt", reference)
    if total is None or total < 0:
        return False
    leases, combined = [], []
    for (r, c), original in evidence.cells.items():
        if len(original) != 1 or r not in {row + 1, row + 2}:
            continue
        concept = dict(original[0]["attributes"]).get("name", "").partition(":")[2]
        label = debt_text(source_row_label(table, r))
        if (
            r == row + 1
            and concept in {"FinanceLeaseLiability", "CapitalLeaseObligations"}
            and re.fullmatch(r"(?:finance|capital) lease obligations", label)
        ):
            value = _debt_component(table, r, c, concept, reference)
            if value is not None and value >= 0:
                leases.append(value)
        if r == row + 2 and concept == "DebtAndCapitalLeaseObligations" and not label:
            value = _debt_component(table, r, c, concept, reference)
            if value is not None and value >= 0:
                combined.append(value)
    return len(leases) == len(combined) == 1 and total + leases[0] == combined[0]


def _generic_current(label: str) -> bool:
    text = re.sub(r"^less[: ,]+", "", debt_text(label))
    return text in {
        "current portion",
        "current maturities",
        "total current portion of debt",
        "current portion of debt",
        "amounts due within one year",
        "short-term portion",
    }


def _debt_partial_column(header: str) -> bool:
    roles = list(
        re.finditer(
            r"carrying (?:amount|value)|fair value|notional|principal|"
            r"face (?:value|amount)|level\s*[123]|(?:un)?observable inputs|interest rate",
            header,
            re.I,
        )
    )
    if roles and roles[-1][0].casefold().startswith("carrying "):
        return False
    return bool(
        _PARTIAL.search(header)
        or re.search(r"level\s*[123]|(?:un)?observable inputs", header, re.I)
    )


def _classified_debt_pair(table: TableData, row: int, col: int, concept: str) -> bool:
    """原始 Current/Noncurrent 相邻完整分类，可有未登记的本金/账面总额辅助行。"""
    from app.facts.source_semantics import source_row_label

    if concept not in {"LongTermDebtCurrent", "LongTermDebtNoncurrent"}:
        return False
    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    label = debt_text(source_row_label(table, row))

    def current_label(text: str) -> bool:
        return _generic_current(text) or debt_label_boundary(text) == "long_term_debt_current"

    def noncurrent_label(text: str) -> bool:
        return debt_label_boundary(text) == "long_term_debt" or text in {
            "long-term debt",
            "long-term debt, net",
            "total long-term debt",
            "total long-term debt, net",
            "net long-term debt",
            "total, net",
            "total long-term debt, carrying value",
        }

    if concept == "LongTermDebtCurrent" and not current_label(label):
        return False
    if concept == "LongTermDebtNoncurrent" and not noncurrent_label(label):
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    target = _debt_component(table, row, col, concept, reference)
    if target is None:
        return False
    for (r, c), bindings in evidence.cells.items():
        if len(bindings) != 1 or not 0 < abs(r - row) <= 3:
            continue
        original = dict(bindings[0]["attributes"]).get("name", "").partition(":")[2]
        other = debt_text(source_row_label(table, r))
        if (
            concept == "LongTermDebtCurrent"
            and r > row
            and original == "LongTermDebtNoncurrent"
            and noncurrent_label(other)
        ) or (
            concept == "LongTermDebtNoncurrent"
            and r < row
            and original == "LongTermDebtCurrent"
            and current_label(other)
        ):
            value = _debt_component(table, r, c, original, reference)
            if value is not None and (value >= 0 or original == "LongTermDebtCurrent"):
                return True
    return False


def _debt_column_conflict(header: str, metric: str) -> bool:
    text = debt_text(header)
    text = re.sub(_DEBT, "", text)
    text = re.sub(r"short[- ]term (?:borrowings|loans|debt)", "", text)
    roles = re.findall(r"non[- ]?current|current|long[- ]term|short[- ]term", text)
    noncurrent = any(
        r in {"noncurrent", "non-current", "non current", "long-term", "long term"} for r in roles
    )
    current = any(r in {"current", "short-term", "short term"} for r in roles)
    if current and not noncurrent:
        return metric in {"long_term_debt_total", "long_term_debt"}
    if noncurrent and not current:
        return metric in {"long_term_debt_total", "long_term_debt_current", "short_term_borrowings"}
    return False


def borrowing_rate_summary(table: TableData, row: int, col: int) -> bool:
    """唯一借款余额行的加权利率说明不充当金额口径或余额日期。"""
    import calendar
    from dataclasses import replace

    from app.facts.note_balances import balance_topic
    from app.facts.note_regions import balance_header
    from app.facts.note_semantics import _local_introduction
    from app.facts.source_semantics import source_row_label
    from app.ingest.normalize import parse_number

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    header = balance_header(replace(table, header_rows=row), col, row=row)
    if _debt_partial_column(header) or _debt_column_conflict(header, "short_term_borrowings"):
        return False
    label = debt_text(source_row_label(table, row))
    words = set(re.findall(r"[a-z]+", label))
    allowed = {
        "various",
        "weighted",
        "average",
        "interest",
        "rate",
        "rates",
        "and",
        "as",
        "of",
        "at",
        "respectively",
    }
    allowed.update(m.casefold() for m in [*calendar.month_name[1:], *calendar.month_abbr[1:]])
    if not {"weighted", "average"} <= words or not words <= allowed:
        return False
    topic = balance_topic(table) + " " + _local_introduction(table)
    if not re.search(r"short[- ]term (?:borrowings|loans|debt)", topic, re.I):
        return False
    attrs = dict(evidence.cells[row, col][0]["attributes"])
    money_rows = {
        r
        for (r, _), bs in evidence.cells.items()
        if any(dict(b["attributes"]).get("unitref") == attrs.get("unitref") for b in bs)
    }
    if money_rows != {row}:
        return False
    for r, line in enumerate(table.grid):
        if r == row:
            continue
        numbers = [number for c in line if (number := parse_number(c)) is not None]
        # 表头探测可以低估为零；只有目标行前的原始年份可作表头，
        # 其他可见金额行仍破坏“唯一完整余额行”的证明。
        if numbers and not (r < row and all(1900 <= n <= 2099 and n == int(n) for n in numbers)):
            return False
    return True
