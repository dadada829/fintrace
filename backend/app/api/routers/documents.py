"""文档上传、摄取任务恢复、持久 SSE 与表格来源查询。"""

from __future__ import annotations

import asyncio
import html
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from anyio import CancelScope
from fastapi import File, Header, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from starlette.responses import StreamingResponse

from app.api.envelope import make_router
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact
from app.db.models.index_jobs import IndexBatch, IndexEvent, IndexJob, ProductUpload
from app.db.models.ingest import Document, Table, TableCell
from app.db.models.jobs import IngestEvent, IngestJob
from app.embed.jobs import job_info as index_info
from app.errors import (
    DatabaseUnavailableError,
    NotFoundError,
    PayloadTooLargeError,
    ValidationError,
)
from app.facts.production import job_info as fact_info
from app.ingest.jobs import TERMINAL, IngestRuntime, get_job, job_info, retry_job, submit_job
from app.ingest.models import SourceKind
from app.ingest.parser import detect_source_kind
from app.observability.context import get_trace_id
from app.observability.sse import SSE_MEDIA_TYPE, format_comment, format_sse

router = make_router(tags=["documents"])


@router.get("/documents/{doc_id}/processing", summary="独立解析、索引、主体和事实状态")
async def processing(request: Request, doc_id: uuid.UUID) -> dict[str, Any]:
    runtime = _runtime(request)
    async with runtime.factory() as session:
        doc = await session.get(Document, doc_id)
        if doc is None:
            raise NotFoundError("文档不存在")
        ingest = await session.scalar(
            select(IngestJob)
            .where(IngestJob.doc_id == doc_id)
            .order_by(IngestJob.created_at.desc())
            .limit(1)
        )
        index = await session.scalar(
            select(IndexJob)
            .where(IndexJob.doc_id == doc_id)
            .order_by(IndexJob.created_at.desc())
            .limit(1)
        )
        facts = await session.scalar(
            select(FactProductionJob)
            .where(FactProductionJob.doc_id == doc_id)
            .order_by(FactProductionJob.created_at.desc())
            .limit(1)
        )
        batches = (
            list(
                (
                    await session.scalars(
                        select(IndexBatch).where(IndexBatch.job_id == index.job_id)
                    )
                ).all()
            )
            if index
            else []
        )
        periods = (
            await session.execute(
                select(
                    Fact.period_start, Fact.period_end, Fact.period_type, Fact.scope, Fact.currency
                )
                .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
                .join(Table, TableCell.table_id == Table.table_id)
                .where(Table.doc_id == doc_id, Fact.superseded_by.is_(None))
                .distinct()
                .order_by(Fact.period_end.desc(), Fact.period_start.asc().nullslast())
                .limit(100)
            )
        ).all()
        return {
            "version": "upload-processing-v1",
            "doc_id": str(doc_id),
            "filename": doc.filename,
            "source_sha256": doc.file_hash,
            "parse": {"status": "succeeded", "warnings": doc.parse_warnings},
            "ingest": job_info(ingest) if ingest else None,
            "indexing": index_info(index) if index else {"status": "not_requested"},
            "facts": fact_info(facts) if facts else {"status": "not_requested"},
            "periods": [
                {
                    "start": str(p.period_start) if p.period_start else None,
                    "end": str(p.period_end),
                    "type": p.period_type,
                    "scope": p.scope,
                    "currency": p.currency,
                }
                for p in periods
            ],
            "cost": {
                "reserved": str(sum(b.reserved for b in batches)),
                "actual_known": str(sum(b.actual for b in batches if b.actual is not None)),
                "unknown_batches": sum(b.actual is None for b in batches),
                "possible_duplicate_cost": any(b.state != "saved" for b in batches),
            },
        }


@router.post("/documents/{doc_id}/indexing", status_code=202, summary="指定文档补建或恢复索引")
async def index_document(request: Request, doc_id: uuid.UUID) -> dict[str, Any]:
    runtime = _runtime(request)
    if runtime.indexing is None:
        raise DatabaseUnavailableError("独立索引执行器未就绪")
    async with runtime.factory() as session:
        doc = await session.get(Document, doc_id)
        if doc is None:
            raise NotFoundError("文档不存在")
        job = await runtime.indexing.enqueue(session, doc)
        await session.commit()
    return index_info(await runtime.indexing.resume(job.job_id))


