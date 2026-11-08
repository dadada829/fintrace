"""ESEF 手续费披露块：保留真实续接块，不制造逐格数值标签。"""

from __future__ import annotations

import copy
import hashlib
import io
import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from defusedxml.ElementTree import iterparse

from app.facts.issuer import IssuerIdentity
from app.facts.note_fees import FEE_EXPENSE, FEE_INCOME, FEE_NET, FEE_RULES
from app.facts.note_fees_esef_layout import (
    column_scope,
    compact,
    declared_note_currency,
    fee_columns,
    fee_targets,
    note_currency,
    project_column_amounts,
    projection_matches,
)
from app.facts.note_fees_esef_layout import (
    fee_concept as _concept,
)
from app.facts.note_fees_esef_layout import (
    swedish_amount as _number,
)
from app.facts.note_fees_esef_text import (
    TEXT_SCHEMA,
    capture_text_parts,
    text_projection_matches,
    text_view,
)
from app.ingest.models import Extractor, InlineSourceEvidence, TableData
from app.ingest.normalize import parse_number

if TYPE_CHECKING:
    from app.facts.note_semantics import NoteValue

SCHEMA = "inline-source-esef-fees-v1"
ESEF_SCHEMAS = {SCHEMA, TEXT_SCHEMA}
NAMESPACE = "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
DISCLOSURE = "DisclosureOfFeeAndCommissionIncomeExpenseExplanatory"
LEI_SCHEME = "http://standards.iso.org/iso/17442"
_IX = "{http://www.xbrl.org/2013/inlineXBRL}"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def _preceding(parsed: Any, ordinal: int) -> list[str]:
    index = next(i for i, b in enumerate(parsed.blocks) if b.source_table_ordinal == ordinal)
    return [b.text for b in parsed.blocks[max(0, index - 18) : index] if b.text]


def _group_primary(captions: list[str], reporting_name: str = "") -> bool:
    text = compact(" ".join(captions))
    group, parent = text.rfind("koncernen"), text.rfind("moderbolag")
    statement = text.rfind("resultaträkning")
    return (group > parent and statement >= 0 and abs(statement - group) < 65) or (
        compact(reporting_name).endswith("koncernen") and statement > parent
    )


def _annual_declaration(captions: list[str]) -> bool:
    return any(
        re.search(
            r"års(?:redovisning(?:ochhållbarhetsrapport)?|-ochhållbarhetsredovisning)"
            r"(?:19|20)\d{2}",
            compact(c),
        )
        for c in captions
    )


def _group_table(captions: list[str], table: TableData, reporting_name: str = "") -> bool:
    if _group_primary(captions, reporting_name):
        return True
    headers = compact(" ".join(c or "" for line in table.grid[: table.header_rows] for c in line))
    return (
        "koncernen" in headers
        and "moderbolaget" in headers
        and "resultaträkning" in compact(" ".join(captions))
    )


