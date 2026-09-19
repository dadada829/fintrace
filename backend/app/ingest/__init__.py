"""文档摄取层（P1）。

对外只暴露本包的结构与 `parse_document`，**不泄漏 pymupdf / HTMLParser 的类型**
（ADR-0008 的可替换接口约定）。

两条抽取路径见 [ADR-0014](../../../docs/adr/0014-structured-table-extraction-first.md)：
- 主路径：结构化申报源（HTML）→ `html_tables.extract_tables`
- 回退：原生 PDF → `pdf_tables.extract_pages`（best-effort）

最常用的入口：

    from app.ingest import parse_document

    result = parse_document(data, filename="aapl-10k.htm")
    for table in result.tables:
        if table.quality.is_low_quality:
            continue  # 低质量表照常入库，但不参与指标抽取
        print(table.statement_kind, table.n_rows, table.n_cols)
"""

from __future__ import annotations

from app.ingest.models import (
    MIN_NUMERIC_RATIO,
    BBox,
    BlockData,
    CellKind,
    Extractor,
    ExtractQuality,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.parser import (
    detect_source_kind,
    parse_document,
    parse_html_filing,
    parse_pdf,
)

__all__ = [
    "MIN_NUMERIC_RATIO",
    "BBox",
    "BlockData",
    "CellKind",
    "ExtractQuality",
    "Extractor",
    "PageData",
    "ParseResult",
    "SourceKind",
    "StatementKind",
    "TableData",
    "detect_source_kind",
    "parse_document",
    "parse_html_filing",
    "parse_pdf",
]
