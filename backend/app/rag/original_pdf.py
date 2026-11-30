"""从摘要核对的 PDF 回读原页与字形行；仅扩展已检索来源的页，不新增检索。"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache

import pymupdf

from app.ingest.normalize import (
    FOREIGN_SUBSIDIARY_PRESENTATION,
    detect_report_currencies,
    normalize_text,
)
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


@dataclass(frozen=True, slots=True)
class OriginalPdfRegion:
    page_no: int
    bbox: tuple[float, float, float, float]
    quote: str
    kind: str
    text_block: int | None = None


def read_pdf_boxes(
    data: bytes,
    *,
    source_sha256: str,
    locations: tuple[tuple[int, tuple[float, float, float, float]], ...],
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
            pieces.append(page.get_textbox(region).strip())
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
            quote = page.get_text("text").strip()
            if not quote:
                continue
            result.append(OriginalPdfRegion(page_no, tuple(page.rect), quote, "page"))
            result.extend(
                OriginalPdfRegion(page_no, (x0, y0, x1, y1), word, "word")
                for x0, y0, x1, y1, word, *_ in page.get_text("words")
                if word == "$" or _NUMERIC_WORD.fullmatch(word)
            )
            for block_index, block in enumerate(page.get_text("dict")["blocks"]):
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    text = "".join(span["text"] for span in line["spans"]).strip()
                    if text:
                        result.append(
                            OriginalPdfRegion(
                                page_no, tuple(line["bbox"]), text, "line", block_index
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
def read_pdf_cny_presentation(data: bytes, *, source_sha256: str) -> OriginalPdfRegion | None:
    """Read a unique native report-level currency declaration and its bounding box."""
    require_source_digest(data, source_sha256)
    proof = None
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page_no, page in enumerate(pdf, 1):
            for block in page.get_text("blocks"):
                if block[6] != 0:
                    continue
                quote = block[4].strip()
                currencies = detect_report_currencies(quote)
                if currencies - {"CNY"}:
                    return None
                if proof is None and currencies:
                    proof = OriginalPdfRegion(page_no, tuple(block[:4]), quote, "currency")
    return proof
