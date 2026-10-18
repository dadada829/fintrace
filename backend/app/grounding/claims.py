"""首链数字核验：重算 P2 公式，拒绝只绑定 UUID 而值不相符的声明。"""

from uuid import UUID

from app.diligence.contracts import AnalysisReport, CellSource, FactsSnapshot, NumericClaim
from app.rules.equations import EquationPolicy, compute_equation


def claim_fact_ids(claim: NumericClaim, snapshot: FactsSnapshot) -> frozenset[UUID]:
    facts = {f.fact_id: f for f in snapshot.facts}
    if claim.source_kind == "calculation":
        ids = frozenset(i.fact_id for i in claim.inputs)
        if not ids <= facts.keys():
            raise ValueError("计算声明存在悬空输入")
        return ids
    if claim.source_kind == "fact":
        if claim.source_id not in facts:
            raise ValueError("直接声明没有对应事实")
        return frozenset((claim.source_id,))
    matches = [f.fact_id for f in snapshot.facts if f.source.cell_id == claim.source_id]
    if len(matches) != 1:
        raise ValueError("源格声明无唯一已核验输入")
    return frozenset(matches)


def verify_numeric_claim(
    claim: NumericClaim,
    snapshot: FactsSnapshot,
    policy: EquationPolicy,
) -> None:
    if claim.snapshot_sha256 != snapshot.sha256:
        raise ValueError("数字声明来自其他快照")
    ids = claim_fact_ids(claim, snapshot)
    facts = {f.fact_id: f for f in snapshot.facts}
    if claim.source_kind != "calculation":
        fact = facts[next(iter(ids))]
        expected = (
            fact.value,
            fact.unit,
            fact.scale,
            fact.currency,
            fact.entity_id,
            fact.scope,
            fact.period,
        )
    else:
        name, separator, rule_code = (claim.formula_id or "").partition(":")
        if (
            separator != ":"
            or name not in ("p2-equation-residual", "p2-equation-tolerance")
            or claim.formula_version != "1"
        ):
            raise ValueError("公式未登记或版本不可用")
        result = compute_equation(snapshot, policy, rule_code=rule_code, period=claim.period)
        if dict(result.input_roles) != {i.role: i.fact_id for i in claim.inputs}:
            raise ValueError("派生声明输入链不完整或角色错配")
        value = result.residual if name == "p2-equation-residual" else result.tolerance
        if value is None:
            raise ValueError("未评估结果不能产生数字声明")
        expected = (
            value,
            "currency",
            1,
            snapshot.analysis.currency,
            snapshot.analysis.entity_id,
            snapshot.analysis.scope,
            claim.period,
        )
    actual = (
        claim.value,
        claim.unit,
        claim.scale,
        claim.currency,
        claim.entity_id,
        claim.scope,
        claim.period,
    )
    if actual != expected:
        raise ValueError("数字声明的值、口径或单位与来源/重算结果不同")


def verify_report_grounding(
    report: AnalysisReport,
    snapshot: FactsSnapshot,
    policy: EquationPolicy,
) -> None:
    if report.snapshot_sha256 != snapshot.sha256 or report.policy_sha256 != policy.sha256:
        raise ValueError("报告的输入或政策身份不一致")
    facts = {f.fact_id: f for f in snapshot.facts}
    citations = {c.citation_id: c for c in report.citations}
    for citation in report.citations:
        if not isinstance(citation.source, CellSource) or not citation.claim_ids:
            raise ValueError("首链不能夹带未绑定的原文数值或文本引用")
    for claim in report.claims:
        verify_numeric_claim(claim, snapshot, policy)
        inputs = claim_fact_ids(claim, snapshot)
        covered = set()
        for citation in report.citations:
            if claim.claim_id not in citation.claim_ids:
                continue
            if not isinstance(citation.source, CellSource):
                raise ValueError("数值规则不能用文本片段代替源格")
            matched = {identity for identity in inputs if facts[identity].source == citation.source}
            if not matched:
                raise ValueError("数字引用并非其输入源格或内容被改动")
            covered |= matched
        if covered != inputs:
            raise ValueError("数字声明缺少全部输入的源格引用")
    for finding in report.findings:
        if finding.verified and not finding.citation_ids:
            raise ValueError("正式发现必须有合格引用")
        if not set(finding.citation_ids) <= citations.keys():
            raise ValueError("发现存在未登记引用")
