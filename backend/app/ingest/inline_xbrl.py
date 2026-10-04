"""读取 inline XBRL 单元格引用的币种与日期，保留多币种文件的区分。"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from app.ingest.models import TableData
from app.ingest.normalize import normalize_text


class RegistrantCollector(HTMLParser):
    """在 HTML 单遍解析中读取显式发行人名，不从报表标题反推发布方。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.names: set[str] = set()
        self._parts: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "ix:nonnumeric":
            name = dict(attrs).get("name") or ""
            self._parts = [] if name.casefold() == "dei:entityregistrantname" else None

    def handle_data(self, data: str) -> None:
        if self._parts is not None:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "ix:nonnumeric" and self._parts is not None:
            name = normalize_text("".join(self._parts)).casefold()
            if name:
                self.names.add(name)
            self._parts = None


def annotate_inline_context(tables: list[TableData], html: str) -> None:
    units: dict[str, str] = {}
    contexts: dict[str, tuple[str, str | None]] = {}
    for identifier, text in re.findall(
        r'<xbrli:unit\s+id="([^"]+)"[^>]*>(.*?)</xbrli:unit>', html, re.S | re.I
    ):
        currencies = set(re.findall(r"iso4217:([A-Z]{3})", text))
        if len(currencies) == 1:
            units[identifier] = next(iter(currencies))
    for identifier, text in re.findall(
        r'<xbrli:context\s+id="([^"]+)"[^>]*>(.*?)</xbrli:context>', html, re.S | re.I
    ):
        end = re.search(r"<xbrli:(?:instant|enddate)>\s*(\d{4}-\d{2}-\d{2})\s*</", text, re.I)
        start = re.search(r"<xbrli:startdate>\s*(\d{4}-\d{2}-\d{2})\s*</", text, re.I)
        if end:
            contexts[identifier] = end[1], start[1] if start else None
    for table in tables:
        for at, reference in table.cell_unit_refs.items():
            if reference in units:
                table.cell_currencies[at] = units[reference]
        for at, reference in table.cell_context_refs.items():
            if reference in contexts:
                table.cell_periods[at] = contexts[reference]
        currencies = set(table.cell_currencies.values())
        if table.currency is None and len(currencies) == 1:
            table.currency = next(iter(currencies))