def bind_esef_fee_scope(parsed: Any, raw: bytes, identity: IssuerIdentity) -> None:
    """只从本次原件采集块、续接 ID、原表序号和主表绑定；持久读侧重放同证据。"""
    # SEC/普通 HTML 不进入 XML 路径；ESEF 本身必须是完整合法 XHTML。
    node_scopes = {}
    pending_namespaces: dict[str, str] = {}
    stack: list[tuple[dict[str, str], bool]] = []
    root: ET.Element | None = None
    try:
        parser = iterparse(io.BytesIO(raw), events=("start-ns", "start", "end"))
        for event, node in parser:
            if event == "start-ns":
                pending_namespaces[node[0]] = node[1]
            elif event == "start":
                if root is None:
                    root = node
                namespaces = {**(stack[-1][0] if stack else {}), **pending_namespaces}
                pending_namespaces.clear()
                style = re.sub(r"\s+", "", node.get("style", "")).casefold()
                hidden = (
                    bool(stack and stack[-1][1])
                    or node.tag == _IX + "hidden"
                    or "display:none" in style
                    or "visibility:hidden" in style
                    or "hidden" in node.attrib
                )
                stack.append((namespaces, hidden))
                node_scopes[id(node)] = (namespaces, hidden)
            else:
                stack.pop()
    except ET.ParseError:
        return
    if root is None:
        return
    by_id: dict[str, list[ET.Element]] = {}
    original_tables: dict[int, int] = {}
    table_nodes: list[ET.Element] = []
    for node in root.iter():
        if node.get("id"):
            by_id.setdefault(node.attrib["id"], []).append(node)
        if node.tag.rsplit("}", 1)[-1] == "table":
            original_tables[id(node)] = len(original_tables)
            table_nodes.append(node)
    language = root.get(_XML_LANG, root.get("lang", ""))
    if language != "sv":
        return
    primary = []
    for table in parsed.tables:
        evidence = table.inline_source_evidence
        captions = _preceding(parsed, table.ordinal) + [
            " ".join(c or "" for c in line) for line in table.grid[: table.header_rows]
        ]
        if evidence is None or not _group_table(captions, table, identity.name or ""):
            continue
        if not _annual_declaration(captions):
            block_index = next(
                i
                for i, block in enumerate(parsed.blocks)
                if block.source_table_ordinal == table.ordinal
            )
            annual = next(
                (
                    b.text
                    for b in reversed(parsed.blocks[:block_index])
                    if b.text and _annual_declaration([b.text])
                ),
                None,
            )
            if annual:
                captions.append(annual)
        primary_cells = [
            {"row": r, "col": c, "bindings": bindings}
            for (r, c), bindings in evidence.cells.items()
            if _concept(table.grid[r][0] or "") in FEE_RULES
        ]
        if primary_cells:
            primary.append(
                {
                    "ordinal": table.ordinal,
                    "grid": table.grid,
                    "header_rows": table.header_rows,
                    "captions": captions,
                    "cells": primary_cells,
                    "contexts": evidence.contexts,
                    "units": evidence.units,
                }
            )
    # 按真实节点的 namespace 解析 QName，不能把任意同名扩展元素当成 IFRS。
    for disclosure in root.iter(_IX + "nonNumeric"):
        namespaces, hidden = node_scopes[id(disclosure)]
        prefix, _, name = disclosure.get("name", "").partition(":")
        if name != DISCLOSURE or namespaces.get(prefix) != NAMESPACE or hidden:
            continue
        chain: list[dict[str, Any]] = []
        chain_nodes = []
        seen = set()
        part_node: ET.Element | None = disclosure
        while part_node is not None:
            node_id = part_node.get("id")
            if (
                not node_id
                or node_id in seen
                or len(by_id.get(node_id, [])) != 1
                or node_scopes[id(part_node)][1]
            ):
                chain = []
                break
            seen.add(node_id)
            chain_nodes.append(part_node)
            chain.append(
                {
                    "attributes": dict(part_node.attrib),
                    "tag": part_node.tag,
                    "table_ordinals": [
                        original_tables[id(t)] for t in part_node.iter() if id(t) in original_tables
                    ],
                }
            )
            next_id = part_node.get("continuedAt")
            if next_id is None:
                break
            targets = by_id.get(next_id, [])
            if len(targets) != 1 or targets[0].tag != _IX + "continuation":
                chain = []
                break
            part_node = targets[0]
        if not chain:
            continue
        context_nodes = by_id.get(disclosure.get("contextRef", ""), [])
        # 与主表共享同一原始资源；不从文件外拼接 context。
        context_id = disclosure.get("contextRef", "")
        contexts = [c for source in primary for c in source["contexts"].get(context_id, [])]
        if len(context_nodes) != 1 or not contexts:
            continue
        context = contexts[0]
        ordinals = [i for part in chain for i in part["table_ordinals"]]
        if not ordinals:
            parts = capture_text_parts(chain_nodes)
            view = text_view(parts)
            if view is None:
                parsed.warnings.append("ESEF 手续费定位文本缺少可唯一重建的年度列或集团范围")
                continue
            scope: dict[str, Any] = {
                "identity": {"namespace": "lei", "value": identity.value},
                "language": language,
                "reporting_entity_name": identity.name or "",
                "disclosure_title": "".join(disclosure.itertext()),
                "disclosure_chain": chain,
                "primary_sources": primary,
                "text_projection": {"parts": parts, "anchors": view["anchors"]},
            }
            title_index = next(
                (
                    i
                    for i, b in enumerate(parsed.blocks)
                    if compact(b.text) == compact(parts[0]["text"])
                ),
                None,
            )
            if title_index is not None:
                declarations = [
                    {"block_order": i, "source_anchor": b.source_anchor, "text": b.text}
                    for i, b in enumerate(parsed.blocks[:title_index])
                    if b.text and declared_note_currency(b.text)
                ]
                if declarations:
                    scope["note_unit_declaration"] = declarations[-1]
            table = TableData(
                ordinal=max([len(original_tables) - 1, *[t.ordinal for t in parsed.tables]]) + 1,
                grid=view["grid"],
                header_rows=view["header_rows"],
                raw_overrides=view["raw_overrides"],
                title=parts[0]["text"].strip(),
                extractor=Extractor.HTML_TEXT,
                source_authority="note",
                unit="million",
                scale=1000000,
            )
            table.currency = note_currency(table, scope)
            table.unit_source = "table" if note_currency(table, {}) else "inherited"
            binding = {
                "attributes": list(disclosure.attrib.items()),
                "namespaces": {prefix: NAMESPACE},
                "tag_namespace": _IX[1:-1],
                "text": "".join(disclosure.itertext()),
                "hidden": False,
            }
            table.inline_source_evidence = InlineSourceEvidence(
                schema_version=TEXT_SCHEMA,
                source_sha256=hashlib.sha256(raw).hexdigest(),
                cells={cell: [binding] for cell in view["raw_overrides"]},
                contexts={context_id: [copy.deepcopy(context)]},
                scope_context=scope,
            )
            parsed.pages[0].tables.append(table)
            continue
        for table in parsed.tables:
            if table.ordinal not in ordinals:
                continue
            scope = {
                "identity": {"namespace": "lei", "value": identity.value},
                "language": language,
                "reporting_entity_name": identity.name or "",
                "disclosure_title": "".join(disclosure.itertext()),
                "disclosure_chain": chain,
                "primary_sources": primary,
            }
            block_index = next(
                i
                for i, block in enumerate(parsed.blocks)
                if block.source_table_ordinal == table.ordinal
            )
            declarations = [
                {"block_order": i, "text": block.text}
                for i, block in enumerate(parsed.blocks[:block_index])
                if block.text and declared_note_currency(block.text)
            ]
            if declarations:
                scope["note_unit_declaration"] = declarations[-1]
            previous = next((t for t in parsed.tables if t.ordinal == table.ordinal - 1), None)
            if (
                previous is not None
                and previous.ordinal in ordinals
                and fee_columns(previous.grid[: previous.header_rows])
            ):
                scope["fee_column_header"] = {
                    "ordinal": previous.ordinal,
                    "headers": previous.grid[: previous.header_rows],
                }
            projections = project_column_amounts(table, table_nodes[table.ordinal])
            if projections:
                scope["cell_projections"] = projections
            binding = {
                "attributes": list(disclosure.attrib.items()),
                "namespaces": {prefix: NAMESPACE},
                "tag_namespace": _IX[1:-1],
                "text": "".join(disclosure.itertext()),
                "hidden": False,
            }
            cells = {
                (r, c): [binding]
                for r, line in enumerate(table.grid)
                if r >= table.header_rows
                for c, value in enumerate(line)
                if c > 0 and _number(value) is not None
            }
            if note_currency(table, scope) is not None:
                table.scale, table.unit = 1000000, "million"
                table.unit_source = "table" if note_currency(table, {}) else "inherited"
            table.inline_source_evidence = InlineSourceEvidence(
                schema_version=SCHEMA,
                source_sha256=hashlib.sha256(raw).hexdigest(),
                cells=cells,
                contexts={context_id: [copy.deepcopy(context)]},
                scope_context=scope,
            )


