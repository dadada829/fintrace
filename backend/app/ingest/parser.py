"""摄取门面：判定来源 → 走对应抽取路径 → 组装 `ParseResult`。

这是 ADR-0008 要求的"可替换接口层"的入口：业务代码只调 `parse_document()`，
拿到 `ParseResult`，**不接触 pymupdf / HTMLParser 的任何类型**。

## 两条路径（ADR-0014）

```text
结构化申报源（HTML）
    └─→ html_pass.extract_tables_and_blocks  ← 主路径（实测三大表 14~15/15）
          （一次词法解析同时产出表格与版面块；表格经 html_tables.tables_from 收尾）
原生 PDF
    └─→ pdf_tables.extract_pages             ← 回退（best-effort）
```

判据是"**有没有可解析的表格结构**"，不是文件扩展名 —— 一份 `.htm` 申报与一份
`.pdf` 年报的区别，本质是前者带结构、后者只有版式。

## 为什么"降级"必须留痕

`warnings` 记录每一次降级（例如"结构化源里一张数据表都没找到，退回 PDF 路径"）。
不留痕的后果是：质量指标变差了，但**没人知道是因为换路径了** ——
这正是 P0 审查里反复出现的"静默失效"形态（见 docs/reviews/）。
"""

from __future__ import annotations

import codecs
import hashlib
import re
from collections.abc import Callable
from html import unescape as html_unescape
from pathlib import Path

from app.ingest.esef import looks_like_esef
from app.ingest.header import annotate_headers, detect_header_rows_loose
from app.ingest.models import (
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.normalize import (
    detect_currency,
    detect_explicit_currency,
    detect_period_hint,
    detect_report_currencies,
    detect_unit_scale,
    normalize_text,
    parse_number,
)
from app.ingest.pdf_labels import restore_wrapped_income_labels
from app.ingest.periods import annotate_annual_relative_columns
from app.ingest.quality import classify_and_score, guess_title
from app.ingest.unit_inherit import apply_unit_inheritance

# 判定"这份内容是不是结构化申报"的最小 HTML 特征。
# 只看是否含 `<table`：实测 SEC 申报必然含大量表格；PDF 二进制不会长这样。
_HTML_SNIFF = (b"<table", b"<TABLE", b"<Table")

# BOM → 解码方式（utf-8-sig 会把 BOM 一并吃掉）。
_BOM_DECODERS: tuple[tuple[bytes, str], ...] = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)
# 编码声明的两种形态：HTML 的 <meta charset="..."> 与 XML 声明的 encoding="..."。
_CHARSET_RE = re.compile(rb"""(?:charset|encoding)\s*=\s*["']?\s*([A-Za-z0-9_.\-]+)""", re.I)


def _decode_html(data: bytes) -> tuple[str, list[str]]:
    """把字节解码为文本：BOM → 声明的编码 → UTF-8 → UTF-8(replace)。

    为什么不能一把梭 `decode("utf-8", errors="ignore")`：GBK / windows-1252 的
    字节流按 UTF-8 解码时无效序列被**静默删除**——A 股申报的每个汉字（GBK 两字节）
    都会消失，"资产总计"等锚点全部失配，且没有任何留痕。这正是本项目要杜绝的
    "静默失效"形态。因此：

    1. BOM 存在 → 按 BOM 指示的编码（最可靠）；
    2. 前 2KB 内有 charset / encoding 声明 → 按声明解码（声明错了会在此失败）；
    3. 直接按 UTF-8 严格解码；
    4. 失败 → 按 UTF-8(replace) 兜底并返回 warning 留痕 —— 宁可内容里出现
       U+FFFD，也不能让"哪些字节丢了"无从得知。
    """
    warnings: list[str] = []
    for bom, encoding in _BOM_DECODERS:
        if data.startswith(bom):
            return data.decode(encoding), warnings

    declared: str | None = None
    match = _CHARSET_RE.search(data[:2048])
    if match:
        declared = match.group(1).decode("ascii", errors="ignore").lower()
    if declared:
        try:
            return data.decode(declared), warnings
        except (LookupError, UnicodeDecodeError):
            warnings.append(f"声明的编码 {declared!r} 不可用或解码失败，回退 UTF-8")

    try:
        return data.decode("utf-8"), warnings
    except UnicodeDecodeError:
        warnings.append(
            "内容不是合法 UTF-8 且未声明（或声明了不可用的）编码："
            "已按 UTF-8(replace) 解码，无法映射的字节替换为 U+FFFD"
        )
        return data.decode("utf-8", errors="replace"), warnings


