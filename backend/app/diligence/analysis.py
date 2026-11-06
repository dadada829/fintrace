"""完整离线用例：规则、命题修订、风险排序及同源报告；不直接进行 IO。"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, model_validator

from app.diligence.contracts import (
    AnalysisPeriod,
    AnalysisScope,
    Citation,
    EvidenceLink,
    Finding,
    FrozenContract,
    GapReason,
    Hypothesis,
    HypothesisStatus,
    InputGap,
    Name,
    NumericClaim,
    ReportSection,
    RuleOutcome,
    Sha256,
)
from app.diligence.evidence import (
    EvidenceBundleRevision,
    HypothesisRevision,
    apply_evidence_revision,
)
from app.diligence.inputs import (
    CashComposition,
    DiligenceInputs,
    Disclosure,
    PolicyChangeContext,
    ReceivableReviewNote,
    ReceivableStatement,
    observation_id,
)
from app.diligence.report import NumericOccurrence, RenderedReport, RenderPolicy, display_value
from app.facts.models import Agreement
from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.grounding.text import verify_text_numbers
from app.rules.engine import RuleResult, evaluate_rules

SECTION_NAMES = (
    "分析范围与版本",
    "输入质量",
    "勾稽",
    "异动",
    "同业",
    "治理披露",
    "重大及一般发现",
    "待核实及被排除假设",
    "未评估与外部失败",
    "方法与限制",
    "数字与引用清单",
)
CAUSES = {
    "revenue_timing": "收入确认时点差异可能影响跨期比较",
    "working_capital": "营运资本变动可能影响现金流表现",
    "reporting_scope": "报告口径差异可能影响可比性",
    "cash_classification": "现金项目分类可能影响勾稽",
    "accounting_change": "会计政策变更可能影响可比性",
}


def identity(input_sha: str, kind: str, *parts: object) -> UUID:
    return uuid5(
        NAMESPACE_URL, ":".join(str(p) for p in ("fintrace:p5:v2", input_sha, kind, *parts))
    )


class BusinessDraft(FrozenContract):
    input_sha256: Sha256
    rules: tuple[RuleResult, ...]
    claims: tuple[NumericClaim, ...]
    citations: tuple[Citation, ...]
    hypotheses: tuple[Hypothesis, ...]


class RiskRank(FrozenContract):
    finding_id: UUID
    severity: Literal["low", "medium", "high", "critical"]
    evidence_strength: Literal["qualified"] = "qualified"
    impact_level: int = Field(gt=0, strict=True)
    reason: Name


class PolicyChangeNotice(FrozenContract):
    disclosure_sha256: Sha256
    source_sha256: Sha256
    reporting_period: AnalysisPeriod
    material: bool | None
    context: PolicyChangeContext
    dependency_key: Name
    claim_ids: tuple[UUID, ...]


class ReceivableMethodNotice(FrozenContract):
    profile: Literal["qualified_customer_receivables_v1"] = "qualified_customer_receivables_v1"
    information_cutoff: date
    statement_hashes: tuple[Sha256, ...]
    selection_hashes: tuple[Sha256, ...]
    # 每项：客户金额身份、原单位、原文小数位；计算显示位数不提高原文精度。
    reported_precision: tuple[tuple[UUID, Name, int], ...]
    review_notes: tuple[ReceivableReviewNote, ...] = ()


def _receivable_method_notice(inputs: DiligenceInputs) -> ReceivableMethodNotice | None:
    if inputs.policy.receivable_basis is None:
        return None
    customer_ids = {
        e.fact_id
        for s in inputs.receivable_statements
        for e in s.entries
        if e.component == "customer_net"
    }
    precision = []
    for amount in sorted(inputs.narrative_amounts, key=lambda a: str(a.fact_id)):
        if amount.fact_id in customer_ids:
            raw = amount.source.raw_text[amount.start : amount.end]
            precision.append((amount.fact_id, amount.unit, len(raw.partition(".")[2])))
    return ReceivableMethodNotice(
        information_cutoff=inputs.policy.information_cutoff,
        statement_hashes=tuple(sorted(s.sha256 for s in inputs.receivable_statements)),
        selection_hashes=tuple(sorted(s.sha256 for s in inputs.customer_balances)),
        reported_precision=tuple(precision),
        review_notes=tuple(sorted(inputs.customer_review_notes, key=lambda n: n.period.end)),
    )


class DiligenceAnalysis(FrozenContract):
    schema_version: Literal["p5-diligence-report-v2", "p5-diligence-report-v3"] = (
        "p5-diligence-report-v2"
    )
    input_sha256: Sha256
    policy_sha256: Sha256
    policy_basis: Name
    input_gaps: tuple[InputGap, ...]
    analysis_scope: AnalysisScope
    status: Literal["completed", "degraded"]
    sections: tuple[ReportSection, ...]
    rules: tuple[RuleResult, ...]
    claims: tuple[NumericClaim, ...]
    citations: tuple[Citation, ...]
    hypotheses: tuple[Hypothesis, ...]
    hypothesis_history: tuple[HypothesisRevision, ...]
    findings: tuple[Finding, ...]
    ranking: tuple[RiskRank, ...]
    evidence_sha256: Sha256
    gaps: tuple[Name, ...]
    external_failures: tuple[Name, ...]
    policy_changes: tuple[PolicyChangeNotice, ...] = Field(
        default=(), exclude_if=lambda values: not values
    )
    receivable_method: ReceivableMethodNotice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    source_validation: tuple[tuple[UUID, Agreement], ...] = Field(
        default=(), exclude_if=lambda values: not values
    )

    @model_validator(mode="after")
    def validation_version(self) -> DiligenceAnalysis:
        if self.source_validation and self.schema_version != "p5-diligence-report-v3":
            raise ValueError("独立来源状态必须使用新版报告契约")
        if len({fid for fid, _ in self.source_validation}) != len(self.source_validation):
            raise ValueError("报告独立来源状态身份重复")
        if any(state == Agreement.MISMATCH for _, state in self.source_validation):
            raise ValueError("独立来源冲突事实不能作为报告合格输入")
        return self


def prepare_draft(inputs: DiligenceInputs, rules: tuple[RuleResult, ...]) -> BusinessDraft:
    input_sha = inputs.sha256
    facts = inputs.facts()
    claims: dict[UUID, NumericClaim] = {}
    claim_inputs: dict[UUID, set[UUID]] = {}
    per_rule_claims: dict[tuple[str, str], list[UUID]] = {}

    def add_fact_claim(fact_id: UUID) -> UUID:
        fact = facts[fact_id]
        claim_id = identity(input_sha, "fact", fact.fact_id)
        claims[claim_id] = NumericClaim(
            claim_id=claim_id,
            snapshot_sha256=input_sha,
            value=fact.value,
            unit=fact.unit,
            scale=fact.scale,
            currency=fact.currency,
            entity_id=fact.entity_id,
            scope=fact.scope,
            period=fact.period,
            source_kind="fact",
            source_id=fact.fact_id,
            formula_id=None,
            formula_version=None,
        )
        claim_inputs[claim_id] = {fact.fact_id}
        return claim_id

    for result in rules:
        key = result.code, result.period.sha256
        per_rule_claims[key] = []
        for role in result.inputs:
            per_rule_claims[key].append(add_fact_claim(role.fact_id))
        for measure in result.measures:
            claim_id = identity(
                input_sha, "measure", result.code, result.period.sha256, measure.name
            )
            target = inputs.target.snapshot.analysis
            claims[claim_id] = NumericClaim(
                claim_id=claim_id,
                snapshot_sha256=input_sha,
                value=measure.value,
                unit=measure.unit,
                scale=1,
                currency=target.currency,
                entity_id=target.entity_id,
                scope=target.scope,
                period=result.period,
                source_kind="calculation",
                source_id=None,
                formula_id=f"p5-rule:{result.code}:{measure.name}",
                formula_version=result.version,
                inputs=measure.inputs,
            )
            claim_inputs[claim_id] = {i.fact_id for i in measure.inputs}
            per_rule_claims[key].append(claim_id)
    if inputs.cash_payment_summary:
        # 已冻结目标范围的原值直接列入数字与引用清单，不凭支付金额推断风险。
        for fact in inputs.target.snapshot.facts:
            if fact.metric_code in CASH_FLOW_METRICS:
                add_fact_claim(fact.fact_id)
    citations: dict[UUID, Citation] = {}
    for fact_id in sorted({f for fs in claim_inputs.values() for f in fs}, key=str):
        citation_id = identity(input_sha, "cell", fact_id)
        citations[citation_id] = Citation(
            citation_id=citation_id,
            source=facts[fact_id].source,
            claim_ids=tuple(
                sorted((c for c, ids in claim_inputs.items() if fact_id in ids), key=str)
            ),
            supports="核对直接值及全部派生输入，不独立证明异常成因",
        )
    hypotheses = []
    qualified_sources: tuple[Disclosure | CashComposition | ReceivableStatement, ...] = (
        *inputs.disclosures,
        *inputs.cash_compositions,
        *inputs.receivable_statements,
    )
    for result in rules:
        for qualification in qualified_sources:
            if qualification.receipt.sha256 in result.qualification_hashes:
                verify_text_numbers(qualification.source, inputs)
                cid = identity(
                    input_sha,
                    "disclosure" if isinstance(qualification, Disclosure) else "qualification",
                    qualification.sha256,
                )
                citations[cid] = Citation(
                    citation_id=cid,
                    source=qualification.source,
                    claim_ids=(),
                    supports=(
                        "支持冻结的客户分项、日期与可比性资格；不证明异常成因"
                        if isinstance(qualification, ReceivableStatement)
                        else "仅支持冻结核验记录绑定的披露或现金组成完整性命题"
                    ),
                )
        if result.outcome != RuleOutcome.TRIGGERED:
            continue
        hypothesis_id = observation_id(inputs.target.snapshot_sha256, result.code, result.period)
        linked_ids = {i.fact_id for i in result.inputs}
        numeric_citations = tuple(
            sorted((identity(input_sha, "cell", i) for i in linked_ids), key=str)
        )
        proofs = []
        if numeric_citations:
            proofs.append(
                EvidenceLink(
                    evidence_id=uuid5(hypothesis_id, result.sha256),
                    hypothesis_id=hypothesis_id,
                    polarity="supports",
                    source_id=identity(input_sha, "rule", result.code, result.period.sha256),
                    source_sha256=result.sha256,
                    source_kind="calculation",
                    citation_ids=numeric_citations,
                    judgment="冻结事实经确定性规则重算支持该异常观察；不证明成因",
                    judge_id="p5-deterministic-observation-v2",
                    qualification_sha256=inputs.policy.sha256,
                )
            )
        for disclosure in inputs.disclosures:
            if disclosure.receipt.sha256 not in result.qualification_hashes:
                continue
            verify_text_numbers(disclosure.source, inputs)
            citation_id = identity(input_sha, "disclosure", disclosure.sha256)
            citations[citation_id] = Citation(
                citation_id=citation_id,
                source=disclosure.source,
                claim_ids=(),
                supports="仅支持已核验的披露类型和重大性命题",
            )
            proofs.append(
                EvidenceLink(
                    evidence_id=uuid5(hypothesis_id, disclosure.sha256),
                    hypothesis_id=hypothesis_id,
                    polarity="supports",
                    source_id=disclosure.source.chunk_id,
                    source_sha256=disclosure.source.raw_sha256,
                    source_kind="narrative",
                    citation_ids=(citation_id,),
                    judgment="合格核验记录支持该披露观察",
                    judge_id=disclosure.receipt.actor,
                    qualification_sha256=disclosure.receipt.sha256,
                )
            )
        hypotheses.append(
            Hypothesis(
                hypothesis_id=hypothesis_id,
                revision=1,
                predecessor_sha256=None,
                kind="observation",
                statement=f"{result.code} 在冻结输入与政策下触发异常观察",
                status=HypothesisStatus.OPEN,
                evidence=tuple(proofs),
                reason="观察与成因分开，等待命题评估",
            )
        )
    observations = {h.hypothesis_id for h in hypotheses}
    for candidate in inputs.candidate_causes:
        if candidate.observation_id not in observations:
            raise ValueError("原因候选没有对应已触发异常观察")
        hypotheses.append(
            Hypothesis(
                hypothesis_id=uuid5(candidate.observation_id, candidate.category),
                revision=1,
                predecessor_sha256=None,
                kind="cause",
                statement=CAUSES[candidate.category],
                status=HypothesisStatus.OPEN,
                evidence=(),
                reason="仅候选原因，尚未判为事实",
            )
        )
    inputs.resources.check("hypotheses", len(hypotheses))
    return BusinessDraft(
        input_sha256=input_sha,
        rules=rules,
        claims=tuple(sorted(claims.values(), key=lambda c: str(c.claim_id))),
        citations=tuple(sorted(citations.values(), key=lambda c: str(c.citation_id))),
        hypotheses=tuple(hypotheses),
    )


def assemble_report(
    inputs: DiligenceInputs, draft: BusinessDraft, evidence: EvidenceBundleRevision
) -> DiligenceAnalysis:
    if draft.input_sha256 != inputs.sha256 or evidence.input_sha256 != inputs.sha256:
        raise ValueError("报告输入/证据包来自其他分析")
    latest = {h.hypothesis_id: h for h in draft.hypotheses}
    for revision in evidence.history:
        latest[revision.hypothesis.hypothesis_id] = revision.hypothesis
    citations = {c.citation_id: c for c in (*draft.citations, *evidence.citations)}
    claims = {c.claim_id: c for c in draft.claims}
    facts = inputs.facts()
    # 原文里财务数值也登记为声明；日期/页码不属于财务声明。
    for citation in tuple(citations.values()):
        if citation.source.kind != "narrative":
            continue
        spans = verify_text_numbers(citation.source, inputs)
        ids = []
        for span in spans:
            if span.kind != "financial":
                continue
            fact = facts[span.fact_id]
            claim_id = identity(inputs.sha256, "fact", fact.fact_id)
            if claim_id not in claims:
                claims[claim_id] = NumericClaim(
                    claim_id=claim_id,
                    snapshot_sha256=inputs.sha256,
                    value=fact.value,
                    unit=fact.unit,
                    scale=fact.scale,
                    currency=fact.currency,
                    entity_id=fact.entity_id,
                    scope=fact.scope,
                    period=fact.period,
                    source_kind="fact",
                    source_id=fact.fact_id,
                    formula_id=None,
                    formula_version=None,
                )
            ids.append(claim_id)
            cell_id = identity(inputs.sha256, "cell", fact.fact_id)
            if cell_id not in citations:
                citations[cell_id] = Citation(
                    citation_id=cell_id,
                    source=fact.source,
                    claim_ids=(claim_id,),
                    supports=(
                        "原文财务数字对应的冻结段落及数字区间"
                        if fact.source.kind == "narrative"
                        else "原文财务数字对应的冻结事实源格"
                    ),
                )
        citations[citation.citation_id] = Citation(
            citation_id=citation.citation_id,
            source=citation.source,
            claim_ids=tuple(sorted(set(ids) | set(citation.claim_ids), key=str)),
            supports=citation.supports,
        )
    severity = dict(inputs.policy.severity_by_rule)
    impacts = dict(inputs.policy.impact_by_rule)
    observation_rules = {
        observation_id(inputs.target.snapshot_sha256, r.code, r.period): r for r in draft.rules
    }
    findings, ranking = [], []
    for h in latest.values():
        if h.status != HypothesisStatus.CONFIRMED:
            continue
        rule = observation_rules.get(h.hypothesis_id)
        if rule is None:
            parent = next(
                (
                    c.observation_id
                    for c in inputs.candidate_causes
                    if uuid5(c.observation_id, c.category) == h.hypothesis_id
                ),
                None,
            )
            rule = observation_rules.get(parent) if parent is not None else None
        if rule is None:
            raise ValueError("已确认命题缺少风险政策对应规则")
        finding_id = identity(inputs.sha256, "finding", h.hypothesis_id, h.sha256)
        claim_ids = {identity(inputs.sha256, "fact", i.fact_id) for i in rule.inputs}
        claim_ids.update(
            identity(inputs.sha256, "measure", rule.code, rule.period.sha256, m.name)
            for m in rule.measures
        )
        citation_ids = {i for e in h.evidence for i in e.citation_ids}
        # 确定性派生值的各输入引用全部保留。
        citation_ids.update(
            c.citation_id for c in citations.values() if set(c.claim_ids) & claim_ids
        )
        finding = Finding(
            finding_id=finding_id,
            hypothesis_id=h.hypothesis_id,
            assertion=h.statement,
            severity=severity[rule.code],
            evidence_strength="qualified",
            verified=True,
            claim_ids=tuple(sorted(claim_ids, key=str)),
            citation_ids=tuple(sorted(citation_ids, key=str)),
        )
        findings.append(finding)
        ranking.append(
            RiskRank(
                finding_id=finding_id,
                severity=finding.severity,
                impact_level=impacts[rule.code],
                reason="按冻结的严重度、合格证据强度、影响面和稳定身份排序；不是风险概率",
            )
        )
    levels = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    ranking.sort(key=lambda r: (-levels[r.severity], -r.impact_level, str(r.finding_id)))
    by_id = {f.finding_id: f for f in findings}
    findings = [by_id[r.finding_id] for r in ranking]
    unassessed = [r for r in draft.rules if r.outcome == RuleOutcome.UNASSESSED]
    gaps = (
        [f"{r.code}:{r.period.end}:{r.reason}" for r in unassessed]
        + list(evidence.gaps)
        + list(inputs.profile_gaps())
    )
    grouped = {
        "勾稽": ("R01", "R02", "R03", "R04", "R05"),
        "异动": ("R06", "R07", "R08", "R09"),
        "同业": ("R10",),
        "治理披露": ("R11", "R12"),
    }
    section_names = SECTION_NAMES
    if inputs.interest_expense_review is not None:
        grouped["年度费用"] = ("R13",)
        section_names = (*SECTION_NAMES[:4], "年度费用", *SECTION_NAMES[4:])
    disclose_validation = inputs.schema_version in (
        "p5-diligence-inputs-v2",
        "p5-diligence-inputs-v3",
    )
    source_validation = (
        tuple(
            sorted(
                (
                    (fact.fact_id, fact.xbrl_agreement)
                    for snapshot in (inputs.target, *(peer.snapshot for peer in inputs.peers))
                    for fact in snapshot.snapshot.facts
                ),
                key=lambda item: str(item[0]),
            )
        )
        if disclose_validation
        else ()
    )
    unverified = disclose_validation and (
        not source_validation or any(state == Agreement.NO_DATA for _, state in source_validation)
    )
    sections = []
    for name in section_names:
        missing = (
            (
                any(r.code in grouped[name] for r in unassessed)
                or (name == "同业" and bool(inputs.profile_gaps()))
            )
            if name in grouped
            else bool(inputs.target.snapshot.gaps) or unverified
            if name == "输入质量"
            else bool(evidence.gaps)
            if name in ("待核实及被排除假设", "重大及一般发现")
            else False
        )
        sections.append(
            ReportSection(
                name=name,
                status="unassessed" if missing else "completed",
                gap=InputGap(
                    reason=GapReason.MISSING_INPUT, detail="相应输入、政策或命题证据尚未齐备"
                )
                if missing
                else None,
            )
        )
    result = DiligenceAnalysis(
        schema_version="p5-diligence-report-v3"
        if disclose_validation
        else "p5-diligence-report-v2",
        source_validation=source_validation,
        input_sha256=inputs.sha256,
        policy_sha256=inputs.policy.sha256,
        policy_basis=inputs.policy.threshold_basis,
        input_gaps=inputs.target.snapshot.gaps,
        analysis_scope=inputs.target.snapshot.analysis,
        status="degraded"
        if gaps or evidence.failures or inputs.target.snapshot.gaps or unverified
        else "completed",
        sections=tuple(sections),
        rules=draft.rules,
        claims=tuple(sorted(claims.values(), key=lambda c: str(c.claim_id))),
        citations=tuple(sorted(citations.values(), key=lambda c: str(c.citation_id))),
        hypotheses=tuple(sorted(latest.values(), key=lambda h: str(h.hypothesis_id))),
        hypothesis_history=evidence.history,
        findings=tuple(findings),
        ranking=tuple(ranking),
        evidence_sha256=evidence.sha256,
        gaps=tuple(gaps),
        external_failures=evidence.failures,
        policy_changes=tuple(
            PolicyChangeNotice(
                disclosure_sha256=d.sha256,
                source_sha256=d.source.raw_sha256,
                reporting_period=d.period,
                material=d.material,
                context=d.change_context,
                dependency_key=f"{d.entity_id}:R12:{d.change_context.event_key}",
                claim_ids=tuple(
                    sorted(
                        {
                            claim_id
                            for c in citations.values()
                            if c.source == d.source
                            for claim_id in c.claim_ids
                        },
                        key=str,
                    )
                ),
            )
            for d in inputs.disclosures
            if d.change_context is not None
            and any(d.receipt.sha256 in r.qualification_hashes for r in draft.rules)
        ),
        receivable_method=_receivable_method_notice(inputs),
    )
    inputs.resources.check("report_bytes", len(result.model_dump_json().encode()))
    return result


def analyze_diligence(
    inputs: DiligenceInputs, *, cancelled: Callable[[], bool] = lambda: False
) -> DiligenceAnalysis:
    rules = evaluate_rules(inputs, cancelled=cancelled)
    draft = prepare_draft(inputs, rules)
    evidence = None
    for revision in range(len(inputs.evidence_revisions)):
        evidence = apply_evidence_revision(inputs, draft.hypotheses, revision, evidence)
        from app.diligence.evidence import repair_available

        if not repair_available(inputs, evidence):
            break
    if evidence is None:
        raise ValueError("缺少初始证据修订")
    return assemble_report(inputs, draft, evidence)


def verify_diligence(report: DiligenceAnalysis, inputs: DiligenceInputs) -> None:
    """完整重放核验包括判断、数字、文本数字、修订历史和风险次序。"""
    expected = analyze_diligence(inputs)
    if report != expected:
        raise ValueError("报告与冻结输入的完整确定性重放不一致")
    if len({c.claim_id for c in report.claims}) != len(report.claims):
        raise ValueError("数字声明身份重复")
    citations = {c.citation_id: c for c in report.citations}
    claims = {c.claim_id: c for c in report.claims}
    facts = inputs.facts()
    for claim in claims.values():
        required = (
            {i.fact_id for i in claim.inputs}
            if claim.source_kind == "calculation"
            else {claim.source_id}
        )
        if None in required:
            raise ValueError("直接数字声明缺少来源")
        required_ids = {i for i in required if i is not None}
        covered: set[UUID] = set()
        for c in report.citations:
            if claim.claim_id in c.claim_ids:
                covered.update(i for i in required_ids if facts[i].source == c.source)
        if covered != required_ids:
            raise ValueError("数字声明缺少完整原始输入的源格或段落金额引用")
    for finding in report.findings:
        if (
            not set(finding.claim_ids) <= claims.keys()
            or not set(finding.citation_ids) <= citations.keys()
        ):
            raise ValueError("正式发现引用悬空")


def render_diligence(
    report: DiligenceAnalysis, policy: RenderPolicy = RenderPolicy()
) -> RenderedReport:
    claims = {c.claim_id: c for c in report.claims}
    validation = dict(report.source_validation)
    lines = [
        "# 尽调报告",
        "",
        f"覆盖状态：{report.status}",
        "",
        f"主体：`{report.analysis_scope.entity_id}`；口径：{report.analysis_scope.scope.value}；币种：{report.analysis_scope.currency}",
        f"冻结输入：`{report.input_sha256}`",
        f"政策：`{report.policy_sha256}`",
        "",
    ]
    for section in report.sections:
        lines.extend([f"## {section.name}", "", f"章节状态：{section.status}", ""])
        if section.name == "输入质量" and report.schema_version == "p5-diligence-report-v3":
            lines.append(
                "独立来源核验未覆盖全部输入；相关数值仍按原件抽取呈现，核验状态列在数字声明下。"
                if not validation or Agreement.NO_DATA in validation.values()
                else "已记录输入的独立来源比对状态；具体状态列在数字声明下，仍须核对口径及原件。"
            )
        elif section.name in ("勾稽", "异动", "同业", "治理披露", "年度费用"):
            codes = {
                "勾稽": {f"R{i:02}" for i in range(1, 6)},
                "异动": {f"R{i:02}" for i in range(6, 10)},
                "同业": {"R10"},
                "治理披露": {"R11", "R12"},
                "年度费用": {"R13"},
            }[section.name]
            for rule in report.rules:
                if rule.code in codes:
                    lines.append(
                        f"- {rule.code} / `{rule.period.end}`：{rule.outcome.value}；"
                        f"{rule.explanation}"
                    )
                    if rule.code == "R13":
                        for role in rule.inputs:
                            cid = identity(report.input_sha256, "fact", role.fact_id)
                            label = (
                                "本期利息费用"
                                if role.role == "current_interest_expense"
                                else "上期利息费用"
                            )
                            value = display_value(claims[cid], policy)
                            lines.append(
                                f"  - {label}：[{value}](#claim-{cid}) "
                                f"{claims[cid].unit} {claims[cid].currency}"
                            )
                        for measure in rule.measures:
                            cid = identity(
                                report.input_sha256,
                                "measure",
                                rule.code,
                                rule.period.sha256,
                                measure.name,
                            )
                            label = (
                                "变化金额"
                                if measure.name == "change_amount"
                                else "变化率（小数比率）"
                            )
                            unit = (
                                report.analysis_scope.currency if measure.unit == "currency" else ""
                            )
                            value = display_value(claims[cid], policy)
                            lines.append(f"  - {label}：[{value}](#claim-{cid}) {unit}")
                    if rule.code == "R07" and rule.version == "3":
                        labels = {
                            "current_days": "本年客户周转估算",
                            "prior_days": "上年客户周转估算",
                            "days_increase": "周转天数差",
                        }
                        for measure in rule.measures:
                            cid = identity(
                                report.input_sha256,
                                "measure",
                                rule.code,
                                rule.period.sha256,
                                measure.name,
                            )
                            lines.append(
                                f"  - {labels[measure.name]}："
                                f"[{display_value(claims[cid], policy)}](#claim-{cid}) 天"
                            )
                    if rule.code == "R04" and rule.version == "4" and rule.measures:
                        lines.append(
                            "  - 方法：仅对已核验费用负展示成本计算相反数，作为派生规范成本；"
                            "收入减去规范成本与毛利之和，保留原残差方向及容差基数。"
                            "原格负值与独立来源未核验状态保留；原件舍入限定仍适用，差异不认定财务错误。"
                        )
                        for measure in rule.measures:
                            labels = {
                                "normalized_cost": "规范成本（派生量）",
                                "residual": "勾稽残差",
                                "tolerance": "勾稽容差",
                            }
                            cid = identity(
                                report.input_sha256,
                                "measure",
                                rule.code,
                                rule.period.sha256,
                                measure.name,
                            )
                            lines.append(
                                f"  - {labels[measure.name]}："
                                f"[{display_value(claims[cid], policy)}](#claim-{cid}) "
                                f"{report.analysis_scope.currency}"
                            )
            if section.name == "治理披露":
                for notice in report.policy_changes:
                    context = notice.context
                    timing = (
                        ("已宣布未来重大变更" if notice.material else "已宣布未来变更")
                        if context.timing == "announced_future"
                        else "当期生效变更"
                    )
                    measurement = (
                        "预测影响，尚未实现"
                        if context.impact_measurement == "forecast"
                        else "已实现影响"
                    )
                    lines.append(
                        f"- {timing}；报告期末 `{notice.reporting_period.end}`；"
                        f"生效期间 `{context.effective_period.start}` 至 "
                        f"`{context.effective_period.end}`；{measurement}。"
                    )
        elif section.name == "数字与引用清单":
            for claim in report.claims:
                measurement = next(
                    (
                        "；预测影响，尚未实现"
                        if n.context.impact_measurement == "forecast"
                        else "；已实现影响"
                        for n in report.policy_changes
                        if claim.claim_id in n.claim_ids
                    ),
                    "",
                )
                lines.extend(
                    [
                        f'<a id="claim-{claim.claim_id}"></a>',
                        f"- [{display_value(claim, policy)}](#claim-{claim.claim_id}) "
                        f"{claim.unit}{measurement}；声明 `{claim.claim_id}`",
                    ]
                )
                if report.schema_version == "p5-diligence-report-v3":
                    required = (
                        {item.fact_id for item in claim.inputs}
                        if claim.source_kind == "calculation"
                        else {claim.source_id}
                    )
                    states = {validation.get(fid) if fid is not None else None for fid in required}
                    validation_notice = (
                        "未登记独立来源状态"
                        if None in states or not states
                        else "未验证"
                        if Agreement.NO_DATA in states
                        else "舍入差异"
                        if Agreement.ROUNDING_DIFF in states
                        else "匹配"
                    )
                    prefix = (
                        "派生值的输入核验" if claim.source_kind == "calculation" else "独立来源核验"
                    )
                    lines.append(f"  - {prefix}：{validation_notice}。")
                for citation in report.citations:
                    if claim.claim_id in citation.claim_ids:
                        source = citation.source
                        lines.append(
                            f"  - 来源文档 `{source.doc_id}`；原件摘要 `{source.file_sha256}`"
                        )
        elif section.name == "重大及一般发现":
            lines.extend(
                f"- {f.severity}：{f.assertion}；命题 `{f.hypothesis_id}`" for f in report.findings
            )
            if not report.findings:
                lines.append("没有形成已核实发现；未评估规则不属于已排除风险。")
        elif section.name == "待核实及被排除假设":
            lines.extend(
                f"- {h.status.value}：{h.statement}；{h.reason}" for h in report.hypotheses
            )
        elif section.name == "未评估与外部失败":
            lines.extend(f"- 缺口：`{g}`" for g in report.gaps)
            # 外部失败保留诊断，不作为业务结论渲染任意财务文字。
            lines.extend(
                "- 外部任务失败，诊断已记录在结构化产物中。" for _ in report.external_failures
            )
        elif section.name == "方法与限制":
            lines.append(
                "规则观察与成因分开核验。没有证据不是反证；无法评估不等于低风险。"
                "数值由冻结输入和 Decimal 计算产生，模型不能改值。"
                "风险等级取自绑定的政策配置，其依据保存在结构化产物中。"
            )
            if report.receivable_method is not None:
                lines.append(
                    "客户应收按本期可得资料回顾，信息截止 "
                    f"`{report.receivable_method.information_cutoff}`。"
                    "以期初期末平均客户应收净额除以总收入，乘实际年度天数估算周转；未取得赊销收入。"
                    "原始金额的单位和小数位保存在结构化方法记录中，计算显示位数不增加原文精度。"
                    "周转变化不单独证明回款恶化或原因，阈值未配置时不作触发判断。"
                )
                for note in report.receivable_method.review_notes:
                    lines.append(
                        f"- 本人既有意见 / `{note.period.end}`：原文与口径一致，值得提醒。"
                        "该意见单独保留，当前规则状态见对应条目。"
                    )
        elif section.name == "分析范围与版本":
            lines.extend(
                f"- 文档 `{d.doc_id}`；原件摘要 `{d.file_sha256}`"
                for d in report.analysis_scope.documents
            )
        lines.append("")
    markdown = "\n".join(lines)
    occurrences = []
    link = re.compile(r"\[(-?\d+(?:\.\d+)?)\]\(#claim-([0-9a-f-]{36})\)")
    for match in link.finditer(markdown):
        claim_id = UUID(match[2])
        if claim_id not in claims or match[1] != display_value(claims[claim_id], policy):
            raise ValueError("渲染值不匹配声明")
        occurrences.append(
            NumericOccurrence(claim_id=claim_id, start=match.start(1), end=match.end(1))
        )
    remainder = link.sub("", markdown)
    # 元数据只有本报告实际登记的身份/hash/日期/缺口字符串可豁免。
    metadata = {
        str(report.analysis_scope.entity_id),
        report.input_sha256,
        report.policy_sha256,
        *(str(c.claim_id) for c in report.claims),
        *(str(h.hypothesis_id) for h in report.hypotheses),
        *(str(d.doc_id) for d in report.analysis_scope.documents),
        *(d.file_sha256 for d in report.analysis_scope.documents),
        *(str(c.source.doc_id) for c in report.citations),
        *(c.source.file_sha256 for c in report.citations),
        *(str(r.period.end) for r in report.rules),
        *(str(n.context.effective_period.start) for n in report.policy_changes),
        *(str(n.context.effective_period.end) for n in report.policy_changes),
        *report.gaps,
    }
    if report.receivable_method is not None:
        metadata.add(str(report.receivable_method.information_cutoff))
    if any(code not in metadata for code in re.findall(r"`([^`]*)`", remainder)):
        raise ValueError("报告包含未登记的代码片段元数据")
    remainder = re.sub(r"`[^`]*`|<a id=\"claim-[0-9a-f-]+\"></a>", "", remainder)
    if re.search(r"\d", re.sub(r"R(?:0[1-9]|1[0-3])", "", remainder)):
        raise ValueError("报告包含未绑定数字")
    if {o.claim_id for o in occurrences} != claims.keys():
        raise ValueError("渲染遗漏数字声明")
    return RenderedReport(
        markdown=markdown,
        policy=policy,
        occurrences=tuple(occurrences),
        unique_claims=len(claims),
        financial_occurrences=len(occurrences),
    )
