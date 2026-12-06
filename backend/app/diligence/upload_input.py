"""Register P7 inputs from the reviewed, currently authorized product PDF."""

import asyncio
import hashlib
from datetime import date
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.a_share import admit_reports
from app.api.product_access import lock_allowed_documents
from app.api.schemas.read_models import InputSummaryView
from app.config.models import AShareReport
from app.config.settings import resolve_backend_path
from app.conversations.materials import current_sources, load_selected
from app.db.models.diligence import DiligenceInput
from app.db.models.ingest import Document
from app.diligence import input_access, store
from app.diligence.contracts import (
    AnalysisPeriod,
    AnalysisScope,
    DocumentRef,
    SourceEnvironment,
    SubjectNameSnapshot,
)
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.protocol import ComputationGuard, ResourcePolicy
from app.diligence.snapshot import _read_transaction
from app.errors import ConfigError, ForbiddenError, NotFoundError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.runs.budget import BudgetError, parse_limits
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import schema_digest

UPLOAD_INPUT = "p7:reviewed-product-upload"


class UploadedDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: UUID
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_version: int = Field(ge=1, strict=True)


class UploadedInputReview(BaseModel):
    input: InputSummaryView
    source: UploadedDocumentRequest
    filename: str | None
    ticker: str
    fiscal_year: int


class UploadPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy: BusinessPolicy
    resources: ResourcePolicy
    budget_limits: dict[str, str]


def annual_analysis_periods(year: int) -> tuple[AnalysisPeriod, ...]:
    return (
        AnalysisPeriod(kind="duration", start=date(year - 1, 1, 1), end=date(year - 1, 12, 31)),
        AnalysisPeriod(kind="duration", start=date(year, 1, 1), end=date(year, 12, 31)),
        AnalysisPeriod(kind="point_in_time", start=None, end=date(year, 12, 31)),
    )


async def authorize_document(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    doc_id: UUID,
) -> None:
    entry = getattr(request.state, "product_access_entry", None)
    if entry is None or entry.governance_principal_id != principal.principal_id:
        raise ForbiddenError("请登录与当前操作者匹配的财报工作台身份，再核对上传材料")
    if doc_id not in await lock_allowed_documents(session, entry, {doc_id}):
        raise NotFoundError("材料不存在或不在当前身份的授权范围")


async def reviewed_source(
    session: AsyncSession,
    request: Request,
    source: UploadedDocumentRequest,
) -> AShareReport:
    profile = request.app.state.config.file.answer_synthesis.a_share_profile
    if profile is None:
        raise ConfigError("当前部署未登记 A 股年度原件审核范围")
    identities = await current_sources(session, {source.doc_id}, lock=True)
    identity = next(iter(identities), None)
    if identity is None or (identity.document_hash, identity.source_version) != (
        source.source_sha256,
        source.source_version,
    ):
        raise ValidationError("材料版本或原件摘要不匹配，请从导入页重新选择")
    docs = await admit_reports(session, profile, await load_selected(session, identities))
    reviewed = next(item for item in profile.reports if item.doc_id == source.doc_id)
    if reviewed.fiscal_year not in {p.fiscal_year for p in docs[0].annual_periods}:
        raise ValidationError("发行主体或财年尚未通过事实核对")
    return reviewed


async def register_uploaded_input(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    source: UploadedDocumentRequest,
) -> UploadedInputReview:
    config = request.app.state.config.file.p7
    if not config.upload_input_policy_file:
        raise ConfigError("当前部署未登记上传材料的尽调政策及预算上限")
    try:
        path = resolve_backend_path(config.upload_input_policy_file)
        raw = await asyncio.to_thread(path.read_bytes)
        if hashlib.sha256(raw).hexdigest() != config.upload_input_policy_sha256:
            raise ValueError("政策摘要不匹配")
        policy = UploadPolicy.model_validate_json(raw)
        limits = parse_limits(policy.budget_limits)
        ceiling = {key.value: str(value) for key, value in limits.items()}
    except (OSError, ValueError, BudgetError) as exc:
        raise ConfigError("上传材料的尽调政策或预算登记无效") from exc

    await load_current_principal(
        session,
        principal.principal_id,
        required_authorization_version=principal.authorization_version,
        required_permissions=(Permission.CREATE_RUN,),
    )
    await authorize_document(session, request, principal, source.doc_id)
    reviewed = await reviewed_source(session, request, source)
    document = await session.get(Document, source.doc_id)
    if document is None:
        raise NotFoundError("未找到已摄取的原件")
    subject = (
        SubjectNameSnapshot(
            name=reviewed.issuer_name,
            source="cn-pdf-issuer-name",
            document_sha256=source.source_sha256,
        )
        if reviewed.issuer_name
        else None
    )
    year = reviewed.fiscal_year
    analysis = AnalysisScope(
        entity_id=reviewed.entity_id,
        scope="consolidated",
        currency="CNY",
        periods=annual_analysis_periods(year),
        documents=(
            DocumentRef(
                doc_id=source.doc_id,
                file_sha256=source.source_sha256,
                version=source.source_version,
                source_kind="native_pdf",
                original_bytes=document.byte_size,
                parser_version=reviewed.parser_version,
            ),
        ),
        subject_name=subject,
    )
    identity = await session.execute(text("SELECT current_database(), current_schema()"))
    db_name, schema = identity.one()
    revisions = await session.scalars(
        text("SELECT version_num FROM alembic_version ORDER BY version_num")
    )
    environment = SourceEnvironment(
        binding_sha256=canonical_args_sha256(
            {"database": db_name, "schema": schema, "policy": config.upload_input_policy_sha256}
        ),
        schema_sha256=await schema_digest(session, schema),
        migration_revisions=tuple(revisions),
        validation_version="p5-qualified-cell-v1",
    )
    resources = policy.resources
    try:
        resources.check("documents", 1)
        async with asyncio.timeout(resources.sql_timeout_ms / 1000):
            result = await _read_transaction(
                session,
                environment,
                analysis,
                policy.policy.equations.decimal,
                resources,
                ComputationGuard(resources, lambda: False),
            )
        if not result.artifact.snapshot.facts:
            raise ValidationError("这份材料尚无通过原格核对的财务事实")
        inputs = DiligenceInputs(target=result.artifact, policy=policy.policy, resources=resources)
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"p7:upload-input:{inputs.sha256}"},
        )
        existing = await session.get(DiligenceInput, inputs.sha256)
        sha = await store.register_inputs(session, inputs, prepared_by=UPLOAD_INPUT)
    except (TimeoutError, ValueError) as exc:
        raise ValidationError("原件或事实未通过上传尽调输入校验") from exc
    if existing is None:
        await input_access.set_input_grant(
            session,
            input_sha256=sha,
            principal_id=principal.principal_id,
            budget_limits=ceiling,
            granted_by=UPLOAD_INPUT,
        )
    grant = await input_access._grant_for(session, principal.principal_id, sha)
    return UploadedInputReview(
        input=input_access._summary(sha, inputs, grant),
        source=source,
        filename=document.filename,
        ticker=reviewed.ticker,
        fiscal_year=year,
    )
