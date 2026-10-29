"""P7 原件读取：只允许读取“当前已发布报告引用到”的来源，先鉴权后触碰字节。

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
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.ingest import Block, Document
from app.db.models.jobs import IngestJob
from app.errors import (
    NotFoundError,
    PayloadTooLargeError,
    RunStateConflictError,
    ValidationError,
)
from app.gating.identity import Permission, Principal
from app.ingest.models import SourceKind
from app.p7 import report as report_reader
from app.p7.contracts import SourceBlockView, SourceTextView

MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_RANGE_BYTES = 8 * 1024 * 1024
MAX_SOURCE_TEXT_BLOCKS = 200
MAX_SOURCE_TEXT_BYTES = 1_048_576


async def authorize_source_document(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID, doc_id: uuid.UUID
) -> Document:
    """来源必须同时满足：报告 read 授权、来源读取权限、报告确实引用该 doc。"""
    principal.require(Permission.READ_SOURCE)
    document = await report_reader.report_document(session, principal, run_id)
    report = document.payload.get("report")
    if not isinstance(report, dict):
        raise RunStateConflictError("已发布报告缺少 report 对象")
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


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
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
    if end - start + 1 > MAX_SOURCE_RANGE_BYTES:
        raise PayloadTooLargeError(
            "Range 超过单次读取上限",
            details={"requested": end - start + 1, "max_bytes": MAX_SOURCE_RANGE_BYTES},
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


__all__ = [
    "MAX_SOURCE_BYTES",
    "MAX_SOURCE_RANGE_BYTES",
    "MAX_SOURCE_TEXT_BLOCKS",
    "MAX_SOURCE_TEXT_BYTES",
    "authorize_source_document",
    "load_source_bytes",
    "parse_range",
    "source_content_type",
    "source_disposition",
    "source_filename",
    "source_text",
]
