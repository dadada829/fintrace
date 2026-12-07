"""Source-only proof for a Chinese annual main-table row across a bounded page break."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import TypeAlias

import pymupdf

from app.ingest.normalize import (
    CNY_AMOUNT_UNITS_BY_SCALE,
    chinese_amount_declaration,
    normalize_text,
)
from app.ingest.pdf_labels import signed_income_label
from app.ingest.statements import chinese_scoped_statement_title
from app.rag.original_pdf import ASharePresentation, OriginalPdfRegion
from app.rag.original_source import require_source_digest

LOOKBACK_PAGES = 3
TABLE_LEXICAL_POLICY = "a-share-table-lexical-native-v3"
TABLE_LEXICAL_REWRITE_POLICY = "a-share-table-lexical-rewrite-native-v3"
NOMINATION_TITLES = {"balance_sheet": "合并资产负债表", "cash_flow": "合并现金流量表"}
TITLES = NOMINATION_TITLES | {"income_statement": "合并利润表"}
_MONEY = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}")
_YEAR = r"(?:19|20)\d{2}"
_DATE = re.compile(rf"({_YEAR})年12月31日")
_FLOW = re.compile(rf"({_YEAR})年度")
_FLOW_CAPTION = re.compile(rf"({_YEAR})年1[-–—至]12月")
_BOUNDARY = re.compile(
    r"(?:[一二三四五六七八九十0-9]+[、.])?(?:财务报表附注|审计报告|财务报表补充资料|(?:合并)?财务报表项目注释|"
    r"合并及(?:母)?公司(?:资产负债表|利润表|现金流量表)|(?:合并|母公司)?(?:股东|所有者)权益变动表)"
)
_CLOSING = re.compile(
    r"(?:[一二三四五六七八九十]+[、.])?(?:期末现金[及和]现金等价物余额|"
    r"负债[和及](?:所有者权益|股东权益)(?:\(或(?:所有者权益|股东权益)\))?总计)"
)


def _compact(text: str) -> str:
    return "".join(normalize_text(text).split())


def _mid_y(region: OriginalPdfRegion) -> float:
    return (region.bbox[1] + region.bbox[3]) / 2


@dataclass(frozen=True, slots=True)
class StatementRowProof:
    label: tuple[OriginalPdfRegion, ...]
    headers: tuple[str, str]
    unit: str
    scale: int
    witnesses: tuple[OriginalPdfRegion, ...]


@dataclass(frozen=True, slots=True)
class StatementWindow:
    """A native heading window can nominate candidates, never qualify an amount."""

    first_page: int
    first_y: float
    end: tuple[int, float]

    def contains(self, page: int | None, bbox: list[float] | None) -> bool:
        return bool(
            page is not None
            and bbox
            and (self.first_page, self.first_y) <= (page, bbox[1])
            and (page, bbox[3]) <= self.end
        )


def _boundary(quote: str) -> str | None:
    return chinese_scoped_statement_title(quote) or (
        "other" if _BOUNDARY.fullmatch(_compact(quote)) else None
    )


@lru_cache(maxsize=12)
def read_statement_windows(
    data: bytes, *, source_sha256: str, kind: str
) -> tuple[StatementWindow, ...]:
    """Nominate geometry-bounded rows even when a stored table lost its title."""
    require_source_digest(data, source_sha256)
    title = NOMINATION_TITLES.get(kind)
    if title is None or not data.startswith(b"%PDF-"):
        return ()
    events = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page in pdf:
            # Fast text prefilter; only obtain positioned lines on possible anchor pages.
            text = _compact(page.get_text())
            if not any(
                term in text
                for term in (
                    "资产负债表",
                    "利润表",
                    "损益表",
                    "现金流量表",
                    "财务报表附注",
                    "审计报告",
                    "财务报表补充资料",
                    "权益变动表",
                )
            ):
                continue
            for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                for line in block.get("lines", ()):
                    quote = "".join(span["text"] for span in line["spans"])
                    if boundary := _boundary(quote):
                        events.append((page.number + 1, line["bbox"][1], line["bbox"][3], boundary))
        end_page = len(pdf) + 1
    events.sort()
    return tuple(
        StatementWindow(page, bottom, min((page + LOOKBACK_PAGES + 1, 0), stop[:2]))
        for (page, _top, bottom, boundary), stop in zip(
            events, [*events[1:], (end_page, 0, 0, "end")], strict=False
        )
        if boundary == title
    )


def _header_pairs(
    lines: Sequence[OriginalPdfRegion], kind: str
) -> Iterator[tuple[OriginalPdfRegion, OriginalPdfRegion]]:
    pattern = _DATE if kind == "balance_sheet" else _FLOW
    for label in lines:
        if label.kind != "line" or _compact(label.quote) != "项目":
            continue
        periods = sorted(
            (
                r
                for r in lines
                if r.kind == "line"
                and r.bbox[0] > label.bbox[2]
                and abs(_mid_y(r) - _mid_y(label)) <= 5
                and (
                    pattern.fullmatch(_compact(r.quote))
                    or (kind == "balance_sheet" and _compact(r.quote) in {"期末余额", "期初余额"})
                )
            ),
            key=lambda r: r.bbox[0],
        )
        if len(periods) == 2 and periods[0].bbox[2] + 20 < periods[1].bbox[0]:
            yield periods[0], periods[1]


_BBox: TypeAlias = tuple[float, float, float, float]
_Amounts: TypeAlias = tuple[tuple[OriginalPdfRegion, ...], tuple[OriginalPdfRegion, ...]]
_FloatPair: TypeAlias = tuple[float, float]


def _amount_bands(
    lines: Sequence[OriginalPdfRegion], centers: _FloatPair, spacing: float
) -> _Amounts:
    """Read only whole native decimal words in the two printed column bands."""
    left, right = (
        tuple(
            r
            for r in lines
            if r.kind == "word"
            and _MONEY.fullmatch(_compact(r.quote))
            and center - spacing * 0.48 <= r.bbox[2] <= center + spacing * 0.66
        )
        for center in centers
    )
    return left, right


def _matching_edges(bands: _Amounts, edges: _FloatPair) -> _Amounts:
    left, right = (
        tuple(r for r in band if abs(r.bbox[2] - edge) <= 4)
        for band, edge in zip(bands, edges, strict=True)
    )
    return left, right


def _unique_edges(bands: _Amounts) -> tuple[int, int] | None:
    found = set()
    for left in bands[0]:
        for right in bands[1]:
            if abs(_mid_y(left) - _mid_y(right)) <= 3:
                found.add((round(left.bbox[2]), round(right.bbox[2])))
    if not found:
        return None
    first = min(found)
    return (
        first
        if all(abs(a - b) <= 4 for pair in found for a, b in zip(pair, first, strict=True))
        else None
    )


def _amount_row_label(
    lines: Sequence[OriginalPdfRegion],
    *,
    labels: frozenset[str],
    amount_y: float,
    right_limit: float,
    wrapped_bbox: _BBox | None,
) -> tuple[OriginalPdfRegion, ...]:
    native_lines = tuple(r for r in lines if r.kind == "line" and r.bbox[2] < right_limit)
    single = tuple(
        r for r in native_lines if abs(_mid_y(r) - amount_y) <= 4 and _compact(r.quote) in labels
    )
    if single:
        return single if len(single) == 1 else ()
    if wrapped_bbox is None:
        return ()
    # A wrapped sign annotation is not a different row. Both printed lines
    # must fit the same persisted label cell and bracket the amount baseline.
    left, top, right, bottom = wrapped_bbox
    parts = tuple(
        r
        for r in native_lines
        if left - 2 <= r.bbox[0] and r.bbox[2] <= right + 2 and top <= _mid_y(r) <= bottom
    )
    if len(parts) != 2:
        return ()
    first, last = parts
    joined = first.quote + last.quote
    if (
        not _mid_y(first) <= amount_y <= _mid_y(last)
        or not -2 <= last.bbox[1] - first.bbox[3] <= 6
        or not signed_income_label(joined)
        or _compact(joined) not in labels
    ):
        return ()
    return parts


def prove_statement_row(
    pages: Mapping[int, Sequence[OriginalPdfRegion]],
    *,
    kind: str,
    page: int,
    boxes: tuple[_BBox, _BBox],
    labels: frozenset[str],
    presentation: ASharePresentation | None,
    wrapped_label_bbox: _BBox | None = None,
) -> StatementRowProof | None:
    """Tie both native amount cells to one heading, uninterrupted pages and printed periods.

    The requested year, the persisted table title and its period hints are not evidence.
    The caller supplies glyph boxes already matched to persisted cells in the same row.
    """
    title = TITLES.get(kind)
    if title is None:
        return None
    by_page = {
        n: sorted(
            (r for r in pages.get(n, ()) if r.kind in {"line", "word"}), key=lambda r: r.bbox[1]
        )
        for n in range(max(1, page - LOOKBACK_PAGES), page + 1)
    }
    top = min(box[1] for box in boxes)
    boundaries = [
        r
        for n, lines in by_page.items()
        for r in lines
        if r.kind == "line" and (n < page or r.bbox[3] <= top) and _boundary(r.quote)
    ]
    if not boundaries:
        return None
    anchor = boundaries[-1]
    if chinese_scoped_statement_title(anchor.quote) != title:
        return None
    if kind == "income_statement" and anchor.page_no != page - 1:
        # Only verify the adjoining income-statement continuation here; same-page
        # annual statements already have an independent proof path.
        return None
    bottom = max(b[3] for b in boxes)
    label_bottom = max(bottom, wrapped_label_bbox[3]) if wrapped_label_bbox else bottom
    if kind == "income_statement" and any(
        r.kind == "line" and r.bbox[1] <= label_bottom and _boundary(r.quote) for r in by_page[page]
    ):
        return None
    scoped = {
        n: [
            r
            for r in by_page[n]
            if (n != anchor.page_no or r.bbox[1] >= anchor.bbox[3])
            and (n != page or r.bbox[1] <= (label_bottom if r.kind == "line" else bottom) + 2)
        ]
        for n in range(anchor.page_no, page + 1)
    }
    if not all(scoped.values()) or any(
        r.kind == "line"
        and _CLOSING.fullmatch(_compact(r.quote))
        and (n < page or r.bbox[3] < top - 2)
        for n, lines in scoped.items()
        for r in lines
    ):
        return None
    all_headers = {n: tuple(_header_pairs(lines, kind)) for n, lines in scoped.items()}
    if any(len(pairs) > 1 for pairs in all_headers.values()):
        return None
    header = next((pairs[0] for pairs in all_headers.values() if pairs), None)
    if header is None or header[0].page_no > anchor.page_no + 1:
        return None
    if kind == "income_statement" and header[0].page_no != anchor.page_no:
        return None
    current_header, prior_header = header
    header_page = current_header.page_no
    names = tuple(_compact(r.quote) for r in header)
    left_center, right_center = ((r.bbox[0] + r.bbox[2]) / 2 for r in header)
    centers = (left_center, right_center)
    spacing = centers[1] - centers[0]
    if spacing < 35:
        return None
    declarations = [
        (r, d)
        for lines in scoped.values()
        for r in lines
        if r.kind == "line" and (d := chinese_amount_declaration(r.quote)) is not None
    ]
    currencies = set().union(*(d[0] for _, d in declarations))
    scales = set().union(*(d[1] for _, d in declarations))
    if len(scales) != 1 or currencies - {"CNY"}:
        return None
    witnesses = [anchor, *header, *(r for r, _ in declarations)]
    if not currencies:
        if presentation is None or presentation.currency is None:
            return None
        witnesses.append(presentation.currency)
    captions = [
        (r, m[1])
        for n, lines in scoped.items()
        if n <= header_page
        for r in lines
        if r.kind == "line" and (r.page_no < header_page or r.bbox[3] <= current_header.bbox[1])
        if (m := (_DATE if kind == "balance_sheet" else _FLOW_CAPTION).fullmatch(_compact(r.quote)))
    ]
    if names == ("期末余额", "期初余额"):
        if len(captions) != 1:
            return None
        year = int(captions[0][1])
    else:
        pattern = _DATE if kind == "balance_sheet" else _FLOW
        first, second = (pattern.fullmatch(name) for name in names)
        if first is None or second is None or int(first[1]) - int(second[1]) != 1:
            return None
        year = int(first[1])
        if kind == "income_statement" and len(captions) != 1:
            return None
        if kind == "cash_flow" and not captions:
            if (
                presentation is None
                or presentation.report_period is None
                or presentation.report_period[0] != first[1]
            ):
                return None
            witnesses.append(presentation.report_period[1])
    if any(int(value) != year for _, value in captions) or (
        presentation is not None
        and presentation.report_period is not None
        and int(presentation.report_period[0]) != year
    ):
        return None
    witnesses.extend(r for r, _ in captions)
    if header_page > anchor.page_no:
        # Detached cover: require a footer heading and the following page's early columns.
        previous_height = next((r.bbox[3] for r in pages[anchor.page_no] if r.kind == "page"), 0)
        next_height = next((r.bbox[3] for r in pages[header_page] if r.kind == "page"), 0)
        if not (
            previous_height
            and next_height
            and anchor.bbox[1] >= previous_height * 0.75
            and current_header.bbox[1] <= next_height * 0.25
            and captions
        ):
            return None
    edges = (boxes[0][2], boxes[1][2])
    last_data = None
    for n, lines in scoped.items():
        headers = all_headers[n]
        if headers:
            repeated = headers[0]
            if tuple(_compact(r.quote) for r in repeated) != names or any(
                abs((r.bbox[0] + r.bbox[2]) / 2 - center) > 5
                for r, center in zip(repeated, centers, strict=True)
            ):
                return None
            if n != header_page:
                witnesses.extend(repeated)
            lines = [r for r in lines if r.bbox[1] >= max(r.bbox[3] for r in repeated)]
        bands = _amount_bands(lines, centers, spacing)
        aligned = _matching_edges(bands, edges)
        if any(bands) and not any(aligned):
            return None
        if not any(aligned):
            if n != anchor.page_no:
                return None
            continue
        height = next((r.bbox[3] for r in pages[n] if r.kind == "page"), 0)
        first_data = min(r.bbox[1] for band in aligned for r in band)
        if (
            kind == "income_statement"
            and n == page
            and (
                not height
                or first_data > height * 0.25
                or last_data is None
                or last_data < height * 0.80
            )
        ):
            return None
        if n != anchor.page_no and not headers:
            # Without repeated columns, aligned values must reach the prior foot
            # and resume at the top (or begin at the first label after a footer stub).
            if (
                not height
                or first_data > height * 0.22
                or (last_data is None and n != anchor.page_no + 1)
            ):
                return None
            if last_data is None:
                if kind == "income_statement":
                    return None
                if header_page != anchor.page_no or prior_header.bbox[1] < height * 0.75:
                    return None
                first_label = (
                    "货币资金" if kind == "balance_sheet" else "销售商品、提供劳务收到的现金"
                )
                if not any(
                    r.kind == "line"
                    and _compact(r.quote) == first_label
                    and r.bbox[2] < left_center
                    and abs(r.bbox[1] - first_data) <= 3
                    for r in lines
                ):
                    return None
            elif last_data < height * 0.80:
                return None
        if n < page or first_data < top - 3:
            local_edges = _unique_edges(bands)
            if local_edges is None or any(
                abs(a - b) > 4 for a, b in zip(local_edges, edges, strict=True)
            ):
                return None
        last_data = max(r.bbox[3] for band in aligned for r in band)
    target_lines = scoped[page]
    y = sum(b[1] + b[3] for b in boxes) / 4
    peers = [
        tuple(r for r in band if abs(_mid_y(r) - y) <= 3)
        for band in _amount_bands(target_lines, centers, spacing)
    ]
    if any(
        len(band) != 1 or abs(band[0].bbox[2] - edge) > 1
        for band, edge in zip(peers, edges, strict=True)
    ):
        return None
    row_label = _amount_row_label(
        target_lines,
        labels=labels,
        amount_y=y,
        right_limit=centers[0] - 10,
        wrapped_bbox=wrapped_label_bbox if kind == "income_statement" else None,
    )
    if not row_label:
        return None
    scale = scales.pop()
    paths = tuple(
        f"{v}年12月31日" if kind == "balance_sheet" else f"{v}年1月1日至{v}年12月31日"
        for v in (year, year - 1)
    )
    return StatementRowProof(
        row_label, (paths[0], paths[1]), CNY_AMOUNT_UNITS_BY_SCALE[scale], scale, tuple(witnesses)
    )
