"""B5.2 IFRS 附注手续费的原始行列与报告范围。"""

import re
from calendar import month_name
from datetime import date
from typing import Any

from app.facts.note_regions import clean_label, row_dates
from app.ingest.header import header_path_levels
from app.ingest.models import Extractor, TableData
from app.ingest.normalize import detect_unit_declaration, parse_number
from app.ingest.periods import source_column_roles
from app.ingest.statements import consolidated_statement_heading

FEE_NAMESPACE = "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full"
FEE_INCOME = "FeeAndCommissionIncome"
FEE_EXPENSE = "FeeAndCommissionExpense"
FEE_NET = "FeeAndCommissionIncomeExpense"
FEE_RULES = {
    FEE_INCOME: ("fee_commission_income", "duration"),
    FEE_EXPENSE: ("fee_commission_expense", "duration"),
    FEE_NET: ("net_fee_commission_income", "duration"),
}
FEE_EXPENSE_METRIC = FEE_RULES[FEE_EXPENSE][0]
FEE_METRICS = frozenset(metric for metric, _ in FEE_RULES.values())


def fee_statement_source_reason(
    metric: str, extractor: Extractor | None, authority: str | None
) -> str | None:
    if metric in FEE_METRICS and extractor is Extractor.HTML_TABLE and authority != "statement":
        return "HTML 手续费主表候选缺少原始集团财报权威证明"
    return None


_FEE_LABEL = re.compile(
    r"(?P<net>net )?(?:fees? and commissions?|commissions? and fees?|fees?|commissions?) "
    r"(?P<kind>income|revenue|expenses?)(?P<end_net> net)?"
)
_NET_EXPENSE_LABEL = re.compile(
    r"net (?:fees? and commissions?|commissions? and fees?) expenses?(?:\d{1,2})?",
    re.I,
)
_TOTAL_IN_MILLIONS = re.compile(r"total\s*([£€])\s*m", re.I)
_SEGMENT_ANNUAL_CAPTION = re.compile(
    r"segment information for the year ended (\d{1,2}) ([a-z]+) ((?:19|20)\d{2})\s*:?",
    re.I,
)
_YEAR_END_TOTAL_LABEL = "on december 31"
_EXPENSE_NATURE_ANNUAL = re.compile(
    r"(?:(?:the|details of) )?classification of (?:operating )?expenses by nature "
    r"for the years? ended ([a-z]+) (\d{1,2}),? "
    r"((?:19|20)\d{2}(?:,? (?:and )?(?:19|20)\d{2})*) "
    r"(?:is|are) as follows(?: \([^)]{1,65}\))?:?",
    re.I,
)
_NOTES = re.compile(
    r"(?:consolidated financial statements in ifrs \| )?notes (?:on|to) (?:the )?(?:consolidated )?"
    r"(?:financial statements|income statements?|statements? of profit or loss)"
    r"(?:\s*\(?continued\)?)?(?:\s*for the years ended\b.{0,200})?",
    re.I,
)
_NOTE_HEADING = re.compile(r"^(?:note\s+)?\d{1,3}(?:\.\d{1,3})*[.): –—-]+(?P<title>[a-z].*)$", re.I)
_PRIMARY = re.compile(
    r"^(?:consolidated (?:income|earnings) statements?|consolidated statements? of "
    r"(?:comprehensive income|income|p\s*rofit or loss|operations|earnings))"
    r"(?:\s*[-–]?\s*\(continued\))?(?: for (?:the )?years? ended\b.*)?$",
    re.I,
)
_BARE_INCOME = re.compile(r"income statements?", re.I)
_BARE_INCOME_YEAR_END = re.compile(
    r"for (?:the )?(?:fiscal )?years? ended (\d{1,2}) ([a-z]+)", re.I
)
_SUBSET = re.compile(
    r"\b(?:of which|ifrs\s*15|parent(?: company)?|underlying results|adjusted|"
    r"eliminations?|non[- ]consolidated|subsidiar\w*)\b",
    re.I,
)
_PERIOD = re.compile(
    r"(?:for (?:the )?)?(?:years? ended )?(?:[a-z]+\s+\d{1,2},?\s*|\d{1,2}\s+[a-z]+\s+)?"
    r"(?:19|20)\d{2}|(?:for (?:the )?)?years? ended (?:[a-z]+ \d{1,2}|\d{1,2} [a-z]+),?",
    re.I,
)
_UNIT_CAPTION = re.compile(
    r"(?:MCh\$|S/\(000\)|"
    r"(?:\(?in )?(?:(?:[A-Z]{3}|R\$|[$£€])\s*(?:millions?|thousands?|[mb])|"
    r"(?:millions?|thousands?) of (?:euros|dollars|pounds))\)?)",
    re.I,
)


