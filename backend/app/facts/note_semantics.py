"""ADR-0069：首批附注的共用资格判断；不查库、不写库。"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.facts.extractor import ExtractionResult

from app.facts.models import PeriodType, Scope
from app.facts.note_balances import (
    BALANCE_RULES,
    balance_header,
    balance_label_matches,
    capture_balance_sources,
    capture_sections,
    end_balance_year,
    finite_total_proven,
    row_dates,
)
from app.facts.note_banking import (
    BANKING_RULES,
    banking_header,
    banking_label_matches,
    capture_banking_headers,
)
from app.facts.note_cashflows import (
    CASH_FLOW_RULES,
    capture_cashflow_headers,
    cashflow_header,
    cashflow_label_matches,
)
from app.facts.note_debt import (
    DEBT_RULES,
    borrowing_rate_summary,
    debt_deduction_proven,
    debt_fiscal_year_proven,
    debt_header,
    debt_label_matches,
    debt_scope_proven,
)
from app.facts.note_durations import (
    DURATION_RULES,
    EXPENSE_METRICS,
    capture_duration_headers,
    duration_header,
    duration_label_matches,
    duration_period_matches,
)
from app.facts.note_fees import (
    FEE_EXPENSE,
    FEE_NAMESPACE,
    FEE_RULES,
    capture_fee_primary_sources,
    capture_fee_sections,
    fee_annual_period_matches,
    fee_nature_expense_annual,
    fee_period_header,
    fee_scope_matches,
)
from app.facts.note_investments import (
    INVESTMENT_RULES,
    investment_dot_decimal,
    investment_fixed_zero,
    investment_header,
    investment_label_matches,
    investment_primary_proven,
    investment_primary_required,
)
from app.facts.note_maturities import (
    MATURITY_RULES,
    maturity_label_matches,
    maturity_primary_proven,
    maturity_primary_required,
)
from app.facts.note_net_interest import (
    NET_INTEREST,
    capture_net_interest_headers,
    net_interest_bridge_agrees,
    net_interest_column_proof,
    net_interest_primary_agrees,
    net_interest_region,
)
from app.facts.note_regions import balance_row_days
from app.ingest.models import BlockData, BlockKind, Extractor, TableData
from app.ingest.normalize import normalize_text, parse_number

_INSTANCE = "http://www.xbrl.org/2003/instance"
_RULES = {
    "PropertyPlantAndEquipmentNet": ("property_plant_equipment", "point_in_time"),
    "InventoryNet": ("inventories", "point_in_time"),
    "IncomeTaxExpenseBenefit": ("income_tax_expense", "duration"),
    **BALANCE_RULES,
    **MATURITY_RULES,
    **INVESTMENT_RULES,
    **DEBT_RULES,
    **DURATION_RULES,
    **FEE_RULES,
    **CASH_FLOW_RULES,
    **BANKING_RULES,
}


@dataclass(frozen=True)
class NoteValue:
    metric_code: str
    value: Decimal
    period_type: PeriodType
    period_end: date
    period_start: date | None
    unit: str
    scale: int
    currency: str
    concept: str


def _nodes(root: dict[str, Any], local: str) -> list[dict[str, Any]]:
    result = (
        [root] if root.get("namespace") == _INSTANCE and root["tag"].split(":")[-1] == local else []
    )
    for child in root.get("children", []):
        result.extend(_nodes(child, local))
    return result


def _single(root: dict[str, Any], local: str) -> dict[str, Any] | None:
    nodes = _nodes(root, local)
    return nodes[0] if len(nodes) == 1 else None


def _plain_context(node: dict[str, Any]) -> bool:
    return (
        node.get("namespace") == _INSTANCE
        and node["tag"].split(":")[-1]
        in {"context", "entity", "identifier", "period", "instant", "startdate", "enddate"}
        and all(_plain_context(child) for child in node.get("children", []))
    )


def _label_matches(concept: str, label: str) -> bool:
    """概念与完整行名共同约束；词序/连接符变化不要求逐公司登记。"""
    singular = {"expenses": "expense", "benefits": "benefit", "taxes": "tax"}
    words = [singular.get(word, word) for word in re.findall(r"[a-z]+", label)]
    tokens = set(words)
    if concept == "PropertyPlantAndEquipmentNet":
        return (
            ("equipment" in tokens and "property" in tokens)
            or ("net" in tokens and tokens <= {"total", "net"})
        ) and tokens <= {
            "total",
            "property",
            "plant",
            "and",
            "equipment",
            "net",
            "leasehold",
            "improvements",
        }
    if concept == "InventoryNet":
        return bool(tokens & {"inventory", "inventories"}) and tokens <= {
            "total",
            "inventory",
            "inventories",
            "net",
        }
    return (
        bool(tokens & {"tax", "taxes"})
        and bool(tokens & {"expense", "benefit", "provision"})
        and tokens
        <= {
            "total",
            "provision",
            "for",
            "from",
            "income",
            "tax",
            "taxes",
            "expense",
            "benefit",
            "benefits",
            "and",
            "net",
        }
    )


def _local_introduction(table: TableData) -> str:
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return ""
    preceding: list[str] = []
    for block in evidence.scope_context["blocks"]:
        if block["ordinal"] == table.ordinal:
            break
        if block["kind"] == "table":
            preceding = []
        elif block["text"] and block["text"].strip():
            preceding.append(block["text"])
    else:
        return ""
    # 只使用直接引入该表的段落，不能从整份年报任意找到一个主题词。
    return preceding[-1] if preceding else ""


def _total_with_topic(table: TableData, row: int, col: int, concept: str, label: str) -> bool:
    carrying = label in {"net book value", "net carrying amount", "net carrying value"}
    if not (label == "total" or carrying or (label == "" and concept == "IncomeTaxExpenseBenefit")):
        return False
    if any(
        col < len(line) and parse_number(line[col]) is not None for line in table.grid[row + 1 :]
    ):
        return False
    introduction = _local_introduction(table)
    if concept == "InventoryNet":
        return not carrying and bool(re.search(r"\binventor(?:y|ies)\b", introduction, re.I))
    if concept == "PropertyPlantAndEquipmentNet":
        return bool(re.search(r"\bproperty\b.*\bequipment\b.*\bnet\b", introduction, re.I))
    if carrying or not re.search(r"\bincome tax", introduction, re.I):
        return False
    # 无标签合计要求完整的当期/递延组成，并从原格勾稽，不能仅靠概念标签。
    from app.facts.source_semantics import source_row_label

    components = []
    for index in range(table.header_rows, row):
        text = source_row_label(table, index).casefold()
        if not re.search(r"\b(?:current|deferred)\b", text) or not re.search(r"\btax", text):
            return False
        number = parse_number(table.grid[index][col])
        if number is None:
            return False
        components.append((text, number))
    return (
        len(components) == 2
        and all(any(word in text for text, _ in components) for word in ("current", "deferred"))
        and sum(number for _, number in components) == parse_number(table.grid[row][col])
    )


_RAW_INCOME_TITLE = re.compile(
    r"(?:(?:consolidated stat\s*ements? of|statements? of consolidated) "
    r"(?:income(?: \(loss\))?|profit or loss|operations|earnings)"
    r"(?: and (?:other )?comprehensive income)?|"
    r"consolidated results of operations|consolidated (?:income|earnings) statements?)"
    r"(?: for (?:the )?years? ended (?:[A-Za-z]+ \d{1,2},?|\d{1,2} [A-Za-z]+)"
    r"(?: \d{4}(?:,? (?:and )?\d{4})*)?)?",
    re.I,
)


_ANNUAL_DECLARATION = re.compile(
    r"(?:for (?:the )?)?(?:fiscal )?years? ended "
    r"(?:[A-Za-z]+ \d{1,2}(?:,? \d{4})?|\d{1,2} [A-Za-z]+(?: \d{4})?)"
    r"(?:,? (?:and )?\d{4})*"
    r"(?:(?:,? (?:and )?)[A-Za-z]+ \d{1,2},? \d{4})*,?",
    re.I,
)


def _annual_declarations(texts: list[str]) -> list[str]:
    """只拼接紧邻且语法完整的原年度声明续行；正文会截断续接。"""
    declarations: list[str] = []
    adjacent = False
    for text in texts:
        if adjacent and _ANNUAL_DECLARATION.fullmatch(declarations[-1] + " " + text):
            declarations[-1] += " " + text
        elif _ANNUAL_DECLARATION.fullmatch(text):
            declarations.append(text)
            adjacent = True
        else:
            adjacent = False
    return declarations


def _annual_dates(declaration: str) -> set[date]:
    """完整声明可共用一个月日列举多年；不从金额 context 补日期。"""
    shorthand = re.fullmatch(
        r"(?:for (?:the )?)?(?:fiscal )?years? ended "
        r"([A-Za-z]+ \d{1,2}),? (\d{4}(?:,? (?:and )?\d{4})*),?",
        declaration,
        re.I,
    )
    if shorthand:
        return {
            d
            for year in re.findall(r"\b\d{4}\b", shorthand[2])
            for d in row_dates(shorthand[1] + ", " + year)
        }
    return row_dates(declaration)


def _annual_sources(
    parsed: Any, *, layout_tables: list[TableData] | None = None
) -> list[dict[str, Any]]:
    """冻结同原件年度合并利润表的原始表头、标签和上下文，不缓存准入结论。"""
    # 部分完整利润表仍被分类为 other；只补原始独立标题证据，不提升表的权威度。
    preceding_titles = {}
    from app.ingest.normalize import detect_unit_declaration
    from app.ingest.statements import consolidated_statement_heading

    previous_title = ""
    previous_declaration = ""
    layout = {t.ordinal: t for t in layout_tables or []}
    for block in parsed.blocks:
        text = normalize_text(block.text or "")
        combined = previous_declaration + " " + text
        declaration = (
            text
            if _ANNUAL_DECLARATION.fullmatch(text)
            else combined
            if previous_declaration and _ANNUAL_DECLARATION.fullmatch(combined)
            else ""
        )
        previous_declaration = declaration
        if block.block_type.value == "table":
            heading = layout.get(block.source_table_ordinal)
            texts = (
                list(dict.fromkeys(c for line in heading.grid for c in line if c))
                if heading
                else []
            )
            texts = [normalize_text(t) for t in texts]
            income_titles = [t for t in texts if _RAW_INCOME_TITLE.fullmatch(t)]
            if len(income_titles) == 1 and all(
                t == income_titles[0]
                or detect_unit_declaration(t)[2] == "declaration"
                or re.fullmatch(r"[A-Za-z0-9 &.,'’()\-]+ (?:and|&) subsidiaries", t, re.I)
                for t in texts
            ):
                # 排版表可将发行人、独立集团标题和单位分别写在三行。
                # 正文、其他表题或数据均不能被跳过以取得年度证明。
                previous_title = income_titles[0]
                continue
            if previous_title:
                preceding_titles[block.source_table_ordinal] = previous_title
            previous_title = ""
        elif _RAW_INCOME_TITLE.fullmatch(text) or consolidated_statement_heading(text) == "income":
            previous_title = text
        elif (
            detect_unit_declaration(text)[2] != "declaration"
            and not declaration
            and text.strip("\u200b\u200c\u200d\ufeff ")
        ):
            previous_title = ""
    sources = []
    for table in parsed.tables:
        evidence = table.inline_source_evidence
        if evidence is None or table.source_authority == "mda":
            continue
        raw_title = next(
            (
                normalize_text(cell)
                for row in table.grid[: table.header_rows]
                for cell in row
                if cell and _RAW_INCOME_TITLE.fullmatch(normalize_text(cell))
            ),
            preceding_titles.get(table.ordinal),
        )
        if table.statement_kind.value != "income_statement" and raw_title is None:
            continue
        sources.append(
            {
                "ordinal": table.ordinal,
                "title": raw_title or table.title,
                "grid": table.grid[: table.header_rows],
                "cells": [
                    {"col": col, "bindings": bindings}
                    for (row, col), bindings in evidence.cells.items()
                    if row >= table.header_rows
                ],
                "contexts": evidence.contexts,
            }
        )
    return sources


def _annual_source_matches(
    scope: dict[str, Any], start: date, end: date, *, header_year: int | None = None
) -> bool:
    from app.ingest.header import header_path_levels
    from app.ingest.statements import consolidated_statement_heading

    for source in scope.get("annual_sources", []):
        preceding: list[str] = []
        for block in scope.get("blocks", []):
            if block["ordinal"] == source["ordinal"]:
                break
            if block["kind"] == "table":
                preceding = []
            elif block["text"] and block["text"].strip():
                preceding.append(normalize_text(block["text"]))
                preceding = preceding[-4:]
        title = source.get("title") or ""
        # 独立 Statement of Income + 紧邻发行人 and Subsidiaries 也是原集团标题。
        group_title = len(preceding) >= 2 and (
            re.fullmatch(r"statements? of (?:income|operations|earnings)", preceding[-2], re.I)
            and re.fullmatch(r"[A-Za-z0-9 &.,'’()\-]+ (?:and|&) subsidiaries", preceding[-1], re.I)
        )
        if not group_title and not (
            _RAW_INCOME_TITLE.fullmatch(title) or consolidated_statement_heading(title) == "income"
        ):
            continue
        grid = source["grid"]
        headings = " ".join(cell for row in grid for cell in row if cell)
        if re.search(r"\bquarter|\b(?:three|six|nine|3|6|9) months?\b", headings, re.I):
            continue
        annual_blocks = _annual_declarations(preceding)
        # 原排版表可把年度声明与完整集团标题写在同一独立单元格。
        if _RAW_INCOME_TITLE.fullmatch(title):
            headings += " " + title
        if len(annual_blocks) == 1:
            headings += " " + annual_blocks[0]
        if not re.search(r"years? ended|fiscal years?", headings, re.I) and header_year is None:
            continue
        if header_year is not None and not 350 <= (end - start).days <= 372:
            continue
        headers = header_path_levels(TableData(grid=grid, header_rows=len(grid)))
        for cell in source["cells"]:
            if len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            attrs = dict(binding["attributes"])
            if len(attrs) != len(binding["attributes"]) or binding.get("hidden"):
                continue
            contexts = source["contexts"].get(attrs.get("contextref"), [])
            if len(contexts) != 1 or not _plain_context(contexts[0]):
                continue
            context = contexts[0]
            identifier = _single(context, "identifier")
            first, last = _single(context, "startdate"), _single(context, "enddate")
            if identifier is None or first is None or last is None:
                continue
            if (
                dict(identifier["attributes"]).get("scheme") != "http://www.sec.gov/CIK"
                or identifier["text"].strip().lstrip("0") != scope["cik"]
                or first["text"].strip() != start.isoformat()
                or last["text"].strip() != end.isoformat()
            ):
                continue
            header = " ".join(headers.get(cell["col"], []))
            if not re.search(r"\b(?:19|20)\d{2}\b", header):
                # 原年度利润表的货币符号列与值列共享左侧最近的年份列头。
                left = [
                    c
                    for c, levels in headers.items()
                    if c < cell["col"] and re.search(r"\b(?:19|20)\d{2}\b", " ".join(levels))
                ]
                if left:
                    header += " " + " ".join(headers[max(left)])
            if set(re.findall(r"\b(?:19|20)\d{2}\b", header)) != {
                str(header_year if header_year is not None else end.year)
            }:
                continue
            dates = [
                (month, int(match[1]))
                for month in range(1, 13)
                if (
                    match := re.search(
                        rf"\b(?:{calendar.month_name[month]}|{calendar.month_abbr[month]})\s+(\d{{1,2}})\b",
                        header,
                        re.I,
                    )
                )
            ]
            if _RAW_INCOME_TITLE.fullmatch(title):
                dates += [
                    (month, int(match[1]))
                    for month in range(1, 13)
                    if (
                        match := re.search(
                            rf"\b{calendar.month_name[month]}\s+(\d{{1,2}})\b",
                            title,
                            re.I,
                        )
                    )
                ]
            if annual_blocks and (full_dates := _annual_dates(annual_blocks[0])):
                if {d for d in full_dates if d.year == end.year} != {end}:
                    continue
            elif annual_blocks:
                dates += [
                    (month, int(match[1]))
                    for month in range(1, 13)
                    if (
                        match := re.search(
                            rf"\b{calendar.month_name[month]}\s+(\d{{1,2}})\b",
                            annual_blocks[0],
                            re.I,
                        )
                    )
                ]
                dates += [
                    (month, int(match[1]))
                    for month in range(1, 13)
                    if (
                        match := re.search(
                            rf"\b(\d{{1,2}})\s+{calendar.month_name[month]}\b",
                            annual_blocks[0],
                            re.I,
                        )
                    )
                ]
            if all(day == (end.month, end.day) for day in dates):
                return True
    return False


def qualify_note(
    table: TableData,
    row: int,
    col: int,
    *,
    entity_cik: str | None = None,
    source_hash: str | None = None,
    entity_identifier: tuple[str, str] | None = None,
) -> tuple[NoteValue | None, str | None]:
    from app.facts.note_debt import debt_value_view
    from app.facts.note_fees_esef import ESEF_SCHEMAS, qualify_esef_fee

    if table.inline_source_evidence and table.inline_source_evidence.schema_version in ESEF_SCHEMAS:
        return qualify_esef_fee(
            table, row, col, source_hash=source_hash, entity_identifier=entity_identifier
        )
    table = debt_value_view(table)
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return None, "legacy_evidence_missing"
    if table.extractor is not Extractor.HTML_TABLE or evidence.schema_version not in {
        "inline-source-v1",
        "inline-source-v2",
        "inline-source-v3",
    }:
        return None, "unsupported_type"
    if not re.fullmatch(r"[0-9a-f]{64}", evidence.source_sha256):
        return None, "source_mismatch"
    if table.source_authority == "mda":
        return None, "unsupported_type"
    if source_hash is not None and evidence.source_sha256 != source_hash:
        return None, "source_mismatch"
    bindings = evidence.cells.get((row, col), [])
    if len(bindings) != 1:
        return None, "ambiguous_binding"
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    if len(attrs) != len(binding["attributes"]):
        return None, "ambiguous_binding"
    name = attrs.get("name", "")
    prefix, _, concept = name.partition(":")
    namespace = binding["namespaces"].get(prefix)
    namespace_valid = (
        namespace == FEE_NAMESPACE
        if concept in FEE_RULES
        else bool(re.fullmatch(r"https?://fasb.org/us-gaap/[^/]+", namespace or ""))
    )
    if concept not in _RULES or not namespace_valid:
        return None, "unsupported_type"
    if binding.get("hidden") or attrs.get("continuedat") or attrs.get("xsi:nil") in {"true", "1"}:
        return None, "ambiguous_binding"
    contexts = evidence.contexts.get(attrs.get("contextref", ""), [])
    units = evidence.units.get(attrs.get("unitref", ""), [])
    if len(contexts) != 1 or len(units) != 1:
        return None, "resource_missing" if not contexts or not units else "resource_conflict"
    context = contexts[0]
    identifier = _single(context, "identifier")
    cik = evidence.scope_context.get("cik")
    if (
        not cik
        or identifier is None
        or dict(identifier["attributes"]).get("scheme") != "http://www.sec.gov/CIK"
    ):
        return None, "entity_mismatch"
    if identifier["text"].strip().lstrip("0") != cik or (
        entity_cik is not None and entity_cik.lstrip("0") != cik
    ):
        return None, "entity_mismatch"
    # context entity 下存在 segment/scenario 时，首批不猜维度或其他限定的含义。
    if _nodes(context, "segment") or _nodes(context, "scenario"):
        return None, "dimension_unsupported"
    if not _plain_context(context):
        return None, "dimension_unsupported"
    from app.facts.extractor import resolve_scopes

    blocks = [
        BlockData(
            block_type=BlockKind(b["kind"]),
            order_index=b["order"],
            text=b["text"],
            source_table_ordinal=b["ordinal"],
        )
        for b in evidence.scope_context["blocks"]
    ]
    excluded: set[int] = set()
    group_scope = (
        resolve_scopes([table], blocks, excluded_groups=excluded).get(table.ordinal)
        is Scope.CONSOLIDATED
    )
    if table.ordinal in excluded or (
        not group_scope and concept != NET_INTEREST and concept not in FEE_RULES
    ):
        return None, "scope_unproven"
    metric, kind = _RULES[concept]
    if concept == "IncomeTaxExpenseBenefit":
        text = " ".join(cell for line in table.grid for cell in line if cell)
        # 金额组成表可以附带一行有效税率；税率桥接/调节表仍不属于本批。
        reconciliation = re.search(r"statutory.*(?:tax|rate)|computed expected tax", text, re.I)
        components = all(re.search(rf"\b{word}\b", text, re.I) for word in ("current", "deferred"))
        if reconciliation or ("%" in text and not components):
            return None, "unsupported_type"
    from app.facts.source_semantics import source_row_label

    label = normalize_text(source_row_label(table, row)).casefold().strip()
    net_interest_proof = None
    net_interest_period = None
    nature_expense_annual = False
    if concept == NET_INTEREST:
        net_interest_header, net_interest_period = net_interest_region(table, row)
        net_interest_proof = net_interest_column_proof(
            table,
            net_interest_header,
            col,
            label,
            _local_introduction(table),
            group_scope=group_scope,
        )
        label_ok = net_interest_proof is not None
    elif concept in FEE_RULES:
        nature_expense_annual = (
            concept == FEE_EXPENSE
            and group_scope
            and fee_nature_expense_annual(table, row, label, context)
        )
        label_ok = fee_scope_matches(
            table,
            row,
            col,
            concept,
            label,
            attrs["contextref"],
            group_scope=group_scope,
            nature_expense_annual=nature_expense_annual,
        )
    elif concept in BANKING_RULES:
        label_ok = banking_label_matches(table, row, col, concept, _local_introduction(table))
    elif concept in CASH_FLOW_RULES:
        label_ok = cashflow_label_matches(table, row, col, concept, _local_introduction(table))
    elif concept in DURATION_RULES:
        label_ok = duration_label_matches(table, row, col, concept, _local_introduction(table))
    elif concept in DEBT_RULES:
        label_ok = debt_label_matches(table, row, col, concept)
    elif concept in INVESTMENT_RULES:
        label_ok = investment_label_matches(table, row, col, concept)
    elif concept in MATURITY_RULES:
        label_ok = maturity_label_matches(table, row, concept, _local_introduction(table))
    elif concept in BALANCE_RULES:
        label_ok = balance_label_matches(table, row, col, concept, _local_introduction(table))
    else:
        label_ok = _label_matches(concept, label) or _total_with_topic(
            table, row, col, concept, label
        )
    if not label_ok:
        return None, "unsupported_type"
    instant, start, end = (_single(context, t) for t in ("instant", "startdate", "enddate"))
    try:
        if kind == "point_in_time":
            if instant is None or start is not None or end is not None:
                return None, "period_conflict"
            period_end, period_start = date.fromisoformat(instant["text"].strip()), None
        else:
            if instant is not None or start is None or end is None:
                return None, "period_conflict"
            period_start, period_end = (
                date.fromisoformat(start["text"].strip()),
                date.fromisoformat(end["text"].strip()),
            )
            # 年度资格来自原始列头/标题；日数只作额外拒绝异常期间的防线。
            headings = " ".join(cell for r in table.grid[: table.header_rows] for cell in r if cell)
            if concept in DURATION_RULES or concept in CASH_FLOW_RULES or concept in FEE_RULES:
                annual_ok = duration_period_matches(
                    table,
                    col,
                    period_start,
                    period_end,
                    local_period=net_interest_period,
                    annual_source_matches=_annual_source_matches(
                        evidence.scope_context,
                        period_start,
                        period_end,
                        header_year=(
                            period_end.year
                            if concept in CASH_FLOW_RULES or concept in FEE_RULES
                            else None
                        ),
                    )
                    or nature_expense_annual
                    or (
                        concept in FEE_RULES
                        and fee_annual_period_matches(
                            evidence.scope_context, period_start, period_end
                        )
                    )
                    or (
                        concept in CASH_FLOW_RULES
                        and re.search(
                            r"\byears? ended\b|\bfiscal years?\b|\b(?:twelve|12) months ended\b",
                            cashflow_header(table, row, col),
                            re.I,
                        )
                        is not None
                    ),
                )
                if not annual_ok:
                    return None, "period_conflict"
            elif (
                not (
                    re.search(r"years? ended|fiscal years?", headings, re.I)
                    or _annual_source_matches(evidence.scope_context, period_start, period_end)
                )
                or not 350 <= (period_end - period_start).days <= 372
            ):
                return None, "period_conflict"
    except ValueError:
        return None, "period_conflict"
    from app.ingest.header import header_path_levels

    header = " ".join(header_path_levels(table).get(col, []))
    if concept in CASH_FLOW_RULES:
        header = cashflow_header(table, row, col)
    elif concept in DURATION_RULES or concept in FEE_RULES:
        # 全年合计可用同一原始表头区域的唯一完整日期；显式列年冲突仍保留。
        header = (
            fee_period_header(table, row, col)
            if concept in FEE_RULES
            else net_interest_period or duration_header(table, col, row=row)
        )
    if (
        concept in BALANCE_RULES
        or concept in MATURITY_RULES
        or concept in INVESTMENT_RULES
        or concept in DEBT_RULES
        or concept in BANKING_RULES
    ):
        header = (
            banking_header(table, row, col)
            if concept in BANKING_RULES
            else investment_header(table, row, col)
            if concept in INVESTMENT_RULES
            else debt_header(table, row, col, concept, period_end)
            if concept in DEBT_RULES
            else balance_header(table, col, row=row)
        )
        rate_description = concept == "ShortTermBorrowings" and borrowing_rate_summary(
            table, row, col
        )
        days = set() if rate_description else balance_row_days(label)
        dates = row_dates(label) if days else set()
        if days and days != {(period_end.month, period_end.day)}:
            return None, "period_conflict"
        if dates and dates != {period_end}:
            return None, "period_conflict"
        if not re.search(r"\b(?:19|20)\d{2}\b", header) and dates:
            header = period_end.strftime("%B %d, %Y")
        if not re.search(r"\b(?:19|20)\d{2}\b", header) and concept == "Goodwill":
            header = end_balance_year(table, row) or header
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", header))
    if (
        concept in DEBT_RULES
        and len(years) == 1
        and years != {str(period_end.year)}
        and debt_fiscal_year_proven(table, int(next(iter(years))), period_end)
    ):
        years = {str(period_end.year)}
    if years != {str(period_end.year)}:
        return None, "period_conflict"
    for month in range(1, 13):
        found = re.search(
            rf"\b(?:{calendar.month_name[month]}|{calendar.month_abbr[month]})\s+(\d{{1,2}})\b",
            header,
            re.I,
        )
        if found and (month, int(found[1])) != (period_end.month, period_end.day):
            return None, "period_conflict"
    measures = _nodes(units[0], "measure")
    if len(measures) != 1 or _nodes(units[0], "divide"):
        return None, "unit_unsupported"
    measure = measures[0]
    pfx, _, currency = measure["text"].strip().partition(":")
    if (
        measure["namespaces"].get(pfx) != "http://www.xbrl.org/2003/iso4217"
        or currency != table.currency
    ):
        return None, "unit_unsupported"
    fmt = attrs.get("format")
    fixed_zero = (
        concept in INVESTMENT_RULES or concept in DEBT_RULES or concept in CASH_FLOW_RULES
    ) and investment_fixed_zero(binding, table.grid[row][col])
    if fmt:
        pfx, _, local = fmt.partition(":")
        dot_decimal = (
            concept in INVESTMENT_RULES
            or concept in DEBT_RULES
            or concept in DURATION_RULES
            or concept in CASH_FLOW_RULES
            or concept in BANKING_RULES
            or concept in FEE_RULES
        ) and investment_dot_decimal(binding)
        if (local != "num-dot-decimal" and not fixed_zero and not dot_decimal) or not re.fullmatch(
            r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
            binding["namespaces"].get(pfx, ""),
        ):
            return None, "format_unsupported"
    if not re.fullmatch(r"-?\d{1,2}", attrs.get("scale", "0")) or attrs.get("sign", "") not in {
        "",
        "-",
    }:
        return None, "value_mismatch"
    raw_number, visible = parse_number(binding["text"]), parse_number(table.grid[row][col])
    if fixed_zero:
        raw_number = visible = Decimal(0)
    if raw_number is None or visible is None or table.scale is None or table.unit is None:
        return None, "value_mismatch"
    # sign 解释为负号时使用绝对量，避免可见括号导致二次取负。
    signed = -abs(raw_number) if attrs.get("sign") == "-" else raw_number
    exponent = int(attrs.get("scale", "0"))
    if (
        (concept == FEE_EXPENSE or (concept in DURATION_RULES and metric in EXPENSE_METRICS))
        and signed > 0
        and visible < 0
        and signed * Decimal(10) ** exponent == -visible * table.scale
    ):
        # 完整费用行、集团原始绑定及全年证据已成立；括号为利润桥接减项。
        # 收益、损失和原始负费用绑定不走该变换，持久源格仍保留负展示值。
        visible = -visible
    if (
        concept in {"LongTermDebtCurrent", "ShortTermBorrowings"}
        and signed > 0
        and visible < 0
        and signed * Decimal(10) ** exponent == -visible * table.scale
        and debt_deduction_proven(
            table, row, col, period_end, -visible * table.scale, concept=concept
        )
    ):
        visible = -visible
    # B4 的正支付绑定可对应括号现金流出；事实仍保留原格符号，负绑定不冒充总支付。
    comparison = abs(visible) if concept in CASH_FLOW_RULES else visible
    if signed * Decimal(10) ** exponent != comparison * table.scale:
        return None, "value_mismatch"
    if net_interest_proof == "primary" and not net_interest_primary_agrees(
        table, attrs, visible * table.scale
    ):
        return None, "scope_unproven"
    if net_interest_proof == "bridge" and not net_interest_bridge_agrees(
        table, row, col, attrs, visible * table.scale
    ):
        return None, "scope_unproven"
    if concept == "FiniteLivedIntangibleAssetsNet" and not finite_total_proven(
        table, period_end, visible * table.scale
    ):
        return None, "intangible_scope_unproven"
    if (
        concept in MATURITY_RULES
        and maturity_primary_required(table, row, concept)
        and not maturity_primary_proven(table, concept, period_end, visible * table.scale)
    ):
        return None, "maturity_unproven"
    if (
        concept in INVESTMENT_RULES
        and investment_primary_required(table, row, col, concept)
        and not investment_primary_proven(table, concept, period_end, visible * table.scale)
    ):
        return None, "investment_scope_unproven"
    if concept in DEBT_RULES and (
        visible < 0
        or not debt_scope_proven(table, row, col, concept, period_end, visible * table.scale)
    ):
        return None, "debt_scope_unproven"
    if concept in BANKING_RULES and visible < 0:
        return None, "value_mismatch"
    return NoteValue(
        metric,
        visible,
        PeriodType(kind),
        period_end,
        period_start,
        table.unit,
        table.scale,
        currency,
        concept,
    ), None


def bind_note_scope(
    parsed: Any, raw: bytes, *, layout_tables: list[TableData] | None = None
) -> None:
    """在新摄取副本冻结发行人证据和原始 scope 输入；不接受候选自报范围。"""
    from app.facts.issuer import identify_issuer

    resolution = identify_issuer(raw, parsed)
    identity = resolution.identity
    if identity is not None and identity.namespace == "lei":
        from app.facts.note_fees_esef import bind_esef_fee_scope

        bind_esef_fee_scope(parsed, raw, identity)
        return
    declared_ciks = {item.value for item in resolution.evidence if item.kind == "sec-cik"}
    multiple_registrants = (
        identity is None and resolution.reason == "issuer_conflict" and len(declared_ciks) > 1
    )
    if not multiple_registrants and (identity is None or identity.namespace != "sec-cik"):
        return
    blocks = [
        {
            "kind": b.block_type.value,
            "order": b.order_index,
            "text": b.text,
            "ordinal": b.source_table_ordinal,
        }
        for b in parsed.blocks
    ]
    annual_sources = _annual_sources(parsed, layout_tables=layout_tables)
    duration_headers = capture_duration_headers(parsed)
    net_interest_headers = capture_net_interest_headers(parsed.tables, duration_headers)
    cashflow_headers = capture_cashflow_headers(parsed)
    banking_headers = capture_banking_headers(parsed)
    source_tables = {t.ordinal: t for t in parsed.tables}
    for table in parsed.tables:
        if table.currency is None and (proof := cashflow_headers.get(table.ordinal)):
            # Same original CFO continuation; preserve its canonical currency with the header.
            table.currency = source_tables[proof["ordinal"]].currency
    balance_sources = capture_balance_sources(parsed)
    sections = capture_sections(parsed, layout_tables=layout_tables)
    fee_sections = capture_fee_sections(parsed, layout_tables or [])
    fee_primary_sources = capture_fee_primary_sources(
        parsed, layout_tables or [], identity.name if identity and identity.name else ""
    )
    for table in parsed.tables:
        e = table.inline_source_evidence
        if (
            e is not None
            and (
                table.statement_kind.value == "other"
                or any(
                    concept in DURATION_RULES or concept in CASH_FLOW_RULES or concept in FEE_RULES
                    for concept in table.cell_concepts.values()
                )
            )
            and any(table.cell_concepts.get(at) in _RULES for at in e.cells)
        ):
            if multiple_registrants:
                # 合订申报不自动选择文档发行人：事实作业仍待主体确认。
                # 仅 B2.3/B4 表的全部原始 context 共同指向唯一已声明 CIK 时
                # 保存该表的主体证据，Committer 仍须匹配确认后的 entity_cik。
                if not any(
                    concept in DEBT_RULES or concept in CASH_FLOW_RULES
                    for concept in table.cell_concepts.values()
                ):
                    continue
                table_ciks = set()
                valid_contexts = bool(e.contexts)
                for contexts in e.contexts.values():
                    identifier = _single(contexts[0], "identifier") if len(contexts) == 1 else None
                    if (
                        identifier is None
                        or dict(identifier["attributes"]).get("scheme") != "http://www.sec.gov/CIK"
                        or identifier["text"].strip().lstrip("0") not in declared_ciks
                    ):
                        valid_contexts = False
                        break
                    table_ciks.add(identifier["text"].strip().lstrip("0"))
                if not valid_contexts or len(table_ciks) != 1:
                    continue
                table_cik = next(iter(table_ciks))
            elif identity is not None:
                table_cik = identity.value.lstrip("0")
            else:
                continue
            e.schema_version = "inline-source-v3"
            e.scope_context = {
                "cik": table_cik,
                "blocks": blocks,
                "annual_sources": annual_sources,
                "balance_sources": balance_sources,
                "section_tables": sections,
                "duration_header": (
                    cashflow_headers.get(table.ordinal, duration_headers.get(table.ordinal))
                    if any(c in CASH_FLOW_RULES for c in table.cell_concepts.values())
                    else duration_headers.get(table.ordinal)
                ),
            }
            if table.ordinal in banking_headers:
                e.scope_context["banking_header"] = banking_headers[table.ordinal]
            if table.ordinal in net_interest_headers:
                e.scope_context["net_interest_group_header"] = net_interest_headers[table.ordinal]
            if (
                identity
                and identity.name
                and any(c in FEE_RULES for c in table.cell_concepts.values())
            ):
                e.scope_context["fee_issuer_name"] = identity.name
                e.scope_context["fee_section_tables"] = fee_sections
                e.scope_context["fee_primary_sources"] = fee_primary_sources
            # 弱表头探测可能把首个“as of 日期 + 金额”余额行计作表头。
            # 仅完整资格已成立的 B1 原格可恢复数据行，先于 row chunk 构建。
            for (row, col), concept in table.cell_concepts.items():
                if (
                    row < table.header_rows
                    and (concept in BALANCE_RULES or concept in DEBT_RULES)
                    and qualify_note(table, row, col)[0] is not None
                ):
                    table.header_rows = row


def extract_note_table(table: TableData) -> ExtractionResult:
    from app.facts.extractor import ExtractionResult
    from app.facts.models import ExtractionGap, FactCandidate, PeriodPrecision, UnitSource

    candidates, gaps = [], []
    evidence = table.inline_source_evidence
    if evidence is None:
        return ExtractionResult(table.ordinal, "other", (), ())
    for row, col in evidence.cells:
        # 恢复后的 L1 不保留 cell_concepts 缓存；枚举原绑定，再由资格门复查命名空间。
        from app.facts.note_fees_esef import ESEF_SCHEMAS
        from app.facts.note_fees_esef_layout import fee_targets

        if evidence.schema_version in ESEF_SCHEMAS:
            if (row, col) not in fee_targets(table, evidence.scope_context or {}):
                continue
        elif not any(
            dict(binding["attributes"]).get("name", "").partition(":")[2] in _RULES
            for binding in evidence.cells[row, col]
        ):
            continue
        value, reason = qualify_note(table, row, col)
        if value is None:
            gaps.append(ExtractionGap("", f"note-v1:{reason};col={col}", table.ordinal, row=row))
            continue
        from app.facts.source_semantics import source_row_label

        candidates.append(
            FactCandidate(
                metric_code=value.metric_code,
                value=value.value,
                source_table_ordinal=table.ordinal,
                source_cell=(row, col),
                label=source_row_label(table, row),
                period_end=value.period_end,
                period_start=value.period_start,
                period_type=value.period_type,
                scope=Scope.CONSOLIDATED,
                unit=value.unit,
                scale=value.scale,
                currency=value.currency,
                source_authority="note",
                source_format=table.extractor.value,
                source_concept=value.concept,
                period_precision=PeriodPrecision.EXACT,
                unit_source=UnitSource(table.unit_source),
            )
        )
    return ExtractionResult(table.ordinal, "other", tuple(candidates), tuple(gaps))


def note_candidate_reason(
    table: TableData,
    candidate: Any,
    *,
    entity_cik: str | None,
    source_hash: str | None,
    entity_identifier: tuple[str, str] | None = None,
) -> str | None:
    from app.facts.note_fees_esef import ESEF_SCHEMAS

    esef = bool(
        table.inline_source_evidence and table.inline_source_evidence.schema_version in ESEF_SCHEMAS
    )
    if (
        not (entity_identifier if esef else entity_cik)
        or not source_hash
        or candidate.source_cell is None
    ):
        return "entity_mismatch"
    value, reason = qualify_note(
        table,
        *candidate.source_cell,
        entity_cik=entity_cik,
        source_hash=source_hash,
        entity_identifier=entity_identifier,
    )
    if value is None:
        return reason
    if (candidate.source_authority, candidate.source_format, candidate.extractor.value) != (
        "note",
        table.extractor.value,
        "rule",
    ):
        return "authority_mismatch"
    expected = (
        value.metric_code,
        value.value,
        value.period_type,
        value.period_start,
        value.period_end,
        Scope.CONSOLIDATED,
        value.unit,
        value.scale,
        value.currency,
        "exact",
        table.unit_source,
    )
    actual = (
        candidate.metric_code,
        candidate.value,
        candidate.period_type,
        candidate.period_start,
        candidate.period_end,
        candidate.scope,
        candidate.unit,
        candidate.scale,
        candidate.currency,
        candidate.period_precision,
        candidate.unit_source,
    )
    return None if expected == actual else "candidate_mismatch"
