"""Frozen acquisition identity, resource and discovery contracts."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class IssuerKey(FrozenModel):
    namespace: Literal["cn-sse", "cn-szse", "cn-bse"]
    value: str = Field(pattern=r"^[0-9]{6}$")


class AcquisitionRequest(FrozenModel):
    request_id: uuid.UUID
    issuer: IssuerKey
    fiscal_year: int = Field(ge=1990, le=2100)
    report_type: Literal["annual"] = "annual"
    source_id: Literal["cninfo"] = "cninfo"
    as_of: datetime | None = None
    version_policy: Literal["latest_qualified_as_of"] = "latest_qualified_as_of"

    @model_validator(mode="after")
    def aware_cutoff(self) -> AcquisitionRequest:
        if self.as_of is not None and self.as_of.utcoffset() is None:
            raise ValueError("信息截止时点必须包含时区")
        return self

    def freeze(self, accepted_at: datetime) -> AcquisitionIntent:
        return AcquisitionIntent(
            **self.model_dump(exclude={"as_of"}), as_of=self.as_of or accepted_at
        )


class AcquisitionIntent(AcquisitionRequest):
    as_of: datetime


class SourcePolicy(FrozenModel):
    version: Literal["cninfo-acquisition-v1"] = "cninfo-acquisition-v1"
    source_id: Literal["cninfo"] = "cninfo"
    query_url: Literal["https://www.cninfo.com.cn/new/hisAnnouncement/query"] = (
        "https://www.cninfo.com.cn/new/hisAnnouncement/query"
    )
    issuer_url: Literal["https://www.cninfo.com.cn/new/information/topSearch/query"] = (
        "https://www.cninfo.com.cn/new/information/topSearch/query"
    )
    attachment_origin: Literal["https://static.cninfo.com.cn"] = "https://static.cninfo.com.cn"
    user_agent: str = "FinTrace/0.1 (official annual report acquisition)"
    page_size: int = Field(default=30, ge=1, le=30)
    max_pages: int = Field(default=12, ge=1, le=100)
    max_http_requests: int = Field(default=24, ge=1, le=200)
    max_metadata_bytes: int = Field(default=4 * 1024 * 1024, ge=1)
    max_file_bytes: int = Field(default=32 * 1024 * 1024, ge=1)
    request_interval_s: int = Field(default=1, ge=1)
    timeout_s: int = Field(default=30, ge=1, le=120)
    max_concurrent_transfers: Literal[1] = 1
    max_staging_bytes: int = Field(default=64 * 1024 * 1024, ge=1)
    retention_hours: int = Field(default=24, ge=1)
    qualification_reference: str = Field(min_length=1)

    @property
    def sha256(self) -> str:
        return digest(self.model_dump(mode="json"))


class IssuerRecord(FrozenModel):
    issuer: IssuerKey
    name: str
    org_id: str
    observed_at: datetime
    source_record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Candidate(FrozenModel):
    schema_version: Literal["acquisition-candidate-v1"] = "acquisition-candidate-v1"
    source_id: Literal["cninfo"] = "cninfo"
    candidate_id: str
    attachment_id: str
    issuer: IssuerKey
    org_id: str
    title: str
    fiscal_year: int | None
    report_type: Literal["annual_full", "other"]
    language: Literal["zh", "other"]
    disclosed_at: datetime
    timestamp_precision: Literal["date"] = "date"
    observed_at: datetime
    revision_kind: Literal["original", "revised"]
    source_record_sha256: str
    evidence_ref: str

    def available_at(self, cutoff: datetime) -> bool:
        # 巨潮 announcementTime 表示披露日期，不声称具有日内发布时间精度。
        return self.disclosed_at + timedelta(days=1) <= cutoff


class DiscoveryResult(FrozenModel):
    candidates: tuple[Candidate, ...]
    coverage_complete: bool
    pages: int
    http_requests: int
    observed_at: datetime
    evidence_refs: tuple[str, ...]


class ControlRequest(FrozenModel):
    request_id: uuid.UUID
    expected_version: int = Field(ge=1)


class ConfirmRequest(ControlRequest):
    candidate_id: str = Field(min_length=1, max_length=200)
    source_record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=3, max_length=2000)


class ResumeRequest(ControlRequest):
    retry_ingest: bool = False


class SelectionDecision(FrozenModel):
    request_id: uuid.UUID
    candidate: Candidate
    discovery_sha256: str
    actor: str
    reason: str
    confirmed_at: datetime


class Selection(FrozenModel):
    status: Literal["selected", "not_found", "awaiting_confirmation", "coverage_incomplete"]
    candidate: Candidate | None = None
    reason: str


def eligible_candidates(
    intent: AcquisitionIntent, result: DiscoveryResult
) -> tuple[Candidate, ...]:
    matches = {
        (c.candidate_id, c.source_record_sha256): c
        for c in result.candidates
        if c.issuer == intent.issuer
        and c.fiscal_year == intent.fiscal_year
        and c.report_type == "annual_full"
        and c.language == "zh"
        and c.available_at(intent.as_of)
    }
    return tuple(matches.values())


def select_candidate(
    intent: AcquisitionIntent, result: DiscoveryResult, *, decision: SelectionDecision | None = None
) -> Selection:
    if not result.coverage_complete:
        return Selection(status="coverage_incomplete", reason="官方候选检索范围尚未完整")
    observations: dict[str, dict[str, Any]] = {}
    for candidate in result.candidates:
        identity = candidate.model_dump(exclude={"observed_at", "evidence_ref"})
        prior = observations.setdefault(candidate.candidate_id, identity)
        if prior != identity:
            if decision is not None:
                raise ValueError("同一公告的来源身份存在冲突，候选确认不能覆盖")
            return Selection(status="awaiting_confirmation", reason="同一公告的来源身份存在冲突")
    matches = {
        (c.candidate_id, c.source_record_sha256): c for c in eligible_candidates(intent, result)
    }
    if decision is not None:
        if (
            decision.discovery_sha256 != digest(result.model_dump(mode="json"))
            or decision.candidate not in matches.values()
        ):
            raise ValueError("确认与冻结候选、检索范围或截止时点不一致")
        return Selection(
            status="selected",
            candidate=decision.candidate,
            reason="操作者确认合格全文版本；原始候选与修订证据保留",
        )
    if len(matches) == 1:
        return Selection(
            status="selected", candidate=next(iter(matches.values())), reason="唯一合格全文"
        )
    if matches:
        return Selection(status="awaiting_confirmation", reason="多个全文候选的修订关系待核对")
    same_day = any(
        c.issuer == intent.issuer
        and c.fiscal_year == intent.fiscal_year
        and c.report_type == "annual_full"
        and c.language == "zh"
        and c.disclosed_at <= intent.as_of < c.disclosed_at + timedelta(days=1)
        for c in result.candidates
    )
    return Selection(
        status="awaiting_confirmation" if same_day else "not_found",
        reason="来源日期无法证明日内可得时点" if same_day else "完整检索未发现合格全文",
    )


def annual_title(
    title: str,
) -> tuple[int | None, Literal["annual_full", "other"], Literal["zh", "other"]]:
    normalized = re.sub(r"\s|<[^>]+>", "", title)
    year = re.search(r"((?:19|20)\d{2})年(?:年度报告|年报)", normalized)
    language: Literal["zh", "other"] = (
        "other" if re.search(r"英文|英语|English", normalized, re.I) else "zh"
    )
    full = bool(year) and not re.search(r"摘要|公告|说明|提示|审计报告|董事会", normalized)
    return int(year[1]) if year else None, "annual_full" if full else "other", language


def observed_now() -> datetime:
    return datetime.now(UTC)
