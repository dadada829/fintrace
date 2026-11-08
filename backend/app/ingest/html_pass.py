"""HTML 单遍解析：一次词法解析同时产出表格与版面块（2026-09-21 优化审查 O-01）。

**问题**：`parse_html_filing` 曾把同一份 HTML 喂给两个独立的 `HTMLParser` ——
`extract_tables(html)` 内部 `_TableCollector().feed(html)`，`html_blocks(html)` 内部
`_HtmlBlockCollector().feed(html)`。两个收集器互不知道对方存在，于是同一份 9.6 MB
字符串被完整词法解析两遍。GS 10-K 实测：`extract_tables` 0.914 s + `html_blocks`
0.779 s = 1.692 s，占全量 `parse_html_filing`（2.484 s）的 **68%**；
cProfile 第一热点就是 `html/parser.py` 的 `parse_starttag`。

**做法**：一个驱动器（`HTMLParser`）把每个回调**原样转发**给两个收集器。
关键性质是"两个收集器看到的**事件流逐字相同**"——同一次 `feed`、同一份
`handle_data` 切分、同一个 `convert_charrefs=True` 解码结果，所以输出不变
（等价性由 `tests/test_ingest_html_pass.py` 拿含嵌套表 / colspan / rowspan /
注释 / script / ix:header / 实体引用的样本逐字段比对，以及 5 份真实年报实测比对钉住）。

为什么不是"把两个状态机合并成一个类"：两个收集器的状态机彼此无关
（一个维护表格栈与 rowspan 继承，一个维护段落缓冲与抑制计数），合进一个类
只会让两套状态交织在一起、以后谁都改不动。转发式驱动器把"一次解析"与
"两套语义"解耦：收集器各自独立可测，解析次数只有一次。

为什么两个收集器改成公开名：驱动器需要构造它们并在收尾时取结果。
"""

from __future__ import annotations

from html.parser import HTMLParser

from app.ingest.html_tables import TableCollector, tables_from
from app.ingest.inline_xbrl import RegistrantCollector
from app.ingest.layout import HtmlBlockCollector
from app.ingest.models import BlockData, TableData


class _FanOutParser(HTMLParser):
    """把解析事件转发给多个收集器；自己不做任何语义判断。

    只转发三个回调：各收集器只实现 `handle_starttag` / `handle_endtag` /
    `handle_data`（已核对，都没有覆写 `close` / `handle_comment` / `handle_pi` /
    `unknown_decl`，也都不读 `getpos()` / `rawdata`）。少转发一个回调不会报错，
    只会让输出悄悄变少 —— 所以新增收集器时必须同时检查这里。
    """

    def __init__(self, *sinks: HTMLParser) -> None:
        super().__init__(convert_charrefs=True)
        self._sinks = sinks

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for sink in self._sinks:
            sink.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        for sink in self._sinks:
            sink.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        for sink in self._sinks:
            sink.handle_data(data)

    def close(self) -> None:
        super().close()
        for sink in self._sinks:
            sink.close()


def extract_tables_and_blocks(
    html: str,
    *,
    registrant_names: set[str] | None = None,
    layout_tables: list[TableData] | None = None,
    hidden_rows: dict[int, set[int]] | None = None,
) -> tuple[list[TableData], list[BlockData]]:
    """单遍解析：返回 `(tables, blocks)`，与分别调用两个抽取函数的结果**逐字段相同**。

    生产路径（`parse_html_filing`）用这个；只想测一边时仍可用
    `html_tables.extract_tables` / `layout.html_blocks`。
    传入 registrant_names 时，同遍填入显式发行人名称；缺失或多名由调用方拒绝推断。
    """
    table_sink = TableCollector()
    block_sink = HtmlBlockCollector()
    registrant_sink = RegistrantCollector()
    parser = _FanOutParser(table_sink, block_sink, registrant_sink)
    parser.feed(html)
    parser.close()
    if registrant_names is not None:
        registrant_names.update(registrant_sink.names)
    if hidden_rows is not None:
        hidden_rows.update(
            (raw.ordinal, raw.hidden_rows) for raw in table_sink.tables if raw.hidden_rows
        )
    tables = tables_from(table_sink)
    if layout_tables is not None:
        retained = {table.ordinal for table in tables}
        layout_tables.extend(
            TableData(grid=raw.rows, spans=raw.spans, ordinal=raw.ordinal)
            for raw in table_sink.tables
            if raw.ordinal not in retained and not raw.inline_bindings
        )
    return tables, block_sink.blocks


__all__ = ["extract_tables_and_blocks"]
