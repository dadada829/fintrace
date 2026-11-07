"""ADR-0069 B4：完整年度现金支付；保留原格展示符号。"""

from __future__ import annotations

import re
from typing import Any

from app.ingest.header import header_path_levels
from app.ingest.models import TableData
from app.ingest.normalize import normalize_text

CASH_FLOW_RULES = {
    "PaymentsToAcquirePropertyPlantAndEquipment": ("capital_expenditure", "duration"),
    "PaymentsOfDividends": ("cash_dividends_paid", "duration"),
    "PaymentsForRepurchaseOfCommonStock": ("share_repurchases", "duration"),
}
CASH_FLOW_METRICS = frozenset(metric for metric, _ in CASH_FLOW_RULES.values())
_CASHFLOW_TITLE = r"consolidated statem\s*ents? of cash flows"
_LABELS = {
    "capital_expenditure": r"capital expenditures?|"
    r"payments? for capital expenditures?|"
    r"(?:(?:payments? for )?purchases? of|payments? to acquire|additions to) "
    r"(?:property(?: plant)?(?: and)? equipment(?: and (?:mine development|software))?|"
    r"premises and equipment)",
    "cash_dividends_paid": r"(?:cash )?dividends?(?: and dividend rights)? paid"
    r"(?: to (?:common|ordinary) shareholders| on common and preferred stock)?|"
    r"dividends declared and paid to common shareholders|"
    r"(?:payments? (?:of|for)|cash paid for) (?:cash )?dividends?|"
    r"(?:shareholder )?dividend distributions?|"
    r"distribution of (?:cash )?dividends?",
    "share_repurchases": r"(?:cash paid for |payments? (?:for|of) )?"
    r"(?:(?:repurchases?|repurchasing) of (?:(?:common|ordinary) )?(?:stock|shares)"
    r"(?: to be held as treasury shares)?|purchases? of (?:common|ordinary) (?:stock|shares)|"
    r"shares? repurchases?|"
    r"(?:purchases?|acquisitions?) of treasury (?:stocks?|shares)"
    r"(?: at cost| and restricted stock unit withholdings)?)|"
    r"payments? to repurchase treasury (?:stocks?|shares)|"
    r"repurchases? of adss?|"
    r"treasury stock acquired in connection with share repurchases|"
    r"(?:common|ordinary) (?:stock|shares) (?:repurchased|repurchases)|"
    r"shares purchased under share repurchase and deferred compensation plans",
}
_EXCLUDED = re.compile(
    r"\bnon[- ]?cash\b|\bdeclared\b|\bpayable\b|\bauthoriz(?:ed|ation)\b|"
    r"\bremaining (?:authoriz\w*|repurchas\w*|shares?|stock|capital|cash|payments?|dividends?)\b|"
    r"\bplanned\b|\bper share\b|\bnet of\b|\bpercentage\b|%",
    re.I,
)


def _cashflow_label(text: str) -> str:
    text = normalize_text(text).casefold()
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text).strip()
    text = re.sub(r"(?:\s*,?\s*\((?:[a-z]|\d{1,2})\))+\s*$", "", text)
    text = re.sub(r"(?:\s+[-–—])+$", "", text)
    return " ".join(re.sub(r"[,():*]", " ", text.replace("&", " and ")).split())


def _row_year_header(table: TableData, row: int) -> str:
    """年度行须同时保留原始年份列头的月日，不借金额 context。"""
    for col, levels in header_path_levels(table).items():
        header = " ".join(levels)
        if re.fullmatch(
            r"year|(?:for (?:the )?)?year ended [a-z]+ \d{1,2}", _cashflow_label(header)
        ):
            text = table.grid[row][col] or ""
            if re.fullmatch(r"(?:19|20)\d{2}", text):
                return header + " " + text
    return ""


