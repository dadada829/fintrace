"""表内原始金额绑定的一致量级优先于远处继承的单位声明。"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from app.ingest.inline_evidence import inline_fixed_zero
from app.ingest.models import StatementKind, TableData
from app.ingest.normalize import parse_number

_SCALES = {
    "0": ("dollar", 1),
    "3": ("thousand", 1000),
    "6": ("million", 1000000),
    "9": ("billion", 1000000000),
}

_INSTANCE = "http://www.xbrl.org/2003/instance"
_SHARE_CONCEPTS = {
    "WeightedAverageNumberOfSharesOutstandingBasic",
    "WeightedAverageNumberOfDilutedSharesOutstanding",
    "WeightedAverageNumberOfSharesOutstandingBasicAndDiluted",
}
_PER_SHARE_CONCEPTS = {
    "EarningsPerShareBasic",
    "EarningsPerShareDiluted",
    "IncomeLossFromContinuingOperationsPerBasicShare",
    "IncomeLossFromContinuingOperationsPerDilutedShare",
    "IncomeLossFromDiscontinuedOperationsNetOfTaxPerBasicShare",
    "IncomeLossFromDiscontinuedOperationsNetOfTaxPerDilutedShare",
}


def _is_measure(node: dict[str, Any], namespace: str, local: str) -> bool:
    prefix, _, name = node.get("text", "").strip().partition(":")
    return (
        node.get("namespace") == _INSTANCE
        and node.get("tag", "").partition(":")[2] == "measure"
        and not node.get("children")
        and node.get("namespaces", {}).get(prefix) == namespace
        and name == local
    )


def _statement_share_binding(
    table: TableData, binding: dict[str, Any], measure: dict[str, Any]
) -> bool:
    """只有标准利润表的明确每股/股数单位可排除在货币金额量级共识之外。"""
    if table.statement_kind is not StatementKind.INCOME_STATEMENT or table.currency is None:
        return False
    prefix, _, concept = dict(binding["attributes"]).get("name", "").partition(":")
    if not re.fullmatch(r"https?://fasb.org/us-gaap/[^/]+", binding["namespaces"].get(prefix, "")):
        return False
    if concept in _SHARE_CONCEPTS:
        return _is_measure(measure, _INSTANCE, "shares")
    if concept not in _PER_SHARE_CONCEPTS or (
        measure.get("namespace") != _INSTANCE
        or measure.get("tag", "").partition(":")[2] != "divide"
    ):
        return False
    parts = measure.get("children", [])
    if len(parts) != 2:
        return False
    for node, role, namespace, local in (
        (parts[0], "unitnumerator", "http://www.xbrl.org/2003/iso4217", table.currency),
        (parts[1], "unitdenominator", _INSTANCE, "shares"),
    ):
        children = node.get("children", [])
        if (
            node.get("namespace") != _INSTANCE
            or node.get("tag", "").partition(":")[2] != role
            or len(children) != 1
            or not _is_measure(children[0], namespace, local)
        ):
            return False
    return True


def original_monetary_scale(table: TableData) -> tuple[str, int] | None:
    """要求所有原金额绑定可见、单币种且同量级；目标格唯一性另由资格门复查。"""
    evidence = table.inline_source_evidence
    if evidence is None or not evidence.cells:
        return None
    scales = set()
    for (row, col), bindings in evidence.cells.items():
        if not bindings:
            return None
        for binding in bindings:
            attrs = dict(binding["attributes"])
            scale = attrs.get("scale", "0")
            if (
                len(attrs) != len(binding["attributes"])
                or binding.get("hidden")
                or binding.get("tag_namespace")
                not in {
                    "http://www.xbrl.org/2013/inlineXBRL",
                    "http://www.xbrl.org/2008/inlineXBRL",
                }
                or attrs.get("continuedat")
                or any(k.endswith(":nil") and v in {"true", "1"} for k, v in attrs.items())
                or attrs.get("sign", "") not in {"", "-"}
                or scale not in _SCALES
            ):
                return None
            if fmt := attrs.get("format"):
                prefix, _, local = fmt.partition(":")
                if local not in {
                    "num-dot-decimal",
                    "numdotdecimal",
                    "fixed-zero",
                } or not re.fullmatch(
                    r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
                    binding["namespaces"].get(prefix, ""),
                ):
                    return None
            units = evidence.units.get(attrs.get("unitref", ""), [])
            if len(units) != 1 or len(units[0]["children"]) != 1:
                return None
            measure = units[0]["children"][0]
            prefix, _, currency = measure["text"].strip().partition(":")
            share_binding = _statement_share_binding(table, binding, measure)
            if not share_binding and (
                measure["namespace"] != "http://www.xbrl.org/2003/instance"
                or measure["tag"].partition(":")[2] != "measure"
                or measure["children"]
                or measure["namespaces"].get(prefix) != "http://www.xbrl.org/2003/iso4217"
                or currency != table.currency
                or (scale == "0" and currency != "USD")
            ):
                return None
            raw = parse_number(binding["text"])
            visible = parse_number(table.grid[row][col])
            if inline_fixed_zero(binding, table.grid[row][col]):
                raw = Decimal(0)
            if raw is None or (visible is not None and abs(raw) != abs(visible)):
                return None
            if not share_binding:
                scales.add(scale)
    return _SCALES[next(iter(scales))] if len(scales) == 1 else None
