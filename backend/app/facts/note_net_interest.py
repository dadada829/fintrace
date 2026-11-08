"""B5.2 集团年度净利息的附注来源和原始合并列证明。"""

import re
from decimal import Decimal
from typing import Any, Literal

from app.facts.note_regions import clean_label
from app.ingest.header import header_path_levels
from app.ingest.models import TableData
from app.ingest.normalize import detect_unit_declaration, parse_number
from app.ingest.periods import source_column_roles
from app.ingest.statements import consolidated_statement_heading

NET_INTEREST = "InterestIncomeExpenseNet"
_GROUP = re.compile(r"consolidated(?: company| group| totals?)?", re.I)
_LABEL = re.compile(
    r"(?:total )?net interest (?:income(?:\s*\((?:loss|expense)\))?|revenue|loss|expense)"
    r"(?:\s*\(\d{1,2}\))?"
)
_NON_GAAP = re.compile(r"\b(?:tax(?:able)?[- ]equivalent|fte|non[- ]gaap)\b", re.I)
_SUBGROUP = re.compile(
    r"\b(?:parent|subsidiar\w*|segment|non[- ]?consolidated|eliminat\w*)\b", re.I
)
_SEGMENT_NOTE = re.compile(
    r"(?:(?:note\s+)?(?:\(\d+\)|\d+\s*[-.:–—])\s*)?"
    r"(?:(?:business|operating|reportable)\s+)?segments?(?: and geographic)?"
    r"(?: reporting| information| disclosures| results)?"
    r"(?:\s*\(note\s+\d+\))?",
    re.I,
)
_NUMBERED_NOTE = re.compile(r"(?:note\s+)?\d{1,3}\s*[-.:–—]\s+\S.*", re.I)
_NOTE_PREFIX = re.compile(r"^(?:note\s+)?\d{1,3}\s*[-.:–—]\s+", re.I)
_ANNUAL_CAPTION = re.compile(
    r"(?:as of and |at (?:or|and) )?(?:for the )?years? ended\s+"
    r"[a-z]+\s+\d{1,2},?\s+(?:19|20)\d{2}(?:\s+\d{1,2}|\s*\(\d{1,2}\))?:?",
    re.I,
)
_YEAR = re.compile(r"(?:19|20)\d{2}:?")
_DATE_LEAD = re.compile(r"(?:for the )?years? ended\s+[a-z]+\s+\d{1,2},?", re.I)


def _has_group(parts: list[str]) -> bool:
    return not any(_SUBGROUP.search(text) for text in parts) and any(
        _GROUP.fullmatch(clean_label(text).rstrip(":")) for text in parts
    )


def _period_only(table: TableData) -> bool:
    return all(
        _ANNUAL_CAPTION.fullmatch(label)
        or _YEAR.fullmatch(label)
        or detect_unit_declaration(label)[2] == "declaration"
        for row in table.grid[: table.header_rows]
        for cell in row
        if cell and (label := clean_label(cell))
    )


def net_interest_region(table: TableData, row: int) -> tuple[TableData, str | None]:
    """原表的无金额年度分隔行可开启新的区域和列头。"""
    evidence = table.inline_source_evidence
    money = {r for r, _ in evidence.cells} if evidence else set()
    for start in range(row - 1, -1, -1):
        if start in money:
            continue
        texts = {clean_label(cell) for cell in table.grid[start] if cell} - {""}
        captions = {text for text in texts if _ANNUAL_CAPTION.fullmatch(text)}
        if not captions and len(texts) == 1:
            captions = {text for text in texts if _YEAR.fullmatch(text)}
        if len(captions) != 1:
            continue
        caption = next(iter(captions))
        end = min((r for r in money if start < r <= row), default=row)
        view = TableData(
            grid=table.grid[start:end],
            header_rows=end - start,
            spans={
                (r - start, c): span for (r, c), span in table.spans.items() if start <= r < end
            },
        )
        has_local_roles = any(
            label != caption and detect_unit_declaration(label)[2] != "declaration"
            for line in view.grid
            for cell in line[table.label_column + 1 :]
            if cell and (label := clean_label(cell))
        )
        return (view if has_local_roles else table), caption
    return table, None