def _primary_values(scope: dict[str, Any], year: int) -> dict[str, tuple[Decimal, str, date, date]]:
    from app.facts.note_semantics import _nodes, _plain_context, _single

    result = {}
    for source in scope["primary_sources"]:
        source_table = TableData(grid=source["grid"], header_rows=source["header_rows"])
        if not _group_table(
            source["captions"], source_table, scope.get("reporting_entity_name", "")
        ) or not (_annual_declaration(source["captions"])):
            continue
        for cell in source["cells"]:
            if column_scope(source_table, cell["col"]) == "parent":
                continue
            if len(cell["bindings"]) != 1:
                continue
            binding = cell["bindings"][0]
            attrs = dict(binding["attributes"])
            prefix, _, concept = attrs.get("name", "").partition(":")
            if (
                concept not in FEE_RULES
                or binding["namespaces"].get(prefix) != NAMESPACE
                or binding.get("hidden")
                or attrs.get("continuedat")
                or _concept(source["grid"][cell["row"]][0] or "") != concept
                or {
                    c
                    for line in source["grid"][: source["header_rows"]]
                    if (c := line[cell["col"]]) and re.fullmatch(r"(?:19|20)\d{2}", c)
                }
                != {str(year)}
            ):
                continue
            contexts = source["contexts"].get(attrs.get("contextref"), [])
            units = source["units"].get(attrs.get("unitref"), [])
            if len(contexts) != 1 or len(units) != 1 or not _plain_context(contexts[0]):
                continue
            entity, start, end = (
                _single(contexts[0], k) for k in ("identifier", "startdate", "enddate")
            )
            measures = _nodes(units[0], "measure")
            if (
                entity is None
                or start is None
                or end is None
                or len(measures) != 1
                or dict(entity["attributes"]).get("scheme") != LEI_SCHEME
                or entity["text"].strip() != scope["identity"]["value"]
                or _nodes(units[0], "divide")
            ):
                continue
            first, last = date(year, 1, 1), date(year, 12, 31)
            if (
                start["text"].strip() != first.isoformat()
                or end["text"].strip() != last.isoformat()
            ):
                continue
            pfx, _, currency = measures[0]["text"].strip().partition(":")
            fmt_prefix, _, fmt = attrs.get("format", "").partition(":")
            if (
                measures[0]["namespaces"].get(pfx) != "http://www.xbrl.org/2003/iso4217"
                or fmt not in {"num-comma-decimal", "num-dot-decimal"}
                or binding["namespaces"].get(fmt_prefix)
                != "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"
                or attrs.get("sign") not in {None, "-"}
                or attrs.get("scale") != "6"
            ):
                continue
            transform = _number if fmt == "num-comma-decimal" else parse_number
            number = transform(binding["text"])
            visible = transform(source["grid"][cell["row"]][cell["col"]])
            if number is None or visible is None:
                continue
            number = -abs(number) if attrs.get("sign") == "-" else number
            if number != visible and not (
                concept == FEE_EXPENSE and number > 0 and number == -visible
            ):
                continue
            if concept in result:
                return {}
            result[concept] = number, currency, first, last
    return result


