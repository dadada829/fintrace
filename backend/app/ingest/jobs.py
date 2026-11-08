"""ADR-0015 的最小摄取执行器：PG 互斥、整份解析、向量批次续跑、持久事件。"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config.models import IngestSection
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document, Table
from app.db.models.jobs import IngestEvent, IngestJob, JobStage, JobStatus, ProcessingPolicy
from app.embed.client import EmbeddingClient
from app.embed.jobs import IndexRuntime
from app.embed.store import build_embedding_rows, select_pending_chunks, upsert_embeddings
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.facts.production import FactProductionRuntime
from app.ingest.models import ParseResult
from app.ingest.parser import parse_document
from app.ingest.store import content_hash, store_document
from app.observability.logging import get_logger
from app.observability.redaction import redact_value

Factory = async_sessionmaker[AsyncSession]
Parser = Callable[..., ParseResult]
TERMINAL = {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELED}
_logger = get_logger("fintrace.ingest.jobs")


class OwnershipLostError(RuntimeError):
    """恢复进程已接管；旧执行器不得写结果或失败状态。"""


async def owned_job(session: AsyncSession, job_id: uuid.UUID, token: str) -> IngestJob:
    job = await session.get(IngestJob, job_id, with_for_update=True)
    if job is None:
        raise NotFoundError("摄取任务不存在")
    if job.owner_token != token:
        raise OwnershipLostError("任务已由另一执行器接管")
    return job


def job_info(job: IngestJob) -> dict[str, Any]:
    return {
        "job_id": str(job.job_id),
        "doc_id": str(job.doc_id) if job.doc_id else None,
        "file_hash": job.file_hash,
        "filename": job.filename,
        "status": job.status.value,
        "stage": job.stage.value,
        "progress": job.progress,
        "attempt": job.attempt,
        "error": job.error,
        "last_event_id": job.event_seq,
        "trace_id": job.trace_id,
        "embed_requested": job.embed_requested,
        "processing_policy": job.processing_policy.value,
        "supersedes_id": str(job.supersedes_id) if job.supersedes_id else None,
    }


async def get_job(factory: Factory, job_id: uuid.UUID) -> IngestJob:
    async with factory() as session:
        job = await session.get(IngestJob, job_id)
        if job is None:
            raise NotFoundError("摄取任务不存在")
        return job


def append_event(session: AsyncSession, job: IngestJob, event_type: str) -> None:
    """调用方必须持有 job 行锁；序号与状态原子提交。"""
    job.event_seq += 1
    session.add(
        IngestEvent(
            job_id=job.job_id,
            event_id=job.event_seq,
            event_type=event_type,
            payload=redact_value(job_info(job)),
        )
    )


async def submit_job(
    factory: Factory,
    *,
    data: bytes,
    filename: str,
    embed: bool,
    trace_id: str | None,
    attempt: int = 1,
    processing_policy: ProcessingPolicy = ProcessingPolicy.UPLOAD,
    supersedes_id: uuid.UUID | None = None,
) -> IngestJob:
    async with factory() as session:
        job = await register_job(
            session,
            data=data,
            filename=filename,
            embed=embed,
            trace_id=trace_id,
            attempt=attempt,
            processing_policy=processing_policy,
            supersedes_id=supersedes_id,
        )
        await session.commit()
        return job


async def register_job(
    session: AsyncSession,
    *,
    data: bytes,
    filename: str,
    embed: bool,
    trace_id: str | None,
    attempt: int = 1,
    processing_policy: ProcessingPolicy = ProcessingPolicy.UPLOAD,
    supersedes_id: uuid.UUID | None = None,
) -> IngestJob:
    """登记但不提交；获取侧可在同事务内保存准确的作业关联。"""
    if processing_policy == ProcessingPolicy.PARSE_ONLY and embed:
        raise ValidationError("仅解析任务不能请求向量化")
    digest = content_hash(data)
    try:
        async with session.begin_nested():
            job = IngestJob(
                job_id=uuid.uuid4(),
                file_hash=digest,
                filename=filename,
                source_data=data,
                status=JobStatus.PENDING,
                stage=JobStage.PARSE,
                progress={},
                attempt=attempt,
                embed_requested=embed,
                processing_policy=processing_policy,
                supersedes_id=supersedes_id,
                event_seq=0,
                trace_id=trace_id,
            )
            session.add(job)
            await session.flush()
            append_event(session, job, "queued")
        return job
    except IntegrityError:
        active = await session.scalar(
            select(IngestJob).where(
                IngestJob.file_hash == digest,
                IngestJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
            )
        )
        if active is None:
            raise
        if (active.embed_requested, active.processing_policy, active.supersedes_id) != (
            embed,
            processing_policy,
            supersedes_id,
        ):
            raise RunStateConflictError(
                "同一文件正在处理，向量化选项、处理策略或版本上下文与现有任务不同",
                details={"active_job_id": str(active.job_id), "requested_embed": embed},
            ) from None
        return active


async def retry_job(factory: Factory, job_id: uuid.UUID) -> IngestJob:
    job = await get_job(factory, job_id)
    if job.status not in {JobStatus.FAILED, JobStatus.CANCELED}:
        return job
    async with factory() as session:
        data = await session.scalar(select(IngestJob.source_data).where(IngestJob.job_id == job_id))
    if data is None:
        # RUN_4002：失败任务是"状态不允许重试"（内容已被清理），不是参数错误。
        raise RunStateConflictError(
            "历史任务未保存上传内容，请重新上传原文件",
            details={"job_id": str(job_id), "status": job.status.value},
        )
    return await submit_job(
        factory,
        data=data,
        filename=job.filename or "upload",
        embed=job.embed_requested,
        trace_id=job.trace_id,
        attempt=job.attempt + 1,
        processing_policy=job.processing_policy,
        supersedes_id=job.supersedes_id,
    )


class IngestRuntime:
    """应用所有的后台任务；多个进程依靠同一文件的 PG advisory lock 排他执行。"""

    def __init__(
        self,
        factory: Factory,
        config: IngestSection,
        embedding: EmbeddingClient,
        *,
        parser: Parser = parse_document,
        facts: FactProductionRuntime | None = None,
        indexing: IndexRuntime | None = None,
    ) -> None:
        self.factory = factory
        self.config = config
        self.embedding = embedding
        self.parser = parser
        self.facts = facts
        self.indexing = indexing
        self._slots = asyncio.Semaphore(config.max_concurrent_jobs)
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}
        self._closed = False
        self._recovery: asyncio.Task[None] | None = None

    def start_recovery(self) -> None:
        self._recovery = asyncio.create_task(self._recover())

    async def _recover(self) -> None:
        while True:
            try:
                async with self.factory() as session:
                    ids = list(
                        (
                            await session.scalars(
                                select(IngestJob.job_id)
                                .where(IngestJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]))
                                .order_by(IngestJob.created_at)
                                .limit(100)
                            )
                        ).all()
                    )
                for job_id in ids:
                    self.start(job_id)
            except Exception:  # 持久调度边界；连接恢复后继续领取。
                _logger.exception("ingest_recovery_failed")
            await asyncio.sleep(self.config.indexing_poll_s)

    def start(self, job_id: uuid.UUID) -> None:
        if self._closed:
            raise RuntimeError("摄取执行器已关闭")
        if job_id in self._tasks:
            return
        task = asyncio.create_task(self.run(job_id))
        self._tasks[job_id] = task

        def completed(done: asyncio.Task[None]) -> None:
            self._tasks.pop(job_id, None)
            if not done.cancelled() and done.exception() is not None:
                _logger.error("ingest_runner_unavailable", extra={"job_id": str(job_id)})

        task.add_done_callback(completed)

    async def close(self) -> None:
        self._closed = True
        tasks = list(self._tasks.values())
        if self._recovery is not None:
            tasks.append(self._recovery)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def run(self, job_id: uuid.UUID) -> None:
        async with self._slots:
            job = await get_job(self.factory, job_id)
            if job.status in TERMINAL:
                return
            # 会话级锁在独立连接持有；进程被终止后 PG 释放。事务可按阶段独立提交。
            key = int.from_bytes(bytes.fromhex(job.file_hash)[:8], "big", signed=True)
            async with self.factory() as owner:
                locked = await owner.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key})
                if not locked:
                    return
                token = str(uuid.uuid4())
                try:
                    await self._execute(job_id, token)
                except OwnershipLostError:
                    _logger.warning("ingest_owner_replaced", extra={"job_id": str(job_id)})
                except asyncio.CancelledError:
                    # running 留给下一进程 resume；不把关闭服务器误报为业务失败。
                    raise
                except Exception as exc:
                    _logger.exception("ingest_job_failed", extra={"job_id": str(job_id)})
                    async with self.factory() as session:
                        failed = await session.get(IngestJob, job_id, with_for_update=True)
                        if failed is not None and failed.owner_token == token:
                            failed.status = JobStatus.FAILED
                            failed.error = f"{type(exc).__name__}；摄取失败，详情见任务 trace 日志"
                            failed.finished_at = datetime.now(UTC)
                            append_event(session, failed, "failed")
                            await session.commit()
                finally:
                    await owner.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})

    async def _execute(self, job_id: uuid.UUID, token: str) -> None:
        async with self.factory() as session:
            job = await session.get(IngestJob, job_id, with_for_update=True)
            if job is None or job.status in TERMINAL:
                return
            if job.status == JobStatus.RUNNING:
                job.attempt += 1
            job.status = JobStatus.RUNNING
            job.owner_token = token
            job.error = None
            job.finished_at = None
            append_event(session, job, "started")
            await session.commit()
            filename = job.filename or "upload"
            embed = job.embed_requested
            facts = self.facts if job.processing_policy == ProcessingPolicy.UPLOAD else None
            indexing = self.indexing if job.processing_policy == ProcessingPolicy.UPLOAD else None
            digest = job.file_hash
            existing = await session.scalar(select(Document).where(Document.file_hash == digest))
            existing_fact_job = None
            if facts is not None and existing is not None:
                existing_fact_job = await session.scalar(
                    select(FactProductionJob).where(
                        FactProductionJob.doc_id == existing.doc_id,
                        FactProductionJob.producer_version == facts.producer_version,
                    )
                )
            data = await session.scalar(
                select(IngestJob.source_data).where(IngestJob.job_id == job_id)
            )
        if data is None or content_hash(data) != digest:
            raise ValueError("持久上传内容缺失或 hash 不一致")
        parsed = None
        if existing is None or (facts is not None and existing_fact_job is None):
            loop = asyncio.get_running_loop()

            def report_page(processed: int, total: int) -> None:
                if self._closed:
                    raise OwnershipLostError("执行器已关闭")
                future = asyncio.run_coroutine_threadsafe(
                    self._report_page(job_id, token, processed, total), loop
                )
                try:
                    future.result(timeout=30)
                except TimeoutError:
                    future.cancel()
                    raise

            parsed = await asyncio.to_thread(
                self.parser,
                data,
                filename=filename,
                ocr_enabled=self.config.ocr_enabled,
                on_page=report_page,
            )
            if not parsed.tables and not any(
                block.text and block.text.strip() for block in parsed.blocks
            ):
                raise ValueError("文件未产生可摄取文本或表格")
        fact_job_id = None
        index_job_id = None
        async with self.factory() as session:
            job = await owned_job(session, job_id, token)
            if parsed is not None:
                outcome = await store_document(
                    session,
                    data=data,
                    result=parsed,
                    filename=filename,
                    supersedes_id=job.supersedes_id,
                )
                job.doc_id = outcome.doc_id
            else:
                if existing is None:
                    raise RuntimeError("文档恢复状态不一致")
                job.doc_id = existing.doc_id
            doc = await session.get(Document, job.doc_id)
            if doc is None:
                raise RuntimeError("摄取文档不存在")
            tables = (
                await session.scalar(
                    select(func.count()).select_from(Table).where(Table.doc_id == job.doc_id)
                )
                or 0
            )
            chunks = (
                await session.scalar(
                    select(func.count()).select_from(Chunk).where(Chunk.doc_id == job.doc_id)
                )
                or 0
            )
            job.progress = {
                "pages": {"processed": doc.page_count, "total": doc.page_count},
                "tables": {"processed": tables, "total": tables},
                "chunk": {"processed": chunks, "total": chunks},
                "embed": {
                    "processed": (
                        await session.scalar(
                            select(func.count())
                            .select_from(ChunkEmbedding)
                            .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
                            .where(
                                Chunk.doc_id == job.doc_id,
                                ChunkEmbedding.model == self.embedding.model,
                            )
                        )
                        or 0
                    )
                    if embed
                    else 0,
                    "total": chunks,
                    "state": "pending" if embed else "skipped",
                },
                "warnings": doc.parse_warnings,
            }
            if facts is not None:
                facts_job: FactProductionJob | None
                if parsed is not None:
                    facts_job = await facts.enqueue(
                        session, doc, parsed, data, check_existing=existing is not None
                    )
                else:
                    facts_job = await session.scalar(
                        select(FactProductionJob).where(
                            FactProductionJob.doc_id == doc.doc_id,
                            FactProductionJob.producer_version == facts.producer_version,
                        )
                    )
                    if facts_job is None:
                        raise RunStateConflictError("已解析文档缺少事实作业输入")
                fact_job_id = facts_job.job_id
                # enqueue 已 flush；JSONB 的原地修改不会被 ORM 跟踪，必须重新赋值。
                job.progress = {**job.progress, "facts": {"job_id": str(fact_job_id)}}
            if embed and indexing is not None:
                index_job = await indexing.enqueue(session, doc)
                index_job_id = index_job.job_id
                job.progress = {**job.progress, "indexing": {"job_id": str(index_job_id)}}
            append_event(session, job, "parsed")
            job.stage = JobStage.CHUNK
            append_event(session, job, "chunked")
            await session.commit()
            doc_id = job.doc_id
        if facts is not None and fact_job_id is not None:
            facts.start(fact_job_id)
        if indexing is not None and index_job_id is not None:
            indexing.start(index_job_id)
        if embed and indexing is None:
            await self._embed(job_id, doc_id, chunks, token)
        async with self.factory() as session:
            job = await owned_job(session, job_id, token)
            job.stage = JobStage.EMBED
            job.status = JobStatus.SUCCEEDED
            job.finished_at = datetime.now(UTC)
            append_event(session, job, "succeeded")
            await session.commit()

    async def _report_page(self, job_id: uuid.UUID, token: str, processed: int, total: int) -> None:
        if self._closed:
            raise OwnershipLostError("执行器已关闭")
        async with self.factory() as session:
            job = await owned_job(session, job_id, token)
            if job.status != JobStatus.RUNNING:
                raise OwnershipLostError("任务已结束，拒绝迟到的页进度")
            job.progress = {**job.progress, "pages": {"processed": processed, "total": total}}
            append_event(session, job, "page_parsed")
            await session.commit()

    async def _embed(self, job_id: uuid.UUID, doc_id: uuid.UUID, total: int, token: str) -> None:
        model = self.embedding.model
        async with self.factory() as session:
            job = await owned_job(session, job_id, token)
            count = (
                await session.scalar(
                    select(func.count())
                    .select_from(ChunkEmbedding)
                    .join(
                        Chunk,
                        Chunk.chunk_id == ChunkEmbedding.chunk_id,
                    )
                    .where(Chunk.doc_id == doc_id, ChunkEmbedding.model == model)
                )
                or 0
            )
            job.stage = JobStage.EMBED
            job.progress = {
                **job.progress,
                "embed": {
                    "processed": count,
                    "total": total,
                    "state": "completed" if count == total else "running",
                },
            }
            append_event(session, job, "embedding")
            await session.commit()
        while True:
            async with self.factory() as session:
                pending = await select_pending_chunks(
                    session, model=model, doc_id=doc_id, limit=self.embedding.batch_size
                )
            if not pending:
                return
            result = await self.embedding.embed_texts([chunk.text for chunk in pending])
            if result.model != model:
                raise RuntimeError("向量模型在任务执行中改变；请重试")
            async with self.factory() as session:
                job = await owned_job(session, job_id, token)
                await upsert_embeddings(
                    session,
                    build_embedding_rows(
                        [chunk.chunk_id for chunk in pending],
                        result.vectors,
                        model=model,
                    ),
                )
                count = (
                    await session.scalar(
                        select(func.count())
                        .select_from(ChunkEmbedding)
                        .join(
                            Chunk,
                            Chunk.chunk_id == ChunkEmbedding.chunk_id,
                        )
                        .where(Chunk.doc_id == doc_id, ChunkEmbedding.model == model)
                    )
                    or 0
                )
                job.stage = JobStage.EMBED
                job.progress = {
                    **job.progress,
                    "embed": {
                        "processed": count,
                        "total": total,
                        "state": "running" if count < total else "completed",
                    },
                }
                append_event(session, job, "embedded")
                await session.commit()
