"""从摘要核对的 PDF 回读原页与字形行；仅扩展已检索来源的页，不新增检索。"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

import pymupdf

from app.ingest.normalize import (
    CN_ACCOUNTING_YEAR,
    CN_ANNUAL_REPORT_PERIOD,
    FOREIGN_SUBSIDIARY_PRESENTATION,
    detect_report_currencies,
    detect_unit_scale,
    normalize_text,
)
from app.ingest.pdf_context import (
    CurrencyNote,
    paired_pdf_currencies,
    pdf_currency_notes,
    pdf_unit_glossary,
    wrapped_pdf_presentations,
)
from app.ingest.pdf_income_currency import IncomeCurrency, Witness
from app.rag.original_source import require_source_digest

_DOLLAR = r"(?:U\.?S\.?\s+dollars?|United States dollars?|USD)"
_PRESENTATION = re.compile(
    r"\b(?:our reporting currency(?:\s+is\s+|,\s*)|"
    r"(?:the )?consolidated financial statements are presented in\s+)"
    rf"(?:the\s+)?(?P<currency>{_DOLLAR}|[A-Za-z]+(?:[ -]+[A-Za-z]+){{0,3}})(?=$|[.,;\s])",
    re.I,
)
_FX_TO_USD = re.compile(
    r"\b(?:assets and liabilities of our businesses whose functional currencies are not "
    rf"denominated in the (?:{_DOLLAR}) are translated into (?P<currency>{_DOLLAR}) "
    r"using currency exchange rates at the balance sheet date\. "
    r"Revenues and expenses are translated at average currency exchange rates during the period\.)",
    re.I,
)
_USD = re.compile(_DOLLAR, re.I)
_NUMERIC_WORD = re.compile(r"[$()−+\-]*\d[\d,.]*[)%]*")
_CNY_REPORT_SCALE = re.compile(
    r"人民币\s*[，,]\s*除有特别说明外\s*[，,]\s*均以人民币(?P<unit>元|千元|万元|亿元)为单位表示"
)


PdfTextBlock = tuple[float, float, float, float, str, int, int]


@dataclass(frozen=True, slots=True)
class OriginalPdfRegion:
    page_no: int
    bbox: tuple[float, float, float, float]
    quote: str
    kind: str
    text_block: int | None = None
    trailing_space: bool = False
    leading_space: bool = False


@dataclass(frozen=True, slots=True)
class ASharePresentation:
    currency: OriginalPdfRegion | None
    scale: tuple[int, OriginalPdfRegion] | None
    report_period: tuple[str, OriginalPdfRegion] | None
    calendar: OriginalPdfRegion | None
    glossary_currency: OriginalPdfRegion | None = None
    currency_support: tuple[OriginalPdfRegion, ...] = ()
    income_currency: tuple[OriginalPdfRegion, ...] = ()
    cash_currency: tuple[OriginalPdfRegion, ...] = ()


def read_pdf_boxes(
    data: bytes,
    *,
    source_sha256: str,
    locations: tuple[tuple[int, tuple[float, float, float, float]], ...],
    use_word_centers: bool = False,
) -> tuple[str, ...]:
    """Read only the cited boxes on the digest-verified native PDF."""
    require_source_digest(data, source_sha256)
    if not data.startswith(b"%PDF-"):
        raise ValueError("original_source_not_pdf")
    pieces = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page_no, bbox in locations:
            if not all(math.isfinite(value) for value in bbox):
                raise ValueError("original_source_locator_invalid")
            region = pymupdf.Rect(bbox)
            if not 1 <= page_no <= len(pdf) or region.is_empty or region.is_infinite:
                raise ValueError("original_source_locator_invalid")
            page = pdf[page_no - 1]
            if region not in page.rect:
                raise ValueError("original_source_locator_outside_page")
            if use_word_centers:
                # A neighbouring row can touch the rectangle without its text belonging to the cell.
                # Read whole words so a box boundary cannot truncate a number into another value.
                lines: dict[tuple[int, int], list[str]] = {}
                for x0, y0, x1, y1, word, block, line, _ in page.get_text("words"):
                    if pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2) in region:
                        lines.setdefault((block, line), []).append(word)
                pieces.append("\n".join(" ".join(words) for words in lines.values()).strip())
            else:
                pieces.append(page.get_textbox(region).strip())
    return tuple(pieces)


@lru_cache(maxsize=4)
def read_ocr_pdf_boxes(
    data: bytes,
    *,
    source_sha256: str,
    locations: tuple[tuple[int, tuple[float, float, float, float]], ...],
) -> tuple[str, ...]:
    """Read cited OCR text lines again from the digest-bound scan and their original boxes."""
    from app.ingest.ocr import is_scan_page, recognize_page

    require_source_digest(data, source_sha256)
    recognized: dict[int, list[tuple[tuple[float, float, float, float], str]]] = {}
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page_no in dict.fromkeys(number for number, _ in locations):
            if not 1 <= page_no <= len(pdf):
                raise ValueError("original_source_locator_invalid")
            page = pdf[page_no - 1]
            recognized[page_no] = []
            if not is_scan_page(page, page.get_text()):
                continue
            lines = recognize_page(page, page_no=page_no, start_order=0, minimum_confidence=0.85)
            recognized[page_no] = [
                ((box.x0, box.y0, box.x1, box.y1), line.text)
                for line in lines.blocks
                if (box := line.bbox) is not None
            ]
    pieces = []
    for page_no, bbox in locations:
        candidates = [
            quote
            for position, quote in recognized[page_no]
            if all(abs(a - b) <= 1 for a, b in zip(position, bbox, strict=True))
        ]
        pieces.append(candidates[0] if len(candidates) == 1 else "")
    return tuple(pieces)


@lru_cache(maxsize=64)
def read_pdf_regions(
    data: bytes,
    *,
    source_sha256: str,
    pages: frozenset[int],
    include_neighbors: bool = False,
) -> tuple[OriginalPdfRegion, ...]:
    """内容摘要、页码和字形均来自原件；不接收问句、Gold 或候选答案。

    full-page 片段为 PDF 原页上下文；line 片段用于字形坐标与重复年份消歧。
    仅字层 PDF 可用，扫描页不猜文本；失败由上层记入上下文缺口。
    """
    return _read_pdf_regions(
        data, source_sha256=source_sha256, pages=pages, include_neighbors=include_neighbors
    )


class OriginalPdfPageCache:
    """Reuse overlapping page windows within one evidence retrieval."""

    def __init__(self) -> None:
        self._sources: dict[str, dict[int, tuple[OriginalPdfRegion, ...]]] = {}

    def read(
        self, data: bytes, *, source_sha256: str, pages: frozenset[int]
    ) -> tuple[OriginalPdfRegion, ...]:
        known = self._sources.setdefault(source_sha256, {})
        missing = pages.difference(known)
        if missing:
            found: dict[int, list[OriginalPdfRegion]] = {page: [] for page in missing}
            for region in read_pdf_regions(data, source_sha256=source_sha256, pages=missing):
                found[region.page_no].append(region)
            known.update((page, tuple(regions)) for page, regions in found.items())
        else:
            require_source_digest(data, source_sha256)
        return tuple(region for page in sorted(pages) for region in known[page])


def read_pdf_neighbors(data: bytes, source_sha256: str, page: int) -> tuple[OriginalPdfRegion, ...]:
    """Read a bounded supplement window without caching PDF bytes in the worker."""
    return _read_pdf_regions(
        data, source_sha256=source_sha256, pages=frozenset({page}), include_neighbors=True
    )


def _read_pdf_regions(
    data: bytes,
    *,
    source_sha256: str,
    pages: frozenset[int],
    include_neighbors: bool,
) -> tuple[OriginalPdfRegion, ...]:
    require_source_digest(data, source_sha256)
    if not data.startswith(b"%PDF-"):
        return ()
    result = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if any(p < 1 or p > len(pdf) for p in pages):
            raise ValueError("original_source_page_out_of_range")
        if include_neighbors:
            pages = frozenset(
                neighbor
                for page in pages
                for neighbor in (page - 1, page, page + 1)
                if 1 <= neighbor <= len(pdf)
            )
        for page_no in sorted(pages):
            page = pdf[page_no - 1]
            # Keep image blocks in the layout so native line block numbers stay stable.
            text_page = page.get_textpage(flags=pymupdf.TEXTFLAGS_DICT)
            quote = page.get_text("text", textpage=text_page).strip()
            if not quote:
                continue
            result.append(OriginalPdfRegion(page_no, tuple(page.rect), quote, "page"))
            result.extend(
                OriginalPdfRegion(page_no, (x0, y0, x1, y1), word, "word")
                for x0, y0, x1, y1, word, *_ in page.get_text("words", textpage=text_page)
                if word == "$" or _NUMERIC_WORD.fullmatch(word)
            )
            blocks = page.get_text("dict", textpage=text_page)["blocks"]
            for block_index, block in enumerate(blocks):
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    raw_line = "".join(span["text"] for span in line["spans"])
                    text = raw_line.strip()
                    if text:
                        result.append(
                            OriginalPdfRegion(
                                page_no,
                                tuple(line["bbox"]),
                                text,
                                "line",
                                block_index,
                                trailing_space=len(raw_line) > len(raw_line.rstrip()),
                                leading_space=len(raw_line) > len(raw_line.lstrip()),
                            )
                        )
    return tuple(result)


@lru_cache(maxsize=32)
def read_pdf_usd_presentation(data: bytes, *, source_sha256: str) -> OriginalPdfRegion | None:
    """Return native PDF proof of USD presentation, including an explicit FX policy."""
    require_source_digest(data, source_sha256)
    proof = None
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page_no, page in enumerate(pdf, 1):
            for block in page.get_text("blocks"):
                if block[6] != 0:
                    continue
                quote = block[4].strip()
                text = normalize_text(quote)
                if detect_report_currencies(text) - {"USD"}:
                    return None
                for match in (
                    *_PRESENTATION.finditer(text),
                    *_FX_TO_USD.finditer(text),
                    *FOREIGN_SUBSIDIARY_PRESENTATION.finditer(text),
                ):
                    if not _USD.fullmatch(match["currency"].strip()):
                        return None
                    if proof is None:
                        proof = OriginalPdfRegion(page_no, tuple(block[:4]), quote, "currency")
    return proof


@lru_cache(maxsize=32)
def read_pdf_a_share_presentation(data: bytes, *, source_sha256: str) -> ASharePresentation | None:
    """Read report-wide CNY, scale and calendar declarations in the native PDF."""
    require_source_digest(data, source_sha256)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        return read_a_share_presentation((page, page.get_text("blocks")) for page in pdf)


def read_a_share_presentation(
    pages: Iterable[tuple[pymupdf.Page, Sequence[PdfTextBlock]]],
) -> ASharePresentation | None:
    """Prove presentation from native blocks of an already verified PDF."""
    proof = None
    glossary = None
    currency_notes: list[CurrencyNote] = []
    income = IncomeCurrency()
    currency_support: tuple[OriginalPdfRegion, ...] = ()
    scales: dict[int, OriginalPdfRegion] = {}
    periods: dict[str, OriginalPdfRegion] = {}
    calendars: dict[tuple[str, ...], OriginalPdfRegion] = {}
    for page, blocks in pages:
        page_no = page.number + 1
        text = "\n".join(block[4] for block in blocks if block[6] == 0)
        income.observe(page, text)
        currency_notes.extend(pdf_currency_notes(page, text))
        for currency, first, second in wrapped_pdf_presentations(page, text):
            if currency != "CNY":
                return None
            if proof is None:
                proof, support = (
                    OriginalPdfRegion(page_no, (box.x0, box.y0, box.x1, box.y1), quote, "currency")
                    for quote, box in (first, second)
                )
                currency_support = (support,)
        if page_no <= 10 and "万元" in text and "指" in text:
            for box, quote, cny in pdf_unit_glossary(page):
                if not cny:
                    return None
                if glossary is None:
                    glossary = OriginalPdfRegion(page_no, box, quote, "currency")
        for x0, y0, x1, y1, raw, _, block_kind in blocks:
            if block_kind != 0:
                continue
            bounds = (x0, y0, x1, y1)
            quote = raw.strip()
            currencies = detect_report_currencies(quote)
            if currencies - {"CNY"}:
                return None
            if proof is None and currencies:
                proof = OriginalPdfRegion(page_no, bounds, quote, "currency")
            if currencies == {"CNY"}:
                for match in _CNY_REPORT_SCALE.finditer(normalize_text(quote)):
                    _, scale = detect_unit_scale(match["unit"])
                    if scale is not None:
                        scales.setdefault(scale, OriginalPdfRegion(page_no, bounds, quote, "scale"))
            if page_no <= 10:
                for match in CN_ANNUAL_REPORT_PERIOD.finditer(quote):
                    periods.setdefault(
                        match["year"],
                        OriginalPdfRegion(page_no, bounds, quote, "period"),
                    )
            for match in CN_ACCOUNTING_YEAR.finditer(quote):
                dates = tuple(str(int(value)) for value in match.groups())
                calendars.setdefault(dates, OriginalPdfRegion(page_no, bounds, quote, "calendar"))
    paired = paired_pdf_currencies(currency_notes)
    if paired.keys() - {"CNY"}:
        return None
    if proof is None and "CNY" in paired:
        declaration, functional = (
            OriginalPdfRegion(
                note.page_no,
                (note.bbox.x0, note.bbox.y0, note.bbox.x1, note.bbox.y1),
                note.text,
                "currency",
            )
            for note in paired["CNY"]
        )
        proof, currency_support = declaration, (functional,)
    income_proof = income.resolve(currency_notes) if proof is None and glossary is None else None

    def regions(sources: tuple[Witness, ...]) -> tuple[OriginalPdfRegion, ...]:
        return tuple(
            OriginalPdfRegion(w.page, (w.box.x0, w.box.y0, w.box.x1, w.box.y1), w.text, "currency")
            for w in sources
        )

    return ASharePresentation(
        income_currency=regions(income_proof.sources) if income_proof else (),
        cash_currency=regions(income_proof.cash_sources) if income_proof else (),
        currency=proof,
        scale=next(iter(scales.items())) if len(scales) == 1 else None,
        report_period=next(iter(periods.items())) if len(periods) == 1 else None,
        calendar=calendars.get(("1", "1", "12", "31")) if len(calendars) == 1 else None,
        glossary_currency=glossary,
        currency_support=currency_support,
    )