def detect_source_kind(data: bytes, filename: str | None = None) -> SourceKind:
    """判定来源类型。

    先看**内容**再看扩展名：扩展名会骗人（`.htm` 里可能只有一张图），
    而内容里的 `<table` 是结构存在的直接证据。
    """
    head = data[:4096]
    if head.startswith(b"%PDF-"):
        return SourceKind.NATIVE_PDF
    if any(sniff in head for sniff in _HTML_SNIFF) or looks_like_esef(head):
        return SourceKind.HTML_FILING
    # 内容里没有 `<table`（可能只是采样的前 4KB 没覆盖到），退回扩展名判断
    suffix = Path(filename).suffix.lower() if filename else ""
    if suffix in (".htm", ".html"):
        return SourceKind.HTML_FILING
    if suffix == ".pdf":
        return SourceKind.NATIVE_PDF
    return SourceKind.UNKNOWN


def _visible_currency_hint(table: TableData, hidden_rows: set[int] | None) -> str:
    # 排版隐藏行不提供币种线索，原表网格及坐标保留。
    # 首个金额行只保留金额及货币符号，剔除可能声明另一币种的行名。
    return " ".join(
        cell
        for r, line in enumerate(table.grid[: max(table.header_rows, 1) + 1])
        if hidden_rows is None or r not in hidden_rows
        for cell in line
        if cell
        and (
            r < table.header_rows
            or parse_number(cell) is not None
            or cell.strip() in {"$", "€", "¥", "£"}
        )
    )


def _enrich_table(table: TableData, *, hidden_rows: set[int] | None = None) -> TableData:
    """给单张表补齐分类、质量、表头、口径线索。

    顺序有依赖，不能随手调换：
    1. `classify_and_score`：先定 `statement_kind`（表头探测的**前提**，
       见 header.py 的实测结论 —— 封面页/目录页会被误判成深表头）
    2. 表头探测**分层**（ADR-0016）：已确认是报表（statement_kind != other）
       走强路径 `annotate_headers`（行为与门控时代完全一致）；other 表
       （实测占 94%，附注/分部表在其中）走弱路径 `detect_header_rows_loose`
       ——复用强判据，目录/封面/深度三道否决器挡住强判据在 other 上的
       已知误报形态
    3. 口径线索：单位/期间通常写在标题或表头里，所以在表头定下来之后再识别
    """
    classify_and_score(table)
    if table.statement_kind is not StatementKind.OTHER:
        annotate_headers(table)
        annotate_annual_relative_columns(table)
    else:
        table.header_rows = detect_header_rows_loose(table)

    # 单位/期间/币种的线索来源：标题行 + 表头行（实测单位声明在第 1~2 行）
    hint_rows = table.grid[: max(table.header_rows, 1) + 1]
    hint_text = " ".join(cell for row in hint_rows for cell in row if cell)
    # 发行规模等具体数量不是整表量级声明；避免首个金额行污染单位。
    unit_hint = re.sub(
        r"(?:[$€£¥]\s*)?\b\d+(?:[.,]\d+)*\s+(?:billion|million|thousand)s?\b",
        "",
        hint_text,
        flags=re.I,
    )
    unit, scale = detect_unit_scale(unit_hint)
    table.unit = unit or table.unit
    table.scale = scale or table.scale
    # PDF page context may already have resolved an ambiguous "$" from a
    # nearby explicit currency declaration. Keep that stronger evidence.
    native_year_grid = (
        table.quality.extraction_parameters.get("strategy") == "native_annual_year_words"
    )
    currency_detector = detect_explicit_currency if native_year_grid else detect_currency
    table.currency = table.currency or currency_detector(_visible_currency_hint(table, hidden_rows))
    if (
        table.currency is None
        and not native_year_grid
        and table.extractor in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        and table.statement_kind is StatementKind.INCOME_STATEMENT
        and table.period_labels
    ):
        # 真实文字表的标题／空白行会令 header_rows 偏低。货币符号可能随
        # 首个金额行一起落在后面，只取该行，沿用现有币种识别优先级。
        # 页面／报告已经确认的显式币种不被裸 $ 覆盖。
        for row in table.grid:
            label = row[table.label_column] if table.label_column < len(row) else None
            if (
                label
                and parse_number(label) is None
                and any(
                    col < len(row) and parse_number(row[col]) is not None
                    for col in table.period_labels
                )
            ):
                table.currency = detect_currency(" ".join(cell for cell in row if cell))
                break
    table.period_hint = detect_period_hint(hint_text)
    if table.title is None:
        table.title = guess_title(table)
    return table


