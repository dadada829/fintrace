"""读取 inline XBRL 单元格引用的币种与日期，保留多币种文件的区分。"""

from __future__ import annotations

import re

from app.ingest.models import TableData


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
