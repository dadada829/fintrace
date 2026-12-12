"""P3 Evidence Evaluation：EvidenceBundle 组装、四态充分性与双状态轴（步骤 8）。

> 契约依据：[ADR-0029](../docs/adr/0029-p3-evidence-bundle-contract.md) §1~§6
> 与方案 §十六。本模块是**纯函数层**：不连库、不调外部模型，全部输入由
> 调用方（`/retrieve` 端点的编排层）装好递进来——测试因此可以直接喂数据
> 覆盖全部分支。

```text
                     ┌─────────────────────────┐
   ParsedQuery ─────▶│  requirements 推导        │  按 route channel 拆必需子需求
   StructuredOutcome▶│  （数值/计算输入/文本）    │
   Hydration 产物 ──▶│                         │
   四路 ChannelRun ─▶│  判定链                   │
   RankingChain ────▶│   1 身份歧义 → ambiguous │
                     │   2 已知结构化冲突→conflicting
                     │   3 其余按全部必需子需求   │
                     │     sufficient/insufficient
                     │   充分性 ∩ 检索健康 = 12 格│
                     └─────────────────────────┘
```

三条硬纪律（红线，全部有测试兜底）：

1. **数值只能由 fact / calc / table_cell 三种合法配对承载**。narrative
   加 cell 坐标、把裸单元格值当已提交事实、把计算结果伪装成源表单格——
   全部在 `EvidenceItem.__post_init__` / `AnswerSlot.__post_init__` 被拒；
2. **无适用评分校准 = `score_uncalibrated` → `insufficient`**。概率证据
   （文本子需求 / table fallback 数值）不因"候选非空"判充分；不同评分
   路径（rerank / RRF / lexical-only / vector-only）各校准各的，阈值不跨
   路径套用（RRF 分与 rerank 分不同标度）；
3. **失败不静默**：通道失败、hydration 剔除、rerank 降级、候选缺额都进
   `channel_diagnostics` / `reason_codes` / `gaps` / `warnings`，不以
   空包掩盖全链路故障；`failed` 只出现在失败诊断里，`failed+sufficient`
   是非法组合（`combine_axes` 标 `ILLEGAL`，组栈直接拒绝构造）。

同版报告中通过严格资格检查的源表原格可以复核已水合的事实及计算输入。
跨报告的版本关系和文本语义冲突仍需单独处理。
"""

from __future__ import annotations

import math
import re
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from itertools import pairwise

from app.errors import InternalInvariantError
from app.facts.extractor import detect_scope
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES, by_code, match_metric
from app.facts.official_reference import OfficialReferenceManifest
from app.ingest.normalize import is_amount_unit_scale
from app.rag.eps import EPS_METRICS, short_eps_metric
from app.rag.facts_scope import ScopedFactView
from app.rag.fanout import ChannelRun
from app.rag.hydration import (
    HYDRATION_FAILED_REASON,
    HydratedFact,
    HydratedNarrative,
    HydratedTable,
    InlineConceptIdentity,
    NumericCell,
    RankingHydration,
    SourceFragment,
    StructuredHydration,
)
from app.rag.lexical import NARRATIVE_LEXICAL, TABLE_LEXICAL, matches_statement_label
from app.rag.models import (
    Intent,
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
    MONTH_RANGE_RE,
    has_month_range_period,
    has_sub_annual_period,
    has_unparsed_full_date,
    last_day_of_month,
    month_range_months,
    sub_annual_months,
)
from app.rag.rerank_stage import RankingChain
from app.rag.rrf import NARRATIVE_VECTOR, TABLE_VECTOR
from app.rag.structured import annual_comparison_reason
from app.rag.vector import SHORTFALL_ANN_SCAN

# ---------------------------------------------------------------------------
# 契约常量与词汇表
# ---------------------------------------------------------------------------

#: Bundle 契约标识（ADR-0029 §1：初始 `evidence-bundle-v1`）。
BUNDLE_SCHEMA_VERSION = "evidence-bundle-v1"

#: P2 已验证的舍入容差规则（`facts/validation.py` 同源：相对 1e-6）。
#: 结构化冲突比较在把 unit/scale 还原成绝对量纲后用它判等——版本化，
#: 改规则必须连本常量与 golden 一起改。
ROUNDING_RELATIVE_TOLERANCE = Decimal("0.000001")

#: 判定层产生的 reason_codes（ADR-0029 §6 词汇的 P3 部分；通道侧码
#: ——embedding_unavailable / rerank_timeout / hydration_failed 等——由
#: 上游模块产生并原样汇入，不在这里重复定义）。
REASON_AUTHORITY_CHECK_MISMATCH = "authority_check_mismatch"
REASON_CANDIDATE_SHORTFALL = "candidate_shortfall"
REASON_FACT_ABSENT = "fact_absent"
REASON_INPUTS_INVALID = "inputs_invalid"
REASON_IDENTITY_AMBIGUOUS = "identity_ambiguous"
REASON_MISSING_ENTITY = "missing_entity"
REASON_NO_DOCUMENTS = "no_documents"
REASON_NO_RELEVANT_EVIDENCE = "no_relevant_evidence"
REASON_NUMERIC_CELL_AMBIGUOUS = "numeric_cell_ambiguous"
REASON_SCORE_UNCALIBRATED = "score_uncalibrated"
REASON_STRUCTURED_CONFLICT = "structured_conflict"

FROZEN_REASON_CODES: tuple[str, ...] = (
    HYDRATION_FAILED_REASON,
    REASON_AUTHORITY_CHECK_MISMATCH,
    REASON_CANDIDATE_SHORTFALL,
    REASON_FACT_ABSENT,
    REASON_IDENTITY_AMBIGUOUS,
    REASON_INPUTS_INVALID,
    REASON_MISSING_ENTITY,
    REASON_NO_DOCUMENTS,
    REASON_NO_RELEVANT_EVIDENCE,
    REASON_NUMERIC_CELL_AMBIGUOUS,
    REASON_SCORE_UNCALIBRATED,
    REASON_STRUCTURED_CONFLICT,
)

# 评分路径词汇（ADR-0029 §4：正常 rerank、无 rerank 的 RRF、lexical-only、
# vector-only 分别校准）。"none" = 没有任何通道产出候选（合法耗尽）。
PATH_RERANK = "rerank"
PATH_RRF = "rrf"
PATH_LEXICAL = "lexical"
PATH_VECTOR = "vector"
PATH_NONE = "none"

_LEXICAL_CHANNELS = (NARRATIVE_LEXICAL, TABLE_LEXICAL)
_VECTOR_CHANNELS = (NARRATIVE_VECTOR, TABLE_VECTOR)


class Sufficiency(StrEnum):
    """充分性四态（ADR-0029 §5 / 方案 §十六）。"""

    SUFFICIENT = "sufficient"
    INSUFFICIENT = "insufficient"
    CONFLICTING = "conflicting"
    AMBIGUOUS = "ambiguous"


class RetrievalHealth(StrEnum):
    """检索健康三态（ADR-0029 §5）。

    `normal` 适用链路正常完成；`degraded` 故障/覆盖缺口导致受控降级但仍能
    合法响应；`failed` 必需链路无法完成且无合法替代（只出现在失败诊断）。
    """

    NORMAL = "normal"
    DEGRADED = "degraded"
    FAILED = "failed"


class SourceType(StrEnum):
    """EvidenceItem 类型判别字段（ADR-0029 §2）。"""

    FACT = "fact"
    CALC = "calc"
    TABLE = "table"
    NARRATIVE = "narrative"


class ValueSourceTier(StrEnum):
    """答案数值的来源层级（ADR-0029 §2）。

    `table_cell` 是**证据层数值**，不是已提交事实——P3 不补写或升级
    P2 facts。
    """

    COMMITTED_FACT = "committed_fact"
    DETERMINISTIC_CALC = "deterministic_calc"
    TABLE_CELL = "table_cell"


#: 合法 (source_type, value_source_tier) 配对（ADR-0029 §2：只此三种）。
LEGAL_VALUE_PAIRS: frozenset[tuple[SourceType, ValueSourceTier]] = frozenset(
    {
        (SourceType.FACT, ValueSourceTier.COMMITTED_FACT),
        (SourceType.CALC, ValueSourceTier.DETERMINISTIC_CALC),
        (SourceType.TABLE, ValueSourceTier.TABLE_CELL),
    }
)


class RequirementKind(StrEnum):
    """必需子需求类别（充分性按全部必需子需求判断，ADR-0029 §1）。"""

    NUMERIC_VALUE = "numeric_value"  # 答案数值（fact / calc / table cell）
    CALC_INPUTS = "calc_inputs"  # calc 全部输入身份完整、来源有效、可水合
    TEXT_SUPPORT = "text_support"  # 文本/表格概率证据（经校准）


class CombinationOutcome(StrEnum):
    """12 格组合表的出口（ADR-0029 §5）。"""

    SUCCESS = "success"  # 合法成功响应（HTTP 200 / OK）
    FAILURE_ONLY = "failure_only"  # 仅失败诊断：不交付成功 Bundle
    ILLEGAL = "illegal"  # 非法组合：必须被拦截（failed + sufficient）


# ---------------------------------------------------------------------------
# Bundle 数据类型
# ---------------------------------------------------------------------------


