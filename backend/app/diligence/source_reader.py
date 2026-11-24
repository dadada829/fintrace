"""已授权报告的来源原件与安全文本读取。

边界：

- 原件按 `doc_id + file_sha256` 固定；不能通过任意路径、URL 或同名文档替换。
- 原字节只从受管摄取记录 `ingest_jobs.source_data` 读取；缺失返回受控失败，
  不临时去另一个库找“同名文档”。
- 原始 HTML 不以可执行内容返回；PDF 以原字节返回给浏览器阅读器，HTML 走
  `text/plain` 下载或 `/text` 的安全块文本。
- Range 只支持单段且有上限；多段/越界/超大请求受控失败，不截断冒充成功。
"""

from __future__ import annotations

import hashlib
import re
import uuid
from typing import Any, Literal

import pymupdf
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    SourceBlockView,
    SourceCellView,
    SourceHtmlView,
    SourceNarrativeTargetView,
    SourceParagraphView,
    SourcePdfPageView,
    SourcePdfTargetView,
    SourcePdfView,
    SourceTableTargetView,
    SourceTableView,
    SourceTextView,
)
from app.db.models.ingest import Block, Document, Table, TableCell
from app.db.models.jobs import IngestJob
from app.diligence import report_reader
from app.errors import (
    NotFoundError,
    PayloadTooLargeError,
    RunStateConflictError,
    ValidationError,
)
from app.gating.identity import Permission, Principal
from app.ingest.models import CellKind, SourceKind

MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_RANGE_BYTES = 8 * 1024 * 1024
MAX_SOURCE_TEXT_BLOCKS = 200
MAX_SOURCE_TEXT_BYTES = 1_048_576
MAX_SOURCE_TABLE_CELLS = 50_000
MAX_SOURCE_HTML_BYTES = 2_000_000
MAX_SOURCE_PARAGRAPH_BLOCKS = 21
PARAGRAPH_CONTEXT = 3


async def authorize_source_document(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID, doc_id: uuid.UUID
) -> Document:
    """来源必须同时满足：报告 read 授权、来源读取权限、报告确实引用该 doc。"""
    principal.require(Permission.READ_SOURCE)
    document = await report_reader.report_document(session, principal, run_id)
    report = document.payload.get("report")
    if not isinstance(report, dict):
        raise RunStateConflictError("已发布报告缺少 report 对象")
    scope_docs = {
        str(item.get("doc_id")): item
        for item in (report.get("analysis_scope") or {}).get("documents", [])
        if isinstance(item, dict)
    }
    scoped = scope_docs.get(str(doc_id))
    if scoped is None:
        raise NotFoundError(
            "来源不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "doc_id": str(doc_id)},
        )
    hashes: set[str] = set()
    for citation in report.get("citations", []):
        source = citation.get("source") if isinstance(citation, dict) else None
        if not isinstance(source, dict) or str(source.get("doc_id")) != str(doc_id):
            continue
        file_hash = source.get("file_sha256")
        if isinstance(file_hash, str):
            hashes.add(file_hash)
    if not hashes:
        raise NotFoundError(
            "来源不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "doc_id": str(doc_id)},
        )
    doc = await session.get(Document, doc_id)
    if doc is None:
        raise NotFoundError("来源不存在", details={"doc_id": str(doc_id)})
    if doc.file_hash != scoped.get("file_sha256") or doc.version != int(scoped.get("version", 0)):
        raise RunStateConflictError(
            "来源文档身份或版本与报告登记不一致",
            details={"doc_id": str(doc_id)},
        )
    if doc.file_hash not in hashes:
        raise RunStateConflictError(
            "来源文档哈希与报告引用不一致",
            details={"doc_id": str(doc_id), "document_hash": doc.file_hash},
        )
    return doc