def qualify_esef_fee(
    table: TableData,
    row: int,
    col: int,
    *,
    source_hash: str | None = None,
    entity_identifier: tuple[str, str] | None = None,
) -> tuple[NoteValue | None, str | None]:
    from app.facts.issuer import canonical_lei
    from app.facts.models import PeriodType
    from app.facts.note_semantics import NoteValue, _plain_context, _single

    evidence = table.inline_source_evidence
    if evidence is None:
        return None, "legacy_evidence_missing"
    scope = evidence.scope_context
    if scope is None or scope.get("language") != "sv":
        return None, "legacy_evidence_missing"
    if not re.fullmatch(r"[0-9a-f]{64}", evidence.source_sha256) or (
        source_hash is not None and source_hash != evidence.source_sha256
    ):
        return None, "source_mismatch"
    identity = scope.get("identity")
    if not identity or identity.get("namespace") != "lei":
        return None, "entity_mismatch"
    try:
        if canonical_lei(identity["value"]) != identity["value"]:
            return None, "entity_mismatch"
    except ValueError:
        return None, "entity_mismatch"
    if entity_identifier is not None and entity_identifier != ("lei", identity["value"]):
        return None, "entity_mismatch"
    bindings = evidence.cells.get((row, col), [])
    if len(bindings) != 1:
        return None, "ambiguous_binding"
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    prefix, _, concept = attrs.get("name", "").partition(":")
    if (
        concept != DISCLOSURE
        or binding["namespaces"].get(prefix) != NAMESPACE
        or binding.get("hidden")
        or ("disclosure_title" in scope and scope["disclosure_title"] != binding["text"])
    ):
        return None, "unsupported_type"
    chain = scope.get("disclosure_chain", [])
    ids = [part["attributes"].get("id") for part in chain]
    if not chain or None in ids or len(set(ids)) != len(ids) or attrs != chain[0]["attributes"]:
        return None, "resource_conflict"
    for i, part in enumerate(chain):
        if part["tag"] != _IX + ("nonNumeric" if i == 0 else "continuation"):
            return None, "resource_conflict"
        if part["attributes"].get("continuedAt") != (ids[i + 1] if i + 1 < len(ids) else None):
            return None, "resource_missing"
    if evidence.schema_version == TEXT_SCHEMA:
        if not text_projection_matches(table, scope):
            return None, "source_mismatch"
    elif sum(table.ordinal in part["table_ordinals"] for part in chain) != 1:
        return None, "source_mismatch"
    contexts = evidence.contexts.get(attrs.get("contextRef", ""), [])
    if len(contexts) != 1:
        return None, "resource_missing"
    context = contexts[0]
    identifier = _single(context, "identifier")
    if (
        identifier is None
        or dict(identifier["attributes"]).get("scheme") != LEI_SCHEME
        or identifier["text"].strip() != identity["value"]
    ):
        return None, "entity_mismatch"
    if not _plain_context(context):
        return None, "dimension_unsupported"
    targets = fee_targets(table, scope)
    if not targets:
        return None, "scope_unproven"
    if (row, col) not in targets:
        return None, "unsupported_type"
    target, year = targets[row, col]
    context_first, context_last = (_single(context, k) for k in ("startdate", "enddate"))
    years = {
        int(c)
        for source in scope["primary_sources"]
        for line in source["grid"][: source["header_rows"]]
        for c in line
        if c and re.fullmatch(r"(?:19|20)\d{2}", c)
    }
    context_years = (
        {y for _, y in targets.values()}
        if evidence.schema_version == TEXT_SCHEMA
        else {max(years)}
        if years
        else set()
    )
    if (
        context_first is None
        or context_last is None
        or not years
        or not any(
            context_last["text"].strip() == f"{y}-12-31"
            and context_first["text"].strip() == f"{y}-01-01"
            for y in context_years
        )
    ):
        return None, "period_conflict"
    values = _primary_values(scope, year)
    reported_net_without_primary = values.keys() == {FEE_INCOME, FEE_EXPENSE}
    if reported_net_without_primary:
        # 完整原附注的净额可独立报告；不能用两个舍入金额相减替代原格。
        year_targets = {name for name, target_year in targets.values() if target_year == year}
        if year_targets != FEE_RULES.keys() or any(
            column_scope(table, c) != "group" for (_, c), (_, y) in targets.items() if y == year
        ):
            return None, "scope_unproven"
        net_cell = next(cell for cell, item in targets.items() if item == (FEE_NET, year))
        reported_net = _number(table.raw_text_at(*net_cell))
        if reported_net is None:
            return None, "value_mismatch"
        _, primary_currency, start, end = values[FEE_INCOME]
        values[FEE_NET] = reported_net, primary_currency, start, end
    if target not in values or (
        evidence.schema_version != TEXT_SCHEMA and values.keys() != FEE_RULES.keys()
    ):
        return None, "scope_unproven"
    if len({value[1] for value in values.values()}) != 1:
        return None, "unit_unsupported"
    for (r, c), (name, target_year) in targets.items():
        if target_year != year:
            continue
        if (
            evidence.schema_version == TEXT_SCHEMA
            and name != target
            and not (target == FEE_NET and reported_net_without_primary)
        ):
            continue
        if not projection_matches(table, scope, r, c):
            return None, "source_mismatch"
        note = (
            _number(table.raw_text_at(r, c))
            if evidence.schema_version == TEXT_SCHEMA
            else _number(table.grid[r][c])
        )
        if note is None or _number(table.raw_text_at(r, c)) != note:
            return None, "source_mismatch"
        standard = values[name][0]
        if note is None or (
            note != standard and not (name == FEE_EXPENSE and standard > 0 and note == -standard)
        ):
            return None, "value_mismatch"
    amount, currency, first, last = values[target]
    if (
        note_currency(table, scope) != currency
        or table.currency != currency
        or table.scale != 1000000
        or table.unit != "million"
    ):
        return None, "unit_unsupported"
    return NoteValue(
        FEE_RULES[target][0],
        amount,
        PeriodType.DURATION,
        last,
        first,
        "million",
        1000000,
        currency,
        DISCLOSURE,
    ), None
