"""从真实 iXBRL 续接文本建立可重放的逻辑视图，保留原文 DOM 定位。"""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET
from itertools import pairwise
from typing import Any

from defusedxml.ElementTree import fromstring

from app.facts.note_fees_esef_layout import compact, swedish_amount
from app.ingest.models import Extractor, TableData

TEXT_SCHEMA = "inline-source-esef-text-fees-v1"
TEXT_PROOF = "p5-b52-esef-text-fee-v1"
_NUMBER = re.compile(r"(?<![\d,])[–−-]?\d+(?:\s+\d{3})*(?:,\d+)?(?![\d,])")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


def text_view(parts: list[dict[str, Any]]) -> dict[str, Any] | None:
    """年份头限定列数；每个金额都是同一原始节点中的连续字符片段。"""
    header = None
    for index, part in enumerate(parts):
        text = part["text"]
        matches = list(_YEAR.finditer(text))
        if len(matches) in {2, 4} and not text[matches[-1].end() :].strip():
            year_values = [m.group() for m in matches]
            if len(set(year_values)) == 2 and year_values == sorted(
                set(year_values), reverse=True
            ) * (len(year_values) // 2):
                header = index, matches
                break
    if header is None:
        return None
    index, years = header
    count = len(years)
    title = parts[0]["text"].strip()
    grid: list[list[str | None]] = [[title] + [""] * count]
    group_headers = [p for p in parts[1:index] if "koncernen" in compact(p["text"])]
    if group_headers:
        words = compact(group_headers[-1]["text"])
        if words == "koncernenmoderbolaget" and count == 4:
            grid.append(["", "KONCERNEN", "", "MODERBOLAGET", ""])
        else:
            return None
    elif "koncernen" not in compact(title) or count != 2:
        return None
    header_text = parts[index]["text"]
    grid.append([header_text[: years[0].start()].strip()] + [m.group() for m in years])
    header_rows = len(grid)
    anchors: dict[str, dict[str, Any]] = {}
    raw_overrides: dict[tuple[int, int], str] = {}
    label = ""
    for part in parts[index + 1 :]:
        text = part["text"]
        matches = list(_NUMBER.finditer(text))
        if len(matches) != count:
            clean = text.strip()
            if clean and not matches:
                label = clean
                grid.append([clean] + [""] * count)
            continue
        prefix = text[: matches[0].start()].strip()
        # 原节点必须是一整行；金额之外不能残留说明文字。
        if text[matches[-1].end() :].strip() or any(
            text[a.end() : b.start()].strip() for a, b in pairwise(matches)
        ):
            continue
        row = len(grid)
        grid.append([prefix or label] + [str(swedish_amount(m.group())) for m in matches])
        for col, match in enumerate(matches, 1):
            raw_overrides[row, col] = match.group()
            anchors[f"{row},{col}"] = {
                "disclosure_id": parts[0]["attributes"]["id"],
                "element_id": part["attributes"]["id"],
                "start": match.start(),
                "end": match.end(),
                "row_text": text,
            }
    return {
        "grid": grid,
        "header_rows": header_rows,
        "anchors": anchors,
        "raw_overrides": raw_overrides,
    }


def capture_text_parts(nodes: list[ET.Element]) -> list[dict[str, Any]]:
    result = []
    for node in nodes:
        fragment = copy.copy(node)
        fragment.tail = None
        result.append(
            {
                "tag": node.tag,
                "attributes": dict(node.attrib),
                "text": "".join(node.itertext()),
                "original_xml": ET.tostring(fragment, encoding="unicode"),
            }
        )
    return result


def text_projection_matches(table: TableData, scope: dict[str, Any]) -> bool:
    projection = scope.get("text_projection")
    if table.extractor is not Extractor.HTML_TEXT or not projection:
        return False
    parts = projection["parts"]
    if len(parts) != len(scope["disclosure_chain"]):
        return False
    for part, original in zip(parts, scope["disclosure_chain"], strict=True):
        try:
            node = fromstring(part["original_xml"])
        except ET.ParseError:
            return False
        if (node.tag, dict(node.attrib), "".join(node.itertext())) != (
            part["tag"],
            part["attributes"],
            part["text"],
        ) or (part["tag"], part["attributes"]) != (original["tag"], original["attributes"]):
            return False
    restored = text_view(parts)
    return bool(
        restored
        and table.grid == restored["grid"]
        and table.header_rows == restored["header_rows"]
        and projection["anchors"] == restored["anchors"]
        and all(table.raw_text_at(r, c) == raw for (r, c), raw in restored["raw_overrides"].items())
    )


def text_source_anchor(table: TableData, row: int, col: int) -> dict[str, Any]:
    evidence = table.inline_source_evidence
    if evidence is None or evidence.scope_context is None:
        raise ValueError("定位文本缺少原文来源")
    return dict(evidence.scope_context["text_projection"]["anchors"][f"{row},{col}"])