async def load_source_bytes(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID, doc_id: uuid.UUID
) -> tuple[Document, bytes]:
    doc = await authorize_source_document(session, principal, run_id, doc_id)
    data = await session.scalar(
        select(IngestJob.source_data)
        .where(IngestJob.doc_id == doc_id, IngestJob.source_data.is_not(None))
        .order_by(IngestJob.created_at.desc())
        .limit(1)
    )
    if data is None:
        raise NotFoundError(
            "来源原件不可用",
            details={"doc_id": str(doc_id), "reason": "source_unavailable"},
        )
    raw = bytes(data)
    if len(raw) > MAX_SOURCE_BYTES:
        raise PayloadTooLargeError(
            "来源原件超过单次读取上限",
            details={"bytes": len(raw), "max_bytes": MAX_SOURCE_BYTES},
        )
    if hashlib.sha256(raw).hexdigest() != doc.file_hash:
        raise RunStateConflictError(
            "来源原件摘要与登记不一致",
            details={"doc_id": str(doc_id)},
        )
    return doc, raw


def parse_range(
    header: str | None, size: int, *, max_bytes: int = MAX_SOURCE_RANGE_BYTES
) -> tuple[int, int] | None:
    """解析单段 `Range`；返回闭区间 [start, end]；无 Range 返回 None。"""
    if header is None:
        return None
    if not header.lower().startswith("bytes="):
        raise ValidationError("Range 只支持 bytes 单位")
    spec = header[len("bytes=") :].strip()
    if not spec or "," in spec:
        raise ValidationError("只支持单段 Range")
    start_text, separator, end_text = spec.partition("-")
    if separator != "-":
        raise ValidationError("Range 格式非法")
    try:
        if start_text == "":
            suffix = int(end_text)
            if suffix <= 0 or size <= 0:
                raise ValidationError("Range 后缀非法")
            start, end = max(0, size - suffix), size - 1
        else:
            start = int(start_text)
            end = size - 1 if end_text == "" else int(end_text)
    except ValueError as exc:
        raise ValidationError("Range 起止必须为整数") from exc
    if start < 0 or end < start or size <= 0 or start >= size:
        raise ValidationError(
            "Range 超出原件范围", details={"start": start, "end": end, "size": size}
        )
    end = min(end, size - 1)
    if end - start + 1 > max_bytes:
        raise PayloadTooLargeError(
            "Range 超过单次读取上限",
            details={"requested": end - start + 1, "max_bytes": max_bytes},
        )
    return start, end


def source_filename(doc: Document) -> str:
    raw = doc.filename or f"source-{doc.file_hash[:12]}.bin"
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("._") or f"source-{doc.file_hash[:12]}"
    return safe[:180]


def source_content_type(doc: Document) -> str:
    if doc.source_kind in (SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF):
        return "application/pdf"
    if doc.source_kind == SourceKind.HTML_FILING:
        # 原 HTML 不按可执行文档返回；前端用 /text 的安全块文本阅读。
        return "text/plain; charset=utf-8"
    return "application/octet-stream"


def source_disposition(doc: Document) -> Literal["inline", "attachment"]:
    return (
        "inline"
        if doc.source_kind in (SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF)
        else "attachment"
    )