@router.get("/indexing-jobs/{job_id}/events", summary="索引持久事件")
async def index_events(
    request: Request, job_id: uuid.UUID, after: int = Query(default=0, ge=0)
) -> dict[str, Any]:
    async with _runtime(request).factory() as session:
        if await session.get(IndexJob, job_id) is None:
            raise NotFoundError("索引作业不存在")
        events = list(
            (
                await session.scalars(
                    select(IndexEvent)
                    .where(IndexEvent.job_id == job_id, IndexEvent.event_id > after)
                    .order_by(IndexEvent.event_id)
                    .limit(256)
                )
            ).all()
        )
        return {
            "events": [
                {"event_id": e.event_id, "event_type": e.event_type, "data": e.payload}
                for e in events
            ]
        }


def _runtime(request: Request) -> IngestRuntime:
    runtime = getattr(request.app.state, "ingest", None)
    if not isinstance(runtime, IngestRuntime):
        # INF_2001 而不是 SYS_1001：SYS_1001 的对外约定是"调用方改输入就能好"，
        # 而这是后端没连上库。报错码的类别决定调用方与监控的动作——INF_2xxx
        # 该稍后重试，SYS_1001 该修请求（见 errors/codes.py 的分段表）。
        raise DatabaseUnavailableError(
            "摄取数据库尚未就绪（应用未初始化摄取运行时）",
            details={"hint": "检查 FINTRACE_DATABASE_URL 与 /readyz 的 database 检查"},
        )
    return runtime


async def _event_batch(
    runtime: IngestRuntime, job_id: uuid.UUID, current: int
) -> tuple[list[IngestEvent], IngestJob]:
    # ASGI disconnect cancels an AnyIO scope repeatedly. Protect just this read
    # transaction through its rollback/connection return; the stream stays cancellable.
    with CancelScope(shield=True):
        async with runtime.factory() as session:
            events = list(
                (
                    await session.scalars(
                        select(IngestEvent)
                        .where(IngestEvent.job_id == job_id, IngestEvent.event_id > current)
                        .order_by(IngestEvent.event_id)
                        .limit(256)
                    )
                ).all()
            )
            job = await session.get(IngestJob, job_id)
    if job is None:
        raise NotFoundError("摄取任务不存在")
    return events, job


@router.post("/documents", status_code=202, summary="上传文档并启动摄取")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    embed: bool | None = Query(default=None),
) -> dict[str, Any]:
    runtime = _runtime(request)
    maximum = runtime.config.max_upload_mb * 1024 * 1024
    try:
        data = await file.read(maximum + 1)
    finally:
        await file.close()
    if len(data) > maximum:
        raise PayloadTooLargeError("上传文档超过配置的大小上限")
    if not data:
        raise ValidationError("上传文档为空")
    filename = (file.filename or "upload").replace("\\", "/").rsplit("/", 1)[-1]
    if len(filename) > 300:
        raise ValidationError("文件名不能超过 300 字符")
    if detect_source_kind(data, filename) is SourceKind.UNKNOWN:
        raise ValidationError("只支持 HTML 财报与 PDF 文档")
    job = await submit_job(
        runtime.factory,
        data=data,
        filename=filename,
        embed=runtime.config.auto_embed_enabled if embed is None else embed,
        trace_id=get_trace_id(),
    )
    principal = getattr(request.state, "product_principal", None)
    if principal:
        async with runtime.factory() as session:
            await session.execute(
                insert(ProductUpload)
                .values(principal=principal, job_id=job.job_id)
                .on_conflict_do_nothing()
            )
            await session.commit()
    runtime.start(job.job_id)
    return job_info(job)


@router.get("/ingest-jobs/{job_id}", summary="查询摄取状态")
async def ingest_status(request: Request, job_id: uuid.UUID) -> dict[str, Any]:
    return job_info(await get_job(_runtime(request).factory, job_id))