def _finite_float(value: float, what: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{what} 必须有限（NaN/inf 不进契约）")
    return value


@dataclass(frozen=True, slots=True)
class EvidenceItem:
    """一条带类型证据（ADR-0029 §2 的 EvidenceItem 联合）。

    类型判别字段是 `source_type`；数值字段（`value` / `value_source_tier` /
    来源证明）与类型**互证**——`__post_init__` 强制执行：

    - `narrative`：任何数值字段/坐标一律必须为空（给正文补 cell 坐标
      仍不能成为合法数值载体）；
    - `fact`：tier 必须是 `committed_fact` 且带 `fact_id`（不能只贴标签）；
    - `calc`：tier 必须是 `deterministic_calc` 且带公式与全部 Fact 或原格证据 ID
      （输出没有单一源格，source_fragments 是**全部输入**的来源）；
    - `table`：row 片绑定确切 `numeric_cell_locator` 与 `value_num` 才能
      是 `table_cell` 数值载体；intro 片只作上下文，恒无数值。

    `identity_fields`（entity/metric/scope/period/currency）只有 fact /
    calc 输入项携带——结构化冲突判定按口径身份分组，unit/scale 还原成
    绝对量纲后比较（不同单位的等价值不判冲突，§五）。
    """

    evidence_id: uuid.UUID
    source_type: SourceType
    source_fragments: tuple = ()  # tuple[SourceFragment, ...]
    # ---- 数值字段（narrative / intro 恒 None）----
    value: Decimal | None = None
    unit: str | None = None
    scale: int | None = None
    currency: str | None = None
    value_source_tier: ValueSourceTier | None = None
    fact_id: uuid.UUID | None = None
    calc_formula: str | None = None
    input_fact_ids: tuple[uuid.UUID, ...] = ()
    input_evidence_ids: tuple[uuid.UUID, ...] = ()
    numeric_cell_locator: str | None = None
    table_kind: str | None = None  # table item 专用："row" | "intro"
    # ---- 口径身份（fact item / calc 输入项携带，供结构化冲突分组）----
    entity_id: uuid.UUID | None = None
    metric_code: str | None = None
    scope: str | None = None
    period_type: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    # ---- 排名字段（概率检索 item 才有；Fact/Calc 确定性证据没有）----
    pre_rerank_rank: int | None = None
    final_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    scoring_source: str | None = None
    channel_ranks: Mapping[str, int] = field(default_factory=dict)
    channel_scores: Mapping[str, float] = field(default_factory=dict)
    # ---- P2 持久化的权威第二来源校验状态（fact only）----
    xbrl_agreement: str | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        if not self.source_fragments:
            raise ValueError(
                f"evidence {self.evidence_id}（{self.source_type.value}）没有来源片段："
                "不可定位回原文的证据不入契约"
            )
        if self.value is not None and not self.value.is_finite():
            raise ValueError("证据数值必须有限")
        if self.scale is not None and self.scale <= 0:
            raise ValueError("scale 必须为正")
        for name, score in self.channel_scores.items():
            _finite_float(score, f"channel_scores[{name}]")
        if self.rrf_score is not None:
            _finite_float(self.rrf_score, "rrf_score")
        if self.rerank_score is not None:
            _finite_float(self.rerank_score, "rerank_score")

        if self.source_type is SourceType.NARRATIVE:
            if (
                self.value is not None
                or self.value_source_tier is not None
                or self.fact_id is not None
                or self.numeric_cell_locator is not None
                or self.calc_formula is not None
            ):
                raise ValueError(
                    "narrative 不得携带任何数值槽/坐标：原文数字只能作背景引用"
                    "（ADR-0029 §2），给正文补坐标也不成为合法数值载体"
                )
        elif self.source_type is SourceType.FACT:
            if self.value_source_tier is not ValueSourceTier.COMMITTED_FACT:
                raise ValueError("fact item 的 tier 必须是 committed_fact")
            if self.fact_id is None or self.value is None:
                raise ValueError("fact item 必须带 fact_id 与数值（不能只贴 fact 标签）")
        elif self.source_type is SourceType.CALC:
            if self.value_source_tier is not ValueSourceTier.DETERMINISTIC_CALC:
                raise ValueError("calc item 的 tier 必须是 deterministic_calc")
            if not self.calc_formula or bool(self.input_fact_ids) == bool(self.input_evidence_ids):
                raise ValueError("calc item 必须带公式与同一种来源的全部输入 ID")
            if self.value is None:
                raise ValueError("calc item 必须带输出数值")
        elif self.source_type is SourceType.TABLE:
            if self.table_kind == "intro" and (
                self.value is not None or self.value_source_tier is not None
            ):
                raise ValueError("table intro 片只作上下文，没有答案数值槽（ADR-0029 §2）")
            if self.value_source_tier is ValueSourceTier.TABLE_CELL and (
                self.numeric_cell_locator is None or self.value is None
            ):
                raise ValueError(
                    "table_cell 数值必须绑定确切 numeric_cell_locator 与数值（§五 数值载体不变量）"
                )
            if self.numeric_cell_locator is not None and self.value is None:
                raise ValueError("绑定了 numeric_cell_locator 就必须有读取到的 value_num")

    @property
    def has_answer_value(self) -> bool:
        """是否携带答案数值（三种合法 tier 之一）。"""
        return self.value_source_tier is not None

    @property
    def scaled_value(self) -> Decimal | None:
        """按 unit/scale 还原的绝对量纲值（冲突比较用；无数值返回 None）。"""
        if self.value is None:
            return None
        return self.value * (self.scale if self.scale is not None else 1)

    @property
    def identity(self) -> tuple:
        """口径身份（不含 unit/scale：等价值换单位不判冲突，§五）。

        未解析维度是身份的一部分——两个都缺失不构成"同身份"，缺失本身
        在探针/reason 里另行表达歧义或缺口。
        """
        return (
            self.entity_id,
            self.metric_code,
            self.scope,
            self.period_type,
            self.period_start,
            self.period_end,
            self.currency,
        )


@dataclass(frozen=True, slots=True)
class AnswerSlot:
    """答案数值槽（ADR-0029 §2）：只接受三种合法配对的引用。

    ambiguous / conflicting 的 Bundle **不填** answer_slots——"候选证据
    不是已经选定的答案"（§5）。
    """

    evidence_id: uuid.UUID
    source_type: SourceType
    value_source_tier: ValueSourceTier
    value: Decimal
    unit: str
    scale: int
    currency: str | None = None

    def __post_init__(self) -> None:
        if (self.source_type, self.value_source_tier) not in LEGAL_VALUE_PAIRS:
            legal = sorted(f"{pair[0].value}/{pair[1].value}" for pair in LEGAL_VALUE_PAIRS)
            raise ValueError(
                f"非法数值槽配对 ({self.source_type.value}, {self.value_source_tier.value})："
                f"只接受 {legal}"
            )
        if not self.value.is_finite():
            raise ValueError("答案数值必须有限")
        if self.scale <= 0:
            raise ValueError("scale 必须为正")

    @property
    def pair(self) -> str:
        return f"{self.source_type.value}/{self.value_source_tier.value}"


@dataclass(frozen=True, slots=True)
class NativeStatementAudit:
    status: str
    receipt: Mapping[str, object]
    item: EvidenceItem | None = None
    request_gap: tuple[ProbeReason, str] | None = None
    comparison_inputs: tuple[EvidenceItem, ...] = ()


@dataclass(frozen=True, slots=True)
class Requirement:
    """一个必需子需求及其满足情况（缺口逐条可机读）。"""

    kind: RequirementKind
    detail: str
    satisfied: bool
    gap: str | None = None


@dataclass(frozen=True, slots=True)
class ChannelDiagnostic:
    """一路通道的实际状态（ADR-0029 §1：每路实际状态、requested/returned）。

    `shortfall_reason` / `scan_config` 透传 vector 路的缺额诊断（F-09）：
    `corpus_exhausted` = 语料合法耗尽（该通道的向量已全部返回，非故障）；
    `ann_scan_shortfall` = 索引扫描没探到（质量告警，`degraded` 信号）。
    """

    channel: str
    status: str  # ok / failed / skipped
    reason_code: str | None = None
    requested: int = 0
    returned: int = 0
    error: str | None = None
    shortfall_reason: str | None = None
    scan_config: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RankingRecord:
    """同次三层排名与截断记录（ADR-0029 §4 / §7：评测只认同一次排名）。"""

    pre_rerank_total: int  # 去重后候选总数（截断前）
    pre_rerank_truncated: int  # RRF Top-100 截掉的数量
    rerank_requested: int
    rerank_returned: int
    delivered: int  # 实际交付条数（hydration 后有效前 8）
    dropped: int  # hydration 剔除数
    scoring_path: str  # 实际评分路径（rerank/rrf/lexical/vector/none）
    scoring_source: str  # rerank（rerank 生效）/ rrf（降级或 RRF-only）
    model: str | None
    config_ref: Mapping[str, object] = field(default_factory=dict)
    calibration_ref: str | None = None
    pre_rerank_ranks: tuple[int, ...] = ()  # 交付 items 的 pre-rerank 名次
    final_ranks: tuple[int, ...] = ()  # 交付 items 的最终名次
    #: rerank 降级原因码（`rerank_timeout` / `rerank_rate_limited` /
    #: `rerank_invalid_response` / `rerank_deadline_exhausted`）；None = 未降级。
    #: 没有它，`scoring_source=rrf` 分不清"rerank 没跑"和"rerank 跑了但失败"，
    #: 降级率这个 P3 退出门就无从统计。
    rerank_reason_code: str | None = None
    #: rerank 阶段的人类可读诊断（`RerankStageResult.error`，已截断）。
    rerank_error: str | None = None


@dataclass(frozen=True, slots=True)
class EvidenceBundle:
    """P3 证据包（ADR-0029 §1 的字段表；`route` / `probe_reason` 为可观测补充）。"""

    schema_version: str
    bundle_id: uuid.UUID
    query: str
    intent: Intent
    route: RouteChannel
    probe_reason: ProbeReason
    constraints: Mapping[str, object]
    requirements: tuple[Requirement, ...]
    items: tuple[EvidenceItem, ...]
    answer_slots: tuple[AnswerSlot, ...]
    sufficiency: Sufficiency
    retrieval_health: RetrievalHealth
    reason_codes: tuple[str, ...]
    gaps: tuple[str, ...]
    warnings: tuple[str, ...]
    channel_diagnostics: tuple[ChannelDiagnostic, ...]
    ranking: RankingRecord | None
    manifest_ref: Mapping[str, object] = field(default_factory=dict)
    evaluation_schema_ref: Mapping[str, object] = field(default_factory=dict)

    @property
    def relevant_items(self) -> tuple[EvidenceItem, ...]:
        """概率交付 item（narrative + table）；Fact/Calc 不占 Top-8 预算。"""
        return tuple(
            item
            for item in self.items
            if item.source_type in (SourceType.NARRATIVE, SourceType.TABLE)
        )

    def summary(self) -> dict[str, object]:
        """日志/审计用的精简摘要（不含原文与数值，方便安全落盘）。"""
        return {
            "bundle_id": str(self.bundle_id),
            "schema_version": self.schema_version,
            "intent": self.intent.value,
            "route": self.route.value,
            "probe_reason": self.probe_reason.value,
            "sufficiency": self.sufficiency.value,
            "retrieval_health": self.retrieval_health.value,
            "items": len(self.items),
            "answer_slots": len(self.answer_slots),
            "reason_codes": list(self.reason_codes),
        }


# ---------------------------------------------------------------------------
# 评分校准（ADR-0029 §4 / 方案 §十六：按实际评分路径分别校准）
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ScoreCalibration:
    """一条评分路径的充分性校准（冻结 train/dev 上测定，绑定配置版本）。

    `min_relevant_score`（越高越好：rerank 分 / RRF 分 / lexical 原始分）
    与 `max_relevant_distance`（越低越好：vector 距离）二选一必填——
    没有阈值的"校准"会把非空候选当充分，正是 ADR 禁止的。
    """

    scoring_path: str
    min_relevant_score: float | None = None
    max_relevant_distance: float | None = None
    model: str | None = None  # None = 不绑定模型（lexical/rrf 无模型）
    config_ref: Mapping[str, object] = field(default_factory=dict)
    trained_on: str = ""  # 冻结 split 标识，如 "train/dev@2026-10-05"

    def __post_init__(self) -> None:
        if self.scoring_path not in (PATH_RERANK, PATH_RRF, PATH_LEXICAL, PATH_VECTOR):
            raise ValueError(f"未知评分路径 {self.scoring_path!r}")
        if self.min_relevant_score is None and self.max_relevant_distance is None:
            raise ValueError(
                "校准必须声明阈值（min_relevant_score 或 max_relevant_distance）："
                "没有阈值的校准会把非空候选当充分（ADR-0029 §4）"
            )
        if self.min_relevant_score is not None:
            _finite_float(self.min_relevant_score, "min_relevant_score")
        if self.max_relevant_distance is not None:
            if self.max_relevant_distance < 0:
                raise ValueError("max_relevant_distance 不能为负")
            _finite_float(self.max_relevant_distance, "max_relevant_distance")

    @property
    def ref(self) -> str:
        return f"{self.scoring_path}:{self.model or '-'}:{self.trained_on}"

    def is_relevant(self, score: float) -> bool:
        """该分数是否达到"相关"门槛（按路径的方向比，不跨标度）。"""
        _finite_float(score, "score")
        if self.max_relevant_distance is not None:
            return score <= self.max_relevant_distance
        if self.min_relevant_score is not None:
            return score >= self.min_relevant_score
        raise ValueError("校准未声明阈值（构造时应已被拒绝）：内部状态错误")


class CalibrationRegistry:
    """评分校准注册表（进程内；冻结 train/dev 后由评测管线登记）。

    默认**空表**：没有登记任何校准时，概率证据一律 `score_uncalibrated`
    → `insufficient`。这是 ADR-0029 §4 的要求——在冻结 train/dev 测出
    阈值之前，不允许把"有候选"冒充"证据充分"。
    """

    def __init__(self) -> None:
        self._entries: dict[str, ScoreCalibration] = {}

    def register(self, calibration: ScoreCalibration) -> None:
        self._entries[calibration.ref] = calibration

    def reset(self) -> None:
        self._entries.clear()

    def all(self) -> tuple[ScoreCalibration, ...]:
        return tuple(sorted(self._entries.values(), key=lambda item: item.ref))

    def lookup(
        self,
        path: str,
        *,
        model: str | None = None,
        config_ref: Mapping[str, object] | None = None,
    ) -> ScoreCalibration | None:
        """按实际评分路径 + 模型 + 配置版本找校准。

        `config_ref` 是**子集匹配**：校准登记时绑定的配置项必须与运行时
        一致（换了 rerank 模型/RRF 参数的旧校准不适用）。多个命中时取
        ref 字典序第一个——确定性，不依赖登记顺序。
        """
        runtime = dict(config_ref or {})
        for calibration in self.all():
            if calibration.scoring_path != path:
                continue
            if calibration.model is not None and calibration.model != model:
                continue
            if any(runtime.get(key) != value for key, value in calibration.config_ref.items()):
                continue
            return calibration
        return None


#: 进程级默认注册表（空 = 全部未校准）。评测管线冻结 train/dev 后调用
#: `register_calibration` 登记；测试用独立实例，不依赖全局状态。
DEFAULT_CALIBRATIONS = CalibrationRegistry()


def register_calibration(calibration: ScoreCalibration) -> None:
    DEFAULT_CALIBRATIONS.register(calibration)


def lookup_calibration(
    path: str,
    *,
    model: str | None = None,
    config_ref: Mapping[str, object] | None = None,
    registry: CalibrationRegistry | None = None,
) -> ScoreCalibration | None:
    registry = registry if registry is not None else DEFAULT_CALIBRATIONS
    return registry.lookup(path, model=model, config_ref=config_ref)


# ---------------------------------------------------------------------------
# 评分路径与 item 分数
# ---------------------------------------------------------------------------


def actual_scoring_path(chain: RankingChain | None, channel_runs: Mapping[str, ChannelRun]) -> str:
    """本次请求的**实际**评分路径（ADR-0029 §4：按实际路径分别校准）。

    - rerank 生效 → `rerank`；
    - rerank 降级/未跑 → 看哪几路真贡献了候选：两族都有 = `rrf`，
      只有词法 = `lexical`，只有向量 = `vector`；
    - 没有任何候选 = `none`（合法耗尽，不是故障）。
    """
    if chain is not None and chain.scoring_source == "rerank" and chain.reranked_ids:
        return PATH_RERANK
    lexical = any(_channel_contributed(channel_runs, name) for name in _LEXICAL_CHANNELS)
    vector = any(_channel_contributed(channel_runs, name) for name in _VECTOR_CHANNELS)
    if lexical and vector:
        return PATH_RRF
    if lexical:
        return PATH_LEXICAL
    if vector:
        return PATH_VECTOR
    return PATH_NONE


def _channel_contributed(channel_runs: Mapping[str, ChannelRun], name: str) -> bool:
    run = channel_runs.get(name)
    return run is not None and run.status == "ok" and bool(run.candidates)


def item_path_score(item: EvidenceItem, path: str) -> float | None:
    """item 在给定评分路径下的比较分数（None = 该路径不适用此 item）。

    - rerank：同次 rerank 分（越高越好）；
    - rrf：RRF 分（越高越好）；
    - lexical：词法两路原始分的较大者（用于未校准路径的诊断）；
    - vector：向量两路距离的较小者（cosine 距离，**越低越好**）。
    """
    if path == PATH_RERANK:
        return item.rerank_score
    if path == PATH_RRF:
        return item.rrf_score
    if path == PATH_LEXICAL:
        values = [
            item.channel_scores[name] for name in _LEXICAL_CHANNELS if name in item.channel_scores
        ]
        return max(values) if values else None
    if path == PATH_VECTOR:
        values = [
            item.channel_scores[name] for name in _VECTOR_CHANNELS if name in item.channel_scores
        ]
        return min(values) if values else None
    return None


# ---------------------------------------------------------------------------
# 12 格组合表（ADR-0029 §5）
# ---------------------------------------------------------------------------

COMBINATION_TABLE: Mapping[tuple[RetrievalHealth, Sufficiency], CombinationOutcome] = {
    # normal：合法成功响应（含空包，但必须给状态/原因）
    (RetrievalHealth.NORMAL, Sufficiency.SUFFICIENT): CombinationOutcome.SUCCESS,
    (RetrievalHealth.NORMAL, Sufficiency.INSUFFICIENT): CombinationOutcome.SUCCESS,
    (RetrievalHealth.NORMAL, Sufficiency.CONFLICTING): CombinationOutcome.SUCCESS,
    (RetrievalHealth.NORMAL, Sufficiency.AMBIGUOUS): CombinationOutcome.SUCCESS,
    # degraded：降级路径已校准 / 歧义冲突已可靠成立时仍可是成功响应
    (RetrievalHealth.DEGRADED, Sufficiency.SUFFICIENT): CombinationOutcome.SUCCESS,
    (RetrievalHealth.DEGRADED, Sufficiency.INSUFFICIENT): CombinationOutcome.SUCCESS,
    (RetrievalHealth.DEGRADED, Sufficiency.CONFLICTING): CombinationOutcome.SUCCESS,
    (RetrievalHealth.DEGRADED, Sufficiency.AMBIGUOUS): CombinationOutcome.SUCCESS,
    # failed：只出现在失败诊断；sufficient 是非法组合（不能宣称充分）
    (RetrievalHealth.FAILED, Sufficiency.SUFFICIENT): CombinationOutcome.ILLEGAL,
    (RetrievalHealth.FAILED, Sufficiency.INSUFFICIENT): CombinationOutcome.FAILURE_ONLY,
    (RetrievalHealth.FAILED, Sufficiency.CONFLICTING): CombinationOutcome.FAILURE_ONLY,
    (RetrievalHealth.FAILED, Sufficiency.AMBIGUOUS): CombinationOutcome.FAILURE_ONLY,
}


def combine_axes(health: RetrievalHealth, sufficiency: Sufficiency) -> CombinationOutcome:
    """两轴组合的出口（12 格全枚举，golden 测试逐格钉死）。"""
    return COMBINATION_TABLE[(health, sufficiency)]


def bundle_exit(bundle: EvidenceBundle) -> CombinationOutcome:
    """Bundle 两轴的组合出口（端点据此决定 HTTP 出口：成功响应 vs 失败）。"""
    return combine_axes(bundle.retrieval_health, bundle.sufficiency)


# ---------------------------------------------------------------------------
# 评估输入与判定
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StatementRecheck:
    """Deterministically inspected report rows for the answer's Fact dependencies."""

    document_ids: tuple[uuid.UUID, ...]
    examined_rows: int
    qualified_rows: int
    conflicts: tuple[EvidenceItem, ...] = ()
    incomplete_reason: str | None = None
    clipped_rows: int = 0


@dataclass(frozen=True)
class EvaluationInput:
    """`evaluate` 的全部输入（纯数据；调用方负责装载与水合）。"""

    parsed: ParsedQuery
    outcome: StructuredOutcome
    ranking_hydration: RankingHydration | None = None
    structured_hydration: StructuredHydration | None = None
    chain: RankingChain | None = None
    channel_runs: Mapping[str, ChannelRun] = field(default_factory=dict)
    rrf_total: int = 0  # 截断前候选总数
    rrf_truncated: int = 0
    rerank_requested: int = 0
    rerank_returned: int = 0
    #: rerank 降级诊断（与 RankingRecord 同源；链降级时 chain.reason_code 也有值）。
    rerank_reason_code: str | None = None
    rerank_error: str | None = None
    doc_scope_resolved: bool = True  # 允许文档集解析后是否有可用文档
    manifest_ref: Mapping[str, object] = field(default_factory=dict)
    evaluation_schema_ref: Mapping[str, object] = field(default_factory=dict)
    input_warnings: tuple[str, ...] = ()  # 调用方观察到的缺口提示（如版本绑定方式）
    bundle_id: uuid.UUID | None = None
    calibrations: CalibrationRegistry | None = None
    statement_recheck: StatementRecheck | None = None
    esef_conflicts: tuple[EvidenceItem, ...] = ()
    official_references: OfficialReferenceManifest | None = None
    native_statement: NativeStatementAudit | None = None


def _constraints_view(parsed: ParsedQuery) -> dict[str, object]:
    """Bundle 的 constraints 视图（含解析来源，F-01 可追溯）。"""
    constraints = parsed.constraints
    period = constraints.period
    comparison = parsed.comparison
    return {
        "allowed_doc_ids": sorted(str(doc_id) for doc_id in constraints.allowed_doc_ids),
        "entity_id": str(constraints.entity_id) if constraints.entity_id else None,
        "entity_name": constraints.entity_name,
        "metric_code": constraints.metric_code,
        "scope": constraints.scope.value if constraints.scope else None,
        "currency": constraints.currency,
        "requested_output_unit": parsed.requested_output_unit,
        "unsupported_expression": parsed.unsupported_expression,
        "period_type": period.period_type.value if period and period.period_type else None,
        "period_start": (
            period.period_start.isoformat() if period and period.period_start else None
        ),
        "period_end": period.period_end.isoformat() if period else None,
        "period_precision": period.precision.value if period else None,
        "comparison": (
            {
                "kind": comparison.kind.value,
                "base_period_end": (
                    comparison.base_period.period_end.isoformat()
                    if comparison.base_period
                    else None
                ),
            }
            if comparison
            else None
        ),
        "resolution_sources": {key: value.value for key, value in parsed.sources.items()},
    }


# ---------------------------------------------------------------------------
# item 构造（hydration 产物 → 带类型证据）
# ---------------------------------------------------------------------------


def _fact_item(
    fact_view: ScopedFactView,
    fragment: SourceFragment,
    context_fragments: tuple[SourceFragment, ...] = (),
) -> EvidenceItem:
    """committed fact → evidence item（tier 与 fact_id 互证）。"""
    fact = fact_view.fact
    return EvidenceItem(
        evidence_id=uuid.uuid4(),
        source_type=SourceType.FACT,
        source_fragments=(fragment, *context_fragments),
        value=fact.value,
        unit=fact.unit,
        scale=fact.scale,
        currency=fact.currency,
        value_source_tier=ValueSourceTier.COMMITTED_FACT,
        fact_id=fact.fact_id,
        entity_id=fact.entity_id,
        metric_code=fact.metric_code,
        scope=fact.scope,
        period_type=fact.period_type,
        period_start=fact.period_start,
        period_end=fact.period_end,
        xbrl_agreement=fact.xbrl_agreement,
        label=fact.label,
    )


def _calc_item(numeric: NumericSlot, fragments: tuple, parsed: ParsedQuery) -> EvidenceItem:
    """确定性计算 → evidence item（公式 + 全部输入 + 全部输入来源片段）。

    Calc 可涉及多个文档：`fragments` 是**全部输入 fact** 的来源，不能用
    一个虚构的单来源覆盖（ADR-0029 §2）。unit/scale/currency 口径由
    结构化层定稿（`_calc_slot` 的 ratio / `_growth_slot` 的 delta 口径），
    本层不二次裁量。
    """
    constraints = parsed.constraints
    period = constraints.period if parsed.comparison is None or parsed.a_share_annual_yoy else None
    return EvidenceItem(
        evidence_id=uuid.uuid4(),
        source_type=SourceType.CALC,
        source_fragments=fragments,
        value=numeric.value,
        unit=numeric.unit,
        scale=numeric.scale,
        currency=numeric.currency,
        value_source_tier=ValueSourceTier.DETERMINISTIC_CALC,
        calc_formula=numeric.calc_formula,
        input_fact_ids=tuple(numeric.input_fact_ids),
        entity_id=constraints.entity_id if period else None,
        metric_code=constraints.metric_code if period else None,
        scope=constraints.scope.value if period and constraints.scope else None,
        period_type=period.period_type.value if period and period.period_type else None,
        period_start=period.period_start if period else None,
        period_end=period.period_end if period else None,
    )


def _narrative_item(hydrated: HydratedNarrative) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=uuid.uuid4(),
        source_type=SourceType.NARRATIVE,
        source_fragments=(hydrated.fragment, *hydrated.context_fragments),
        pre_rerank_rank=hydrated.pre_rerank_rank,
        final_rank=hydrated.final_rank,
        rrf_score=hydrated.rrf_score,
        rerank_score=hydrated.rerank_score,
        scoring_source=hydrated.scoring_source,
        channel_ranks=dict(hydrated.channel_ranks),
        channel_scores=dict(hydrated.channel_scores),
    )


