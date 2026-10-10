"""从原页字形定位无边框合并报表；拒绝单位、列口径或年份歧义。"""

from __future__ import annotations

import re
from typing import Any

import pymupdf

from scripts.p3_evidence_match import SourceContext
from scripts.p3_gold_contract import Document, FactTruth, FinancialIdentity
from scripts.p3_private_annotation_assist import (
    METRICS,
    compact,
    locator,
    metric_from_label,
    original_number,
    statement_headings,
)


def statement_unit(text: str) -> tuple[str, int] | None:
    raw = re.sub(r"\s+", "", text)
    if "人民币" not in raw:
        return None
    found = re.findall(r"(?:单位(?:均为|为|[:：])(?:人民币)?|人民币)(百万元|千元|万元|元)", raw)
    if len(set(found)) != 1:
        return None
    label = found[0]
    return label, {"元": 1, "千元": 1000, "万元": 10000, "百万元": 1000000}[label]


def header_year(text: str) -> int:
    match = re.search(r"20\d{2}", compact(text))
    if match is None:
        raise ValueError("original_header_year_missing")
    return int(match[0])


def original_headers(words: list[Any]) -> list[Any]:
    anchors = [w for w in words if re.fullmatch(r"20\d{2}(?:年.*)?", compact(w[4]))]
    result = []
    for anchor in anchors:
        peers = [w for w in anchors if abs(w[1] - anchor[1]) <= 3]
        next_x = min((w[0] for w in peers if w[0] > anchor[0]), default=float("inf"))
        parts = [anchor]
        for word in sorted(words, key=lambda w: w[0]):
            if not (anchor[2] <= word[0] < next_x and abs(word[1] - anchor[1]) <= 3):
                continue
            if not re.fullmatch(r"[\d年月日度末期至截至/\-]+", compact(word[4])):
                break
            if word[0] - parts[-1][2] > 18:
                break
            parts.append(word)
        result.append(
            (
                min(w[0] for w in parts),
                min(w[1] for w in parts),
                max(w[2] for w in parts),
                max(w[3] for w in parts),
                "".join(w[4] for w in parts),
            )
        )
    return result


def header_band(header: Any, peers: list[Any]) -> tuple[float, float]:
    centers = sorted((h[0] + h[2]) / 2 for h in peers)
    center = (header[0] + header[2]) / 2
    at = centers.index(center)
    left = (centers[at - 1] + center) / 2 if at else center - (centers[1] - center) / 2
    right = (
        (center + centers[at + 1]) / 2
        if at < len(centers) - 1
        else center + (center - centers[at - 1]) / 2
    )
    return left, right


def original_labels(words: list[Any]) -> list[Any]:
    rows: list[list[Any]] = []
    for word in sorted(words, key=lambda w: (w[1], w[0])):
        row = next((r for r in reversed(rows) if abs(r[0][1] - word[1]) <= 3), None)
        if row is None:
            rows.append([word])
        else:
            row.append(word)
    result = []
    for row in rows:
        chunks: list[list[Any]] = []
        for word in sorted(row, key=lambda w: w[0]):
            if not re.search(r"[\u4e00-\u9fff]", word[4]):
                continue
            if not chunks or word[0] - chunks[-1][-1][2] > 32:
                chunks.append([word])
            else:
                chunks[-1].append(word)
        for chunk in chunks:
            text = "".join(w[4] for w in chunk)
            if metric_from_label(text) is not None:
                result.append(
                    (
                        min(w[0] for w in chunk),
                        min(w[1] for w in chunk),
                        max(w[2] for w in chunk),
                        max(w[3] for w in chunk),
                        text,
                    )
                )
    return result


def original_period_glyphs(page: Any, top: float, bottom: float) -> list[Any]:
    result = []
    pattern = re.compile(
        r"(?<!\d)2\s*0\s*\d\s*\d(?:\s*年(?:\s*\d{1,2}\s*月\s*\d{1,2}\s*日|度)?)?(?!\d)"
    )
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            if not (top <= line["bbox"][1] < bottom):
                continue
            chars = [c for span in line["spans"] for c in span["chars"]]
            text = "".join(c["c"] for c in chars)
            for match in pattern.finditer(text):
                selected = chars[match.start() : match.end()]
                result.append(
                    (
                        min(c["bbox"][0] for c in selected),
                        min(c["bbox"][1] for c in selected),
                        max(c["bbox"][2] for c in selected),
                        max(c["bbox"][3] for c in selected),
                        match[0],
                    )
                )
    return result


def relative_year_headers(page: Any, top: float, bottom: float, year: int) -> list[Any]:
    result = []
    pattern = re.compile(r"(?:本年|上年)(?:年)?(?:末|初)?(?:余额|金额|发生额|数)?")
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            if not (top <= line["bbox"][1] < bottom):
                continue
            chars = [c for span in line["spans"] for c in span["chars"]]
            text = "".join(c["c"] for c in chars)
            for match in pattern.finditer(text):
                selected = chars[match.start() : match.end()]
                result.append(
                    (
                        min(c["bbox"][0] for c in selected),
                        min(c["bbox"][1] for c in selected),
                        max(c["bbox"][2] for c in selected),
                        max(c["bbox"][3] for c in selected),
                        match[0],
                        year if match[0].startswith("本年") else year - 1,
                    )
                )
    return result


def column_year(header: Any) -> int:
    return header[5] if len(header) > 5 else header_year(header[4])