def _normalized_fee_label(label: str) -> str:
    text = clean_label(label).casefold()
    text = text.removesuffix(" -")
    text = re.sub(r"\s*(?:\([a-z0-9]{1,2}\)|[⁽⁾⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s*$", "", text)
    text = re.sub(r"\s+(?:ps\.|r\$|[$£€₩￦]|w)$", "", text)
    if text.startswith("net "):
        text = re.sub(r"\s*/?\s*\((?:expense|loss)\)$", "", text)
    text = " ".join(re.sub(r"[(),:]", " ", text).split())
    return text.removeprefix("less ").removeprefix("total ")


def fee_label_metric(label: str) -> str | None:
    text = _normalized_fee_label(label)
    if _NET_EXPENSE_LABEL.fullmatch(text):
        return FEE_RULES[FEE_NET][0]
    text = re.sub(r"^services? fees? (income|expenses?)$", r"fee \1", text)
    if text in {
        "net fees",
        "net fees and commissions",
        "net commissions and fees",
        "fees and commissions net",
        "commissions and fees net",
        "fee income from financial services net",
    }:
        return FEE_RULES[FEE_NET][0]
    if re.fullmatch(r"(?:fees? and commissions?|commissions? and fees?) receivable", text):
        return FEE_RULES[FEE_INCOME][0]
    if re.fullmatch(r"(?:fees? and commissions?|commissions? and fees?) payable", text):
        return FEE_EXPENSE_METRIC
    alternate = re.fullmatch(
        r"(net )?(income|expenses?) (?:from|for) (commissions? and fees?|commissions?)", text
    )
    if alternate:
        text = (alternate[1] or "") + alternate[3] + " " + alternate[2]
    match = _FEE_LABEL.fullmatch(text)
    if not match:
        return None
    if match["net"] or match["end_net"]:
        return FEE_RULES[FEE_NET][0] if match["kind"] in {"income", "revenue"} else None
    return FEE_EXPENSE_METRIC if match["kind"].startswith("expense") else FEE_RULES[FEE_INCOME][0]


def _heading_topic(text: str) -> str | None:
    text = clean_label(text).removeprefix("Schedule of ")
    if re.fullmatch(r"fees? and commissions? earned were related to:", text, re.I):
        return FEE_RULES[FEE_INCOME][0]
    if re.fullmatch(r"commissions? incurred were related to:", text, re.I):
        return FEE_EXPENSE_METRIC
    text = re.sub(r"\. Breakdown by origin \(Millions of Euros\)$", "", text, flags=re.I)
    return fee_label_metric(re.sub(r" from:$", "", text, flags=re.I))


def _detail_topic(text: str) -> str | None:
    match = re.fullmatch(
        r"\(\d{1,2}\) Details of (.+?) (?:recognized|incurred) are as follows"
        r" \(Unit: Korean Won in millions\):",
        clean_label(text),
        re.I,
    )
    return fee_label_metric(match[1]) if match else None


def _period_part(text: str) -> bool:
    text = re.sub(r"\s*(?:\(\d{1,2}\)|[⁽⁾⁰¹²³⁴⁵⁶⁷⁸⁹]+)$", "", clean_label(text))
    return bool(
        not text
        or _PERIOD.fullmatch(text)
        or re.fullmatch(r"\d{1,2}/\d{1,2}/(?:19|20)\d{2}", text)
        or re.fullmatch(r"[a-z]+ \d{1,2},?", text, re.I)
        or re.fullmatch(r"for the years?|ended", text, re.I)
        or re.fullmatch(r"\d{1,2}\.\d{1,2}\.(?:19|20)\d{2}", text)
    )


def capture_fee_sections(parsed: Any, layout_tables: list[TableData]) -> list[dict[str, Any]]:
    """只保存原始非金额标题表；页眉的标题行可以与导航栏共存。"""
    result = []
    for table in [*parsed.tables, *layout_tables]:
        if table.inline_source_evidence and table.inline_source_evidence.cells:
            continue
        texts = [
            " ".join(dict.fromkeys(clean_label(c) for c in line if c and clean_label(c)))
            for line in table.grid
        ]
        if any(
            _NOTES.fullmatch(text)
            or _detail_topic(text)
            or (len(text) < 160 and _NOTE_HEADING.fullmatch(text))
            for text in texts
        ) or any(_NOTES.fullmatch(clean_label(c)) for line in table.grid for c in line if c):
            result.append({"ordinal": table.ordinal, "grid": table.grid})
    return result