def cashflow_header(table: TableData, row: int, col: int) -> str:
    from app.facts.note_durations import duration_header
    from app.facts.note_regions import standalone_label

    header = duration_header(table, col, row=row) + " " + _row_year_header(table, row)
    levels = header_path_levels(table).get(col, [])
    evidence = table.inline_source_evidence
    proof = (evidence.scope_context or {}).get("duration_header") if evidence else None
    if (
        proof
        and proof["n_cols"] != table.n_cols
        and not re.search(r"\b(?:19|20)\d{2}\b", header)
        and all(
            not c
            for line in table.grid[table.header_rows :]
            for c in line[min(proof["n_cols"], table.n_cols) :]
        )
    ):
        # 续页仅多出标题排版空列；原金额列坐标保持一致，原表头不裁剪或改写。
        view = TableData(grid=proof["grid"], header_rows=len(proof["grid"]))
        header += " " + duration_header(view, col)
        levels += header_path_levels(view).get(col, [])
    column_years = {level for level in levels if re.fullmatch(r"(?:19|20)\d{2}", level)}
    if len(column_years) == 1:
        for level in levels:
            declaration = re.fullmatch(
                r"((?:for (?:the )?)?(?:fiscal )?years? ended [a-z]+ \d{1,2}),? "
                r"((?:19|20)\d{2}(?:,? (?:and )?(?:19|20)\d{2})+)",
                level,
                re.I,
            )
            if declaration and column_years <= set(re.findall(r"\d{4}", declaration[2])):
                # 跨列年度清单声明月日，独立金额子列声明年份；不以清单覆盖冲突列年。
                header = header.replace(level, declaration[1])
    sections = [
        match[1]
        for r in range(row)
        if (
            match := re.fullmatch(
                r"(?:for (?:the )?)?year ended ([a-z]+ \d{1,2},? (?:19|20)\d{2}):?",
                standalone_label(table, r),
                re.I,
            )
        )
    ]
    if sections:
        # 整列复用的年度区块替换首段日期；显式列年不能被区块覆盖。
        column_header = " ".join(header_path_levels(table).get(col, []))
        if sections[0] in header and not re.search(r"\b(?:19|20)\d{2}\b", column_header):
            header = header.replace(sections[0], sections[-1])
        else:
            header += " " + sections[-1]
    if proof:
        # 续页前的单一完整年度声明覆盖并列年份，不能只给最左侧年份补上月日。
        declarations = {
            c
            for line in proof["grid"]
            for c in line
            if c
            and re.fullmatch(
                r"(?:for (?:the )?)?(?:(?:fiscal )?years?|twelve months|12 months) "
                r"ended [a-z]+ \d{1,2},?",
                c,
                re.I,
            )
        }
        if len(declarations) == 1:
            header += " " + next(iter(declarations))
    if re.fullmatch(r"\s*(?:19|20)\d{2}\s*", header) and evidence and evidence.scope_context:
        preceding: list[str] = []
        for block in evidence.scope_context["blocks"]:
            if block["ordinal"] == table.ordinal:
                break
            if block["kind"] == "table":
                preceding = []
            elif block["text"]:
                preceding.append(_cashflow_label(block["text"]))
        declarations = {
            text
            for text in preceding
            if re.fullmatch(r"(?:for (?:the )?)?(?:fiscal )?years? ended [a-z]+ \d{1,2}", text)
        }
        if len(declarations) == 1 and any(
            re.fullmatch(_CASHFLOW_TITLE + r"(?:[ -]*continued)?", text) for text in preceding
        ):
            # 同一原现金流表前的独立年度段落补月日，年份仍取原金额列。
            header += " " + next(iter(declarations))
    return header


def _cashflow_columns_match(left: TableData, right: TableData) -> bool:
    if left.n_cols == right.n_cols:
        return True
    if left.inline_source_evidence is None or right.inline_source_evidence is None:
        return False
    width = min(left.n_cols, right.n_cols)
    return (
        bool(left.inline_source_evidence.cells)
        and {c for _, c in left.inline_source_evidence.cells}
        == {c for _, c in right.inline_source_evidence.cells}
        and all(
            not c
            for table in (left, right)
            for line in table.grid[table.header_rows :]
            for c in line[width:]
        )
    )