async def source_text(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    *,
    offset: int,
    limit: int,
) -> SourceTextView:
    doc = await authorize_source_document(session, principal, run_id, doc_id)
    if not 1 <= limit <= MAX_SOURCE_TEXT_BLOCKS:
        raise ValidationError(
            "文本块分页大小超出上限", details={"max_limit": MAX_SOURCE_TEXT_BLOCKS}
        )
    total = await session.scalar(
        select(func.count())
        .select_from(Block)
        .where(Block.doc_id == doc_id, Block.text.is_not(None))
    )
    rows = list(
        (
            await session.scalars(
                select(Block)
                .where(Block.doc_id == doc_id, Block.text.is_not(None))
                .order_by(Block.order_index)
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    view = SourceTextView(
        run_id=run_id,
        doc_id=doc_id,
        file_sha256=doc.file_hash,
        filename=doc.filename,
        source_kind=doc.source_kind.value,
        page_count=doc.page_count,
        total_blocks=int(total or 0),
        offset=offset,
        limit=limit,
        truncated=offset + len(rows) < int(total or 0),
        blocks=[
            SourceBlockView(
                block_id=row.block_id,
                order_index=row.order_index,
                page_no=row.page_no,
                block_type=row.block_type.value,
                bbox=row.bbox,
                source_anchor=row.source_anchor,
                text=row.text or "",
            )
            for row in rows
        ],
    )
    if len(view.model_dump_json().encode("utf-8")) > MAX_SOURCE_TEXT_BYTES:
        raise PayloadTooLargeError(
            "来源文本页超过单次上限，请缩小分页范围",
            details={"max_bytes": MAX_SOURCE_TEXT_BYTES},
        )
    return view


def _utf16_length(text: str) -> int:
    """Python 字符索引 → 浏览器 UTF-16 码元数；代理对按 2 计。"""
    return len(text.encode("utf-16-le")) // 2


def _row_label(cells: list[TableCell], target: TableCell) -> str | None:
    for cell in sorted(cells, key=lambda item: item.col_idx):
        if cell.row_idx != target.row_idx:
            continue
        if cell.col_idx >= target.col_idx:
            break
        if cell.value_type is CellKind.COVERED:
            continue
        text = (cell.raw_text or "").strip()
        if text:
            return text
    return None


def _column_header(cells: list[TableCell], target: TableCell) -> str | None:
    candidates = [
        cell
        for cell in cells
        if cell.is_header
        and cell.col_idx <= target.col_idx < cell.col_idx + cell.col_span
        and (cell.raw_text or "").strip()
    ]
    if not candidates:
        return None
    specific = min(candidates, key=lambda cell: (cell.col_span, -cell.row_idx))
    return (specific.raw_text or "").strip() or None


def _table_view(table: Table, cells: list[TableCell]) -> SourceTableView:
    visible = [cell for cell in cells if cell.value_type is not CellKind.COVERED]
    return SourceTableView(
        table_id=table.table_id,
        ordinal=table.ordinal,
        title=table.title,
        n_rows=table.n_rows,
        n_cols=table.n_cols,
        header_rows=table.header_rows,
        unit=table.unit,
        scale=table.scale,
        currency=table.currency,
        period_hint=table.period_hint,
        statement_kind=str(table.statement_kind),
        cells=[
            SourceCellView(
                cell_id=cell.cell_id,
                row=cell.row_idx,
                col=cell.col_idx,
                row_span=cell.row_span,
                col_span=cell.col_span,
                text=cell.raw_text or "",
                header_path=list(cell.header_path or []),
                is_header=cell.is_header,
                value_type=str(cell.value_type),
            )
            for cell in visible
        ],
    )


def _paragraph_views(
    blocks: list[Block],
    target_ids: set[uuid.UUID],
    *,
    start: int,
    end: int,
) -> list[SourceParagraphView]:
    """目标块及其相邻段落；偏移同时给出 UTF-16 高亮范围。"""
    target_blocks = [block for block in blocks if block.block_id in target_ids]
    if not target_blocks:
        return []
    indices = [index for index, block in enumerate(blocks) if block.block_id in target_ids]
    first, last = min(indices), max(indices)
    window = blocks[max(0, first - PARAGRAPH_CONTEXT) : last + PARAGRAPH_CONTEXT + 1]
    joined = "\n".join(block.text or "" for block in target_blocks)
    if not 0 <= start < end <= len(joined):
        return []
    offset = 0
    target_offsets: dict[uuid.UUID, tuple[int, int]] = {}
    for block in target_blocks:
        text = block.text or ""
        block_start, block_end = offset, offset + len(text)
        overlap_start = max(start, block_start)
        overlap_end = min(end, block_end)
        if overlap_end > overlap_start:
            target_offsets[block.block_id] = (
                _utf16_length(text[: overlap_start - block_start]),
                _utf16_length(text[: overlap_end - block_start]),
            )
        offset = block_end + 1
    result: list[SourceParagraphView] = []
    for block in window:
        highlight = target_offsets.get(block.block_id)
        result.append(
            SourceParagraphView(
                block_id=block.block_id,
                order_index=block.order_index,
                page_no=block.page_no,
                block_type=str(block.block_type),
                source_anchor=block.source_anchor,
                text=block.text or "",
                is_target=block.block_id in target_ids,
                highlight_start_utf16=highlight[0] if highlight else None,
                highlight_end_utf16=highlight[1] if highlight else None,
            )
        )
    return result


def _pdf_page_view(page: Any, page_no: int) -> SourcePdfPageView:
    crop = page.cropbox
    return SourcePdfPageView(
        page_no=page_no,
        width=float(crop.width),
        height=float(crop.height),
        rotation=int(page.rotation),
        cropbox=[float(value) for value in page.cropbox],
        mediabox=[float(value) for value in page.mediabox],
    )


async def source_pdf(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    *,
    citation_no: int,
) -> SourcePdfView:
    """按报告引用返回 PDF 页级/区域定位。

    坐标契约：`bbox` 以**未旋转 CropBox 左上角**为原点，x 向右、y 向下，单位 PDF
    point；页面 `/Rotate` 不改变该 bbox，由前端通过 PDF.js viewport 统一旋转。
    `cropbox`/`mediabox` 是 PyMuPDF 的 top-left/y-down 表示，不能把 `cropbox[3]`
    直接当作 PDF.js 的纵向基准（CropBox 上下不对称时会整体偏移）。

    只有引用自身或冻结块区域可证明时才返回 bbox；缺失或越界分别页级降级/受控失败。
    """
    principal.require(Permission.READ_SOURCE)
    report_document = await report_reader.report_document(session, principal, run_id)
    report = report_document.payload.get("report")
    if not isinstance(report, dict):
        raise RunStateConflictError("已发布报告缺少 report 对象")
    citations = report.get("citations")
    if not isinstance(citations, list) or not 1 <= citation_no <= len(citations):
        raise NotFoundError(
            "引用不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "citation_no": citation_no},
        )
    citation = citations[citation_no - 1]
    source = citation.get("source") if isinstance(citation, dict) else None
    if not isinstance(source, dict) or str(source.get("doc_id")) != str(doc_id):
        raise NotFoundError("来源不属于该引用的报告文档")
    scope_doc = next(
        (
            item
            for item in (report.get("analysis_scope") or {}).get("documents", [])
            if isinstance(item, dict) and str(item.get("doc_id")) == str(doc_id)
        ),
        None,
    )
    if scope_doc is None:
        raise NotFoundError("来源不属于该 run 的已发布报告")
    document, raw = await load_source_bytes(session, principal, run_id, doc_id)
    if document.source_kind not in {SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF}:
        raise ValidationError("F1c 只支持 PDF 来源；HTML 来源请使用 HTML 阅读接口")
    if document.file_hash != scope_doc.get("file_sha256") or document.version != int(
        scope_doc.get("version", 0)
    ):
        raise RunStateConflictError("来源文档身份或版本与报告登记不一致")

    pdf = pymupdf.open(stream=raw, filetype="pdf")
    try:
        page_count = pdf.page_count
        page_no = source.get("page")
        if not isinstance(page_no, int) or not 1 <= page_no <= page_count:
            if source.get("kind") == "narrative":
                block_ids = [uuid.UUID(str(value)) for value in source.get("block_ids", [])]
                blocks = list(
                    (
                        await session.scalars(
                            select(Block).where(
                                Block.doc_id == doc_id, Block.block_id.in_(block_ids)
                            )
                        )
                    ).all()
                )
                pages = {block.page_no for block in blocks if block.page_no is not None}
                page_no = next(iter(pages), None) if len(pages) == 1 else None
            if not isinstance(page_no, int) or not 1 <= page_no <= page_count:
                raise ValidationError("PDF 引用缺少有效页码，无法定位")

        page = pdf[page_no - 1]
        page_view = _pdf_page_view(page, page_no)
        target = await _pdf_target(session, source, doc_id, page_view)
        notes: list[str] = []
        if target.precision == "page":
            notes.append("该引用只有页码，暂无精确区域；未用相似文本搜索代替坐标。")
        view = SourcePdfView(
            run_id=run_id,
            report_key=report_document.report_key,
            report_artifact_id=report_document.artifact_id,
            report_published_sha256=report_document.published_sha256,
            report_bytes_sha256=report_document.bytes_sha256,
            doc_id=doc_id,
            file_sha256=document.file_hash,
            filename=document.filename,
            source_kind=document.source_kind.value,
            citation_no=citation_no,
            citation_id=uuid.UUID(str(citation["citation_id"])),
            supports=str(citation.get("supports") or ""),
            page_count=page_count,
            page=page_view,
            target=target,
            notes=notes,
        )
    finally:
        pdf.close()
    return view


def _bbox(value: object) -> list[float] | None:
    if not isinstance(value, list) or len(value) != 4:
        return None
    try:
        numbers = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    x0, y0, x1, y1 = numbers
    if not all(number == number and abs(number) != float("inf") for number in numbers):
        return None
    if x0 >= x1 or y0 >= y1:
        return None
    return numbers


def _validate_bbox(value: object, page: SourcePdfPageView) -> list[float]:
    box = _bbox(value)
    if box is None:
        raise ValidationError("PDF 坐标缺失或格式无效")
    x0, y0, x1, y1 = box
    if x0 < -0.5 or y0 < -0.5 or x1 > page.width + 0.5 or y1 > page.height + 0.5:
        raise ValidationError("PDF 目标区域超出页面边界")
    return [max(0.0, x0), max(0.0, y0), min(page.width, x1), min(page.height, y1)]


async def _pdf_target(
    session: AsyncSession,
    source: dict[str, Any],
    doc_id: uuid.UUID,
    page: SourcePdfPageView,
) -> SourcePdfTargetView:
    raw_text = str(source.get("raw_text") or "")
    if source.get("kind") == "table_cell":
        box = source.get("bbox")
        if box is None:
            return SourcePdfTargetView(
                kind="table_cell",
                page_no=page.page_no,
                raw_text=raw_text,
                precision="page",
                bbox_source="none",
            )
        return SourcePdfTargetView(
            kind="table_cell",
            page_no=page.page_no,
            bbox=_validate_bbox(box, page),
            raw_text=raw_text,
            precision="region",
            bbox_source="citation",
        )
    if source.get("kind") == "narrative":
        block_ids = [uuid.UUID(str(value)) for value in source.get("block_ids", [])]
        blocks = (
            list(
                (
                    await session.scalars(
                        select(Block).where(Block.doc_id == doc_id, Block.block_id.in_(block_ids))
                    )
                ).all()
            )
            if block_ids
            else []
        )
        if len(blocks) != len(block_ids):
            raise NotFoundError("报告引用的 PDF 段落块不存在")
        boxes = [
            box
            for block in blocks
            if block.page_no == page.page_no
            if (box := _bbox(block.bbox)) is not None
        ]
        if len(boxes) == len(blocks) and boxes:
            union = [
                min(box[0] for box in boxes),
                min(box[1] for box in boxes),
                max(box[2] for box in boxes),
                max(box[3] for box in boxes),
            ]
            return SourcePdfTargetView(
                kind="narrative",
                page_no=page.page_no,
                bbox=_validate_bbox(union, page),
                raw_text=raw_text,
                precision="region",
                bbox_source="block",
            )
        return SourcePdfTargetView(
            kind="narrative",
            page_no=page.page_no,
            raw_text=raw_text,
            precision="page",
            bbox_source="none",
        )
    raise ValidationError("引用来源类型不在 F1c 支持范围")


async def source_html(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    *,
    citation_no: int,
) -> SourceHtmlView:
    """按报告引用序号返回 HTML 安全阅读表示及精确目标。

    `citation_no` 是报告内 1 起的引用序号；服务端从该报告的不可变 payload 取引用，
    不信任客户端另传 cell/block 坐标。原始 HTML 不返回，前端只消费结构化 JSON。
    """
    principal.require(Permission.READ_SOURCE)
    document = await report_reader.report_document(session, principal, run_id)
    report = document.payload.get("report")
    if not isinstance(report, dict):
        raise RunStateConflictError("已发布报告缺少 report 对象")
    citations = report.get("citations")
    if not isinstance(citations, list) or not 1 <= citation_no <= len(citations):
        raise NotFoundError(
            "引用不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "citation_no": citation_no},
        )
    citation = citations[citation_no - 1]
    source = citation.get("source") if isinstance(citation, dict) else None
    if not isinstance(source, dict) or str(source.get("doc_id")) != str(doc_id):
        raise NotFoundError(
            "来源不属于该引用的报告文档",
            details={"run_id": str(run_id), "citation_no": citation_no},
        )
    file_hash = source.get("file_sha256")
    if not isinstance(file_hash, str):
        raise RunStateConflictError("报告引用缺少来源摘要")
    doc = await session.get(Document, doc_id)
    if doc is None:
        raise NotFoundError("来源不存在", details={"doc_id": str(doc_id)})
    scope_doc = next(
        (
            item
            for item in (report.get("analysis_scope") or {}).get("documents", [])
            if isinstance(item, dict) and str(item.get("doc_id")) == str(doc_id)
        ),
        None,
    )
    if (
        scope_doc is None
        or doc.file_hash != scope_doc.get("file_sha256")
        or doc.version != int(scope_doc.get("version", 0))
    ):
        raise RunStateConflictError("来源文档身份或版本与报告登记不一致")
    if doc.file_hash != file_hash:
        raise RunStateConflictError("来源文档哈希与报告引用不一致")
    if doc.source_kind is not SourceKind.HTML_FILING:
        raise ValidationError("F1b 只支持 HTML 来源精确定位；PDF 定位属 F1c")
    citation_id = uuid.UUID(str(citation["citation_id"]))
    supports = str(citation.get("supports") or "")

    if source.get("kind") in {"table_cell", "html_text"}:
        table_id = uuid.UUID(str(source["table_id"]))
        table = await session.get(Table, table_id)
        if table is None or table.doc_id != doc_id:
            raise NotFoundError("报告引用的来源表不存在")
        if table.ordinal != int(source["table_ordinal"]):
            raise RunStateConflictError("来源表序号与报告引用不一致")
        cell_id = uuid.UUID(str(source["cell_id"]))
        target_cell = await session.get(TableCell, cell_id)
        if target_cell is None or target_cell.table_id != table_id:
            raise NotFoundError("报告引用的来源单元格不存在")
        if (target_cell.row_idx, target_cell.col_idx) != (
            int(source["row"]),
            int(source["col"]),
        ):
            raise RunStateConflictError("来源单元格坐标与报告引用不一致")
        if target_cell.value_type is CellKind.COVERED:
            raise RunStateConflictError("引用定位到被合并覆盖的格，无法安全高亮")
        locator = None
        if source["kind"] == "html_text":
            from app.facts.committer import _load_note_tables
            from app.facts.note_fees_esef_text import text_source_anchor
            from app.facts.note_semantics import qualify_note

            restored = await _load_note_tables(session, doc_id, {table.ordinal})
            note_table = restored.get(table.ordinal)
            if note_table is None:
                raise RunStateConflictError("定位文本缺少持久原文")
            value, _ = qualify_note(
                note_table, target_cell.row_idx, target_cell.col_idx, source_hash=file_hash
            )
            locator = (
                text_source_anchor(
                    note_table,
                    target_cell.row_idx,
                    target_cell.col_idx,
                )
                if value is not None
                else None
            )
            if (
                locator is None
                or source.get("text_locator") != locator
                or target_cell.raw_text != source.get("raw_text")
                or locator["row_text"][locator["start"] : locator["end"]] != target_cell.raw_text
            ):
                raise RunStateConflictError("定位文本的原始节点或金额区间与报告引用不一致")
        cells = list(
            (
                await session.scalars(
                    select(TableCell)
                    .where(TableCell.table_id == table_id)
                    .order_by(TableCell.row_idx, TableCell.col_idx)
                )
            ).all()
        )
        if len(cells) > MAX_SOURCE_TABLE_CELLS:
            raise PayloadTooLargeError(
                "来源表格超过单表阅读上限，未生成近似定位",
                details={"cells": len(cells), "max_cells": MAX_SOURCE_TABLE_CELLS},
            )
        target: SourceTableTargetView | SourceNarrativeTargetView = SourceTableTargetView(
            kind=source["kind"],
            text_locator=locator,
            table_id=table_id,
            table_ordinal=table.ordinal,
            row=target_cell.row_idx,
            col=target_cell.col_idx,
            cell_id=target_cell.cell_id,
            raw_text=target_cell.raw_text or "",
            header_path=list(target_cell.header_path or []),
            row_label=_row_label(cells, target_cell),
            column_header=_column_header(cells, target_cell),
        )
        view = SourceHtmlView(
            run_id=run_id,
            report_key=document.report_key,
            report_artifact_id=document.artifact_id,
            report_published_sha256=document.published_sha256,
            report_bytes_sha256=document.bytes_sha256,
            doc_id=doc_id,
            file_sha256=doc.file_hash,
            filename=doc.filename,
            source_kind=doc.source_kind.value,
            citation_no=citation_no,
            citation_id=citation_id,
            supports=supports,
            target=target,
            table=_table_view(table, cells),
        )
    elif source.get("kind") == "narrative":
        block_ids = [uuid.UUID(str(value)) for value in source.get("block_ids", [])]
        target_blocks = (
            list(
                (
                    await session.scalars(
                        select(Block)
                        .where(Block.doc_id == doc_id, Block.block_id.in_(block_ids))
                        .order_by(Block.order_index)
                    )
                ).all()
            )
            if block_ids
            else []
        )
        if len(target_blocks) != len(block_ids):
            raise NotFoundError("报告引用的段落块不存在")
        joined = "\n".join(block.text or "" for block in target_blocks)
        start, end = int(source.get("start", 0)), int(source.get("end", 0))
        raw_text = str(source.get("raw_text") or "")
        if not 0 <= start < end <= len(joined) or joined[start:end] != raw_text:
            raise RunStateConflictError("段落字符范围与冻结原文不一致，未做近似定位")
        all_blocks = list(
            (
                await session.scalars(
                    select(Block)
                    .where(Block.doc_id == doc_id, Block.text.is_not(None))
                    .order_by(Block.order_index)
                )
            ).all()
        )
        paragraphs = _paragraph_views(
            all_blocks, {block.block_id for block in target_blocks}, start=start, end=end
        )
        if not any(item.is_target for item in paragraphs):
            raise RunStateConflictError("段落块无法建立稳定映射")
        target = SourceNarrativeTargetView(
            block_ids=[block.block_id for block in target_blocks],
            start=start,
            end=end,
            raw_text=raw_text,
            page=target_blocks[0].page_no,
            source_anchor=target_blocks[0].source_anchor,
        )
        view = SourceHtmlView(
            run_id=run_id,
            report_key=document.report_key,
            report_artifact_id=document.artifact_id,
            report_published_sha256=document.published_sha256,
            report_bytes_sha256=document.bytes_sha256,
            doc_id=doc_id,
            file_sha256=doc.file_hash,
            filename=doc.filename,
            source_kind=doc.source_kind.value,
            citation_no=citation_no,
            citation_id=citation_id,
            supports=supports,
            target=target,
            paragraphs=paragraphs[:MAX_SOURCE_PARAGRAPH_BLOCKS],
        )
    else:
        raise ValidationError("引用来源类型不在 F1b 支持范围")

    if len(view.model_dump_json().encode("utf-8")) > MAX_SOURCE_HTML_BYTES:
        raise PayloadTooLargeError(
            "来源阅读表示超过单次上限，未截断冒充完整内容",
            details={"max_bytes": MAX_SOURCE_HTML_BYTES},
        )
    return view


__all__ = [
    "MAX_SOURCE_BYTES",
    "MAX_SOURCE_HTML_BYTES",
    "MAX_SOURCE_PARAGRAPH_BLOCKS",
    "MAX_SOURCE_RANGE_BYTES",
    "MAX_SOURCE_TABLE_CELLS",
    "MAX_SOURCE_TEXT_BLOCKS",
    "MAX_SOURCE_TEXT_BYTES",
    "authorize_source_document",
    "load_source_bytes",
    "parse_range",
    "source_content_type",
    "source_disposition",
    "source_filename",
    "source_html",
    "source_pdf",
    "source_text",
]