def _issuer_caption_key(text: str) -> str:
    return re.sub(r"\bcorp$", "corporation", clean_label(text).casefold().rstrip("."))


def _income_title(text: str, issuer: str) -> bool:
    text = clean_label(text)
    if _PRIMARY.fullmatch(text):
        return True
    caption, _, registrant = text.casefold().partition(" of ")
    if issuer and caption in {"consolidated income statement", "consolidated income statements"}:
        return _issuer_caption_key(registrant) == _issuer_caption_key(issuer)
    match = re.fullmatch(
        r"(.+?)(consolidated statements? of (?:income|profit or loss|operations|earnings))",
        text,
        re.I,
    )

    def compact(value: str) -> str:
        return re.sub(r"[^a-z0-9]", "", value.casefold())

    return bool(
        match
        and issuer
        and compact(match[1]) in {compact(issuer), compact(issuer) + "andsubsidiaries"}
    )


def _primary_headings(table: TableData, issuer: str) -> list[str]:
    titles: list[str] = []
    for line in table.grid[: max(table.header_rows, 2)]:
        texts = [clean_label(c) for c in line if c and clean_label(c)]
        titles.extend(text for text in texts if _income_title(text, issuer))
        if any(re.search(r"\b(?:19|20)\d{2}\b", text) for text in texts):
            break
    return list(dict.fromkeys(titles))


def capture_fee_primary_sources(
    parsed: Any, layout_tables: list[TableData], issuer: str
) -> list[dict[str, Any]]:
    """原集团利润表用于总计复查；扩展标签必须另有完整原行名。"""
    from app.facts.source_semantics import source_row_label

    by_ordinal = {t.ordinal: t for t in [*layout_tables, *parsed.tables]}
    title = ""
    annual_caption = ""
    result = []
    issuer_key = _issuer_caption_key(issuer)
    for block in parsed.blocks:
        if block.block_type.value != "table":
            text = clean_label(block.text or "")
            if _income_title(text, issuer) or _BARE_INCOME.fullmatch(text):
                title = text
                annual_caption = ""
            elif _BARE_INCOME_YEAR_END.fullmatch(text):
                annual_caption = text
            elif text and not (
                re.fullmatch(
                    r"(?:for (?:the )?)?(?:three years in the period|years?|fiscal years?)"
                    r" ended .+",
                    text,
                    re.I,
                )
                or re.fullmatch(r"figures stated in (?:thousands|millions) of .+", text, re.I)
                or detect_unit_declaration(text)[2] == "declaration"
                or (_BARE_INCOME.fullmatch(title) and _issuer_caption_key(text) == issuer_key)
            ):
                title = ""
            continue
        table = by_ordinal.get(block.source_table_ordinal)
        if table is None:
            title = ""
            continue
        headings = _primary_headings(table, issuer)
        if len(headings) == 1:
            title = headings[0]
        evidence = table.inline_source_evidence
        if evidence is None or not evidence.cells:
            if not headings and any(clean_label(c) for line in table.grid for c in line if c):
                title = ""
            continue
        bare_title = bool(_BARE_INCOME.fullmatch(title))
        if title and table.source_authority != "mda" and (not bare_title or annual_caption):
            cells = []
            columns = header_path_levels(table) if bare_title else {}
            for (r, c), bindings in evidence.cells.items():
                if bare_title and not _consolidated_column(columns.get(c, [])):
                    continue
                label = source_row_label(table, r)
                if fee_label_metric(label) in FEE_METRICS or re.fullmatch(
                    r"(?:commissions and )?banking (?:service )?fees(?: \(\d{1,2}\))?"
                    r"|fees and commissions|commissions and fees"
                    r"|net revenues from services and commissions",
                    clean_label(label),
                    re.I,
                ):
                    cells.append({"row": r, "col": c, "bindings": bindings})
            context_ids = {
                dict(b["attributes"]).get("contextref") for cell in cells for b in cell["bindings"]
            }
            unit_ids = {
                dict(b["attributes"]).get("unitref") for cell in cells for b in cell["bindings"]
            }
            if cells:
                result.append(
                    {
                        "ordinal": table.ordinal,
                        "title": title,
                        **({"annual_caption": annual_caption} if bare_title else {}),
                        "grid": table.grid,
                        "header_rows": table.header_rows,
                        "spans": [[list(at), list(span)] for at, span in table.spans.items()],
                        "cells": cells,
                        "contexts": {
                            k: v for k, v in evidence.contexts.items() if k in context_ids
                        },
                        "units": {k: v for k, v in evidence.units.items() if k in unit_ids},
                    }
                )
        title = ""
    return result


