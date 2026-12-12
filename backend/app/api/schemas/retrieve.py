"""`/retrieve` 的请求/响应 schema（ADR-0029 §1/§6）。

契约落点：

- **请求**：`allowed_doc_ids` 必填且非空（空集合不是全库，F-01）；
  Query Analysis 的显式约束逐项透传（显式输入压过规则解析）；
  `manifest.parser_version` 由调用方显式钉死 hydration 的解析版本
  （`documents` 表不存解析器版本，ADR-0029 §3/F-05）。
- **响应**：`data` 就是 EvidenceBundle（`evidence-bundle-v1`）。
  Decimal 一律**十进制字符串**（不用 float，保精度）；`insufficient /
  conflicting / ambiguous` 都是合法 200 结果；失败走统一错误信封
  （`app/api/envelope.py`），`data=null`。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.facts.models import PeriodType, Scope
from app.rag.evaluation import (
    AnswerSlot,
    ChannelDiagnostic,
    EvidenceBundle,
    EvidenceItem,
    RankingRecord,
    Requirement,
)

# ---------------------------------------------------------------------------
# 请求
# ---------------------------------------------------------------------------


class RetrieveManifest(BaseModel):
    """调用方显式钉死的版本引用（快照身份 = manifest 绑定，方案 §二十一）。

    `parser_version` 是 hydration 的必填版本（不允许拼假版本）；调用方
    省略时端点按应用版本绑定并在 bundle 里留 warning（不是静默猜测）。
    """

    parser_version: str | None = Field(default=None, description="P1 解析器版本（显式钉死）")
    evaluation_schema_id: str | None = Field(default=None, description="独立评测 schema 标识")
    evaluation_schema_frozen: bool = Field(default=False, description="评测 schema 是否已冻结")


class RetrieveRequest(BaseModel):
    """P3 证据检索请求（结构化优先 + 四路混合，v1.3 方案）。"""

    query: str = Field(min_length=1, description="自然语言查询")
    # 文档范围必填：非空显式文档集合（空集合/缺失都是参数错误，不放宽全库）
    allowed_doc_ids: list[uuid.UUID] = Field(min_length=1, description="允许检索的文档集合")
    entity_id: uuid.UUID | None = None
    entity_name: str | None = None
    metric_code: str | None = Field(default=None, description="显式指标 code（覆盖规则解析）")
    scope: Scope | None = None
    period_end: date | None = None
    period_start: date | None = None
    period_type: PeriodType | None = None
    currency: str | None = None
    as_of: AwareDatetime | None = Field(default=None, description="报告披露截止时点，必须包含时区")
    manifest: RetrieveManifest | None = None


# ---------------------------------------------------------------------------
# 响应（EvidenceBundle 的对外 schema）
# ---------------------------------------------------------------------------


class SourceLocatorModel(BaseModel):
    """一处原文坐标（多 locator 的单项；HTML 不编页码，page/bbox 恒 null）。"""

    page_no: int | None = None
    bbox: list[float] | None = None
    table_ordinal: int | None = None
    row_idx: int | None = None
    col_idx: int | None = None
    block_order: int | None = None
    source_anchor: str | None = None


class SourceFragmentModel(BaseModel):
    """一个来源片段：原文 quote + 版本绑定 + 多 locator（ADR-0029 §2）。"""

    doc_id: str
    document_hash: str
    source_version: int
    parser_version: str
    locator_version: str
    quote_normalization_version: str
    quote: str
    quote_normalized: str
    quote_hash: str
    locators: list[SourceLocatorModel]


class EvidenceItemModel(BaseModel):
    """一条带类型证据（`source_type` 判别；数值字段与类型互证）。"""

    evidence_id: str
    source_type: str
    source_fragments: list[SourceFragmentModel]
    value: str | None = None  # Decimal 十进制字符串；None = 非数值载体
    unit: str | None = None
    scale: int | None = None
    currency: str | None = None
    value_source_tier: str | None = None
    fact_id: str | None = None
    calc_formula: str | None = None
    input_fact_ids: list[str] = Field(default_factory=list)
    input_evidence_ids: list[str] = Field(default_factory=list)
    numeric_cell_locator: str | None = None
    table_kind: str | None = None
    entity_id: str | None = None
    metric_code: str | None = None
    scope: str | None = None
    period_type: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    pre_rerank_rank: int | None = None
    final_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    scoring_source: str | None = None
    channel_ranks: dict[str, int] = Field(default_factory=dict)
    channel_scores: dict[str, float] = Field(default_factory=dict)
    xbrl_agreement: str | None = None
    label: str | None = None


class AnswerSlotModel(BaseModel):
    """答案数值槽（只接受 fact/committed_fact、calc/deterministic_calc、
    table/table_cell 三种配对；争议状态不填槽）。"""

    evidence_id: str
    source_type: str
    value_source_tier: str
    value: str
    unit: str
    scale: int
    currency: str | None = None


class RequirementModel(BaseModel):
    """一个必需子需求及其满足情况（缺口逐条可机读）。"""

    kind: str
    detail: str
    satisfied: bool
    gap: str | None = None


class ChannelDiagnosticModel(BaseModel):
    """一路通道的实际状态与召回数（降级不静默）。"""

    channel: str
    status: str
    reason_code: str | None = None
    requested: int
    returned: int
    error: str | None = None
    # 缺额诊断（F-09）：corpus_exhausted = 语料合法耗尽；ann_scan_shortfall
    # = 索引扫描未探满（质量告警）。scan_config 带扫描参数与覆盖观测。
    shortfall_reason: str | None = None
    scan_config: dict[str, Any] = Field(default_factory=dict)


class RankingRecordModel(BaseModel):
    """同次三层排名与截断记录（评测只认同一次排名，ADR-0029 §4/§7）。"""

    pre_rerank_total: int
    pre_rerank_truncated: int
    rerank_requested: int
    rerank_returned: int
    delivered: int
    dropped: int
    scoring_path: str
    scoring_source: str
    model: str | None = None
    config_ref: dict[str, Any] = Field(default_factory=dict)
    calibration_ref: str | None = None
    pre_rerank_ranks: list[int] = Field(default_factory=list)
    final_ranks: list[int] = Field(default_factory=list)
    rerank_reason_code: str | None = None
    rerank_error: str | None = None


class EvidenceBundleModel(BaseModel):
    """P3 证据包（`evidence-bundle-v1`）。"""

    schema_version: str
    bundle_id: str
    query: str
    intent: str
    route: str
    probe_reason: str
    constraints: dict[str, Any]
    requirements: list[RequirementModel]
    items: list[EvidenceItemModel]
    answer_slots: list[AnswerSlotModel]
    sufficiency: str
    text_coverage: Literal["complete", "incomplete", "unavailable"] | None = None
    retrieval_health: str
    reason_codes: list[str]
    gaps: list[str]
    warnings: list[str]
    channel_diagnostics: list[ChannelDiagnosticModel]
    ranking: RankingRecordModel | None = None
    manifest_ref: dict[str, Any] = Field(default_factory=dict)
    evaluation_schema_ref: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# 转换（Domain dataclass → pydantic；Decimal → 十进制字符串）
# ---------------------------------------------------------------------------


def _decimal_str(value: Decimal | None) -> str | None:
    """Decimal → 十进制字符串（`format(...,'f')`：不用科学计数法）。"""
    if value is None:
        return None
    return format(value, "f")


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def locator_model(locator: Any) -> SourceLocatorModel:
    return SourceLocatorModel(
        page_no=locator.page_no,
        bbox=list(locator.bbox) if locator.bbox is not None else None,
        table_ordinal=locator.table_ordinal,
        row_idx=locator.row_idx,
        col_idx=locator.col_idx,
        block_order=locator.block_order,
        source_anchor=locator.source_anchor,
    )


def fragment_model(fragment: Any) -> SourceFragmentModel:
    return SourceFragmentModel(
        doc_id=str(fragment.doc_id),
        document_hash=fragment.document_hash,
        source_version=fragment.source_version,
        parser_version=fragment.parser_version,
        locator_version=fragment.locator_version,
        quote_normalization_version=fragment.quote_normalization_version,
        quote=fragment.quote,
        quote_normalized=fragment.quote_normalized,
        quote_hash=fragment.quote_hash,
        locators=[locator_model(one) for one in fragment.locators],
    )


def item_model(item: EvidenceItem) -> EvidenceItemModel:
    return EvidenceItemModel(
        evidence_id=str(item.evidence_id),
        source_type=item.source_type.value,
        source_fragments=[fragment_model(one) for one in item.source_fragments],
        value=_decimal_str(item.value),
        unit=item.unit,
        scale=item.scale,
        currency=item.currency,
        value_source_tier=item.value_source_tier.value if item.value_source_tier else None,
        fact_id=str(item.fact_id) if item.fact_id else None,
        calc_formula=item.calc_formula,
        input_fact_ids=[str(one) for one in item.input_fact_ids],
        input_evidence_ids=[str(one) for one in item.input_evidence_ids],
        numeric_cell_locator=item.numeric_cell_locator,
        table_kind=item.table_kind,
        entity_id=str(item.entity_id) if item.entity_id else None,
        metric_code=item.metric_code,
        scope=item.scope,
        period_type=item.period_type,
        period_start=_iso(item.period_start),
        period_end=_iso(item.period_end),
        pre_rerank_rank=item.pre_rerank_rank,
        final_rank=item.final_rank,
        rrf_score=item.rrf_score,
        rerank_score=item.rerank_score,
        scoring_source=item.scoring_source,
        channel_ranks=dict(item.channel_ranks),
        channel_scores=dict(item.channel_scores),
        xbrl_agreement=item.xbrl_agreement,
        label=item.label,
    )


def slot_model(slot: AnswerSlot) -> AnswerSlotModel:
    return AnswerSlotModel(
        evidence_id=str(slot.evidence_id),
        source_type=slot.source_type.value,
        value_source_tier=slot.value_source_tier.value,
        value=_decimal_str(slot.value) or "",
        unit=slot.unit,
        scale=slot.scale,
        currency=slot.currency,
    )


def requirement_model(requirement: Requirement) -> RequirementModel:
    return RequirementModel(
        kind=requirement.kind.value,
        detail=requirement.detail,
        satisfied=requirement.satisfied,
        gap=requirement.gap,
    )


def channel_diagnostic_model(diagnostic: ChannelDiagnostic) -> ChannelDiagnosticModel:
    return ChannelDiagnosticModel(
        channel=diagnostic.channel,
        status=diagnostic.status,
        reason_code=diagnostic.reason_code,
        requested=diagnostic.requested,
        returned=diagnostic.returned,
        error=diagnostic.error,
        shortfall_reason=diagnostic.shortfall_reason,
        scan_config=dict(diagnostic.scan_config),
    )


def ranking_model(ranking: RankingRecord) -> RankingRecordModel:
    return RankingRecordModel(
        pre_rerank_total=ranking.pre_rerank_total,
        pre_rerank_truncated=ranking.pre_rerank_truncated,
        rerank_requested=ranking.rerank_requested,
        rerank_returned=ranking.rerank_returned,
        delivered=ranking.delivered,
        dropped=ranking.dropped,
        scoring_path=ranking.scoring_path,
        scoring_source=ranking.scoring_source,
        model=ranking.model,
        config_ref=dict(ranking.config_ref),
        calibration_ref=ranking.calibration_ref,
        pre_rerank_ranks=list(ranking.pre_rerank_ranks),
        final_ranks=list(ranking.final_ranks),
        rerank_reason_code=ranking.rerank_reason_code,
        rerank_error=ranking.rerank_error,
    )


def bundle_to_model(bundle: EvidenceBundle) -> EvidenceBundleModel:
    """EvidenceBundle → 对外 schema（唯一出口；golden 测试钉死字段）。"""
    return EvidenceBundleModel(
        schema_version=bundle.schema_version,
        bundle_id=str(bundle.bundle_id),
        query=bundle.query,
        intent=bundle.intent.value,
        route=bundle.route.value,
        probe_reason=bundle.probe_reason.value,
        constraints=dict(bundle.constraints),
        requirements=[requirement_model(one) for one in bundle.requirements],
        items=[item_model(one) for one in bundle.items],
        answer_slots=[slot_model(one) for one in bundle.answer_slots],
        sufficiency=bundle.sufficiency.value,
        retrieval_health=bundle.retrieval_health.value,
        reason_codes=list(bundle.reason_codes),
        gaps=list(bundle.gaps),
        warnings=list(bundle.warnings),
        channel_diagnostics=[channel_diagnostic_model(one) for one in bundle.channel_diagnostics],
        ranking=ranking_model(bundle.ranking) if bundle.ranking else None,
        manifest_ref=dict(bundle.manifest_ref),
        evaluation_schema_ref=dict(bundle.evaluation_schema_ref),
    )
