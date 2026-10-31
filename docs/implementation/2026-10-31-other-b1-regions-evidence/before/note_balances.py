"""ADR-0069 B1：简单期末余额语义；来源证明仍由公共附注校验执行。"""

from __future__ import annotations

import calendar
import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.ingest.header import header_path_levels
from app.ingest.models import BlockData, BlockKind, StatementKind, TableData
from app.ingest.normalize import parse_number

BALANCE_RULES = {
    "AccountsReceivableNetCurrent": ("accounts_receivable_net", "point_in_time"),
    "Goodwill": ("goodwill", "point_in_time"),
    "IntangibleAssetsNetExcludingGoodwill": ("intangible_assets", "point_in_time"),
    "FiniteLivedIntangibleAssetsNet": ("intangible_assets", "point_in_time"),
}


def balance_header(table: TableData, col: int) -> str:
    evidence = table.inline_source_evidence
    first_value = (
        min((r for r, _ in evidence.cells), default=table.header_rows)
        if evidence
        else table.header_rows
    )
    depth = min(table.header_rows, first_value)
    clean = TableData(grid=table.grid, spans=table.spans, header_rows=depth)
    header = " ".join(header_path_levels(clean).get(col, []))
    if not re.search(r"\b(?:19|20)\d{2}\b", header):
        # 日期可能只写在整表左上角；仅唯一完整日期且无其他年度时适用于各金额列。
        raw_header = " ".join(c for row in table.grid[:depth] for c in row if c)
        dates = row_dates(raw_header)
        years = set(re.findall(r"\b(?:19|20)\d{2}\b", raw_header))
        if len(dates) == 1:
            day = next(iter(dates))
            if years == {str(day.year)}:
                header += " " + day.strftime("%B %d, %Y")
    return header


def row_dates(label: str) -> set[date]:
    dates = set()
    for month in range(1, 13):
        for match in re.finditer(
            rf"\b(?:{calendar.month_name[month]}|{calendar.month_abbr[month]})\s+(\d{{1,2}}),?\s*(\d{{4}})\b",
            label,
            re.I,
        ):
            try:
                dates.add(date(int(match[2]), month, int(match[1])))
            except ValueError:
                return set()
    return dates


def capture_sections(parsed: Any) -> list[dict[str, Any]]:
    sections = []
    for table in parsed.tables:
        if table.inline_source_evidence and table.inline_source_evidence.cells:
            continue
        text = " ".join(
            dict.fromkeys(c.strip() for row in table.grid for c in row if c and c.strip())
        )
        if len(text) <= 160 and re.match(r"note\s+\d+\b", text, re.I):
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
            topic = re.fullmatch(
                r"(?:goodwill|(?:(?:purchased|acquired|identified|other)\s+)?intangible assets)"
                r"(?:\s+and\s+(?:purchased\s+)?intangible assets)?",
                text,
                re.I,
            )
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
    table: TableData, row: int, col: int, concept: str, reference: dict[str, str]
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
        or local != concept
        or not re.fullmatch(
            r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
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


def _unlabelled_net_receivable(table: TableData, row: int, col: int) -> bool:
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


def _unlabelled_intangible_total(table: TableData, row: int, col: int) -> bool:
    evidence = table.inline_source_evidence
    if evidence is None or len(evidence.cells.get((row, col), [])) != 1:
        return False
    reference = dict(evidence.cells[(row, col)][0]["attributes"])
    if any(r > row and c == col for r, c in evidence.cells):
        return False
    # 净额列和同一合计行的原值/累计摊销共同证明结构；后续仍须主表总额边界。
    if not re.search(
        r"\bnet (?:carrying|book) (?:value|amount)\b", balance_header(table, col), re.I
    ):
        return False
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
        if len(matches) != 1:
            return False
        if (concept.endswith("Gross") and matches[0] < 0) or (
            concept.endswith("Amortization") and matches[0] > 0
        ):
            return False
    return True


def balance_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_row_label

    label = source_row_label(table, row).casefold().strip()
    header = balance_header(table, col).casefold()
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
        return bool(tokens & {"receivable", "receivables"}) and tokens <= {
            "total",
            "trade",
            "accounts",
            "receivable",
            "receivables",
            "net",
        }
    if concept == "Goodwill":
        if re.search(r"acqui(?:red|sitions?)", label):
            return False
        if tokens and tokens <= {"total", "goodwill", "net"}:
            return "goodwill" in tokens or "goodwill" in topic + header
        if tokens in ({"ending", "balance"}, {"closing", "balance"}):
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
        allowed |= {"acquired", "acquisition", "related", "identified"}
    if tokens and tokens <= allowed:
        return bool(tokens & {"intangible", "intangibles"}) or "intangible" in topic + header
    return False


def capture_balance_sources(parsed: Any) -> list[dict[str, Any]]:
    result = []
    for table in parsed.tables:
        evidence = table.inline_source_evidence
        if table.statement_kind.value != "balance_sheet" or evidence is None:
            continue
        cells = [
            {"row": row, "col": col, "bindings": evidence.cells.get((row, col), [])}
            for (row, col), concept in table.cell_concepts.items()
            if concept in {"IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"}
        ]
        if cells:
            result.append(
                {
                    "ordinal": table.ordinal,
                    "title": table.title,
                    "grid": table.grid,
                    "label_column": table.label_column,
                    "scale": table.scale,
                    "currency": table.currency,
                    "cells": cells,
                    "contexts": evidence.contexts,
                    "units": evidence.units,
                }
            )
    return result


def finite_total_proven(table: TableData, end: date, amount: Decimal) -> bool:
    """有限寿命净额不能自动成为总无形资产；要求原主表明确汇总边界。"""
    from app.facts.extractor import resolve_scopes
    from app.facts.models import Scope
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
        original = TableData(
            grid=source["grid"],
            ordinal=source["ordinal"],
            title=source.get("title"),
            statement_kind=StatementKind.BALANCE_SHEET,
        )
        if resolve_scopes([original], blocks).get(original.ordinal) is not Scope.CONSOLIDATED:
            continue
        for cell in source["cells"]:
            row, col = cell["row"], cell["col"]
            label = source["grid"][row][source["label_column"]] or ""
            words = set(re.findall(r"[a-z]+", label.casefold()))
            if "intangible" not in words or not words <= {"total", "intangible", "assets", "net"}:
                continue
            if any(
                r != row
                and re.search(r"intangible|indefinite", line[source["label_column"]] or "", re.I)
                for r, line in enumerate(source["grid"])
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
            if attrs.get("format"):
                fmt_prefix, _, fmt = attrs["format"].partition(":")
                if fmt != "num-dot-decimal" or not re.fullmatch(
                    r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
                    binding["namespaces"].get(fmt_prefix, ""),
                ):
                    continue
            if (
                binding.get("hidden")
                or len(attrs) != len(binding["attributes"])
                or concept
                not in {"IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"}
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
