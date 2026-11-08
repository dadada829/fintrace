"""瑞典语手续费附注的原始行列与可追溯文本投影。"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from typing import Any, cast

from app.facts.note_fees import FEE_EXPENSE, FEE_INCOME, FEE_NET, FEE_RULES
from app.ingest.models import Extractor, TableData
from app.ingest.normalize import parse_number

PROJECTION_VERSION = "esef-fee-column-projection-v1"
_LABELS = {
    "provisionsintäkter": FEE_INCOME,
    "provisionskostnader": FEE_EXPENSE,
    "provisionsnetto": FEE_NET,
    "provisionernetto": FEE_NET,
    "avgifts-ochprovisionsintäkter": FEE_INCOME,
    "avgifts-ochprovisionskostnader": FEE_EXPENSE,
    "avgifts-ochprovisionsnetto": FEE_NET,
}
_UNITS = {"mkr": "SEK", "mnkr": "SEK", "msek": "SEK", "miljonerkronor": "SEK", "mneuro": "EUR"}
_YEAR = re.compile(r"(?:19|20)\d{2}")


def compact(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def fee_concept(label: str) -> str | None:
    return _LABELS.get(compact(label).removeprefix("summa"))


def swedish_amount(text: str | None) -> Decimal | None:
    value = re.sub(r"\s+", "", text or "").replace("−", "-").replace("–", "-")
    return Decimal(value.replace(",", ".")) if re.fullmatch(r"-?\d+(?:,\d+)?", value) else None


def declared_note_currency(text: str) -> str | None:
    declaration = compact(text)
    if declaration.startswith("visasimiljonersek(msek)omingetannatanges."):
        return "SEK"
    if declaration == "mkr,omingetannatanges.":
        return "SEK"
    if declaration.startswith("angivnabeloppinoterär") and (
        "miljonerkronor(mkr)omingetannatanges" in declaration
    ):
        return "SEK"
    if declaration.startswith("allabeloppredovisasimiljonereuro,omingetannat"):
        return "EUR"
    return None


def note_currency(table: TableData, scope: dict[str, Any]) -> str | None:
    local = {
        _UNITS[re.sub(r"[-,]koncern(?:en|ens)$", "", compact(cell))]
        for line in table.grid[: table.header_rows]
        for cell in line
        if cell and re.sub(r"[-,]koncern(?:en|ens)$", "", compact(cell)) in _UNITS
    }
    if local:
        return next(iter(local)) if len(local) == 1 else None
    return declared_note_currency(scope.get("note_unit_declaration", {}).get("text", ""))


def column_scope(table: TableData, col: int) -> str | None:
    """原合并范围标题向右覆盖空白标题，遇母公司标题即结束。"""
    role = None
    for line in table.grid[: table.header_rows]:
        local_role = None
        for text in line[: col + 1]:
            label = compact(text or "")
            if "moderbolag" in label:
                local_role = "parent"
            elif re.search(r"koncern(?:en|ens)", label):
                local_role = "group"
        if local_role is not None:
            role = local_role
    return role


def fee_columns(headers: list[list[str | None]]) -> dict[str, int]:
    """收入时间组成列的 Summa 才是完整收入，不把组成列当总计。"""
    found: dict[str, int] = {}
    for line in headers:
        for col, text in enumerate(line):
            concept = fee_concept(text or "")
            if concept:
                if concept in found and found[concept] != col:
                    return {}
                found[concept] = col
    if found.keys() != FEE_RULES.keys():
        return {}
    expense = found[FEE_EXPENSE]
    income_total = expense - 1
    time_components = {"övertid", "videnvisstidpunkt"}
    if any(compact(c or "") in time_components for line in headers for c in line):
        if found[FEE_INCOME] > income_total or not any(
            compact(line[income_total] or "") == "summa" for line in headers
        ):
            return {}
        found[FEE_INCOME] = income_total
    return found


def inherited_columns(table: TableData, scope: dict[str, Any]) -> dict[str, int]:
    saved = scope.get("fee_column_header")
    if not saved or saved["ordinal"] != table.ordinal - 1:
        return {}
    if not any(saved["ordinal"] in p["table_ordinals"] for p in scope["disclosure_chain"]):
        return {}
    previous = saved["headers"]
    current = table.grid[: table.header_rows]
    columns = fee_columns(previous)
    if not columns or any(len(line) != table.n_cols for line in previous + current):
        return {}
    title = "".join(compact(c or "") for line in current for c in line)
    if not re.search(r"provisionsintäkter.*provisionskostnader.*provisionsnetto", title):
        return {}
    # 延续的是原来的收入时间分类；不从一个孤立的标题借完整列义。
    components = {"övertid", "videnvisstidpunkt"}
    for token in components:
        before = {
            c for line in previous for c, text in enumerate(line) if compact(text or "") == token
        }
        after = {
            c for line in current for c, text in enumerate(line) if compact(text or "") == token
        }
        if not before or before != after:
            return {}
    return columns


def fee_targets(table: TableData, scope: dict[str, Any]) -> dict[tuple[int, int], tuple[str, int]]:
    rows = []
    section = None
    for row, line in enumerate(table.grid):
        concept = fee_concept(line[0] or "")
        numeric = any(
            (parse_number(c) if table.extractor is Extractor.HTML_TEXT else swedish_amount(c))
            is not None
            for c in line[1:]
        )
        if concept and not numeric:
            section = concept
        if row < table.header_rows:
            continue
        if numeric and compact(line[0] or "") in {"summa", "totalt"} and section:
            concept = section
        if numeric:
            rows.append((concept, row))
    totals = {concept: row for concept, row in rows if concept}
    if totals.keys() == {FEE_INCOME, FEE_EXPENSE} and "provisionsnetto" in compact(
        scope.get("disclosure_title", "")
    ):
        terminal = [r for r, line in enumerate(table.grid) if compact(line[0] or "") == "summa"]
        if len(terminal) == 1 and terminal[0] == table.n_rows - 1:
            totals[FEE_NET] = terminal[0]
    explicit_net = FEE_NET in {concept for concept, _ in rows}
    if totals.keys() == FEE_RULES.keys() and sum(bool(c) for c, _ in rows) == (
        3 if explicit_net else 2
    ):
        result = {}
        for col in range(1, table.n_cols):
            role = column_scope(table, col)
            if role == "parent" or (not explicit_net and role != "group"):
                continue
            years = {
                int(c)
                for c in (line[col] for line in table.grid[: table.header_rows])
                if c and _YEAR.fullmatch(c)
            }
            if len(years) == 1:
                year = next(iter(years))
                result.update({(row, col): (concept, year) for concept, row in totals.items()})
        return result
    sums = [r for r, line in enumerate(table.grid) if compact(line[0] or "") == "summa"]
    if len(sums) != 1 or any(
        swedish_amount(c) is not None for line in table.grid[sums[0] + 1 :] for c in line[1:]
    ):
        return {}
    row = sums[0]
    columns = fee_columns(table.grid[: table.header_rows]) or inherited_columns(table, scope)
    if columns:
        years = {
            int(c)
            for line in table.grid[: table.header_rows]
            for c in line
            if c and _YEAR.fullmatch(c)
        }
        if len(years) == 1:
            return {(row, col): (concept, next(iter(years))) for concept, col in columns.items()}
        return {}
    title = re.sub(r"\d+$", "", compact(table.grid[0][0] or ""))
    if fee_concept(title) != FEE_NET or table.n_cols > 4:
        return {}
    net = {}
    for col in range(1, table.n_cols):
        years = {
            int(c)
            for c in (line[col] for line in table.grid[: table.header_rows])
            if c and _YEAR.fullmatch(c)
        }
        if len(years) != 1:
            return {}
        net[row, col] = FEE_NET, next(iter(years))
    return net


def project_column_amounts(table: TableData, original: ET.Element) -> list[dict[str, Any]]:
    """保留原 td 与原文本分隔，只把第二笔原数放回空的相邻语义列。"""
    columns = fee_columns(table.grid[: table.header_rows])
    if not columns or columns[FEE_NET] != columns[FEE_EXPENSE] + 1:
        return []
    rows = [n for n in original.iter() if n.tag.rsplit("}", 1)[-1] == "tr"]
    if len(rows) != table.n_rows:
        return []
    projections = []
    for row, line in enumerate(table.grid):
        if compact(line[0] or "") != "summa":
            continue
        col, dest = columns[FEE_EXPENSE], columns[FEE_NET]
        cells = [n for n in rows[row] if n.tag.rsplit("}", 1)[-1] in {"td", "th"}]
        if len(cells) != table.n_cols or (line[dest] or "").strip():
            continue
        cell = cells[col]
        raw = "".join(cell.itertext())
        for container in cell.iter():
            if swedish_amount(container.text) is None:
                continue
            separators = [
                n
                for n in container
                if not list(n) and not (n.text or "").strip() and swedish_amount(n.tail) is not None
            ]
            if len(separators) != 1:
                continue
            fragments = [cast(str, container.text), cast(str, separators[0].tail)]
            if compact(raw) != compact("".join(fragments)):
                continue
            projections.append(
                {
                    "version": PROJECTION_VERSION,
                    "physical_cell": [row, col],
                    "original_text": raw,
                    "original_attributes": dict(cell.attrib),
                    "separator_tag": separators[0].tag,
                    "separator_attributes": dict(separators[0].attrib),
                    "fragments": [
                        {"cell": [row, at], "text": text}
                        for at, text in zip((col, dest), fragments, strict=True)
                    ],
                }
            )
            for at, text in zip((col, dest), fragments, strict=True):
                table.grid[row][at] = text.strip().replace("–", "-").replace("−", "-")
                table.raw_overrides[row, at] = text
            break
    return projections


def projection_matches(table: TableData, scope: dict[str, Any], row: int, col: int) -> bool:
    for projection in scope.get("cell_projections", []):
        fragments = projection["fragments"]
        if [row, col] not in [f["cell"] for f in fragments]:
            continue
        if projection["version"] != PROJECTION_VERSION or compact(projection["original_text"]) != (
            compact("".join(f["text"] for f in fragments))
        ):
            return False
        if fragments[0]["cell"] != projection["physical_cell"] or (
            fragments[1]["cell"] != [fragments[0]["cell"][0], fragments[0]["cell"][1] + 1]
        ):
            return False
        return all(
            table.raw_text_at(*f["cell"]) == f["text"]
            and swedish_amount(table.grid[f["cell"][0]][f["cell"][1]]) == swedish_amount(f["text"])
            for f in fragments
        )
    return True
