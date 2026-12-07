"""Fail-closed coverage audit of a digest-bound native annual statement.

Only the supported ruled-grid shape can produce a complete coverage certificate.
The receipt carries original-source witnesses for engineering review.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from typing import TypeAlias

import pymupdf

from app.facts.pdf_guard import canonical_label
from app.ingest.normalize import (
    CN_ACCOUNTING_YEAR,
    chinese_amount_declaration,
    normalize_text,
    parse_number,
)
from app.ingest.pdf_labels import is_split_equity_total_start, split_equity_total_label
from app.ingest.statements import chinese_scoped_statement_title
from app.rag.original_pdf import (
    ASharePresentation,
    OriginalPdfRegion,
    read_pdf_a_share_presentation,
)
from app.rag.original_source import OriginalSourceDigestError, require_source_digest

Box: TypeAlias = tuple[float, float, float, float]
_TITLES = {
    "balance_sheet": "合并资产负债表",
    "income_statement": "合并利润表",
    "cash_flow": "合并现金流量表",
}
_CLOSINGS = {
    "balance_sheet": re.compile(
        r"负债[及和](?:所有者权益|股东权益)(?:\(或(?:所有者权益|股东权益)\))?总计"
    ),
    "cash_flow": re.compile(r"[期年]末现金[及和]现金等价物余额"),
    "income_statement": re.compile(r"(?:\(二\))?稀释每股收益(?:\((?:人民币)?元/股\))?"),
}
_SECTION = re.compile(
    r"(?:[一二三四五六七八九十\d]+[、.])?(?:财务报表附注|(?:合并|母公司)(?:股东|所有者)权益变动表)"
)
_DATE = re.compile(r"((?:19|20)\d{2})年12月31日")
_ANNUAL = re.compile(r"((?:19|20)\d{2})年度")
_CALENDAR = re.compile(r"((?:19|20)\d{2})年1[-—–至]12月")
_NOTE_HEADER = re.compile(r"注|附注(?:[一二三四五六七八九十百]+|[0-9]+)?")
_NOTE_REFERENCE = re.compile(r"\([一二三四五六七八九十百]+\)")
_UNIT_GLOSSARY = re.compile(r"元/万元指(?P<definition>.+)")
_CNY_UNIT_DEFINITIONS = {"人民币元/万元", "人民币元/人民币万元"}
_GLOSSARY_HEADER = ("释义项", "指", "释义内容")
_CURRENCY_UNITS = re.compile(r"元[、/,]万元(?:[、/,]亿元)?")
_CURRENCY_DEFAULT = re.compile(r"若无特别说明[,，]均以人民币为度量货币[。.]?")
_REPORT_PERIOD_LABEL = r"报告期(?:内)?(?:[、,，](?:本报告期|本期|本年))*"
_REPORT_PERIOD_KEY = rf"{_REPORT_PERIOD_LABEL}指"
_REPORT_PERIOD_START = re.compile(rf"{_REPORT_PERIOD_KEY}(?:19|20)[0-9]{{2}}年")
_REPORT_PERIOD_BLOCK = re.compile(rf"^{_REPORT_PERIOD_LABEL}\n指\n", re.MULTILINE)
_REPORT_YEAR_LABEL = re.compile(rf"{_REPORT_PERIOD_KEY}{_ANNUAL.pattern}[。.]?")
_REPORT_PERIOD = re.compile(
    rf"{_REPORT_PERIOD_KEY}(?P<year>(?:19|20)[0-9]{{2}})年0?1月0?1日"
    r"(?:至|到|-{1,2}|[—–]{1,2})"
    r"(?P=year)年12月31日(?:[,，、](?P=year)年度)?[。.]?"
)
_PAGE_NO = re.compile(r"([1-9][0-9]{0,3})(?:/([1-9][0-9]{0,3}))?")
_CHINESE_PAGE_NO = re.compile(r"第([1-9][0-9]{0,3})页共([1-9][0-9]{0,3})页")
_PAREN_ANNUAL_TITLE = re.compile(
    r"[\u3400-\u9fff]{1,40}\([\u3400-\u9fff]{1,20}\)[\u3400-\u9fff]{1,40}"
    r"(?:19|20)\d{2}年年度报告(?:全文)?"
)
_ANNUAL_HEADER_LABEL = re.compile(r"((?:19|20)\d{2})年年度报告(?:全文)?")
_HEADER_COMPANY_NAME = re.compile(r"[\u3400-\u9fff]{3,40}(?:有限公司|有限责任公司)")
_ACCOUNTING_GROUP_YEAR = re.compile(r"(?:本集团|本公司及本集团)会计年度")
_ACCOUNTING_YEAR_DATES = re.compile(
    rf"{_ACCOUNTING_GROUP_YEAR.pattern}自公历([0-9]{{1,2}})月([0-9]{{1,2}})日起"
    r"至([0-9]{1,2})月([0-9]{1,2})日止[。.]?"
)
_NOTES_NUMBERING = r"(?:[0-9]+|[一二三四五六七八九十]+)[、.]"
_ACCOUNTING_POLICIES = re.compile(rf"(?:{_NOTES_NUMBERING})?重要会计政策(?:及|和|与)会计估计")
_ACCOUNTING_SUBSECTION = re.compile(rf"{_NOTES_NUMBERING}[\u3400-\u9fff]{{2,30}}")
_ACCOUNTING_PERIOD = re.compile(rf"(?:{_NOTES_NUMBERING})?会计期间")
_MONEY = re.compile(
    r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)"
)
_MAX_PDF_PAGES = 600
_MAX_STATEMENT_PAGES = 5
_MAX_ROWS = 320


@dataclass(frozen=True)
class AmountWitness:
    page: int
    bbox: Box
    raw: str
    # Audit evidence only; no answer slot or Fact is emitted.
    yuan: Decimal


@dataclass(frozen=True)
class AuditDecision:
    status: str
    cells: tuple[AmountWitness, ...] = ()
    label_fragments: tuple[OriginalPdfRegion, ...] = ()


@dataclass(frozen=True)
class AuditRow:
    page: int
    label: str
    cells: tuple[AmountWitness | None, AmountWitness | None]
    label_fragments: tuple[OriginalPdfRegion, ...] = ()


@dataclass(frozen=True)
class SeparatedTitleWitness:
    separator: Box
    title: tuple[OriginalPdfRegion, ...]
    page_size: tuple[float, float]

    def match_key(self) -> tuple:
        return (
            tuple(round(v, 1) for v in (*self.page_size, *self.separator)),
            tuple(
                (_compact(region.quote), tuple(round(v, 1) for v in region.bbox))
                for region in self.title
            ),
        )


@dataclass(frozen=True)
class ImageHeaderWitness:
    page: int
    bbox: Box
    image_digest: str
    rendered_sha256: str
    separator: Box
    title: tuple[OriginalPdfRegion, ...]
    page_size: tuple[float, float]

    def match_key(self) -> tuple:
        return (
            self.image_digest,
            self.rendered_sha256,
            tuple(round(v, 1) for v in self.bbox),
            SeparatedTitleWitness(self.separator, self.title, self.page_size).match_key(),
        )


@dataclass(frozen=True)
class CoveredStatement:
    digest: str
    kind: str
    heading: OriginalPdfRegion
    next_boundary: OriginalPdfRegion
    closing_page: int
    headers: tuple[str, str]
    years: tuple[int, int]
    scale: int
    period_witness: OriginalPdfRegion
    currency_witness: OriginalPdfRegion
    grid_pages: tuple[int, ...]
    footer_witnesses: tuple[tuple[OriginalPdfRegion, ...], ...]
    common_control_note: tuple[OriginalPdfRegion, ...]
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...]
    rows: tuple[AuditRow, ...]
    running_title_witnesses: tuple[OriginalPdfRegion, ...] = ()
    image_header_witnesses: tuple[ImageHeaderWitness, ...] = ()
    separated_title_witnesses: tuple[SeparatedTitleWitness, ...] = ()
    period_report_title_witness: OriginalPdfRegion | None = None

    def inspect(self, aliases: Sequence[str], year: int) -> AuditDecision:
        if year not in self.years:
            return AuditDecision("period_outside_columns")
        # Exact row semantics: never infer from a substring, amount or rank.
        accepted = {_metric_label(x) for x in aliases}
        rows = [row for row in self.rows if _metric_label(row.label) in accepted]
        column = self.years.index(year)
        cells = tuple(cell for row in rows if (cell := row.cells[column]) is not None)
        if len(rows) > 1:
            # Two printed rows are not one physical cell, even for equal values.
            return AuditDecision(
                "conflicting_amounts"
                if len({c.yuan for c in cells}) > 1
                else "multiple_source_rows",
                cells,
            )
        if not rows:
            return AuditDecision("metric_not_printed")
        return (
            AuditDecision("unique_native_cell", cells, rows[0].label_fragments)
            if cells
            else AuditDecision("amount_unresolved")
        )


@dataclass(frozen=True)
class ScanFailure:
    reason: str
    page: int | None = None
    bbox: Box | None = None
    native_quote: str | None = None


@dataclass(frozen=True)
class GridRow:
    page: int
    texts: tuple[str, ...]
    boxes: tuple[Box | None, ...]
    tokens: tuple[tuple[tuple[str, Box], ...], ...]
    label_quote: str


@dataclass(frozen=True)
class Grid:
    page: int
    bbox: Box
    rows: tuple[GridRow, ...]


def _compact(value: str) -> str:
    return "".join(normalize_text(value).split()).replace("（", "(").replace("）", ")")


def _metric_label(label: str) -> str:
    # Only grant prefix normalization to the two standard income rows.
    label = _compact(label)
    if re.fullmatch(r"其中[:：](?:营业收入|营业成本)", label):
        return label[3:]
    if label.startswith(("其中:", "其中：")):
        return label
    return _compact(canonical_label(label))


def _lines(page: pymupdf.Page) -> tuple[OriginalPdfRegion, ...]:
    return tuple(
        sorted(
            (
                OriginalPdfRegion(page.number + 1, tuple(line["bbox"]), value, "line")
                for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
                for line in block.get("lines", ())
                if (value := "".join(span["text"] for span in line["spans"]).strip())
            ),
            key=lambda r: r.bbox[1],
        )
    )


def _border(line: OriginalPdfRegion) -> str | None:
    return chinese_scoped_statement_title(line.quote) or (
        "other" if _SECTION.fullmatch(_compact(line.quote)) else None
    )


def _inside(box: Box, token: Box) -> bool:
    return (
        box[0] <= (token[0] + token[2]) / 2 < box[2]
        and box[1] <= (token[1] + token[3]) / 2 < box[3]
    )


def _label_and_note_tokens(
    page: pymupdf.Page,
    boxes: tuple[Box | None, ...],
    texts: tuple[str, ...],
    words: Sequence[tuple[str, Box]],
) -> tuple[tuple[tuple[str, Box], ...], ...] | None:
    """Split a native word spanning the ruled label and note columns."""
    label, note = boxes[:2]
    if (
        len(boxes) != 4
        or not label
        or not note
        or not _NOTE_REFERENCE.fullmatch(texts[1])
        or label[1] != note[1]
        or label[3] != note[3]
        or abs(label[2] - note[0]) > 0.5
        or not any(box[0] < label[2] < box[2] for _, box in words)
        or _compact("".join(text for text, _ in words)) != texts[0] + texts[1]
    ):
        return None
    clip = pymupdf.Rect(label[0], label[1], note[2], note[3])
    characters = [
        (char["c"], tuple(char["bbox"]))
        for block in page.get_text("rawdict", clip=clip, flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
        for line in block.get("lines", ())
        for span in line["spans"]
        for char in span["chars"]
        if _compact(char["c"])
    ]
    groups = tuple(
        tuple((char, bbox) for char, bbox in characters if _inside(box, bbox))
        for box in (label, note)
    )
    if sum(map(len, groups)) != len(characters) or any(
        _compact("".join(char for char, _ in group)) != printed
        for group, printed in zip(groups, texts[:2], strict=True)
    ):
        return None
    return groups


def _grid(page: pymupdf.Page, low: float, high: float) -> Grid | ScanFailure | None:
    tables = page.find_tables(strategy="lines_strict").tables
    windows = [t for t in tables if t.bbox[1] < high - 1 and t.bbox[3] > low + 1]
    if not windows:
        return None
    if len(windows) != 1 or windows[0].bbox[1] < low - 1 or windows[0].bbox[3] > high + 1:
        return ScanFailure("grid_crosses_or_repeats_within_section", page.number + 1)
    table = windows[0]
    if table.col_count not in {3, 4} or table.row_count > _MAX_ROWS:
        return ScanFailure("unsupported_grid_shape", page.number + 1)
    words = [
        (w[4], tuple(w[:4]))
        for w in page.get_text("words")
        if table.bbox[1] <= (w[1] + w[3]) / 2 < table.bbox[3]
    ]
    # Check every visible token in the grid's full vertical band, including
    # outside its x bounds. An omitted or multiply covered token makes it incomplete.
    tokens_seen: set[int] = set()
    rows = []
    for raw, row in zip(table.extract(), table.rows, strict=True):
        if len(raw) != table.col_count or len(row.cells) != table.col_count:
            return ScanFailure("broken_row_grid", page.number + 1)
        boxes = tuple(tuple(box) if box else None for box in row.cells)
        token_lists = []
        for box in boxes:
            indices = [i for i, (_, word) in enumerate(words) if box and _inside(box, word)]
            if tokens_seen.intersection(indices):
                return ScanFailure("overlapping_native_cells", page.number + 1)
            tokens_seen.update(indices)
            token_lists.append(tuple(words[i] for i in indices))
        texts = tuple(_compact(x or "") for x in raw)
        mismatches = {
            i
            for i, (parts, value) in enumerate(zip(token_lists, texts, strict=True))
            if _compact("".join(token for token, _ in parts)) != value
        }
        if mismatches:
            split = (
                _label_and_note_tokens(page, boxes, texts, (*token_lists[0], *token_lists[1]))
                if mismatches <= {0, 1}
                else None
            )
            if split is None:
                return ScanFailure("grid_text_differs_from_native_words", page.number + 1)
            token_lists[:2] = split
        rows.append(GridRow(page.number + 1, texts, boxes, tuple(token_lists), raw[0] or ""))
    if len(tokens_seen) != len(words):
        return ScanFailure("uncovered_native_word_in_table_band", page.number + 1)
    return Grid(page.number + 1, tuple(table.bbox), tuple(rows))


def _running_title(region: OriginalPdfRegion, page_height: float) -> bool:
    return region.bbox[1] < page_height * 0.085 and bool(
        re.fullmatch(
            r"[\u3400-\u9fff]{3,40}(?:19|20)\d{2}年年度报告(?:全文)?",
            _compact(region.quote),
        )
    )


def _parenthesized_running_title(
    lines: Sequence[OriginalPdfRegion], page_height: float, before: float
) -> OriginalPdfRegion | None:
    """Find a single native annual-report title in the margin above the content."""
    titles = [
        region
        for region in lines
        if region.bbox[3] < min(page_height * 0.085, before - 8)
        and _PAREN_ANNUAL_TITLE.fullmatch(_compact(region.quote))
    ]
    return titles[0] if len(titles) == 1 else None


@dataclass(frozen=True)
class _Footer:
    line: OriginalPdfRegion
    number: int
    total: int | None
    anchor_side: str
    anchor_x: float
    page_width: float
    height: float
    chinese_numbering: bool


def _footer(page: pymupdf.Page, lines: Sequence[OriginalPdfRegion]) -> _Footer | None:
    """Find the sole isolated page-number-shaped line in the lower margin."""
    review = []
    width, height = page.rect.width, page.rect.height
    for line in lines:
        x0, y0, x1, y1 = line.bbox
        label = _compact(line.quote)
        chinese = _CHINESE_PAGE_NO.fullmatch(label)
        match = chinese or _PAGE_NO.fullmatch(label)
        max_width = width * (0.16 if chinese else 0.12)
        if match is None or y0 < height * 0.89 or y1 > height or x1 - x0 > max_width:
            continue
        number = int(match[1])
        total = int(match[2]) if match[2] else None
        if total is not None and number > total:
            continue
        center = (x0 + x1) / 2
        if width * 0.35 <= center <= width * 0.65:
            side, edge = "center", center
        elif 0 <= x0 <= width * 0.18:
            side, edge = "left", x0
        elif width * 0.82 <= x1 <= width:
            side, edge = "right", x1
        else:
            continue
        if any(
            other is not line and min(y1, other.bbox[3]) - max(y0, other.bbox[1]) > 2
            for other in lines
        ):
            continue  # A number next to other text or another number is not an isolated footer.
        review.append(_Footer(line, number, total, side, edge, width, height, chinese is not None))
    return review[0] if len(review) == 1 else None


def _matching_footer_page(peer: _Footer, current: _Footer, offset: int) -> bool:
    return (
        peer.number - current.number == offset
        and peer.total == current.total
        and peer.chinese_numbering == current.chinese_numbering
        and abs(peer.page_width - current.page_width) <= 2
        and abs(peer.height - current.height) <= 2
        and abs(peer.line.bbox[1] - current.line.bbox[1]) <= 3
        and abs(peer.line.bbox[3] - current.line.bbox[3]) <= 3
    )


def _footer_sequence(footers: Mapping[int, _Footer], page_no: int) -> tuple[OriginalPdfRegion, ...]:
    """Corroborate a fixed anchor or two repeating outer-margin anchors."""
    if page_no not in footers:
        return ()
    for length in (3, 4):
        for start in range(page_no - length + 1, page_no + 1):
            numbers = range(start, start + length)
            if not all(n in footers for n in numbers):
                continue
            pages = tuple(footers[n] for n in numbers)
            first, second = pages[:2]
            if not all(_matching_footer_page(page, first, i) for i, page in enumerate(pages)):
                continue
            anchors: tuple[_Footer, ...]
            if length == 3:
                anchors = (first,)
            elif first.chinese_numbering and {first.anchor_side, second.anchor_side} == {
                "left",
                "right",
            }:
                # Four pages prove both sides repeat, with identical numbering and height.
                anchors = (first, second)
            else:
                continue
            if all(
                page.anchor_side == anchors[i % len(anchors)].anchor_side
                and abs(page.anchor_x - anchors[i % len(anchors)].anchor_x) <= 3
                for i, page in enumerate(pages)
            ):
                return tuple(page.line for page in pages)
    return ()


_SIGNATURE = re.compile(
    r"(?:(?:公司负责人|法定代表人|主管会计工作负责人|会计机构负责人)[:：]"
    r"[\u3400-\u9fff·]{1,8}){1,3}"
)


_SIGNATURE_NAME = r"[\u3400-\u9fff·]{1,8}"
_CLIPPED_LEAD = re.compile(rf"司负责人[:：](?P<name>{_SIGNATURE_NAME})")


def _clipped_signature(
    line: OriginalPdfRegion,
    grid: Grid,
    end: OriginalPdfRegion,
    outside: Sequence[OriginalPdfRegion],
    parent_pages: Mapping[int, Sequence[OriginalPdfRegion]],
) -> tuple[OriginalPdfRegion, ...]:
    """Confirm a missing first glyph via the three printed roles and a same-report peer."""
    if not (
        grid.page == line.page_no == end.page_no
        and _border(end) == "母公司利润表"
        and grid.bbox[3] <= line.bbox[1] <= grid.bbox[3] + 20
        and grid.bbox[0] - 2 <= line.bbox[0] <= grid.bbox[0] + 12
    ):
        return ()
    match = _CLIPPED_LEAD.fullmatch(_compact(line.quote))
    if match is None:
        return ()
    companions = sorted(
        (r for r in outside if abs(r.bbox[1] - line.bbox[1]) <= 2),
        key=lambda r: r.bbox[0],
    )
    if len(companions) != 3 or companions[0] != line:
        return ()
    lead, supervisor, agency = companions
    if not (
        lead.bbox[2] < supervisor.bbox[0]
        and supervisor.bbox[2] < agency.bbox[0]
        and all(r.bbox[3] < end.bbox[1] for r in companions)
        and re.fullmatch(rf"主管会计工作负责人[:：]{_SIGNATURE_NAME}", _compact(supervisor.quote))
        and re.fullmatch(rf"会计机构负责人[:：]{_SIGNATURE_NAME}", _compact(agency.quote))
    ):
        return ()
    # Use the paired parent statement's complete sign-off, not arbitrary names
    # found elsewhere in the document or reconstructed from the damaged line.
    expected = "公" + "".join(_compact(r.quote) for r in companions)
    for pn, lines in parent_pages.items():
        for peer in lines:
            if pn == end.page_no and peer.bbox[1] <= end.bbox[3]:
                continue
            if _border(peer):
                return ()
            if not _compact(peer.quote).startswith("公司负责人"):
                continue
            peer_row = sorted(
                (r for r in lines if abs(r.bbox[1] - peer.bbox[1]) <= 2),
                key=lambda r: r.bbox[0],
            )
            if (
                "".join(_compact(r.quote) for r in peer_row) == expected
                and len(peer_row) == 3
                and all(
                    abs(original.bbox[0] - confirming.bbox[0]) <= 12
                    for original, confirming in zip(companions, peer_row, strict=True)
                )
            ):
                return (*companions, *peer_row)
    return ()


# The two amounts describe the acquiree before consolidation, not group profit.
# Empty printed amount positions are allowed here only to recognize the note;
# they are never converted to financial evidence or zero.
_NOTE_AMOUNT = r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,4})?"
_COMMON_CONTROL_NOTE = re.compile(
    rf"本期发生同一控制下企业合并的[,，]被合并方在合并前实现的净利润为[:：]"
    rf"(?:{_NOTE_AMOUNT})?元[,，]上期被合并方实现的净利润为[:：](?:{_NOTE_AMOUNT})?元[。.]"
)


def _common_control_note(
    grid: Grid, end: OriginalPdfRegion, outside: Sequence[OriginalPdfRegion]
) -> tuple[OriginalPdfRegion, ...]:
    """Recognize one complete, adjacent disclosure after a closed income grid."""
    if not (
        _border(end) == "母公司利润表"
        and 0 <= end.page_no - grid.page <= 1
        and _CLOSINGS["income_statement"].fullmatch(_metric_label(grid.rows[-1].texts[0]))
    ):
        return ()
    after = [
        r
        for r in outside
        if r.bbox[1] >= grid.bbox[3]
        and r.bbox[3] <= (end.bbox[1] if end.page_no == grid.page else float("inf"))
    ]
    # The note must start immediately below the terminal row, not after a
    # signature, amount line, or another substantive paragraph.
    if not after or after[0].bbox[1] - grid.bbox[3] > 24:
        return ()
    parts: list[OriginalPdfRegion] = []
    for line in after[:3]:
        left, top, right, bottom = line.bbox
        if not grid.bbox[0] - 2 <= left < right <= grid.bbox[2] + 2:
            break
        if parts:
            previous_top, previous_bottom = parts[-1].bbox[1::2]
            line_height = min(bottom - top, previous_bottom - previous_top)
            if not -3 <= top - previous_bottom <= max(8, min(14, line_height)):
                break
        parts.append(line)
        text = "".join(_compact(part.quote) for part in parts)
        if _COMMON_CONTROL_NOTE.fullmatch(text):
            # Other original text at the same vertical position may not be
            # swallowed in the recognized block (e.g. an adjacent amount).
            if any(
                peer not in parts
                and peer.bbox[1] < bottom
                and peer.bbox[3] > parts[0].bbox[1]
                and not (
                    peer.bbox[1] >= bottom - 2
                    and peer.bbox[3] > bottom
                    and _SIGNATURE.fullmatch(_compact(peer.quote))
                )
                for peer in outside
            ):
                return ()
            return tuple(parts)
    return ()


def _running_header_image(
    page: pymupdf.Page, image: dict, lines: Sequence[OriginalPdfRegion]
) -> tuple[bytes, tuple[float, ...]] | None:
    x0, y0, x1, y1 = image["bbox"]
    if (
        y1 <= page.rect.height * 0.07
        and 0 < x1 - x0 <= page.rect.width * 0.25
        and 0 < y1 - y0 <= page.rect.height * 0.04
        and any(_running_title(r, page.rect.height) for r in lines)
    ):
        return image["digest"], tuple(round(v, 1) for v in image["bbox"])
    return None


def _separator_title(
    lines: Sequence[OriginalPdfRegion], rule: pymupdf.Rect, page_height: float
) -> tuple[OriginalPdfRegion, ...]:
    candidates = [r for r in lines if r.bbox[3] <= rule.y0 and r.bbox[3] >= rule.y0 - 12]
    if len(candidates) == 1:
        (region,) = candidates
        if _running_title(region, page_height) or _PAREN_ANNUAL_TITLE.fullmatch(
            _compact(region.quote)
        ):
            return (region,)
        if _ANNUAL_HEADER_LABEL.fullmatch(_compact(region.quote)):
            names = [
                other
                for other in lines
                if _HEADER_COMPANY_NAME.fullmatch(_compact(other.quote))
                and 0 <= region.bbox[1] - other.bbox[3] <= 6
                and abs(region.bbox[2] - other.bbox[2]) <= 3
            ]
            if len(names) == 1:
                return names[0], region
    if len(candidates) == 2:
        company, title = sorted(candidates, key=lambda r: r.bbox[0])
        if (
            _HEADER_COMPANY_NAME.fullmatch(_compact(company.quote))
            and _ANNUAL_HEADER_LABEL.fullmatch(_compact(title.quote))
            and company.bbox[2] < title.bbox[0]
            and abs(company.bbox[3] - title.bbox[3]) <= 3
        ):
            return company, title
    return ()


def _separated_annual_title(
    page: pymupdf.Page,
    lines: Sequence[OriginalPdfRegion],
    before: float,
) -> SeparatedTitleWitness | None:
    """Locate an annual-report title above a separator outside the content."""
    width, height = page.rect.width, page.rect.height
    separators = []
    for drawing in page.get_drawings():
        rule = drawing["rect"]
        items = drawing["items"]
        if len(items) != 1 or items[0][0] not in {"l", "re"}:
            continue
        filled_strip = items[0][0] == "re" and drawing["type"] == "f"
        ceiling = min(height * 0.086, before) if filled_strip else min(height * 0.085, before - 8)
        if (
            rule.width >= width * 0.6
            and rule.height <= 2
            and (drawing.get("width") or 0) <= 2
            and 0 < rule.y1 < ceiling
        ):
            separators.append(rule)
    if len(separators) != 1:
        return None
    (rule,) = separators
    title = _separator_title(lines, rule, height)
    if not title:
        return None
    return SeparatedTitleWitness(tuple(rule), title, (width, height))


def _separated_image_headers(
    page: pymupdf.Page,
    images: Sequence[dict],
    header: SeparatedTitleWitness | None,
) -> dict[tuple, ImageHeaderWitness]:
    """Prove small images above a native header separator and the next content."""
    if header is None:
        return {}
    rule = pymupdf.Rect(header.separator)
    width, height = header.page_size
    result = {}
    for item in images:
        box = pymupdf.Rect(item["bbox"])
        image_gap = rule.y0 - box.y1
        vertically_aligned = any(
            min(box.y1, title.bbox[3]) - max(box.y0, title.bbox[1]) > 1 for title in header.title
        )
        if (
            not page.rect.contains(box)
            or not 0 < box.width <= width * 0.25
            or not 0 < box.height <= height * 0.04
            or box.y1 > rule.y0
            or image_gap > (16 if vertically_aligned else 12)
            or box.x0 < rule.x0 - 3
            or box.x1 > rule.x1 + 3
            or any((box & pymupdf.Rect(r.bbox)).width > 1 for r in header.title)
        ):
            continue
        rendered = page.get_pixmap(clip=box, alpha=False)
        witness = ImageHeaderWitness(
            page.number + 1,
            (box.x0, box.y0, box.x1, box.y1),
            item["digest"].hex(),
            sha256(rendered.samples).hexdigest(),
            header.separator,
            header.title,
            header.page_size,
        )
        result[witness.match_key()] = witness
    return result


def _preamble(region: OriginalPdfRegion) -> bool:
    text = _compact(region.quote)
    return bool(
        _DATE.fullmatch(text)
        or _CALENDAR.fullmatch(text)
        or chinese_amount_declaration(region.quote) is not None
        or text.startswith(("编制单位:", "编制单位："))
    )


def _period_entries(page: pymupdf.Page) -> tuple[OriginalPdfRegion, ...]:
    """Recover complete period entries when a native block joins several glossary rows."""
    entries = []
    unresolved = []
    for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks"):
        if kind != 0:
            continue
        text = _compact(quote)
        if not _REPORT_PERIOD_START.match(text) and not _REPORT_PERIOD_BLOCK.search(
            "\n".join(map(_compact, quote.splitlines()))
        ):
            continue
        region = OriginalPdfRegion(page.number + 1, (x0, y0, x1, y1), quote.strip(), "period")
        if _REPORT_PERIOD.fullmatch(text) or _REPORT_YEAR_LABEL.fullmatch(text):
            entries.append(region)
        else:
            unresolved.append(region)
    if not unresolved:
        return tuple(entries)

    # Keep the original rejection for blocks that start with a declaration.
    # A mention later in a block enters validation only after row corroboration.
    required = [r for r in unresolved if _REPORT_PERIOD_START.match(_compact(r.quote))]
    first_y = min(region.bbox[1] for region in unresolved)
    glossary_edges = [
        r.bbox[3] for r in _lines(page) if _compact(r.quote) == "释义" and r.bbox[3] <= first_y
    ]
    if not glossary_edges:
        return (*entries, *required)
    grid = _grid(page, max(glossary_edges), page.rect.height)
    if not isinstance(grid, Grid) or len(grid.rows[0].texts) != 3:
        return (*entries, *required)
    rows = _ruled_period_rows(page, grid)
    if not rows:
        return (*entries, *required)

    # A block can include introductory text above the grid. Its contents
    # from the corroborated row onward must stay in the verified grid.
    corroborated = {
        region
        for region in unresolved
        if (
            region.bbox[3] <= grid.bbox[3]
            and any(
                pymupdf.Rect(region.bbox).contains(pymupdf.Rect(row.bbox))
                and _compact(row.quote) in _compact(region.quote)
                for row in rows
            )
        )
    }
    return (
        *entries,
        *(region for region in required if region not in corroborated),
        *(rows if corroborated else ()),
    )


def _ruled_period_rows(page: pymupdf.Page, grid: Grid) -> tuple[OriginalPdfRegion, ...]:
    rows = []
    for row in grid.rows:
        label, verb, definition = row.texts
        if _REPORT_PERIOD_START.match(label):
            return ()  # A declaration crammed into one cell has no three-cell proof.
        if not re.fullmatch(_REPORT_PERIOD_LABEL, label):
            continue
        left, middle, right = row.boxes
        if left is None or middle is None or right is None or verb != "指" or not definition:
            return ()
        boxes = (left, middle, right)
        quotes = tuple(page.get_textbox(pymupdf.Rect(box)).strip() for box in boxes)
        if tuple(map(_compact, quotes)) != row.texts:
            return ()
        rectangle = pymupdf.Rect()
        for tokens in row.tokens:
            for _, bbox in tokens:
                rectangle |= pymupdf.Rect(bbox)
        bbox = (rectangle.x0, rectangle.y0, rectangle.x1, rectangle.y1)
        rows.append(OriginalPdfRegion(row.page, bbox, "\n".join(quotes), "period"))
    return tuple(rows)


def _explicit_report_period(
    doc: pymupdf.Document,
    presentation: ASharePresentation | None,
) -> tuple[int, OriginalPdfRegion | None] | ScanFailure | None:
    """Accept whole glossary entries only; a partial or contradictory range is not a year."""
    witnesses: dict[int, OriginalPdfRegion] = {}
    year_labels: set[int] = set()
    if presentation and presentation.report_period:
        declared_year, witness = presentation.report_period
        witnesses[int(declared_year)] = witness
    for index in range(min(10, len(doc))):
        for region in _period_entries(doc[index]):
            text = _compact(region.quote)
            year_only = _REPORT_YEAR_LABEL.fullmatch(text)
            if year_only:
                # A label such as `报告期指2025年度` cannot prove Jan–Dec, but
                # does not invalidate an existing explicit statement caption.
                year_labels.add(int(year_only[1]))
                continue
            match = _REPORT_PERIOD.fullmatch(text)
            if match is None:
                return ScanFailure(
                    "unproven_report_period_declaration",
                    region.page_no,
                    region.bbox,
                    region.quote,
                )
            witnesses[int(match["year"])] = region
    declared = set(witnesses) | year_labels
    if len(declared) > 1:
        return ScanFailure("conflicting_report_period_declarations")
    if not declared:
        return None
    (year,) = declared
    return year, witnesses.get(year)


def _glossary_currency(
    doc: pymupdf.Document, before: OriginalPdfRegion
) -> OriginalPdfRegion | None:
    """Read a whole glossary entry that defines the currency of 元 and 万元."""
    witness = None
    for page_no in range(1, min(11, before.page_no)):
        page = doc[page_no - 1]
        headings = [r for r in _lines(page) if _compact(r.quote) == "释义"]
        if len(headings) != 1:
            continue
        for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks"):
            if (
                kind == 0
                and y0 >= headings[0].bbox[3]
                and (entry := _UNIT_GLOSSARY.fullmatch(_compact(quote)))
            ):
                if entry["definition"] not in _CNY_UNIT_DEFINITIONS:
                    return None
                if witness is None:
                    witness = OriginalPdfRegion(
                        page_no, (x0, y0, x1, y1), quote.strip(), "currency"
                    )
    return witness or _ruled_glossary_currency(doc, before.page_no)


def _glossary_columns(row: GridRow) -> tuple[float, ...]:
    return tuple(edge for box in row.boxes if box for edge in (box[0], box[2]))


def _ruled_glossary_currency(doc: pymupdf.Document, before: int) -> OriginalPdfRegion | None:
    """Bind a printed currency declaration to a three-column report glossary."""
    limit = min(10, before - 1)
    anchors = []
    for index in range(limit):
        page = doc[index]
        native_text = page.get_text()
        if "释义项" in native_text and "释义内容" in native_text:
            grid = _grid(page, 0, page.rect.height)
            if isinstance(grid, Grid) and grid.rows[0].texts == _GLOSSARY_HEADER:
                anchors.append(grid)
    if len(anchors) != 1:
        return None
    (anchor,) = anchors
    columns = _glossary_columns(anchor.rows[0])
    grids = [anchor]
    for index in range(anchor.page, min(anchor.page + 3, limit)):
        previous = grids[-1]
        if previous.bbox[3] < doc[index - 1].rect.height * 0.78:
            break
        page = doc[index]
        grid = _grid(page, 0, page.rect.height)
        if not isinstance(grid, Grid) or grid.bbox[1] > page.rect.height * 0.25:
            break
        edges = _glossary_columns(grid.rows[0])
        if len(edges) != len(columns) or any(
            abs(a - b) > 3 for a, b in zip(edges, columns, strict=True)
        ):
            break
        grids.append(grid)

    declarations = [
        row for grid in grids for row in grid.rows if _CURRENCY_UNITS.fullmatch(row.texts[0])
    ]
    if len(declarations) != 1:
        return None
    (row,) = declarations
    if len(row.texts) != 3 or row.texts[1] != "指" or not _CURRENCY_DEFAULT.fullmatch(row.texts[2]):
        return None
    page = doc[row.page - 1]
    boxes = tuple(box for box in row.boxes if box)
    quotes = tuple(page.get_textbox(pymupdf.Rect(box)).strip() for box in boxes)
    if tuple(map(_compact, quotes)) != row.texts:
        return None
    bounds = pymupdf.Rect()
    for parts in row.tokens:
        for _, bbox in parts:
            bounds |= pymupdf.Rect(bbox)
    return OriginalPdfRegion(
        row.page, (bounds.x0, bounds.y0, bounds.x1, bounds.y1), "\n".join(quotes), "currency"
    )


def _early_annual_title(
    doc: pymupdf.Document, before: OriginalPdfRegion
) -> tuple[int, OriginalPdfRegion] | None:
    titles: dict[int, OriginalPdfRegion] = {}
    for index in range(min(2, before.page_no)):
        page = doc[index]
        images = [pymupdf.Rect(image["bbox"]) for image in page.get_image_info()]
        for region in _lines(page):
            _, top, _, bottom = region.bbox
            if (
                (top + bottom) / 2 <= page.rect.height * 0.085
                or (index + 1 == before.page_no and bottom >= before.bbox[1])
                or not (match := _ANNUAL_HEADER_LABEL.fullmatch(_compact(region.quote)))
                or any(box.intersects(pymupdf.Rect(region.bbox)) for box in images)
            ):
                continue
            titles.setdefault(int(match[1]), region)
    if len(titles) != 1:
        return None
    return next(iter(titles.items()))


def _annual_title_and_calendar(
    doc: pymupdf.Document, before: OriginalPdfRegion, after: OriginalPdfRegion
) -> tuple[int, OriginalPdfRegion, OriginalPdfRegion] | None:
    """Pair a native report title with its consolidated accounting-period policy."""
    report_title = _early_annual_title(doc, before)
    if report_title is None:
        return None
    year, title = report_title
    calendar = None
    for index in range(after.page_no - 1, len(doc)):
        page = doc[index]
        declarations = [
            OriginalPdfRegion(index + 1, (x0, y0, x1, y1), quote.strip(), "calendar")
            for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks")
            if kind == 0
            and (index + 1 > after.page_no or y0 >= after.bbox[3])
            and _ACCOUNTING_GROUP_YEAR.match(_compact(quote))
        ]
        if not declarations:
            continue
        lines = _lines(page)
        policies_y = [r.bbox[3] for r in lines if _ACCOUNTING_POLICIES.fullmatch(_compact(r.quote))]
        if not policies_y:
            continue
        for declaration in declarations:
            headings = [
                _compact(r.quote)
                for r in lines
                if min(policies_y) <= r.bbox[1] < declaration.bbox[1]
                and (
                    _ACCOUNTING_SUBSECTION.fullmatch(_compact(r.quote))
                    or _ACCOUNTING_PERIOD.fullmatch(_compact(r.quote))
                )
            ]
            if not headings or not _ACCOUNTING_PERIOD.fullmatch(headings[-1]):
                continue
            text = _compact(declaration.quote)
            dates = _ACCOUNTING_YEAR_DATES.fullmatch(text) or CN_ACCOUNTING_YEAR.fullmatch(text)
            if dates is None or tuple(map(int, dates.groups())) != (1, 1, 12, 31):
                return None
            if calendar is None:
                calendar = declaration
    return (year, calendar, title) if calendar is not None else None


def _years(
    kind: str,
    headers: tuple[str, str],
    preamble: Sequence[OriginalPdfRegion],
    report_period: tuple[int, OriginalPdfRegion | None] | None,
) -> tuple[tuple[int, int], OriginalPdfRegion] | None:
    pattern = _DATE if kind == "balance_sheet" else _ANNUAL
    cap_pattern = _DATE if kind == "balance_sheet" else _CALENDAR
    witnesses = [
        (r, int(m[1])) for r in preamble if (m := cap_pattern.fullmatch(_compact(r.quote)))
    ]
    if len(witnesses) > 1:
        return None
    if kind == "balance_sheet" and headers == ("期末余额", "期初余额"):
        if not witnesses:
            return None
        witness, year = witnesses[0]
    else:
        current, prior = (pattern.fullmatch(label) for label in headers)
        if current is None or prior is None or int(current[1]) - int(prior[1]) != 1:
            return None
        year = int(current[1])
        if witnesses:
            witness, declared = witnesses[0]
            if declared != year:
                return None
        elif (
            report_period is not None and report_period[0] == year and report_period[1] is not None
        ):
            witness = report_period[1]
        else:
            return None
    if report_period is not None and report_period[0] != year:
        return None
    return (year, year - 1), witness


def _reading(row: GridRow, column: int, scale: int) -> AmountWitness | None:
    (tokens, display) = row.tokens[column], row.texts[column]
    if len(tokens) != 1 or not _MONEY.fullmatch(display):
        return None
    raw, bbox = tokens[0]
    if (value := parse_number(raw)) is None:
        return None
    return AmountWitness(row.page, bbox, raw, value * scale)


def _label_fragment(row: GridRow) -> OriginalPdfRegion:
    boxes = [box for _, box in row.tokens[0]]
    bbox = (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )
    return OriginalPdfRegion(row.page, bbox, row.label_quote.strip(), "line")


def _continued_equity_row(
    row: GridRow, following: Grid, header: GridRow, scale: int
) -> AuditRow | None:
    if following.page != row.page + 1 or len(following.rows) < 3:
        return None
    repeated_header, tail, closing = following.rows[:3]
    label = split_equity_total_label(row.texts[0], tail.texts[0], closing.texts[0])
    left, right = row.boxes[0], tail.boxes[0]
    cells = (_reading(row, -2, scale), _reading(row, -1, scale))
    if (
        label is None
        or repeated_header.texts != header.texts
        or any(tail.texts[1:])
        or left is None
        or right is None
        or abs(left[0] - right[0]) > 3
        or None in cells
        or any(_reading(closing, column, scale) is None for column in (-2, -1))
    ):
        return None
    return AuditRow(row.page, label, cells, (_label_fragment(row), _label_fragment(tail)))


def _split_balance_closing(previous: Grid, following: Grid, boundary_page: int) -> str | None:
    """Prove a terminal balance-sheet label whose ruled tail occupies its own page."""
    if following.page != previous.page + 1 or following.page != boundary_page:
        return None
    if len(following.rows) != 1:
        return None
    first, tail = previous.rows[-1], following.rows[0]
    combined = first.texts[0] + tail.texts[0]
    closing = _CLOSINGS["balance_sheet"]
    if (
        not first.texts[0].startswith(("负债和", "负债及"))
        or closing.fullmatch(_metric_label(first.texts[0]))
        or not closing.fullmatch(_metric_label(combined))
        or not tail.texts[0]
        or any(tail.texts[1:])
        or len(first.boxes) != len(tail.boxes)
        or any(
            not left or not right or abs(left[0] - right[0]) > 3 or abs(left[2] - right[2]) > 3
            for left, right in zip(first.boxes, tail.boxes, strict=True)
        )
        or any(_reading(first, column, 1) is None for column in (-2, -1))
    ):
        return None
    return combined


def scan_statement(data: bytes, *, digest: str, kind: str) -> CoveredStatement | ScanFailure:
    """Prove the bounded ruled-grid slice from original bytes, not indexed rows."""
    try:
        require_source_digest(data, digest)
    except OriginalSourceDigestError:
        return ScanFailure("source_digest_mismatch")
    if kind not in _TITLES or not data.startswith(b"%PDF-"):
        return ScanFailure("unsupported_source_or_statement")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return _scan(doc, data, digest, kind)
    except (RuntimeError, ValueError, TypeError):
        return ScanFailure("incomplete_native_read")


def _scan(
    doc: pymupdf.Document, data: bytes, digest: str, kind: str
) -> CoveredStatement | ScanFailure:
    if len(doc) > _MAX_PDF_PAGES:
        return ScanFailure("report_page_budget_exceeded")
    boundaries = [r for index in range(len(doc)) for r in _lines(doc[index]) if _border(r)]
    opening = [i for i, r in enumerate(boundaries) if _border(r) == _TITLES[kind]]
    if len(opening) != 1 or opening[0] + 1 >= len(boundaries):
        return ScanFailure("missing_or_ambiguous_boundary")
    head, end = boundaries[opening[0] : opening[0] + 2]
    if end.page_no - head.page_no >= _MAX_STATEMENT_PAGES:
        return ScanFailure("statement_page_budget_exceeded", head.page_no)
    page_lines = {
        pn: _lines(doc[pn - 1])
        for pn in range(max(1, head.page_no - 2), min(len(doc), end.page_no + 2) + 1)
    }
    footers = {
        pn: marker
        for pn, lines in page_lines.items()
        if (marker := _footer(doc[pn - 1], lines)) is not None
    }
    heading_page = doc[head.page_no - 1]
    heading_lines = page_lines[head.page_no]
    title_anchor = _parenthesized_running_title(
        heading_lines, heading_page.rect.height, head.bbox[1]
    )
    heading_images = heading_page.get_image_info(hashes=True)
    header_images = {
        key
        for image in heading_images
        if (key := _running_header_image(heading_page, image, heading_lines)) is not None
        and image["bbox"][3] < head.bbox[1]
    }
    separated_anchor = None
    if heading_images or any(
        r.bbox[3] <= heading_page.rect.height * 0.085
        and _ANNUAL_HEADER_LABEL.fullmatch(_compact(r.quote))
        for r in heading_lines
    ):
        separated_anchor = _separated_annual_title(heading_page, heading_lines, head.bbox[1])
    separated_anchors = _separated_image_headers(heading_page, heading_images, separated_anchor)
    split_title_key = (
        separated_anchor.match_key()
        if separated_anchor is not None and len(separated_anchor.title) == 2
        else None
    )
    grids: list[Grid] = []
    preamble = []
    footer_witnesses: list[tuple[OriginalPdfRegion, ...]] = []
    running_title_witnesses = []
    image_header_witnesses: list[ImageHeaderWitness] = []
    separated_title_witnesses: list[SeparatedTitleWitness] = []
    common_control_note: tuple[OriginalPdfRegion, ...] = ()
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...] = ()
    for pn in range(head.page_no, end.page_no + 1):
        page = doc[pn - 1]
        lines = page_lines[pn]
        if page.rotation or not lines:
            return ScanFailure("missing_or_rotated_page", pn)
        low = head.bbox[3] if pn == head.page_no else 0
        high = end.bbox[1] if pn == end.page_no else page.rect.height
        grid = _grid(page, low, high)
        if isinstance(grid, ScanFailure):
            return grid
        repeated_title = None
        if (
            title_anchor is not None
            and pn > head.page_no
            and abs(page.rect.width - heading_page.rect.width) <= 2
            and abs(page.rect.height - heading_page.rect.height) <= 2
        ):
            title = _parenthesized_running_title(
                lines, page.rect.height, grid.bbox[1] if grid else high
            )
            if (
                title is not None
                and _compact(title.quote) == _compact(title_anchor.quote)
                and all(
                    abs(left - right) <= 3
                    for left, right in zip(title.bbox, title_anchor.bbox, strict=True)
                )
            ):
                repeated_title = title
        page_images = heading_images if pn == head.page_no else page.get_image_info(hashes=True)
        separated_titles: set[OriginalPdfRegion] = set()
        separated_headers = {}
        if (
            pn > head.page_no
            and (grid is not None or pn == end.page_no)
            and (split_title_key is not None or (separated_anchors and page_images))
        ):
            header = _separated_annual_title(page, lines, grid.bbox[1] if grid else high)
            if (
                header is not None
                and separated_anchor is not None
                and split_title_key is not None
                and header.match_key() == split_title_key
            ):
                separated_titles.update(header.title)
                if not separated_title_witnesses:
                    separated_title_witnesses.append(separated_anchor)
                separated_title_witnesses.append(header)
            for key, witness in _separated_image_headers(page, page_images, header).items():
                if key in separated_anchors:
                    separated_headers[witness.bbox, witness.image_digest] = (
                        separated_anchors[key],
                        witness,
                    )
        for image in page_images:
            _, y0, _, y1 = image["bbox"]
            if y0 >= high or y1 <= low:
                continue
            if image_proof := separated_headers.get((tuple(image["bbox"]), image["digest"].hex())):
                separated_titles.update(image_proof[1].title)
                image_header_witnesses.extend(
                    w for w in image_proof if w not in image_header_witnesses
                )
                continue
            if (
                grid is not None
                and y1 + 8 < grid.bbox[1]
                and _running_header_image(page, image, lines) in header_images
            ):
                continue
            return ScanFailure("image_intersects_statement", pn, tuple(image["bbox"]))
        outside = [
            r
            for r in lines
            # Adjacent native lines can have slightly overlapping font bounds.
            if low <= r.bbox[1] + 2
            and low <= (r.bbox[1] + r.bbox[3]) / 2
            and r.bbox[1] < high
            and (
                grid is None
                or not (
                    grid.bbox[1] <= r.bbox[1] <= grid.bbox[3]
                    or grid.bbox[1] <= (r.bbox[1] + r.bbox[3]) / 2 < grid.bbox[3]
                )
            )
        ]
        if kind == "income_statement" and grid is not None and not common_control_note:
            common_control_note = _common_control_note(grid, end, outside)
        last_grid = grid or (grids[-1] if grids else None)
        signature_after_close = bool(
            last_grid and _CLOSINGS[kind].fullmatch(_metric_label(last_grid.rows[-1].texts[0]))
        ) or bool(
            kind == "balance_sheet"
            and grid
            and grids
            and _split_balance_closing(grids[-1], grid, end.page_no)
        )
        for r in outside:
            if r in (
                *common_control_note,
                *clipped_signature_witnesses,
            ) or _running_title(r, page.rect.height):
                continue
            if r in separated_titles:
                continue
            if r == repeated_title:
                running_title_witnesses.append(r)
                continue
            if (
                pn in footers
                and r == footers[pn].line
                and (grid is None or r.bbox[1] >= grid.bbox[3])
            ):
                footer_proof = _footer_sequence(footers, pn)
                if footer_proof:
                    footer_witnesses.append(footer_proof)
                    continue
            if (
                signature_after_close
                and (grid is None or r.bbox[1] >= grid.bbox[3] - 1)
                and _SIGNATURE.fullmatch(_compact(r.quote))
            ):
                continue
            if kind == "income_statement" and grid is not None and signature_after_close:
                signature_proof = _clipped_signature(
                    r,
                    grid,
                    end,
                    outside,
                    {
                        page_no: page_lines[page_no]
                        for page_no in range(end.page_no, min(len(doc), end.page_no + 1) + 1)
                    },
                )
                if signature_proof:
                    clipped_signature_witnesses = signature_proof
                    continue
            if not grids and (grid is None or r.bbox[1] < grid.bbox[1]) and _preamble(r):
                preamble.append(r)
            else:
                return ScanFailure("uncovered_native_text_between_boundaries", pn, r.bbox, r.quote)
        if grid is None:
            # A heading at the end of a page may precede the first grid by exactly one page.
            if pn == head.page_no and pn < end.page_no and head.bbox[1] >= page.rect.height * 0.75:
                continue
            if pn == end.page_no and grids and grids[-1].page == pn - 1:
                continue
            return ScanFailure("missing_ruled_grid", pn)
        if grids:
            previous = grids[-1]
            if (
                pn != previous.page + 1
                or grid.bbox[1] > page.rect.height * 0.25
                or previous.bbox[3] < doc[previous.page - 1].rect.height * 0.78
            ):
                return ScanFailure("unproven_page_continuation", pn)
        elif pn == head.page_no:
            if grid.bbox[1] > head.bbox[3] + 130:
                return ScanFailure("grid_not_near_statement_heading", pn)
        elif grid.bbox[1] > page.rect.height * 0.25:
            return ScanFailure("detached_heading_has_no_early_grid", pn)
        grids.append(grid)
    if not grids:
        return ScanFailure("missing_ruled_grid")
    return _seal_statement(
        doc,
        data,
        digest,
        kind,
        head,
        end,
        grids,
        preamble,
        tuple(footer_witnesses),
        common_control_note,
        clipped_signature_witnesses,
        (title_anchor, *running_title_witnesses)
        if title_anchor is not None and running_title_witnesses
        else (),
        tuple(image_header_witnesses),
        tuple(separated_title_witnesses),
    )


def _seal_statement(
    doc: pymupdf.Document,
    data: bytes,
    digest: str,
    kind: str,
    head: OriginalPdfRegion,
    end: OriginalPdfRegion,
    grids: Sequence[Grid],
    preamble: Sequence[OriginalPdfRegion],
    footer_witnesses: tuple[tuple[OriginalPdfRegion, ...], ...],
    common_control_note: tuple[OriginalPdfRegion, ...],
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...],
    running_title_witnesses: tuple[OriginalPdfRegion, ...],
    image_header_witnesses: tuple[ImageHeaderWitness, ...],
    separated_title_witnesses: tuple[SeparatedTitleWitness, ...],
) -> CoveredStatement | ScanFailure:
    first = grids[0].rows[0]
    if (
        first.texts[0] != "项目"
        or (len(first.texts) == 4 and not _NOTE_HEADER.fullmatch(first.texts[1]))
        or any(box is None for box in first.boxes)
    ):
        return ScanFailure("missing_or_unsupported_header", first.page)
    first_data = next(
        (row for grid in grids for row in grid.rows if row.texts[0] and row.texts[0] != "项目"),
        None,
    )
    openings = {
        "balance_sheet": {"流动资产", "流动资产:", "流动资产：", "货币资金"},
        "cash_flow": {
            "经营活动产生的现金流量",
            "经营活动产生的现金流量:",
            "经营活动产生的现金流量：",
            "销售商品、提供劳务收到的现金",
        },
        "income_statement": {"营业总收入", "营业收入"},
    }
    if first_data is None or _metric_label(first_data.texts[0]) not in openings[kind]:
        return ScanFailure("statement_opening_not_verified", first.page)
    headers = (first.texts[-2], first.texts[-1])
    presentation = read_pdf_a_share_presentation(data, source_sha256=digest)
    report_period = _explicit_report_period(doc, presentation)
    if isinstance(report_period, ScanFailure):
        return report_period
    years = _years(kind, headers, preamble, report_period)
    report_title_witness = None
    if (
        years is None
        and kind != "balance_sheet"
        and all(_ANNUAL.fullmatch(label) for label in headers)
        and (report_period is None or report_period[1] is None)
    ):
        binding = _annual_title_and_calendar(doc, head, end)
        if binding is not None and (report_period is None or binding[0] == report_period[0]):
            year, calendar, report_title_witness = binding
            years = _years(kind, headers, preamble, (year, calendar))
    if years is None:
        return ScanFailure("unproven_calendar_columns", first.page)
    resolved_years, period_witness = years
    declarations = [
        (r, d) for r in preamble if (d := chinese_amount_declaration(r.quote)) is not None
    ]
    scales = set().union(*(d[1] for _, d in declarations))
    currencies = set().union(*(d[0] for _, d in declarations))
    if len(scales) != 1 or currencies - {"CNY"}:
        return ScanFailure("missing_or_conflicting_unit", first.page)
    scale = scales.pop()
    currency = next((r for r, d in declarations if d[0] == {"CNY"}), None)
    if currency is None and presentation:
        currency = presentation.currency
        if currency is None and scale in (1, 10_000):
            currency = _glossary_currency(doc, head)
    if currency is None:
        return ScanFailure("missing_cny_witness", first.page)
    rows = []
    joined_tail_page = None
    split_closing = (
        _split_balance_closing(grids[-2], grids[-1], end.page_no)
        if kind == "balance_sheet" and len(grids) >= 2
        else None
    )
    for grid_index, grid in enumerate(grids):
        for i, row in enumerate(grid.rows):
            if len(row.texts) != len(first.texts):
                return ScanFailure("column_count_change", row.page)
            # Ruled amount cells may be merged on a section-label row; wherever
            # an amount column exists, its physical edges must match the start grid.
            for later, start in zip(row.boxes[-2:], first.boxes[-2:], strict=True):
                if (
                    later
                    and start
                    and (abs(later[0] - start[0]) > 3 or abs(later[2] - start[2]) > 3)
                ):
                    return ScanFailure("amount_column_geometry_changed", row.page)
            if row.texts[0] == "项目":
                if i != 0 or row.texts != first.texts:
                    return ScanFailure("period_header_changed", row.page)
                continue
            if not row.texts[0] and any(row.texts[-2:]):
                return ScanFailure("amount_row_without_printed_label", row.page)
            if i == 1 and row.page == joined_tail_page:
                continue
            if split_closing:
                if grid_index == len(grids) - 1:
                    continue  # The sole tail was bound to the preceding amount row.
                if grid_index == len(grids) - 2 and i == len(grid.rows) - 1:
                    rows.append(
                        AuditRow(
                            row.page,
                            split_closing,
                            (_reading(row, -2, scale), _reading(row, -1, scale)),
                            (_label_fragment(row), _label_fragment(grids[-1].rows[0])),
                        )
                    )
                    continue
            if (
                kind == "balance_sheet"
                and i == len(grid.rows) - 1
                and is_split_equity_total_start(row.texts[0])
            ):
                continuation = (
                    _continued_equity_row(row, grids[grid_index + 1], first, scale)
                    if grid_index + 1 < len(grids)
                    else None
                )
                if continuation is None:
                    return ScanFailure("unproven_split_equity_total", row.page)
                rows.append(continuation)
                joined_tail_page = row.page + 1
                continue
            if row.texts[0]:
                rows.append(
                    AuditRow(
                        row.page,
                        row.texts[0],
                        (_reading(row, -2, scale), _reading(row, -1, scale)),
                        (_label_fragment(row),),
                    )
                )
    if len(rows) > _MAX_ROWS:
        return ScanFailure("statement_row_budget_exceeded")
    closings = [
        i for i, row in enumerate(rows) if _CLOSINGS[kind].fullmatch(_metric_label(row.label))
    ]
    if closings != [len(rows) - 1] or not rows:
        return ScanFailure("missing_repeated_or_nonterminal_closing", grids[-1].page)
    return CoveredStatement(
        digest,
        kind,
        head,
        end,
        rows[-1].page,
        headers,
        resolved_years,
        scale,
        period_witness,
        currency,
        tuple(g.page for g in grids),
        footer_witnesses,
        common_control_note,
        clipped_signature_witnesses,
        tuple(rows),
        running_title_witnesses,
        image_header_witnesses,
        separated_title_witnesses,
        report_title_witness,
    )
