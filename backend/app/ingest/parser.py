"""摄取门面：判定来源 → 走对应抽取路径 → 组装 `ParseResult`。

这是 ADR-0008 要求的"可替换接口层"的入口：业务代码只调 `parse_document()`，
拿到 `ParseResult`，**不接触 pymupdf / HTMLParser 的任何类型**。

## 两条路径（ADR-0014）

```text
结构化申报源（HTML）
    └─→ html_tables.extract_tables           ← 主路径（实测三大表 14~15/15）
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

from pathlib import Path

from app.ingest.header import annotate_headers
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
    detect_period_hint,
    detect_unit_scale,
    normalize_text,
)
from app.ingest.quality import classify_and_score, guess_title, table_text

# 判定"这份内容是不是结构化申报"的最小 HTML 特征。
# 只看是否含 `<table`：实测 SEC 申报必然含大量表格；PDF 二进制不会长这样。
_HTML_SNIFF = (b"<table", b"<TABLE", b"<Table")


def detect_source_kind(data: bytes, filename: str | None = None) -> SourceKind:
    """判定来源类型。

    先看**内容**再看扩展名：扩展名会骗人（`.htm` 里可能只有一张图），
    而内容里的 `<table` 是结构存在的直接证据。
    """
    head = data[:4096]
    if any(sniff in head for sniff in _HTML_SNIFF):
        return SourceKind.HTML_FILING
    if head.startswith(b"%PDF-"):
        return SourceKind.NATIVE_PDF
    # 内容里没有 `<table`（可能只是采样的前 4KB 没覆盖到），退回扩展名判断
    suffix = Path(filename).suffix.lower() if filename else ""
    if suffix in (".htm", ".html"):
        return SourceKind.HTML_FILING
    if suffix == ".pdf":
        return SourceKind.NATIVE_PDF
    return SourceKind.UNKNOWN


def _enrich_table(table: TableData) -> TableData:
    """给单张表补齐分类、质量、表头、口径线索。

    顺序有依赖，不能随手调换：
    1. `classify_and_score`：先定 `statement_kind`（表头探测的**前提**，
       见 header.py 的实测结论 —— 封面页/目录页会被误判成深表头）
    2. `annotate_headers`：只在**已确认是报表**（`statement_kind != other`）的表上
       探测表头。这是实测要求的门控，不是保守：aapl-10k 的目录页在补齐"跳过前导空行"
       之后又会被算成 3 级表头（目录里有页码 = 有数字，能骗过"表头后必须跟数据行"），
       而它必然落在 `other` 里。非报表表因此 `header_rows = 0`、`header_path = NULL`。
    3. 口径线索：单位/期间通常写在标题或表头里，所以在表头定下来之后再识别
    """
    classify_and_score(table)
    if table.statement_kind is not StatementKind.OTHER:
        annotate_headers(table)

    # 单位/期间/币种的线索来源：标题行 + 表头行（实测单位声明在第 1~2 行）
    hint_rows = table.grid[: max(table.header_rows, 1) + 1]
    hint_text = " ".join(cell for row in hint_rows for cell in row if cell)
    unit, scale = detect_unit_scale(hint_text)
    table.unit = unit
    table.scale = scale
    table.currency = detect_currency(hint_text)
    table.period_hint = detect_period_hint(hint_text)
    if table.title is None:
        table.title = guess_title(table)
    return table


def parse_html_filing(data: bytes, *, filename: str | None = None) -> ParseResult:
    """主路径：结构化申报源。"""
    from app.ingest.html_tables import extract_tables

    html = data.decode("utf-8", errors="ignore")
    result = ParseResult(source_kind=SourceKind.HTML_FILING, extractor=Extractor.HTML_TABLE)
    tables = [_enrich_table(t) for t in extract_tables(html)]

    if not tables:
        # 留痕：结构化源里没找到任何数据表 —— 这是"该走回退路径"的信号，
        # 必须让调用方看得见，而不是静默返回空结果
        result.warnings.append("结构化源中未抽取到任何数据表，建议回退到 PDF 路径")

    # HTML 源没有页的概念（版式由浏览器决定），统一挂在一页上，
    # page_no 保持 None 以表明"该来源不支持页级定位"
    page = PageData(page_no=0, text=normalize_text(_strip_tags(html)), tables=tables)
    result.pages.append(page)
    return result


def parse_pdf(data: bytes, *, filename: str | None = None) -> ParseResult:
    """回退路径：原生 PDF（best-effort，见 ADR-0014 的代价说明）。"""
    from app.ingest.pdf_tables import extract_pages

    result = extract_pages(data, filename=filename)
    # 质量闸门必须与主路径同样生效。`find_tables` 的失败是**静默的**
    # （34 列碎表与好数据在结果上长得一样），ADR-0014 因此要求"任何抽取结果
    # 必须携带质量标志"。漏掉这一步的后果不是"少个字段"：`TableData.quality`
    # 会停在默认值（`numeric_ratio=0.0`、`is_rectangular=True`），
    # 于是"闸门没跑"与"全部低质量"在数据上完全无法区分 —— 实测踩到过。
    for page in result.pages:
        for index, table in enumerate(page.tables):
            page.tables[index] = _enrich_table(table)
    return result


def parse_document(data: bytes, *, filename: str | None = None) -> ParseResult:
    """文档解析入口。按内容判定来源，走对应路径。"""
    kind = detect_source_kind(data, filename)
    if kind is SourceKind.HTML_FILING:
        return parse_html_filing(data, filename=filename)
    if kind is SourceKind.NATIVE_PDF:
        return parse_pdf(data, filename=filename)

    result = ParseResult(source_kind=SourceKind.UNKNOWN, extractor=Extractor.HTML_TABLE)
    result.warnings.append(
        f"无法判定来源类型（filename={filename!r}）："
        "既不含 <table 结构，也不是 PDF。请显式指定来源类型。"
    )
    return result


def _strip_tags(html: str) -> str:
    """粗粒度去标签，只用于给 HTML 源提供一份可检索的纯文本。

    刻意不引入 BeautifulSoup/lxml：实测 stdlib 解析 1.4~13MB 申报文件在
    0.2~2.5s，够用；而每多一个依赖就多一份维护与许可成本（ADR-0008 已有一例）。
    """
    import re

    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return text


__all__ = [
    "detect_source_kind",
    "parse_document",
    "parse_html_filing",
    "parse_pdf",
    "table_text",
]