def _section(table: TableData, scope: dict[str, Any]) -> tuple[bool, str | None, bool]:
    notes, topic, reconciliation = False, None, False
    sections = {s["ordinal"]: s for s in scope.get("fee_section_tables", [])}
    pending = preparation = False
    primary_before = any(s["ordinal"] < table.ordinal for s in scope.get("fee_primary_sources", []))
    texts: list[str] = []
    for block in scope["blocks"]:
        if block["ordinal"] == table.ordinal:
            break
        if block["ordinal"] in sections:
            for line in sections[block["ordinal"]]["grid"]:
                headings = [clean_label(c) for c in line if c and _NOTES.fullmatch(clean_label(c))]
                texts.extend(headings or [" ".join(dict.fromkeys(c for c in line if c))])
        else:
            texts.append((block["text"] or "") if block["kind"] != "table" else "")
    else:
        return False, None, False
    for i, raw in enumerate(texts):
        text = clean_label(raw)
        if not text:
            continue
        # 原文可能将 statements 拆成 STATE / ME / NTS；只连接紧邻字母片段。
        if text.casefold().startswith("notes ") and not _NOTES.fullmatch(text):
            joined = text
            for suffix in texts[i + 1 : i + 4]:
                if not re.fullmatch(r"[a-z]{1,8}", clean_label(suffix), re.I):
                    break
                joined += clean_label(suffix)
                if _NOTES.fullmatch(joined):
                    text = joined
                    break
        if _income_title(text, scope.get("fee_issuer_name", "")) or re.match(
            r"^item\s+\d+[a-z]?\b", text, re.I
        ):
            notes, topic, reconciliation, preparation = False, None, False, False
        elif _NOTES.fullmatch(text):
            notes = True
        elif consolidated_statement_heading(text) in {"income", "balance", "cash_flow"}:
            notes, topic, reconciliation = False, None, False
        elif len(text) < 140 and (heading := _NOTE_HEADING.fullmatch(text)):
            candidate = _heading_topic(heading["title"])
            preparation = (preparation and bool(re.match(r"^\d{1,3}\.\d", text))) or (
                primary_before and heading["title"].casefold() == "basis of preparation"
            )
            if notes or text.casefold().startswith("note "):
                notes, topic, reconciliation = True, candidate or heading["title"].casefold(), False
        elif preparation and re.fullmatch(
            r"The consolidated financial statements of the Group have been prepared in accordance "
            r"with International Financial Reporting Standards .+",
            text,
            re.I,
        ):
            notes, preparation = True, False
        elif notes and (detail := _detail_topic(text)):
            topic = detail
        elif notes and re.fullmatch(r"(?:note\s+)?\d{1,3}\s*[-–—.)]", text, re.I):
            topic, reconciliation, pending = None, False, True
            continue
        elif notes and pending:
            topic = _heading_topic(text) or text.casefold()
        elif notes and re.search(
            r"reconcile the statutory basis results to the underlying results .{0,120}ifrs\s*8",
            text,
            re.I,
        ):
            reconciliation = True
        pending = False
    return notes, topic, reconciliation


def _consolidated_column(parts: list[str]) -> bool:
    return any(clean_label(part).casefold() == "consolidated" for part in parts)


def _primary_columns(source: dict[str, Any], issuer: str) -> dict[int, list[str]]:
    title = source.get("title") or ""
    bare = _BARE_INCOME.fullmatch(title) and _BARE_INCOME_YEAR_END.fullmatch(
        source.get("annual_caption", "")
    )
    if not bare and not _income_title(title, issuer):
        return {}
    header = TableData(
        grid=source["grid"],
        header_rows=source.get("header_rows", len(source["grid"])),
        spans={tuple(at): tuple(span) for at, span in source.get("spans", [])},
    )
    columns = header_path_levels(header)
    return {c: parts for c, parts in columns.items() if not bare or _consolidated_column(parts)}


