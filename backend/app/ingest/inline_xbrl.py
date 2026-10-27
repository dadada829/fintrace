"""读取 inline XBRL 单元格引用的币种与日期，保留多币种文件的区分。"""

from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from app.ingest.models import TableData
from app.ingest.normalize import normalize_text


class _ReportCalendarCollector(HTMLParser):
    """从有效 DEI 声明取得财年末及报告 context，不从数字年份猜公历季度。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.namespaces: dict[str, str] = {}
        self.fiscal_ends: set[str] = set()
        self.document_contexts: set[str] = set()
        self._stack: list[tuple[str, list[str] | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        for key, value in attrs:
            if key.startswith("xmlns:") and value:
                self.namespaces[key[6:]] = value
        if not tag.endswith(":nonnumeric"):
            return
        name = attributes.get("name") or ""
        prefix, _, local = name.partition(":")
        valid = self.namespaces.get(tag.partition(":")[0]) in {
            "http://www.xbrl.org/2013/inlineXBRL",
            "http://www.xbrl.org/2008/inlineXBRL",
        } and re.fullmatch(
            r"https?://xbrl\.sec\.gov/dei/[^/]+", self.namespaces.get(prefix.lower(), "")
        )
        context_ref = attributes.get("contextref")
        if valid and local.lower() == "documentperiodenddate" and context_ref:
            self.document_contexts.add(context_ref)
        self._stack.append(
            (tag, [] if valid and local.lower() == "currentfiscalyearenddate" else None)
        )

    def handle_data(self, data: str) -> None:
        for _, parts in self._stack:
            if parts is not None:
                parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._stack and tag == self._stack[-1][0]:
            _, parts = self._stack.pop()
            if parts is not None:
                self.fiscal_ends.add(" ".join("".join(parts).split()).lower())

    def calendar_year_end(self, contexts: dict[str, tuple[str, str | None]]) -> date | None:
        if not self.fiscal_ends or not self.fiscal_ends <= {"december 31", "--12-31", "12-31"}:
            return None
        if not self.document_contexts or not self.document_contexts <= contexts.keys():
            return None
        periods = {contexts[ref] for ref in self.document_contexts}
        if len(periods) != 1:
            return None
        end, start = next(iter(periods))
        if start != end[:4] + "-01-01" or not end.endswith("-12-31"):
            return None
        try:
            return date.fromisoformat(end)
        except ValueError:
            return None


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
    dimensions: dict[str, tuple[tuple[str, str], ...]] = {}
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
        dimensions[identifier] = tuple(
            (axis, normalize_text(member))
            for axis, member in re.findall(
                r'<[\w.-]+:explicitMember\b[^>]*dimension="([^"]+)"[^>]*>(.*?)</',
                text,
                re.S | re.I,
            )
        ) + tuple(
            (axis, "#typed")
            for axis in re.findall(r'<[\w.-]+:typedMember\b[^>]*dimension="([^"]+)"', text, re.I)
        )
    calendar = _ReportCalendarCollector()
    calendar.feed(html)
    calendar.close()
    calendar_end = calendar.calendar_year_end(contexts)
    for table in tables:
        if calendar_end is not None:
            table.filing_period_end = calendar_end
        for at, reference in table.cell_unit_refs.items():
            if reference in units:
                table.cell_currencies[at] = units[reference]
        for at, reference in table.cell_context_refs.items():
            if reference in contexts:
                table.cell_periods[at] = contexts[reference]
            if dimensions.get(reference):
                table.cell_dimensions[at] = dimensions[reference]
        currencies = set(table.cell_currencies.values())
        if table.currency is None and len(currencies) == 1:
            table.currency = next(iter(currencies))