def _cell_locator_str(cell: NumericCell) -> str:
    """答案格的稳定定位符（表序号 + 原始行列；跨重建可寻址，§十八）。"""
    locator = cell.locator
    if locator.table_ordinal is None or locator.row_idx is None or locator.col_idx is None:
        raise ValueError(f"答案格 {cell.cell_id} 缺稳定坐标（table_ordinal/row/col）")
    return f"table#{locator.table_ordinal}@r{locator.row_idx}c{locator.col_idx}"


# 列头期间文字（F-10/R-01/R-02）：完整日期、英文日期、年月范围、季度/
# 半年词与年度语义。只标年份的列头无法证明子年度期间；解析不出完整期间
# 的列头不给数值资格——不拿全年值回答季度题，也不把认不出的日期降级成
# 年份匹配（真实财年日期被当年末是错、拒绝正确非 12 月财年期末也是错）。
_HEADER_DATE_RE = re.compile(
    r"((?:19|20)\d{2})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})(?!\d)(?!\s*月)\s*日?"
)
_HEADER_EN_DATE_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+"
    r"(\d{1,2})(?:st|nd|rd|th)?\s*,?\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_HEADER_MONTH_RANGE_RE = MONTH_RANGE_RE  # 保留历史探针入口，实际识别与问句同源
_HEADER_RANGE_SEPARATOR_RE = re.compile(r"\s*(?:至|到|—|–|~|～|-|to|through)\s*", re.IGNORECASE)
_HEADER_START_LABEL_RE = re.compile(
    r"(?:起始(?:日期)?|开始(?:日期)?|期初|start(?:\s*date)?)\s*[:：]?\s*$", re.IGNORECASE
)
_HEADER_END_LABEL_RE = re.compile(
    r"\s*(?:结束(?:日期)?|截止(?:日期)?|期末|end(?:\s*date)?)\s*[:：]?\s*", re.IGNORECASE
)
_HEADER_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_BALANCE_DATE_PREFIX_RE = re.compile(
    r"(?:at|as\s+of)\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    r"[a-z]*\.?\s+\d{1,2}\s*,?",
    re.IGNORECASE,
)
_HEADER_CALENDAR_ANNUAL_RE = re.compile(r"年度|全年|年报|calendar\s*year", re.IGNORECASE)
_HEADER_YEAR_ENDED_RE = re.compile(r"\b(?:fiscal\s+)?years?\s+ended\b", re.IGNORECASE)
_PDF_ANNUAL_CAPTION = re.compile(r"(?:for the )?(?:fiscal )?years? ended", re.IGNORECASE)
_PDF_MONTH_DAY = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r" \d{1,2},"
)
_PDF_SHARED_YEAR_END = re.compile(
    rf"{_PDF_ANNUAL_CAPTION.pattern} ({_PDF_MONTH_DAY}) ((?:19|20)\d{{2}}"
    r"(?:, (?:19|20)\d{2})*,? and (?:19|20)\d{2})",
    re.IGNORECASE,
)
_PDF_YEAR_END_PREFIX = re.compile(_PDF_MONTH_DAY, re.IGNORECASE)
_PDF_YEAR = r"(?:19|20)\d{2}"
_PDF_DATE = rf"{_PDF_MONTH_DAY} {_PDF_YEAR}"
_PDF_FISCAL_DATES = rf"{_PDF_DATE}(?:, {_PDF_DATE})*,? and {_PDF_DATE}"
_PDF_FISCAL_HEADING = "For the Fiscal Years Ended"
_PDF_FISCAL_CAPTION = re.compile(
    rf"(?:for the )?fiscal years ended ({_PDF_FISCAL_DATES})", re.IGNORECASE
)
_PDF_FISCAL_CONTINUATION = re.compile(rf"and {_PDF_DATE}", re.IGNORECASE)
_PDF_FISCAL_WEEK_NOTE = re.compile(
    rf"\bfiscal years ({_PDF_YEAR}(?:, {_PDF_YEAR})*,? and {_PDF_YEAR}) ended on "
    rf"({_PDF_FISCAL_DATES}), respectively, with each year including (52|53) weeks\.",
    re.IGNORECASE,
)
_PDF_STATEMENT_TITLE = re.compile(r"(?:consolidated )?(?:statements? of |balance sheets?\b)")
_HEADER_FY_RE = re.compile(r"(?<![A-Za-z])(?:fy|fiscal\s*year)\s*(?:19|20)\d{2}", re.IGNORECASE)
# 形似日期但本模块不认识：日在前数字日期（25/01/2026）、有月份名却解析
# 失败。遇到它们显式缺口，不退化为年份匹配（R-02）。
_HEADER_UNPARSED_DATE_RE = re.compile(
    r"(?<!\d)\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{2,4}(?!\d)"
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
    re.IGNORECASE,
)
_EN_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def _header_text(header_path: Sequence[str]) -> str:
    return " ".join(level for level in header_path if level)