def fee_annual_period_matches(scope: dict[str, Any], start: date, end: date) -> bool:
    """主表维度仅能佐证年度，不能赋予目标费用格集团身份。"""
    from app.facts.note_semantics import _single

    if not 350 <= (end - start).days <= 372:
        return False
    for source in [*scope.get("annual_sources", []), *scope.get("fee_primary_sources", [])]:
        columns = _primary_columns(source, scope.get("fee_issuer_name", ""))
        if not columns:
            continue
        if (caption := _BARE_INCOME_YEAR_END.fullmatch(source.get("annual_caption", ""))) and (
            int(caption[1]) != end.day or caption[2].casefold() != month_name[end.month].casefold()
        ):
            continue
        for cell in source["cells"]:
            if len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            attrs = dict(binding["attributes"])
            contexts = source["contexts"].get(attrs.get("contextref"), [])
            if binding.get("hidden") or len(contexts) != 1:
                continue
            identifier, first, last = (
                _single(contexts[0], k) for k in ("identifier", "startdate", "enddate")
            )
            if identifier is None or first is None or last is None:
                continue
            if (
                dict(identifier["attributes"]).get("scheme") == "http://www.sec.gov/CIK"
                and identifier["text"].strip().lstrip("0") == scope["cik"]
                and first["text"].strip() == start.isoformat()
                and last["text"].strip() == end.isoformat()
                and _column_years(" ".join(columns.get(cell["col"], []))) == {str(end.year)}
            ):
                return True
    return False


def _column_years(text: str) -> set[str]:
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", text))
    short = re.fullmatch(r"(?:Total as of )?\d{2}\.\d{2}\.(\d{2})", clean_label(text), re.I)
    return {str(2000 + int(short[1]))} if short else years


def fee_nature_expense_annual(
    table: TableData, row: int, label: str, context: dict[str, Any]
) -> bool:
    """本表的费用性质题注与合计说明共同限定裸手续费支出行。"""
    from app.facts.note_semantics import _local_introduction, _single
    from app.facts.source_semantics import source_row_label

    if _normalized_fee_label(label) not in {"fees and commissions", "commissions and fees"}:
        return False
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None or row >= table.n_rows - 1:
        return False
    caption = _EXPENSE_NATURE_ANNUAL.fullmatch(clean_label(_local_introduction(table)))
    last_label = clean_label(source_row_label(table, table.n_rows - 1))
    end = _single(context, "enddate")
    if (
        caption is None
        or end is None
        or not re.fullmatch(r"total(?:\s*\((?:\d+|\*)\))?(?:\s+[$€£¥₩￦])?", last_label, re.I)
    ):
        return False
    try:
        end_date = date.fromisoformat(end["text"].strip())
    except ValueError:
        return False
    if (
        caption[1].casefold() != month_name[end_date.month].casefold()
        or int(caption[2]) != end_date.day
        or str(end_date.year) not in _column_years(caption[3])
    ):
        return False
    # 合计说明只从紧邻的原始块取得，避免分项表借用其他附注的说明。
    blocks = iter(evidence.scope_context["blocks"])
    if not any(block["ordinal"] == table.ordinal for block in blocks):
        return False
    for block in blocks:
        if block["kind"] == "table":
            return False
        text = clean_label(block["text"] or "")
        if text:
            return bool(
                re.search(
                    r"\b(?:total|sum of)\b.{0,140}\bcosts? of (?:sales|revenues?)\b", text, re.I
                )
                and re.search(
                    r"\b(?:sales and marketing|selling|general and administrative)\b", text, re.I
                )
            )
    return False


def _issuer_group(label: str, issuer: str) -> bool:
    token = re.sub(r"[^a-z0-9]", "", label.casefold())
    if token in {
        "group",
        "grouptotal",
        "totalgroup",
        "consolidated",
        "totalconsolidated",
        "consolidatedtotal",
    }:
        return True
    words = re.findall(r"[a-z0-9]+", issuer.casefold())
    return any(token == "".join(words[:end]) + "group" for end in range(1, len(words) + 1))


