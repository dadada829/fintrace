"""ADR-0069 B2.2：投资范围与列角色；不将证券类别或成本列视作完整余额。"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from app.ingest.models import TableData

INVESTMENT_RULES = {
    "ShortTermInvestments": ("short_term_investments", "point_in_time"),
    "MarketableSecurities": ("marketable_securities_total", "point_in_time"),
    "MarketableSecuritiesCurrent": ("marketable_securities_current", "point_in_time"),
    "MarketableSecuritiesNoncurrent": ("marketable_securities_noncurrent", "point_in_time"),
}
INVESTMENT_METRICS = frozenset(metric for metric, _ in INVESTMENT_RULES.values())
_PARTIAL_COLUMN = re.compile(r"\blevel\s*[123]\b|\b(?:un)?observable inputs\b", re.I)
_SUBSET = re.compile(
    r"cash|equity|debt|restricted|pledged|unrealized|realized|amortized|adjusted cost|cost basis|"
    r"gains?|losses?|contractual|maturities|due (?:in|after|within)|credit loss",
    re.I,
)


def investment_text(text: str) -> str:
    text = text.translate({ord(c): None for c in "\u200b\u200c\u200d\ufeff"})
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = text.replace("\u2011", "-").replace("\u2013", "-")
    text = re.sub(r"(?:\s*\(\d+(?:,\s*\d+)*\)|\s*[*\u2020])+\s*$", "", text)
    text = re.sub(
        r"^(marketable securities)\s+\d{1,2}[A-Z]?(?:,\s*\d{1,2}[A-Z]?)*\s*$",
        r"\1",
        text,
        flags=re.I,
    )
    return " ".join(text.casefold().split()).strip(" :,.()-")


def investment_label_boundary(label: str) -> str | None:
    text = investment_text(label)
    if _SUBSET.search(text):
        return None
    if re.fullmatch(r"(?:total )?short[- ]term investments", text):
        return "short_term_investments"
    for role, code in (
        (r"non[- ]?current|long[- ]term", "marketable_securities_noncurrent"),
        (r"current|short[- ]term", "marketable_securities_current"),
    ):
        if re.fullmatch(
            rf"(?:total )?(?:(?:{role}) marketable securities|"
            rf"marketable securities[ ,\-]+(?:{role})(?: portion)?)",
            text,
        ):
            return code
    if re.fullmatch(r"(?:total )?marketable securities(?:[, ]+total)?", text):
        return "marketable_securities_total"
    return None


def investment_row_boundary(table: TableData, row: int) -> str | None:
    from app.facts.source_semantics import source_row_label

    label = investment_text(
        re.sub(r"\s+\(amortized cost of .+\)\s*$", "", source_row_label(table, row), flags=re.I)
    )
    boundary = investment_label_boundary(label)
    if label not in {"marketable securities", "investment securities"}:
        return boundary
    section = _asset_section(table, row)
    return f"marketable_securities_{section}" if section else boundary


def _asset_section(table: TableData, row: int) -> str | None:
    from app.facts.source_semantics import source_row_label

    section = None
    for index in range(row):
        heading = investment_text(source_row_label(table, index))
        if heading == "current assets":
            section = "current"
        elif (
            heading == "non-current assets"
            or heading == "noncurrent assets"
            or heading == "total current assets"
        ):
            section = "noncurrent"
        elif heading == "total assets":
            section = None
    return section


def _subset_total(table: TableData, row: int, concept: str) -> bool:
    from app.facts.source_semantics import source_row_label

    label = investment_text(source_row_label(table, row))
    return concept == "MarketableSecurities" and bool(
        re.fullmatch(
            r"total (?:investments? in (?:debt|equity) securities|available-for-sale securities)",
            label,
        )
    )


def investment_class_label(label: str, concept: str) -> str | None:
    """原标准概念限定分类；短期投资的行名本身不能确定两种不同事实身份。"""
    text = investment_text(label)
    if (
        concept == "MarketableSecuritiesCurrent"
        and investment_label_boundary(label) == "short_term_investments"
    ):
        return "marketable_securities_current"
    if concept == "MarketableSecuritiesNoncurrent" and text == "long-term investments":
        return "marketable_securities_noncurrent"
    return investment_label_boundary(label)


def _subtotal_boundary(table: TableData, row: int) -> str | None:
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    money_rows = {r for r, _ in evidence.cells} if evidence else set()
    for index in range(row - 1, table.header_rows - 1, -1):
        if index in money_rows:
            continue
        label = investment_text(source_row_label(table, index))
        if label:
            return investment_label_boundary(label)
    return None


def investment_column_boundary(header: str) -> str | None:
    text = investment_text(header)
    if _SUBSET.search(text):
        return None
    if re.search(r"\bshort[- ]term investments\b", text):
        return "short_term_investments"
    if not re.search(r"\bmarketable securities\b", text):
        return None
    text = re.sub(r"\bnon[- ]?current\b", "noncurrent", text)
    noncurrent = bool(re.search(r"\bnoncurrent\b|\blong[- ]term\b", text))
    current = bool(re.search(r"\bcurrent\b|\bshort[- ]term\b", text))
    if current and noncurrent:
        return None
    return "marketable_securities_" + (
        "noncurrent" if noncurrent else "current" if current else "total"
    )


def investment_label_matches(table: TableData, row: int, col: int, concept: str) -> bool:
    from app.facts.source_semantics import source_row_label

    label = investment_text(source_row_label(table, row))
    header = investment_header(table, row, col)
    if _SUBSET.search(investment_text(header)) or _PARTIAL_COLUMN.search(header):
        return False
    expected = INVESTMENT_RULES[concept][0]
    if not label:
        return True  # 空白余额仍须用同原件的完整主表余额证明范围。
    if _subset_total(table, row, concept):
        return True  # 仍必须通过原主表完整组合勾稽，不因 Total 或标准概念单独放行。
    row_boundary = investment_class_label(label, concept)
    column_boundary = _column_class(header, concept)
    if label == "total assets measured at fair value":
        return column_boundary == expected
    if label == "subtotal":
        return _subtotal_boundary(table, row) == expected
    if label in {"total", "total investments"}:
        if column_boundary is not None:
            return column_boundary == expected
        topic = investment_text(_investment_introduction(table))
        if concept == "MarketableSecurities":
            return not re.search(r"cash|restricted|pledged", topic)
        return not re.search(r"cash|restricted|pledged", topic) and bool(
            re.search(r"marketable securities|short[- ]term investments", topic)
        )
    if row_boundary == expected:
        return column_boundary in {None, expected}
    return row_boundary == "marketable_securities_total" and column_boundary in {None, expected}


def investment_header(table: TableData, row: int, col: int) -> str:
    from app.facts.note_regions import _header_view, balance_header, row_dates, standalone_label

    header = balance_header(table, col, row=row)
    if not header:
        money_rows = table.inline_source_evidence.cells if table.inline_source_evidence else {}
        first = min((r for r, _ in money_rows), default=table.header_rows)
        header = _header_view(table, col, 0, first)
    start = next(
        (r for r in range(row - 1, -1, -1) if len(row_dates(standalone_label(table, r))) == 1), None
    )
    if start is not None:
        money = table.inline_source_evidence.cells if table.inline_source_evidence else {}
        end = min((r for r, _ in money if start < r <= row), default=row)
        if start > 0 and not any(r == start - 1 for r, _ in money):
            preceding = _header_view(table, col, start - 1, start)
            if re.search(r"fair value|carrying|level\s*[123]|\btotal\b", preceding, re.I):
                start -= 1
        local = _header_view(table, col, start, end)
        roles = (
            r"fair value|carrying|recorded basis|marketable securities|short[- ]term investments|"
            r"level\s*[123]|\btotal\b"
        )
        if not re.search(roles, investment_text(local)):
            # 同一列只声明一次计量角色、后续区域仅重述日期；不继承旧日期。
            import calendar

            month = "|".join([*calendar.month_name[1:], *calendar.month_abbr[1:]])
            inherited = re.sub(
                rf"\b(?:{month})\s+\d{{1,2}},?\s+\d{{4}}\b|\b(?:19|20)\d{{2}}\b",
                "",
                header,
                flags=re.I,
            )
            if re.search(roles, investment_text(inherited)):
                local = inherited + " " + local
        if re.search(
            roles,
            investment_text(local),
        ):
            header = local
    if not re.search(r"\b(?:19|20)\d{2}\b", header):
        introduction = _investment_introduction(table)
        dates = row_dates(introduction)
        if len(dates) == 1:
            header += " " + next(iter(dates)).strftime("%B %d, %Y")
    return header


def _investment_introduction(table: TableData) -> str:
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return ""
    from app.facts.note_regions import row_dates

    last = ""
    crossed_tables = 0
    visible_dates = row_dates(
        " ".join(str(cell or "") for row in table.grid[: table.header_rows + 1] for cell in row)
    )
    for block in evidence.scope_context["blocks"]:
        if block["ordinal"] == table.ordinal:
            return last
        if block["kind"] == "table":
            introduced_dates = row_dates(last)
            crossed_tables += 1
            if not (
                crossed_tables == 1
                and len(introduced_dates) == 2
                and visible_dates
                and visible_dates <= introduced_dates
            ):
                last = ""
        else:
            visible = (
                (block["text"] or "")
                .translate({ord(c): None for c in "\u200b\u200c\u200d\ufeff"})
                .strip()
            )
            if visible:
                last = visible
                crossed_tables = 0
    return ""


def investment_fixed_zero(binding: dict, visible_text: str | None) -> bool:
    from app.ingest.inline_evidence import inline_fixed_zero

    return inline_fixed_zero(binding, visible_text)


def investment_dot_decimal(binding: dict) -> bool:
    """官方新旧 dot-decimal 名称等价；其他数值变换不由此放行。"""
    prefix, _, name = dict(binding["attributes"]).get("format", "").partition(":")
    return name in {"num-dot-decimal", "numdotdecimal"} and bool(
        re.fullmatch(
            r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
            binding["namespaces"].get(prefix, ""),
        )
    )


def investment_primary_required(table: TableData, row: int, col: int, concept: str) -> bool:
    from app.facts.note_regions import balance_header
    from app.facts.source_semantics import source_row_label

    if not investment_text(source_row_label(table, row)):
        return True
    label = investment_text(source_row_label(table, row))
    header = investment_header(table, row, col)
    if label == "total assets measured at fair value" or _column_class(
        header, concept
    ) != investment_column_boundary(header):
        return True
    if label == "subtotal" or investment_class_label(label, concept) != investment_label_boundary(
        label
    ):
        return True
    if _subset_total(table, row, concept):
        return True
    if (
        concept == "MarketableSecurities"
        and investment_text(source_row_label(table, row)) in {"total", "total investments"}
        and investment_column_boundary(investment_header(table, row, col)) is None
        and not _whole_portfolio_introduction(table, header)
    ):
        return True
    return (
        concept in {"MarketableSecuritiesCurrent", "MarketableSecuritiesNoncurrent"}
        and (
            (
                investment_label_boundary(source_row_label(table, row))
                == "marketable_securities_total"
                and investment_row_boundary(table, row) != INVESTMENT_RULES[concept][0]
            )
            or investment_text(source_row_label(table, row)) == "total"
        )
        and investment_column_boundary(balance_header(table, col, row=row)) is None
    )


def _column_class(header: str, concept: str) -> str | None:
    boundary = investment_column_boundary(header)
    if boundary == "short_term_investments" and concept == "MarketableSecuritiesCurrent":
        return "marketable_securities_current"
    if concept == "MarketableSecuritiesNoncurrent" and re.search(
        r"\blong[- ]term investments\b", investment_text(header)
    ):
        return "marketable_securities_noncurrent"
    return boundary


def _whole_portfolio_introduction(table: TableData, header: str) -> bool:
    topic = investment_text(_investment_introduction(table))
    return (
        "marketable securities" in topic
        and not re.search(r"cash|debt|equity|restricted|pledged", topic)
        and bool(re.search(r"fair value|carrying|recorded basis", investment_text(header)))
    )


def investment_primary_proven(table: TableData, concept: str, end: date, amount: Decimal) -> bool:
    from app.facts.note_balances import primary_balance_proven

    if concept == "MarketableSecurities":
        from app.ingest.normalize import parse_number

        if primary_balance_proven(
            table,
            end,
            amount,
            concepts={concept},
            label_proven=lambda original, row: (
                investment_row_boundary(original, row) == "marketable_securities_total"
                or bool(
                    re.fullmatch(
                        r"(?:total )?investments,? at fair value",
                        investment_text(original.grid[row][original.label_column] or ""),
                    )
                )
            ),
        ):
            return True
        evidence = table.inline_source_evidence
        sources = (
            evidence.scope_context.get("balance_sources", [])
            if evidence and evidence.scope_context
            else []
        )
        parts: list[Decimal] = []
        for part in ("MarketableSecuritiesCurrent", "MarketableSecuritiesNoncurrent"):
            amounts = set()
            for source in sources:
                for cell in source["cells"]:
                    value = parse_number(source["grid"][cell["row"]][cell["col"]])
                    if (
                        value is None
                        and len(cell["bindings"]) == 1
                        and investment_fixed_zero(
                            cell["bindings"][0], source["grid"][cell["row"]][cell["col"]]
                        )
                    ):
                        value = Decimal(0)
                    if value is None or source["scale"] is None:
                        continue
                    base = value * source["scale"]
                    if primary_balance_proven(
                        table,
                        end,
                        base,
                        concepts={part},
                        label_proven=_primary_label_proven(part),
                    ):
                        amounts.add(base)
            if len(amounts) != 1:
                return False
            parts.append(next(iter(amounts)))
        return sum(parts) == amount
    return primary_balance_proven(
        table,
        end,
        amount,
        concepts={concept},
        label_proven=_primary_label_proven(concept),
    )


def _primary_boundary(table: TableData, row: int, concept: str) -> str | None:
    from app.facts.source_semantics import source_row_label

    label = source_row_label(table, row)
    if concept in {
        "MarketableSecuritiesCurrent",
        "MarketableSecuritiesNoncurrent",
    } and re.fullmatch(
        r"(?:investments? in )?marketable (?:debt|equity) securities", investment_text(label)
    ):
        section = _asset_section(table, row)
        return f"marketable_securities_{section}" if section else None
    classified = investment_class_label(label, concept)
    if classified != investment_label_boundary(label):
        return classified
    return investment_row_boundary(table, row)


def _primary_label_proven(concept: str) -> Callable[[TableData, int], bool]:
    def matches(table: TableData, row: int) -> bool:
        return _primary_boundary(table, row, concept) == INVESTMENT_RULES[concept][0]

    return matches
