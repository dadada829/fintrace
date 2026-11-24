"""Version-bound PDF bytes under the current product document grant."""

from __future__ import annotations

import hashlib
import re
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from starlette.responses import JSONResponse, Response

from app.api.envelope import make_router
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.diligence.source_reader import MAX_SOURCE_BYTES, parse_range
from app.errors import ValidationError
from app.errors.codes import ErrorCode
from app.ingest.models import SourceKind
from app.observability.logging import get_logger

router = make_router(tags=["upload-product"])
_logger = get_logger(__name__)
_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
_SHA256 = re.compile(r"[0-9a-f]{64}")
_BYTE_RANGE = re.compile(r"bytes=([0-9]+-[0-9]*|-[0-9]+)", re.IGNORECASE)


def _error(
    request: Request, status: int, code: str, message: str, *, content_range: str | None = None
) -> Response:
    headers = dict(_HEADERS)
    if content_range is not None:
        headers["Content-Range"] = content_range
    response = JSONResponse(
        {
            "code": code,
            "message": message,
            "data": None,
            "trace_id": getattr(request.state, "trace_id", None),
        },
        status_code=status,
        headers=headers,
    )
    if request.method == "HEAD":
        response.body = b""
    return response


@router.get(
    "/product-documents/{doc_id}/source-pdf",
    response_class=Response,
    summary="读取当前授权范围内的指定版本 PDF",
)
@router.head("/product-documents/{doc_id}/source-pdf", response_class=Response)
async def source_pdf(request: Request, doc_id: str) -> Response:
    principal = getattr(request.state, "product_principal", None)
    trace_id = getattr(request.state, "trace_id", None)

    def unavailable(reason: str) -> Response:
        _logger.info(
            "product_pdf_unavailable",
            extra={
                "principal": principal,
                "doc_id": doc_id,
                "reason": reason,
                "trace_id": trace_id,
            },
        )
        return _error(request, 404, ErrorCode.NOT_FOUND, "来源 PDF 不可用")

    try:
        identifier = UUID(doc_id)
    except ValueError:
        return _error(request, 404, ErrorCode.NOT_FOUND, "来源 PDF 不可用")
    if not principal or identifier not in request.state.allowed_doc_ids:
        return unavailable("not_authorized")
    if not request.app.state.config.file.answer_presentation.v2_enabled:
        return unavailable("disabled")
    expected = request.query_params.getlist("sha256")
    if len(expected) != 1 or not _SHA256.fullmatch(expected[0]):
        return _error(request, 422, ErrorCode.VALIDATION_ERROR, "需要有效的原件 SHA-256")
    sha256 = expected[0]
    async with request.app.state.ingest.factory() as db:
        document = await db.get(Document, identifier)
        if document is None:
            return unavailable("document_missing")
        if document.file_hash != sha256:
            return unavailable("registered_hash_mismatch")
        if document.source_kind not in {SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF}:
            return unavailable("not_pdf")
        if document.byte_size > MAX_SOURCE_BYTES:
            return unavailable("source_too_large")
        data = await db.scalar(
            select(IngestJob.source_data)
            .where(
                IngestJob.doc_id == identifier,
                IngestJob.file_hash == sha256,
                IngestJob.status == JobStatus.SUCCEEDED,
                IngestJob.source_data.is_not(None),
            )
            .order_by(IngestJob.finished_at.desc(), IngestJob.job_id)
            .limit(1)
        )
    if data is None:
        return unavailable("source_missing")
    raw = bytes(data)
    if len(raw) > MAX_SOURCE_BYTES:
        return unavailable("source_too_large")
    if hashlib.sha256(raw).hexdigest() != sha256:
        return unavailable("source_hash_mismatch")
    if not raw.startswith(b"%PDF-"):
        return unavailable("not_pdf")

    etag = f'"{sha256}"'
    headers = {**_HEADERS, "Accept-Ranges": "bytes", "ETag": etag}
    range_header = request.headers.get("Range")
    if_range = request.headers.get("If-Range")
    if request.method == "HEAD":
        return Response(
            media_type="application/pdf", headers={**headers, "Content-Length": str(len(raw))}
        )
    if range_header is None or (if_range is not None and if_range != etag):
        return Response(raw, media_type="application/pdf", headers=headers)
    try:
        if len(request.headers.getlist("Range")) != 1 or not _BYTE_RANGE.fullmatch(range_header):
            raise ValidationError("只支持单段字节范围")
        span = parse_range(range_header, len(raw), max_bytes=MAX_SOURCE_BYTES)
    except ValidationError:
        return _error(
            request,
            416,
            ErrorCode.VALIDATION_ERROR,
            "字节范围不可用",
            content_range=f"bytes */{len(raw)}",
        )
    if span is None:
        raise RuntimeError("Range must resolve to a byte span")
    start, end = span
    return Response(
        raw[start : end + 1],
        status_code=206,
        media_type="application/pdf",
        headers={**headers, "Content-Range": f"bytes {start}-{end}/{len(raw)}"},
    )