def _header_date_tokens(
    header_path: Sequence[str],
) -> tuple[tuple[tuple[date, int, int], ...], bool]:
    """保留日期原始位置、顺序和非法状态，关系验证不能用 min/max 猜。"""
    text = _header_text(header_path)
    tokens: list[tuple[date, int, int]] = []
    invalid = has_unparsed_full_date(text)
    for match in _HEADER_DATE_RE.finditer(text):
        year, month, day = (int(part) for part in match.groups())
        try:
            tokens.append((date(year, month, day), match.start(), match.end()))
        except ValueError:
            invalid = True
    for match in _HEADER_EN_DATE_RE.finditer(text):
        month = _EN_MONTHS[match.group(1).lower()]
        try:
            tokens.append(
                (date(int(match.group(3)), month, int(match.group(2))), match.start(), match.end())
            )
        except ValueError:
            invalid = True
    return tuple(sorted(tokens, key=lambda token: token[1])), invalid


def _header_date_status(header_path: Sequence[str]) -> tuple[tuple[date, ...], bool]:
    """兼容日期读取；身份判断同时保留非法日期状态。"""
    tokens, invalid = _header_date_tokens(header_path)
    return tuple(token[0] for token in tokens), invalid


def _header_dates(header_path: Sequence[str]) -> tuple[date, ...]:
    """兼容日期读取入口；数值资格判断同时检查非法日期状态。"""
    return _header_date_status(header_path)[0]


def _header_years(header_path: Sequence[str]) -> tuple[int, ...]:
    years: list[int] = []
    for match in _HEADER_YEAR_RE.finditer(_header_text(header_path)):
        year = int(match.group(0))
        if year not in years:
            years.append(year)
    return tuple(years)


def _month_span(year: int, first_month: int, last_month: int) -> tuple[date, date]:
    return (
        date(year, first_month, 1),
        date(year, last_month, last_day_of_month(year, last_month)),
    )


def _header_period(header_path: Sequence[str]) -> tuple[date | None, date] | None:
    """列头期间身份 `(start, end)`；解析不出返回 None（end 恒有值）。

    完整日期区间优先于年份/财年及季度标签；没有明确区间时识别年月范围、
    累计季度、独立季度和半年。单日期不能证明 52/53 周财年起点；
    仅明确的公历年末年度列可确认 1 月 1 日，其他单日期返回 `(None, end)`。

    年度/季度/半年语义让"同一期末不同起点"的错配可判：全年列回答第四
    季度或下半年会被起点核对拦下（R-01）。
    """
    text = _header_text(header_path)
    if not text:
        return None
    tokens, invalid = _header_date_tokens(header_path)
    if invalid:
        return None
    dates = tuple(dict.fromkeys(token[0] for token in tokens))
    year_match = _HEADER_YEAR_RE.search(text)
    year = int(year_match.group(0)) if year_match else None

    label_span: tuple[date, date] | None = None
    if has_month_range_period(text):
        months = month_range_months(text)
        if year is None or months is None:
            return None
        label_span = _month_span(year, *months)
    if has_sub_annual_period(text):
        months = sub_annual_months(text)
        if months is None or year is None:
            return None
        span = _month_span(year, *months)
        if label_span is not None and label_span != span:
            return None
        label_span = span

    if len(dates) >= 2:
        if len(dates) != 2:
            return None
        pairs: set[tuple[date, date]] = set()
        for first_token, last_token in pairwise(tokens):
            start, start_pos, start_end = first_token
            end, end_pos, _end_end = last_token
            if start == end:
                continue  # 重复日期不添加新端点
            between = text[start_end:end_pos]
            if _HEADER_RANGE_SEPARATOR_RE.fullmatch(between) or (
                _HEADER_START_LABEL_RE.search(text[:start_pos])
                and _HEADER_END_LABEL_RE.fullmatch(between)
            ):
                pairs.add((start, end))
        if len(pairs) != 1:
            return None
        exact_span = next(iter(pairs))
        if exact_span[0] > exact_span[1]:
            return None
        # FY 季号的公历偏移不可推定，使用已明确的实际起止；公历标签若与
        # 完整日期互斥，则不能选一个身份覆盖另一个。
        if label_span is not None and label_span != exact_span and not _HEADER_FY_RE.search(text):
            return None
        return exact_span
    if label_span is not None:
        return label_span if not dates or dates[0] == label_span[1] else None

    if not dates:
        return None
    end = max(dates)
    if _HEADER_CALENDAR_ANNUAL_RE.search(text) and (end.month, end.day) == (12, 31):
        return date(end.year, 1, 1), end
    return None, end


def _is_full_year_window(period: PeriodWindow) -> bool:
    """请求窗是否整年（1月1日~12月31日；起点未约束时只要求期末为年末）。"""
    end = period.period_end
    if (end.month, end.day) != (12, 31):
        return False
    start = period.period_start
    return start is None or start == date(end.year, 1, 1)


def _cell_matches_requested_period(
    cell: NumericCell, period: PeriodWindow
) -> tuple[bool, str | None]:
    """答案格的期间身份核对（F-10/R-01：全年值不得回答季度题）。

    - 列头可解析出完整期间：**期末与起点都**必须与请求窗一致（起点未
      约束的请求只核对期末）——年度列头（起期 1-1）回答第四季度/下半年
      （起点 10-1/7-1）会被拦下；
    - 列头只有年份：请求必须是整年窗；
    - 列头有形似日期却解析不出的文本：显式缺口，**不按年份降级匹配**
      （R-02：真实财年日期不是公历年末）。
    """
    if _header_date_status(cell.header_path)[1]:
        return False, "列头含非法完整日期，期间身份无法确认（不按年份降级匹配）"
    span = _header_period(cell.header_path)
    if span is not None:
        header_start, header_end = span
        if period.period_end != header_end:
            return False, (
                f"列头期间止于 {header_end.isoformat()}，与请求期末 "
                f"{period.period_end.isoformat()} 不一致"
            )
        if period.period_start is not None and period.period_start != header_start:
            start_text = (
                header_start.isoformat() if header_start is not None else "未标注（无法确认）"
            )
            return False, (
                f"列头期间 [{start_text}, {header_end.isoformat()}] 与请求期间 "
                f"[{period.period_start.isoformat()}, {period.period_end.isoformat()}] 不一致"
            )
        return True, None
    text = _header_text(cell.header_path)
    if _header_dates(cell.header_path):
        return False, "列头完整日期与期间标签无法建立一致窗口，期间身份无法确认"
    if has_month_range_period(text):
        return False, "列头月份区间无法确定（不按年份降级匹配）"
    if has_sub_annual_period(text):
        return False, "列头子年度期间无法确定（不按年份降级匹配）"
    if _HEADER_UNPARSED_DATE_RE.search(text):
        return False, (
            "列头含无法解析的日期文本（既不是年在先也不是可识别英文日期）："
            "不按年份降级匹配，期间身份无法确认"
        )
    years = _header_years(cell.header_path)
    if not years:
        return False, "列头没有期间信息（无年份/日期可核对）"
    if period.period_end.year not in years:
        return False, f"列头年份 {list(years)} 与请求年度 {period.period_end.year} 不一致"
    if not _is_full_year_window(period):
        return False, (
            f"列头仅标年份（{period.period_end.year}），"
            "无法确认请求的子年度期间（不拿全年值回答期间题）"
        )
    return True, None


def _table_identity_gap(
    hydrated: HydratedTable, parsed: ParsedQuery, *, inline_metric_verified: bool = False
) -> str | None:
    """table 行证据的身份门（F-10/R-03：确定性可验的先验，不过不授予资格）。

    对**已约束**的维度区分三态——匹配、不符、无法确认：

    - **币种**：请求钉了币种而表级 currency 缺失 = 无法确认（不能证明
      该金额属于请求币种）；两边都有但不符 = 不符；
    - **指标**：请求指标可解析（metric_dict）而行标签解析不出 = 无法
      确认（排名分数不能替代尚未证明的指标身份）；都解析出但不符 = 不符。

    无法确认与不符同样不授予数值资格：保留引文、给缺口、返回 insufficient。
    未绑定来源发行人的普通表格行不从问句补主体；已核实的来源绑定
    不能与请求主体冲突。合并口径的进一步复核由原件标题提供。
    """
    constraints = parsed.constraints
    if (
        hydrated.source_entity_id is not None
        and constraints.entity_id is not None
        and hydrated.source_entity_id != constraints.entity_id
    ):
        return "ENTITY_MISMATCH：报表发行人与已确定的请求主体不符"
    if constraints.currency:
        if hydrated.currency is None:
            return f"UNIT_UNRESOLVED：表级 currency 缺失，无法确认请求币种 {constraints.currency}"
        if hydrated.currency != constraints.currency:
            return (
                f"UNIT_UNRESOLVED：表级币种 {hydrated.currency} "
                f"与请求币种 {constraints.currency} 不一致"
            )
    if constraints.metric_code and not inline_metric_verified:
        metric = by_code(constraints.metric_code)
        if metric is not None:
            label_metric = match_metric(hydrated.row_label or "") if hydrated.row_label else None
            if label_metric is None:
                return (
                    f"MISSING_METRIC：行标签 {hydrated.row_label!r} 无法解析为已知指标："
                    f"不能确认它属于请求指标 {metric.code}"
                )
            if label_metric.code != metric.code:
                return (
                    f"MISSING_METRIC：行标签解析为指标 {label_metric.code}，"
                    f"与请求指标 {metric.code} 不一致"
                )
    return None


def _numeric_caliber_gap(hydrated: HydratedTable) -> str | None:
    """数值口径完整性（R-07：缺 unit/scale 不授予数值资格）。

    源表 unit/scale 可空是正常数据形态；把它当"有数值"交付会得到无法
    解释的单位，或让评价层为凑槽抛内部构造错误。缺口径 → 显式缺口、
    保留引文、insufficient——不补猜 scale、不给空单位。
    """
    if hydrated.scale is None:
        return "UNIT_UNRESOLVED：表级 scale 缺失，数值口径不完整"
    if hydrated.scale <= 0:
        return f"UNIT_UNRESOLVED：表级 scale 非法（{hydrated.scale}）"
    if hydrated.unit is None or not hydrated.unit.strip():
        return "UNIT_UNRESOLVED：表级 unit 缺失，数值无单位可解释"
    return None


def _consecutive_annual_spans(cells: Sequence[NumericCell]) -> dict[int, date]:
    """Use the preceding annual column's explicit end to establish the start."""
    annual: dict[date, int] = {}
    for cell in cells:
        if not _HEADER_YEAR_ENDED_RE.search(_header_text(cell.header_path)):
            continue
        dates, invalid = _header_date_status(cell.header_path)
        if invalid or len(dates) != 1 or dates[0] in annual:
            return {}
        annual[dates[0]] = cell.col_idx
    starts = {}
    for prior, end in pairwise(sorted(annual)):
        if prior.year == end.year - 1 and (prior.month, prior.day) == (end.month, end.day):
            starts[annual[end]] = prior + timedelta(days=1)
    return starts


def _pdf_annual_date_headers(
    table: HydratedTable, cells: Sequence[NumericCell]
) -> tuple[Sequence[NumericCell], tuple[SourceFragment, ...]]:
    """Bind annual dates from the original statement heading to its same-page year columns."""
    if not table.table_title or len(cells) < 2 or any(c.inline_period for c in cells):
        return cells, ()
    ordered = sorted(cells, key=lambda cell: cell.col_idx)
    years = tuple(_header_text(cell.header_path) for cell in ordered)
    if len(set(years)) != len(years) or not all(_HEADER_YEAR_RE.fullmatch(y) for y in years):
        return cells, ()
    lines = [
        (" ".join(f.quote.split()), bounds, f)
        for f in table.pdf_heading_fragments
        if (bounds := f.locators[0].bbox) is not None
    ]
    title = " ".join(table.table_title.casefold().split())
    titles = [
        (bounds, fragment)
        for label, bounds, fragment in lines
        if label.casefold() == title
        or (
            (title.endswith("statement of income") or title.endswith("statements of income"))
            and label.casefold() == f"{title} (loss)"
        )
    ]
    if len(titles) != 1:
        return cells, ()
    title_box, title_fragment = titles[0]
    # Adjacent native glyph boxes may overlap slightly even on separate baselines.
    band = [(s, b, f) for s, b, f in lines if b[1] >= title_box[3] - 2]
    year_lines = []
    for cell, year in zip(ordered, years, strict=True):
        box = cell.locator.bbox
        if box is None:
            return cells, ()
        matching = [
            (bounds, fragment)
            for label, bounds, fragment in band
            if label == year and box[0] - 1 <= (bounds[0] + bounds[2]) / 2 <= box[2] + 1
        ]
        if len(matching) != 1:
            return cells, ()
        year_lines.append(matching[0])
    year_top = min(bounds[1] for bounds, _ in year_lines)
    year_bottom = max(bounds[3] for bounds, _ in year_lines)
    if max(bounds[1] for bounds, _ in year_lines) - year_top > 2:
        return cells, ()
    if any(_PDF_STATEMENT_TITLE.match(s.casefold()) for s, b, _ in band if b[1] < year_bottom):
        return cells, ()
    captions = [(s, b, f) for s, b, f in band if b[3] <= year_top and _PDF_ANNUAL_CAPTION.match(s)]
    if len(captions) != 1:
        return cells, ()
    caption, caption_bounds, caption_fragment = captions[0]
    proof = [title_fragment, caption_fragment, *(f for _, f in year_lines)]
    # A changing fiscal end can be written as a list of full dates over two lines.
    continuations = [
        (label, fragment)
        for label, bounds, fragment in band
        if _PDF_FISCAL_CONTINUATION.fullmatch(label)
        and 0 <= bounds[1] - caption_bounds[3] <= 4
        and bounds[3] <= year_top
        and caption_bounds[0] <= bounds[0] < bounds[2] <= caption_bounds[2]
    ]
    fiscal_caption = _PDF_FISCAL_CAPTION.fullmatch(caption)
    if fiscal_caption is None and len(continuations) == 1:
        label, continuation = continuations[0]
        fiscal_caption = _PDF_FISCAL_CAPTION.fullmatch(f"{caption} {label}")
        if fiscal_caption is not None:
            proof.insert(2, continuation)
    if fiscal_caption is not None:
        dates, invalid = _header_date_status((fiscal_caption[1],))
        if invalid or tuple(str(end.year) for end in dates) != years:
            return cells, ()
        return (
            tuple(
                replace(cell, header_path=(_PDF_FISCAL_HEADING, end.isoformat()))
                for cell, end in zip(ordered, dates, strict=True)
            ),
            tuple(proof),
        )
    shared = _PDF_SHARED_YEAR_END.fullmatch(caption)
    if shared is not None:
        if tuple(_HEADER_YEAR_RE.findall(shared[2])) != years or any(
            _PDF_YEAR_END_PREFIX.fullmatch(s)
            for s, b, _ in band
            if caption_bounds[3] <= b[1] < year_bottom
        ):
            return cells, ()
        prefixes = [shared[1]] * len(years)
    elif _PDF_ANNUAL_CAPTION.fullmatch(caption):
        prefixes = []
        for year_bounds, _ in year_lines:
            center = (year_bounds[0] + year_bounds[2]) / 2
            matches = [
                (label, fragment)
                for label, bounds, fragment in band
                if _PDF_YEAR_END_PREFIX.fullmatch(label)
                and bounds[0] < center < bounds[2]
                and bounds[1] >= caption_bounds[3]
                and abs(year_bounds[1] - bounds[3]) <= 4
            ]
            if len(matches) != 1:
                return cells, ()
            label, fragment = matches[0]
            if fragment in proof:
                return cells, ()
            prefixes.append(label)
            proof.append(fragment)
    else:
        return cells, ()
    dated = [
        replace(cell, header_path=("For the Year Ended", prefix, year))
        for cell, prefix, year in zip(ordered, prefixes, years, strict=True)
    ]
    if any(_header_period(cell.header_path) is None for cell in dated):
        return cells, ()
    return dated, tuple(proof)


