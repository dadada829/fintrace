"""标注专用原文 DOM 与浏览器格位置；独立于生产表格/指标抽取器。"""

from __future__ import annotations

from html.parser import HTMLParser
from xml.etree.ElementTree import Element, SubElement

VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class OriginalDOM(HTMLParser):
    def __init__(self, raw: bytes) -> None:
        super().__init__()
        self.root = Element("document")
        self.stack = [self.root]
        self.parents: dict[Element, Element] = {}
        self.feed(raw.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = SubElement(self.stack[-1], tag, {k: v or "" for k, v in attrs})
        self.parents[node] = self.stack[-1]
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        node = self.stack[-1]
        if len(node):
            last = node[-1]
            last.tail = (last.tail or "") + data
        else:
            node.text = (node.text or "") + data

    def ancestor(self, node: Element, tags: set[str]) -> Element | None:
        while node in self.parents:
            node = self.parents[node]
            if node.tag in tags:
                return node
        return None

    def table_locations(self, table: Element) -> dict[Element, tuple[int, int]]:
        """按原始 rowspan/colspan 放置源锚点，不使用生产输出确定数值或表型。"""
        result: dict[Element, tuple[int, int]] = {}
        occupied: set[tuple[int, int]] = set()
        rows = [r for r in table.iter("tr") if self.ancestor(r, {"table"}) is table]
        for row_index, row in enumerate(rows):
            col = 0
            for cell in row.iter():
                if cell.tag not in {"td", "th"} or self.ancestor(cell, {"tr"}) is not row:
                    continue
                if self.ancestor(cell, {"table"}) is not table:
                    continue
                while (row_index, col) in occupied:
                    col += 1
                rowspan = max(1, int(cell.get("rowspan", "1")))
                colspan = max(1, int(cell.get("colspan", "1")))
                result[cell] = (row_index, col)
                occupied.update(
                    (r, c)
                    for r in range(row_index, row_index + rowspan)
                    for c in range(col, col + colspan)
                )
                col += colspan
        return result


def text_of(element: Element) -> str:
    return "".join(element.itertext()).strip()