def capture_cashflow_headers(parsed: Any) -> dict[int, dict[str, Any]]:
    """同名合并现金流续页可跨越纯页脚和目录链接，正文或不同表题立即截断。"""
    from app.facts.note_regions import standalone_label

    tables = {t.ordinal: t for t in parsed.tables}
    previous: TableData | None = None
    previous_title = ""
    nearby_title = ""
    result = {}
    for block in parsed.blocks:
        if block.block_type.value != "table":
            text = _cashflow_label(block.text or "")
            if re.fullmatch(_CASHFLOW_TITLE, text):
                nearby_title = text
            elif not re.fullmatch(r"dollars in (?:thousands|millions|billions)", text):
                nearby_title = ""
            if text not in {"", "table of contents"} and not re.fullmatch(
                r"f-?\d{1,4}|\d{1,3}", text
            ):
                previous = None
            continue
        table = tables.get(block.source_table_ordinal)
        if table is None:
            previous = None
            continue
        texts = {normalize_text(c).casefold() for line in table.grid for c in line if c}
        if (
            any("form 10-k" in t for t in texts)
            and all(re.fullmatch(r"\d{1,4}|[a-z0-9 &.,'()\-]+ \d{4} form 10-k", t) for t in texts)
            and not (table.inline_source_evidence and table.inline_source_evidence.cells)
        ):
            continue
        title = next(
            (
                normalize_text(c).casefold()
                for line in table.grid[: table.header_rows]
                for c in line
                if c and re.search(_CASHFLOW_TITLE, c, re.I)
            ),
            "",
        )
        if not title and table.title and re.search(_CASHFLOW_TITLE, table.title, re.I):
            title = normalize_text(table.title).casefold()
        title = title or nearby_title
        nearby_title = ""
        if not title and previous is not None and table.title is None:
            previous_last_row = next(
                (r for r in range(previous.n_rows - 1, -1, -1) if any(previous.grid[r])),
                previous.n_rows - 1,
            )
            continuation = any(
                re.fullmatch(
                    r"(?:cash flows from )?(?:financing|investing) activities",
                    _cashflow_label(standalone_label(source, r)),
                )
                for source, r in [
                    *((table, r) for r in range(table.header_rows)),
                    (previous, previous_last_row),
                ]
            )
            if continuation:
                title = previous_title
        if not title:
            previous = None
            continue
        title = re.sub(
            r"^.*?" + _CASHFLOW_TITLE + r"(?:[- ]*\(continued\))?$",
            "consolidated statements of cash flows",
            title,
        )
        if previous is not None and (
            previous_title == title
            and _cashflow_columns_match(previous, table)
            and (previous.currency, previous.unit, previous.scale)
            == (table.currency or previous.currency, table.unit, table.scale)
        ):
            grid = previous.grid[: previous.header_rows]
            if re.search(r"\b(?:19|20)\d{2}\b", " ".join(c for r in grid for c in r if c)):
                result[table.ordinal] = {
                    "ordinal": previous.ordinal,
                    "n_cols": previous.n_cols,
                    "grid": grid,
                }
        previous = table
        previous_title = title
    return result


def _total_topic(table: TableData, row: int, metric: str) -> bool:
    from app.facts.note_regions import standalone_label

    for r in range(row - 1, -1, -1):
        if text := standalone_label(table, r):
            return re.fullmatch(_LABELS[metric], _cashflow_label(text)) is not None
    return False


def cashflow_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_metric_contexts
    from app.ingest.periods import source_column_roles

    column_roles = source_column_roles(table)
    if column_roles.get(str(col)) in {"note_reference", "entity_subset"}:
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
        for i, c in enumerate(table.grid[row][table.label_column : first], table.label_column)
        if c
        and c.strip() not in {"$", "¥", "€", "£"}
        and column_roles.get(str(i)) != "note_reference"
    )
    label = _cashflow_label(label)
    metric = CASH_FLOW_RULES[concept][0]
    header = " ".join(header_path_levels(table).get(col, []))
    # 金额、每股、股份数可并列；列标题与直接引言须共同证明实际支付金额。
    column_payment = (
        metric == "cash_dividends_paid"
        and bool(_row_year_header(table, row))
        and _cashflow_label(header) == "dividends amount"
        and re.search(r"\bdividends paid\b", introduction, re.I) is not None
    ) or (
        metric == "share_repurchases"
        and bool(_row_year_header(table, row))
        and _cashflow_label(header) == "cash paid for repurchases"
        and re.search(r"\bshare repurchases\b", introduction, re.I) is not None
    )
    column_total = re.fullmatch(r"consolidated totals?", label) and any(
        re.fullmatch(_LABELS[metric], _cashflow_label(level))
        for level in header_path_levels(table).get(col, [])
    )
    if not (
        re.fullmatch(r"(?:total )?(?:" + _LABELS[metric] + r")", label)
        or (label == "total" and _total_topic(table, row, metric))
        or column_payment
        or column_total
    ):
        return False
    # 并列表可在单位声明中注明每股单位；它不否定 Amount 列的现金金额。
    introduction = re.sub(
        r"\bexcept (?:for )?(?:(?:(?:number of )?shares?|share data)(?: and |, ))?"
        r"per share (?:amounts|data)(?: or otherwise noted)?\)?",
        "",
        introduction,
        flags=re.I,
    )
    return not _EXCLUDED.search(" ".join([table.title or "", introduction, header]))