def _pdf_fiscal_week_starts(
    table: HydratedTable, cells: Sequence[NumericCell]
) -> tuple[dict[int, date], tuple[SourceFragment, ...]]:
    """Require an explicit week count for the same dates as the qualified statement."""
    ends = tuple(date.fromisoformat(cell.header_path[1]) for cell in cells)
    matches: list[tuple[int, tuple[SourceFragment, ...]]] = []
    for block in table.pdf_fiscal_note_blocks:
        text = " ".join(" ".join(line.quote.split()) for line in block)
        for match in _PDF_FISCAL_WEEK_NOTE.finditer(text):
            dates, invalid = _header_date_status((match[2],))
            if (
                invalid
                or dates != ends
                or tuple(_HEADER_YEAR_RE.findall(match[1])) != tuple(str(end.year) for end in ends)
            ):
                continue
            offset = 0
            proof = []
            for line in block:
                line_end = offset + len(" ".join(line.quote.split()))
                if offset < match.end() and line_end > match.start():
                    proof.append(line)
                offset = line_end + 1
            matches.append((int(match[3]), tuple(proof)))
    if len(matches) != 1:
        return {}, ()
    weeks, fragments = matches[0]
    delta = timedelta(weeks=weeks)
    if any(later - prior != delta for prior, later in pairwise(sorted(ends))):
        return {}, ()
    return (
        {
            cell.col_idx: end - delta + timedelta(days=1)
            for cell, end in zip(cells, ends, strict=True)
        },
        fragments,
    )


def _balance_date_headers(
    table: HydratedTable, cells: Sequence[NumericCell]
) -> tuple[NumericCell, ...]:
    """Combine adjacent PDF header levels only where their source geometry binds the column."""
    headers = [
        (fragment.quote.strip(), locator)
        for fragment in table.context_fragments
        for locator in fragment.locators
        if locator.table_ordinal == table.table_ordinal
        and locator.page_no is not None
        and locator.row_idx is not None
        and locator.bbox is not None
    ]
    prefixes = [(label, loc) for label, loc in headers if _BALANCE_DATE_PREFIX_RE.fullmatch(label)]
    if not prefixes:
        return tuple(cells)
    result = []
    for cell in cells:
        year = _header_text(cell.header_path)
        bounds = cell.locator.bbox
        if cell.inline_period is not None or not _HEADER_YEAR_RE.fullmatch(year) or not bounds:
            result.append(cell)
            continue
        center = (bounds[0] + bounds[2]) / 2
        paths = set()
        for label, header in headers:
            if (
                label != year
                or header.page_no != cell.locator.page_no
                or header.row_idx is None
                or header.row_idx >= cell.row_idx
                or header.bbox is None
                or not header.bbox[0] <= center <= header.bbox[2]
                or header.bbox[3] > bounds[1]
            ):
                continue
            for prefix, parent in prefixes:
                if (
                    parent.page_no == header.page_no
                    and parent.row_idx == header.row_idx - 1
                    and parent.bbox is not None
                    and parent.bbox[0] <= header.bbox[0]
                    and parent.bbox[2] >= header.bbox[2]
                    and parent.bbox[3] <= header.bbox[1]
                    and _header_period((prefix, year)) is not None
                ):
                    paths.add((prefix, year))
        result.append(replace(cell, header_path=paths.pop()) if len(paths) == 1 else cell)
    return tuple(result)


def _select_answer_cell(
    numeric_cells: Sequence[NumericCell],
    parsed: ParsedQuery,
    *,
    annual_starts: Mapping[int, date] | None = None,
    verify_statement: bool = False,
    inline_period_verified: bool = False,
) -> tuple[NumericCell | None, str | None]:
    """从 table row 的数值格里选**唯一**答案格（确定性规则，不猜）。

    规则：只考虑读到了 `value_num` 的格；请求带期间窗时，只保留期间身份
    与请求窗一致的格（完整日期优先，年份列头仅限整年窗——F-10）。恰好
    一格 → 答案格；零格 → 缺口（附未匹配原因）；多格 →
    `numeric_cell_ambiguous`——不擅自替调用方选期间。
    """
    if parsed.sources.get("period") is ResolutionSource.AMBIGUOUS:
        return None, "PERIOD_UNRESOLVED：请求期间无法确定，请先澄清"
    valued = [cell for cell in numeric_cells if cell.value is not None]
    if not valued:
        return None, "SOURCE_CELL_MISSING：table row 无数值可读格（value_num 为空）"
    period = parsed.constraints.period
    if period is None:
        if len(valued) == 1:
            return valued[0], None
        return None, f"MULTIPLE_VALUES：{REASON_NUMERIC_CELL_AMBIGUOUS}"
    matched: list[NumericCell] = []
    reasons: list[str] = []
    for cell in valued:
        ok, gap = _cell_matches_requested_period(cell, period)
        header_span = _header_period(cell.header_path)
        if (
            inline_period_verified
            and header_span == (None, period.period_end)
            and not _header_date_status(cell.header_path)[1]
        ):
            # A complete same-filing context can supply the start omitted from the visible header.
            ok, gap = True, None
        bare_year = (
            verify_statement
            and header_span is None
            and _header_years(cell.header_path) == (period.period_end.year,)
        )
        if bare_year and _HEADER_YEAR_RE.fullmatch(_header_text(cell.header_path)):
            ok = cell.inline_period == (period.period_start, period.period_end)
            gap = None if ok else "年份列头缺少与请求期间一致的原格 XBRL 上下文"
        elif verify_statement and (
            (bare_year and ok)
            or (
                cell.inline_period is not None
                and cell.inline_period != (period.period_start, period.period_end)
            )
        ):
            reasons.append("原格期间与请求期间不一致或无法核实")
            continue
        if ok or (
            annual_starts
            and period.period_start is not None
            and annual_starts.get(cell.col_idx) == period.period_start
            and _header_dates(cell.header_path) == (period.period_end,)
            and _header_period(cell.header_path) == (None, period.period_end)
        ):
            matched.append(cell)
        elif gap:
            reasons.append(gap)
    if len(matched) == 1:
        return matched[0], None
    if not matched:
        detail = "；".join(reasons) if reasons else "无列头期间可核对"
        return (
            None,
            f"PERIOD_UNRESOLVED：table row 没有期间 {period.period_end.isoformat()} "
            f"的数值格（{detail}）",
        )
    return None, f"MULTIPLE_VALUES：{REASON_NUMERIC_CELL_AMBIGUOUS}"


def qualify_table_item(
    hydrated: HydratedTable,
    parsed: ParsedQuery,
    *,
    verify_statement: bool = False,
    required_inline_concept: InlineConceptIdentity | None = None,
) -> tuple[EvidenceItem, str | None]:
    """table row → evidence item（身份门 + 口径门 + 期间核对都过才绑数值格）。"""
    numeric_cell: NumericCell | None = None
    gap: str | None = None
    scope = None
    metric = None
    period = parsed.constraints.period
    annual_starts: dict[int, date] = {}
    period_fragments: tuple[SourceFragment, ...] = ()
    requested_code = parsed.constraints.metric_code
    revenue_bound = (
        verify_statement and requested_code == "total_revenue" and hydrated.total_revenue_proven
    )
    eps_bound = requested_code in EPS_METRICS and requested_code == hydrated.eps_metric
    eps_row = (
        requested_code in EPS_METRICS
        or hydrated.eps_metric is not None
        or short_eps_metric(hydrated.row_label or "") is not None
    )
    unit, scale = hydrated.unit, hydrated.scale
    if hydrated.kind == "row":
        tagged_cells: tuple[NumericCell, ...] = ()
        if required_inline_concept is not None and verify_statement and period is not None:
            tagged_cells = tuple(
                cell
                for cell in hydrated.statement_cells or ()
                if cell.inline_concept == required_inline_concept
                and cell.inline_period == (period.period_start, period.period_end)
            )
        metric_proven = bool(tagged_cells) or eps_bound or revenue_bound
        gap = _table_identity_gap(hydrated, parsed, inline_metric_verified=metric_proven)
        if eps_row:
            if not eps_bound or not verify_statement:
                gap = "MISSING_METRIC：原格与每股收益指标的归属未获验证"
            elif not hydrated.eps_unit_proven:
                gap = "UNIT_UNRESOLVED：原报表缺少可核实的每股金额倍率声明"
        if required_inline_concept is not None and not tagged_cells:
            gap = "MISSING_METRIC：源格缺少同版事实的 iXBRL 概念、主体或期间绑定"
        if gap is None and verify_statement:
            scope = detect_scope(hydrated.table_title)
            metric = (
                by_code(parsed.constraints.metric_code or "")
                if metric_proven
                else match_metric(hydrated.row_label or "")
            )
            if scope is None or (
                parsed.constraints.scope is not None and scope != parsed.constraints.scope
            ):
                gap = "SCOPE_UNRESOLVED：原表标题不足以核实所请求的报表口径"
            elif not parsed.constraints.metric_code or metric is None or metric.is_computed:
                gap = "MISSING_METRIC：原表行标签不足以确认可直接读取的请求指标"
            elif metric.statement != hydrated.statement_kind or (
                not metric_proven and not matches_statement_label(metric, hydrated.row_label or "")
            ):
                gap = "TABLE_STRUCTURE_UNCERTAIN：原表类型或完整行标签与所请求指标不符"
            elif (
                period is None
                or period.period_type != metric.period_type
                or (metric.period_type.value != "point_in_time" and period.period_start is None)
            ):
                gap = "PERIOD_UNRESOLVED：请求期间未完整确定或期间类型与指标不符"
        if gap is None:
            cells: Sequence[NumericCell] = tagged_cells or (
                hydrated.statement_cells
                if verify_statement and hydrated.statement_cells is not None
                else hydrated.numeric_cells
            )
            if (
                verify_statement
                and metric is not None
                and metric.period_type.value == "point_in_time"
            ):
                cells = _balance_date_headers(hydrated, cells)
            if verify_statement and period and period.period_start is not None:
                cells, period_fragments = _pdf_annual_date_headers(hydrated, cells)
                if period_fragments and cells[0].header_path[0] == _PDF_FISCAL_HEADING:
                    annual_starts, note_proof = _pdf_fiscal_week_starts(hydrated, cells)
                    period_fragments += note_proof
                else:
                    annual_starts = _consecutive_annual_spans(cells)
            numeric_cell, gap = _select_answer_cell(
                cells,
                parsed,
                annual_starts=annual_starts,
                verify_statement=verify_statement,
                inline_period_verified=bool(tagged_cells),
            )
        if numeric_cell is not None:
            # R-07：先验数值口径再授予资格——缺 unit/scale 是可空源数据的
            # 常态，不是"缺个单位也能交付"，更不是让 _slot_of 抛内部错误。
            if eps_bound:
                unit, scale = "per_share", 1
            elif (caliber_gap := _numeric_caliber_gap(hydrated)) is not None:
                numeric_cell, gap = None, caliber_gap
    # 期间身份从**列头原文**建立（F-10：Table item 也要带可机读期间字段，
    # 只带请求窗不能证明答案格本身属于该期间）。
    span = _header_period(numeric_cell.header_path) if numeric_cell is not None else None
    if numeric_cell is not None and verify_statement and (span is None or tagged_cells):
        span = numeric_cell.inline_period
    if span is None and numeric_cell is not None:
        years = _header_years(numeric_cell.header_path)
        if len(years) == 1:
            span = _month_span(years[0], 1, 12)
    period_start = span[0] if span else None
    period_end = span[1] if span else None
    if numeric_cell is not None and period_start is None:
        period_start = annual_starts.get(numeric_cell.col_idx)
    if (
        verify_statement
        and numeric_cell is not None
        and metric is not None
        and metric.period_type.value == "point_in_time"
    ):
        period_start = None
    if numeric_cell is None:
        period_fragments = ()
    return (
        EvidenceItem(
            evidence_id=uuid.uuid4(),
            source_type=SourceType.TABLE,
            source_fragments=(
                hydrated.fragment,
                *period_fragments,
                *(f for f in hydrated.context_fragments if f not in period_fragments),
            ),
            value=numeric_cell.value if numeric_cell is not None else None,
            unit=unit if unit and unit.strip() else None,
            scale=scale if scale is not None and scale > 0 else None,
            currency=hydrated.currency,
            value_source_tier=ValueSourceTier.TABLE_CELL if numeric_cell is not None else None,
            numeric_cell_locator=_cell_locator_str(numeric_cell) if numeric_cell else None,
            table_kind=hydrated.kind,
            entity_id=hydrated.source_entity_id if numeric_cell is not None else None,
            metric_code=metric.code if numeric_cell is not None and metric else None,
            scope=scope.value if numeric_cell is not None and scope else None,
            period_type=(
                period.period_type.value
                if verify_statement and numeric_cell is not None and period and period.period_type
                else None
            ),
            period_start=period_start,
            period_end=period_end,
            pre_rerank_rank=hydrated.pre_rerank_rank,
            final_rank=hydrated.final_rank,
            rrf_score=hydrated.rrf_score,
            rerank_score=hydrated.rerank_score,
            scoring_source=hydrated.scoring_source,
            channel_ranks=dict(hydrated.channel_ranks),
            channel_scores=dict(hydrated.channel_scores),
        ),
        gap,
    )


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------


