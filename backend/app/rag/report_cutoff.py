"""Resolve verified annual-report versions inside the authorized request scope."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition.contracts import Candidate
from app.acquisition.verification import VERSION
from app.db.models.acquisition import ReportDisclosure, ReportDocumentBinding
from app.db.models.ingest import Document
from app.rag.models import HistoricalFactRevision


@dataclass(frozen=True, slots=True)
class ReportCutoff:
    selected: frozenset[UUID] = frozenset()
    gap: str | None = None
    historical_fact_revisions: tuple[HistoricalFactRevision, ...] = ()


@dataclass(frozen=True, slots=True)
class _Publication:
    file_hash: str
    version: int
    predecessor: UUID | None
    candidate: Candidate

    @property
    def family(self) -> tuple[str, str, int | None]:
        issuer = self.candidate.issuer
        return issuer.namespace, issuer.value, self.candidate.fiscal_year


def _latest_version(available: dict[UUID, _Publication]) -> UUID | None:
    """Use the known replacement chain to establish a unique eligible head."""
    head_id = max(available, key=lambda doc: available[doc].version)
    current = available[head_id]
    visited = {head_id}
    while (predecessor_id := current.predecessor) is not None and predecessor_id in available:
        visited.add(predecessor_id)
        current = available[predecessor_id]
    return head_id if visited == available.keys() else None


async def resolve_report_cutoff(
    session: AsyncSession, allowed: frozenset[UUID], cutoff: datetime
) -> ReportCutoff:
    """Use only persisted disclosure bindings whose bytes and content were verified."""
    rows = await session.execute(
        select(
            Document.doc_id,
            Document.file_hash,
            Document.version,
            Document.supersedes_id,
            ReportDocumentBinding.verification,
            ReportDisclosure,
        )
        .join(
            ReportDocumentBinding,
            (ReportDocumentBinding.doc_id == Document.doc_id)
            & (ReportDocumentBinding.file_sha256 == Document.file_hash)
            & (ReportDocumentBinding.byte_count == Document.byte_size),
        )
        .join(
            ReportDisclosure, ReportDisclosure.disclosure_id == ReportDocumentBinding.disclosure_id
        )
        .where(Document.doc_id.in_(allowed), ReportDocumentBinding.status == "content_verified")
    )
    publications: dict[UUID, _Publication] = {}
    for doc_id, file_hash, version, predecessor, verification, disclosure in rows:
        if (
            not isinstance(verification, dict)
            or verification.get("version") != VERSION
            or verification.get("qualified") is not True
            or verification.get("doc_id") != str(doc_id)
            or verification.get("file_sha256") != file_hash
        ):
            continue
        try:
            candidate = Candidate.model_validate(disclosure.candidate)
        except ValidationError:
            continue
        if (
            candidate.source_id != disclosure.source_id
            or candidate.candidate_id != disclosure.candidate_id
            or candidate.attachment_id != disclosure.attachment_id
            or candidate.source_record_sha256 != disclosure.source_record_sha256
            or candidate.disclosed_at.utcoffset() is None
            or candidate.fiscal_year is None
            or candidate.report_type != "annual_full"
            or candidate.language != "zh"
        ):
            continue
        issuer = verification.get("issuer")
        identity = issuer.get("identity") if isinstance(issuer, dict) else None
        covers = verification.get("cover_titles")
        if (
            not isinstance(identity, dict)
            or (identity.get("namespace"), identity.get("value"))
            != (candidate.issuer.namespace, candidate.issuer.value)
            or not isinstance(covers, list)
            or not covers
            or any(
                not isinstance(cover, dict) or cover.get("fiscal_year") != candidate.fiscal_year
                for cover in covers
            )
        ):
            continue
        observation = _Publication(file_hash, version, predecessor, candidate)
        if prior := publications.get(doc_id):
            # Reobserving an announcement may change evidence references and observation times.
            ignored = {"observed_at", "evidence_ref"}
            if prior.candidate.model_dump(exclude=ignored) != candidate.model_dump(exclude=ignored):
                return ReportCutoff(gap="AUTHORITY_MISMATCH：同一文档的披露身份存在冲突")
        publications[doc_id] = observation

    if publications.keys() != allowed:
        return ReportCutoff(gap="AUTHORITY_MISMATCH：所选文档缺少可验证的披露时间证明")
    families: dict[tuple[str, str, int | None], dict[UUID, _Publication]] = {}
    for doc_id, record in publications.items():
        previous = publications.get(record.predecessor) if record.predecessor is not None else None
        if previous is not None and (
            previous.family != record.family
            or previous.version != record.version - 1
            or previous.candidate.disclosed_at > record.candidate.disclosed_at
            or record.candidate.revision_kind != "revised"
        ):
            return ReportCutoff(gap="AUTHORITY_MISMATCH：已选报告的修订链与披露记录不一致")
        families.setdefault(record.family, {})[doc_id] = record
    selected = set()
    for family in families.values():
        available = {
            doc: record for doc, record in family.items() if record.candidate.available_at(cutoff)
        }
        if not available:
            continue
        latest = _latest_version(available)
        if latest is None:
            return ReportCutoff(gap="MULTIPLE_VALUES：截止时点前的报告版本关系无法唯一核实")
        selected.add(latest)
    if not selected:
        return ReportCutoff(gap="PERIOD_UNRESOLVED：截止时点尚无已验证可得的报告")
    historical = tuple(
        HistoricalFactRevision(parent, publications[parent].file_hash, doc_id, record.file_hash)
        for doc_id, record in sorted(publications.items())
        if (parent := record.predecessor) is not None
        and parent in selected
        and not record.candidate.available_at(cutoff)
    )
    return ReportCutoff(frozenset(selected), historical_fact_revisions=historical)