@router.post("/ingest-jobs/{job_id}/resume", status_code=202, summary="恢复中断摄取")
async def resume_ingest(request: Request, job_id: uuid.UUID) -> dict[str, Any]:
    runtime = _runtime(request)
    job = await retry_job(runtime.factory, job_id)
    if job.status not in TERMINAL:
        runtime.start(job.job_id)
    return job_info(job)


@router.get("/ingest-events/{job_id}", summary="摄取进度 SSE 与断线重放")
async def ingest_events(
    request: Request,
    job_id: uuid.UUID,
    last_event_id: str | None = Header(default=None),
    after: int = Query(default=0, ge=0),
) -> StreamingResponse:
    runtime = _runtime(request)
    job = await get_job(runtime.factory, job_id)
    cursor = after
    if last_event_id is not None:
        try:
            cursor = int(last_event_id)
        except ValueError as exc:
            raise ValidationError("Last-Event-ID 必须是非负事件序号") from exc
    if cursor < 0 or cursor > job.event_seq:
        raise ValidationError("事件序号超出当前任务范围")

    async def stream() -> AsyncIterator[str]:
        current = cursor
        heartbeat_at = time.monotonic()
        while not await request.is_disconnected():
            events, state = await _event_batch(runtime, job_id, current)
            for event in events:
                yield format_sse(
                    event.event_type,
                    event.payload,
                    event_id=str(event.event_id),
                    include_context=False,
                )
                current = event.event_id
            if state.status in TERMINAL and current >= state.event_seq:
                return
            if time.monotonic() - heartbeat_at >= runtime.config.sse_heartbeat_s:
                yield format_comment("heartbeat")
                heartbeat_at = time.monotonic()
            if not events:
                await asyncio.sleep(runtime.config.sse_poll_s)

    return StreamingResponse(
        stream(),
        media_type=SSE_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/documents/{doc_id}/tables", summary="查询还原表格与来源")
async def document_tables(
    request: Request,
    doc_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    runtime = _runtime(request)
    async with runtime.factory() as session:
        if await session.get(Document, doc_id) is None:
            raise NotFoundError("文档不存在")
        tables = list(
            (
                await session.scalars(
                    select(Table)
                    .where(Table.doc_id == doc_id)
                    .order_by(Table.ordinal)
                    .offset(offset)
                    .limit(limit)
                )
            ).all()
        )
        output = []
        for table in tables:
            cells = list(
                (
                    await session.scalars(
                        select(TableCell)
                        .where(TableCell.table_id == table.table_id)
                        .order_by(TableCell.row_idx, TableCell.col_idx)
                    )
                ).all()
            )
            grid: list[list[str | None]] = [[None] * table.n_cols for _ in range(table.n_rows)]
            for cell in cells:
                grid[cell.row_idx][cell.col_idx] = cell.norm_text
            preview = (
                "<table>"
                + "".join(
                    "<tr>"
                    + "".join("<td>" + html.escape(cell or "") + "</td>" for cell in row)
                    + "</tr>"
                    for row in grid
                )
                + "</table>"
            )
            output.append(
                {
                    "table_id": str(table.table_id),
                    "ordinal": table.ordinal,
                    "grid": grid,
                    "statement_kind": table.statement_kind.value,
                    "extractor": table.extractor.value,
                    "source_pages": table.source_pages,
                    "spans_pages": table.spans_pages,
                    "quality": table.extract_quality,
                    "html_preview": preview,
                    "cells": [
                        {
                            "row": cell.row_idx,
                            "col": cell.col_idx,
                            "raw_text": cell.raw_text,
                            "value_num": str(cell.value_num)
                            if cell.value_num is not None
                            else None,
                            "bbox": cell.bbox,
                            "header_path": cell.header_path,
                            "row_span": cell.row_span,
                            "col_span": cell.col_span,
                        }
                        for cell in cells
                    ],
                }
            )
    return {"doc_id": str(doc_id), "offset": offset, "limit": limit, "tables": output}