def capture_net_interest_headers(
    tables: list[TableData], duration_headers: dict[int, dict[str, Any]]
) -> dict[int, dict[str, Any]]:
    """年度续页保留最初的合并列标题。日期仍来自续页原表。"""
    source_headers: dict[int, dict[str, Any]] = {}
    columns: dict[int, set[int]] = {}
    inherited = {}
    for table in tables:
        cols = {col for (_, col), concept in table.cell_concepts.items() if concept == NET_INTEREST}
        if table.statement_kind.value != "other" or not cols:
            continue
        columns[table.ordinal] = cols
        headers = header_path_levels(table)
        if any(_has_group(headers.get(col, [])) for col in cols):
            source_headers[table.ordinal] = {
                "ordinal": table.ordinal,
                "n_cols": table.n_cols,
                "grid": table.grid[: table.header_rows],
                "spans": [
                    [list(at), list(span)]
                    for at, span in table.spans.items()
                    if at[0] < table.header_rows
                ],
            }
            continue
        previous = duration_headers.get(table.ordinal)
        if previous and columns.get(previous["ordinal"]) == cols and _period_only(table):
            proof = source_headers.get(previous["ordinal"])
            if proof is not None:
                source_headers[table.ordinal] = inherited[table.ordinal] = proof
    return inherited


def _notes_section(table: TableData, scope: dict[str, Any]) -> tuple[bool, str]:
    in_notes, topic = False, ""
    for block in scope["blocks"]:
        if block["ordinal"] == table.ordinal:
            return in_notes, topic
        if block["kind"] == "table":
            continue
        text = clean_label(block["text"] or "")
        continuation = re.search(r"\s*(?:[-–—]\s*)?\(continued\)$", text, re.I)
        if continuation:
            text = text[: continuation.start()]
        heading = consolidated_statement_heading(text)
        if heading:
            in_notes = heading == "notes"
            if not in_notes:
                topic = ""
        elif re.match(r"^item\s+\d+[a-z]?\b", text, re.I):
            in_notes, topic = False, ""
        elif (
            len(text) <= 160
            and _NUMBERED_NOTE.fullmatch(text)
            and (in_notes or text.casefold().startswith("note "))
        ):
            in_notes = True
            topic = "segment" if _SEGMENT_NOTE.fullmatch(text) else _NOTE_PREFIX.sub("", text)
        elif in_notes and _SEGMENT_NOTE.fullmatch(text):
            topic = "segment"
    return False, ""


def _inherited_group(table: TableData, col: int, proof: dict[str, Any] | None) -> bool:
    if (
        not proof
        or proof["ordinal"] >= table.ordinal
        or proof["n_cols"] != table.n_cols
        or any(len(line) != table.n_cols for line in proof["grid"])
        or not _period_only(table)
    ):
        return False
    original = TableData(
        grid=proof["grid"],
        header_rows=len(proof["grid"]),
        spans={tuple(at): tuple(span) for at, span in proof["spans"]},
    )
    parts = header_path_levels(original).get(col, [])
    return _has_group(parts) and not _NON_GAAP.search(" ".join(parts))


