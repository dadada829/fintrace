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
from app.diligence.narrative import NarrativeAmount
from app.diligence.online import AttributionSettings
from app.diligence.profile_evidence import ProfileEvidenceBundle
from app.diligence.protocol import ResourcePolicy
from app.diligence.receivables import (
    VALIDATOR_ACTOR,
    VALIDATOR_VERSION,
    CustomerBalanceSelection,
    ReceivableDateGroup,
    ReceivableEntry,
    parse_receivables,
    validate_receivable_inputs,
)
from app.facts.models import Scope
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
    evidence_bundle: ProfileEvidenceBundle | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))


class PeerCandidate(FrozenContract):
    snapshot: SnapshotArtifact
    profile: ReportingProfile | None


class ReviewReceipt(FrozenContract):
    source_sha256: Sha256
    proposition_sha256: Sha256
    actor: Name
    version: Name
    mode: Literal["human_verified", "qualified_automatic"]
    reason: Name


class R04CostPresentation(FrozenContract):
    """只确认一份原负值成本的展示语义，不保存第二份金额。"""

    cost_fact_id: UUID
    cost_fact_sha256: Sha256
    presentation: Literal["expense_negative"] = "expense_negative"
    review_record_sha256: Sha256
    review_case_id: Name
    receipt: ReviewReceipt

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))

    @model_validator(mode="after")
    def bound_review(self) -> Self:
        if self.receipt.mode != "human_verified":
            raise ValueError("成本展示首版需要真实独立签收")
        if self.receipt.proposition_sha256 != self.proposition_sha256:
            raise ValueError("成本展示回执未绑定完整命题")
        return self

    def validate_fact(self, fact: SnapshotFact, monetary_units: tuple[str, ...]) -> None:
        """纯绑定核对；白名单及原签收可信性另由输入／登记入口验证。"""
        if (fact.fact_id, fact.sha256) != (self.cost_fact_id, self.cost_fact_sha256):
            raise ValueError("成本展示事实身份或摘要不符")
        if (
            fact.metric_code != "cost_of_revenue"
            or fact.period.kind != "duration"
            or fact.period.start is None
            or fact.unit not in monetary_units
            or fact.value >= 0
        ):
            raise ValueError("成本展示仅支持精确发生额的严格负值货币成本")
        if self.receipt.source_sha256 != fact.source.raw_sha256:
            raise ValueError("成本展示回执原格摘要不符")


class ReceivableStatement(FrozenContract):
    entity_id: UUID
    scope: Scope
    currency: Literal["USD"] = "USD"
    source: NarrativeSource
    available_by: date
    availability_evidence_sha256: Sha256
    comparison_basis: Literal["customer_receivables_net_only"]
    comparison_review_sha256: Sha256
    comparability: Literal["verified", "unknown"]
    date_groups: tuple[ReceivableDateGroup, ...] = Field(min_length=1)
    entries: tuple[ReceivableEntry, ...] = Field(min_length=2)
    receipt: ReviewReceipt

    @property
    def proposition_sha256(self) -> str:
        from app.runs.canonical import canonical_args_sha256

        return canonical_args_sha256(self.model_dump(mode="json", exclude={"receipt"}))

    @model_validator(mode="after")
    def bound_statement(self) -> Self:
        if len(self.source.block_ids) != 1 or self.source.start != 0:
            raise ValueError("应收首版必须使用单块完整段落")
        groups, parsed = parse_receivables(self.source.raw_text)
        if self.date_groups != groups or len(self.entries) != len(parsed):
            raise ValueError("应收日期组或金额数量不匹配完整原文")
        if max(end for g in groups for end in g.ends) > self.available_by:
            raise ValueError("应收实际余额晚于可得日期")
        for entry, expected in zip(self.entries, parsed, strict=True):
            if (entry.component, entry.qualifier, entry.date_group, entry.date_index) != (
                expected.component,
                expected.qualifier,
                expected.date_group,
                expected.date_index,
            ):
                raise ValueError("应收分项限定词或并列日期对应错误")
        if self.receipt.source_sha256 != self.source.raw_sha256 or (
            self.receipt.proposition_sha256 != self.proposition_sha256
        ):
            raise ValueError("应收核验回执未绑定完整原文和命题")
        if self.receipt.mode == "qualified_automatic" and (
            self.receipt.actor,
            self.receipt.version,
        ) != (VALIDATOR_ACTOR, VALIDATOR_VERSION):
            raise ValueError("应收自动核验身份或版本未登记")
        return self