def _complete_trio(table: TableData, col: int, context_ref: str) -> bool:
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    seen = set()
    for (r, c), bindings in evidence.cells.items():
        if c != col or len(bindings) != 1:
            continue
        binding = bindings[0]
        attrs = dict(binding["attributes"])
        prefix, _, name = attrs.get("name", "").partition(":")
        if (
            name in FEE_RULES
            and not binding.get("hidden")
            and attrs.get("contextref") == context_ref
            and binding["namespaces"].get(prefix) == FEE_NAMESPACE
            and (
                fee_label_metric(source_row_label(table, r)) == FEE_RULES[name][0]
                or (
                    name == FEE_INCOME
                    and clean_label(source_row_label(table, r)).casefold() == "total"
                    and _table_topic(table, r) == FEE_RULES[FEE_INCOME][0]
                )
                or (
                    name == FEE_NET
                    and clean_label(source_row_label(table, r)).casefold() == "total"
                    and _primary_binding_agrees(table, r, c)
                )
            )
        ):
            seen.add(name)
    return seen == FEE_RULES.keys()


def _primary_binding_agrees(
    table: TableData, row: int, col: int, *, exact_standard: bool = False
) -> bool:
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return False
    target = evidence.cells[row, col][0]
    attrs = dict(target["attributes"])
    scope = evidence.scope_context
    for source in [*scope.get("annual_sources", []), *scope.get("fee_primary_sources", [])]:
        if source["ordinal"] == table.ordinal:
            continue
        columns = _primary_columns(source, scope.get("fee_issuer_name", ""))
        for cell in source["cells"]:
            if cell["col"] not in columns or len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            fields = dict(binding["attributes"])
            prefix, _, name = fields.get("name", "").partition(":")
            if (
                not binding.get("hidden")
                and (
                    (
                        binding["namespaces"].get(prefix) == FEE_NAMESPACE
                        and name == attrs["name"].split(":")[-1]
                    )
                    or (
                        not exact_standard
                        and attrs["name"].split(":")[-1] == FEE_INCOME
                        and "row" in cell
                        and _primary_income_label(source, cell["row"])
                    )
                )
                and all(
                    fields.get(k, "") == attrs.get(k, "")
                    for k in ("contextref", "unitref", "scale", "sign")
                )
                and parse_number(binding["text"]) == parse_number(target["text"])
            ):
                return True
    return False


def _primary_income_label(source: dict[str, Any], row: int) -> bool:
    from app.facts.source_semantics import source_row_label

    table = TableData(
        grid=source["grid"],
        header_rows=source["header_rows"],
        spans={tuple(at): tuple(span) for at, span in source["spans"]},
    )
    return bool(
        re.fullmatch(
            r"(?:banking service fees|commissions and banking fees|"
            r"net revenues from services and commissions)",
            clean_label(source_row_label(table, row)),
            re.I,
        )
    )


def _table_topic(table: TableData, row: int) -> str | None:
    """最近的完整独立标题约束裸合计，不越过其他非金额区域。"""
    from app.facts.note_regions import standalone_label
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    bound_rows = {r for r, _ in evidence.cells} if evidence else set()
    for r in range(row - 1, -1, -1):
        if r in bound_rows:
            continue
        label = standalone_label(table, r)
        if not label and r < table.header_rows:
            caption = source_row_label(table, r)
            if _heading_topic(caption) and all(
                not clean_label(c)
                or clean_label(c) == caption
                or _period_part(clean_label(c))
                or _UNIT_CAPTION.fullmatch(clean_label(c))
                for c in table.grid[r]
                if c
            ):
                label = caption
        if not label or _PERIOD.fullmatch(label) or _UNIT_CAPTION.fullmatch(label):
            continue
        return _heading_topic(label)
    return None


def _column_parts(table: TableData, row: int, col: int) -> list[str]:
    evidence = table.inline_source_evidence
    bound = {r for r, _ in evidence.cells} if evidence else set()
    for start in range(row - 1, -1, -1):
        if start in bound:
            continue
        texts = {clean_label(c) for c in table.grid[start] if c} - {""}
        if not texts or not all(
            re.fullmatch(r"(?:19|20)\d{2}|\d{2}/\d{2} to \d{2}/\d{2}/\d{4}", t) for t in texts
        ):
            continue
        end = min((r for r in bound if start < r <= row), default=row)
        view = TableData(
            grid=table.grid[start:end],
            header_rows=end - start,
            spans={
                (r - start, c): span for (r, c), span in table.spans.items() if start <= r < end
            },
        )
        parts = header_path_levels(view).get(col, [])
        if table.header_rows > end or any(
            clean_label(part)
            and not (
                _period_part(part)
                or _UNIT_CAPTION.fullmatch(clean_label(part))
                or _heading_topic(part) in FEE_METRICS
            )
            for part in parts
        ):
            return parts
        break
    return header_path_levels(table).get(col, [])


