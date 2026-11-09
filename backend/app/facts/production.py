"""上传后的独立事实作业：主体待确认、原输入重放、幂等与事务恢复。

摄取事务只登记原解析输入，不在上传成功中隐藏事实结果。PG 会话锁保证同文档
单执行者；事实、裁决结果与成功事件在同一事务提交，崩溃不会留下半批事实。
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.acquisition.availability import source_access
from app.acquisition.source_store import SourceLimitError
from app.db.models.fact_jobs import EntityIdentifier, FactProductionEvent, FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.db.models.jobs import IngestJob
from app.errors import NotFoundError, RunStateConflictError
from app.facts.issuer import IssuerCatalog, IssuerIdentity, canonical_cik, identify_issuer
from app.facts.official_reference import OfficialReferenceManifest, restore_official_reference
from app.facts.pipeline import run_facts_pipeline
from app.facts.source_snapshot import freeze_source, restore_source, snapshot_digest
from app.ingest.models import ParseResult
from app.ingest.parser import parse_document
from app.ingest.store import build_cell_rows, build_table_row
from app.observability.logging import get_logger

PRODUCER_VERSION = "upload-facts-v2"
_logger = get_logger("fintrace.facts.production")
Factory = async_sessionmaker[AsyncSession]


def producer_digest() -> str:
    # 抽取器也依赖 ingest 的期间、单位与 normalize；只冻结 facts/ 会漏掉这些变更。
    directory = Path(__file__).parents[1]
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*.py")):
        digest.update(path.relative_to(directory).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _lock_key(value: str) -> int:
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:8], "big", signed=True)


def job_info(job: FactProductionJob) -> dict[str, Any]:
    return {
        "job_id": str(job.job_id),
        "doc_id": str(job.doc_id),
        "status": job.status,
        "producer_version": job.producer_version,
        "producer_sha256": job.producer_sha256,
        "source_file_sha256": job.source_file_sha256,
        "source_snapshot_sha256": job.source_snapshot_sha256,
        "entity_id": str(job.entity_id) if job.entity_id else None,
        "entity_namespace": job.entity_namespace,
        "entity_value": job.entity_value,
        "reason": job.reason,
        "issuer_evidence": job.issuer_evidence,
        "confirmation": job.confirmation,
        "attempt": job.attempt,
        "result": job.result,
        "error": job.error,
        "last_event_id": job.event_seq,
    }


def _event(session: AsyncSession, job: FactProductionJob, kind: str) -> None:
    job.event_seq += 1
    session.add(
        FactProductionEvent(
            job_id=job.job_id, event_id=job.event_seq, event_type=kind, payload=job_info(job)
        )
    )


async def get_job(factory: Factory, job_id: uuid.UUID) -> FactProductionJob:
    async with factory() as session:
        job = await session.get(FactProductionJob, job_id)
        if job is None:
            raise NotFoundError("事实作业不存在")
        return job


def checked_identity(namespace: str, value: str, name: str | None) -> IssuerIdentity:
    if name is not None:
        name = " ".join(name.split())
        if not name or len(name) > 256:
            raise ValueError("公司名称无效")
    if namespace == "sec-cik":
        return IssuerIdentity("sec-cik", canonical_cik(value), name)
    if namespace == "lei":
        from app.facts.issuer import canonical_lei

        return IssuerIdentity("lei", canonical_lei(value), name)
    if (
        namespace not in {"cn-sse", "cn-szse", "cn-bse"}
        or len(value) != 6
        or not value.isascii()
        or not value.isdigit()
        or int(value) == 0
    ):
        raise ValueError("主体标识无效")
    return IssuerIdentity(namespace, value, name)  # type: ignore[arg-type]


def _check_identity_evidence(identity: IssuerIdentity, evidence: dict[str, Any]) -> None:
    declared = evidence.get("identity")
    if declared and (identity.namespace, identity.value) != (
        declared["namespace"],
        declared["value"],
    ):
        raise RunStateConflictError("确认不能覆盖已核对的主体标识")
    known = {e["value"] for e in evidence["evidence"] if e["kind"] in {"sec-cik", "catalog-cik"}}
    if known and (identity.namespace != "sec-cik" or identity.value not in known):
        raise RunStateConflictError("确认不能覆盖文件中的明确主体标识")
    leis = {e["value"] for e in evidence["evidence"] if e["kind"] == "lei"}
    if leis and (identity.namespace != "lei" or identity.value not in leis):
        raise RunStateConflictError("确认不能覆盖文件中的明确 LEI")
    codes = {e["value"] for e in evidence["evidence"] if e["kind"] == "cn-security-code"}
    markets = {e["value"] for e in evidence["evidence"] if e["kind"] == "cn-exchange"}
    if codes and (identity.namespace == "sec-cik" or identity.value not in codes):
        raise RunStateConflictError("确认不能覆盖明确证券代码")
    if markets and identity.namespace not in markets:
        raise RunStateConflictError("确认不能覆盖明确交易所")


async def _entity(
    session: AsyncSession, identity: IssuerIdentity, selected: uuid.UUID | None = None
) -> Entity | None:
    identity = checked_identity(identity.namespace, identity.value, identity.name)
    await session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": _lock_key(f"issuer:{identity.namespace}:{identity.value}")},
    )
    registered = await session.get(EntityIdentifier, (identity.namespace, identity.value))
    if registered is not None:
        if selected is not None and selected != registered.entity_id:
            raise RunStateConflictError("主体标识已绑定其他公司")
        return await session.get(Entity, registered.entity_id)
    if selected is not None:
        entity = await session.get(Entity, selected, with_for_update=True)
        if entity is None:
            raise NotFoundError("确认的公司不存在")
        if identity.namespace == "lei":
            existing_lei = await session.scalar(
                select(EntityIdentifier.value).where(
                    EntityIdentifier.entity_id == selected,
                    EntityIdentifier.namespace == "lei",
                )
            )
            if existing_lei is not None and existing_lei != identity.value:
                raise RunStateConflictError("确认公司与已登记 LEI 冲突")
        if (
            identity.namespace == "sec-cik"
            and entity.cik
            and canonical_cik(entity.cik) != identity.value
        ):
            raise RunStateConflictError("确认公司与明确 CIK 冲突")
        if (
            identity.namespace.startswith("cn-")
            and entity.ticker
            and entity.ticker != identity.value
        ):
            raise RunStateConflictError("确认公司与证券代码冲突")
    else:
        if identity.namespace == "sec-cik":
            candidates = list(
                (
                    await session.scalars(
                        select(Entity).where(func.ltrim(Entity.cik, "0") == identity.value)
                    )
                ).all()
            )
        elif identity.namespace == "lei":
            # LEI 只按已登记的稳定标识关联；不按公司名猜测现有实体。
            candidates = []
        else:
            market = identity.namespace.removeprefix("cn-").upper()
            candidates = list(
                (
                    await session.scalars(
                        select(Entity).where(
                            Entity.ticker == identity.value, Entity.market == market
                        )
                    )
                ).all()
            )
            legacy = await session.scalar(
                select(Entity.entity_id)
                .where(Entity.ticker == identity.value, Entity.market == "CN")
                .limit(1)
            )
            if legacy and not candidates:
                return None
        if len(candidates) > 1:
            return None
        entity = candidates[0] if candidates else None
        if entity is None:
            if not identity.name:
                return None
            entity = Entity(
                name=identity.name,
                cik=identity.value if identity.namespace == "sec-cik" else None,
                ticker=identity.value if identity.namespace.startswith("cn-") else None,
                market="US"
                if identity.namespace == "sec-cik"
                else None
                if identity.namespace == "lei"
                else identity.namespace.removeprefix("cn-").upper(),
            )
            session.add(entity)
            await session.flush()
    session.add(
        EntityIdentifier(
            namespace=identity.namespace, value=identity.value, entity_id=entity.entity_id
        )
    )
    await session.flush()
    return entity


async def verify_stored_source(
    session: AsyncSession, doc_id: uuid.UUID, parsed: ParseResult
) -> None:
    """指定历史补产前核对重放与 L1，一处漂移即拒绝，不升级去重命中的旧解析。"""
    tables = list(
        (
            await session.scalars(
                select(Table).where(Table.doc_id == doc_id).order_by(Table.ordinal)
            )
        ).all()
    )
    if len(tables) != len(parsed.tables):
        raise RunStateConflictError("旧文档与当前解析版本不同，须走新来源版本")
    by_ordinal = {t.ordinal: t for t in tables}
    for table in parsed.tables:
        stored = by_ordinal.get(table.ordinal)
        if stored is None:
            raise RunStateConflictError("旧来源表身份不匹配")
        expected = build_table_row(table, table_id=stored.table_id, doc_id=doc_id)
        if any(getattr(stored, key) != value for key, value in expected.items()):
            raise RunStateConflictError("旧来源表口径或版本不匹配")
        cells = list(
            (
                await session.scalars(
                    select(TableCell)
                    .where(TableCell.table_id == stored.table_id)
                    .order_by(TableCell.row_idx, TableCell.col_idx)
                )
            ).all()
        )
        expected_cells = build_cell_rows(table, table_id=stored.table_id)
        if len(cells) != len(expected_cells) or any(
            getattr(cell, key) != value
            for cell, expected_cell in zip(cells, expected_cells, strict=True)
            for key, value in expected_cell.items()
        ):
            raise RunStateConflictError("旧来源格与当前解析不匹配")


class FactProductionRuntime:
    def __init__(
        self,
        factory: Factory,
        *,
        catalog: IssuerCatalog | None = None,
        concurrency: int = 1,
        official_references: OfficialReferenceManifest | None = None,
    ) -> None:
        self.factory = factory
        self.catalog = catalog
        self.official_references = official_references
        self.producer_version = (
            snapshot_digest(
                {"producer": PRODUCER_VERSION, "official_manifest": official_references.digest}
            )
            if official_references
            else PRODUCER_VERSION
        )
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}
        self._slots = asyncio.Semaphore(concurrency)
        self._poller: asyncio.Task[None] | None = None
        self._closed = False
        self.producer_sha256 = producer_digest()

    async def enqueue(
        self,
        session: AsyncSession,
        doc: Document,
        parsed: ParseResult,
        raw: bytes,
        *,
        check_existing: bool = False,
    ) -> FactProductionJob:
        if hashlib.sha256(raw).hexdigest() != doc.file_hash:
            raise RunStateConflictError("事实输入与原文件摘要不同")
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": _lock_key("queue-facts:" + str(doc.doc_id))},
        )
        existing = await session.scalar(
            select(FactProductionJob).where(
                FactProductionJob.doc_id == doc.doc_id,
                FactProductionJob.producer_version == self.producer_version,
            )
        )
        if existing:
            return existing
        if check_existing:
            await verify_stored_source(session, doc.doc_id, parsed)
        snapshot, digest = freeze_source(parsed)
        if self.official_references is not None:
            snapshot["official_reference"] = await asyncio.to_thread(
                self.official_references.freeze, doc.file_hash
            )
            digest = snapshot_digest(snapshot)
        resolution = identify_issuer(raw, parsed, catalog=self.catalog)
        job = FactProductionJob(
            job_id=uuid.uuid4(),
            doc_id=doc.doc_id,
            producer_version=self.producer_version,
            producer_sha256=self.producer_sha256,
            source_file_sha256=doc.file_hash,
            source_snapshot=snapshot,
            source_snapshot_sha256=digest,
            issuer_evidence=asdict(resolution),
            status="pending" if resolution.identity else "awaiting_entity",
            reason=resolution.reason,
            attempt=0,
            event_seq=0,
        )
        session.add(job)
        await session.flush()
        _event(session, job, "queued" if resolution.identity else "awaiting_entity")
        return job

    async def enqueue_history(
        self,
        session: AsyncSession,
        doc: Document,
        source_id: uuid.UUID,
        filename: str,
        *,
        ocr_enabled: bool,
        issuer_evidence: dict[str, Any] | None = None,
    ) -> FactProductionJob:
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": _lock_key("queue-facts:" + str(doc.doc_id))},
        )
        existing = await session.scalar(
            select(FactProductionJob).where(
                FactProductionJob.doc_id == doc.doc_id,
                FactProductionJob.producer_version == self.producer_version,
            )
        )
        if existing:
            return existing
        payload: dict[str, Any] = {
            "version": "facts-original-reference-v1",
            "ingest_job_id": str(source_id),
            "filename": filename,
            "ocr_enabled": ocr_enabled,
        }
        if issuer_evidence is not None:
            # Supplied by the server's verified acquisition binding, never the
            # client. Freeze provenance with the original source for recovery.
            payload["verified_acquisition_issuer"] = issuer_evidence
        if self.official_references is not None:
            payload["official_reference"] = await asyncio.to_thread(
                self.official_references.freeze, doc.file_hash
            )
        job = FactProductionJob(
            job_id=uuid.uuid4(),
            doc_id=doc.doc_id,
            producer_version=self.producer_version,
            producer_sha256=self.producer_sha256,
            source_file_sha256=doc.file_hash,
            source_snapshot=payload,
            source_snapshot_sha256=snapshot_digest(payload),
            issuer_evidence=issuer_evidence or {"identity": None, "evidence": []},
            status="pending",
            reason="historical_source_pending",
            attempt=0,
            event_seq=0,
        )
        session.add(job)
        await session.flush()
        _event(session, job, "queued")
        return job

    def start(self, job_id: uuid.UUID) -> None:
        if self._closed or job_id in self._tasks:
            return
        task = asyncio.create_task(self.run(job_id))
        self._tasks[job_id] = task

        def completed(done: asyncio.Task[None]) -> None:
            self._tasks.pop(job_id, None)
            if not done.cancelled() and done.exception():
                _logger.error("facts_runner_unavailable", extra={"job_id": str(job_id)})

        task.add_done_callback(completed)

    def start_recovery(self) -> None:
        if self._poller is None:
            self._poller = asyncio.create_task(self._recover())

    async def _recover(self) -> None:
        while not self._closed:
            try:
                async with self.factory() as session:
                    jobs = (
                        await session.scalars(
                            select(FactProductionJob.job_id)
                            .where(
                                FactProductionJob.status.in_(["pending", "running"]),
                                FactProductionJob.producer_version == self.producer_version,
                                FactProductionJob.producer_sha256 == self.producer_sha256,
                            )
                            .order_by(FactProductionJob.created_at)
                            .limit(32)
                        )
                    ).all()
                for job_id in jobs:
                    self.start(job_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                _logger.exception("facts_recovery_unavailable")
            await asyncio.sleep(1)

    async def close(self) -> None:
        self._closed = True
        tasks = list(self._tasks.values()) + ([self._poller] if self._poller else [])
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def run(self, job_id: uuid.UUID) -> None:
        async with self._slots:
            original = await get_job(self.factory, job_id)
            if original.status not in {"pending", "running"}:
                return
            key = _lock_key("produce-facts:" + str(original.doc_id))
            async with self.factory() as owner:
                if not await owner.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key}):
                    return
                token = str(uuid.uuid4())
                try:
                    await self._execute(job_id, token)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    _logger.exception("facts_job_failed", extra={"job_id": str(job_id)})
                    async with self.factory() as session:
                        job = await session.get(FactProductionJob, job_id, with_for_update=True)
                        # 成功提交后回执丢失时，数据库中的成功状态仍是事实。
                        # 只允许当前 owner 将仍运行的作业标失败，不能覆盖已提交结果。
                        if job is not None and job.owner_token == token and job.status == "running":
                            job.status, job.error = (
                                "failed",
                                type(exc).__name__ + ":facts_production_failed",
                            )
                            job.finished_at = datetime.now(UTC)
                            if isinstance(exc, RunStateConflictError):
                                job.reason = "source_or_producer_conflict"
                            elif isinstance(exc, SourceLimitError):
                                job.reason = "source_unavailable"
                            _event(session, job, "failed")
                            await session.commit()
                finally:
                    await owner.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})

    async def _execute(self, job_id: uuid.UUID, token: str) -> None:
        async with self.factory() as session:
            job = await session.get(FactProductionJob, job_id, with_for_update=True)
            if job is None or job.status not in {"pending", "running"}:
                return
            job.owner_token, job.status = token, "running"
            job.attempt += 1
            job.error = None
            _event(session, job, "started")
            await session.commit()
        async with self.factory() as session:
            job = await session.get(FactProductionJob, job_id, with_for_update=True)
            if job is None or job.owner_token != token:
                raise RunStateConflictError("事实作业执行身份已失效")
            if (
                job.producer_sha256 != self.producer_sha256
                or job.producer_version != self.producer_version
            ):
                raise RunStateConflictError("事实处理版本变化，不能重解释冻结输入")
            doc = await session.get(Document, job.doc_id)
            if doc is None or doc.file_hash != job.source_file_sha256:
                raise RunStateConflictError("事实来源版本变化")
            payload = await session.scalar(
                select(FactProductionJob.source_snapshot).where(FactProductionJob.job_id == job_id)
            )
            if (
                not isinstance(payload, dict)
                or snapshot_digest(payload) != job.source_snapshot_sha256
            ):
                raise RunStateConflictError("事实作业冻结输入摘要不匹配")
            verified = payload.get("verified_acquisition_issuer")
            if (
                verified is not None
                and not source_access(verified["acquisition"].get("source_execution_config", {}))[0]
            ):
                raise SourceLimitError("获取来源当前不可消费，冻结作业保留，可在来源恢复后重试")
            if payload.get("version") == "facts-original-reference-v1":
                source = (
                    await session.execute(
                        select(IngestJob.source_data, IngestJob.doc_id).where(
                            IngestJob.job_id == uuid.UUID(payload["ingest_job_id"])
                        )
                    )
                ).first()
                if (
                    source is None
                    or source[1] != job.doc_id
                    or source[0] is None
                    or hashlib.sha256(source[0]).hexdigest() != job.source_file_sha256
                ):
                    raise RunStateConflictError("历史补产原件缺失或摘要变化")
                parsed = await asyncio.to_thread(
                    parse_document,
                    source[0],
                    filename=payload["filename"],
                    ocr_enabled=payload["ocr_enabled"],
                )
                await verify_stored_source(session, job.doc_id, parsed)
                resolution = identify_issuer(source[0], parsed, catalog=self.catalog)
                verified = payload.get("verified_acquisition_issuer")
                if verified is not None:
                    if resolution.reason in {"issuer_conflict", "issuer_identifier_invalid"}:
                        raise RunStateConflictError("重放原件的主体证据存在冲突")
                    _check_identity_evidence(
                        checked_identity(**verified["identity"]), asdict(resolution)
                    )
                job.issuer_evidence = verified or asdict(resolution)
            else:
                parsed = restore_source(payload, job.source_snapshot_sha256)
            if job.entity_id is None:
                declared = job.issuer_evidence.get("identity")
                if not declared:
                    job.status = "awaiting_entity"
                    _event(session, job, "awaiting_entity")
                    await session.commit()
                    return
                identity = checked_identity(**declared)
                entity = await _entity(session, identity)
                if entity is None:
                    job.status, job.reason = (
                        "awaiting_entity",
                        "entity_registration_requires_confirmation",
                    )
                    _event(session, job, "awaiting_entity")
                    await session.commit()
                    return
                job.entity_id, job.entity_namespace, job.entity_value = (
                    entity.entity_id,
                    identity.namespace,
                    identity.value,
                )
            other_entity = await session.scalar(
                select(Fact.entity_id)
                .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
                .join(Table, TableCell.table_id == Table.table_id)
                .where(Table.doc_id == job.doc_id, Fact.entity_id != job.entity_id)
                .limit(1)
            )
            if other_entity is not None:
                raise RunStateConflictError("已有来源事实属于另一主体，禁止静默改绑")
            if job.entity_value is None or job.entity_namespace is None:
                raise RunStateConflictError("事实作业缺少冻结输入或主体绑定")
            observations, accession, reference = restore_official_reference(
                payload.get("official_reference"),
                source_file_sha256=job.source_file_sha256,
                entity_key=job.entity_value,
                namespace=job.entity_namespace,
            )
            if self.official_references is not None and (
                reference is None or reference["manifest_sha256"] != self.official_references.digest
            ):
                raise RunStateConflictError("事实作业缺少所配置的冻结官方输入")
            report = await run_facts_pipeline(
                session,
                entity_id=job.entity_id,
                document_id=job.doc_id,
                parsed=parsed,
                entity_key=job.entity_value,
                llm=None,
                observations=observations,
                accession=accession,
            )
            active_counts = dict(
                (
                    await session.execute(
                        select(Fact.xbrl_agreement, func.count())
                        .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
                        .join(Table, TableCell.table_id == Table.table_id)
                        .where(Table.doc_id == job.doc_id, Fact.superseded_by.is_(None))
                        .group_by(Fact.xbrl_agreement)
                    )
                )
                .tuples()
                .all()
            )
            job.result = {
                "commit": asdict(report.commit),
                "extraction_gaps_written": report.extraction_gaps_written,
                "warnings": report.warnings,
                "independent_source_validation": "completed" if observations else "no_data",
                "official_reference": reference,
                "candidate_validation_counts": dict(
                    Counter(v.agreement.value for v in report.validations)
                ),
                "active_fact_validation_counts": active_counts,
                "model_calls": 0,
                "external_requests": 0,
            }
            job.status, job.reason = (
                "succeeded",
                "completed_with_gaps"
                if report.commit.gaps or report.extraction_gaps_written
                else "completed",
            )
            job.finished_at = datetime.now(UTC)
            _event(session, job, "succeeded")
            await session.commit()

    async def confirm(
        self,
        job_id: uuid.UUID,
        identity: IssuerIdentity,
        *,
        actor: str,
        reason: str,
        entity_id: uuid.UUID | None = None,
    ) -> FactProductionJob:
        identity = checked_identity(identity.namespace, identity.value, identity.name)
        async with self.factory() as session:
            job = await session.get(FactProductionJob, job_id, with_for_update=True)
            if job is None:
                raise NotFoundError("事实作业不存在")
            if job.status != "awaiting_entity":
                raise RunStateConflictError("仅待确认主体的作业可以确认")
            if (
                job.producer_sha256 != self.producer_sha256
                or job.producer_version != self.producer_version
            ):
                raise RunStateConflictError("事实处理版本变化")
            _check_identity_evidence(identity, job.issuer_evidence)
            entity = await _entity(session, identity, entity_id)
            if entity is None:
                raise RunStateConflictError("公司登记仍有歧义或缺少名称")
            job.entity_id, job.entity_namespace, job.entity_value = (
                entity.entity_id,
                identity.namespace,
                identity.value,
            )
            job.confirmation = {
                "actor_declaration": actor,
                "reason": reason,
                "identity": asdict(identity),
                "confirmed_at": datetime.now(UTC).isoformat(),
            }
            job.status, job.reason = "pending", "entity_confirmed"
            _event(session, job, "entity_confirmed")
            await session.commit()
        self.start(job_id)
        return job

    async def retry(self, job_id: uuid.UUID) -> FactProductionJob:
        async with self.factory() as session:
            job = await session.get(FactProductionJob, job_id, with_for_update=True)
            if job is None:
                raise NotFoundError("事实作业不存在")
            if job.status == "failed":
                if (
                    job.producer_sha256 != self.producer_sha256
                    or job.producer_version != self.producer_version
                ):
                    raise RunStateConflictError("事实处理版本变化")
                job.status, job.error, job.finished_at = "pending", None, None
                _event(session, job, "retry_requested")
                await session.commit()
        self.start(job_id)
        return job