def collect_native_statement(
    replay: Any, doc: Document, page: Any, year: int, ordinal: int
) -> list[FactTruth]:
    headings = statement_headings(page)
    words = page.get_text("words")
    found: dict[tuple[str, str], FactTruth] = {}
    for hi, heading in enumerate(headings):
        y0, y1, scope = heading
        if scope != "consolidated":
            continue
        bottom = headings[hi + 1][0] if hi + 1 < len(headings) else page.rect.height
        area = pymupdf.Rect(0, max(0, y0 - 45), page.rect.width, bottom)
        text = page.get_text("text", clip=area)
        unit = statement_unit(text)
        if unit is None:
            replay.diagnostics["native_statement_unit_unresolved"] += 1
            continue
        unit_label, scale = unit
        selected = [w for w in words if y1 <= w[1] < bottom]
        years = original_period_glyphs(page, max(0, y0 - 45), bottom)
        relative = relative_year_headers(page, max(0, y0 - 45), bottom, year)
        if relative and {header_year(h[4]) for h in years} == {year}:
            # 相对列只有在同一报表原页声明本报告年份时才能解释；引文保留原列名。
            years.extend(relative)
        for label_word in original_labels(selected):
            code = metric_from_label(label_word[4])
            if code is None:
                continue
            row_values = []
            for word in selected:
                if word[0] <= label_word[2] or abs(word[1] - label_word[1]) > 3:
                    continue
                try:
                    original_number(word[4])
                except ValueError:
                    continue
                row_values.append(word)
            for word in row_values:
                candidates = []
                for h in years:
                    peers = [p for p in years if abs(p[1] - h[1]) <= 3]
                    if h[3] >= word[1] or len(peers) < 2:
                        continue
                    left, right = header_band(h, peers)
                    if left < (word[0] + word[2]) / 2 < right:
                        candidates.append(h)
                if not candidates:
                    continue
                header = max(candidates, key=lambda h: h[3])
                peer_headers = [h for h in years if abs(h[1] - header[1]) <= 3]
                if len(peer_headers) < 2 or len({column_year(h) for h in peer_headers}) < 2:
                    continue
                heading_text = compact(
                    page.get_text("text", clip=pymupdf.Rect(0, y0, page.rect.width, y1))
                )
                if "及" in heading_text or "和银行" in heading_text:
                    markers = [
                        w
                        for w in selected
                        if w[3] <= header[1]
                        and compact(w[4])
                        in {
                            "本集团",
                            "集团",
                            "合并",
                            "本银行",
                            "银行",
                            "本行",
                            "公司",
                            "本公司",
                            "母公司",
                        }
                    ]
                    if not markers:
                        replay.diagnostics["native_mixed_scope_unresolved"] += 1
                        continue
                    center = (header[0] + header[2]) / 2
                    closest = min(markers, key=lambda w: abs((w[0] + w[2]) / 2 - center))
                    if compact(closest[4]) not in {"本集团", "集团", "合并"}:
                        continue
                financial_year = column_year(header)
                if financial_year not in (year, year - 1):
                    continue
                value_box, label_box, header_box = (list(w[:4]) for w in (word, label_word, header))
                left, right = header_band(header, peer_headers)
                header_box[0], header_box[2] = left, right
                quote, label_text, header_text = (
                    page.get_text("text", clip=pymupdf.Rect(b)).strip()
                    for b in (value_box, label_box, header_box)
                )
                try:
                    value = original_number(quote)
                    if re.sub(r"\s+", "", header_text) != re.sub(r"\s+", "", header[4]):
                        replay.diagnostics["native_period_header_clip_mismatch"] += 1
                        continue
                    if value != original_number(word[4]) or metric_from_label(label_text) != code:
                        continue
                    # 行列来自原页字形排序；不复用生产 parser 的表格或财务值。
                    row_bands = sorted({round(w[1], 1) for w in selected})
                    row = row_bands.index(round(word[1], 1))
                    col = sorted(peer_headers, key=lambda w: w[0]).index(header) + 1
                    cell = replay.add(
                        doc,
                        locator(
                            "table_cell",
                            page=page.number + 1,
                            bbox=value_box,
                            table_ordinal=ordinal + hi,
                            row=row,
                            col=col,
                        ),
                        quote,
                    )
                    label = replay.add(
                        doc,
                        locator("pdf_region", page=page.number + 1, bbox=label_box),
                        label_text,
                    )
                    period = replay.add(
                        doc,
                        locator("pdf_region", page=page.number + 1, bbox=header_box),
                        header_text,
                    )
                    replay.contexts[cell.key] = SourceContext(
                        cell_key=cell.key,
                        row_label_keys=[label.key],
                        period_header_keys=[period.key],
                        row_label_joiner="",
                        period_header_joiner="",
                    )
                    identity = FinancialIdentity(
                        document_id=doc.document_id,
                        entity_key=doc.entity_key,
                        metric_code=code,
                        scope="consolidated",
                        period_type=METRICS[code][2],
                        period_start=None
                        if METRICS[code][2] == "point_in_time"
                        else f"{financial_year}-01-01",
                        period_end=f"{financial_year}-12-31",
                        unit=unit_label,
                        scale=scale,
                        currency="CNY",
                        authority="statement",
                    )
                    found.setdefault(
                        (code, identity.period_end),
                        FactTruth(
                            identity=identity,
                            value=format(value, "f"),
                            sources=[replay.source(doc, cell, label_text, header_text)],
                        ),
                    )
                except ValueError:
                    replay.diagnostics["native_statement_cell_rejected"] += 1
    return list(found.values())
