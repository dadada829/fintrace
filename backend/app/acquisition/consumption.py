"""Pass a creator's published report identity to an explicitly requested fact job."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition.availability import source_access
from app.acquisition.contracts import AcquisitionIntent, IssuerRecord, digest
from app.acquisition.verification import VERSION
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.ingest import Document
from app.db.models.runs import Run
from app.errors import RunStateConflictError


async def verified_fact_issuer(
    session: AsyncSession, document: Document, *, creator: str | None
) -> dict[str, Any] | None:
    """Only server-owned publication evidence may supplement issuer recognition.

    This does not create facts during acquisition, infer identity from a question,
    or treat product uploads as acquisitions. The existing fact endpoint calls it
    only after document authorization and an explicit processing request.
    """
    if creator is None:
        return None
    rows = (
        await session.execute(
            select(AcquisitionJob, ReportDocumentBinding, Run.execution_config)
            .join(
                ReportDocumentBinding, AcquisitionJob.binding_id == ReportDocumentBinding.binding_id
            )
            .join(Run, Run.run_id == AcquisitionJob.run_id)
            .where(
                AcquisitionJob.creator == creator,
                AcquisitionJob.stage == "completed",
                AcquisitionJob.access_granted.is_(True),
                ReportDocumentBinding.doc_id == document.doc_id,
                ReportDocumentBinding.status == "content_verified",
            )
            .order_by(AcquisitionJob.created_at.desc())
        )
    ).all()
    if not rows:
        return None
    identities = set()
    result = None
    for acquisition, binding, execution_config in rows:
        if not source_access(execution_config)[0]:
            continue
        proof = binding.verification
        intent = AcquisitionIntent.model_validate(acquisition.intent)
        issuer = IssuerRecord.model_validate(acquisition.issuer_record)
        body_identity = proof["issuer"]["identity"]
        if (
            proof["version"] != VERSION
            or not proof["qualified"]
            or proof["doc_id"] != str(document.doc_id)
            or proof["file_sha256"] != document.file_hash
            or binding.file_sha256 != document.file_hash
            or issuer.issuer != intent.issuer
            or (body_identity["namespace"], body_identity["value"])
            != (intent.issuer.namespace, intent.issuer.value)
        ):
            raise RunStateConflictError("已发布获取身份与事实文档不一致")
        identities.add((body_identity["namespace"], body_identity["value"]))
        if result is None:
            result = {
                "version": "acquisition-fact-issuer-v1",
                "reason": "verified_acquisition_identity",
                "identity": {**body_identity, "name": issuer.name},
                "evidence": proof["issuer"]["evidence"],
                "acquisition": {
                    "acquisition_id": str(acquisition.acquisition_id),
                    "binding_id": str(binding.binding_id),
                    "verification_version": proof["version"],
                    "verification_sha256": digest(proof),
                    "file_sha256": document.file_hash,
                    "directory_record_sha256": issuer.source_record_sha256,
                    "name_source": "frozen official issuer directory; display name",
                    "source_execution_config": {
                        key: execution_config.get(key)
                        for key in (
                            "source_deployment_id",
                            "source_manifest_file",
                            "source_manifest_sha256",
                        )
                    },
                },
            }
    if len(identities) > 1:
        raise RunStateConflictError("同一文档的已发布公司身份存在冲突")
    return result
