"""P3 Gold v1：独立真值、稳定来源身份、分组纪律与分阶段就绪检查。"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.rag.hydration import QUOTE_NORMALIZATION_VERSION, normalize_quote

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
Number = Annotated[str, Field(pattern=r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")]
UUIDText = Annotated[str, Field(pattern=r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")]
Split = Literal["train", "dev", "holdout"]
Kind = Literal["structured", "table_single_hop", "narrative_single_hop", "diagnostic"]
EXPECTED_TYPES = {
    "structured": 60,
    "table_single_hop": 50,
    "narrative_single_hop": 50,
    "diagnostic": 40,
}
CONTROL_TYPES = (
    "ambiguous",
    "no_evidence",
    "missing_fact",
    "unknown_metric",
    "zero_denominator",
    "unknown_unit",
    "incomparable_period",
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


def content_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_sha256(value: object) -> str:
    return content_sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复 JSON key：{key}")
        result[key] = value
    return result


def _bad_constant(value: str) -> object:
    raise ValueError(f"非法 JSON 常量：{value}")


def read_json(data: bytes) -> object:
    return json.loads(data, object_pairs_hook=_unique_object, parse_constant=_bad_constant)


class Document(StrictModel):
    document_id: Text
    entity_key: Text
    market: Literal["SEC", "A_SHARE"]
    language: Literal["en", "zh"]
    source_kind: Literal["html_filing", "native_pdf"]
    source_sha256: Digest
    source_url: Annotated[str, Field(pattern=r"^https://\S+$")]
    family_id: Text
    split: Split
    exposure: Literal["seen", "unseen"]

    @model_validator(mode="after")
    def holdout_qualification(self) -> Document:
        if self.split == "holdout" and self.exposure != "unseen":
            raise ValueError("已见文档不能作为未见 Holdout")
        if (self.market == "SEC") != (self.language == "en"):
            raise ValueError("本版正式市场/语言切片为 SEC/en 和 A_SHARE/zh")
        return self


class Locator(StrictModel):
    kind: Literal["html_anchor", "pdf_region", "table_cell"]
    source_anchor: Text | None
    page: int | None = Field(ge=1)
    bbox: list[float] | None = Field(min_length=4, max_length=4)
    table_ordinal: int | None = Field(ge=0)
    row: int | None = Field(ge=0)
    col: int | None = Field(ge=0)

    @model_validator(mode="after")
    def geometry(self) -> Locator:
        if (self.page is None) != (self.bbox is None):
            raise ValueError("PDF page/bbox 必须配对")
        if self.bbox is not None:
            x0, y0, x1, y1 = [Decimal(str(v)) for v in self.bbox]
            if not all(v.is_finite() for v in (x0, y0, x1, y1)) or x0 >= x1 or y0 >= y1:
                raise ValueError("bbox 必须为有限非空矩形")
        if self.kind == "html_anchor" and (not self.source_anchor or self.page is not None):
            raise ValueError("HTML 原文必须有源锚点，不编造 PDF 页码")
        if self.kind == "pdf_region" and (self.page is None or self.source_anchor is not None):
            raise ValueError("PDF 原文必须有 page/bbox，不编造 HTML 锚点")
        coords = (self.table_ordinal, self.row, self.col)
        if self.kind == "table_cell" and any(v is None for v in coords):
            raise ValueError("源格必须有完整 table/row/col")
        if self.kind != "table_cell" and any(v is not None for v in coords):
            raise ValueError("正文定位符不得夹带单格坐标")
        return self


class Source(StrictModel):
    document_id: Text
    source_sha256: Digest
    locator: Locator
    quote: Text
    quote_sha256: Digest
    normalization_version: Literal["quote-norm-v1"]
    row_label: Text | None
    period_header: Text | None

    @model_validator(mode="after")
    def quote_integrity(self) -> Source:
        normalized = normalize_quote(self.quote)
        if not normalized or content_sha256(normalized.encode()) != self.quote_sha256:
            raise ValueError("quote hash 必须绑定现有 quote-norm-v1 归一化原文")
        if self.locator.kind == "table_cell" and (
            self.row_label is None or self.period_header is None
        ):
            raise ValueError("源格需独立标注行标签和期间上下文")
        return self


class FinancialIdentity(StrictModel):
    document_id: Text
    entity_key: Text
    metric_code: Text
    scope: Literal["consolidated", "parent"]
    period_type: Literal["point_in_time", "duration", "average"]
    period_start: str | None
    period_end: Text
    unit: Text
    scale: int = Field(gt=0)
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None
    authority: Literal["official", "statement", "note", "mda"]

    @model_validator(mode="after")
    def period(self) -> FinancialIdentity:
        end = date.fromisoformat(self.period_end)
        start = date.fromisoformat(self.period_start) if self.period_start else None
        if end.isoformat() != self.period_end or (
            start is not None and start.isoformat() != self.period_start
        ):
            raise ValueError("日期须逐字为 YYYY-MM-DD")
        if self.period_type == "point_in_time":
            if self.period_start is not None:
                raise ValueError("时点身份不能带起点")
        elif start is None or start > end:
            raise ValueError("期间身份必须有合法起止日期")
        return self


class FactTruth(StrictModel):
    identity: FinancialIdentity
    value: Number
    sources: list[Source] = Field(min_length=1)

    @model_validator(mode="after")
    def matching_document(self) -> FactTruth:
        if any(
            s.document_id != self.identity.document_id or s.locator.kind != "table_cell"
            for s in self.sources
        ):
            raise ValueError("事实输入须绑定同文档真实源格")
        return self


class Calculation(StrictModel):
    formula_version: Literal[
        "absolute-delta-v1",
        "growth-rate-v1",
        "share-v1",
        "metric-debt_to_assets-v1",
        "metric-gross_margin-v1",
        "metric-operating_margin-v1",
        "metric-net_margin-v1",
        "metric-roe-v1",
        "metric-roa-v1",
        "metric-current_ratio-v1",
        "metric-debt_to_equity-v1",
    ]
    formula: Text
    inputs: list[FactTruth] = Field(min_length=2, max_length=3)
    input_roles: list[Text] = Field(min_length=2, max_length=3)

    @model_validator(mode="after")
    def complete_inputs(self) -> Calculation:
        if len(self.inputs) != len(self.input_roles) or len(set(self.input_roles)) != len(
            self.input_roles
        ):
            raise ValueError("Calc 每个输入必须有唯一、具名、固定顺序的角色")
        expected = {
            "absolute-delta-v1": ("current - base", ["current", "base"]),
            "growth-rate-v1": ("current / base - 1", ["current", "base"]),
            "share-v1": ("numerator / denominator", ["numerator", "denominator"]),
            "metric-debt_to_assets-v1": (
                "total_liabilities / total_assets",
                ["total_liabilities", "total_assets"],
            ),
            "metric-gross_margin-v1": (
                "gross_profit / total_revenue",
                ["gross_profit", "total_revenue"],
            ),
            "metric-operating_margin-v1": (
                "operating_income / total_revenue",
                ["operating_income", "total_revenue"],
            ),
            "metric-net_margin-v1": ("net_income / total_revenue", ["net_income", "total_revenue"]),
            "metric-roe-v1": (
                "net_income / ((opening_total_equity + ending_total_equity) / 2)",
                ["net_income", "opening_total_equity", "ending_total_equity"],
            ),
            "metric-roa-v1": (
                "net_income / ((opening_total_assets + ending_total_assets) / 2)",
                ["net_income", "opening_total_assets", "ending_total_assets"],
            ),
            "metric-current_ratio-v1": (
                "total_current_assets / total_current_liabilities",
                ["total_current_assets", "total_current_liabilities"],
            ),
            "metric-debt_to_equity-v1": (
                "total_liabilities / total_equity",
                ["total_liabilities", "total_equity"],
            ),
        }
        if (self.formula, self.input_roles) != expected[self.formula_version]:
            raise ValueError("公式版本/表达式/具名输入顺序不一致")
        first = self.inputs[0].identity
        identities = [canonical_sha256(i.identity.model_dump(mode="json")) for i in self.inputs]
        if len(set(identities)) != len(identities):
            raise ValueError("Calc 不得重复使用同一完整输入身份凑齐角色")
        for key in ("entity_key", "scope", "currency"):
            if any(getattr(first, key) != getattr(i.identity, key) for i in self.inputs[1:]):
                raise ValueError(f"Calc 输入 {key} 不一致")
        if first.currency is None:
            raise ValueError("Calc 金融输入币种未明确")
        if self.formula_version in ("absolute-delta-v1", "growth-rate-v1"):
            second = self.inputs[1].identity
            if (first.metric_code, first.unit, first.scale) != (
                second.metric_code,
                second.unit,
                second.scale,
            ):
                raise ValueError("跨期计算输入指标/数值口径不一致")
            if first.period_type != second.period_type or first.period_end <= second.period_end:
                raise ValueError("跨期计算须同期间类型，current 必须晚于 base")
        if self.formula_version == "share-v1":
            second = self.inputs[1].identity
            if (
                first.unit,
                first.scale,
                first.period_type,
                first.period_start,
                first.period_end,
            ) != (
                second.unit,
                second.scale,
                second.period_type,
                second.period_start,
                second.period_end,
            ):
                raise ValueError("占比输入必须同单位/倍率和期间口径")
        if self.formula_version.startswith("metric-"):
            for role, fact in zip(self.input_roles, self.inputs, strict=True):
                if fact.identity.metric_code != role.removeprefix("opening_").removeprefix(
                    "ending_"
                ):
                    raise ValueError("指标公式的具名角色与输入指标不一致")
            if len(self.inputs) == 3:
                current, opening, ending = (i.identity for i in self.inputs)
                if (
                    current.period_type != "duration"
                    or opening.period_type != "point_in_time"
                    or ending.period_type != "point_in_time"
                    or ending.period_end != current.period_end
                    or (date.fromisoformat(opening.period_end) + timedelta(days=1)).isoformat()
                    != current.period_start
                ):
                    raise ValueError("平均余额须有与发生额期间一致的真实期初/期末输入")
            elif len({i.identity.period_end for i in self.inputs}) != 1:
                raise ValueError("同期间指标公式期末不一致")
        try:
            self.expected_value()
        except (ArithmeticError, ValueError) as exc:
            raise ValueError("零分母只能放独立负例，不是合法数值正例") from exc
        return self

    def expected_value(self) -> Decimal:
        first, second = (Decimal(i.value) for i in self.inputs[:2])
        if self.formula_version == "absolute-delta-v1":
            return first - second
        if self.formula_version.startswith("metric-"):
            values = [Decimal(i.value) * i.identity.scale for i in self.inputs]
            denominator = (values[1] + values[2]) / 2 if len(values) == 3 else values[1]
            return values[0] / denominator
        ratio = first / second
        return ratio - 1 if self.formula_version == "growth-rate-v1" else ratio


class EvidenceGroup(StrictModel):
    group_id: Text
    space: Literal["narrative", "table", "fact", "calc"]
    alternatives: list[Source] = Field(min_length=1)

    @model_validator(mode="after")
    def correct_source_kind(self) -> EvidenceGroup:
        table = self.space in ("table", "fact", "calc")
        if any((s.locator.kind == "table_cell") != table for s in self.alternatives):
            raise ValueError("正文/表格证据空间与源定位类型不一致")
        keys = [canonical_sha256(s.model_dump(mode="json")) for s in self.alternatives]
        if len(keys) != len(set(keys)):
            raise ValueError("等价来源重复不能增加样本或命中数")
        return self


class Binding(StrictModel):
    state: Literal["unbound", "bound"]
    corpus_sha256: Digest | None
    current_chunk_ids: list[UUIDText]
    current_fact_ids: list[UUIDText]
    current_cell_ids: list[UUIDText]

    @model_validator(mode="after")
    def explicit_status(self) -> Binding:
        identifiers = self.current_chunk_ids + self.current_fact_ids + self.current_cell_ids
        if self.state == "bound" and (self.corpus_sha256 is None or not identifiers):
            raise ValueError("bound 必须有 corpus hash 与真实运行绑定")
        if self.state == "unbound" and (self.corpus_sha256 is not None or identifiers):
            raise ValueError("未绑定不能填写伪造 ID/hash")
        return self


class AnswerSlot(StrictModel):
    slot_id: Text
    carrier: Literal["committed_fact", "deterministic_calc", "table_cell"]
    value: Number
    unit: Text
    scale: int = Field(gt=0)
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None
    fact: FactTruth | None
    calculation: Calculation | None
    cell_source: Source | None

    @model_validator(mode="after")
    def carrier_pairing(self) -> AnswerSlot:
        payloads = (self.fact, self.calculation, self.cell_source)
        selected = ("committed_fact", "deterministic_calc", "table_cell").index(self.carrier)
        if any((v is not None) != (i == selected) for i, v in enumerate(payloads)):
            raise ValueError("数值载体只能与其对应真值/公式/源格配对")
        if self.fact is not None:
            identity = self.fact.identity
            if (Decimal(self.value), self.unit, self.scale, self.currency) != (
                Decimal(self.fact.value),
                identity.unit,
                identity.scale,
                identity.currency,
            ):
                raise ValueError("Fact 答案槽与完整真值身份/值不一致")
        if self.calculation is not None:
            calc = self.calculation
            identity = calc.inputs[0].identity
            unit, scale, currency = (
                (identity.unit, identity.scale, identity.currency)
                if calc.formula_version == "absolute-delta-v1"
                else ("ratio", 1, None)
            )
            if (Decimal(self.value), self.unit, self.scale, self.currency) != (
                calc.expected_value(),
                unit,
                scale,
                currency,
            ):
                raise ValueError("Calc 答案值/单位与全部独立输入的 Decimal 计算不一致")
        if self.cell_source is not None and self.cell_source.locator.kind != "table_cell":
            raise ValueError("table_cell 数值槽不能由正文锚点承载")
        return self


class Case(StrictModel):
    gold_id: Text
    kind: Kind
    annotation_stage: Literal["retrieval_ready", "acceptance_ready"]
    query: Text
    query_family: Text
    split: Split
    document_ids: list[Text] = Field(min_length=1)
    allowed_document_ids: list[Text] = Field(min_length=1)
    intent: Literal["fact_query", "compute", "text_evidence", "diagnostic"]
    route: Literal[
        "facts", "calculation", "composite", "table_fallback", "text_retrieval", "clarify"
    ]
    requirements: list[Literal["numeric", "text", "table", "calc_inputs"]] = Field(min_length=1)
    evidence_groups: list[EvidenceGroup] = Field(min_length=1)
    financial_identities: list[FinancialIdentity]
    binding: Binding
    expected_sufficiency: Literal["sufficient", "insufficient", "ambiguous", "conflicting"] | None
    answer_slots: list[AnswerSlot] | None
    annotation_origin: Text

    @model_validator(mode="after")
    def stage_requirements(self) -> Case:
        if len(set(self.document_ids)) != len(self.document_ids) or len(
            set(self.allowed_document_ids)
        ) != len(self.allowed_document_ids):
            raise ValueError("文档范围不能重复")
        if not set(self.document_ids).issubset(self.allowed_document_ids):
            raise ValueError("全部必需证据文档必须在允许范围内")
        if len({g.group_id for g in self.evidence_groups}) != len(self.evidence_groups):
            raise ValueError("独立 required groups 不能重名")
        if len(set(self.requirements)) != len(self.requirements):
            raise ValueError("requirements 不能重复")
        if self.kind == "structured" and (
            not self.financial_identities or "numeric" not in self.requirements
        ):
            raise ValueError("Structured 必须登记完整金融身份和数值子需求")
        spaces = {g.space for g in self.evidence_groups}
        if self.kind == "narrative_single_hop" and spaces != {"narrative"}:
            raise ValueError("Narrative single-hop 必须使用正文证据组")
        if self.kind == "table_single_hop" and spaces != {"table"}:
            raise ValueError("Table single-hop 必须使用表格证据组")
        if self.route == "calculation" and "calc_inputs" not in self.requirements:
            raise ValueError("计算路由必须登记全输入需求")
        if self.annotation_stage == "acceptance_ready":
            if self.expected_sufficiency is None or self.answer_slots is None:
                raise ValueError("acceptance_ready 必须标注充分性及答案槽")
            if "numeric" in self.requirements and not self.answer_slots:
                raise ValueError("数值正例不能缺少答案槽")
            if self.kind == "structured" and any(
                s.carrier == "table_cell" for s in self.answer_slots
            ):
                raise ValueError("Structured 数值必须由 fact/calc 承载")
            if self.route == "calculation" and not any(
                s.calculation is not None for s in self.answer_slots
            ):
                raise ValueError("计算题必须提供完整公式和所有输入")
            declared = {
                canonical_sha256(i.model_dump(mode="json")) for i in self.financial_identities
            }
            if len(declared) != len(self.financial_identities):
                raise ValueError("完整金融身份声明重复")
            for slot in self.answer_slots:
                needed = (
                    [slot.fact.identity]
                    if slot.fact
                    else [f.identity for f in slot.calculation.inputs]
                    if slot.calculation
                    else []
                )
                if any(canonical_sha256(i.model_dump(mode="json")) not in declared for i in needed):
                    raise ValueError("答案/Calc 全输入未包含在声明的金融身份中")
                facts = (
                    [slot.fact]
                    if slot.fact
                    else slot.calculation.inputs
                    if slot.calculation
                    else []
                )
                space = "calc" if slot.calculation else "fact"
                groups = {
                    group.group_id: {
                        canonical_sha256(s.model_dump(mode="json")) for s in group.alternatives
                    }
                    for group in self.evidence_groups
                    if group.space == space
                }
                used: set[str] = set()
                for fact in facts:
                    source_hashes = {
                        canonical_sha256(s.model_dump(mode="json")) for s in fact.sources
                    }
                    eligible = {
                        key for key, alternatives in groups.items() if alternatives <= source_hashes
                    }
                    if not eligible or eligible & used:
                        raise ValueError("答案/Calc 每个输入必须有独立预登记的必需证据组")
                    used.update(eligible)
        sources = self.sources()
        if any(s.document_id not in self.document_ids for s in sources):
            raise ValueError("来源文档不在必需文档中")
        if any(i.document_id not in self.document_ids for i in self.identities()):
            raise ValueError("金融身份文档越出必需文档")
        return self

    def sources(self) -> list[Source]:
        result = [s for g in self.evidence_groups for s in g.alternatives]
        for slot in self.answer_slots or []:
            if slot.fact is not None:
                result.extend(slot.fact.sources)
            if slot.calculation is not None:
                result.extend(s for f in slot.calculation.inputs for s in f.sources)
            if slot.cell_source is not None:
                result.append(slot.cell_source)
        return result

    def identities(self) -> list[FinancialIdentity]:
        result = list(self.financial_identities)
        for slot in self.answer_slots or []:
            if slot.fact is not None:
                result.append(slot.fact.identity)
            if slot.calculation is not None:
                result.extend(f.identity for f in slot.calculation.inputs)
        return result


class NegativeControl(StrictModel):
    control_id: Text
    category: Literal[
        "ambiguous",
        "no_evidence",
        "missing_fact",
        "unknown_metric",
        "zero_denominator",
        "unknown_unit",
        "incomparable_period",
    ]
    query: Text
    query_family: Text
    split: Split
    document_ids: list[Text] = Field(min_length=1)
    expected_sufficiency: Literal["insufficient", "ambiguous", "conflicting"]
    reason: Text
    annotation_origin: Text


class GoldManifest(StrictModel):
    schema_version: Literal["p3-gold-v1"]
    dataset_id: Text
    purpose: Literal["pilot", "formal"]
    quote_normalization_version: Literal["quote-norm-v1"]
    documents: list[Document] = Field(min_length=1)
    cases: list[Case] = Field(min_length=1)
    negative_controls: list[NegativeControl]

    @model_validator(mode="after")
    def references_and_isolation(self) -> GoldManifest:
        docs = {d.document_id: d for d in self.documents}
        if len(docs) != len(self.documents) or len(
            {d.source_sha256 for d in self.documents}
        ) != len(docs):
            raise ValueError("文档 ID/hash 重复；镜像/格式副本不扩充文档分母")
        if len({c.gold_id for c in self.cases}) != len(self.cases):
            raise ValueError("gold_id 重复")
        if len({c.control_id for c in self.negative_controls}) != len(self.negative_controls):
            raise ValueError("control_id 重复")
        family_splits: dict[str, str] = {}
        for doc in self.documents:
            prior = family_splits.setdefault(doc.family_id, doc.split)
            if prior != doc.split:
                raise ValueError("文档家族跨 split")
        query_splits: dict[str, str] = {}
        scoped_cases: list[Case | NegativeControl] = [*self.cases, *self.negative_controls]
        for case in scoped_cases:
            prior = query_splits.setdefault(case.query_family, case.split)
            if prior != case.split:
                raise ValueError("query family 跨 split")
            identifiers = case.allowed_document_ids if isinstance(case, Case) else case.document_ids
            if any(d not in docs or docs[d].split != case.split for d in identifiers):
                raise ValueError("题目引用未知或跨 split 文档")
        for case in self.cases:
            for source in case.sources():
                doc = docs[source.document_id]
                if source.source_sha256 != doc.source_sha256:
                    raise ValueError("源片段 hash 与 source roster 不一致")
                if doc.source_kind == "native_pdf" and source.locator.page is None:
                    raise ValueError("PDF 来源必须有真实几何坐标")
                if doc.source_kind == "html_filing" and source.locator.page is not None:
                    raise ValueError("HTML 来源不能编造 PDF 页码")
            if any(i.entity_key != docs[i.document_id].entity_key for i in case.identities()):
                raise ValueError("完整金融身份主体与文档不一致")
        return self

    def readiness(self, *, require_bindings: bool = False) -> list[str]:
        failures = []
        if self.purpose != "formal":
            failures.append("pilot 不关闭 P3 正式验收")
        if Counter(c.kind for c in self.cases) != EXPECTED_TYPES:
            failures.append("正式题集必须为 200 条及 60/50/50/40 固定类型分母")
        if any(c.annotation_stage != "acceptance_ready" for c in self.cases):
            failures.append("正式验收要求全部 acceptance_ready")
        if sum(d.split == "holdout" for d in self.documents) * 5 < len(self.documents):
            failures.append("真正未见 Holdout 文档比例不足 20%")
        for split in ("dev", "holdout"):
            selected = [c for c in self.cases if c.split == split]
            if {c.kind for c in selected} != set(EXPECTED_TYPES):
                failures.append(f"{split} 题型覆盖不完整")
            for market in ("SEC", "A_SHARE"):
                if not any(
                    d.market == market
                    and d.split == split
                    and any(d.document_id in c.document_ids for c in selected)
                    for d in self.documents
                ):
                    failures.append(f"{split}/{market} 关键切片为空")
        if {c.category for c in self.negative_controls} != set(CONTROL_TYPES):
            failures.append("独立负例控制类型不完整")
        controls: Counter[tuple[str, str]] = Counter(
            (c.split, c.category) for c in self.negative_controls
        )
        if any(
            controls[(split, category)] < 3
            for split in ("train", "dev", "holdout")
            for category in CONTROL_TYPES
        ):
            failures.append("v0.3 提议要求 Train/Dev/Holdout 七类独立负例每类至少 3 条")
        if require_bindings and any(c.binding.state != "bound" for c in self.cases):
            failures.append("运行 binding 未完成；不得跑 ceiling 或正式候选")
        return failures


class AccessManifest(StrictModel):
    schema_version: Literal["p3-gold-access-v1"]
    artifact_sha256: Digest
    visibility: Literal["public_train_dev", "sealed_holdout"]
    prepared_by: Literal["engineer", "project_owner"]

    @model_validator(mode="after")
    def sealed_owner(self) -> AccessManifest:
        if self.visibility == "sealed_holdout" and self.prepared_by != "project_owner":
            raise ValueError("封存准备入口须登记项目负责人")
        return self


def load_gold(path: Path, access_path: Path, *, operator: str) -> tuple[GoldManifest, str]:
    access = AccessManifest.model_validate(read_json(access_path.read_bytes()))
    if operator not in ("engineer", "project_owner"):
        raise ValueError("未知操作角色")
    if access.visibility == "sealed_holdout" and operator != "project_owner":
        raise PermissionError("工程方禁止读取封存输入；在读取 Gold 文件前拒绝")
    data = path.read_bytes()
    digest = content_sha256(data)
    if digest != access.artifact_sha256:
        raise ValueError("访问清单与 Gold 内容 hash 不一致")
    manifest = GoldManifest.model_validate(read_json(data))
    if (
        any(d.split == "holdout" for d in manifest.documents)
        and access.visibility != "sealed_holdout"
    ):
        raise ValueError("Holdout 不得伪装成工程公开数据")
    return manifest, digest


def write_schemas(root: Path) -> None:
    if QUOTE_NORMALIZATION_VERSION != "quote-norm-v1":
        raise ValueError("运行时引用版本变化，须先升 Gold 契约版本")
    for model, name in ((GoldManifest, "gold-v1"), (AccessManifest, "gold-access-v1")):
        path = root / f"docs/evaluation/p3/{name}.schema.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(
            (json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n").encode()
        )