def _probe_reason_state(reason: ProbeReason) -> Sufficiency | None:
    """探针原因 → 充分性方向（None = 留给子需求判定）。"""
    if reason in (
        ProbeReason.AMBIGUOUS_IDENTITY,
        ProbeReason.MISSING_ENTITY,
        ProbeReason.UNSUPPORTED_OPERATOR,
    ):
        return Sufficiency.AMBIGUOUS
    if reason is ProbeReason.CONFLICTING_VALUES:
        return Sufficiency.CONFLICTING
    return None


def _requirements_for(outcome: StructuredOutcome) -> list[Requirement]:
    """按路由通道拆必需子需求（充分性按全部必需子需求判断）。"""
    route = outcome.channel
    if route is RouteChannel.FACTS:
        return [
            Requirement(RequirementKind.NUMERIC_VALUE, "committed_fact 唯一且在允许范围内", False)
        ]
    if route is RouteChannel.CALCULATION:
        return [
            Requirement(RequirementKind.CALC_INPUTS, "calc 全部输入身份完整、可水合", False),
            Requirement(RequirementKind.NUMERIC_VALUE, "deterministic_calc 输出", False),
        ]
    if route is RouteChannel.TABLE_FALLBACK:
        return [Requirement(RequirementKind.NUMERIC_VALUE, "table_cell 唯一答案格", False)]
    if route in (RouteChannel.TEXT_RETRIEVAL, RouteChannel.COMPOSITE):
        return [Requirement(RequirementKind.TEXT_SUPPORT, "经校准的概率证据支撑", False)]
    # CLARIFY：没有子需求可判定，直接走歧义/澄清出口
    return []


def _dedup(values: Iterable[str]) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for value in values:
        if value:
            seen.setdefault(value, None)
    return tuple(seen)


def evaluate(input: EvaluationInput) -> EvidenceBundle:
    """组装 EvidenceBundle 并判定两轴状态（纯函数，ADR-0029 §1~§6）。

    判定优先级冻结（方案 §十六）：必需身份歧义 → `ambiguous`；身份已定的
    已知结构化冲突 → `conflicting`；其余按全部必需子需求是否满足判
    `sufficient` / `insufficient`。不同子需求的缺口不丢失，分别进 `gaps`
    与 `reason_codes`。
    """
    parsed = input.parsed
    outcome = input.outcome
    route = outcome.channel

    requirements = _requirements_for(outcome)
    items: list[EvidenceItem] = []
    reason_codes: list[str] = []
    gaps: list[str] = []
    warnings: list[str] = list(input.input_warnings)

    structured_items, structured_gaps = _structured_items(input)
    items.extend(structured_items)
    gaps.extend(structured_gaps)
    native = input.native_statement
    if native is not None and native.item is not None:
        items.extend((*native.comparison_inputs, native.item))

    ranking = input.ranking_hydration
    retrieval_items: list[EvidenceItem] = []
    if ranking is not None:
        retrieval_items, retrieval_gaps = _retrieval_items(
            ranking,
            parsed,
            verify_statement=(
                route is RouteChannel.TABLE_FALLBACK and parsed.intent is Intent.FACT_QUERY
            ),
        )
        gaps.extend(retrieval_gaps)
        items.extend(retrieval_items)
        if ranking.refilled:
            warnings.append(
                "hydration 剔除后沿同次 Top-10 排名补足"
                f"（保持原始名次，剔除 {len(ranking.dropped)} 条）"
            )
        for drop in ranking.dropped:
            reason_codes.append(HYDRATION_FAILED_REASON)
            gaps.append(f"{drop.source_type} {drop.key}: {drop.failure.value}（{drop.detail}）")
    if input.structured_hydration is not None:
        for drop in input.structured_hydration.dropped:
            reason_codes.append(HYDRATION_FAILED_REASON)
            gaps.append(f"fact {drop.key}: {drop.failure.value}（{drop.detail}）")

    # ---- 判定优先级 1：必需身份歧义 ----
    # CLARIFY 一律是"澄清"出口（探针的 CLARIFY 原因只有歧义族与冲突族）：
    # 歧义族 → ambiguous；冲突族落优先级 2。没有任何子需求的 CLARIFY
    # 不得掉进空需求 vacuous-sufficient。
    identity_state = _probe_reason_state(outcome.reason)
    ambiguous_route = identity_state is Sufficiency.AMBIGUOUS or (
        route is RouteChannel.CLARIFY and identity_state is not Sufficiency.CONFLICTING
    )
    if ambiguous_route:
        reason_codes.append(
            REASON_MISSING_ENTITY
            if outcome.reason is ProbeReason.MISSING_ENTITY
            else REASON_IDENTITY_AMBIGUOUS
        )
        gaps.append(outcome.reason_detail or "身份/口径无法唯一确定")
        return _finish(
            input,
            requirements=tuple(requirements),
            items=tuple(items),
            answer_slots=(),
            sufficiency=Sufficiency.AMBIGUOUS,
            reason_codes=_dedup(reason_codes),
            gaps=tuple(gaps),
            warnings=tuple(warnings),
            retrieval_items=retrieval_items,
        )

    # ---- 判定优先级 2：身份已定的已知结构化冲突 ----
    # 重核宇宙 = 全部已水合 fact（COMPOSITE 的辅助 fact 除外：解释题无数值
    # 答案轴，辅助事实互斥不改充分性，留给 gaps/warnings 观察）。用全部而
    # 不是答案项：探针与水合之间数据若漂移（新冲突行出现），这里必须抓到。
    recheck_items = structured_items
    if route is not RouteChannel.COMPOSITE and input.structured_hydration is not None:
        recheck_items = [
            _fact_item(hf.fact, hf.fragment) for hf in input.structured_hydration.items
        ]
    conflict_reasons, conflict_gaps = _detect_structured_conflicts(input, recheck_items)
    if route is RouteChannel.TABLE_FALLBACK and _same_report_table_conflict(
        retrieval_items, input.official_references
    ):
        conflict_reasons += (REASON_STRUCTURED_CONFLICT,)
        conflict_gaps += ("同版报告存在同期间、同口径的互斥原表数值",)
    if native is not None and native.status == "conflicting_amounts":
        conflict_reasons += (REASON_STRUCTURED_CONFLICT,)
        conflict_gaps += ("同版合并主表存在同期间、同科目的互斥金额格",)
    recheck = input.statement_recheck
    if recheck is not None and recheck.conflicts:
        if route is RouteChannel.CALCULATION:
            items = [item for item in items if item.source_type is not SourceType.CALC]
        items.extend(recheck.conflicts)
        conflict_reasons += (REASON_STRUCTURED_CONFLICT,)
        conflict_gaps += ("已提交事实与同版报告的可比源表原格数值互斥",)
    if input.esef_conflicts:
        items.extend(input.esef_conflicts)
        conflict_reasons += (REASON_STRUCTURED_CONFLICT,)
        conflict_gaps += ("同版 ESEF 原件在同一财务上下文标记了互斥数值",)
    if conflict_reasons or identity_state is Sufficiency.CONFLICTING:
        reason_codes.extend(conflict_reasons)
        gaps.extend(conflict_gaps)
        if identity_state is Sufficiency.CONFLICTING:
            gaps.append(outcome.reason_detail or "同一身份存在互斥结构化值")
        return _finish(
            input,
            requirements=tuple(requirements),
            items=tuple(items),
            answer_slots=(),
            sufficiency=Sufficiency.CONFLICTING,
            reason_codes=_dedup(reason_codes),
            gaps=tuple(gaps),
            warnings=tuple(warnings),
            retrieval_items=retrieval_items,
        )

    # ---- 判定优先级 3a：合法空范围 ----
    if not input.doc_scope_resolved:
        reason_codes.append(REASON_NO_DOCUMENTS)
        gaps.append(
            outcome.reason_detail or "允许文档集解析后没有可用文档（可返回空包，不放宽范围）"
        )
        return _finish(
            input,
            requirements=tuple(requirements),
            items=tuple(items),
            answer_slots=(),
            sufficiency=Sufficiency.INSUFFICIENT,
            reason_codes=_dedup(reason_codes),
            gaps=tuple(gaps),
            warnings=tuple(warnings),
            retrieval_items=retrieval_items,
        )

    # ---- 判定优先级 3b：全部必需子需求 ----
    if recheck is not None and recheck.incomplete_reason is not None:
        gaps.append(recheck.incomplete_reason)
        return _finish(
            input,
            requirements=tuple(requirements),
            items=tuple(items),
            answer_slots=(),
            sufficiency=Sufficiency.INSUFFICIENT,
            reason_codes=_dedup(reason_codes),
            gaps=tuple(gaps),
            warnings=tuple(warnings),
            retrieval_items=retrieval_items,
        )
    checked, requirement_codes = _check_requirements(
        input, requirements, structured_items, retrieval_items
    )
    reason_codes.extend(requirement_codes)
    gaps.extend(req.gap for req, _slot in checked if not req.satisfied and req.gap)
    answer_slots: list[AnswerSlot] = [slot for _requirement, slot in checked if slot is not None]
    sufficiency = (
        Sufficiency.SUFFICIENT
        if all(requirement.satisfied for requirement, _slot in checked)
        else Sufficiency.INSUFFICIENT
    )
    return _finish(
        input,
        requirements=tuple(req for req, _slot in checked),
        items=tuple(items),
        answer_slots=tuple(answer_slots),
        sufficiency=sufficiency,
        reason_codes=_dedup(reason_codes),
        gaps=tuple(gaps),
        warnings=tuple(warnings),
        retrieval_items=retrieval_items,
    )


def _structured_items(input: EvaluationInput) -> tuple[list[EvidenceItem], list[str]]:
    """结构化侧 → items（Fact / Calc + 全部输入依赖）。失败不静默。"""
    outcome = input.outcome
    hydration = input.structured_hydration
    items: list[EvidenceItem] = []
    gaps: list[str] = []
    for drop in hydration.dropped if hydration else ():
        gaps.append(f"fact {drop.key}: {drop.failure.value}（{drop.detail}）")
    hydrated_facts: dict[uuid.UUID, HydratedFact] = (
        {hf.fact.fact_id: hf for hf in hydration.items} if hydration else {}
    )

    route = outcome.channel
    numeric = outcome.numeric
    if route in (RouteChannel.FACTS, RouteChannel.CALCULATION) and numeric is not None:
        if numeric.fact_id is not None and numeric.carrier.value == "committed_fact":
            # carrier COMMITTED_FACT：直接事实题
            source = hydrated_facts.get(numeric.fact_id)
            if source is None:
                gaps.append(f"answer fact {numeric.fact_id} 水合失败：无法回原文的事实不进入数值槽")
            else:
                items.append(_fact_item(source.fact, source.fragment, source.context_fragments))
        else:
            # carrier DETERMINISTIC_CALC：全部输入必须水合
            input_fragments: list = []
            missing: list[uuid.UUID] = []
            for fact_id in numeric.input_fact_ids:
                source = hydrated_facts.get(fact_id)
                if source is None:
                    missing.append(fact_id)
                    continue
                input_fragments.extend((source.fragment, *source.context_fragments))
                items.append(_fact_item(source.fact, source.fragment, source.context_fragments))
            if missing:
                gaps.append(
                    "calc 输入 fact 水合失败，计算证据不完整（缺 "
                    + ", ".join(str(one) for one in missing)
                    + "）"
                )
            elif input_fragments:
                items.append(_calc_item(numeric, tuple(input_fragments), input.parsed))
    elif route in (RouteChannel.CLARIFY, RouteChannel.COMPOSITE) or (
        route is RouteChannel.CALCULATION and input.parsed.a_share_annual_yoy
    ):
        # 澄清保留已授权的候选原格；诊断保留辅助证据。两者均无数值槽。
        for fact in outcome.facts:
            source = hydrated_facts.get(fact.fact_id)
            if source is None:
                continue  # 缺口已由 drops/gaps 记录；辅助项缺席不改判定
            items.append(_fact_item(source.fact, source.fragment, source.context_fragments))

    return items, gaps


