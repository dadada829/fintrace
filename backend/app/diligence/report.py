"""首链报告：真实勾稽与数值来源同源生成，其余章节明确未评估。"""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field

from app.diligence.contracts import (
    AnalysisReport,
    AnalysisScope,
    CellSource,
    Citation,
    FormulaInput,
    FrozenContract,
    GapReason,
    Hypothesis,
    HypothesisStatus,
    InputGap,
    NumericClaim,
    ReportSection,
    RuleOutcome,
    Sha256,
    SnapshotArtifact,
    SnapshotFact,
    decimal_text,
)
from app.diligence.protocol import ComputationGuard, ResourcePolicy
from app.grounding.claims import claim_fact_ids, verify_report_grounding
from app.rules.equations import EQUATIONS, EquationPolicy, EquationResult, compute_equation


class OfflineAnalysis(FrozenContract):
    schema_version: Literal["p5-offline-analysis-v1"] = "p5-offline-analysis-v1"
    snapshot_sha256: Sha256
    analysis_scope: AnalysisScope
    policy: EquationPolicy
    equations: tuple[EquationResult, ...]
    report: AnalysisReport


class RenderPolicy(FrozenContract):
    version: Literal["p5-markdown-v1"] = "p5-markdown-v1"
    decimal_places: int | None = Field(default=None, ge=0, le=10, strict=True)


class NumericOccurrence(FrozenContract):
    claim_id: UUID
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)


class RenderedReport(FrozenContract):
    markdown: str
    policy: RenderPolicy
    occurrences: tuple[NumericOccurrence, ...]
    unique_claims: int = Field(ge=0, strict=True)
    financial_occurrences: int = Field(ge=0, strict=True)
    unbound_occurrences: Literal[0] = 0


def _identity(*values: object) -> UUID:
    return uuid5(NAMESPACE_URL, ":".join(str(v) for v in ("fintrace:p5:v1", *values)))


