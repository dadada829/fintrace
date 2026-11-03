"""ADR-0069 B1：简单期末余额语义；来源证明仍由公共附注校验执行。"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

from app.facts.note_regions import (
    balance_header,
    balance_row_days,
    clean_label,
    date_region_start,
    metric_region,
    receivable_allowance_label,
    row_dates,
)
from app.ingest.models import BlockData, BlockKind, StatementKind, TableData
from app.ingest.normalize import parse_number

BALANCE_RULES = {
    "AccountsReceivableNetCurrent": ("accounts_receivable_net", "point_in_time"),
    "Goodwill": ("goodwill", "point_in_time"),
    "IntangibleAssetsNetExcludingGoodwill": ("intangible_assets", "point_in_time"),
    "FiniteLivedIntangibleAssetsNet": ("intangible_assets", "point_in_time"),
}


_TOPIC = (
    r"(?:goodwill|(?:(?:purchased|acquired|identified|other)\s+)?intangible assets)"
    r"(?:\s+and\s+(?:purchased\s+)?intangible assets)?(?:\s+other than goodwill)?"
    r"(?:,?\s+net)?"
)


def capture_sections(
    parsed: Any, *, layout_tables: list[TableData] | None = None
) -> list[dict[str, Any]]:
    sections = []
    for table in [*parsed.tables, *(layout_tables or [])]:
        if table.inline_source_evidence and table.inline_source_evidence.cells:
            continue
        text = " ".join(
            dict.fromkeys(c.strip() for row in table.grid for c in row if c and c.strip())
        )
        text = clean_label(text)
        if len(text) <= 160 and (
            re.match(r"note\s+\d+\b", text, re.I)
            or re.fullmatch(r"\d{1,3}\.\s+[A-Za-z][A-Za-z ,/&()\-]+", text)
            or re.fullmatch(_TOPIC, text, re.I)
        ):
            sections.append({"ordinal": table.ordinal, "grid": table.grid})
    return sections


def balance_topic(table: TableData) -> str:
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return ""
    scope = evidence.scope_context
    sections = {s["ordinal"]: s for s in scope.get("section_tables", [])}
    heading = ""
    for block in scope["blocks"]:
        if block["ordinal"] == table.ordinal:
            return heading
        if block["ordinal"] in sections:
            heading = " ".join(c for row in sections[block["ordinal"]]["grid"] for c in row if c)
        else:
            text = (block["text"] or "").strip()
            numbered = re.match(r"^(?:note\s+\d+\b|\d{1,3}\.\s+|\([a-z]\)\s+)", text, re.I)
            topic = re.fullmatch(_TOPIC, clean_label(text), re.I)
            if block["kind"] == "heading" or (len(text) <= 160 and (numbered or topic)):
                heading = text
    return ""


def end_balance_year(table: TableData, row: int) -> str | None:
    from app.facts.source_semantics import source_row_label

    if not re.fullmatch(
        r"balance at (?:the )?end of (?:the )?year", source_row_label(table, row), re.I
    ):
        return None
    for index in range(row - 1, -1, -1):
        cells = {c.strip() for c in table.grid[index] if c and c.strip()}
        if len(cells) == 1:
            text = next(iter(cells))
            if re.fullmatch(r"(?:19|20)\d{2}", text):
                return text
    return None


def _matching_component(
    table: TableData, row: int, col: int, concept: str | None, reference: dict[str, str]
) -> Decimal | None:
    """只检查同原件、同 context/unit 的可见组成，不把组成生成另一条事实。"""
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
        or any(k.endswith(":nil") and v in {"true", "1"} for k, v in attrs.items())
        or (
            concept is not None
            and (
                local != concept
                or not re.fullmatch(
                    r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
                )
            )
        )
        or any(attrs.get(k) != reference.get(k) for k in ("contextref", "unitref", "scale"))
        or attrs.get("sign", "") not in {"", "-"}
    ):
        return None
    if attrs.get("format"):
        prefix, _, fmt = attrs["format"].partition(":")
        if fmt != "num-dot-decimal" or not re.fullmatch(
            r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
            binding["namespaces"].get(prefix, ""),
        ):
            return None
    text = table.grid[row][col] or ""
    # 原 HTML 会把右括号放在相邻格；只拼直接相邻的闭括号，不猜缺失标点。
    if text.startswith("(") and not text.endswith(")"):
        if col + 1 >= len(table.grid[row]) or table.grid[row][col + 1] != ")":
            return None
        text += ")"
    visible, raw = parse_number(text), parse_number(binding["text"])
    if (
        visible is None
        or raw is None
        or raw < 0
        or abs(visible) != raw
        or (attrs.get("sign") == "-" and visible > 0)
    ):
        return None
    return visible


def _simple_net_receivable(table: TableData, row: int, col: int) -> bool:
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    rows = [r for r in range(table.header_rows, row) if (r, col) in evidence.cells]
    if len(rows) != 2 or any(r > row and c == col for r, c in evidence.cells):
        return False
    if any(
        r not in rows and parse_number(table.grid[r][col]) is not None
        for r in range(table.header_rows, row)
    ):
        return False
    gross_row, allowance_row = rows
    gross_label = set(re.findall(r"[a-z]+", source_row_label(table, gross_row).casefold()))
    allowance_label = source_row_label(table, allowance_row).casefold()
    if not (
        gross_label & {"receivable", "receivables"}
        and gross_label <= {"accounts", "trade", "receivable", "receivables", "gross", "total"}
        and re.fullmatch(
            r"(?:less:?\s+)?allowance for (?:credit losses|doubtful accounts)", allowance_label
        )
    ):
        return False
    gross = _matching_component(table, gross_row, col, "AccountsReceivableGrossCurrent", reference)
    allowance = _matching_component(
        table, allowance_row, col, "AllowanceForDoubtfulAccountsReceivableCurrent", reference
    )
    net = parse_number(table.grid[row][col])
    return (
        gross is not None
        and allowance is not None
        and net is not None
        and gross >= 0
        and allowance <= 0
        and net >= 0
        and gross + allowance == net
    )


def _unlabelled_net_receivable(table: TableData, row: int, col: int) -> bool:
    if _simple_net_receivable(table, row, col):
        return True
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    start, end, topic = metric_region(table, row)
    words = set(re.findall(r"[a-z]+", topic.casefold()))
    if not (
        words & {"receivable", "receivables"}
        and words <= {"accounts", "trade", "receivable", "receivables", "net"}
    ):
        return False
    if any(r > row and r < end and c == col for r, c in evidence.cells):
        return False
    if any(parse_number(table.grid[r][col]) is not None for r in range(row + 1, end)):
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    components = []
    for concept in (
        "AccountsReceivableGrossCurrent",
        "AllowanceForDoubtfulAccountsReceivableCurrent",
    ):
        matches = [
            (r, value)
            for r in range(start, row)
            if (value := _matching_component(table, r, col, concept, reference)) is not None
        ]
        if len(matches) != 1:
            return False
        components.append(matches[0])
    (gross_row, gross), (allowance_row, allowance) = components
    gross_label = clean_label(source_row_label(table, gross_row)).casefold()
    allowance_label = clean_label(source_row_label(table, allowance_row)).casefold()
    if not (
        gross_row < allowance_row < row
        and re.fullmatch(r"total gross (?:amount|receivables?)", gross_label)
        and re.fullmatch(r"balance at (?:the )?end of (?:the )?year", allowance_label)
        and any(
            re.fullmatch(
                r"allowance for (?:credit losses|doubtful accounts):?",
                clean_label(source_row_label(table, r)),
                re.I,
            )
            for r in range(gross_row + 1, allowance_row)
        )
    ):
        return False
    net = parse_number(table.grid[row][col])
    return (
        net is not None and net >= 0 and gross >= 0 and allowance <= 0 and gross + allowance == net
    )


def _unlabelled_goodwill(table: TableData, row: int, col: int) -> bool:
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    start = date_region_start(table, row)
    if evidence is None or start is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    rows = sorted(r for r, c in evidence.cells if start < r < row and c == col)
    if len(rows) != 2:
        return False
    gross_row, impairment_row = rows
    if not (
        re.fullmatch(r"(?:gross )?goodwill", clean_label(source_row_label(table, gross_row)), re.I)
        and re.fullmatch(
            r"accumulated impairment losses?",
            clean_label(source_row_label(table, impairment_row)),
            re.I,
        )
    ):
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    gross = _matching_component(table, gross_row, col, "GoodwillGross", reference)
    impairment = _matching_component(
        table, impairment_row, col, "GoodwillImpairedAccumulatedImpairmentLoss", reference
    )
    net = parse_number(table.grid[row][col])
    return (
        gross is not None
        and impairment is not None
        and net is not None
        and gross >= 0
        and impairment <= 0
        and net >= 0
        and gross + impairment == net
    )


def _unlabelled_intangible_total(table: TableData, row: int, col: int) -> bool:
    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    if any(r > row and c == col for r, c in evidence.cells):
        return False
    # 净额列和同一合计行的原值/累计摊销共同证明结构；后续仍须主表总额边界。
    if not re.search(
        r"\bnet (?:carrying|book) (?:value|amount)\b", balance_header(table, col, row=row), re.I
    ):
        return False
    values: list[Decimal] = []
    for concept in (
        "FiniteLivedIntangibleAssetsGross",
        "FiniteLivedIntangibleAssetsAccumulatedAmortization",
    ):
        # Committer 从持久证据恢复时没有解析器的 cell_concepts 缓存。
        components = [c for r, c in evidence.cells if r == row and c != col]
        matches = [
            value
            for c in components
            if (value := _matching_component(table, row, c, concept, reference)) is not None
        ]
        if not matches and concept.endswith("Amortization"):
            # 只读原列头明确的合并抵减额，不把发行人扩展概念映射为标准事实。
            combined = [
                value
                for c in components
                if re.search(
                    r"accumulated amortization and impairment",
                    balance_header(table, c, row=row),
                    re.I,
                )
                and (value := _matching_component(table, row, c, None, reference)) is not None
            ]
            net = parse_number(table.grid[row][col])
            return (
                len(combined) == 1
                and combined[0] <= 0
                and net is not None
                and len(values) == 1
                and values[0] + combined[0] == net
            )
        if len(matches) != 1:
            return False
        if (concept.endswith("Gross") and matches[0] < 0) or (
            concept.endswith("Amortization") and matches[0] > 0
        ):
            return False
        values.append(matches[0])
    return True


def _book_value_intangible_total(table: TableData, row: int, col: int) -> bool:
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    headings = [
        r
        for r in range(row)
        if clean_label(source_row_label(table, r)).casefold() == "net book value"
        and not any(rr == r for rr, _ in evidence.cells)
    ]
    if not headings or any(r > row and c == col for r, c in evidence.cells):
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    values: list[tuple[int, Decimal]] = []
    for concept in ("IntangibleAssetsGross", "FiniteLivedIntangibleAssetsAccumulatedAmortization"):
        matches = [
            (r, value)
            for r in range(headings[-1])
            if (value := _matching_component(table, r, col, concept, reference)) is not None
        ]
        if not matches and concept == "IntangibleAssetsGross":
            deductions = [
                r
                for r in range(headings[-1])
                if re.fullmatch(
                    r"less:? accumulated amortization",
                    clean_label(source_row_label(table, r)),
                    re.I,
                )
                and not any(rr == r for rr, _ in evidence.cells)
            ]
            if len(deductions) == 1:
                # 公司扩展标签不作概念映射：原总额必须等于可见组成之和，
                # 且位于明确的“减累计摊销 / 净账面值”结构之前。
                candidates = [
                    (r, amount)
                    for r in range(table.header_rows, deductions[0])
                    if (amount := _matching_component(table, r, col, None, reference)) is not None
                ]
                if len(candidates) == 1:
                    gross_row, amount = candidates[0]
                    components = []
                    for r in range(table.header_rows, gross_row):
                        text = table.grid[r][col] or ""
                        if (
                            text.startswith("(")
                            and not text.endswith(")")
                            and col + 1 < len(table.grid[r])
                            and table.grid[r][col + 1] == ")"
                        ):
                            text += ")"
                        if (number := parse_number(text)) is not None:
                            components.append(number)
                    if components and all(n >= 0 for n in components) and sum(components) == amount:
                        matches = [(gross_row, amount)]
        if len(matches) != 1:
            return False
        values.append(matches[0])
    (gross_row, gross), (contra_row, contra) = values
    net = parse_number(table.grid[row][col])
    return (
        gross_row < contra_row < headings[-1] < row
        and gross >= 0
        and contra <= 0
        and net is not None
        and net >= 0
        and gross + contra == net
    )


def balance_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_row_label

    label = clean_label(source_row_label(table, row)).casefold()
    header = balance_header(table, col, row=row).casefold()
    topic = (introduction + " " + balance_topic(table)).casefold()
    if re.search(r"beginning|opening|impairment|write.off|gross|accumulated", label):
        return False
    if re.search(
        r"gross|accumulated|amortization expense|additions|acquisitions|impairment", header
    ):
        return False
    tokens = set(re.findall(r"[a-z]+", label))
    if concept == "AccountsReceivableNetCurrent":
        if not tokens:
            return _unlabelled_net_receivable(table, row, col)
        if receivable_allowance_label(label):
            return True
        return bool(tokens & {"receivable", "receivables"}) and tokens <= {
            "total",
            "trade",
            "accounts",
            "receivable",
            "receivables",
            "net",
        }
    if concept == "Goodwill":
        if not tokens:
            return "goodwill" in topic + header and _unlabelled_goodwill(table, row, col)
        if re.search(r"acqui(?:red|sitions?)", label):
            return False
        if tokens and tokens <= {"total", "goodwill", "net"}:
            return "goodwill" in tokens or "goodwill" in topic + header
        if tokens in ({"ending", "balance"}, {"closing", "balance"}):
            return "goodwill" in topic + header
        if re.fullmatch(r"balance at (?:the )?end of (?:the )?year", label):
            return "goodwill" in topic + header
        if balance_row_days(label) and re.match(r"^(?:balances? (?:as of|at)|as of|at)\b", label):
            return "goodwill" in topic + header
        if end_balance_year(table, row):
            return "goodwill" in topic and bool(re.search(r"total|consolidated", header))
        if row_dates(label) and re.match(r"^goodwill\s*(?:[-–—]|at\b|as of\b)", label):
            return bool(re.search(r"total|consolidated", header))
        return (
            bool(row_dates(label))
            and bool(re.fullmatch(r"balances? (?:as of|at) .+", label))
            and "goodwill" in topic + header
            and "total" in header
        )
    allowed = {"total", "intangible", "intangibles", "assets", "net"}
    if not tokens and concept == "FiniteLivedIntangibleAssetsNet":
        return "intangible" in topic and _unlabelled_intangible_total(table, row, col)
    if concept == "IntangibleAssetsNetExcludingGoodwill":
        if not tokens:
            return "intangible" in topic and _book_value_intangible_total(table, row, col)
        allowed |= {"acquired", "acquisition", "related", "identified"}
    if tokens and tokens <= allowed:
        return bool(tokens & {"intangible", "intangibles"}) or "intangible" in topic + header
    return False


def _explicit_balance_heading(blocks: list[dict[str, Any]], ordinal: int) -> bool:
    heading = False
    for block in blocks:
        if block["ordinal"] == ordinal:
            return heading
        if block["kind"] == "table":
            heading = False
        else:
            text = clean_label(block["text"] or "")
            compact = re.sub(r"\s+", "", text).casefold()
            if compact in {"consolidatedbalancesheet", "consolidatedbalancesheets"}:
                heading = True
            elif len(text) > 200:
                heading = False
    return False


def capture_balance_sources(parsed: Any) -> list[dict[str, Any]]:
    from app.facts.note_debt import DEBT_RULES
    from app.facts.note_investments import INVESTMENT_RULES
    from app.facts.note_maturities import MATURITY_RULES

    result = []
    blocks = [
        {"kind": b.block_type.value, "ordinal": b.source_table_ordinal, "text": b.text}
        for b in parsed.blocks
    ]
    for table in parsed.tables:
        evidence = table.inline_source_evidence
        if evidence is None or (
            table.statement_kind.value != "balance_sheet"
            and not (
                table.statement_kind.value == "other"
                and table.source_authority != "mda"
                and "Assets" in table.cell_concepts.values()
                and _explicit_balance_heading(blocks, table.ordinal)
            )
        ):
            continue
        cells = [
            {"row": row, "col": col, "bindings": evidence.cells.get((row, col), [])}
            for (row, col), concept in table.cell_concepts.items()
            if concept in {"IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"}
            or concept in MATURITY_RULES
            or concept in INVESTMENT_RULES
            or concept in DEBT_RULES
        ]
        if cells:
            result.append(
                {
                    "ordinal": table.ordinal,
                    "title": table.title,
                    "statement_kind": table.statement_kind.value,
                    "grid": table.grid,
                    "label_column": table.label_column,
                    "header_rows": table.header_rows,
                    "scale": table.scale,
                    "currency": table.currency,
                    "cells": cells,
                    "contexts": evidence.contexts,
                    "units": evidence.units,
                }
            )
    return result


def primary_balance_proven(
    table: TableData,
    end: date,
    amount: Decimal,
    *,
    concepts: set[str],
    label_proven: Callable[[TableData, int], bool],
    column_proven: Callable[[TableData, int, int], bool] | None = None,
) -> bool:
    """原主表的语义、原始绑定与金额共同佐证附注边界，不产出新事实。"""
    from app.facts.extractor import resolve_scopes
    from app.facts.models import Scope
    from app.facts.note_debt import DEBT_RULES
    from app.facts.note_investments import (
        INVESTMENT_RULES,
        investment_dot_decimal,
        investment_fixed_zero,
    )
    from app.facts.note_semantics import _nodes, _plain_context, _single

    evidence = table.inline_source_evidence
    if (
        evidence is None
        or evidence.scope_context is None
        or evidence.schema_version != "inline-source-v3"
    ):
        return False
    scope = evidence.scope_context
    blocks = [
        BlockData(
            block_type=BlockKind(b["kind"]),
            order_index=b["order"],
            text=b["text"],
            source_table_ordinal=b["ordinal"],
        )
        for b in scope["blocks"]
    ]
    for source in scope.get("balance_sources", []):
        kind = StatementKind(source.get("statement_kind", "balance_sheet"))
        if kind is not StatementKind.BALANCE_SHEET and not _explicit_balance_heading(
            scope["blocks"], source["ordinal"]
        ):
            continue
        original = TableData(
            grid=source["grid"],
            ordinal=source["ordinal"],
            title=source.get("title"),
            statement_kind=kind,
            label_column=source["label_column"],
            header_rows=source.get("header_rows", 0),
        )
        if resolve_scopes([original], blocks).get(original.ordinal) is not Scope.CONSOLIDATED:
            continue
        for cell in source["cells"]:
            row, col = cell["row"], cell["col"]
            if not label_proven(original, row) or (
                column_proven is not None and not column_proven(original, row, col)
            ):
                continue
            if len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            attrs = dict(binding["attributes"])
            prefix, _, concept = attrs.get("name", "").partition(":")
            nil = any(
                key.endswith(":nil")
                and value in {"1", "true"}
                and binding["namespaces"].get(key.split(":")[0])
                == "http://www.w3.org/2001/XMLSchema-instance"
                for key, value in attrs.items()
            )
            if nil or attrs.get("continuedat"):
                continue
            fixed_zero = (
                concept in INVESTMENT_RULES or concept in DEBT_RULES
            ) and investment_fixed_zero(binding, source["grid"][row][col])
            if attrs.get("format"):
                fmt_prefix, _, fmt = attrs["format"].partition(":")
                dot_decimal = (
                    concept in INVESTMENT_RULES or concept in DEBT_RULES
                ) and investment_dot_decimal(binding)
                if (
                    fmt != "num-dot-decimal" and not fixed_zero and not dot_decimal
                ) or not re.fullmatch(
                    r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
                    binding["namespaces"].get(fmt_prefix, ""),
                ):
                    continue
            if (
                binding.get("hidden")
                or len(attrs) != len(binding["attributes"])
                or concept not in concepts
                or not re.fullmatch(
                    r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
                )
            ):
                continue
            contexts = source["contexts"].get(attrs.get("contextref"), [])
            units = source["units"].get(attrs.get("unitref"), [])
            if len(contexts) != 1 or len(units) != 1 or not _plain_context(contexts[0]):
                continue
            identifier, instant = (
                _single(contexts[0], "identifier"),
                _single(contexts[0], "instant"),
            )
            if identifier is None or instant is None:
                continue
            if (
                identifier["text"].strip().lstrip("0") != scope["cik"]
                or dict(identifier["attributes"]).get("scheme") != "http://www.sec.gov/CIK"
                or instant["text"].strip() != end.isoformat()
            ):
                continue
            measures = _nodes(units[0], "measure")
            if len(measures) != 1 or _nodes(units[0], "divide"):
                continue
            prefix, _, currency = measures[0]["text"].strip().partition(":")
            if (
                measures[0]["namespaces"].get(prefix) != "http://www.xbrl.org/2003/iso4217"
                or currency != table.currency
                or source["currency"] != table.currency
            ):
                continue
            raw, visible = parse_number(binding["text"]), parse_number(source["grid"][row][col])
            if fixed_zero:
                raw = visible = Decimal(0)
            if raw is None or visible is None or source["scale"] is None:
                continue
            if not re.fullmatch(r"-?\d{1,2}", attrs.get("scale", "0")) or attrs.get(
                "sign", ""
            ) not in {"", "-"}:
                continue
            signed = -abs(raw) if attrs.get("sign") == "-" else raw
            if (
                signed * Decimal(10) ** int(attrs.get("scale", "0"))
                == visible * source["scale"]
                == amount
            ):
                return True
    return False


def finite_total_proven(table: TableData, end: date, amount: Decimal) -> bool:
    """有限寿命净额必须由原主表的全部无形资产边界佐证。"""

    def full_intangibles(original: TableData, row: int) -> bool:
        words = set(
            re.findall(r"[a-z]+", (original.grid[row][original.label_column] or "").casefold())
        )
        return (
            "intangible" in words
            and words <= {"total", "intangible", "assets", "net"}
            and not any(
                r != row
                and re.search(r"intangible|indefinite", line[original.label_column] or "", re.I)
                for r, line in enumerate(original.grid)
            )
        )

    return primary_balance_proven(
        table,
        end,
        amount,
        concepts={"IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"},
        label_proven=full_intangibles,
    )