def _retrieval_items(
    ranking: RankingHydration, parsed: ParsedQuery, *, verify_statement: bool = False
) -> tuple[list[EvidenceItem], list[str]]:
    """概率证据 → items（narrative 恒无数值；table row 按唯一性绑答案格）。"""
    items: list[EvidenceItem] = []
    gaps: list[str] = []
    for hydrated in ranking.items:
        if isinstance(hydrated, HydratedNarrative):
            items.append(_narrative_item(hydrated))
        elif isinstance(hydrated, HydratedTable):
            if (
                parsed.intent in (Intent.TEXT_EVIDENCE, Intent.DIAGNOSTIC)
                and hydrated.kind == "row"
                and (not hydrated.numeric_cells or "。原文：" in hydrated.text)
                and re.search(r"[。.!?！？]", hydrated.fragment.quote)
                and len(hydrated.fragment.quote) >= 40
                and any(
                    loc.page_no is not None and loc.table_ordinal is None
                    for fragment in hydrated.context_fragments
                    for loc in fragment.locators
                )
            ):
                # PDF 排版表中的纯文字段落仍是正文证据；无数值载体，
                # 保持同次 chunk、原名次与已核对的原页上下文，不扩充排名。
                items.append(
                    _narrative_item(
                        HydratedNarrative(
                            chunk_id=hydrated.chunk_id,
                            text=hydrated.text,
                            fragment=hydrated.fragment,
                            pre_rerank_rank=hydrated.pre_rerank_rank,
                            final_rank=hydrated.final_rank,
                            rrf_score=hydrated.rrf_score,
                            rerank_score=hydrated.rerank_score,
                            scoring_source=hydrated.scoring_source,
                            channel_ranks=hydrated.channel_ranks,
                            channel_scores=hydrated.channel_scores,
                            context_fragments=hydrated.context_fragments,
                        )
                    )
                )
                continue
            item, gap = qualify_table_item(hydrated, parsed, verify_statement=verify_statement)
            items.append(item)
            if gap is not None and hydrated.kind == "row":
                gaps.append(f"table row {hydrated.chunk_id}: {gap}")
    return items, gaps


def within_rounding_tolerance(left: Decimal, right: Decimal) -> bool:
    """P2 同源舍入容差：相对 1e-6（`facts/validation.py` 的规则，版本化常量）。"""
    tolerance = ROUNDING_RELATIVE_TOLERANCE * max(abs(left), abs(right))
    return abs(left - right) <= tolerance


def _values_conflict(values: Sequence[Decimal]) -> bool:
    return any(
        not within_rounding_tolerance(one, other)
        for index, one in enumerate(values)
        for other in values[index + 1 :]
    )


def comparable_unit(unit: str, scale: int, currency: str | None) -> str:
    """Group declared monetary magnitudes after normalization without conflating other units."""
    return "monetary_amount" if currency and is_amount_unit_scale(unit, scale) else unit


def _same_report_table_conflict(
    items: Sequence[EvidenceItem], official_references: OfficialReferenceManifest | None
) -> bool:
    groups: dict[tuple, list[Decimal]] = {}
    for item in items:
        if (
            item.source_type is not SourceType.TABLE
            or item.metric_code is None
            or item.scope is None
            or item.period_type is None
            or item.period_end is None
            or item.currency is None
            or item.unit is None
            or item.scale is None
            or (value := item.scaled_value) is None
        ):
            continue
        source = item.source_fragments[0]
        unit = comparable_unit(item.unit, item.scale, item.currency)
        filing = (
            official_references.filing_version(source.document_hash)
            if official_references is not None
            else None
        )
        report = source.report_version if filing is None else (filing, source.source_version)
        key = (report, item.identity, unit)
        groups.setdefault(key, []).append(value)
    return any(_values_conflict(values) for values in groups.values())