def parse_html_filing(data: bytes, *, filename: str | None = None) -> ParseResult:
    """主路径：结构化申报源。

    表格与版面块走**一次**词法解析（`html_pass`）：此前两者各 `feed(html)` 一遍，
    实测占本函数耗时的 68%（2026-09-21 优化审查 O-01）。`html` 字符串仍然只解码一次。
    """
    from app.ingest.html_pass import extract_tables_and_blocks

    html, decode_warnings = _decode_html(data)
    result = ParseResult(source_kind=SourceKind.HTML_FILING, extractor=Extractor.HTML_TABLE)
    # 解码降级必须留痕：页文本里出现 U+FFFD 时要能查到"是编码问题不是抽取问题"
    result.warnings.extend(decode_warnings)
    registrant_names: set[str] = set()
    layout_tables: list[TableData] = []
    hidden_rows: dict[int, set[int]] = {}
    raw_tables, blocks = extract_tables_and_blocks(
        html,
        registrant_names=registrant_names,
        layout_tables=layout_tables,
        hidden_rows=hidden_rows,
    )
    registrant_name = next(iter(registrant_names)) if len(registrant_names) == 1 else None
    tables = [
        _enrich_table(table, hidden_rows=hidden_rows.get(table.ordinal)) for table in raw_tables
    ]
    from app.ingest.inline_xbrl import annotate_inline_context

    annotate_inline_context(tables, html)
    report_currencies = {
        currency for block in blocks for currency in detect_report_currencies(block.text)
    }
    # 无显式表头币种时，仅同表全部原始金额绑定的唯一币种可补证。
    for table in tables:
        currencies = set(table.cell_currencies.values())
        if len(currencies) != 1:
            continue
        currency = next(iter(currencies))
        if table.currency is None or (
            table.currency == "USD"
            and currency in {"AUD", "CAD", "HKD", "NZD", "SGD"}
            and currencies == report_currencies
            and detect_explicit_currency(
                _visible_currency_hint(table, hidden_rows.get(table.ordinal))
            )
            is None
        ):
            # 明确列报币种与同表原始金额绑定共同解释裸美元符号。
            table.currency = currency
    # inline XBRL 的唯一报告币种是显式元数据；多币种文件不能作此继承。
    measures = re.findall(r"<[^>]*measure[^>]*>\s*iso4217:([A-Z]{3})\s*</", html)
    if len(set(measures)) == 1:
        currency = measures[0]
        for table in tables:
            if table.currency is None:
                table.currency = currency
        result.warnings.append(f"HTML 唯一 inline XBRL 报告币种：{currency}")
    # 最近的独立报表标题用于权威度，不依据正文引用推断审计状态。
    from app.ingest.html_authority import (
        financial_statement_starts,
        layout_heading,
        section_authority,
    )
    from app.ingest.statements import STATEMENT_TITLE as _STATEMENT
    from app.ingest.statements import canonical_primary_statement_title
    from app.ingest.statements import is_statement_title_line as _is_title_line

    table_index = 0
    for table in tables:
        if table.inline_source_evidence is not None:
            table.inline_source_evidence.source_sha256 = hashlib.sha256(data).hexdigest()
    by_ordinal = {table.ordinal: table for table in tables}
    layout_by_ordinal = {table.ordinal: table for table in layout_tables}
    nearby_title: str | None = None
    statement_currency: str | None = None
    current_authority = "unknown"
    chapter_starts = financial_statement_starts(
        blocks, layout_tables=[*tables, *layout_tables], registrant_name=registrant_name
    )

    def primary_title(text: str) -> str | None:
        match = _STATEMENT.search(text)
        if match and _is_title_line(text, match.group(0), registrant_name=registrant_name):
            return text
        return canonical_primary_statement_title(text)

    for block_index, block in enumerate(blocks):
        if block_index in chapter_starts:
            current_authority = "unknown"
        if block.block_type.value == "table":
            ordinal = (
                block.source_table_ordinal
                if block.source_table_ordinal is not None
                else table_index
            )
            context_table = by_ordinal.get(ordinal)
            section_table = context_table or layout_by_ordinal.get(ordinal)
            if section_table is not None and not (
                section_table.inline_source_evidence and section_table.inline_source_evidence.cells
            ):
                titles = {
                    normalize_text(c)
                    for line in section_table.grid
                    for c in line
                    if c and normalize_text(c)
                }
                # 无金额的小型章节布局标题同样终止 MD&A；不从目录行或正文猜章节。
                if len(titles) <= 3:
                    authorities = {
                        authority
                        for text in titles
                        if (authority := section_authority(text)) is not None
                    }
                    if len(authorities) == 1:
                        current_authority = next(iter(authorities))
            if (
                section_table is not None
                and current_authority != "mda"
                and (heading := layout_heading(section_table, registrant_name=registrant_name))
                and len(heading) < 140
                and (title := primary_title(heading))
            ):
                # Discarded layout tables can still provide the next data table's title.
                nearby_title = title
                statement_currency = None
                table_index += 1
                continue
            if context_table is not None:
                if current_authority == "mda":
                    context_table.source_authority = "mda"
                elif nearby_title:
                    if context_table.title is None:
                        context_table.title = nearby_title
                        # 独立标题可能是唯一报表锚点；挂上标题后重新按分类补齐表头。
                        _enrich_table(
                            context_table, hidden_rows=hidden_rows.get(context_table.ordinal)
                        )
                    context_table.source_authority = "statement"
                    if statement_currency is not None:
                        context_table.currency = statement_currency
            table_index += 1
            if context_table is not None:
                nearby_title = None
                statement_currency = None
        else:
            text = (block.text or "").strip()
            if (declared_authority := section_authority(text)) is not None:
                current_authority = declared_authority
            if len(text) < 140 and (title := primary_title(text)):
                nearby_title = title
                statement_currency = None
            elif (
                nearby_title
                and re.search(r"consolidated statements? of cash flows", nearby_title, re.I)
                and re.fullmatch(
                    r"\(?Renminbi in (?:thousands|millions|billions)"
                    r"(?:, unless otherwise stated)?\)?",
                    text,
                    re.I,
                )
            ):
                statement_currency = detect_currency(text)
            elif text and len(text) > 200:
                nearby_title = None
                statement_currency = None
    # 单位继承必须在 _enrich_table 之后：表自有单位最具体，既不被覆盖也往后传。
    # 只看 blocks 是因为单位声明写在上文的标题/段落里（TODO 5.6）。
    apply_unit_inheritance(tables, blocks)

    from app.ingest.inline_units import original_monetary_scale

    for table in tables:
        if table.unit_source != "inherited" and table.unit is not None:
            continue
        original = original_monetary_scale(table)
        if original is not None and original != (table.unit, table.scale):
            table.unit, table.scale = original
            table.unit_source = "table"
            result.warnings.append(f"HTML 表{table.ordinal}：原始金额绑定一致量级替代继承单位")

    if not tables:
        # 留痕：结构化源里没找到任何数据表 —— 这是"该走回退路径"的信号，
        # 必须让调用方看得见，而不是静默返回空结果
        result.warnings.append("结构化源中未抽取到任何数据表，建议回退到 PDF 路径")

    # HTML 源没有页的概念（版式由浏览器决定），统一挂在一页上，
    # page_no 保持 None 以表明"该来源不支持页级定位"
    page = PageData(page_no=0, text=normalize_text(_strip_tags(html)), tables=tables)
    result.pages.append(page)
    result.blocks = blocks
    from app.facts.note_semantics import bind_note_scope

    bind_note_scope(result, data, layout_tables=layout_tables)
    return result


