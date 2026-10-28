"""画像证据的冻结契约；运行身份与财务文档类型相互独立。"""

from datetime import date
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import (
    FrozenContract,
    Name,
    Sha256,
    SnapshotArtifact,
    SourceEnvironment,
)


class ProfileSourceRequirement(FrozenContract):
    key: Name
    file_sha256: Sha256
    roles: tuple[Name, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def ordered_roles(self) -> Self:
        if len(set(self.roles)) != len(self.roles):
            raise ValueError("画像来源用途重复")
        object.__setattr__(self, "roles", tuple(sorted(self.roles)))
        return self


class ProfileSource(FrozenContract):
    requirement: ProfileSourceRequirement
    environment: SourceEnvironment
    doc_id: UUID
    job_id: UUID
    original_bytes: int = Field(gt=0, strict=True)
    source_kind: Literal["html_filing", "native_pdf", "scanned_pdf", "unknown"]
    parser_version: Name
    reader_receipt_sha256: Sha256
    evidence_text: Name
    evidence_anchor: Name
    published_on: date | None = None
    publication_evidence_sha256: Sha256 | None = None
    event_on: date | None = None

    @model_validator(mode="after")
    def paired_publication(self) -> Self:
        if (self.published_on is None) != (self.publication_evidence_sha256 is None):
            raise ValueError("公开日期与该原件日期证据必须成对")
        return self


class ProfileEvidenceBundle(FrozenContract):
    schema_version: Literal["bound_multisource_v1"] = "bound_multisource_v1"
    business_policy_version: Name
    entity_id: UUID
    issuer_key: Name
    identity_evidence_sha256: Sha256
    applicable_on: date
    applicability_evidence_sha256: Sha256 | None = None
    required_sources: tuple[ProfileSourceRequirement, ...] = Field(min_length=1, max_length=100)
    primary_source_key: Name
    sources: tuple[ProfileSource, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def coherent_sources(self) -> Self:
        expected = {r.key: r for r in self.required_sources}
        if len(expected) != len(self.required_sources) or self.primary_source_key not in expected:
            raise ValueError("必需来源键重复或缺主财务原件")
        for values in (self.required_sources, tuple(s.requirement for s in self.sources)):
            if len({r.file_sha256 for r in values}) != len(values):
                raise ValueError("同一原件多用途必须合并，不得换键重复登记")
        seen_keys, seen_docs, seen_jobs = set(), set(), set()
        for source in self.sources:
            key = source.requirement.key
            doc = (source.environment.binding_sha256, source.doc_id)
            job = (source.environment.binding_sha256, source.job_id)
            if key in seen_keys or doc in seen_docs or job in seen_jobs:
                raise ValueError("画像来源键或运行身份重复")
            if expected.get(key) != source.requirement:
                raise ValueError("实际来源与冻结必需范围不符")
            seen_keys.add(key)
            seen_docs.add(doc)
            seen_jobs.add(job)
        object.__setattr__(
            self, "required_sources", tuple(sorted(expected.values(), key=lambda r: r.key))
        )
        object.__setattr__(
            self, "sources", tuple(sorted(self.sources, key=lambda s: s.requirement.key))
        )
        return self

    @property
    def primary(self) -> ProfileSource | None:
        return next((s for s in self.sources if s.requirement.key == self.primary_source_key), None)

    def gaps(self, available_on: date, cutoff: date) -> tuple[str, ...]:
        present = {s.requirement.key for s in self.sources}
        missing = [f"missing_source:{r.key}" for r in self.required_sources if r.key not in present]
        missing += [
            f"missing_publication:{s.requirement.key}"
            for s in self.sources
            if s.published_on is None
        ]
        if self.applicability_evidence_sha256 is None:
            missing.append("missing_applicability_review")
        if any(s.published_on and s.published_on > available_on for s in self.sources):
            missing.append("profile_before_source_publication")
        if available_on > cutoff:
            missing.append("not_available_at_cutoff")
        return tuple(missing)

    def validate_snapshot(self, artifact: SnapshotArtifact) -> None:
        if self.entity_id != artifact.snapshot.analysis.entity_id:
            raise ValueError("画像主体与财务快照不符")
        primary = self.primary
        if primary is None:
            return  # 正常缺项由 gaps 表达，不能伪造主原件身份。
        matches = [d for d in artifact.snapshot.analysis.documents if d.doc_id == primary.doc_id]
        if (
            primary.environment != artifact.snapshot.environment
            or len(matches) != 1
            or matches[0].file_sha256 != primary.requirement.file_sha256
            or matches[0].original_bytes != primary.original_bytes
            or matches[0].parser_version != primary.parser_version
            or matches[0].source_kind != primary.source_kind
        ):
            raise ValueError("画像主原件与冻结财务来源身份不符")
