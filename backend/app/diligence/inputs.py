"""完整业务的冻结输入与政策；HTTP 只引用服务端登记的这些不可变对象。"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Self
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, model_validator

from app.api.schemas.retrieve import RetrieveRequest
from app.diligence.contracts import (
    AnalysisPeriod,
    FinancialDecimal,
    FrozenContract,
    Name,
    NarrativeSource,
    Sha256,
    SnapshotArtifact,
    SnapshotFact,
)
from app.diligence.online import AttributionSettings
from app.diligence.protocol import ResourcePolicy
from app.rules.equations import EquationPolicy


class ReportingProfile(FrozenContract):
    economic_group: Name
    industry: Name
    industry_version: Name
    accounting_standard: Name
    business_model: Name
    available_on: date
    size_band: Name | None = None
    receipt: ReviewReceipt | None = None

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))


class PeerCandidate(FrozenContract):
    snapshot: SnapshotArtifact
    profile: ReportingProfile


class ReviewReceipt(FrozenContract):
    source_sha256: Sha256
    proposition_sha256: Sha256
    actor: Name
    version: Name
    mode: Literal["human_verified", "qualified_automatic"]
    reason: Name


class Disclosure(FrozenContract):
    entity_id: UUID
    period: AnalysisPeriod
    rule_code: Literal["R11", "R12"]
    source: NarrativeSource
    classification: Literal[
        "unmodified",
        "qualified",
        "adverse",
        "disclaimer",
        "going_concern",
        "policy_changed",
        "policy_unchanged",
    ]
    material: bool | None = Field(strict=True)
    receipt: ReviewReceipt

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))

    @model_validator(mode="after")
    def bound_review(self) -> Self:
        if self.receipt.source_sha256 != self.source.raw_sha256:
            raise ValueError("披露核验回执与原文不一致")
        if self.receipt.proposition_sha256 != self.proposition_sha256:
            raise ValueError("披露核验回执与命题不一致")
        if (self.rule_code == "R12") != self.classification.startswith("policy_"):
            raise ValueError("披露类型与规则不一致")
        return self


class CashComposition(FrozenContract):
    period: AnalysisPeriod
    # 只允许显式列出的完整组成项；不把缺失的 FX/其他调整解释为零。
    component_metrics: tuple[Name, ...] = Field(min_length=4)
    source: NarrativeSource
    receipt: ReviewReceipt

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))

    @model_validator(mode="after")
    def complete_list(self) -> Self:
        required = {
            "cash_at_beginning_of_period",
            "cfo_operating",
            "cfi_investing",
            "cff_financing",
        }
        if not required <= set(self.component_metrics) or len(set(self.component_metrics)) != len(
            self.component_metrics
        ):
            raise ValueError("现金完整组成项缺必需角色或重复")
        if "cash_at_end_of_period" in self.component_metrics:
            raise ValueError("期末现金不能同时作为其自身组成项")
        if (
            self.receipt.source_sha256 != self.source.raw_sha256
            or self.receipt.proposition_sha256 != self.proposition_sha256
        ):
            raise ValueError("现金完整性核验回执不匹配")
        return self


class BusinessPolicy(FrozenContract):
    schema_version: Literal["p5-business-policy-v1"] = "p5-business-policy-v1"
    equations: EquationPolicy
    revenue_metric: Literal["total_revenue", "net_sales", "total_operating_revenue"] | None
    max_period_day_difference: int | None = Field(default=None, ge=0, strict=True)
    divergence_threshold: FinancialDecimal | None = None
    receivable_days_increase: FinancialDecimal | None = None
    inventory_days_increase: FinancialDecimal | None = None
    goodwill_equity_threshold: FinancialDecimal | None = None
    peer_minimum: int | None = Field(default=None, ge=2, le=20, strict=True)
    peer_iqr_multiplier: FinancialDecimal | None = None
    peer_interpolation: Literal["linear-n-minus-one"] = "linear-n-minus-one"
    information_cutoff: date
    qualification_hashes: tuple[Sha256, ...] = ()
    severity_by_rule: tuple[tuple[Name, Literal["low", "medium", "high", "critical"]], ...]
    impact_by_rule: tuple[tuple[Name, Annotated[int, Field(strict=True, gt=0)]], ...]
    threshold_basis: Name

    @model_validator(mode="after")
    def frozen_decisions(self) -> Self:
        for value in (
            self.divergence_threshold,
            self.receivable_days_increase,
            self.inventory_days_increase,
            self.goodwill_equity_threshold,
            self.peer_iqr_multiplier,
        ):
            if value is not None and value < 0:
                raise ValueError("比较阈值必须非负")
        codes = {f"R{i:02}" for i in range(1, 13)}
        if (
            len(self.severity_by_rule) != 12
            or {c for c, _ in self.severity_by_rule} != codes
            or len(self.impact_by_rule) != 12
            or {c for c, _ in self.impact_by_rule} != codes
        ):
            raise ValueError("风险政策必须精确覆盖十二规则")
        if any(type(v) is not int or v <= 0 for _, v in self.impact_by_rule):
            raise ValueError("影响面必须是显式正整数等级")
        if len(set(self.qualification_hashes)) != len(self.qualification_hashes):
            raise ValueError("重复核验资格")
        return self


class PropositionEvidence(FrozenContract):
    hypothesis_id: UUID
    proposition_sha256: Sha256
    polarity: Literal["supports", "refutes"]
    source: NarrativeSource
    receipt: ReviewReceipt
    corrective: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def bound_evidence(self) -> Self:
        if (
            self.receipt.source_sha256 != self.source.raw_sha256
            or self.receipt.proposition_sha256 != self.proposition_sha256
        ):
            raise ValueError("证据核验回执未绑定命题及原文")
        return self


class FrozenRetrieval(FrozenContract):
    hypothesis_id: UUID
    requirement: Name
    specification_version: Literal["p5-retrieval-requirement-v1"] = "p5-retrieval-requirement-v1"
    args_json: str = Field(min_length=1, max_length=65536)

    @model_validator(mode="after")
    def canonical_request(self) -> Self:
        import json

        from app.runs.canonical import canonical_json

        args = json.loads(self.args_json)
        if not isinstance(args, dict) or set(args) - set(RetrieveRequest.model_fields):
            raise ValueError("未登记的检索字段")
        body = RetrieveRequest.model_validate(args)
        if (
            body.manifest is None
            or not body.manifest.parser_version
            or body.manifest.evaluation_schema_id
            or body.manifest.evaluation_schema_frozen
        ):
            raise ValueError("P5 检索必须冻结实际解析版本，不能使用评测环境")
        object.__setattr__(self, "args_json", canonical_json(body.model_dump(mode="json")))
        return self

    def request(self) -> RetrieveRequest:
        return RetrieveRequest.model_validate_json(self.args_json)


class EvidenceRevision(FrozenContract):
    revision: int = Field(ge=0, le=2, strict=True)
    evidence: tuple[PropositionEvidence, ...] = ()
    # 空结果/失败也保留，不能把技术失败伪装成未发现反证。
    failures: tuple[Name, ...] = ()
    retrieval_requests: tuple[FrozenRetrieval, ...] = Field(default=(), max_length=2)


class CauseCandidate(FrozenContract):
    observation_id: UUID
    category: Literal[
        "revenue_timing",
        "working_capital",
        "reporting_scope",
        "cash_classification",
        "accounting_change",
    ]


class TextNumber(FrozenContract):
    source_sha256: Sha256
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)
    kind: Literal["financial", "date", "page"]
    fact_id: UUID | None = None

    @model_validator(mode="after")
    def typed_number(self) -> Self:
        if self.start >= self.end or (self.kind == "financial") != (self.fact_id is not None):
            raise ValueError("文本数字必须有有效区间；财务数值必须绑定事实")
        return self


def observation_id(target_sha: str, code: str, period: AnalysisPeriod) -> UUID:
    # 不依赖包含核验回执的政策摘要，避免“回执—命题 ID”的循环依赖。
    return uuid5(NAMESPACE_URL, f"fintrace:p5:observation-v2:{target_sha}:{code}:{period.sha256}")


class DiligenceInputs(FrozenContract):
    schema_version: Literal["p5-diligence-inputs-v1"] = "p5-diligence-inputs-v1"
    target: SnapshotArtifact
    attribution: AttributionSettings | None = None
    retrieval_manifest_sha256: Sha256 | None = None
    target_profile: ReportingProfile | None = None
    peers: tuple[PeerCandidate, ...] = ()
    disclosures: tuple[Disclosure, ...] = ()
    cash_compositions: tuple[CashComposition, ...] = ()
    evidence_revisions: tuple[EvidenceRevision, ...] = (EvidenceRevision(revision=0),)
    candidate_causes: tuple[CauseCandidate, ...] = ()
    text_numbers: tuple[TextNumber, ...] = ()
    policy: BusinessPolicy
    resources: ResourcePolicy

    @model_validator(mode="after")
    def coherent_inputs(self) -> Self:
        snapshots = (self.target, *(p.snapshot for p in self.peers))
        if any(s.snapshot.decimal_policy != self.policy.equations.decimal for s in snapshots):
            raise ValueError("全部快照必须使用同一冻结 Decimal 政策")
        if len(self.peers) > 20:
            raise ValueError("peer 候选超过 Goal 上限")
        facts = [f for s in snapshots for f in s.snapshot.facts]
        if len({f.fact_id for f in facts}) != len(facts):
            raise ValueError("跨快照重复 fact_id；同一来源不能作为多个 peer")
        docs = {d.doc_id: d.file_sha256 for s in snapshots for d in s.snapshot.analysis.documents}
        if len(docs) != sum(len(s.snapshot.analysis.documents) for s in snapshots):
            raise ValueError("目标/peer 文档身份重复")
        if len(set(docs.values())) != len(docs):
            raise ValueError("同一原件不能通过更换文档或主体身份充当多个独立来源")
        sources = [d.source for d in self.disclosures] + [c.source for c in self.cash_compositions]
        sources += [e.source for r in self.evidence_revisions for e in r.evidence]
        for source in sources:
            if docs.get(source.doc_id) != source.file_sha256:
                raise ValueError("核验文本超出冻结文档/hash")
        target = self.target.snapshot.analysis
        queries = [q for r in self.evidence_revisions for q in r.retrieval_requests]
        if bool(queries) != (self.retrieval_manifest_sha256 is not None):
            raise ValueError("在线检索请求与运行时 manifest 必须一同冻结")
        if len({q.args_json for q in queries}) != len(queries):
            raise ValueError("相同冻结检索不能在后继补证中重复发送")
        for query in queries:
            body = query.request()
            if body.manifest is None:
                raise ValueError("缺少冻结检索 manifest")
            if not set(body.allowed_doc_ids) <= docs.keys() or body.entity_id not in {
                s.snapshot.analysis.entity_id for s in snapshots
            }:
                raise ValueError("检索主体或文档范围超出冻结输入")
            if (
                (
                    body.period_end is not None
                    and body.period_end not in {p.end for p in target.periods}
                )
                or (body.currency is not None and body.currency != target.currency)
                or (body.scope is not None and body.scope != target.scope)
            ):
                raise ValueError("检索期间/币种/口径超出锁定目标")
            if any(
                body.manifest.parser_version != d.parser_version
                for s in snapshots
                for d in s.snapshot.analysis.documents
                if d.doc_id in body.allowed_doc_ids
            ):
                raise ValueError("检索解析版本与来源快照不同")
        if (
            self.target_profile
            and self.target_profile.available_on > self.policy.information_cutoff
        ):
            raise ValueError("目标报告在信息截止日尚不可得")
        for disclosure in self.disclosures:
            if disclosure.entity_id != target.entity_id or disclosure.period not in target.periods:
                raise ValueError("披露主体/期间超出目标范围")
        if tuple(r.revision for r in self.evidence_revisions) != tuple(
            range(len(self.evidence_revisions))
        ):
            raise ValueError("证据修订必须从零开始连续且不超过两次补证")
        self.resources.check(
            "documents", sum(len(s.snapshot.analysis.documents) for s in snapshots)
        )
        self.resources.check(
            "peer_documents", sum(len(p.snapshot.snapshot.analysis.documents) for p in self.peers)
        )
        self.resources.check("facts", len(facts))
        self.resources.check(
            "original_bytes",
            sum(d.original_bytes for s in snapshots for d in s.snapshot.analysis.documents),
        )
        self.resources.check(
            "text_bytes",
            sum(len(f.source.raw_text.encode()) for f in facts)
            + sum(len(s.raw_text.encode()) for s in sources)
            + sum(len(q.args_json.encode()) for q in queries),
        )
        self.resources.check("snapshot_bytes", len(self.model_dump_json().encode()))
        self.resources.check("repairs", len(self.evidence_revisions) - 1)
        return self

    def facts(self) -> dict[UUID, SnapshotFact]:
        return {
            f.fact_id: f
            for s in (self.target, *(p.snapshot for p in self.peers))
            for f in s.snapshot.facts
        }

    def admits(self, receipt: ReviewReceipt) -> bool:
        return receipt.sha256 in self.policy.qualification_hashes
