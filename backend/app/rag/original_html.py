"""核对原件后回读 HTML 文本节点；保留原表跨度和块锚点，不插入排版空白。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache
from html.parser import HTMLParser

from app.ingest.html_tables import TableCollector
from app.ingest.layout import HtmlBlockCollector
from app.ingest.models import BlockKind
from app.ingest.parser import _decode_html


@dataclass(frozen=True, slots=True)
class OriginalHtmlRegion:
    quote: str
    source_anchor: str | None = None
    table_ordinal: int | None = None
    row_idx: int | None = None
    col_idx: int | None = None
    row_span: int = 1
    col_span: int = 1


class _OriginalCells(TableCollector):
    def __init__(self) -> None:
        super().__init__()
        self.regions: list[OriginalHtmlRegion] = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None and self._stack:
            # 原始 DOM 文本节点仅去各节点的外围空白；不把 CSS/节点边界变成引文。
            # 与节点 get_text(separator="", strip=True) 相同，保留节点内部的空白/符号。
            quote = "".join(part.strip() for part in self._cell)
            if quote:
                self.regions.append(
                    OriginalHtmlRegion(
                        quote=quote,
                        table_ordinal=self._stack[-1].ordinal,
                        row_idx=self._row_index,
                        col_idx=self._col,
                        row_span=self._rowspan,
                        col_span=self._colspan,
                    )
                )
        super().handle_endtag(tag)


class _OriginalBlocks(HtmlBlockCollector):
    def __init__(self) -> None:
        super().__init__()
        self.regions: list[OriginalHtmlRegion] = []
        self._native_quote = ""

    def _flush(self) -> None:
        self._native_quote = "".join(part.strip() for part in self._buf)
        try:
            super()._flush()
        finally:
            self._native_quote = ""

    def _emit(self, kind: BlockKind, *, text: str = "", level: int | None = None) -> None:
        super()._emit(kind, text=text, level=level)
        if kind in (BlockKind.PARA, BlockKind.TITLE) and self._native_quote:
            self.regions.append(
                OriginalHtmlRegion(self._native_quote, source_anchor=self.blocks[-1].source_anchor)
            )


class _NativeParser(HTMLParser):
    def __init__(self, cells: _OriginalCells, blocks: _OriginalBlocks) -> None:
        super().__init__(convert_charrefs=True)
        self.sinks = (cells, blocks)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for sink in self.sinks:
            sink.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        for sink in self.sinks:
            sink.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        for sink in self.sinks:
            sink.handle_data(data)


@lru_cache(maxsize=16)
def read_html_regions(data: bytes, *, source_sha256: str) -> tuple[OriginalHtmlRegion, ...]:
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("original_source_digest_invalid")
    if hashlib.sha256(data).hexdigest() != source_sha256:
        raise ValueError("original_source_hash_mismatch")
    text, warnings = _decode_html(data)
    if warnings:
        raise ValueError("original_html_lossy_decode_refused")
    cells, blocks = _OriginalCells(), _OriginalBlocks()
    parser = _NativeParser(cells, blocks)
    parser.feed(text)
    parser.close()
    cells.close()
    blocks.close()
    return (*cells.regions, *blocks.regions)