def _unnamed_region_total(table: TableData, row: int, metric: str) -> bool:
    from app.facts.note_regions import standalone_label
    from app.facts.source_semantics import source_row_label

    label = clean_label(source_row_label(table, row)).casefold()
    if label not in {"", "total", "w", "￦", "₩"} or _table_topic(table, row) != metric:
        return False
    for r in range(row + 1, table.n_rows):
        following = fee_label_metric(source_row_label(table, r))
        if following and following != metric:
            return True
        if standalone_label(table, r):
            return True
        if any(parse_number(c) is not None for c in table.grid[r] if c):
            return False
    return True


def fee_period_header(table: TableData, row: int, col: int) -> str:
    from app.facts.note_durations import duration_header
    from app.facts.source_semantics import source_row_label

    header = duration_header(table, col, row=row)
    if clean_label(source_row_label(table, row)).casefold() == _YEAR_END_TOTAL_LABEL:
        return header + " December 31"
    if short := re.fullmatch(r"Total as of (\d{2})\.(\d{2})\.(\d{2})", clean_label(header), re.I):
        return date(2000 + int(short[3]), int(short[1]), int(short[2])).isoformat()
    evidence = table.inline_source_evidence
    bound = {r for r, _ in evidence.cells} if evidence else set()
    for r in range(row - 1, -1, -1):
        if r in bound:
            continue
        if any(
            c and re.fullmatch(r"\d{2}/\d{2} to \d{2}/\d{2}/\d{4}", clean_label(c))
            for c in table.grid[r]
        ):
            end = min((r2 for r2 in bound if r < r2 <= row), default=row)
            view = TableData(
                grid=table.grid[r:end],
                header_rows=end - r,
                spans={(r2 - r, c): span for (r2, c), span in table.spans.items() if r <= r2 < end},
            )
            return " ".join(header_path_levels(view).get(col, []))
        line = [clean_label(c) for c in table.grid[r] if c and clean_label(c)]
        years = [c for c in line if re.fullmatch(r"(?:19|20)\d{2}", c)]
        if len(years) == 1 and all(c == years[0] or _UNIT_CAPTION.fullmatch(c) for c in line):
            updated, replaced = re.subn(r"\b(?:19|20)\d{2}\b", years[0], header)
            if not replaced and clean_label(header).casefold() == "income statement":
                return header + " " + years[0]
            return updated
    if not re.search(r"\b(?:19|20)\d{2}\b", header) and evidence and evidence.scope_context:
        caption = None
        segment_caption = None
        for block in evidence.scope_context["blocks"]:
            if block["ordinal"] == table.ordinal:
                break
            text = clean_label(block["text"] or "")
            if block["kind"] == "table":
                segment_caption = None
            elif match := _SEGMENT_ANNUAL_CAPTION.fullmatch(text):
                segment_caption = f"{match[2]} {match[1]}, {match[3]}"
            elif (
                text
                and text.casefold() != "table of contents"
                and not re.fullmatch(r"\d{1,3}", text)
            ):
                segment_caption = None
            if _NOTE_HEADING.fullmatch(text):
                caption = None
            if match := re.fullmatch(
                r"statement of income as of ([a-z]+ \d{1,2},? (?:19|20)\d{2})", text, re.I
            ):
                caption = match[1]
        if (
            segment_caption
            and row_dates(segment_caption)
            and any(
                clean_label(part).casefold() == "total" for part in _column_parts(table, row, col)
            )
            and _primary_binding_agrees(table, row, col, exact_standard=True)
        ):
            return header + " " + segment_caption
        if caption:
            return header + " " + caption
    return header