class ReceivableReviewNote(FrozenContract):
    case_id: Name
    period: AnalysisPeriod
    review_actor: Name
    notice_judgment: Literal["worthy_of_separate_notice"]
    exact_answer: Name
    rule_gold_label: bool | None = Field(strict=True)
    review_file_sha256: Sha256
    review_record_sha256: Sha256


class PolicyChangeContext(FrozenContract):
    """已核验的事件身份、时点及影响性质；原文位置相对披露片段。"""

    event_key: Name
    timing: Literal["effective_in_period", "announced_future"]
    effective_period: AnalysisPeriod
    impact_measurement: Literal["realized", "forecast"]
    disclosed_on: date
    source_start: int = Field(ge=0, strict=True)
    source_end: int = Field(gt=0, strict=True)
    annotation_actor: Name
    annotation_version: Name

    @model_validator(mode="after")
    def valid_context(self) -> Self:
        if self.effective_period.kind != "duration" or self.source_start >= self.source_end:
            raise ValueError("变更时点必须有生效期间及有效原文区间")
        if self.timing == "announced_future" and self.impact_measurement != "forecast":
            raise ValueError("已宣布未来变更的影响必须标为预测")
        return self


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
    change_context: PolicyChangeContext | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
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
        context = self.change_context
        if context is not None:
            if self.rule_code != "R12" or self.classification != "policy_changed":
                raise ValueError("变更时点仅用于 R12 实际或已宣布的变更")
            if (
                context.source_end > len(self.source.raw_text)
                or not self.source.raw_text[context.source_start : context.source_end].strip()
            ):
                raise ValueError("变更时点超出原文")
            start = context.effective_period.start
            if self.period.kind != "duration" or self.period.start is None or start is None:
                raise ValueError("变更及报告必须使用完整期间")
            if context.disclosed_on < self.period.end:
                raise ValueError("年报披露日期不能早于报告期末")
            if context.timing == "announced_future":
                if start <= self.period.end:
                    raise ValueError("未来变更生效期间必须在报告期间之后")
            elif not self.period.start <= start <= self.period.end:
                raise ValueError("当期生效变更的生效起点必须在报告期间内")
            elif (
                context.impact_measurement == "realized"
                and context.effective_period.end > self.period.end
            ):
                raise ValueError("已实现影响不能覆盖尚未结束的未来期间")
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
    r06_input_basis: Literal["same_report_annual_statement_columns"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    receivable_days_increase: FinancialDecimal | None = None
    inventory_days_increase: FinancialDecimal | None = None
    goodwill_equity_threshold: FinancialDecimal | None = None
    peer_minimum: int | None = Field(default=None, ge=2, le=20, strict=True)
    peer_iqr_multiplier: FinancialDecimal | None = None
    peer_interpolation: Literal["linear-n-minus-one"] = "linear-n-minus-one"
    information_cutoff: date
    policy_change_scope: Literal["current_and_announced_future"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    receivable_basis: Literal["qualified_customer_receivables_v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    r04_cost_basis: Literal["qualified_negative_expense_v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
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
    kind: Literal["financial", "date", "page", "reference"]
    fact_id: UUID | None = None

    @model_validator(mode="after")
    def typed_number(self) -> Self:
        if self.start >= self.end or (self.kind == "financial") != (self.fact_id is not None):
            raise ValueError("文本数字必须有有效区间；财务数值必须绑定事实")
        return self


def observation_id(target_sha: str, code: str, period: AnalysisPeriod) -> UUID:
    # 不依赖包含核验回执的政策摘要，避免“回执—命题 ID”的循环依赖。
    return uuid5(NAMESPACE_URL, f"fintrace:p5:observation-v2:{target_sha}:{code}:{period.sha256}")


class AnnualInterestExpenseReview(FrozenContract):
    """准备者按原始年度证据登记的比较窗口；不从裸年份或天数猜测年度。"""

    version: Literal["annual-interest-expense-v1"] = "annual-interest-expense-v1"
    annual_periods: tuple[AnalysisPeriod, ...] = Field(min_length=2)
    max_period_day_difference: int = Field(ge=0, strict=True)
    basis: Name

    @model_validator(mode="after")
    def annual_windows(self) -> Self:
        if len(set(self.annual_periods)) != len(self.annual_periods) or any(
            p.kind != "duration" or p.start is None for p in self.annual_periods
        ):
            raise ValueError("年度费用政策必须登记不同的完整发生额期间")
        return self


class DiligenceInputs(FrozenContract):
    # 新输入要求报告披露独立来源状态；显式v1保留历史输入/报告的逐字重放。
    schema_version: Literal[
        "p5-diligence-inputs-v1", "p5-diligence-inputs-v2", "p5-diligence-inputs-v3"
    ] = "p5-diligence-inputs-v2"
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
    narrative_amounts: tuple[NarrativeAmount, ...] = Field(
        default=(), exclude_if=lambda amounts: not amounts
    )
    receivable_statements: tuple[ReceivableStatement, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    customer_balances: tuple[CustomerBalanceSelection, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    customer_review_notes: tuple[ReceivableReviewNote, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    r04_cost_presentations: tuple[R04CostPresentation, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    policy: BusinessPolicy
    resources: ResourcePolicy
    interest_expense_review: AnnualInterestExpenseReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    cash_payment_summary: bool = Field(
        default=False, strict=True, exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def coherent_inputs(self) -> Self:
        if (
            self.schema_version == "p5-diligence-inputs-v1"
            and "cash_payment_summary" in self.model_fields_set
        ):
            raise ValueError("旧 v1 输入不接受现金支付来源汇总")
        if self.interest_expense_review is not None:
            if self.schema_version == "p5-diligence-inputs-v1":
                raise ValueError("旧 v1 输入不接受年度费用分析政策")
            if not set(self.interest_expense_review.annual_periods) <= set(
                self.target.snapshot.analysis.periods
            ):
                raise ValueError("年度费用期间超出冻结目标范围")
        if self.schema_version == "p5-diligence-inputs-v1" and (
            "r04_cost_presentations" in self.model_fields_set
            or "r04_cost_basis" in self.policy.model_fields_set
        ):
            raise ValueError("v1不允许成本展示新字段，包括空值")
        if self.r04_cost_presentations and self.policy.r04_cost_basis is None:
            raise ValueError("成本展示证据需要显式新政策")
        target_facts = {f.fact_id: f for f in self.target.snapshot.facts}
        cost_ids = [p.cost_fact_id for p in self.r04_cost_presentations]
        if len(set(cost_ids)) != len(cost_ids):
            raise ValueError("同一成本事实不能重复展示记录")
        for presentation in self.r04_cost_presentations:
            fact = target_facts.get(presentation.cost_fact_id)
            if fact is None:
                raise ValueError("成本展示只能绑定目标成本事实")
            presentation.validate_fact(fact, self.policy.equations.monetary_units)
        object.__setattr__(
            self,
            "r04_cost_presentations",
            tuple(sorted(self.r04_cost_presentations, key=lambda p: str(p.cost_fact_id))),
        )
        profiles = (self.target_profile, *(p.profile for p in self.peers))
        modern = self.schema_version == "p5-diligence-inputs-v3"
        if not modern and (
            any(p and "evidence_bundle" in p.model_fields_set for p in profiles)
            or any(p.profile is None for p in self.peers)
        ):
            raise ValueError("旧输入不允许多来源字段或缺候选画像")
        snapshots = (self.target, *(p.snapshot for p in self.peers))
        bundles = [p.evidence_bundle for p in profiles if p and p.evidence_bundle]
        for profile, snapshot in zip(profiles, snapshots, strict=True):
            if profile and profile.evidence_bundle:
                profile.evidence_bundle.validate_snapshot(snapshot)
        if any(s.snapshot.decimal_policy != self.policy.equations.decimal for s in snapshots):
            raise ValueError("全部快照必须使用同一冻结 Decimal 政策")
        if len(self.peers) > 20:
            raise ValueError("peer 候选超过 Goal 上限")
        facts = [f for s in snapshots for f in s.snapshot.facts] + list(self.narrative_amounts)
        if len({f.fact_id for f in facts}) != len(facts):
            raise ValueError("跨快照重复 fact_id；同一来源不能作为多个 peer")
        docs = {d.doc_id: d.file_sha256 for s in snapshots for d in s.snapshot.analysis.documents}
        if len(docs) != sum(len(s.snapshot.analysis.documents) for s in snapshots):
            raise ValueError("目标/peer 文档身份重复")
        if len(set(docs.values())) != len(docs):
            raise ValueError("同一原件不能通过更换文档或主体身份充当多个独立来源")
        sources = [d.source for d in self.disclosures] + [c.source for c in self.cash_compositions]
        sources += [e.source for r in self.evidence_revisions for e in r.evidence]
        sources += [a.source for a in self.narrative_amounts]
        sources += [s.source for s in self.receivable_statements]
        for source in sources:
            if docs.get(source.doc_id) != source.file_sha256:
                raise ValueError("核验文本超出冻结文档/hash")
        target = self.target.snapshot.analysis
        target_docs = {d.doc_id: d.file_sha256 for d in target.documents}
        receivable_ids = validate_receivable_inputs(self)
        if len({(a.source.sha256, a.start, a.end) for a in self.narrative_amounts}) != len(
            self.narrative_amounts
        ):
            raise ValueError("同一段落数字不能重复登记为多个金额事实")
        for amount in self.narrative_amounts:
            disclosures = [d for d in self.disclosures if d.source == amount.source]
            periods = {
                d.change_context.effective_period if d.change_context else d.period
                for d in disclosures
            }
            measurements = {
                d.change_context.impact_measurement for d in disclosures if d.change_context
            }
            bindings = [
                n
                for n in self.text_numbers
                if n.fact_id == amount.fact_id
                and n.kind == "financial"
                and n.source_sha256 == amount.source.raw_sha256
                and (n.start, n.end) == (amount.start, amount.end)
            ]
            if (
                target_docs.get(amount.source.doc_id) != amount.source.file_sha256
                or (amount.entity_id, amount.scope, amount.currency)
                != (target.entity_id, target.scope, target.currency)
                or (
                    (bool(disclosures) or amount.period not in target.periods)
                    if amount.fact_id in receivable_ids
                    else amount.period not in periods
                )
                or (measurements and measurements != {amount.impact_measurement})
                or (not measurements and amount.impact_measurement is not None)
                or len(bindings) != 1
                or amount.sha256 not in self.policy.qualification_hashes
            ):
                raise ValueError("段落金额超出冻结目标、期间或尚无核验资格")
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
            context = disclosure.change_context
            if context is not None and (
                self.policy.policy_change_scope != "current_and_announced_future"
                or context.disclosed_on > self.policy.information_cutoff
                or (
                    self.report_available_on is not None
                    and context.disclosed_on < self.report_available_on
                )
            ):
                raise ValueError("变更时点缺少已采纳政策或超出信息截止/报告可得日期")
            if (
                self.policy.policy_change_scope == "current_and_announced_future"
                and disclosure.rule_code == "R12"
                and disclosure.classification == "policy_changed"
                and context is None
            ):
                raise ValueError("新口径的 R12 变更必须明确生效期间和影响性质")
        if tuple(r.revision for r in self.evidence_revisions) != tuple(
            range(len(self.evidence_revisions))
        ):
            raise ValueError("证据修订必须从零开始连续且不超过两次补证")
        originals = {
            d.file_sha256: d.original_bytes
            for s in snapshots
            for d in s.snapshot.analysis.documents
        }
        for bundle in bundles:
            for profile_source in bundle.sources:
                digest = profile_source.requirement.file_sha256
                if digest in originals and originals[digest] != profile_source.original_bytes:
                    raise ValueError("同一原件的字节计量冲突")
                originals[digest] = profile_source.original_bytes
        self.resources.check("documents", len(originals))
        self.resources.check(
            "peer_documents", sum(len(p.snapshot.snapshot.analysis.documents) for p in self.peers)
        )
        self.resources.check("facts", len(facts))
        self.resources.check(
            "original_bytes",
            sum(originals.values()),
        )
        self.resources.check(
            "text_bytes",
            sum(len(f.source.raw_text.encode()) for s in snapshots for f in s.snapshot.facts)
            + sum(len(s.raw_text.encode()) for s in sources)
            + sum(len(q.args_json.encode()) for q in queries),
            # 附加证据只影响v3；旧版包在入口被拒绝。
        )
        if bundles:
            self.resources.check(
                "text_bytes",
                sum(len(f.source.raw_text.encode()) for s in snapshots for f in s.snapshot.facts)
                + sum(len(s.raw_text.encode()) for s in sources)
                + sum(len(q.args_json.encode()) for q in queries)
                + sum(len(s.evidence_text.encode()) for b in bundles for s in b.sources),
            )
        self.resources.check("snapshot_bytes", len(self.model_dump_json().encode()))
        self.resources.check("repairs", len(self.evidence_revisions) - 1)
        return self

    def facts(self) -> dict[UUID, SnapshotFact | NarrativeAmount]:
        return {
            f.fact_id: f
            for s in (self.target, *(p.snapshot for p in self.peers))
            for f in s.snapshot.facts
        } | {a.fact_id: a for a in self.narrative_amounts}

    def admits(self, receipt: ReviewReceipt) -> bool:
        return receipt.sha256 in self.policy.qualification_hashes

    def profile_gaps(self) -> tuple[str, ...]:
        if self.schema_version != "p5-diligence-inputs-v3":
            return ()
        gaps = []
        for artifact, profile in (
            (self.target, self.target_profile),
            *((p.snapshot, p.profile) for p in self.peers),
        ):
            prefix = f"profile:{artifact.snapshot.analysis.entity_id}:"
            if profile is None:
                gaps.append(prefix + "missing_profile")
                continue
            bundle = profile.evidence_bundle
            if bundle is None:
                gaps.append(prefix + "missing_evidence_bundle")
            else:
                gaps.extend(
                    prefix + g
                    for g in bundle.gaps(profile.available_on, self.policy.information_cutoff)
                )
                if bundle.sha256 not in self.policy.qualification_hashes:
                    gaps.append(prefix + "missing_technical_qualification")
            if (
                profile.receipt is None
                or not self.admits(profile.receipt)
                or profile.receipt.proposition_sha256 != profile.proposition_sha256
            ):
                gaps.append(prefix + "missing_complete_profile_review")
            if profile.economic_group.strip().casefold() in {"unknown", "未知"}:
                gaps.append(prefix + "unknown_economic_group")
            if profile.size_band is None:
                gaps.append(prefix + "missing_size_band")
        return tuple(gaps)

    @property
    def report_available_on(self) -> date | None:
        profile = self.target_profile
        if self.schema_version != "p5-diligence-inputs-v3":
            return profile.available_on if profile else None
        primary = profile.evidence_bundle.primary if profile and profile.evidence_bundle else None
        return primary.published_on if primary else None
