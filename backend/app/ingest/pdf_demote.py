"""续表合并后降级低质量 PDF 表，并用原页重建受影响布局（ADR-0059）。"""

from __future__ import annotations

from app.ingest.layout import pdf_page_blocks
from app.ingest.models import BlockKind, ParseResult
from app.ingest.pdf_tables import _import_pymupdf
from app.ingest.quality import compute_quality
from app.observability.logging import get_logger

_logger = get_logger("fintrace.ingest")


def restore_pdf_text(result: ParseResult, data: bytes) -> None:
    """只降级最终仍低质量的逻辑表；保留合并后有效的续表和原始 ordinal。

    合并前的表区域已保存为页面 TABLE 块，合并仅重定向其 ordinal。因此重建
    必须从这些块取逐页 bbox，不能使用合并后已移到尾页的 TableData.table_bbox。
    原页重新读布局，避免长期持有整份 PDF 的 span 字典；不修改旧库来源。
    """
    demoted = {}
    for table in result.tables:
        quality = compute_quality(table, anchor_hits=table.quality.anchor_hits)
        if quality.is_low_quality:
            demoted[table.ordinal] = table
            reasons = [r for r in quality.rejection_reasons if r != "source_word_fragment"]
            result.warnings.append(
                f"PDF 低质量表转正文：页{table.pages or [table.page_no]}，"
                f"表{table.ordinal}，抽取器{table.extractor.value}，原因{','.join(reasons)}"
            )
            _logger.info(
                "pdf_table_demoted_to_text",
                extra={
                    "pages": table.pages or [table.page_no],
                    "ordinal": table.ordinal,
                    "extractor": table.extractor.value,
                    "reasons": reasons,
                },
            )
    if not demoted:
        return
    affected = {
        page_no
        for table in demoted.values()
        for page_no in (*table.pages, table.page_no)
        if page_no is not None
    }
    pymupdf = _import_pymupdf()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in result.pages:
            page.tables = [t for t in page.tables if t.ordinal not in demoted]
            if page.page_no not in affected:
                continue
            regions = [
                b
                for b in page.blocks
                if b.block_type is BlockKind.TABLE
                and b.bbox is not None
                and b.source_table_ordinal is not None
                and b.source_table_ordinal not in demoted
            ]
            page.blocks = pdf_page_blocks(
                doc[page.page_no - 1].get_text("dict"),
                [b.bbox for b in regions if b.bbox is not None],
                page_no=page.page_no,
                page_height=page.height or 0,
                table_ordinals=[
                    b.source_table_ordinal for b in regions if b.source_table_ordinal is not None
                ],
                precise_table_text=True,
            )
    result.blocks = []
    for page in result.pages:
        for block in page.blocks:
            block.order_index = len(result.blocks)
            result.blocks.append(block)
