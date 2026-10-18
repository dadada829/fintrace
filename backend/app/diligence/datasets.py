"""文档级切分与标签可行性；显式登记缺口，不制造财务 gold。"""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import FrozenContract, Name, Sha256


class DatasetDocument(FrozenContract):
    doc_id: UUID
    file_sha256: Sha256
    family: Name
    split: Literal["train", "dev", "holdout"]
    roles: tuple[Literal["target", "peer", "annotation", "rule_test", "report_holdout"], ...] = (
        Field(min_length=1)
    )
    content_exposed: bool = Field(strict=True)
    public_source_url: Name
    license_basis: Name
    dependency_keys: tuple[Name, ...] = Field(min_length=1)
    derived_from: tuple[UUID, ...] = ()

    @model_validator(mode="after")
    def valid_use(self) -> Self:
        if len(set(self.roles)) != len(self.roles):
            raise ValueError("重复数据角色")
        if self.split == "holdout" and (self.content_exposed or "peer" in self.roles):
            raise ValueError("已读材料或开发 peer 不能充未见留出")
        if "report_holdout" in self.roles and self.split != "holdout":
            raise ValueError("完整报告留出必须属于 holdout")
        if self.split == "train" and "rule_test" in self.roles:
            raise ValueError("开发训练标签不能充最终规则测试")
        return self


class DatasetManifest(FrozenContract):
    schema_version: Literal["p5-dataset-manifest-v1"] = "p5-dataset-manifest-v1"
    documents: tuple[DatasetDocument, ...]

    @model_validator(mode="after")
    def no_leakage(self) -> Self:
        by_id = {d.doc_id: d for d in self.documents}
        if len(by_id) != len(self.documents):
            raise ValueError("文档身份重复")
        owners: dict[str, str] = {}
        for doc in self.documents:
            keys = (f"hash:{doc.file_sha256}", f"family:{doc.family}", *doc.dependency_keys)
            for key in keys:
                if key in owners and owners[key] != doc.split:
                    raise ValueError("相同文件、家族或重叠事实依赖跨 split 泄漏")
                owners[key] = doc.split
            for parent in doc.derived_from:
                if parent not in by_id or by_id[parent].split != doc.split:
                    raise ValueError("修订/附录/派生来源缺失或跨 split")
        object.__setattr__(
            self, "documents", tuple(sorted(self.documents, key=lambda d: str(d.doc_id)))
        )
        return self

    def readiness_gaps(self) -> tuple[str, ...]:
        total = len({d.file_sha256 for d in self.documents})
        holdout = len({d.file_sha256 for d in self.documents if d.split == "holdout"})
        targets = sum("report_holdout" in d.roles for d in self.documents)
        gaps = []
        if targets < 10:
            gaps.append(f"完整未见年报 {targets}/10")
        if not total or holdout * 5 < total:
            gaps.append(f"文档留出比例不足 20%：{holdout}/{total}")
        return tuple(gaps)


class LabelFeasibility(FrozenContract):
    rule_code: Name
    split: Literal["dev", "holdout"]
    positive_sources: tuple[Name, ...]
    negative_sources: tuple[Name, ...]
    positive_count: int = Field(ge=0, strict=True)
    negative_count: int = Field(ge=0, strict=True)
    annotation_owner: Name | None
    review_owner: Name | None
    license_basis: Name
    blockers: tuple[Name, ...]

    @model_validator(mode="after")
    def accountable_labels(self) -> Self:
        if (self.positive_count and not self.positive_sources) or (
            self.negative_count and not self.negative_sources
        ):
            raise ValueError("标签计数必须有真实来源")
        if (self.positive_count or self.negative_count) and (
            not self.annotation_owner or not self.review_owner
        ):
            raise ValueError("真实标签必须登记标注和复核责任")
        return self

    @property
    def ready(self) -> bool:
        return self.positive_count >= 5 and self.negative_count >= 5 and not self.blockers