def _direct_claim(fact: SnapshotFact, snapshot_sha: str) -> NumericClaim:
    return NumericClaim(
        claim_id=_identity(snapshot_sha, "fact", fact.fact_id),
        snapshot_sha256=snapshot_sha,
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


def analyze_snapshot(
    artifact: SnapshotArtifact,
    policy: EquationPolicy,
    resources: ResourcePolicy,
    *,
    cancelled: Callable[[], bool] = lambda: False,
) -> OfflineAnalysis:
    """唯一首链入口；只消费冻结输入，不访问数据库和模型。"""
    snapshot = artifact.snapshot
    resources.check("documents", len(snapshot.analysis.documents))
    resources.check("facts", len(snapshot.facts) + len(snapshot.gaps))
    resources.check("original_bytes", sum(d.original_bytes for d in snapshot.analysis.documents))
    resources.check("text_bytes", sum(len(f.source.raw_text.encode()) for f in snapshot.facts))
    resources.check("snapshot_bytes", len(artifact.model_dump_json().encode()))
    guard = ComputationGuard(resources, cancelled)
    guard.checkpoint()
    facts = {f.fact_id: f for f in snapshot.facts}
    claims: dict[UUID, NumericClaim] = {}
    equations = []
    hypotheses = []
    for period in sorted(snapshot.analysis.periods, key=lambda p: (p.end, p.sha256)):
        if period.kind != "point_in_time":
            continue
        for definition in EQUATIONS:
            guard.checkpoint()
            result = compute_equation(snapshot, policy, rule_code=definition.code, period=period)
            derived = []
            for _role, fact_id in result.input_roles:
                claim = _direct_claim(facts[fact_id], snapshot.sha256)
                claims[claim.claim_id] = claim
            if result.residual is not None and result.tolerance is not None:
                for kind, value in (("residual", result.residual), ("tolerance", result.tolerance)):
                    claim = NumericClaim(
                        claim_id=_identity(
                            snapshot.sha256, policy.sha256, definition.code, period.sha256, kind
                        ),
                        snapshot_sha256=snapshot.sha256,
                        value=value,
                        unit="currency",
                        scale=1,
                        currency=snapshot.analysis.currency,
                        entity_id=snapshot.analysis.entity_id,
                        scope=snapshot.analysis.scope,
                        period=period,
                        source_kind="calculation",
                        source_id=None,
                        formula_id=f"p2-equation-{kind}:{definition.code}",
                        formula_version="1",
                        inputs=tuple(
                            FormulaInput(role=role, fact_id=identity)
                            for role, identity in result.input_roles
                        ),
                    )
                    claims[claim.claim_id] = claim
                    derived.append(claim.claim_id)
            equations.append(
                EquationResult(
                    period=period,
                    evaluation=result.evaluation,
                    input_roles=result.input_roles,
                    residual_claim_id=derived[0] if derived else None,
                    tolerance_claim_id=derived[1] if derived else None,
                )
            )
            if result.evaluation.outcome == RuleOutcome.TRIGGERED:
                hypotheses.append(
                    Hypothesis(
                        hypothesis_id=_identity(
                            snapshot.sha256,
                            policy.sha256,
                            definition.code,
                            period.sha256,
                            "observation",
                        ),
                        revision=1,
                        predecessor_sha256=None,
                        kind="observation",
                        statement=f"{definition.code} 同口径勾稽超出容差，成因待核实",
                        status=HypothesisStatus.OPEN,
                        evidence=(),
                        reason="规则仅形成异常观察，尚无针对成因的合格支持或反证",
                    )
                )
    resources.check("hypotheses", len(hypotheses))
    citations = []
    for fact_id in sorted(
        {i for claim in claims.values() for i in claim_fact_ids(claim, snapshot)}, key=str
    ):
        citations.append(
            Citation(
                citation_id=_identity(snapshot.sha256, "citation", fact_id),
                source=facts[fact_id].source,
                claim_ids=tuple(
                    sorted(
                        (
                            c.claim_id
                            for c in claims.values()
                            if fact_id in claim_fact_ids(c, snapshot)
                        ),
                        key=str,
                    )
                ),
                supports="核对输入值及派生计算输入；不单独证明异常成因",
            )
        )
    has_unassessed = not equations or any(
        e.evaluation.outcome == RuleOutcome.UNASSESSED for e in equations
    )
    sections = tuple(
        ReportSection(
            name=name,
            status=status,
            gap=InputGap(reason=gap, detail=f"{name}：首链仍缺完整实现、输入或资格")
            if gap
            else None,
        )
        for name, status, gap in (
            ("分析范围与版本", "completed", None),
            (
                "输入质量",
                "unassessed" if snapshot.gaps else "completed",
                GapReason.MISSING_INPUT if snapshot.gaps else None,
            ),
            (
                "勾稽",
                "unassessed" if has_unassessed else "completed",
                GapReason.MISSING_INPUT if has_unassessed else None,
            ),
            ("异动", "unassessed", GapReason.POLICY_UNCONFIGURED),
            ("同业", "unassessed", GapReason.MISSING_INPUT),
            ("治理披露", "unassessed", GapReason.SOURCE_UNAVAILABLE),
            ("重大及一般发现", "unassessed", GapReason.POLICY_UNCONFIGURED),
            ("待核实及被排除假设", "unassessed", GapReason.POLICY_UNCONFIGURED),
            ("未评估与外部失败", "completed", None),
            ("方法与限制", "completed", None),
            ("数字与引用清单", "completed", None),
        )
    )
    report = AnalysisReport(
        snapshot_sha256=snapshot.sha256,
        policy_sha256=policy.sha256,
        status="degraded",
        sections=sections,
        evaluations=tuple(e.evaluation for e in equations),
        claims=tuple(sorted(claims.values(), key=lambda c: str(c.claim_id))),
        hypotheses=tuple(hypotheses),
        findings=(),
        citations=tuple(citations),
    )
    verify_report_grounding(report, snapshot, policy)
    analysis = OfflineAnalysis(
        snapshot_sha256=snapshot.sha256,
        analysis_scope=snapshot.analysis,
        policy=policy,
        equations=tuple(equations),
        report=report,
    )
    resources.check("report_bytes", len(analysis.model_dump_json().encode()))
    guard.checkpoint()
    return analysis


def verify_offline_analysis(analysis: OfflineAnalysis, artifact: SnapshotArtifact) -> None:
    """从外部或持久层回读时，既核验数值，也复核判断与完整规则/期间集合。"""
    snapshot = artifact.snapshot
    if analysis.snapshot_sha256 != artifact.snapshot_sha256:
        raise ValueError("分析产物快照身份不一致")
    if analysis.analysis_scope != snapshot.analysis:
        raise ValueError("分析产物范围与冻结输入不一致")
    verify_report_grounding(analysis.report, snapshot, analysis.policy)
    expected = {
        (r.code, p)
        for r in EQUATIONS
        for p in snapshot.analysis.periods
        if p.kind == "point_in_time"
    }
    actual = {(e.evaluation.rule_code, e.period) for e in analysis.equations}
    if expected != actual or len(actual) != len(analysis.equations):
        raise ValueError("分析产物规则/期间遗漏或重复")
    if tuple(e.evaluation for e in analysis.equations) != analysis.report.evaluations:
        raise ValueError("报告与规则判断不一致")
    claims = {c.claim_id: c for c in analysis.report.claims}
    for equation in analysis.equations:
        computed = compute_equation(
            snapshot,
            analysis.policy,
            rule_code=equation.evaluation.rule_code,
            period=equation.period,
        )
        if (
            computed.evaluation != equation.evaluation
            or computed.input_roles != equation.input_roles
        ):
            raise ValueError("规则判断或输入角色与 P2 重算不符")
        for identity, kind, value in (
            (equation.residual_claim_id, "residual", computed.residual),
            (equation.tolerance_claim_id, "tolerance", computed.tolerance),
        ):
            if value is None:
                if identity is not None:
                    raise ValueError("未评估规则不能产生派生数值")
            else:
                claim = claims.get(identity) if identity is not None else None
                if (
                    claim is None
                    or claim.value != value
                    or claim.formula_id != f"p2-equation-{kind}:{computed.rule_code}"
                    or claim.period != equation.period
                ):
                    raise ValueError("规则派生声明身份或数值不符")


def display_value(claim: NumericClaim, policy: RenderPolicy) -> str:
    if policy.decimal_places is None:
        return decimal_text(claim.value)
    with localcontext() as context:
        context.prec = (
            max(len(claim.value.as_tuple().digits), claim.value.adjusted() + 1)
            + policy.decimal_places
            + 2
        )
        value = claim.value.quantize(
            Decimal(1).scaleb(-policy.decimal_places), rounding=ROUND_HALF_EVEN
        )
    return format(value, f".{policy.decimal_places}f")


def render_markdown(analysis: OfflineAnalysis, policy: RenderPolicy) -> RenderedReport:
    claims = {c.claim_id: c for c in analysis.report.claims}
    direct = {c.source_id: c for c in analysis.report.claims if c.source_kind == "fact"}

    def number(identity: UUID) -> str:
        return f"[{display_value(claims[identity], policy)}](#claim-{identity})"

    lines = [
        "# 离线勾稽报告",
        "",
        "状态：degraded。仅执行 R01～R03；其他规则、同业及归因尚未评估。",
        "",
        f"输入快照：`{analysis.snapshot_sha256}`",
        f"计算政策：`{analysis.policy.sha256}`",
        f"主体：`{analysis.analysis_scope.entity_id}`；"
        f"口径：{analysis.analysis_scope.scope.value}；币种：{analysis.analysis_scope.currency}",
        "",
        "## 勾稽",
        "",
        "原值保留披露单位；残差和容差按币种基数表示。显示舍入不参与计算或判定。",
        "",
        "| 规则与期间 | 输入角色及原值 | 残差 | 容差 | 结果 |",
        "|---|---|---|---|---|",
    ]
    for doc in analysis.analysis_scope.documents:
        lines.insert(-5, f"冻结文档：`{doc.doc_id}`；文件 SHA-256：`{doc.file_sha256}`")
    for equation in analysis.equations:
        inputs = "；".join(
            f"{role}={number(direct[identity].claim_id)} {direct[identity].unit}"
            for role, identity in equation.input_roles
        )
        residual = number(equation.residual_claim_id) if equation.residual_claim_id else "未评估"
        tolerance = number(equation.tolerance_claim_id) if equation.tolerance_claim_id else "未评估"
        result = equation.evaluation.outcome.value
        reason = f"（{equation.evaluation.reason.value}）" if equation.evaluation.reason else ""
        lines.append(
            f"| {equation.evaluation.rule_code} / `{equation.period.end}` | "
            f"{inputs or '缺输入'} | {residual} | {tolerance} | {result}{reason} |"
        )
    lines.extend(["", "## 章节覆盖", ""])
    for section in analysis.report.sections:
        reason = f"：{section.gap.reason.value}" if section.gap else ""
        lines.append(f"- {section.name}：{section.status}{reason}")
    lines.extend(
        [
            "",
            "## 数字与引用",
            "",
            "每个派生值保留全部输入；引用用于核对数值，不独立证明舞弊或原因。",
            "",
        ]
    )
    for claim in analysis.report.claims:
        cited = [c for c in analysis.report.citations if claim.claim_id in c.claim_ids]
        sources = [c.source for c in cited if isinstance(c.source, CellSource)]
        if len(sources) != len(cited):
            raise ValueError("首链数值报告只允许已核验源格引用")
        locations = "；".join(
            f"文档 `{source.doc_id}`，表/行/列 "
            f"`{source.table_ordinal}/{source.row}/{source.col}`，源格 `{source.cell_id}`"
            for source in sources
        )
        lines.append(f'<a id="claim-{claim.claim_id}"></a>')
        lines.append(f"- 声明 `{claim.claim_id}`：{locations}")
    lines.extend(
        [
            "",
            "## 方法与限制",
            "",
            "异常观察须另行取证；未查到证据不能记为反证。未调用模型，未取得独立复核的规则正负标签。",
            "",
        ]
    )
    markdown = "\n".join(lines)
    return audit_markdown(markdown, analysis, policy)


_NUMERIC_LINK = re.compile(r"\[(-?\d+(?:\.\d+)?)\]\(#claim-([0-9a-f-]{36})\)")


def audit_markdown(
    markdown: str, analysis: OfflineAnalysis, policy: RenderPolicy
) -> RenderedReport:
    """先枚举产物实际出现的财务值，再核验 ID；额外未绑定数值也拒绝。"""
    claims = {c.claim_id: c for c in analysis.report.claims}
    occurrences = []
    for match in _NUMERIC_LINK.finditer(markdown):
        identity = UUID(match[2])
        if identity not in claims or match[1] != display_value(claims[identity], policy):
            raise ValueError("渲染值与数字声明/显示政策不符")
        occurrences.append(
            NumericOccurrence(claim_id=identity, start=match.start(1), end=match.end(1))
        )
    remainder = _NUMERIC_LINK.sub("", markdown)
    # 只豁免有类型的定位元数据；不能把金额放进任意代码片段来绕过枚举。
    for code in re.findall(r"`([^`]*)`", remainder):
        if not re.fullmatch(
            r"[0-9a-f]{64}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
            r"|\d{4}-\d{2}-\d{2}|\d+/\d+/\d+",
            code,
        ):
            raise ValueError("代码片段包含未分类数值或元数据")
    remainder = re.sub(r"`[^`]*`|<a id=\"claim-[0-9a-f-]+\"></a>", "", remainder)
    remainder = re.sub(r"R(?:0[1-9]|1[0-2])|SHA-256", "", remainder)
    if re.search(r"\d", remainder):
        raise ValueError("报告出现未绑定财务数值或未分类数字")
    if {o.claim_id for o in occurrences} != set(claims):
        raise ValueError("报告漏渲染数字声明")
    return RenderedReport(
        markdown=markdown,
        policy=policy,
        occurrences=tuple(occurrences),
        unique_claims=len(claims),
        financial_occurrences=len(occurrences),
    )
