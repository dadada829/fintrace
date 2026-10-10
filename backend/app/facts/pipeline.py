"""P2 生产编排：规则/补充抽取、独立校验、统一写入和计算报告。"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from sqlalchemy.ext.asyncio import AsyncSession

from app.facts.calculations import (
    CalculationResult,
    ConsistencyFinding,
    calculate_metric,
    check_balance_sheet,
)
from app.facts.committer import CommitReport, commit_facts, record_extraction_gaps, seed_metric_dict
from app.facts.extractor import extract_facts, resolve_scopes
from app.facts.llm_extractor import extract_table_llm
from app.facts.metric_dict import all_metrics
from app.facts.models import ExtractionGap
from app.facts.query import query_facts
from app.facts.validation import OfficialObservation, ValidationResult, validate_candidate
from app.facts.xbrl import store_xbrl_observations
from app.ingest.models import ParseResult
from app.llm.client import LLMClient


@dataclass
class FactsPipelineReport:
    commit: CommitReport
    extraction_gaps_written: int
    validations: list[ValidationResult] = field(default_factory=list)
    calculations: list[CalculationResult] = field(default_factory=list)
    consistency: list[ConsistencyFinding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


async def run_facts_pipeline(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    document_id: uuid.UUID,
    parsed: ParseResult,
    entity_key: str,
    observations: Sequence[OfficialObservation] = (),
    llm: LLMClient | None = None,
    accession: str | None = None,
) -> FactsPipelineReport:
    """L1/L2 应已落库；事务由调用方提供，任何失败都可整体 rollback。"""
    await seed_metric_dict(session)
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    warnings = []
    if llm is not None:
        scopes = resolve_scopes(parsed.tables, parsed.blocks)
        # 去重集合必须随 candidates 一起增长：只按"规则候选"初始化的话，同一张表
        # 的 LLM 通道对**同一个源格**给出两条建议时，第二条不会被 covered 拦住，
        # 两条同身份候选会一起进 commit——由 Committer 的事后去重收拾（记为
        # duplicates），而本可以在这里就不产生。
        covered = {(c.source_table_ordinal, c.source_cell) for c in candidates}
        unresolved = {gap.table_ordinal for gap in gaps if gap.label}
        for table in parsed.tables:
            if table.ordinal not in unresolved:
                continue
            extra, missing = await extract_table_llm(
                table, scope=scopes.get(table.ordinal), client=llm
            )
            for candidate in extra:
                key = (candidate.source_table_ordinal, candidate.source_cell)
                if key in covered:
                    continue
                covered.add(key)
                candidates.append(candidate)
            gaps.extend(missing)
    else:
        warnings.append("LLM 补充通道未启用")
    if observations:
        if any(obs.entity_key != entity_key for obs in observations):
            raise ValueError("独立来源主体与流水线主体不一致")
        await store_xbrl_observations(session, entity_id=entity_id, observations=observations)
    else:
        warnings.append("未提供独立来源，交叉校验结果为 no_data")
    comparisons = [
        validate_candidate(c, observations, entity_key=entity_key, accession=accession)
        for c in candidates
    ]
    candidates = [
        replace(c, xbrl_agreement=r.agreement) for c, r in zip(candidates, comparisons, strict=True)
    ]
    mismatched = [
        candidate
        for candidate, comparison in zip(candidates, comparisons, strict=True)
        if comparison.agreement.value == "mismatch"
    ]
    for candidate in mismatched:
        gaps.append(
            ExtractionGap(
                candidate.label,
                "独立来源数值不一致：需核对口径或重述",
                candidate.source_table_ordinal,
                candidate.source_cell[0] if candidate.source_cell else None,
            )
        )
    if mismatched:
        # 显式记账，不让"冲突"只以 fact_gaps 里的散条形式存在。
        #
        # 边界（有意为之，不要当成漏修）：独立来源冲突的候选**仍然落库**，因为
        # 落库策略属于 P2 验收冻结的行为，改它会动到已封存的官方来源比对数字。
        # 读侧已经有防线：`facts/validation.py` 对缺口径/币种返回 no_data，
        # `facts/calculations.py` 的 `_invalid_input` 排除 mismatch 输入，
        # P3 的 `evaluate` 把 mismatch 事实判成 `conflicting` 且不给 answer_slot。
        # 所以这条 warning 的用途是让运维看得见"这次跑有多少条与官方不一致"，
        # 而不是改变任何写入或读出行为。
        warnings.append(
            f"{len(mismatched)} 条候选与独立来源数值不一致：已留 fact_gaps 并照常落库，"
            "读侧按 validation/calculations/evaluate 的既有防线处理"
        )
    commit = await commit_facts(
        session, entity_id=entity_id, document_id=document_id, candidates=candidates
    )
    written_gaps = await record_extraction_gaps(
        session, entity_id=entity_id, document_id=document_id, gaps=gaps
    )
    await session.flush()
    facts = await query_facts(session, entity_id=entity_id)
    groups = {(fact.scope, fact.currency, fact.period_end, fact.period_start) for fact in facts}
    calculations = []
    consistency = []
    for scope, currency, end, start in sorted(groups, key=str):
        current = [
            f
            for f in facts
            if (f.scope, f.currency, f.period_end) == (scope, currency, end)
            and (f.period_start == start or f.period_type == "point_in_time")
        ]
        if start is None:
            consistency.append(
                check_balance_sheet([f for f in current if f.period_type == "point_in_time"])
            )
        opening = [
            f
            for f in facts
            if (f.scope, f.currency) == (scope, currency)
            and f.period_end < end
            and f.period_type == "point_in_time"
        ]
        for metric in all_metrics():
            if metric.is_computed:
                calculations.append(calculate_metric(metric.code, [*current, *opening]))
    return FactsPipelineReport(
        commit, written_gaps, comparisons, calculations, consistency, warnings
    )