def net_interest_column_proof(
    table: TableData,
    header: TableData,
    col: int,
    label: str,
    introduction: str,
    *,
    group_scope: bool,
) -> Literal["explicit", "primary", "bridge"] | None:
    evidence = table.inline_source_evidence
    scope = evidence.scope_context if evidence else None
    if (
        scope is None
        or table.statement_kind.value != "other"
        or table.source_authority == "statement"
        or not _LABEL.fullmatch(clean_label(label))
        or source_column_roles(header).get(str(col)) in {"entity_subset", "note_reference"}
    ):
        return None
    in_notes, topic = _notes_section(table, scope)
    heads = " ".join(cell for row in header.grid[: header.header_rows] for cell in row if cell)
    if not in_notes or _NON_GAAP.search(heads):
        return None
    parts = header_path_levels(header).get(col, [])
    explicit = _has_group(parts) or _inherited_group(
        table, col, scope.get("net_interest_group_header")
    )
    if explicit and group_scope:
        return "explicit"
    if (
        topic == "segment"
        and not any(_SUBGROUP.search(text) for text in parts)
        and (
            explicit
            or any(
                re.fullmatch(r"total|[\w &.'’]+ consolidated", text.strip(), re.I) for text in parts
            )
        )
    ):
        return "primary"
    if (
        not group_scope
        or not parts
        or not all(
            _YEAR.fullmatch(clean_label(text))
            or _ANNUAL_CAPTION.fullmatch(clean_label(text))
            or _DATE_LEAD.fullmatch(clean_label(text))
            or detect_unit_declaration(text)[2] == "declaration"
            for text in parts
        )
    ):
        return None
    if topic.casefold() in {"net interest income", "interest income and interest expense"}:
        return "bridge"
    if topic.casefold() == "revenue recognition" and re.search(
        r"\bdisaggregation of .{1,100}\brevenue by (?:major )?source\b", introduction, re.I
    ):
        return "primary"
    if topic == "segment" and re.fullmatch(
        r"the following table (?:presents|shows) our net interest (?:income|revenue) "
        r"(?:by segment|on a segment basis)\.?",
        introduction,
        re.I,
    ):
        return "explicit"
    return None


def net_interest_bridge_agrees(
    table: TableData, row: int, col: int, attrs: dict[str, str], amount: Decimal
) -> bool:
    from app.facts.note_investments import investment_dot_decimal
    from app.facts.source_semantics import source_row_label

    evidence = table.inline_source_evidence
    if evidence is None:
        return False
    income, expenses = [], []
    for r in range(row):
        bindings = evidence.cells.get((r, col), [])
        if len(bindings) != 1:
            continue
        binding = bindings[0]
        fields = dict(binding["attributes"])
        prefix, _, name = fields.get("name", "").partition(":")
        if (
            len(fields) != len(binding["attributes"])
            or any(fields.get(key) != attrs.get(key) for key in ("contextref", "unitref", "scale"))
            or fields.get("sign", "")
            or fields.get("continuedat")
            or binding.get("hidden")
            or not re.fullmatch(
                r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
            )
            or (fields.get("format") and not investment_dot_decimal(binding))
        ):
            continue
        value = parse_number(binding["text"])
        if value is None or value != parse_number(table.grid[r][col]):
            continue
        label = clean_label(source_row_label(table, r)).casefold()
        if name in {
            "InterestAndDividendIncomeOperating",
            "InterestIncomeOperating",
        } and re.fullmatch(r"(?:total )?interest (?:income|revenue)", label):
            income.append(value)
        elif name == "InterestExpenseOperating" and re.fullmatch(
            r"(?:total )?interest expense", label
        ):
            expenses.append(value)
    return (
        len(income) == len(expenses) == 1
        and (income[0] - expenses[0]) * Decimal(10) ** int(attrs.get("scale", "0")) == amount
    )


def net_interest_primary_agrees(table: TableData, attrs: dict[str, str], amount: Decimal) -> bool:
    from app.facts.note_investments import investment_dot_decimal

    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        return False
    ref = attrs["contextref"]
    values = set()
    for source in evidence.scope_context.get("annual_sources", []):
        if (
            source["ordinal"] == table.ordinal
            or consolidated_statement_heading(source.get("title") or "") != "income"
            or source["contexts"].get(ref) != evidence.contexts[ref]
        ):
            continue
        for cell in source["cells"]:
            if len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            fields = dict(binding["attributes"])
            prefix, _, name = fields.get("name", "").partition(":")
            scale, sign = fields.get("scale", "0"), fields.get("sign", "")
            if (
                name != NET_INTEREST
                or not re.fullmatch(
                    r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")
                )
                or fields.get("contextref") != ref
                or fields.get("unitref") != attrs["unitref"]
                or binding.get("hidden")
                or fields.get("continuedat")
                or len(fields) != len(binding["attributes"])
                or not re.fullmatch(r"-?\d{1,2}", scale)
                or sign not in {"", "-"}
                or (fields.get("format") and not investment_dot_decimal(binding))
            ):
                continue
            value = parse_number(binding["text"])
            if value is not None:
                values.add((-abs(value) if sign == "-" else value) * Decimal(10) ** int(scale))
    return values == {amount}