def _detect_structured_conflicts(
    input: EvaluationInput, structured_items: Sequence[EvidenceItem]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """结构化冲突复核（ADR-0029 §5 第一版收窄范围）。

    覆盖两类**可确定性判定**的冲突：

    1. **fact vs fact**：同版报告与同一口径身份（entity/metric/scope/period_type/
       period/currency，不含 unit/scale）的多个合法事实，把 unit/scale
       还原成绝对量纲后，仍有任一对超出 P2 舍入容差；
    2. **fact vs P2 已持久化权威第二来源校验结果**：答案 fact 的
       `xbrl_agreement == "mismatch"`（P2 committer 落盘的校验状态，
       P3 只读取不重跑）。

    同版源表复核在调用方完成，其结论与候选随 EvaluationInput 交付。
    """
    reasons: list[str] = []
    gaps: list[str] = []
    fact_items = [item for item in structured_items if item.source_type is SourceType.FACT]
    if not fact_items:
        return (), ()

    # 1. fact vs fact（同版、同一身份与量纲）
    by_identity: dict[tuple, list[EvidenceItem]] = {}
    for item in fact_items:
        if item.unit is None or item.scale is None:
            continue
        source = item.source_fragments[0]
        unit = comparable_unit(item.unit, item.scale, item.currency)
        key = (source.report_version, item.identity, unit)
        by_identity.setdefault(key, []).append(item)
    for group in by_identity.values():
        values = [item.scaled_value for item in group if item.scaled_value is not None]
        if _values_conflict(values):
            reasons.append(REASON_STRUCTURED_CONFLICT)
            gaps.append(
                "同一口径身份存在还原量纲后仍互斥的事实值："
                + " | ".join(sorted(str(value) for value in values))
                + f"（{len(group)} 条同身份事实）"
            )

    # 2. P2 持久化的权威校验不符（答案路径的全部输入 fact）
    # 直接事实题查答案 fact；计算题查**全部输入**——计算依赖权威不符的
    # 输入同样不能交付（F-04：evaluation 的权威复核此前只覆盖直接事实）。
    numeric = input.outcome.numeric
    answer_fact_id = (
        numeric.fact_id
        if numeric is not None and input.outcome.channel is RouteChannel.FACTS
        else None
    )
    input_fact_ids = (
        set(numeric.input_fact_ids)
        if numeric is not None and input.outcome.channel is RouteChannel.CALCULATION
        else set()
    )
    for item in fact_items:
        if item.fact_id != answer_fact_id and item.fact_id not in input_fact_ids:
            continue
        if item.xbrl_agreement == "mismatch":
            reasons.append(REASON_AUTHORITY_CHECK_MISMATCH)
            gaps.append(
                f"答案依赖的 fact {item.fact_id} 的 P2 权威第二来源校验为 mismatch"
                "（已持久化状态，P3 只读取不重跑）"
            )
    return tuple(reasons), tuple(gaps)


def _check_requirements(
    input: EvaluationInput,
    requirements: Sequence[Requirement],
    structured_items: Sequence[EvidenceItem],
    retrieval_items: Sequence[EvidenceItem],
) -> tuple[list[tuple[Requirement, AnswerSlot | None]], tuple[str, ...]]:
    """逐子需求判定（含评分校准门；无校准 = score_uncalibrated）。

    返回 ((requirement, slot) 对, reason_codes)：slot 只在该子需求产生
    答案数值时非空；reason_codes 收集子需求层的缺口号（去重前）。
    """
    outcome = input.outcome
    numeric = outcome.numeric
    chain = input.chain
    path = actual_scoring_path(chain, input.channel_runs)
    calibration = lookup_calibration(
        path,
        model=chain.model if chain else None,
        config_ref=chain.config_ref if chain else None,
        registry=input.calibrations,
    )

    checked: list[tuple[Requirement, AnswerSlot | None]] = []
    codes: list[str] = []
    for requirement in requirements:
        slot: AnswerSlot | None = None
        if requirement.kind is RequirementKind.CALC_INPUTS:
            ok, gap = _check_calc_inputs(input, numeric)
            code = None
        elif requirement.kind is RequirementKind.NUMERIC_VALUE:
            ok, slot, gap, code = _check_numeric(
                input, structured_items, retrieval_items, path, calibration
            )
        elif requirement.kind is RequirementKind.TEXT_SUPPORT:
            ok, slot, gap, code = _check_text_support(retrieval_items, path, calibration)
        else:  # 理论不可达（枚举封闭）
            ok, gap, code = False, f"未知子需求类别 {requirement.kind}", None
        if (
            slot is not None
            and (
                request_gap := numeric_request_gap(
                    input.parsed, scale=slot.scale, currency=slot.currency
                )
            )
            is not None
        ):
            request_reason, gap = request_gap
            ok, slot, code = False, None, request_reason.value
        if code:
            codes.append(code)
        checked.append((Requirement(requirement.kind, requirement.detail, ok, gap), slot))
    return checked, tuple(codes)


def _check_calc_inputs(
    input: EvaluationInput, numeric: NumericSlot | None
) -> tuple[bool, str | None]:
    """calc 全部输入：身份完整、来源有效（水合成功）、公式带齐输入。"""
    if input.native_statement and input.native_statement.comparison_inputs:
        return True, None
    if numeric is None or numeric.carrier.value != ValueSourceTier.DETERMINISTIC_CALC.value:
        return False, "计算未产出数值槽（不可计算/缺输入）"
    hydration = input.structured_hydration
    hydrated_ids = {hf.fact.fact_id for hf in hydration.items} if hydration else set()
    missing = [fact_id for fact_id in numeric.input_fact_ids if fact_id not in hydrated_ids]
    if missing:
        return False, "calc 输入未全部水合：" + ", ".join(str(one) for one in missing)
    if not numeric.input_fact_ids:
        return False, "calc 输入为空"
    return True, None


def _check_numeric(
    input: EvaluationInput,
    structured_items: Sequence[EvidenceItem],
    retrieval_items: Sequence[EvidenceItem],
    path: str,
    calibration: ScoreCalibration | None,
) -> tuple[bool, AnswerSlot | None, str | None, str | None]:
    """答案数值子需求：fact / calc / table_cell 三种合法来源。

    概率 table fallback 的数值要过实际评分路径的校准门
    （无校准 → `score_uncalibrated` → insufficient），不许把非空候选当充分。
    """
    request_gap = numeric_request_gap(input.parsed)
    if request_gap is not None:
        reason, detail = request_gap
        return False, None, detail, reason.value
    route = input.outcome.channel
    numeric = input.outcome.numeric
    if route is RouteChannel.TABLE_FALLBACK and input.parsed.intent is Intent.COMPUTE:
        return (
            False,
            None,
            "表格回退只能提供计算输入；未经计算的单格原值不能作为计算结果",
            REASON_INPUTS_INVALID,
        )
    if route in (RouteChannel.FACTS, RouteChannel.CALCULATION):
        if (
            route is RouteChannel.CALCULATION
            and (audit := input.native_statement) is not None
            and audit.comparison_inputs
            and audit.item is not None
        ):
            return True, _slot_of(audit.item), None, None
        candidates = [
            item
            for item in structured_items
            if item.has_answer_value
            and item.source_type in (SourceType.FACT, SourceType.CALC)
            and (
                item.source_type is SourceType.CALC
                or (numeric is not None and item.fact_id == numeric.fact_id)
            )
        ]
        if not candidates:
            code = REASON_FACT_ABSENT if route is RouteChannel.FACTS else REASON_INPUTS_INVALID
            if numeric is None and input.parsed.a_share_annual_yoy and input.outcome.reason_detail:
                return False, None, input.outcome.reason_detail, code
            return False, None, "确定性数值证据缺失（未水合或无输出）", code
        if route is RouteChannel.FACTS and (
            input.native_statement is not None and input.native_statement.item is not None
        ):
            return True, _slot_of(input.native_statement.item), None, None
        return True, _slot_of(candidates[0]), None, None

    if (native := input.native_statement) is not None:
        if native.request_gap is not None:
            reason, detail = native.request_gap
            return False, None, detail, reason.value
        if native.item is not None:
            return True, _slot_of(native.item), None, None
        if native.status == "multiple_source_rows":
            return False, None, "同版合并主表存在多个同科目原格", REASON_NUMERIC_CELL_AMBIGUOUS
        return False, None, "原表未能证明所请求期间的唯一金额格", REASON_CANDIDATE_SHORTFALL

    # TABLE_FALLBACK：唯一答案格 + 校准门
    valued = [
        item
        for item in retrieval_items
        if item.source_type is SourceType.TABLE
        and item.table_kind == "row"
        and item.has_answer_value
    ]
    if not valued:
        return (
            False,
            None,
            "table row 没有可唯一确定的答案格（缺 value_num / 期间不唯一）",
            REASON_NUMERIC_CELL_AMBIGUOUS,
        )
    if calibration is None:
        return (
            False,
            None,
            f"评分路径 {path} 无适用校准（score_uncalibrated）：非空候选不判充分",
            REASON_SCORE_UNCALIBRATED,
        )
    if path == PATH_LEXICAL and (
        len(input.parsed.constraints.allowed_doc_ids) != 1
        or len(
            {
                (item.scope, item.currency, item.value * item.scale)
                for item in valued
                if item.value is not None and item.scale is not None
            }
        )
        > 1
    ):
        return False, None, "表格候选数值或口径不唯一", REASON_NUMERIC_CELL_AMBIGUOUS
    relevant = [
        item
        for item in valued
        if (score := item_path_score(item, path)) is not None and calibration.is_relevant(score)
    ]
    if not relevant:
        return (
            False,
            None,
            f"评分路径 {path} 下没有达到校准阈值的 table 数值证据",
            REASON_CANDIDATE_SHORTFALL,
        )
    if len({item.source_fragments[0].report_version for item in relevant}) > 1:
        return (
            False,
            None,
            "多个报告版本提供达到校准阈值的原格，请指定本题采用的报告版本",
            REASON_NUMERIC_CELL_AMBIGUOUS,
        )
    best = min(
        relevant,
        key=lambda item: item.final_rank if item.final_rank is not None else 1 << 30,
    )
    return True, _slot_of(best), None, None


def _check_text_support(
    retrieval_items: Sequence[EvidenceItem], path: str, calibration: ScoreCalibration | None
) -> tuple[bool, AnswerSlot | None, str | None, str | None]:
    """文本/表格概率支撑：必须经实际评分路径校准且存在相关证据。"""
    if path == PATH_NONE or not retrieval_items:
        return False, None, "四路通道没有产出候选（合法耗尽）", REASON_CANDIDATE_SHORTFALL
    if calibration is None:
        return (
            False,
            None,
            f"评分路径 {path} 无适用校准（score_uncalibrated）：候选非空不判充分",
            REASON_SCORE_UNCALIBRATED,
        )
    relevant = [
        item
        for item in retrieval_items
        if (score := item_path_score(item, path)) is not None and calibration.is_relevant(score)
    ]
    if not relevant:
        return (
            False,
            None,
            f"评分路径 {path} 下没有达到校准阈值的相关证据",
            REASON_NO_RELEVANT_EVIDENCE,
        )
    return True, None, None, None


def _slot_of(item: EvidenceItem) -> AnswerSlot:
    if item.value is None or item.value_source_tier is None or item.scale is None:
        raise ValueError(f"evidence {item.evidence_id} 无数值槽可取：内部构造错误")
    return AnswerSlot(
        evidence_id=item.evidence_id,
        source_type=item.source_type,
        value_source_tier=item.value_source_tier,
        value=item.value,
        unit=item.unit or "",
        scale=item.scale,
        currency=item.currency,
    )


def _annual_direction(amounts: Sequence[Decimal]) -> str:
    changes = {(b > a) - (b < a) for a, b in pairwise(amounts)}
    return {
        frozenset({1}): "rising",
        frozenset({-1}): "falling",
        frozenset({0}): "flat",
        frozenset({0, 1}): "non_decreasing",
        frozenset({0, -1}): "non_increasing",
    }.get(frozenset(changes), "mixed")


def evaluate_annual_trend(input: EvaluationInput) -> EvidenceBundle:
    parsed = input.parsed
    metric = parsed.constraints.metric_code
    if metric is None:
        raise InternalInvariantError("年度趋势缺少已准入的科目")
    current_code, prior_code = ANNUAL_COMPARISON_CODES[metric]
    selected = parsed.annual_trend_reports
    hydration = input.structured_hydration
    hydrated = (
        {(h.fact.doc_id, h.fact.metric_code): h for h in hydration.items} if hydration else {}
    )
    inputs = {
        key: replace(_fact_item(h.fact, h.fragment, h.context_fragments), metric_code=metric)
        for key, h in hydrated.items()
    }
    years = []
    current_items = []
    requirements = []
    for year, doc in selected:
        item = inputs.get((doc, current_code))
        gap = None if item is not None else f"{year}年年报缺可核对的本期列原格"
        requirements.append(
            Requirement(RequirementKind.NUMERIC_VALUE, f"{year}年本期金额", gap is None, gap)
        )
        years.append(
            {
                "year": year,
                "doc_id": str(doc),
                "evidence_id": str(item.evidence_id) if item else None,
            }
        )
        if item is not None:
            current_items.append(item)

    bridges = []
    for (earlier, first_doc), (later, second_doc) in pairwise(selected):
        first = hydrated.get((first_doc, current_code))
        second = hydrated.get((second_doc, current_code))
        comparative = hydrated.get((second_doc, prior_code))
        gap = None
        if first is None or second is None or comparative is None:
            gap = f"缺少核对{earlier}年至{later}年可比性所需的本期列或比较列原格"
        elif annual_comparison_reason(second.fact, comparative.fact, metric) is not None:
            gap = f"{later}年报的本期列与比较列口径无法核实"
        elif first.fact.scaled_value != comparative.fact.scaled_value:
            gap = f"{earlier}年原报金额与{later}年报比较列不一致，无法确认跨年可比性"
        requirements.append(
            Requirement(
                RequirementKind.CALC_INPUTS, f"{earlier}年至{later}年可比性", gap is None, gap
            )
        )
        item = inputs.get((second_doc, prior_code))
        bridges.append(
            {
                "year": earlier,
                "report_year": later,
                "evidence_id": str(item.evidence_id) if item else None,
                "verified": gap is None,
            }
        )

    gaps = tuple(req.gap for req in requirements if req.gap is not None)
    amounts = [item.scaled_value for item in current_items]
    direction = (
        _annual_direction([amount for amount in amounts if amount is not None])
        if not gaps
        else None
    )
    metadata = {"years": years, "bridges": bridges, "direction": direction}
    result = replace(
        input,
        outcome=replace(
            input.outcome,
            reason=ProbeReason.PERIOD_INCOMPARABLE if gaps else ProbeReason.UNIQUE_FACT,
        ),
        manifest_ref={**input.manifest_ref, "annual_trend": metadata},
    )
    return _finish(
        result,
        requirements=tuple(requirements),
        items=tuple(inputs.values()),
        answer_slots=tuple(_slot_of(item) for item in current_items) if not gaps else (),
        sufficiency=Sufficiency.INSUFFICIENT if gaps else Sufficiency.SUFFICIENT,
        reason_codes=(REASON_INPUTS_INVALID,) if gaps else (),
        gaps=gaps,
        warnings=input.input_warnings,
        retrieval_items=(),
    )


def _health_of(input: EvaluationInput) -> RetrievalHealth:
    """检索健康三态（ADR-0029 §5 / 方案 §十三）。

    - 直接 Fact/Calc 请求：概率通道按设计不调用（skipped），**不**因未
      调用模型自动 degraded；
    - 检索请求：单路 failed/外调降级/hydration 剔除 → `degraded`；
      实际跑了的通道**全部** failed 且无合法替代 → `failed`；
    - skipped 但带原因码（如 embedding_model_unspecified）= 配置覆盖
      缺口，记 `degraded`——不静默；
    - vector 路 `ann_scan_shortfall` = 索引扫描没探到（F-09）：质量
      告警级缺额，记 `degraded`；`corpus_exhausted` 是语料合法耗尽，
      健康不变（不把正常 exhaustion 当故障）。
    """
    runs = input.channel_runs
    if runs:
        ran = [run for run in runs.values() if run.status != "skipped"]
        failed = [run for run in ran if run.status == "failed"]
        if ran and len(failed) == len(ran):
            return RetrievalHealth.FAILED
        if failed:
            return RetrievalHealth.DEGRADED
        if any(run.status == "skipped" and run.reason_code for run in runs.values()):
            return RetrievalHealth.DEGRADED
        if any(run.shortfall_reason == SHORTFALL_ANN_SCAN for run in runs.values()):
            return RetrievalHealth.DEGRADED
    if input.chain is not None and input.chain.degraded:
        return RetrievalHealth.DEGRADED
    if input.ranking_hydration is not None and input.ranking_hydration.dropped:
        return RetrievalHealth.DEGRADED
    if input.structured_hydration is not None and input.structured_hydration.dropped:
        return RetrievalHealth.DEGRADED
    if input.native_statement is not None and input.native_statement.status in {
        "audit_budget_exhausted",
        "audit_unavailable",
        "original_source_unavailable",
    }:
        return RetrievalHealth.DEGRADED
    return RetrievalHealth.NORMAL


def _finish(
    input: EvaluationInput,
    *,
    requirements: tuple[Requirement, ...],
    items: tuple[EvidenceItem, ...],
    answer_slots: tuple[AnswerSlot, ...],
    sufficiency: Sufficiency,
    reason_codes: tuple[str, ...],
    gaps: tuple[str, ...],
    warnings: tuple[str, ...],
    retrieval_items: Sequence[EvidenceItem],
) -> EvidenceBundle:
    """收尾：健康轴、通道诊断、排名记录、12 格校验、组装。"""
    health = _health_of(input)
    exit_code = combine_axes(health, sufficiency)
    final_warnings = list(warnings)
    if exit_code is CombinationOutcome.ILLEGAL:
        # 非法组合必须被拦截，不能产出宣称充分的失败 Bundle（红线：
        # failed+sufficient 没有合法出口）。
        #
        # 用 InternalInvariantError 而不是裸 ValueError：裸 ValueError 会绕过
        # AppError 处理器落进 Starlette 500，响应体失去信封与 trace_id——
        # 而这正是最需要 trace 的一类错误。
        raise InternalInvariantError(
            f"非法组合 {health.value}+{sufficiency.value}：failed 下不能宣称充分（ADR-0029 §5）",
            details={"health": health.value, "sufficiency": sufficiency.value},
        )
    if exit_code is CombinationOutcome.FAILURE_ONLY:
        final_warnings.append(f"{health.value}+{sufficiency.value} 仅作失败诊断：不交付成功 Bundle")

    diagnostics = tuple(
        ChannelDiagnostic(
            channel=run.channel,
            status=run.status,
            reason_code=run.reason_code,
            requested=run.requested,
            returned=len(run.candidates),
            error=run.error,
            shortfall_reason=run.shortfall_reason,
            scan_config=dict(run.scan_config),
        )
        for run in sorted(input.channel_runs.values(), key=lambda item: item.channel)
    )
    # 向量缺额透传（F-09）：ann_scan_shortfall 是质量告警（扫描没探到，
    # 可能错过更优候选），进 reason_codes/warnings；corpus_exhausted 是
    # 合法耗尽，只留诊断不告警。
    final_reason_codes = list(reason_codes)
    for run in input.channel_runs.values():
        if run.shortfall_reason == SHORTFALL_ANN_SCAN:
            final_reason_codes.append(REASON_CANDIDATE_SHORTFALL)
            final_warnings.append(
                f"通道 {run.channel} 索引扫描未探满（ann_scan_shortfall）："
                f"请求 {run.requested} 实返 {len(run.candidates)}，可能错过更优候选"
            )
    ranking = _ranking_record(input, retrieval_items)

    return EvidenceBundle(
        schema_version=BUNDLE_SCHEMA_VERSION,
        bundle_id=input.bundle_id or uuid.uuid4(),
        query=input.parsed.query,
        intent=input.parsed.intent,
        route=input.outcome.channel,
        probe_reason=input.outcome.reason,
        constraints=_constraints_view(input.parsed),
        requirements=requirements,
        items=items,
        answer_slots=answer_slots,
        sufficiency=sufficiency,
        retrieval_health=health,
        reason_codes=_dedup(final_reason_codes),
        gaps=gaps,
        warnings=tuple(final_warnings),
        channel_diagnostics=diagnostics,
        ranking=ranking,
        manifest_ref=dict(input.manifest_ref),
        evaluation_schema_ref=dict(input.evaluation_schema_ref),
    )


def _ranking_record(
    input: EvaluationInput, retrieval_items: Sequence[EvidenceItem]
) -> RankingRecord | None:
    if input.chain is None:
        return None
    chain = input.chain
    path = actual_scoring_path(chain, input.channel_runs)
    calibration = lookup_calibration(
        path, model=chain.model, config_ref=chain.config_ref, registry=input.calibrations
    )
    delivered = list(retrieval_items)
    return RankingRecord(
        pre_rerank_total=input.rrf_total,
        pre_rerank_truncated=input.rrf_truncated,
        rerank_requested=input.rerank_requested,
        rerank_returned=input.rerank_returned,
        delivered=len(delivered),
        dropped=len(input.ranking_hydration.dropped) if input.ranking_hydration else 0,
        scoring_path=path,
        scoring_source=chain.scoring_source,
        model=chain.model,
        config_ref=dict(chain.config_ref),
        calibration_ref=calibration.ref if calibration else None,
        pre_rerank_ranks=tuple(
            item.pre_rerank_rank for item in delivered if item.pre_rerank_rank is not None
        ),
        final_ranks=tuple(item.final_rank for item in delivered if item.final_rank is not None),
        rerank_reason_code=input.rerank_reason_code or chain.reason_code,
        rerank_error=input.rerank_error,
    )


# ---------------------------------------------------------------------------
# NOTES：本版显式边界（评审/后续步骤据此判断，不静默扩权）
# ---------------------------------------------------------------------------
#
# 1. Fact 与源表的冲突复核由 statement_recheck 提供，限于身份可核实的同版报表。
# 2. **评分阈值不在代码里**：`CalibrationRegistry` 默认空表，阈值必须来自
#    冻结 train/dev 的实测（方案 §十七/§十六）。本模块只提供"无校准 →
#    insufficient"的强制点。
# 3. **HTML narrative 的 page/bbox 恒为 null**：不编页码（hydration 层
#    已保证）；本层不再二次加工 locator。
# 4. **评测保存**：各阶段原始排名（pre-rerank / reranked / delivered）由
#    `RankingRecord` 与 `chain` 承载；评测侧另存失败/缺额条目，不从分母
#    消失（ADR-0029 §7，属独立 evaluation schema）。

__all__ = [
    "BUNDLE_SCHEMA_VERSION",
    "COMBINATION_TABLE",
    "DEFAULT_CALIBRATIONS",
    "FROZEN_REASON_CODES",
    "LEGAL_VALUE_PAIRS",
    "PATH_LEXICAL",
    "PATH_NONE",
    "PATH_RERANK",
    "PATH_RRF",
    "PATH_VECTOR",
    "ROUNDING_RELATIVE_TOLERANCE",
    "AnswerSlot",
    "CalibrationRegistry",
    "ChannelDiagnostic",
    "CombinationOutcome",
    "EvaluationInput",
    "EvidenceBundle",
    "EvidenceItem",
    "RankingRecord",
    "Requirement",
    "RequirementKind",
    "RetrievalHealth",
    "ScoreCalibration",
    "SourceType",
    "Sufficiency",
    "ValueSourceTier",
    "actual_scoring_path",
    "bundle_exit",
    "combine_axes",
    "evaluate",
    "item_path_score",
    "lookup_calibration",
    "register_calibration",
]
