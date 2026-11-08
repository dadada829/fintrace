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
from app.facts.note_fees import FEE_EXPENSE, FEE_RULES
from app.ingest.models import InlineSourceEvidence, TableData

if TYPE_CHECKING:
    from app.facts.note_semantics import NoteValue

SCHEMA = "inline-source-esef-fees-v1"
NAMESPACE = "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
DISCLOSURE = "DisclosureOfFeeAndCommissionIncomeExpenseExplanatory"
LEI_SCHEME = "http://standards.iso.org/iso/17442"
_IX = "{http://www.xbrl.org/2013/inlineXBRL}"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
_LABELS = {
    "provisionsintäkter": "FeeAndCommissionIncome",
    "provisionskostnader": FEE_EXPENSE,
    "provisionsnetto": "FeeAndCommissionIncomeExpense",
}


def _text(value: str) -> str:
    return " ".join(value.casefold().split())


def _concept(label: str) -> str | None:
    return _LABELS.get(_text(label).removeprefix("summa "))


def _number(text: str | None) -> Decimal | None:
    value = re.sub(r"\s+", "", text or "").replace("−", "-")
    if not re.fullmatch(r"-?\d+(?:,\d+)?", value):
        return None
    return Decimal(value.replace(",", "."))


def _preceding(parsed: Any, ordinal: int) -> list[str]:
    index = next(i for i, b in enumerate(parsed.blocks) if b.source_table_ordinal == ordinal)
    return [b.text for b in parsed.blocks[max(0, index - 18) : index] if b.text]


def _group_primary(captions: list[str]) -> bool:
    text = " ".join(captions).casefold().replace("koncer nen", "koncernen")
    group, parent = text.rfind("koncernen"), text.rfind("moderbolaget")
    return group > parent and "resultaträkning" in text[max(0, group - 65) : group + 65]


def _annual_declaration(captions: list[str]) -> bool:
    return any(
        re.search(r"års(?:redovisning|[- ] och hållbarhetsredovisning)\s+(?:19|20)\d{2}", c, re.I)
        for c in captions
    )


def _local_scale(table: TableData) -> int | None:
    headers = {_text(c) for row in table.grid[: table.header_rows] for c in row if c}
    return 1000000 if headers & {"mkr", "mnkr", "miljoner kronor"} else None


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
    for node in root.iter():
        if node.get("id"):
            by_id.setdefault(node.attrib["id"], []).append(node)
        if node.tag.rsplit("}", 1)[-1] == "table":
            original_tables[id(node)] = len(original_tables)
    language = root.get(_XML_LANG, root.get("lang", ""))
    if language != "sv":
        return
    primary = []
    for table in parsed.tables:
        evidence = table.inline_source_evidence
        if evidence is None or not _group_primary(_preceding(parsed, table.ordinal)):
            continue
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
                    "captions": _preceding(parsed, table.ordinal),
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
        for table in parsed.tables:
            if table.ordinal not in ordinals:
                continue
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
            scale = _local_scale(table)
            if scale is not None:
                table.scale, table.unit, table.unit_source = scale, "million", "table"
            table.inline_source_evidence = InlineSourceEvidence(
                schema_version=SCHEMA,
                source_sha256=hashlib.sha256(raw).hexdigest(),
                cells=cells,
                contexts={context_id: [copy.deepcopy(context)]},
                scope_context={
                    "identity": {"namespace": "lei", "value": identity.value},
                    "language": language,
                    "disclosure_chain": chain,
                    "primary_sources": primary,
                },
            )


def _primary_values(scope: dict[str, Any], year: int) -> dict[str, tuple[Decimal, str, date, date]]:
    from app.facts.note_semantics import _nodes, _plain_context, _single

    result = {}
    for source in scope["primary_sources"]:
        if not _group_primary(source["captions"]) or not _annual_declaration(source["captions"]):
            continue
        for cell in source["cells"]:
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
                or source["grid"][0][cell["col"]] != str(year)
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
                or fmt != "num-comma-decimal"
                or binding["namespaces"].get(fmt_prefix)
                != "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"
                or attrs.get("sign") not in {None, "-"}
                or attrs.get("scale") != "6"
            ):
                continue
            number = _number(binding["text"])
            visible = _number(source["grid"][cell["row"]][cell["col"]])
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
    if sum(table.ordinal in part["table_ordinals"] for part in chain) != 1:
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
    # 完整三口径表才证明费用总额；分部表即使 Total 同额也不获得集团资格。
    total_rows = [
        (_concept(line[0] or ""), r) for r, line in enumerate(table.grid) if _concept(line[0] or "")
    ]
    totals = {concept: r for concept, r in total_rows if concept is not None}
    if set(totals) != FEE_RULES.keys() or len(total_rows) != 3 or _local_scale(table) != 1000000:
        return None, "scope_unproven"
    target = _concept(table.grid[row][0] or "")
    if (
        target is None
        or totals.get(target) != row
        or (table.grid[0][0] or "").casefold() not in {"mkr", "mnkr", "miljoner kronor"}
    ):
        return None, "unsupported_type"
    header = table.grid[0][col]
    if not header or not re.fullmatch(r"(?:19|20)\d{2}", header):
        return None, "period_conflict"
    year = int(header)
    context_first, context_last = (_single(context, k) for k in ("startdate", "enddate"))
    years = {int(c) for c in table.grid[0][1:] if c and re.fullmatch(r"(?:19|20)\d{2}", c)}
    if (
        context_first is None
        or context_last is None
        or not years
        or context_last["text"].strip() != f"{max(years)}-12-31"
        or context_first["text"].strip() != f"{max(years)}-01-01"
    ):
        return None, "period_conflict"
    values = _primary_values(scope, year)
    if values.keys() != FEE_RULES.keys():
        return None, "scope_unproven"
    if len({value[1] for value in values.values()}) != 1:
        return None, "unit_unsupported"
    for name, r in totals.items():
        note = _number(table.grid[r][col])
        standard = values[name][0]
        if note is None or (
            note != standard and not (name == FEE_EXPENSE and standard > 0 and note == -standard)
        ):
            return None, "value_mismatch"
    amount, currency, first, last = values[target]
    if table.currency != currency or table.scale != 1000000 or table.unit != "million":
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