def fee_scope_matches(
    table: TableData,
    row: int,
    col: int,
    concept: str,
    label: str,
    context_ref: str,
    *,
    group_scope: bool,
    nature_expense_annual: bool,
) -> bool:
    evidence = table.inline_source_evidence
    if (
        evidence is None
        or evidence.scope_context is None
        or table.statement_kind.value != "other"
        or table.source_authority == "statement"
    ):
        return False
    scope = evidence.scope_context
    heads = table.grid[: table.header_rows]
    if _primary_headings(table, scope.get("fee_issuer_name", "")) or any(
        source["ordinal"] == table.ordinal and _BARE_INCOME.fullmatch(source["title"])
        for source in scope.get("fee_primary_sources", [])
    ):
        return False
    if source_column_roles(table).get(str(col)) in {"entity_subset", "note_reference"}:
        return False
    in_notes, topic, reconciliation = _section(table, scope)
    if not in_notes:
        return False
    parts = [clean_label(p) for p in _column_parts(table, row, col) if clean_label(p)]
    if any(_SUBSET.search(part) for part in parts):
        return False
    metric = FEE_RULES[concept][0]
    row_metric = fee_label_metric(label)
    if _SUBSET.search(label):
        return False
    if (
        concept == FEE_NET
        and _NET_EXPENSE_LABEL.fullmatch(_normalized_fee_label(label))
        and dict(evidence.cells[row, col][0]["attributes"]).get("sign") != "-"
    ):
        return False
    if (
        reconciliation
        and row_metric == metric
        and any(part.strip().casefold() == "statutory results" for part in parts)
        and any(
            c
            and c.strip().casefold() == "reconciliation of statutory results to underlying results"
            for line in heads
            for c in line
        )
    ):
        return True
    primary_agrees = _primary_binding_agrees(table, row, col)
    if not group_scope and not primary_agrees:
        return False
    if (
        concept == FEE_NET
        and row_metric == metric
        and topic in {"segment reporting", "segment reporting (continued)"}
        and " ".join(parts).casefold() == "income statement"
        and primary_agrees
    ):
        return True
    if (
        concept == FEE_INCOME
        and re.fullmatch(r"commissions and banking fees(?: \(\d{1,2}\))?", clean_label(label), re.I)
        and _primary_binding_agrees(table, row, col)
        and any(part.strip().casefold() == "total" for part in parts)
    ):
        return True
    if _unnamed_region_total(table, row, metric) or (
        clean_label(label).casefold() == "total"
        and (
            topic == metric
            or (
                topic
                in {
                    "fees and commissions",
                    "commissions and fees",
                    "net revenues from services and commissions",
                }
                and primary_agrees
            )
        )
    ):
        row_metric = metric
    if (
        concept == FEE_NET
        and clean_label(label).casefold() == "total"
        and topic in {FEE_RULES[FEE_INCOME][0], FEE_EXPENSE_METRIC}
        and primary_agrees
        and _complete_trio(table, col, context_ref)
    ):
        row_metric = metric
    if row_metric == metric:
        if (
            primary_agrees
            and table.unit == "million"
            and any(
                (total := _TOTAL_IN_MILLIONS.fullmatch(part))
                and {"£": "GBP", "€": "EUR"}[total[1]] == table.currency
                for part in parts
            )
        ):
            return True
        if any(_issuer_group(part, scope.get("fee_issuer_name", "")) for part in parts):
            return True
        if any(part.strip().casefold() in {"total", "total group"} for part in parts) and (
            topic in FEE_METRICS
            or _complete_trio(table, col, context_ref)
            or _primary_binding_agrees(table, row, col)
        ):
            return True
        if any(
            re.fullmatch(r"Total as of \d{2}\.\d{2}\.\d{2}", clean_label(part), re.I)
            for part in parts
        ) and _primary_binding_agrees(table, row, col):
            return True
        if (
            any(
                part.casefold() == "total category as per financial statements caption"
                for part in parts
            )
            and primary_agrees
        ):
            return True
    if not parts or not all(
        _period_part(part)
        or _UNIT_CAPTION.fullmatch(clean_label(part))
        or _heading_topic(part) in FEE_METRICS
        or detect_unit_declaration(part)[2] == "declaration"
        for part in parts
    ):
        return False
    if nature_expense_annual:
        return True
    if (
        concept == FEE_INCOME
        and topic == metric
        and (clean_label(label).casefold() == _YEAR_END_TOTAL_LABEL)
    ):
        return _primary_binding_agrees(table, row, col, exact_standard=True)
    if row_metric == metric and (
        topic in FEE_METRICS
        or topic in {"fees and commissions", "commissions and fees"}
        or (topic == "non-interest income" and concept == FEE_NET)
        or (topic == "revenue" and concept == FEE_INCOME)
        or _table_topic(table, row) == metric
        or primary_agrees
    ):
        return True
    return (
        topic == metric
        and (
            clean_label(label).casefold() in {"", "total"}
            or (clean_label(label).casefold() == "net" and primary_agrees)
        )
        and all(not any(c and clean_label(c) for c in line) for line in table.grid[row + 1 :])
    )