def parse_pdf(
    data: bytes,
    *,
    filename: str | None = None,
    page_numbers: set[int] | None = None,
    ocr_enabled: bool = False,
    on_page: Callable[[int, int], None] | None = None,
) -> ParseResult:
    """回退路径：原生 PDF（best-effort，见 ADR-0014 的代价说明）。"""
    from app.ingest.pdf_tables import extract_pages

    if on_page is not None:
        result = extract_pages(
            data,
            filename=filename,
            page_numbers=page_numbers,
            ocr_enabled=ocr_enabled,
            on_page=on_page,
        )
    else:
        result = (
            extract_pages(
                data,
                filename=filename,
                page_numbers=page_numbers,
                ocr_enabled=True,
            )
            if ocr_enabled
            else (
                extract_pages(data, filename=filename, page_numbers=page_numbers)
                if page_numbers is not None
                else extract_pages(data, filename=filename)
            )
        )
    # 质量闸门必须与主路径同样生效。`find_tables` 的失败是**静默的**
    # （34 列碎表与好数据在结果上长得一样），ADR-0014 因此要求"任何抽取结果
    # 必须携带质量标志"。漏掉这一步的后果不是"少个字段"：`TableData.quality`
    # 会停在默认值（`numeric_ratio=0.0`、`is_rectangular=True`），
    # 于是"闸门没跑"与"全部低质量"在数据上完全无法区分 —— 实测踩到过。
    for page in result.pages:
        for index, table in enumerate(page.tables):
            page.tables[index] = _enrich_table(table)
    # 与主路径同一套规则（TODO 5.6）：PDF 的单位声明同样常在表格网格之外。
    # PDF 的 ordinal 是文档级连续序号、表格区域与表格按同一迭代顺序产出，
    # 因此 `apply_unit_inheritance` 的 ordinal 对齐在这里同样成立。
    apply_unit_inheritance(result.tables, result.blocks)
    from app.ingest.continuations import merge_continuations

    merge_continuations(result)
    for table in result.tables:
        restore_wrapped_income_labels(table)
    from app.ingest.pdf_demote import restore_pdf_text

    restore_pdf_text(result, data)
    return result


