"""先按冻结信息筛选 peer，再计算统计；不根据结果挑选同业。"""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from app.diligence.contracts import (
    AnalysisPeriod,
    FinancialDecimal,
    FormulaInput,
    FrozenContract,
    Name,
    SnapshotArtifact,
)
from app.diligence.inputs import DiligenceInputs, ReportingProfile


class PeerExclusion(FrozenContract):
    entity_id: UUID
    snapshot_sha256: str
    reason: Name


class PeerValue(FrozenContract):
    entity_id: UUID
    economic_group: Name
    snapshot_sha256: str
    value: FinancialDecimal
    inputs: tuple[FormulaInput, ...]


class PeerComparison(FrozenContract):
    period: AnalysisPeriod
    values: tuple[PeerValue, ...]
    exclusions: tuple[PeerExclusion, ...]
    q1: FinancialDecimal | None
    q3: FinancialDecimal | None
    reason: Name | None


def quartile(values: list[Decimal], numerator: int) -> Decimal:
    """冻结为 linear(n-1)，不用 float/numpy 的版本隐含缺省。"""
    if not values or numerator not in (1, 3):
        raise ValueError("分位数需要非空值和第一/第三四分位")
    ordered = sorted(values)
    index, remainder = divmod((len(ordered) - 1) * numerator, 4)
    if not remainder:
        return ordered[index]
    return ordered[index] + (ordered[index + 1] - ordered[index]) * Decimal(remainder) / 4


def compare_peers(inputs: DiligenceInputs, period: AnalysisPeriod) -> PeerComparison:
    policy, target = inputs.policy, inputs.target.snapshot.analysis
    profile = inputs.target_profile

    def qualified(profile: ReportingProfile | None, snapshot: SnapshotArtifact) -> bool:
        return bool(
            profile is not None
            and profile.size_band
            and profile.receipt
            and profile.receipt.proposition_sha256 == profile.proposition_sha256
            and profile.receipt.source_sha256
            in {d.file_sha256 for d in snapshot.snapshot.analysis.documents}
            and inputs.admits(profile.receipt)
            and (
                inputs.schema_version != "p5-diligence-inputs-v3"
                or (
                    profile.evidence_bundle is not None
                    and profile.evidence_bundle.sha256 in policy.qualification_hashes
                    and not profile.evidence_bundle.gaps(
                        profile.available_on, policy.information_cutoff
                    )
                    and profile.economic_group.strip().casefold() not in {"unknown", "未知"}
                )
            )
        )

    excluded = []
    retained = []
    seen_groups: set[str] = set()
    seen_entities: set[UUID] = set()
    candidates = sorted(
        inputs.peers,
        key=lambda p: (str(p.snapshot.snapshot.analysis.entity_id), p.snapshot.snapshot_sha256),
    )
    for peer in candidates:
        analysis, peer_profile = peer.snapshot.snapshot.analysis, peer.profile
        reason = None
        if profile is None:
            reason = "missing_target_profile"
        elif not qualified(profile, inputs.target):
            reason = "unqualified_target_profile"
        elif peer_profile is None or not qualified(peer_profile, peer.snapshot):
            reason = "unqualified_peer_profile"
        elif (
            analysis.entity_id == target.entity_id
            or peer_profile.economic_group == profile.economic_group
        ):
            reason = "target_or_same_economic_group"
        elif peer_profile.economic_group in seen_groups:
            reason = "duplicate_economic_group"
        elif analysis.entity_id in seen_entities:
            reason = "duplicate_entity"
        elif peer_profile.available_on > policy.information_cutoff:
            reason = "not_available_at_cutoff"
        elif (
            peer_profile.industry,
            peer_profile.industry_version,
            peer_profile.accounting_standard,
            peer_profile.business_model,
            peer_profile.size_band,
        ) != (
            profile.industry,
            profile.industry_version,
            profile.accounting_standard,
            profile.business_model,
            profile.size_band,
        ):
            reason = "profile_incomparable"
        elif (analysis.scope, analysis.currency) != (
            target.scope,
            target.currency,
        ) or period not in analysis.periods:
            reason = "scope_currency_or_period_incomparable"
        if reason:
            excluded.append(
                PeerExclusion(
                    entity_id=analysis.entity_id,
                    snapshot_sha256=peer.snapshot.snapshot_sha256,
                    reason=reason,
                )
            )
        else:
            if peer_profile is None:
                raise ValueError("合格候选缺少画像")
            # 候选的去重在看毛利率前完成；数据缺失不会启用同集团的备选报告。
            seen_groups.add(peer_profile.economic_group)
            seen_entities.add(analysis.entity_id)
            retained.append(peer)
    values = []
    for peer in retained:
        if peer.profile is None:
            raise ValueError("已保留候选缺少画像")
        facts = [
            f
            for f in peer.snapshot.snapshot.facts
            if f.period == period and f.metric_code in (policy.revenue_metric, "gross_profit")
        ]
        revenue = [f for f in facts if f.metric_code == policy.revenue_metric]
        gross = [f for f in facts if f.metric_code == "gross_profit"]
        reason = None
        if len(revenue) != 1 or len(gross) != 1:
            reason = "missing_or_ambiguous_metric"
        elif revenue[0].value <= 0:
            reason = "nonpositive_revenue"
        elif any(f.unit not in policy.equations.monetary_units for f in facts):
            reason = "unit_incomparable"
        if reason:
            excluded.append(
                PeerExclusion(
                    entity_id=peer.snapshot.snapshot.analysis.entity_id,
                    snapshot_sha256=peer.snapshot.snapshot_sha256,
                    reason=reason,
                )
            )
            continue
        # P2 gross_margin 公式使用 total_revenue；角色在此显式适配，不改写源事实。
        value = gross[0].value * gross[0].scale / (revenue[0].value * revenue[0].scale)
        values.append(
            PeerValue(
                entity_id=peer.snapshot.snapshot.analysis.entity_id,
                economic_group=peer.profile.economic_group,
                snapshot_sha256=peer.snapshot.snapshot_sha256,
                value=value,
                inputs=(
                    FormulaInput(role="gross_profit", fact_id=gross[0].fact_id),
                    FormulaInput(role="revenue", fact_id=revenue[0].fact_id),
                ),
            )
        )
    reason = None
    if policy.peer_minimum is None or policy.peer_iqr_multiplier is None:
        reason = "policy_unconfigured"
    elif len(values) < policy.peer_minimum:
        reason = "insufficient_peers"
    q1 = quartile([v.value for v in values], 1) if not reason else None
    q3 = quartile([v.value for v in values], 3) if not reason else None
    return PeerComparison(
        period=period, values=tuple(values), exclusions=tuple(excluded), q1=q1, q3=q3, reason=reason
    )
