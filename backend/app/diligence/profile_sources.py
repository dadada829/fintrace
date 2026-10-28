"""登记时核验画像来源；连接和预先批准的依据只由服务端提供。"""

import asyncio
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.ingest import Block, Document
from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_evidence import ProfileSource
from app.runs.isolation import EnvironmentBinding, verify_environment


@dataclass(frozen=True)
class ProfileSourceEnvironment:
    factory: async_sessionmaker[AsyncSession]
    binding: EnvironmentBinding
    # 部署回执核验后的 (doc_id -> parser_version)，数据库没有此版本列。
    parser_versions: Mapping[UUID, str]


@dataclass(frozen=True)
class ProfileSourceContext:
    environments: Mapping[str, ProfileSourceEnvironment]
    # 准备方冻结范围、主体／日期映射及技术回执后登记；不能来自HTTP请求。
    approved_bundle_hashes: frozenset[str]
    approved_review_hashes: frozenset[str]
    evidence: Mapping[str, bytes]


async def verify_profile_sources(inputs: DiligenceInputs, context: ProfileSourceContext) -> None:
    profiles = (inputs.target_profile, *(p.profile for p in inputs.peers))
    grouped: dict[str, list[ProfileSource]] = {}
    financial_primaries: set[str] = set()
    for profile in profiles:
        if profile is None or profile.evidence_bundle is None:
            continue
        bundle = profile.evidence_bundle
        if bundle.primary is not None:
            financial_primaries.add(bundle.primary.sha256)
        if bundle.sha256 not in context.approved_bundle_hashes:
            raise ValueError("画像来源范围及身份映射未经服务端准备方登记")
        if (
            profile.receipt
            and inputs.admits(profile.receipt)
            and profile.receipt.sha256 not in context.approved_review_hashes
        ):
            raise ValueError("完整画像复核未经服务端登记")
        digests = [bundle.identity_evidence_sha256, bundle.applicability_evidence_sha256]
        for source in bundle.sources:
            digests.extend((source.reader_receipt_sha256, source.publication_evidence_sha256))
            grouped.setdefault(source.environment.binding_sha256, []).append(source)
        for digest in digests:
            if digest is not None:
                raw = context.evidence.get(digest)
                if raw is None or hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError("画像依据缺少实际冻结内容或摘要不符")
    for fingerprint, sources in grouped.items():
        environment = context.environments.get(fingerprint)
        if environment is None or environment.binding.purpose != "p4-retrieval-readonly":
            raise ValueError("画像来源没有登记的受限只读连接")
        binding = environment.binding
        if binding.fingerprint != fingerprint:
            raise ValueError("画像连接绑定不符")
        await verify_environment(environment.factory, binding)
        async with asyncio.timeout(inputs.resources.sql_timeout_ms / 1000):
            async with environment.factory() as session, session.begin():
                await session.execute(
                    text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                )
                for source in sources:
                    if (
                        source.environment.schema_sha256 != binding.schema_sha256
                        or source.environment.migration_revisions
                        != tuple(binding.migration_revisions)
                        or (
                            source.environment.validation_version != "p5-profile-source-v1"
                            and not (
                                source.sha256 in financial_primaries
                                and source.environment.validation_version == "p5-qualified-cell-v1"
                            )
                        )
                        or environment.parser_versions.get(source.doc_id) != source.parser_version
                    ):
                        raise ValueError("画像来源schema、解析或核验版本不符")
                    doc = await session.get(Document, source.doc_id)
                    if (
                        doc is None
                        or doc.file_hash != source.requirement.file_sha256
                        or doc.byte_size != source.original_bytes
                        or str(doc.source_kind) != source.source_kind
                    ):
                        raise ValueError("画像真实文档身份不符")
                    row = (
                        (
                            await session.execute(
                                text(
                                    "SELECT doc_id,file_hash,status,"
                                    "octet_length(source_data) AS size "
                                    "FROM ingest_jobs WHERE job_id=:job"
                                ),
                                {"job": source.job_id},
                            )
                        )
                        .mappings()
                        .one_or_none()
                    )
                    if (
                        row is None
                        or row["doc_id"] != source.doc_id
                        or row["file_hash"] != source.requirement.file_sha256
                        or row["status"] != "succeeded"
                        or row["size"] != source.original_bytes
                    ):
                        raise ValueError("画像作业未成功绑定原件")
                    original = await session.scalar(
                        text("SELECT source_data FROM ingest_jobs WHERE job_id=:job"),
                        {"job": source.job_id},
                    )
                    if (
                        not isinstance(original, bytes)
                        or hashlib.sha256(original).hexdigest() != source.requirement.file_sha256
                    ):
                        raise ValueError("画像原件字节摘要不符")
                    # HTML/XML使用真实锚点；PDF使用明确的块UUID，定位不能由任意字符串伪造。
                    query = select(Block.block_id).where(
                        Block.doc_id == source.doc_id,
                        Block.text.contains(source.evidence_text, autoescape=True),
                    )
                    if source.source_kind in ("native_pdf", "scanned_pdf"):
                        try:
                            block_id = UUID(source.evidence_anchor.removeprefix("block:"))
                        except ValueError as exc:
                            raise ValueError("PDF画像依据须定位真实版面块") from exc
                        query = query.where(Block.block_id == block_id)
                    else:
                        query = query.where(Block.source_anchor == source.evidence_anchor)
                    if await session.scalar(query.limit(1)) is None:
                        raise ValueError("画像依据没有对应的真实原文与位置")
        await verify_environment(environment.factory, binding)
