"""从摘要核对的 PDF 回读原页与字形行；仅扩展已检索来源的页，不新增检索。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

import pymupdf


@dataclass(frozen=True, slots=True)
class OriginalPdfRegion:
    page_no: int
    bbox: tuple[float, float, float, float]
    quote: str
    kind: str
    text_block: int | None = None


@lru_cache(maxsize=64)
def read_pdf_regions(
    data: bytes, *, source_sha256: str, pages: frozenset[int]
) -> tuple[OriginalPdfRegion, ...]:
    """内容摘要、页码和字形均来自原件；不接收问句、Gold 或候选答案。

    full-page 片段为 PDF 原页上下文；line 片段用于字形坐标与重复年份消歧。
    仅字层 PDF 可用，扫描页不猜文本；失败由上层记入上下文缺口。
    """
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("original_source_digest_invalid")
    if hashlib.sha256(data).hexdigest() != source_sha256:
        raise ValueError("original_source_hash_mismatch")
    if not data.startswith(b"%PDF-"):
        return ()
    result = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if any(p < 1 or p > len(pdf) for p in pages):
            raise ValueError("original_source_page_out_of_range")
        for page_no in sorted(pages):
            page = pdf[page_no - 1]
            quote = page.get_text("text").strip()
            if not quote:
                continue
            result.append(OriginalPdfRegion(page_no, tuple(page.rect), quote, "page"))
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
