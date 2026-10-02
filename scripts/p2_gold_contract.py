"""P2 金标准 v1：严格格式、冻结输入、人工审批和固定分母。"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, Field(min_length=1)]
Number = Annotated[str, Field(pattern=r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


def timestamp(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("时间必须含时区")
    return result


class Artifact(StrictModel):
    path: Text
    sha256: Digest
    source_url: Annotated[str, Field(pattern=r"^https://\S+$")]

    @model_validator(mode="after")
    def relative_path(self) -> Artifact:
        path = PurePosixPath(self.path)
        if path.is_absolute() or ".." in path.parts or "\\" in self.path or ":" in self.path:
            raise ValueError("artifact 路径必须是仓库内的相对 POSIX 路径")
        return self

    def read(self, root: Path) -> bytes:
        path = (root / self.path).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("artifact 解析路径越出仓库")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != self.sha256:
            raise ValueError(f"artifact hash 不一致：{self.path}")
        return data


class Reference(Artifact):
    kind: Literal["sec_companyfacts", "sina"]
    statement: Literal["资产负债表", "利润表", "现金流量表"] | None = None
    accession: str | None = None

    @model_validator(mode="after")
    def context(self) -> Reference:
        if self.kind == "sina" and self.statement is None:
            raise ValueError("新浪缓存必须标明报表类型")
        return self


class GoldDocument(StrictModel):
    document_id: Text
    entity_key: Text
    market: Literal["SEC", "A_SHARE"]
    industry: Text
    report_year: int = Field(ge=1990, le=2100)
    report_type: Literal["annual"]
    split: Literal["development", "holdout"]
    previously_consumed: bool
    source_kind: Literal["html_filing", "native_pdf"]
    artifact: Artifact
    references: list[Reference]

    @model_validator(mode="after")
    def unused_holdout(self) -> GoldDocument:
        if self.split == "holdout" and self.previously_consumed:
            raise ValueError("已消费文档不能追认为未见 holdout")
        if self.market == "SEC" and not self.entity_key.isdigit():
            raise ValueError("SEC entity_key 必须为 CIK")
        return self


class Locator(StrictModel):
    table_ordinal: int = Field(ge=0)
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    page: int | None = Field(default=None, ge=1)
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)

    @model_validator(mode="after")
    def geometry(self) -> Locator:
        if (self.page is None) != (self.bbox is None):
            raise ValueError("PDF page 与 bbox 必须同时提供")
        if self.bbox is not None:
            x0, y0, x1, y1 = self.bbox
            if not all(Decimal(str(v)).is_finite() for v in self.bbox) or x1 <= x0 or y1 <= y0:
                raise ValueError("bbox 必须是有限非空矩形")
        return self


class GoldFact(StrictModel):
    case_id: Text
    document_id: Text
    metric_code: Text
    scope: Literal["consolidated", "parent"]
    period_type: Literal["point_in_time", "duration", "average"]
    period_start: str | None
    period_end: Text
    unit: Text
    scale: int = Field(gt=0)
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    value: Number | None
    availability: Literal["available", "source_unavailable"]
    unavailable_reason: Text | None
    sources: list[Locator]
    annotation_origin: Text

    @model_validator(mode="after")
    def complete_identity(self) -> GoldFact:
        from datetime import date

        end = date.fromisoformat(self.period_end)
        start = date.fromisoformat(self.period_start) if self.period_start else None
        if end.isoformat() != self.period_end or (
            start is not None and start.isoformat() != self.period_start
        ):
            raise ValueError("日期必须逐字采用 YYYY-MM-DD")
        if (self.period_type == "point_in_time" and start is not None) or (
            self.period_type != "point_in_time" and (start is None or start > end)
        ):
            raise ValueError("期间类型、起点与终点不一致")
        if self.availability == "available":
            if self.value is None or not self.sources or self.unavailable_reason is not None:
                raise ValueError("可用事实必须有真值、来源；不可标排除理由")
        elif self.value is not None or self.sources or self.unavailable_reason is None:
            raise ValueError("不可用事实须有预先排除理由，且不可填写真值或来源")
        return self

    @property
    def identity(self) -> tuple[object, ...]:
        return (
            self.document_id,
            self.metric_code,
            self.scope,
            self.period_type,
            self.period_start,
            self.period_end,
            self.unit,
            self.scale,
            self.currency,
        )


class GoldManifest(StrictModel):
    schema_version: Literal["p2-gold-v1"]
    dataset_id: Text
    purpose: Literal["pilot", "core"]
    frozen_at: Text
    documents: list[GoldDocument] = Field(min_length=1)
    facts: list[GoldFact] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_cases(self) -> GoldManifest:
        timestamp(self.frozen_at)
        docs = {d.document_id: d for d in self.documents}
        if len(docs) != len(self.documents) or len(
            {d.artifact.sha256 for d in self.documents}
        ) != len(docs):
            raise ValueError("文档 ID/hash 重复；同一原报告不能拆作独立样本")
        if len(
            {(d.market, d.entity_key, d.report_year, d.report_type) for d in self.documents}
        ) != len(docs):
            raise ValueError("同一主体年度原报告不能按文件格式拆作独立样本")
        if len({f.case_id for f in self.facts}) != len(self.facts):
            raise ValueError("case_id 重复")
        if len({f.identity for f in self.facts}) != len(self.facts):
            raise ValueError("事实完整身份重复；等价来源应合并 sources")
        for fact in self.facts:
            from app.facts.metric_dict import by_code

            metric = by_code(fact.metric_code)
            if metric is None or metric.is_computed or metric.period_type.value != fact.period_type:
                raise ValueError("金标准指标未知、为计算指标或期间类型与词典不符")
            if fact.document_id not in docs:
                raise ValueError("事实引用不存在的文档")
            pdf = docs[fact.document_id].source_kind == "native_pdf"
            if any((s.page is not None) != pdf for s in fact.sources):
                raise ValueError("PDF 来源必须含页码/bbox；HTML 使用表行列")
        return self

    def readiness(self, *, approved: bool) -> list[str]:
        reasons = []
        if self.purpose != "core" or self.dataset_id != "p2-gold-v1":
            reasons.append("试运行集不能关闭 P2")
        if not approved:
            reasons.append("缺少绑定 manifest SHA256 的人工审批")
        counts = Counter(d.market for d in self.documents)
        if counts != {"SEC": 10, "A_SHARE": 10}:
            reasons.append("核心集须有 SEC/A股各10份年报")
        if len({d.industry for d in self.documents}) < 3:
            reasons.append("不足3个行业")
        if len({d.report_year for d in self.documents}) < 2:
            reasons.append("不足2个报告期")
        per_doc = Counter(f.document_id for f in self.facts if f.availability == "available")
        if sum(per_doc.values()) < 400 or any(per_doc[d.document_id] < 20 for d in self.documents):
            reasons.append("可评分事实不足400条或有文档不足20条")
        if sum(d.split == "holdout" for d in self.documents) * 5 < len(self.documents):
            reasons.append("文档级未见 holdout 不足20%")
        return reasons

    def verify_artifacts(self, root: Path) -> None:
        for doc in self.documents:
            doc.artifact.read(root)
            for ref in doc.references:
                ref.read(root)


class Approval(StrictModel):
    manifest_sha256: Digest
    reviewer: Text
    confirmed_at: Text
    evidence: Text

    def verify(self, manifest_hash: str, *, frozen_at: str, started_at: str) -> None:
        if self.manifest_sha256 != manifest_hash:
            raise ValueError("人工审批与 manifest hash 不一致")
        if not timestamp(frozen_at) <= timestamp(self.confirmed_at) <= timestamp(started_at):
            raise ValueError("审批须发生于冻结后、当前运行前")


def load_manifest(path: Path) -> tuple[GoldManifest, str]:
    data = path.read_bytes()

    # JSON 的重复字段会覆盖真值，必须在 Pydantic 之前拦截。
    def pairs(items: list[tuple[str, object]]) -> dict[str, object]:
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"JSON 字段重复：{key}")
            result[key] = value
        return result

    json.loads(data, object_pairs_hook=pairs)
    return GoldManifest.model_validate_json(data), hashlib.sha256(data).hexdigest()


class MetricSummary(TypedDict):
    counts: dict[str, int]
    returned_precision: list[int]
    coverage: list[int]
    end_to_end_exact: list[int]


def metrics(statuses: list[str]) -> MetricSummary:
    counts = Counter(statuses)
    if set(counts) - {"match", "mismatch", "no_data", "unscored"}:
        raise ValueError("未知评测状态")
    total = len(statuses) - counts["unscored"]
    returned = counts["match"] + counts["mismatch"]
    return {
        "counts": {k: counts[k] for k in ("match", "mismatch", "no_data", "unscored")},
        "returned_precision": [counts["match"], returned],
        "coverage": [returned, total],
        "end_to_end_exact": [counts["match"], total],
    }


def at_least(pair: list[int], threshold: str) -> bool:
    return pair[1] > 0 and Decimal(pair[0]) >= Decimal(threshold) * pair[1]
