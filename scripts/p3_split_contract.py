"""Task 4：先按来源元数据分家族，再登记题目；固定分母与密封就绪分开。"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from typing import Any, Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import Field, model_validator

from scripts.p3_gold_contract import (
    CONTROL_TYPES,
    EXPECTED_TYPES,
    Digest,
    GoldManifest,
    Kind,
    Split,
    StrictModel,
    Text,
    canonical_sha256,
)

Space = Literal["fact", "calc", "table", "narrative"]
SPLITS: tuple[Split, ...] = ("train", "dev", "holdout")
SPACES: tuple[Space, ...] = ("fact", "calc", "table", "narrative")


class Qualification(StrictModel):
    """由独立负责人提供的元数据收据声明；软件不把声明冒充实际 OS 隔离。"""

    source_sha256: Digest
    license_record_sha256: Digest
    exposure_record_sha256: Digest
    family_review_sha256: Digest
    prepared_by: Literal["project_owner"]


class RosterDocument(StrictModel):
    document_id: Text
    entity_key: Text
    report_year: int = Field(ge=1900, le=2200)
    family_id: Text
    market: Literal["SEC", "A_SHARE"]
    language: Literal["en", "zh"]
    source_kind: Literal["html_filing", "native_pdf"]
    source_sha256: Digest | None
    exposure: Literal["seen", "owner_audit_pending", "owner_certified_unseen"]
    requested_split: Split | None
    qualification: Qualification | None

    @model_validator(mode="after")
    def qualification_integrity(self) -> RosterDocument:
        if (self.market == "SEC") != (self.language == "en"):
            raise ValueError("市场/语言切片必须为 SEC/en 或 A_SHARE/zh")
        if self.requested_split == "holdout" and self.exposure == "seen":
            raise ValueError("已见文档禁止请求未见 Holdout")
        if self.qualification is not None and (
            self.exposure != "owner_certified_unseen"
            or self.qualification.source_sha256 != self.source_sha256
        ):
            raise ValueError("资格收据必须绑定已由负责人声明未见的同一来源摘要")
        return self

    @property
    def report_key(self) -> str:
        # 同报告的 HTML/PDF/镜像计一份；家族可包含多份关联报告，不能拿家族数当文档数。
        return canonical_sha256([self.market, self.entity_key, self.report_year])


class Link(StrictModel):
    left: Text
    right: Text

    @model_validator(mode="after")
    def not_self(self) -> Link:
        if self.left == self.right:
            raise ValueError("关联边不能自连接")
        return self


class SplitRoster(StrictModel):
    schema_version: Literal["p3-split-roster-v1"]
    upstream_roster_sha256: Digest
    documents: list[RosterDocument] = Field(min_length=1)
    document_links: list[Link]
    query_family_links: list[Link]

    @model_validator(mode="after")
    def unique_and_linked(self) -> SplitRoster:
        ids = {doc.document_id for doc in self.documents}
        if len(ids) != len(self.documents):
            raise ValueError("来源文档 ID 重复")
        if any(link.left not in ids or link.right not in ids for link in self.document_links):
            raise ValueError("关联边引用未知文档，不能静默丢掉")
        hashes: dict[str, str] = {}
        for doc in self.documents:
            if doc.source_sha256 is not None:
                old = hashes.setdefault(doc.source_sha256, doc.report_key)
                if old != doc.report_key:
                    raise ValueError("同字节 hash 被声明为不同主体/年份，须先裁决来源错标")
        return self

    @property
    def fingerprint(self) -> str:
        value = self.model_dump(mode="json")
        value["documents"] = sorted(value["documents"], key=lambda d: d["document_id"])
        for name in ("document_links", "query_family_links"):
            value[name] = sorted(
                {tuple(sorted((edge["left"], edge["right"]))) for edge in value[name]}
            )
        return canonical_sha256(value)


class FamilyGroup(StrictModel):
    group_id: Digest
    document_ids: list[Text] = Field(min_length=1)
    report_keys: list[Digest] = Field(min_length=1)
    split: Split


class Union:
    def __init__(self, keys: list[str]) -> None:
        self.parents = {key: key for key in keys}

    def root(self, key: str) -> str:
        if key not in self.parents:
            raise ValueError("未知家族节点")
        while self.parents[key] != key:
            self.parents[key] = self.parents[self.parents[key]]
            key = self.parents[key]
        return key

    def join(self, left: str, right: str) -> None:
        a, b = sorted((self.root(left), self.root(right)))
        self.parents[b] = a


def assign_families(roster: SplitRoster, seed: int) -> list[FamilyGroup]:
    union = Union([doc.document_id for doc in roster.documents])
    aliases: dict[tuple[str, str], str] = {}
    docs = {doc.document_id: doc for doc in roster.documents}
    for doc in sorted(roster.documents, key=lambda d: d.document_id):
        # family_id 是标识符，casefold 只用于标识符，不改变引用或问题文本。
        alias_keys = [("family", doc.family_id.casefold()), ("report", doc.report_key)]
        if doc.source_sha256:
            alias_keys.append(("bytes", doc.source_sha256))
        for alias_key in alias_keys:
            if alias_key in aliases:
                union.join(doc.document_id, aliases[alias_key])
            aliases[alias_key] = doc.document_id
    for link in roster.document_links:
        union.join(link.left, link.right)
    members: dict[str, list[str]] = {}
    for document_id in docs:
        members.setdefault(union.root(document_id), []).append(document_id)
    groups = []
    for keys in members.values():
        ids = sorted(keys)
        requests: set[Split] = set()
        for document_id in ids:
            requested = docs[document_id].requested_split
            if requested is not None:
                requests.add(requested)
        if len(requests) > 1:
            raise ValueError("同一家族的预登记 split 冲突；禁止拆组或多数表决")
        group_id = canonical_sha256(ids)
        if requests:
            split = next(iter(requests))
        else:
            # 无预登记时只分 Train/Dev；Holdout 必须显式预留，不能事后按题数凑出。
            split = "train" if int(canonical_sha256([seed, group_id]), 16) % 8 < 5 else "dev"
        if split == "holdout" and any(docs[key].exposure == "seen" for key in ids):
            raise ValueError("Holdout 家族包含已见别名/关联报告")
        groups.append(
            FamilyGroup(
                group_id=group_id,
                document_ids=ids,
                report_keys=sorted({docs[key].report_key for key in ids}),
                split=split,
            )
        )
    return sorted(groups, key=lambda group: group.group_id)


class DocumentPlan(StrictModel):
    schema_version: Literal["p3-document-split-v1"]
    algorithm: Literal["registered-split_then-seeded-whole-family-v1"]
    seed: int = Field(ge=0)
    roster_sha256: Digest
    roster: SplitRoster
    groups: list[FamilyGroup] = Field(min_length=1)

    @model_validator(mode="after")
    def replay(self) -> DocumentPlan:
        if self.roster_sha256 != self.roster.fingerprint:
            raise ValueError("roster canonical hash 不一致")
        if self.groups != assign_families(self.roster, self.seed):
            raise ValueError("预登记文档切分不能在出题之后被改写")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_sha256(
            {
                "schema_version": self.schema_version,
                "algorithm": self.algorithm,
                "seed": self.seed,
                "roster_sha256": self.roster_sha256,
                "groups": [group.model_dump(mode="json") for group in self.groups],
            }
        )

    def index(self) -> dict[str, FamilyGroup]:
        return {key: group for group in self.groups for key in group.document_ids}


def make_document_plan(roster: SplitRoster, seed: int = 20261009) -> DocumentPlan:
    value = roster.model_dump(mode="json")
    value["documents"] = sorted(value["documents"], key=lambda doc: doc["document_id"])
    for name in ("document_links", "query_family_links"):
        edges = sorted({tuple(sorted((edge["left"], edge["right"]))) for edge in value[name]})
        value[name] = [{"left": left, "right": right} for left, right in edges]
    roster = SplitRoster.model_validate(value)
    return DocumentPlan(
        schema_version="p3-document-split-v1",
        algorithm="registered-split_then-seeded-whole-family-v1",
        seed=seed,
        roster_sha256=roster.fingerprint,
        roster=roster,
        groups=assign_families(roster, seed),
    )


class QuestionRegistration(StrictModel):
    gold_id: Text
    query_family: Text
    split: Split
    document_ids: list[Text] = Field(min_length=1)
    allowed_document_ids: list[Text] = Field(min_length=1)
    kind: Kind | None
    control_category: (
        Literal[
            "ambiguous",
            "no_evidence",
            "missing_fact",
            "unknown_metric",
            "zero_denominator",
            "unknown_unit",
            "incomparable_period",
        ]
        | None
    )
    evidence_spaces: list[Space]
    acceptance_ready: bool
    source_gold_sha256: Digest

    @model_validator(mode="after")
    def pairing(self) -> QuestionRegistration:
        if (self.kind is None) == (self.control_category is None):
            raise ValueError("正题与独立负例控制必须分开登记")
        if self.kind is not None and not self.evidence_spaces:
            raise ValueError("正题不能删除必需证据组")
        if self.control_category is not None and self.evidence_spaces:
            raise ValueError("负例不能伪造正题来源")
        if not set(self.document_ids) <= set(self.allowed_document_ids):
            raise ValueError("必需文档须在允许范围中")
        if any(len(set(ids)) != len(ids) for ids in (self.document_ids, self.allowed_document_ids)):
            raise ValueError("题目文档范围不得重复")
        return self


def register_gold(
    plan: DocumentPlan, gold: GoldManifest, digest: str
) -> list[QuestionRegistration]:
    docs = {doc.document_id: doc for doc in plan.roster.documents}
    index = plan.index()
    for doc in gold.documents:
        original = docs.get(doc.document_id)
        if original is None or (
            doc.entity_key,
            doc.market,
            doc.language,
            doc.source_kind,
            doc.source_sha256,
            doc.split,
        ) != (
            original.entity_key,
            original.market,
            original.language,
            original.source_kind,
            original.source_sha256,
            index[doc.document_id].split,
        ):
            raise ValueError("Gold 文档与出题前切分/来源身份不符，不得自动重分")
    rows = [
        QuestionRegistration(
            gold_id=case.gold_id,
            query_family=case.query_family,
            split=case.split,
            document_ids=case.document_ids,
            allowed_document_ids=case.allowed_document_ids,
            kind=case.kind,
            control_category=None,
            evidence_spaces=[g.space for g in case.evidence_groups],
            acceptance_ready=case.annotation_stage == "acceptance_ready",
            source_gold_sha256=digest,
        )
        for case in gold.cases
    ]
    rows.extend(
        QuestionRegistration(
            gold_id=case.control_id,
            query_family=case.query_family,
            split=case.split,
            document_ids=case.document_ids,
            allowed_document_ids=case.document_ids,
            kind=None,
            control_category=case.category,
            evidence_spaces=[],
            acceptance_ready=True,
            source_gold_sha256=digest,
        )
        for case in gold.negative_controls
    )
    audit_registry(plan, rows)
    return rows


def audit_registry(plan: DocumentPlan, rows: list[QuestionRegistration]) -> dict:
    plan = DocumentPlan.model_validate(plan.model_dump(mode="json"))
    index = plan.index()
    if len({row.gold_id for row in rows}) != len(rows):
        raise ValueError("题 ID 重复，不得覆盖旧题或压缩分母")
    query = Union(sorted({row.query_family.casefold() for row in rows}))
    unknown = []
    for link in plan.roster.query_family_links:
        if link.left.casefold() not in query.parents or link.right.casefold() not in query.parents:
            unknown.append([link.left, link.right])
        else:
            query.join(link.left.casefold(), link.right.casefold())
    assignments: dict[str, str] = {}
    for row in rows:
        if any(
            key not in index or index[key].split != row.split for key in row.allowed_document_ids
        ):
            raise ValueError("题目 scope 跨 split 或引用未知文档")
        if len({index[key].group_id for key in row.document_ids}) != 1:
            raise ValueError("跨文档题未在出题前归入同一家族")
        key = query.root(row.query_family.casefold())
        if assignments.setdefault(key, row.split) != row.split:
            raise ValueError("近重复 query family 跨 split")
    matrix: dict[str, Any] = {}
    roster_docs = {doc.document_id: doc for doc in plan.roster.documents}
    for split in SPLITS:
        groups = [group for group in plan.groups if group.split == split]
        selected = [row for row in rows if row.split == split]
        positive = [row for row in selected if row.kind is not None]
        report_keys = {key for group in groups for key in group.report_keys}
        slices = {}
        for market, language in (("SEC", "en"), ("A_SHARE", "zh")):
            eligible = [
                row
                for row in positive
                if any(roster_docs[key].market == market for key in row.document_ids)
            ]
            slices[f"{market}/{language}"] = {
                "questions": len(eligible),
                "types": {
                    kind: sum(row.kind == kind for row in eligible) for kind in EXPECTED_TYPES
                },
                "spaces": {
                    space: sum(space in row.evidence_spaces for row in eligible) for space in SPACES
                },
            }
        matrix[split] = {
            "documents": len(report_keys),
            "source_variants": sum(len(g.document_ids) for g in groups),
            "document_families": len(groups),
            "query_families": len({query.root(r.query_family.casefold()) for r in selected}),
            "questions": len(positive),
            "retrieval_questions": sum(
                bool(set(row.evidence_spaces) & {"table", "narrative"}) for row in positive
            ),
            "types": {kind: sum(row.kind == kind for row in positive) for kind in EXPECTED_TYPES},
            "spaces": {
                space: sum(space in row.evidence_spaces for row in positive) for space in SPACES
            },
            "required_groups": {
                space: sum(row.evidence_spaces.count(space) for row in positive) for space in SPACES
            },
            "negative_controls": {
                kind: sum(row.control_category == kind for row in selected)
                for kind in CONTROL_TYPES
            },
            "slices": slices,
        }
    holdout_keys = {key for g in plan.groups if g.split == "holdout" for key in g.report_keys}
    qualified = {
        doc.report_key
        for doc in plan.roster.documents
        if doc.report_key in holdout_keys and doc.qualification is not None
    }
    # 每份去重报告的所有格式/镜像都须审计，不能只挑一个干净副本掩盖暴露别名。
    qualified = {
        key
        for key in qualified
        if all(
            doc.qualification is not None and doc.exposure == "owner_certified_unseen"
            for doc in plan.roster.documents
            if doc.report_key == key
        )
    }
    total = len({doc.report_key for doc in plan.roster.documents})
    families = {split: {g.group_id for g in plan.groups if g.split == split} for split in SPLITS}
    queries = {
        split: {query.root(r.query_family.casefold()) for r in rows if r.split == split}
        for split in SPLITS
    }
    pairs: tuple[tuple[Split, Split], ...] = (
        ("train", "dev"),
        ("train", "holdout"),
        ("dev", "holdout"),
    )
    return {
        "matrix": matrix,
        "unique_documents": total,
        "holdout_documents": len(holdout_keys),
        "qualified_holdout_documents_declared": len(qualified),
        "holdout_minimum": (total + 4) // 5,
        "document_family_intersections": {
            f"{a}/{b}": sorted(families[a] & families[b]) for a, b in pairs
        },
        "query_family_intersections": {
            f"{a}/{b}": sorted(queries[a] & queries[b]) for a, b in pairs
        },
        "unknown_query_family_link_targets": [
            list(pair) for pair in sorted({tuple(sorted(edge)) for edge in unknown})
        ],
        "target_question_quotas": {"train": 100, "dev": 60, "holdout": 40},
        "formal_acceptance": False,
        "live_isolation_verified": False,
    }


def split_readiness(plan: DocumentPlan, rows: list[QuestionRegistration]) -> list[str]:
    audit = audit_registry(plan, rows)
    reasons = []
    if audit["qualified_holdout_documents_declared"] < audit["holdout_minimum"]:
        reasons.append("qualified_unseen_holdout_ratio_below_20_percent")
    if audit["qualified_holdout_documents_declared"] != audit["holdout_documents"]:
        reasons.append("holdout_qualification_receipts_incomplete")
    if any(doc.source_sha256 is None for doc in plan.roster.documents):
        reasons.append("source_hashes_incomplete")
    if Counter(row.kind for row in rows if row.kind) != EXPECTED_TYPES:
        reasons.append("formal_200_and_type_denominators_incomplete")
    if any(not row.acceptance_ready for row in rows if row.kind):
        reasons.append("acceptance_annotations_incomplete")
    if audit["unknown_query_family_link_targets"]:
        reasons.append("query_family_registration_incomplete")
    for split in ("dev", "holdout"):
        for name, counts in audit["matrix"][split]["slices"].items():
            if any(count == 0 for count in counts["types"].values()):
                reasons.append(f"{split}/{name}/type_coverage_incomplete")
    for split in SPLITS:
        if any(count < 3 for count in audit["matrix"][split]["negative_controls"].values()):
            reasons.append(f"{split}/negative_controls_incomplete_pending_protocol_policy")
    return reasons


class SplitArtifact(StrictModel):
    schema_version: Literal["p3-split-v1"]
    status: Literal["draft_inputs_pending"]
    document_plan_sha256: Digest
    document_plan: DocumentPlan
    quote_contract_sha256: Digest
    protocol_sha256: Digest
    protocol_ready: bool
    questions: list[QuestionRegistration]
    audit: dict
    incomplete: list[Text]
    task4_formal_ready: Literal[False]
    formal_acceptance: Literal[False]
    split_sha256: Digest

    @model_validator(mode="after")
    def replay(self) -> SplitArtifact:
        plan = self.document_plan
        if self.document_plan_sha256 != plan.fingerprint:
            raise ValueError("document plan hash 漂移")
        if self.audit != audit_registry(plan, self.questions):
            raise ValueError("切片/分母/交集审计不能被改写")
        expected = [*split_readiness(plan, self.questions), "live_private_isolation_not_verified"]
        if not self.protocol_ready:
            expected.append("protocol_adoption_pending")
        if self.incomplete != expected:
            raise ValueError("未完成条件不能被删除或伪装为完成")
        payload = self.model_dump(mode="json", exclude={"split_sha256"})
        if canonical_sha256(payload) != self.split_sha256:
            raise ValueError("split artifact canonical hash 漂移")
        return self
