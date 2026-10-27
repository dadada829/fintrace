"""上传索引 v1：数据库领取、批次续跑、不可退回的调用预算。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config.models import IngestSection
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.index_jobs import IndexBatch, IndexEvent, IndexJob, ProductModelCall
from app.db.models.ingest import Document
from app.embed.client import EmbeddingClient
from app.embed.store import build_embedding_rows, select_pending_chunks, upsert_embeddings
from app.errors import NotFoundError, RunStateConflictError
from app.observability.logging import get_logger

Factory = async_sessionmaker[AsyncSession]
_logger = get_logger("fintrace.indexing")


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def job_info(job: IndexJob) -> dict[str, Any]:
    return {
        "version": "upload-processing-v1",
        "job_id": str(job.job_id),
        "doc_id": str(job.doc_id),
        "identity": job.identity,
        "manifest": job.manifest,
        "status": job.status,
        "reason": job.reason,
        "attempt": job.attempt,
        "processed": job.processed,
        "total": job.total,
        "last_event_id": job.event_seq,
    }


def event(session: AsyncSession, job: IndexJob, kind: str) -> None:
    job.event_seq += 1
    session.add(
        IndexEvent(
            job_id=job.job_id, event_id=job.event_seq, event_type=kind, payload=job_info(job)
        )
    )


class IndexRuntime:
    def __init__(self, factory: Factory, config: IngestSection, embedding: EmbeddingClient):
        self.factory, self.config, self.embedding = factory, config, embedding
        self._worker: asyncio.Task[None] | None = None
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}
        self._slots = asyncio.Semaphore(config.max_concurrent_jobs)

    async def manifest(self, session: AsyncSession, doc: Document) -> dict[str, Any]:
        chunks = (
            await session.execute(
                select(Chunk.chunk_id, Chunk.text)
                .where(Chunk.doc_id == doc.doc_id)
                .order_by(Chunk.chunk_id)
            )
        ).all()
        return {
            "version": "index-v1",
            "doc_id": str(doc.doc_id),
            "source_sha256": doc.file_hash,
            "chunk_version": "persisted-chunks-v1",
            "chunk_snapshot_sha256": digest([(str(i), t) for i, t in chunks]),
            "chunks": len(chunks),
            "model": self.embedding.model,
            "dim": self.embedding.dim,
            "base_url": self.embedding.base_url,
            "batch_size": self.embedding.batch_size,
            "policy_sha256": digest(
                {
                    k: v
                    for k, v in self.config.model_dump(mode="json").items()
                    if k
                    in {
                        "indexing_request_cap",
                        "indexing_price_per_million",
                        "indexing_billing_reference",
                        "indexing_max_input_bytes",
                        "indexing_provider_token_limit",
                        "indexing_max_chunks",
                    }
                }
            ),
        }

    async def enqueue(self, session: AsyncSession, doc: Document) -> IndexJob:
        manifest = await self.manifest(session, doc)
        identity = digest(manifest)
        # 单文档锁也约束显式补建；不静默切换已有在线模型/切片身份。
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:k)"),
            {"k": int.from_bytes(doc.doc_id.bytes[:8], "big", signed=True)},
        )
        previous = await session.scalar(
            select(IndexJob).where(IndexJob.doc_id == doc.doc_id, IndexJob.identity != identity)
        )
        incompatible = await session.scalar(
            select(ChunkEmbedding.chunk_id)
            .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
            .where(Chunk.doc_id == doc.doc_id, ChunkEmbedding.model != self.embedding.model)
            .limit(1)
        )
        blocked = previous is not None or incompatible is not None
        job_id = uuid.uuid4()
        await session.execute(
            insert(IndexJob)
            .values(
                job_id=job_id,
                doc_id=doc.doc_id,
                identity=identity,
                manifest=manifest,
                status="failed" if blocked else "pending",
                reason="索引身份不兼容，需离线显式重建" if blocked else None,
                attempt=0,
                event_seq=0,
                processed=0,
                total=manifest["chunks"],
            )
            .on_conflict_do_nothing(constraint="uq_index_document_identity")
        )
        job = await session.scalar(
            select(IndexJob)
            .where(IndexJob.doc_id == doc.doc_id, IndexJob.identity == identity)
            .with_for_update()
        )
        if job is None:
            raise RuntimeError("索引登记失败")
        if job.event_seq == 0:
            event(session, job, "queued")
        await session.flush()
        return job

    async def resume(self, job_id: uuid.UUID) -> IndexJob:
        async with self.factory() as session:
            job = await session.get(IndexJob, job_id, with_for_update=True)
            if job is None:
                raise NotFoundError("索引作业不存在")
            if job.status in {"failed", "paused_budget"}:
                job.status, job.reason = "pending", None
                event(session, job, "resumed")
            await session.commit()
        self.start(job_id)
        return job

    def start(self, job_id: uuid.UUID) -> None:
        if job_id not in self._tasks:
            task = asyncio.create_task(self.run(job_id))
            self._tasks[job_id] = task
            task.add_done_callback(lambda t: self._tasks.pop(job_id, None))

    def start_recovery(self) -> None:
        self._worker = asyncio.create_task(self._recover())

    async def _recover(self) -> None:
        while True:
            try:
                async with self.factory() as session:
                    ids = list(
                        (
                            await session.scalars(
                                select(IndexJob.job_id)
                                .where(IndexJob.status.in_(["pending", "running"]))
                                .order_by(IndexJob.created_at)
                                .limit(100)
                            )
                        ).all()
                    )
                for job_id in ids:
                    self.start(job_id)
            except Exception:  # 持久轮询边界；数据库恢复后继续，不丢登记作业。
                _logger.exception("index_recovery_failed")
            await asyncio.sleep(self.config.indexing_poll_s)

    async def close(self) -> None:
        tasks = list(self._tasks.values()) + ([self._worker] if self._worker else [])
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.embedding.close()

    async def owned(self, session: AsyncSession, job_id: uuid.UUID, token: str) -> IndexJob:
        job = await session.get(IndexJob, job_id, with_for_update=True)
        if job is None or job.owner_token != token:
            raise RunStateConflictError("索引执行所有权已改变")
        return job

    async def run(self, job_id: uuid.UUID) -> None:
        async with self._slots, self.factory() as owner:
            # 单作业锁在连接存活期间持有；进程中断由 PG 释放。
            key = int.from_bytes(
                hashlib.sha256(b"index" + job_id.bytes).digest()[:8], "big", signed=True
            )
            if not await owner.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}):
                return
            token = str(uuid.uuid4())
            try:
                async with self.factory() as session:
                    job = await session.get(IndexJob, job_id, with_for_update=True)
                    if job is None or job.status not in {"pending", "running"}:
                        return
                    job.owner_token, job.status = token, "running"
                    job.attempt += 1
                    event(session, job, "started")
                    await session.commit()
                await self._execute(job_id, token)
            except asyncio.CancelledError:
                raise
            except Exception:  # 作业边界持久记录技术失败，不影响事实执行器。
                _logger.exception("index_job_failed", extra={"job_id": str(job_id)})
                async with self.factory() as session:
                    job = await self.owned(session, job_id, token)
                    job.status, job.reason = "failed", "索引失败，详见服务日志；可独立重试"
                    event(session, job, "failed")
                    await session.commit()
            finally:
                await owner.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})

    async def _execute(self, job_id: uuid.UUID, token: str) -> None:
        while True:
            async with self.factory() as session:
                job = await self.owned(session, job_id, token)
                doc = await session.get(Document, job.doc_id)
                if doc is None or digest(await self.manifest(session, doc)) != job.identity:
                    raise RunStateConflictError("文档、切片或配置版本漂移，拒绝旧作业续跑")
                other = await session.scalar(
                    select(IndexJob.job_id)
                    .where(IndexJob.doc_id == job.doc_id, IndexJob.identity != job.identity)
                    .limit(1)
                )
                foreign = await session.scalar(
                    select(ChunkEmbedding.chunk_id)
                    .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
                    .where(Chunk.doc_id == job.doc_id, ChunkEmbedding.model != self.embedding.model)
                    .limit(1)
                )
                if other is not None or foreign is not None:
                    raise RunStateConflictError("在线索引身份不兼容，拒绝覆盖")
                pending = await select_pending_chunks(
                    session,
                    model=self.embedding.model,
                    doc_id=job.doc_id,
                    limit=self.embedding.batch_size,
                )
                job.processed = job.total - (
                    await session.scalar(
                        select(func.count())
                        .select_from(Chunk)
                        .where(
                            Chunk.doc_id == job.doc_id,
                            ~select(ChunkEmbedding.chunk_id)
                            .where(
                                ChunkEmbedding.chunk_id == Chunk.chunk_id,
                                ChunkEmbedding.model == self.embedding.model,
                            )
                            .exists(),
                        )
                    )
                    or 0
                )
                if not pending:
                    job.status, job.reason = "succeeded", None
                    event(session, job, "succeeded")
                    await session.commit()
                    return
                # 全局预算互斥。每次外联前持久预留，不因未知结果或重试退回。
                await session.execute(text("SELECT pg_advisory_xact_lock(730271001)"))
                used = Decimal(0)
                for ledger in (IndexBatch, ProductModelCall):
                    used += await session.scalar(
                        select(
                            func.coalesce(
                                func.sum(
                                    func.greatest(
                                        ledger.reserved,
                                        func.coalesce(ledger.actual, ledger.reserved),
                                    )
                                ),
                                0,
                            )
                        )
                    ) or Decimal(0)
                doc_used = await session.scalar(
                    select(func.coalesce(func.sum(IndexBatch.reserved), 0))
                    .join(IndexJob, IndexJob.job_id == IndexBatch.job_id)
                    .where(IndexJob.doc_id == job.doc_id)
                )
                batches = list(
                    (
                        await session.scalars(select(IndexBatch).where(IndexBatch.job_id == job_id))
                    ).all()
                )
                ids = [str(c.chunk_id) for c in pending]
                reason = self.pause_reason(
                    job.total,
                    [c.text for c in pending],
                    used or Decimal(0),
                    doc_used or Decimal(0),
                    max((sum(i in b.chunk_ids for b in batches) for i in ids), default=0),
                )
                if reason:
                    job.status, job.reason = "paused_budget", reason
                    event(session, job, "paused_budget")
                    await session.commit()
                    return
                batch_id = uuid.uuid4()
                session.add(
                    IndexBatch(
                        batch_id=batch_id,
                        job_id=job_id,
                        chunk_ids=ids,
                        state="reserved_unknown",
                        reserved=self.config.indexing_request_cap,
                    )
                )
                event(session, job, "request_reserved")
                await session.commit()
            # 独立客户端 max_retries=0；每次重试必须经过新一笔预留。
            result = await self.embedding.embed_texts([c.text for c in pending])
            async with self.factory() as session:
                job = await self.owned(session, job_id, token)
                batch = await session.get(IndexBatch, batch_id)
                if batch is None:
                    raise RuntimeError("费用批次丢失")
                if result.model != job.manifest["model"] or result.batches != 1 or result.retries:
                    raise RunStateConflictError("供应商调用模型、批次或重试契约漂移")
                batch.prompt_tokens = result.prompt_tokens
                batch.actual = (
                    Decimal(result.prompt_tokens)
                    * self.config.indexing_price_per_million
                    / Decimal(1000000)
                    if self.config.indexing_price_per_million is not None
                    and (result.prompt_tokens > 0 or self.config.indexing_price_per_million == 0)
                    else None
                )
                batch.state = "provider_succeeded"
                if batch.actual is not None and batch.actual > batch.reserved:
                    job.status, job.reason = (
                        "failed",
                        "实际用量超过登记费用上界，停止调用并核对计费政策",
                    )
                    event(session, job, "billing_bound_exceeded")
                    await session.commit()
                    return
                await session.commit()
            # 单独事务：供应商成功与向量落库失败可区分；预留仍保留。
            async with self.factory() as session:
                job = await self.owned(session, job_id, token)
                doc = await session.get(Document, job.doc_id)
                if doc is None or digest(await self.manifest(session, doc)) != job.identity:
                    raise RunStateConflictError("供应商返回后处理输入漂移")
                await upsert_embeddings(
                    session,
                    build_embedding_rows(
                        [c.chunk_id for c in pending], result.vectors, model=self.embedding.model
                    ),
                )
                batch = await session.get(IndexBatch, batch_id)
                if batch is None:
                    raise RuntimeError("费用批次丢失")
                batch.state = "saved"
                job.processed += len(pending)
                event(session, job, "batch_saved")
                await session.commit()

    def pause_reason(
        self, total: int, texts: list[str], used: Decimal, doc_used: Decimal, attempts: int
    ) -> str | None:
        c = self.config
        if not self.embedding.configured:
            return "缺少供应商密钥，索引暂停"
        if not c.indexing_billing_reference or c.indexing_price_per_million is None:
            return "未登记供应商计费依据和实际单价"
        if c.indexing_request_cap <= 0 and c.indexing_price_per_million != 0:
            return "未登记可验证的单次调用费用上界"
        bound = (
            len(texts)
            * c.indexing_provider_token_limit
            * c.indexing_price_per_million
            / Decimal(1000000)
        )
        if c.indexing_request_cap < bound:
            return "单次费用预留低于供应商单条 token 上限推导的上界"
        if total > c.indexing_max_chunks or any(
            len(t.encode()) > c.indexing_max_input_bytes for t in texts
        ):
            return "切片数量或单条输入超过登记容量上界"
        if attempts >= c.indexing_max_attempts:
            return "调用次数达到上限；未知费用批次仍占用预算"
        if used + c.indexing_request_cap > c.indexing_total_budget:
            return "整体索引预算不足"
        if doc_used + c.indexing_request_cap > c.indexing_document_budget:
            return "文档索引预算不足"
        return None