def parse_document(
    data: bytes,
    *,
    filename: str | None = None,
    ocr_enabled: bool = False,
    on_page: Callable[[int, int], None] | None = None,
) -> ParseResult:
    """文档解析入口。按内容判定来源，走对应路径。"""
    kind = detect_source_kind(data, filename)
    if kind is SourceKind.HTML_FILING:
        return parse_html_filing(data, filename=filename)
    if kind is SourceKind.NATIVE_PDF:
        if on_page is not None:
            return parse_pdf(data, filename=filename, ocr_enabled=ocr_enabled, on_page=on_page)
        return (
            parse_pdf(data, filename=filename, ocr_enabled=True)
            if ocr_enabled
            else parse_pdf(data, filename=filename)
        )

    # extractor 留空（NULL）：来源未知时写 html_table 是在撒谎，
    # documents.extractor 可空正是为这种情况准备的
    result = ParseResult(source_kind=SourceKind.UNKNOWN)
    result.warnings.append(
        f"无法判定来源类型（filename={filename!r}）："
        "既不含 <table 结构，也不是 PDF。请显式指定来源类型。"
    )
    return result


def _strip_tags(html: str) -> str:
    """粗粒度去标签，只用于给 HTML 源提供一份可检索的纯文本。

    三步顺序有讲究：script/style 整块删除 → 注释删除 → 其余标签删除 →
    **实体解码**。实体必须最后做：`&lt;script&gt;` 解码后会变成文本形式的
    "<script>"，但我们不再做二次解析，留在纯文本里是安全的；
    反过来先解码则注释/标签判定会被实体污染。

    刻意不引入 BeautifulSoup/lxml：实测 stdlib 解析 1.4~13MB 申报文件在
    0.2~2.5s，够用；而每多一个依赖就多一份维护与许可成本（ADR-0008 已有一例）。
    """
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<!--.*?-->", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    # 实体解码（&amp; &nbsp; &#37; ...）：这段文本进切片与检索，
    # 带着 "&amp;" 的 "AT&amp;T" 会永远匹配不到 "AT&T"
    return html_unescape(text)


__all__ = [
    "detect_source_kind",
    "parse_document",
    "parse_html_filing",
    "parse_pdf",
]
