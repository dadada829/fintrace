"""P3 结构化探针与路由决策（v1.3 方案 §四～§五）。

三层结构，边界刻意分开：

- **`decide_route`（纯函数）**：按 §五 行为矩阵，把"已按文档范围过滤的
  facts + 计算结果"翻译成路由去向。不碰数据库，单测直接喂数据；
- **`run_structured`（执行层）**：解析要装载哪些 facts（指标公式输入、
  同比基期）、调 `facts_scope` 范围查询、跑 Decimal 计算，再交给纯函数；
- **`compute_growth`（跨期算子，F-02）**：同比/环比的 Decimal 计算，
  两期顺序、期间长度可比性、scope/币种/单位一致性、零分母行为全部
  显式判定，不输出数值时给原因码。

数值载体不变量（§五）在这里落成 `NumericSlot`：确定性路径上的每个数值
都带 carrier 与对应来源证明（fact_id / 公式+输入 / 单元格定位符）。
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.ingest import Document
from app.errors import RetrievalBudgetExhaustedError
from app.facts.calculations import CalculationResult, calculate_metric
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES, OPENING_BALANCE_CODES, by_code
from app.facts.query import resolve_entity_id
from app.rag.facts_scope import ScopedFactView, query_facts_scoped
from app.rag.models import (
    ANNUAL_YOY_FORMULA,
    ComparisonKind,
    Intent,
    NumericCarrier,
    NumericSlot,
    ParsedQuery,
    PeriodWindow,
    ProbeReason,
    ResolutionSource,
    RouteChannel,
    StructuredOutcome,
)
from app.rag.numeric_requests import numeric_request_gap
from app.rag.query_analysis import (
    formula_input_codes,
    sequential_base_dates,
    yoy_base_dates,
)

# roe/roa 的公式输入是**平均余额**，需要实体余额。与
# `facts/calculations.py::calculate_metric` 内部的 `average_codes` 是同一
# 对映射；`test_rag_structured.py` 有 golden 测试钉死两处不漂移
# （改了那边必须同步这里，测试会挂）。
_AVERAGE_BASES = {"average_equity": "total_equity", "average_assets": "total_assets"}


@dataclass(frozen=True)
class GrowthResult:
    """跨期算子结果（F-02）。delta 与 rate 分别可用；rate 在零分母时 None。

    `delta` 是绝对量纲差额（unit/scale 还原后）；`delta_in_unit` 是**原
    单位口径**差额（与输入 `value` 同标度）。两者给全：数值槽按单位口径
    交付（F-06），绝对量纲供核对——槽再乘一次 scale 会把百万元口径放大
    一百万倍。
    """

    kind: ComparisonKind
    delta: Decimal | None
    rate: Decimal | None
    formula: str
    input_fact_ids: tuple[uuid.UUID, ...]
    reason: str | None = None
    delta_in_unit: Decimal | None = None


def _invalid_input_reason(fact: ScopedFactView) -> ProbeReason | None:
    """单条输入的 P2 有效性子判（F-04：与 `calculations._invalid_input` 同源）。

    计算不允许"期间不精确 / 无来源格 / 权威校验不符"的输入——跨期算子
    与公式题适用同一组硬约束。
    """
    if fact.scale <= 0 or fact.currency is None:
        return ProbeReason.MISSING_INPUTS
    if fact.period_precision != "exact":
        return ProbeReason.PERIOD_INCOMPARABLE
    if fact.fact.source.cell_id is None:
        return ProbeReason.MISSING_INPUTS
    if fact.fact.xbrl_agreement == "mismatch":
        return ProbeReason.AUTHORITY_MISMATCH
    if fact.fact.period_type == "point_in_time" and fact.period_start is not None:
        return ProbeReason.MISSING_INPUTS
    if fact.period_start is not None and fact.period_start > fact.period_end:
        return ProbeReason.PERIOD_INCOMPARABLE
    return None


def _comparable(
    current: ScopedFactView,
    prior: ScopedFactView,
    kind: ComparisonKind,
    *,
    annual_metric: str | None = None,
) -> ProbeReason | None:
    """两期可比性 + 输入有效性（F-02/F-04/F-05）。返回 None = 可比。

    口径四项逐一比对：主体、scope、币种、unit/scale。期间规则按算子分
    （F-05）：

    - **同比**：起止月日相同（闰年容忍 ±1 天）——2024（366 天）对 2023
      （365 天）本身就差一天；
    - **环比**：基期必须是本期紧邻的前一个等粒度窗口（与
      `query_analysis.sequential_base_dates` 同一把尺子）。相邻季度月日
      本来不同（03-31 vs 06-30），"两期月日相同"会把正确环比误判不可比。

    输入有效性复用 P2 `facts/calculations._invalid_input` 的硬约束（F-04）：
    scale>0、币种在、期间精确、有来源格、权威校验非 mismatch。
    """
    if current.fact.entity_id != prior.fact.entity_id:
        return ProbeReason.IDENTITY_MISMATCH
    if annual_metric is not None:
        if (
            (current.metric_code, prior.metric_code) != ANNUAL_COMPARISON_CODES.get(annual_metric)
            or (current.doc_id, current.file_hash, current.source_version)
            != (prior.doc_id, prior.file_hash, prior.source_version)
            or current.fact.source.table_ordinal != prior.fact.source.table_ordinal
            or current.fact.source.row != prior.fact.source.row
            or current.fact.source.col == prior.fact.source.col
            or current.scope != "consolidated"
            or current.currency != "CNY"
        ):
            return ProbeReason.IDENTITY_MISMATCH
    elif current.fact.metric_code != prior.fact.metric_code:
        return ProbeReason.IDENTITY_MISMATCH
    if current.fact.period_type != prior.fact.period_type:
        return ProbeReason.PERIOD_INCOMPARABLE
    if current.fact.scope != prior.fact.scope:
        return ProbeReason.IDENTITY_MISMATCH
    if current.fact.currency is None or prior.fact.currency is None:
        return ProbeReason.MISSING_INPUTS
    if current.fact.currency != prior.fact.currency:
        return ProbeReason.IDENTITY_MISMATCH
    if (current.fact.unit, current.fact.scale) != (prior.fact.unit, prior.fact.scale):
        return ProbeReason.IDENTITY_MISMATCH
    for fact in (current, prior):
        reason = _invalid_input_reason(fact)
        if reason is not None:
            return reason
    point_in_time = current.fact.period_type == "point_in_time"
    if point_in_time:
        if current.period_start is not None or prior.period_start is not None:
            return ProbeReason.MISSING_INPUTS
    else:
        for start_one, start_other in (
            (current.period_start, prior.period_start),
            (current.period_end, prior.period_end),
        ):
            if start_one is None or start_other is None:
                return ProbeReason.MISSING_INPUTS
    if kind is ComparisonKind.ABSOLUTE_DELTA:
        if prior.period_end >= current.period_end:
            return ProbeReason.PERIOD_INCOMPARABLE
        if point_in_time:
            return None
        if current.period_start is None or prior.period_start is None:
            return ProbeReason.MISSING_INPUTS
        # 明确两期的差额不推断同比日期；发生额须等长（闰年容许一天）。
        if (
            abs(
                (current.period_end - current.period_start).days
                - (prior.period_end - prior.period_start).days
            )
            > 1
        ):
            return ProbeReason.PERIOD_INCOMPARABLE
        return None
    if kind is ComparisonKind.SEQUENTIAL:
        expected = sequential_base_dates(
            period_type=current.fact.period_type,
            period_start=current.period_start,
            period_end=current.period_end,
        )
        if expected is None:
            return ProbeReason.MISSING_INPUTS
        if (prior.period_start, prior.period_end) != expected:
            return ProbeReason.PERIOD_INCOMPARABLE
        return None
    # Match the same calendar or fiscal-week window selected by the loader.
    expected = yoy_base_dates(
        period_type=current.fact.period_type,
        period_start=current.period_start,
        period_end=current.period_end,
    )
    if (prior.period_start, prior.period_end) != expected:
        return ProbeReason.PERIOD_INCOMPARABLE
    return None


def compute_growth(
    current: ScopedFactView,
    prior: ScopedFactView,
    kind: ComparisonKind,
    *,
    output: str = "rate",
    annual_metric: str | None = None,
) -> GrowthResult:
    """同比/环比的 Decimal 计算（F-02：两期顺序由装载层写死）。

    - `current` 为本期、`prior` 为基期，**顺序在调用方装载时确定**，
      本函数不做"哪个更大哪个是基期"的猜测；
    - 零分母 / 不可比 / 输入无效 → 不输出数值（delta/rate 为 None）并给
      reason；
    - `output` 只影响后续 `NumericSlot` 取哪个值，两个值都如实返回。
    """
    if kind not in (ComparisonKind.YOY, ComparisonKind.SEQUENTIAL, ComparisonKind.ABSOLUTE_DELTA):
        return GrowthResult(kind, None, None, "", (), f"不支持的算子 {kind.value}")
    reason = _comparable(current, prior, kind, annual_metric=annual_metric)
    if reason is not None:
        return GrowthResult(
            kind, None, None, "delta/rate", (current.fact_id, prior.fact_id), reason.value
        )
    base = prior.scaled_value
    if annual_metric is not None and base <= 0:
        return GrowthResult(
            kind,
            None,
            None,
            "delta/rate",
            (current.fact_id, prior.fact_id),
            ProbeReason.NON_POSITIVE_BASE.value,
        )
    if base == 0 and output != "delta":
        return GrowthResult(
            kind,
            None,
            None,
            "delta/rate",
            (current.fact_id, prior.fact_id),
            ProbeReason.ZERO_DENOMINATOR.value,
        )
    delta = current.scaled_value - base
    return GrowthResult(
        kind,
        delta,
        delta / base if base != 0 else None,
        "delta/rate",
        (current.fact_id, prior.fact_id),
        None,
        delta_in_unit=current.value - prior.value,
    )


def annual_comparison_reason(
    current: ScopedFactView, prior: ScopedFactView, metric: str
) -> ProbeReason | None:
    """Verify the two annual columns of a single report without a growth-rate denominator test."""
    return _comparable(current, prior, ComparisonKind.YOY, annual_metric=metric)


def _reason_enum(text: str | None) -> ProbeReason:
    """把 reason 文本映射回枚举（映射不上按输入缺失处理）。"""
    if text:
        try:
            return ProbeReason(text)
        except ValueError:
            pass
    return ProbeReason.MISSING_INPUTS


def _fact_slot(fact: ScopedFactView) -> NumericSlot:
    """committed_fact 数值槽：carrier 与 fact_id/来源文档互证（§五）。"""
    return NumericSlot(
        value=fact.value,
        unit=fact.unit,
        scale=fact.scale,
        currency=fact.currency,
        carrier=NumericCarrier.COMMITTED_FACT,
        doc_id=fact.doc_id,
        file_hash=fact.file_hash,
        fact_id=fact.fact_id,
    )


def _calc_slot(result: CalculationResult) -> NumericSlot:
    """deterministic_calc 数值槽：公式与全部输入 fact_id 互证。

    派生比率是 ratio，不带来源单位——它不是从单格读出的值，不伪装单位。
    """
    if result.value is None:  # 调用方已判 None 分支，这里防御性拒绝构造假槽
        raise ValueError("计算结果为空，不能构造数值槽")
    return NumericSlot(
        value=result.value,
        unit="ratio",
        scale=1,
        currency=None,
        carrier=NumericCarrier.DETERMINISTIC_CALC,
        calc_formula=result.formula,
        input_fact_ids=result.input_fact_ids,
    )


def _growth_slot(
    growth: GrowthResult, current: ScopedFactView, *, output: str, annual_yoy: bool = False
) -> NumericSlot:
    """比较题数值槽：delta 带输入口径（unit/scale/currency），rate 是 ratio。

    delta 用 `delta_in_unit`（**原单位口径**，与输入 value 同标度）配
    `scale=current.scale`——绝对差额再乘一次 scale 会把百万元口径放大
    一百万倍（F-06）。两期 unit/scale 相同由 `_comparable` 保证，原单位
    差额因此精确（不做除法）。
    """
    if output == "delta":
        if growth.delta_in_unit is None:
            raise ValueError("delta 为空，不能构造数值槽")
        return NumericSlot(
            value=growth.delta_in_unit,
            unit=current.unit,
            scale=current.scale,
            currency=current.currency,
            carrier=NumericCarrier.DETERMINISTIC_CALC,
            calc_formula="current - base",
            input_fact_ids=growth.input_fact_ids,
        )
    if growth.rate is None:
        raise ValueError("rate 为空，不能构造数值槽")
    return NumericSlot(
        value=growth.rate,
        unit="ratio",
        scale=1,
        currency=None,
        carrier=NumericCarrier.DETERMINISTIC_CALC,
        calc_formula=ANNUAL_YOY_FORMULA if annual_yoy else "current / base - 1",
        input_fact_ids=growth.input_fact_ids,
    )


def _candidate_label(fact: ScopedFactView) -> str:
    """歧义/冲突候选描述（进 outcome.candidates，供 P4 澄清 / P5 核查）。"""
    return (
        f"fact={fact.fact_id} metric={fact.metric_code} scope={fact.scope} "
        f"period_end={fact.period_end} value={fact.value} unit={fact.unit}/{fact.scale} "
        f"currency={fact.currency} doc={fact.file_hash[:12]}"
    )


def _unique_input(
    facts: Sequence[ScopedFactView],
) -> tuple[ScopedFactView | None, ProbeReason | None, tuple[str, ...]]:
    """一个期间窗口内的唯一合法事实（F-04：不把排序当唯一性裁决）。

    复用 §五 事实路径的同一把尺子：多身份 → AMBIGUOUS_IDENTITY，同身份
    多值 → CONFLICTING_VALUES，空 → FACT_ABSENT。读侧排序只决定候选
    展示序，`[0]` 不是"唯一"的证明——歧义/冲突候选必须完整进入
    outcome，供 P4 澄清 / P5 核查，而不是悄悄取第一条。
    """
    if not facts:
        return None, ProbeReason.FACT_ABSENT, ()
    identities = {(fact.identity(), fact.report_version) for fact in facts}
    if len(identities) > 1:
        return (
            None,
            ProbeReason.AMBIGUOUS_IDENTITY,
            tuple(_candidate_label(f) for f in facts),
        )
    if len({fact.scaled_value for fact in facts}) > 1:
        return (
            None,
            ProbeReason.CONFLICTING_VALUES,
            tuple(_candidate_label(f) for f in facts),
        )
    return facts[0], None, ()


def _fact_ambiguity_detail(facts: Sequence[ScopedFactView]) -> str:
    if len({fact.report_version for fact in facts}) > 1:
        return "多个报告版本提供候选事实，请指定本题采用的报告版本"
    return "多个合法事实（口径身份不完整），请明确所需口径"


def _mixed_revisions(facts: Sequence[ScopedFactView]) -> bool:
    """An explicit replacement edge identifies two versions of one report."""
    versions = {fact.doc_id: fact.source_version for fact in facts}
    return any(
        fact.supersedes_id is not None
        and (prior := versions.get(fact.supersedes_id)) is not None
        and fact.source_version == prior + 1
        for fact in facts
    )


def _revision_clarification(
    facts: Sequence[ScopedFactView], *, incomplete: bool = False
) -> StructuredOutcome:
    return StructuredOutcome(
        RouteChannel.CLARIFY,
        ProbeReason.AMBIGUOUS_IDENTITY,
        facts=tuple(facts),
        candidates=tuple(_candidate_label(fact) for fact in facts),
        reason_detail=(
            "计算输入的报告版本关系无法完整核实，请明确采用的报告版本"
            if incomplete
            else "计算输入来自同一报告的不同修订版本，请指定版本后重新计算"
        ),
    )


@dataclass(frozen=True)
class _ReportRevision:
    file_hash: str
    version: int
    supersedes_id: uuid.UUID | None


def _authorized_lineage(
    source: uuid.UUID, revisions: Mapping[uuid.UUID, _ReportRevision]
) -> tuple[set[uuid.UUID], bool]:
    """Follow only consecutive revision edges present in the authorized snapshot."""
    path = {source}
    current = revisions[source]
    while current.version > 1 and current.supersedes_id is not None:
        parent_id = current.supersedes_id
        parent = revisions.get(parent_id)
        if parent is None or parent.version != current.version - 1:
            return path, False
        path.add(parent_id)
        current = parent
    return path, current.version == 1 and current.supersedes_id is None


async def _verify_calculation_reports(
    session: AsyncSession,
    outcome: StructuredOutcome,
    allowed_doc_ids: frozenset[uuid.UUID],
    deadline_monotonic: float | None,
) -> StructuredOutcome:
    numeric = outcome.numeric
    if outcome.channel is not RouteChannel.CALCULATION or numeric is None:
        return outcome
    input_ids = set(numeric.input_fact_ids)
    selected = tuple(fact for fact in outcome.input_facts if fact.fact_id in input_ids)
    sources = {fact.doc_id for fact in selected}
    if len(sources) < 2 or not any(
        fact.supersedes_id is not None or fact.source_version not in (None, 1) for fact in selected
    ):
        return outcome

    _guard_probe_budget(deadline_monotonic)
    columns = (Document.doc_id, Document.file_hash, Document.version, Document.supersedes_id)
    lineage = (
        select(*columns).where(Document.doc_id.in_(sources & allowed_doc_ids)).cte(recursive=True)
    )
    lineage = lineage.union(
        select(*columns)
        .join(lineage, Document.doc_id == lineage.c.supersedes_id)
        .where(
            Document.doc_id.in_(allowed_doc_ids),
            Document.version == lineage.c.version - 1,
            Document.version > 0,
        )
    )
    rows = await session.execute(select(lineage))
    revisions = {
        doc_id: _ReportRevision(file_hash, version, predecessor)
        for doc_id, file_hash, version, predecessor in rows
    }
    for fact in selected:
        current = revisions.get(fact.doc_id)
        if current is None or (
            current.file_hash,
            current.version,
            current.supersedes_id,
        ) != (fact.file_hash, fact.source_version, fact.supersedes_id):
            return _revision_clarification(selected, incomplete=True)

    visited: set[uuid.UUID] = set()
    incomplete = False
    for source in sorted(sources):
        path, complete = _authorized_lineage(source, revisions)
        if visited.intersection(path):
            return _revision_clarification(selected)
        visited.update(path)
        incomplete = incomplete or not complete
    return _revision_clarification(selected, incomplete=True) if incomplete else outcome


def _check_direct_inputs(inputs: Sequence[ScopedFactView]) -> ProbeReason | None:
    """公式**直呼输入**的可计算性预检（自己的 reason 码，不解析 P2 的字符串）。

    纪律与 `facts/calculations.py::_validate` 同源（缺输入、缺币种、
    期间不精确、无来源格、口径不一致），只覆盖直呼输入——平均余额的
    期初/期末一致性由 `calculate_metric` 内部按自己的规则判定（P2 已有
    消息），本层不重复裁定。返回 None = 可计算。
    """
    if not inputs:
        return ProbeReason.MISSING_INPUTS
    for one in inputs:
        if one.scale <= 0 or one.currency is None:
            return ProbeReason.MISSING_INPUTS
        if one.period_precision != "exact":
            return ProbeReason.PERIOD_INCOMPARABLE
        if one.fact.source.cell_id is None:
            return ProbeReason.MISSING_INPUTS
    if len({(one.entity_id, one.scope, one.currency) for one in inputs}) != 1:
        return ProbeReason.IDENTITY_MISMATCH
    if len({(one.period_end, one.period_start) for one in inputs}) != 1:
        return ProbeReason.PERIOD_INCOMPARABLE
    return None


def decide_route(
    parsed: ParsedQuery,
    facts: Sequence[ScopedFactView],
    *,
    prior_facts: Sequence[ScopedFactView] = (),
    growth: GrowthResult | None = None,
    calc: CalculationResult | None = None,
    calc_direct: Sequence[ScopedFactView] = (),
    comparison_output: str = "rate",
    calc_inputs: Sequence[ScopedFactView] = (),
) -> StructuredOutcome:
    """§五 行为矩阵的纯函数实现（不查库、不调外部模型，单测直接喂数据）。

    `calc_inputs` 是确定性计算的**全部输入事实视图**（含平均余额展开），
    原样进 `StructuredOutcome.input_facts`——EvidenceBundle 的 calc item
    要带全部输入的来源（ADR-0029 §2）。
    """
    inputs = tuple(calc_inputs)
    if parsed.sources.get("text_subject") is ResolutionSource.AMBIGUOUS:
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.AMBIGUOUS_IDENTITY,
            reason_detail="政策指代未明确，请说明政策名称或具体披露事项",
        )
    request_gap = numeric_request_gap(parsed)
    if request_gap is not None:
        reason, detail = request_gap
        return StructuredOutcome(RouteChannel.CALCULATION, reason, reason_detail=detail)
    if parsed.intent is Intent.TEXT_EVIDENCE:
        return StructuredOutcome(RouteChannel.TEXT_RETRIEVAL, ProbeReason.TEXT_EVIDENCE)
    if parsed.sources.get("period") is ResolutionSource.AMBIGUOUS:
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.AMBIGUOUS_IDENTITY,
            reason_detail="期间无法确定，请补充有效起止日期或明确季度/半年信息",
        )
    if parsed.intent is Intent.DIAGNOSTIC:
        return StructuredOutcome(
            RouteChannel.COMPOSITE,
            ProbeReason.DIAGNOSTIC,
            facts=tuple(facts),
            reason_detail="解释/诊断题：facts 作辅助证据，仍需补文本四路",
        )

    constraints = parsed.constraints
    if constraints.entity_id is None and constraints.entity_name is None:
        return StructuredOutcome(
            RouteChannel.CLARIFY, ProbeReason.MISSING_ENTITY, reason_detail="未提供主体"
        )

    if parsed.intent is Intent.FACT_QUERY:
        return _decide_fact_route(parsed, facts)
    return _decide_compute_route(
        parsed,
        facts,
        prior_facts=prior_facts,
        growth=growth,
        calc=calc,
        calc_direct=calc_direct,
        comparison_output=comparison_output,
        calc_inputs=inputs,
    )


def _decide_fact_route(parsed: ParsedQuery, facts: Sequence[ScopedFactView]) -> StructuredOutcome:
    constraints = parsed.constraints
    if constraints.metric_code is None:
        return StructuredOutcome(
            RouteChannel.TABLE_FALLBACK,
            ProbeReason.METRIC_UNKNOWN,
            reason_detail="metric 不在 metric_dict（83 科目），按 §五 走表格证据",
        )
    unique, reason, labels = _unique_input(facts)
    if unique is None:
        if reason is ProbeReason.FACT_ABSENT:
            return StructuredOutcome(
                RouteChannel.TABLE_FALLBACK,
                ProbeReason.FACT_ABSENT,
                reason_detail="允许文档范围内无该事实（不借范围外报告的事实绕过范围）",
            )
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            reason or ProbeReason.MISSING_INPUTS,
            facts=tuple(facts),
            candidates=labels,
            reason_detail=(
                _fact_ambiguity_detail(facts)
                if reason is ProbeReason.AMBIGUOUS_IDENTITY
                else "同一身份多个互斥数值（结构化冲突，交 P5 数据质量核查）"
            ),
        )
    return StructuredOutcome(
        RouteChannel.FACTS,
        ProbeReason.UNIQUE_FACT,
        facts=tuple(facts),
        numeric=_fact_slot(unique),
    )


def _decide_compute_route(
    parsed: ParsedQuery,
    facts: Sequence[ScopedFactView],
    *,
    prior_facts: Sequence[ScopedFactView],
    growth: GrowthResult | None,
    calc: CalculationResult | None,
    calc_direct: Sequence[ScopedFactView],
    comparison_output: str,
    calc_inputs: Sequence[ScopedFactView] = (),
) -> StructuredOutcome:
    inputs = tuple(calc_inputs)
    comparison = parsed.comparison
    if parsed.constraints.metric_code is None:
        return StructuredOutcome(
            RouteChannel.TABLE_FALLBACK,
            ProbeReason.METRIC_UNKNOWN,
            reason_detail="metric 不在 metric_dict（83 科目），计算题同样走 §五 表格证据",
        )
    if (
        comparison is not None
        and comparison.kind is ComparisonKind.ABSOLUTE_DELTA
        and comparison.base_period is None
    ):
        return StructuredOutcome(
            RouteChannel.CALCULATION,
            ProbeReason.MISSING_PRIOR,
            reason_detail="差值题未指明同比/环比基期，输入歧义不猜",
        )
    if comparison is not None and comparison.kind is ComparisonKind.SHARE:
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.UNSUPPORTED_OPERATOR,
            reason_detail="占比题需要分母指标约束，本版算子白名单外（返回澄清）",
        )
    if comparison is not None and comparison.kind in (
        ComparisonKind.YOY,
        ComparisonKind.SEQUENTIAL,
        ComparisonKind.ABSOLUTE_DELTA,
    ):
        # 两期分别判定身份与唯一值（F-04）：任一一期多身份/多值都不进入
        # 计算——歧义与冲突候选完整进 outcome，交给 P4 澄清 / P5 核查。
        current, current_reason, current_labels = _unique_input(facts)
        prior, prior_reason, prior_labels = _unique_input(prior_facts)
        if current is None:
            if current_reason in (
                ProbeReason.AMBIGUOUS_IDENTITY,
                ProbeReason.CONFLICTING_VALUES,
            ):
                return StructuredOutcome(
                    RouteChannel.CLARIFY,
                    current_reason,
                    facts=tuple(facts),
                    candidates=current_labels,
                    reason_detail=(
                        _fact_ambiguity_detail(facts)
                        if current_reason is ProbeReason.AMBIGUOUS_IDENTITY
                        else "同一身份多个互斥数值（结构化冲突，交 P5 数据质量核查）"
                    ),
                )
            if parsed.a_share_annual_yoy and prior_reason in (
                ProbeReason.AMBIGUOUS_IDENTITY,
                ProbeReason.CONFLICTING_VALUES,
            ):
                return StructuredOutcome(
                    RouteChannel.CLARIFY,
                    prior_reason,
                    facts=tuple(prior_facts),
                    candidates=prior_labels,
                    reason_detail="目标年报的比较列存在歧义或冲突",
                )
            return StructuredOutcome(
                RouteChannel.CALCULATION,
                ProbeReason.FACT_ABSENT,
                facts=tuple(prior_facts) if parsed.a_share_annual_yoy else (),
                reason_detail="缺少目标年报的本期列 Fact"
                if parsed.a_share_annual_yoy
                else "本期事实缺席，跨期算子无输入（可走 §五 Table fallback）",
            )
        if prior is None:
            if prior_reason in (
                ProbeReason.AMBIGUOUS_IDENTITY,
                ProbeReason.CONFLICTING_VALUES,
            ):
                return StructuredOutcome(
                    RouteChannel.CLARIFY,
                    prior_reason,
                    facts=(current, *prior_facts),
                    candidates=prior_labels,
                    reason_detail=(
                        _fact_ambiguity_detail(prior_facts)
                        if prior_reason is ProbeReason.AMBIGUOUS_IDENTITY
                        else "基期同一身份多个互斥数值（结构化冲突，基期不可信）"
                    ),
                )
            return StructuredOutcome(
                RouteChannel.CALCULATION,
                ProbeReason.MISSING_PRIOR,
                facts=(current,),
                reason_detail="缺少目标年报的上年比较列 Fact"
                if parsed.a_share_annual_yoy
                else "基期事实缺失，不猜基期",
            )
        if _mixed_revisions((current, prior)):
            return _revision_clarification((current, prior))
        if growth is None:
            # 唯一输入才计算：装载层不再预先取 [0]（F-04）
            growth = compute_growth(
                current,
                prior,
                comparison.kind,
                output=comparison_output,
                annual_metric=parsed.constraints.metric_code if parsed.a_share_annual_yoy else None,
            )
        if growth.reason is not None:
            reason = _reason_enum(growth.reason)
            return StructuredOutcome(
                RouteChannel.CALCULATION,
                reason,
                facts=(current, prior),
                reason_detail="年度同比基期必须大于零"
                if reason is ProbeReason.NON_POSITIVE_BASE
                else growth.reason,
            )
        try:
            slot = _growth_slot(
                growth, current, output=comparison_output, annual_yoy=parsed.a_share_annual_yoy
            )
        except ValueError as exc:  # 理论不可达（reason 已判空）；防御性受控失败
            return StructuredOutcome(
                RouteChannel.CALCULATION,
                ProbeReason.MISSING_INPUTS,
                reason_detail=str(exc),
            )
        return StructuredOutcome(
            RouteChannel.CALCULATION,
            ProbeReason.CALCULATED,
            facts=(current, prior),
            calc=growth,
            numeric=slot,
            input_facts=(current, prior),
        )

    metric_code = parsed.constraints.metric_code
    metric = by_code(metric_code) if metric_code else None
    if metric is None or not metric.is_computed:
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.UNSUPPORTED_OPERATOR,
            reason_detail="计算意图但指标不在可计算白名单（公式算子外，返回澄清）",
        )
    if calc is None:
        return StructuredOutcome(
            RouteChannel.CALCULATION, ProbeReason.MISSING_INPUTS, reason_detail="计算未执行"
        )
    selected = tuple(
        fact for fact in (inputs or calc_direct) if fact.fact_id in calc.input_fact_ids
    )
    if _mixed_revisions(selected):
        return _revision_clarification(selected)
    direct_reason = _check_direct_inputs(calc_direct)
    if direct_reason is not None or calc.value is None:
        return StructuredOutcome(
            RouteChannel.CALCULATION,
            direct_reason or ProbeReason.MISSING_INPUTS,
            facts=tuple(calc_direct),
            reason_detail=calc.reason or "",
        )
    try:
        slot = _calc_slot(calc)
    except ValueError as exc:  # 理论不可达；防御性受控失败
        return StructuredOutcome(
            RouteChannel.CALCULATION,
            ProbeReason.MISSING_INPUTS,
            reason_detail=str(exc),
        )
    return StructuredOutcome(
        RouteChannel.CALCULATION,
        ProbeReason.CALCULATED,
        facts=tuple(calc_direct),
        calc=calc,
        numeric=slot,
        input_facts=inputs if inputs else tuple(calc_direct),
    )


async def _resolve_entity_id(parsed: ParsedQuery, session: AsyncSession) -> uuid.UUID | None:
    """entity 显式 id 直接返回；名字走 P2 `resolve_entity_id`（查不到 None）。"""
    if parsed.constraints.entity_id is not None:
        return parsed.constraints.entity_id
    if parsed.constraints.entity_name is None:
        return None
    return await resolve_entity_id(session, parsed.constraints.entity_name)


def _guard_probe_budget(deadline_monotonic: float | None) -> None:
    """子预算守卫（ADR-0013）：预算已尽就不发起查询，直接抛。

    为什么要抛而不是"返回空"：空结果会被 `decide_route` 解释成"库里没有这个
    事实"，产出合法的 `insufficient` 200 —— 一次超时就伪装成了一次业务结论。
    超时必须看起来像超时（`RetrievalBudgetExhaustedError` / SYS_1010）。
    """
    if deadline_monotonic is None:
        return
    if time.monotonic() >= deadline_monotonic:
        raise RetrievalBudgetExhaustedError(
            "结构化探针子预算已耗尽：拒绝发起事实查询（ADR-0013）",
            details={"stage": "structured_probe"},
        )


async def run_structured(
    session: AsyncSession,
    parsed: ParsedQuery,
    *,
    deadline_monotonic: float | None = None,
) -> StructuredOutcome:
    """执行结构化探针（按 §五 矩阵装载 + 判定）。

    装载纪律（F-01/F-02/F-03/F-04）：
    - 所有查询都带 `allowed_doc_ids`（source_cell → tables.doc_id 内连接）；
    - 直查/比较下推**完整期间窗**（period_end + period_start + period_type）：
      只传期末时半年/季度/全年发生额会混用（F-03）；
    - 公式题装载公式输入 code（含平均余额的实体 code），装载后绑定目标
      期间：直接输入取目标期末（发生额还要求起点一致），平均余额按期初/
      期末两个时点取（F-03）；
    - 比较题分别装载本期与基期两个窗口；两期的**唯一性判定与计算都在
      纯函数层**做，装载层不预先取 `[0]`（F-04）；
    - entity 必须可唯一解析：名字查不到 id 就 CLARIFY，绝不退化成
      "不带 entity 查全库"（那正是跨实体污染）。

    `deadline_monotonic`（`time.monotonic()` 口径）是本阶段的子预算截止
    时刻，沿全部装载查询下传。预算已尽就抛
    `RetrievalBudgetExhaustedError`，不继续发起查询——否则探针的顺序查询
    会把 rerank 与 hydration 的预算吃光（ADR-0013）。

    守卫只挡"要发查询"的路径。下面三条 early-return 一条 SQL 都不发（数值
    变换缺口 / 纯文本题 / 期间歧义），把守卫放在它们前面会让一次**合法的 200
    变成 504**：请求确实还有预算走完词法通道，却因为在探针入口就被判超时而
    整体失败。
    """
    if (
        numeric_request_gap(parsed) is not None
        or parsed.sources.get("text_subject") is ResolutionSource.AMBIGUOUS
        or parsed.intent is Intent.TEXT_EVIDENCE
        or parsed.sources.get("period") is ResolutionSource.AMBIGUOUS
    ):
        return decide_route(parsed, ())

    _guard_probe_budget(deadline_monotonic)

    entity_id = await _resolve_entity_id(parsed, session)
    if entity_id is None:
        return StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.MISSING_ENTITY,
            reason_detail="主体无法唯一解析（缺 entity 或名字查不到），不查全库",
        )
    constraints = parsed.constraints

    if parsed.intent is Intent.DIAGNOSTIC:
        if constraints.metric_code is None:
            return decide_route(parsed, ())
        facts = await query_facts_scoped(
            session,
            allowed_doc_ids=constraints.allowed_doc_ids,
            entity_id=entity_id,
            metric_code=constraints.metric_code,
            period_end=constraints.period.period_end if constraints.period else None,
            period_start=constraints.period.period_start if constraints.period else None,
            period_type=(
                constraints.period.period_type.value
                if constraints.period and constraints.period.period_type
                else None
            ),
            scope=constraints.scope.value if constraints.scope is not None else None,
            currency=constraints.currency,
            historical_revisions=constraints.historical_fact_revisions,
            deadline_monotonic=deadline_monotonic,
        )
        return decide_route(parsed, facts)

    if parsed.intent is Intent.COMPUTE:
        outcome = await _run_compute(
            session, parsed, entity_id, deadline_monotonic=deadline_monotonic
        )
        return await _verify_calculation_reports(
            session, outcome, constraints.allowed_doc_ids, deadline_monotonic
        )
    return await _run_fact(session, parsed, entity_id, deadline_monotonic=deadline_monotonic)


async def _run_fact(
    session: AsyncSession,
    parsed: ParsedQuery,
    entity_id: uuid.UUID,
    *,
    deadline_monotonic: float | None = None,
) -> StructuredOutcome:
    constraints = parsed.constraints
    if constraints.metric_code is None:
        return decide_route(parsed, ())
    period = constraints.period
    facts = await query_facts_scoped(
        session,
        allowed_doc_ids=constraints.allowed_doc_ids,
        entity_id=entity_id,
        metric_code=constraints.metric_code,
        # 完整期间窗下推（F-03）：只传 period_end 时，"2024 下半年"的
        # 请求会把 1-6 月的全年发生额当合法答案；period_type 一并下推，
        # 时点/期间口径不混用。
        period_end=period.period_end if period else None,
        period_start=period.period_start if period else None,
        period_type=period.period_type.value if period and period.period_type else None,
        scope=constraints.scope.value if constraints.scope is not None else None,
        currency=constraints.currency,
        historical_revisions=constraints.historical_fact_revisions,
        deadline_monotonic=deadline_monotonic,
    )
    return decide_route(parsed, facts)


async def _run_compute(
    session: AsyncSession,
    parsed: ParsedQuery,
    entity_id: uuid.UUID,
    *,
    deadline_monotonic: float | None = None,
) -> StructuredOutcome:
    constraints = parsed.constraints
    comparison = parsed.comparison
    metric_code = constraints.metric_code
    metric = by_code(metric_code) if metric_code else None

    if comparison is not None and comparison.kind in (
        ComparisonKind.YOY,
        ComparisonKind.SEQUENTIAL,
        ComparisonKind.ABSOLUTE_DELTA,
    ):
        if metric_code is None or constraints.period is None:
            return decide_route(parsed, ())
        current_code, prior_code = (
            ANNUAL_COMPARISON_CODES[metric_code]
            if parsed.a_share_annual_yoy
            else (metric_code, metric_code)
        )
        current = await query_facts_scoped(
            session,
            allowed_doc_ids=constraints.allowed_doc_ids,
            entity_id=entity_id,
            metric_code=current_code,
            period_end=constraints.period.period_end,
            period_start=constraints.period.period_start,
            period_type=(
                constraints.period.period_type.value if constraints.period.period_type else None
            ),
            scope=constraints.scope.value if constraints.scope is not None else None,
            currency=constraints.currency,
            historical_revisions=constraints.historical_fact_revisions,
            deadline_monotonic=deadline_monotonic,
        )
        base = comparison.base_period
        prior: list[ScopedFactView] = []
        if base is not None:
            prior = await query_facts_scoped(
                session,
                allowed_doc_ids=constraints.allowed_doc_ids,
                entity_id=entity_id,
                metric_code=prior_code,
                period_end=base.period_end,
                period_start=base.period_start,
                period_type=base.period_type.value if base.period_type else None,
                scope=constraints.scope.value if constraints.scope is not None else None,
                currency=constraints.currency,
                historical_revisions=constraints.historical_fact_revisions,
                deadline_monotonic=deadline_monotonic,
            )
        # 两期窗口都下推完整约束后，唯一性判定与计算在纯函数层做（F-04：
        # 不在装载层预先取 [0]）；输出目标（比率/增长额）随 comparison 传递（F-06）。
        comparison_outcome = decide_route(
            parsed,
            current,
            prior_facts=prior,
            comparison_output=comparison.output,
        )
        if (
            parsed.a_share_annual_yoy
            and base is not None
            and comparison_outcome.reason
            in {
                ProbeReason.FACT_ABSENT,
                ProbeReason.MISSING_PRIOR,
            }
        ):
            known = await query_facts_scoped(
                session,
                allowed_doc_ids=constraints.allowed_doc_ids,
                entity_id=entity_id,
                metric_code=metric_code,
                period_type=constraints.period.period_type.value
                if constraints.period.period_type
                else None,
                scope=constraints.scope.value if constraints.scope else None,
                currency=constraints.currency,
                historical_revisions=constraints.historical_fact_revisions,
                deadline_monotonic=deadline_monotonic,
            )
            windows = {
                (window.period_start, window.period_end) for window in (base, constraints.period)
            }
            comparable = tuple(
                fact for fact in known if (fact.period_start, fact.period_end) in windows
            )
            return replace(comparison_outcome, facts=(*comparison_outcome.facts, *comparable))
        return comparison_outcome

    if metric is None or not metric.is_computed:
        return decide_route(parsed, ())
    direct_codes = formula_input_codes(metric.code, parsed.calculation_formula)
    codes = _load_codes(metric.code, direct_codes)
    loaded = await query_facts_scoped(
        session,
        allowed_doc_ids=constraints.allowed_doc_ids,
        entity_id=entity_id,
        scope=constraints.scope.value if constraints.scope is not None else None,
        currency=constraints.currency,
        historical_revisions=constraints.historical_fact_revisions,
        deadline_monotonic=deadline_monotonic,
    )
    loaded = [f for f in loaded if f.metric_code in codes]
    loaded = _bind_formula_period(loaded, direct_codes, constraints.period)
    direct = [f for f in loaded if f.metric_code in direct_codes]
    result = calculate_metric(
        metric.code, [f.fact for f in loaded], formula_override=parsed.calculation_formula
    )
    # calc_inputs = 全部输入视图（含平均余额展开）：EvidenceBundle 的 calc
    # item 要带全部输入来源（ADR-0029 §2）。
    return decide_route(parsed, loaded, calc=result, calc_direct=direct, calc_inputs=tuple(loaded))


def _bind_formula_period(
    loaded: Sequence[ScopedFactView], direct_codes: tuple[str, ...], window: PeriodWindow | None
) -> list[ScopedFactView]:
    """公式题装载后绑定目标期间（F-03：不绑定 = 计算器自行选最大期末）。

    问句带明确期间窗时，直接输入必须落在目标期末（发生额还要求期间起点
    与窗一致——否则"2023 年"的公式题会用 2024 年的输入）；平均余额的
    实体 code 是**期初/期末两个时点**，期初 = 目标起点前一日，两个时点
    都合法。问句没写期间时，按计算器自己的确定性规则选目标期（直接输入
    的最大期末，起点取该期唯一起点）——预检与输入集合都绑定到实际选中
    的期间，不用全部期间的 direct（多年份时会把合法计算误拒）。
    """
    average_bases = {_AVERAGE_BASES[name] for name in direct_codes if name in _AVERAGE_BASES}
    direct_facts = [f for f in loaded if f.metric_code in direct_codes]
    if not direct_facts:
        return list(loaded)
    if window is not None:
        target_end = window.period_end
        target_start = window.period_start
    else:
        target_end = max(f.period_end for f in direct_facts)
        starts = {
            f.period_start
            for f in direct_facts
            if f.period_end == target_end and f.period_start is not None
        }
        target_start = starts.pop() if len(starts) == 1 else None
    opening_end = target_start - timedelta(days=1) if target_start is not None else None
    report_opening_codes = {OPENING_BALANCE_CODES[metric] for metric in average_bases}
    target_reports = {f.doc_id for f in direct_facts if f.period_end == target_end}
    bound: list[ScopedFactView] = []
    for fact in loaded:
        if fact.period_end != target_end and fact.period_end != opening_end:
            continue
        if fact.metric_code in average_bases:
            bound.append(fact)  # 余额：期末或期初前一日
            continue
        if fact.metric_code in report_opening_codes:
            if (
                fact.period_end == opening_end
                and target_reports == {fact.doc_id}
                and any(
                    end.doc_id == fact.doc_id
                    and end.period_end == target_end
                    and OPENING_BALANCE_CODES.get(end.metric_code) == fact.metric_code
                    for end in loaded
                )
            ):
                bound.append(fact)
            continue
        if fact.period_end != target_end:
            continue
        if (
            target_start is not None
            and fact.period_type == "duration"
            and fact.period_start != target_start
        ):
            continue  # 发生额期间与目标窗不一致：不是本期的输入
        bound.append(fact)
    return bound


def _load_codes(metric_code: str, direct_codes: tuple[str, ...]) -> frozenset[str]:
    """公式题的装载 code 集合：公式直呼 + 平均余额展开 + 自身。"""
    codes = set(direct_codes)
    codes |= {_AVERAGE_BASES[name] for name in codes if name in _AVERAGE_BASES}
    codes |= {OPENING_BALANCE_CODES[code] for code in codes if code in OPENING_BALANCE_CODES}
    codes.add(metric_code)
    return frozenset(codes)


__all__ = [
    "GrowthResult",
    "compute_growth",
    "decide_route",
    "run_structured",
]
