"""版本化尽调契约：身份、来源和未评估语义先于规则及报告生成。

容器使用 tuple，frozen 不留下可变 list/dict；财务 Decimal 的 JSON 形态只能是
十进制字符串。数值/文本来源身份都进入摘要，捕获时间等运输元数据另行保存。
"""

from __future__ import annotations

import hashlib
import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self, cast
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from app.facts.models import Agreement, PeriodType, Scope
from app.ingest.normalize import parse_number
from app.runs.canonical import canonical_args_sha256, to_storable

if TYPE_CHECKING:
    from app.facts.note_semantics import NoteValue


def decimal_text(value: Decimal) -> str:
    """复用 P4 值规范化；不调用受 Decimal context 精度影响的 normalize。"""
    result = to_storable(value)
    if not isinstance(result, str):
        raise ValueError("Decimal 规范化未返回字符串")
    return result


def _decimal_input(value: object) -> object:
    if not isinstance(value, (str, Decimal)):
        raise ValueError("财务值只接受 Decimal 或十进制字符串，禁止 float/int/bool")
    if isinstance(value, str) and not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
        raise ValueError("财务 JSON 数值必须是十进制字符串")
    return value


def _finite(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("非有限数值不能进入尽调契约")
    return value


FinancialDecimal = Annotated[
    Decimal,
    BeforeValidator(_decimal_input),
    AfterValidator(_finite),
    PlainSerializer(decimal_text, return_type=str, when_used="json"),
]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Name = Annotated[str, Field(min_length=1, max_length=500, pattern=r".*\S.*")]


class FrozenContract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    @property
    def sha256(self) -> str:
        return canonical_args_sha256(self.model_dump(mode="json"))


class GapReason(StrEnum):
    MISSING_INPUT = "missing_input"
    AMBIGUOUS = "ambiguous"
    SOURCE_CONFLICT = "source_conflict"
    SCOPE_MISMATCH = "scope_mismatch"
    PERIOD_INCOMPARABLE = "period_incomparable"
    SOURCE_MISMATCH = "source_mismatch"
    SOURCE_UNAVAILABLE = "source_unavailable"
    POLICY_UNCONFIGURED = "policy_unconfigured"
    RESOURCE_LIMIT = "resource_limit"
    EXECUTION_ERROR = "execution_error"


class AnalysisPeriod(FrozenContract):
    kind: PeriodType
    start: date | None
    end: date

    @model_validator(mode="after")
    def valid_period(self) -> Self:
        if self.kind == PeriodType.POINT_IN_TIME:
            if self.start is not None:
                raise ValueError("时点不能携带期间起点")
        elif self.start is None or self.start > self.end:
            raise ValueError("期间/平均数必须有有效起止日期")
        return self


class DocumentRef(FrozenContract):
    doc_id: UUID
    file_sha256: Sha256
    version: int = Field(ge=1, strict=True)
    source_kind: Literal["html_filing", "native_pdf", "scanned_pdf"]
    original_bytes: int = Field(ge=1, strict=True)
    parser_version: Name


class SubjectNameSnapshot(FrozenContract):
    """发布版本内的企业名称快照。

    名称只来自冻结申报文件本身（SEC 封面 `dei:EntityRegistrantName` 等），
    并绑定该文件摘要；不读取可变的 `entities.name`，也不从文件名或路径推导。
    历史报告没有此字段时保持为空，由阅读端明确提示“未记录企业名称”。
    """

    schema_version: Literal["p5-subject-name-v1"] = "p5-subject-name-v1"
    name: str = Field(min_length=1, max_length=256)
    source: Literal["sec-registrant-name", "ifrs-entity-name", "cn-pdf-issuer-name"]
    document_sha256: Sha256

    @model_validator(mode="after")
    def normalized_name(self) -> Self:
        name = " ".join(self.name.split())
        if not name or not re.search(r"[^\W\d_]", name, re.UNICODE):
            raise ValueError("企业名称必须包含可读字符")
        if any(ord(char) < 32 for char in name):
            raise ValueError("企业名称不能包含控制字符")
        object.__setattr__(self, "name", name)
        return self


class AnalysisScope(FrozenContract):
    schema_version: Literal["p5-analysis-scope-v1"] = "p5-analysis-scope-v1"
    entity_id: UUID
    scope: Scope
    currency: Name
    periods: tuple[AnalysisPeriod, ...] = Field(min_length=1)
    documents: tuple[DocumentRef, ...] = Field(min_length=1, max_length=100)
    subject_name: SubjectNameSnapshot | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def unique_scope(self) -> Self:
        if len({p.sha256 for p in self.periods}) != len(self.periods):
            raise ValueError("重复分析期间")
        if len({d.doc_id for d in self.documents}) != len(self.documents):
            raise ValueError("重复文档身份")
        if len({d.file_sha256 for d in self.documents}) != len(self.documents):
            raise ValueError("同一文件不能以多个文档身份重复进入范围")
        if self.subject_name is not None:
            matched = [
                d for d in self.documents if d.file_sha256 == self.subject_name.document_sha256
            ]
            if len(matched) != 1:
                raise ValueError("企业名称必须绑定本范围内唯一冻结文件")
            expected_kind = (
                "native_pdf" if self.subject_name.source == "cn-pdf-issuer-name" else "html_filing"
            )
            if matched[0].source_kind != expected_kind:
                raise ValueError("申报主体名称与冻结文件格式不一致")
        object.__setattr__(self, "periods", tuple(sorted(self.periods, key=lambda p: p.sha256)))
        object.__setattr__(
            self, "documents", tuple(sorted(self.documents, key=lambda d: str(d.doc_id)))
        )
        return self


class SourceEnvironment(FrozenContract):
    binding_sha256: Sha256
    schema_sha256: Sha256
    migration_revisions: tuple[Name, ...] = Field(min_length=1)
    validation_version: Name


class DecimalPolicy(FrozenContract):
    """计算用例必须显式应用此 context；存储规范化本身不舍入。"""

    precision: int = Field(ge=1, le=1000, strict=True)
    rounding: Literal["ROUND_HALF_EVEN", "ROUND_HALF_UP", "ROUND_DOWN"]
    version: Name


class NoteNormalizationProof(FrozenContract):
    version: Literal[
        "p5-b3-note-value-v1",
        "p5-b3-note-value-v2",
        "p5-b4-note-zero-v1",
        "p5-b52-fee-expense-v1",
        "p5-b52-esef-fee-expense-v1",
        "p5-b52-esef-text-fee-v1",
    ] = "p5-b3-note-value-v1"
    payload_json: str = Field(min_length=1, max_length=2 * 1024 * 1024)
    payload_sha256: Sha256


class TextSourceLocator(FrozenContract):
    disclosure_id: str = Field(min_length=1)
    element_id: str = Field(min_length=1)
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)
    row_text: str = Field(min_length=1)


class CellSource(FrozenContract):
    kind: Literal["table_cell", "html_text"] = "table_cell"
    doc_id: UUID
    file_sha256: Sha256
    table_id: UUID
    table_ordinal: int = Field(ge=0, strict=True)
    cell_id: UUID
    row: int = Field(ge=0, strict=True)
    col: int = Field(ge=0, strict=True)
    chunk_id: UUID
    page: int | None = Field(default=None, ge=1, strict=True)
    bbox: tuple[FinancialDecimal, FinancialDecimal, FinancialDecimal, FinancialDecimal] | None = (
        None
    )
    raw_text: str = Field(min_length=1)
    raw_sha256: Sha256
    header_path: tuple[str, ...]
    cell_value: FinancialDecimal
    normalization_proof: NoteNormalizationProof | None = None
    text_locator: TextSourceLocator | None = None

    @model_serializer(mode="wrap")
    def serialize_optional_proof(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        result: dict[str, Any] = handler(self)
        if self.normalization_proof is None:
            result.pop("normalization_proof", None)
        if self.text_locator is None:
            result.pop("text_locator", None)
        return result

    def qualified_note_value(self) -> NoteValue | None:
        if self.normalization_proof is None:
            return None
        from app.diligence.note_values import qualified_note_value

        return qualified_note_value(
            self.normalization_proof.payload_json,
            self.normalization_proof.payload_sha256,
            self.file_sha256,
            self.table_ordinal,
            self.row,
            self.col,
            self.raw_text,
            self.normalization_proof.version,
        )

    @model_validator(mode="after")
    def valid_source(self) -> Self:
        if hashlib.sha256(self.raw_text.encode()).hexdigest() != self.raw_sha256:
            raise ValueError("原文内容与摘要不一致")
        note = self.qualified_note_value()
        from app.facts.note_fees_esef_text import TEXT_PROOF

        text_proof = self.normalization_proof is not None and (
            self.normalization_proof.version == TEXT_PROOF
        )
        if (self.kind == "html_text") != text_proof or (
            self.text_locator is not None
        ) != text_proof:
            raise ValueError("定位文本必须携带专用原文证明和 DOM 定位")
        visible = parse_number(self.raw_text)
        if text_proof:
            from app.diligence.note_values import qualified_text_anchor
            from app.facts.note_fees_esef_layout import swedish_amount

            proof = cast(NoteNormalizationProof, self.normalization_proof)
            locator = cast(TextSourceLocator, self.text_locator)
            if locator.model_dump() != qualified_text_anchor(
                proof.payload_json, proof.payload_sha256, self.row, self.col
            ):
                raise ValueError("DOM 定位与冻结原始文本不一致")
            visible = swedish_amount(self.raw_text)
        fixed_zero = (
            self.normalization_proof is not None
            and self.normalization_proof.version == "p5-b4-note-zero-v1"
            and note is not None
            and note.value == self.cell_value == 0
        )
        if visible != self.cell_value and not fixed_zero:
            raise ValueError("源格数值与保留原文不一致，不能只改值和快照摘要")
        if self.page is not None and self.bbox is None:
            raise ValueError("PDF 页定位必须携带 bbox")
        if self.bbox and (self.bbox[0] > self.bbox[2] or self.bbox[1] > self.bbox[3]):
            raise ValueError("bbox 坐标顺序非法")
        return self


class NarrativeSource(FrozenContract):
    kind: Literal["narrative"] = "narrative"
    doc_id: UUID
    file_sha256: Sha256
    chunk_id: UUID
    block_ids: tuple[UUID, ...] = Field(min_length=1)
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)
    raw_text: str = Field(min_length=1)
    raw_sha256: Sha256
    page: int | None = Field(default=None, ge=1, strict=True)
    source_anchor: Name | None

    @model_validator(mode="after")
    def valid_quote(self) -> Self:
        if self.end - self.start != len(self.raw_text):
            raise ValueError("原文片段的字符区间与内容长度不一致")
        if hashlib.sha256(self.raw_text.encode()).hexdigest() != self.raw_sha256:
            raise ValueError("原文片段摘要不一致")
        if self.page is None and self.source_anchor is None:
            raise ValueError("原文片段必须有 PDF 页或结构化原文锚点")
        return self


class SnapshotFact(FrozenContract):
    fact_id: UUID
    entity_id: UUID
    metric_code: Name
    scope: Scope
    period: AnalysisPeriod
    unit: Name
    scale: int = Field(gt=0, strict=True)
    currency: Name
    value: FinancialDecimal
    label: str
    extractor: Literal["rule", "llm", "xbrl"]
    confidence: FinancialDecimal = Field(ge=0, le=1)
    unit_source: Literal["table", "inherited"]
    period_precision: Literal["exact"]
    xbrl_agreement: Agreement
    source_authority: Name
    source_format: Name
    source: CellSource

    def matches_period(self, period: AnalysisPeriod) -> bool:
        if self.period == period:
            return True
        return (
            self.metric_code == "cash_at_end_of_period"
            and self.period.kind is PeriodType.POINT_IN_TIME
            and period.kind is PeriodType.DURATION
            and self.period.end == period.end
        )

    @model_validator(mode="after")
    def same_source_value(self) -> Self:
        note = self.source.qualified_note_value()
        if note is not None:
            if (
                self.scope != Scope.CONSOLIDATED
                or self.source_authority != "note"
                or (
                    self.metric_code,
                    self.value,
                    self.unit,
                    self.scale,
                    self.currency,
                    self.period.kind,
                    self.period.start,
                    self.period.end,
                )
                != (
                    note.metric_code,
                    note.value,
                    note.unit,
                    note.scale,
                    note.currency,
                    note.period_type,
                    note.period_start,
                    note.period_end,
                )
            ):
                raise ValueError("事实身份或金额与原始附注归一证明不一致")
        elif self.value != self.source.cell_value:
            raise ValueError("事实原值与源格数值不一致")
        if self.xbrl_agreement == Agreement.MISMATCH:
            raise ValueError("独立来源冲突事实不能作为合格计算输入")
        return self

    @property
    def identity(self) -> tuple[object, ...]:
        return (
            self.entity_id,
            self.metric_code,
            self.scope,
            self.period,
            self.unit,
            self.scale,
            self.currency,
        )


class InputGap(FrozenContract):
    reason: GapReason
    detail: Name
    fact_id: UUID | None = None


class FactsSnapshot(FrozenContract):
    schema_version: Literal["p5-facts-snapshot-v1"] = "p5-facts-snapshot-v1"
    analysis: AnalysisScope
    environment: SourceEnvironment
    decimal_policy: DecimalPolicy
    facts: tuple[SnapshotFact, ...]
    gaps: tuple[InputGap, ...] = ()

    @model_validator(mode="after")
    def bound_inputs(self) -> Self:
        docs = {d.doc_id: d for d in self.analysis.documents}
        if len({f.fact_id for f in self.facts}) != len(self.facts):
            raise ValueError("重复 fact_id")
        identities = [f.identity for f in self.facts]
        if len(set(identities)) != len(identities):
            raise ValueError("同一事实身份有多个输入，必须先处理歧义")
        for fact in self.facts:
            doc = docs.get(fact.source.doc_id)
            if doc is None or doc.file_sha256 != fact.source.file_sha256:
                raise ValueError("事实来源不属于冻结文档及版本")
            if (fact.entity_id, fact.scope, fact.currency) != (
                self.analysis.entity_id,
                self.analysis.scope,
                self.analysis.currency,
            ):
                raise ValueError("事实主体/口径/币种超出分析范围")
            if not any(fact.matches_period(period) for period in self.analysis.periods):
                raise ValueError("事实期间超出分析范围")
        object.__setattr__(self, "facts", tuple(sorted(self.facts, key=lambda f: str(f.fact_id))))
        object.__setattr__(self, "gaps", tuple(sorted(self.gaps, key=lambda g: g.sha256)))
        return self


class SnapshotArtifact(FrozenContract):
    schema_version: Literal["p5-snapshot-artifact-v1"] = "p5-snapshot-artifact-v1"
    snapshot_sha256: Sha256
    snapshot: FactsSnapshot

    @model_validator(mode="after")
    def check_digest(self) -> Self:
        if self.snapshot.sha256 != self.snapshot_sha256:
            raise ValueError("事实快照摘要不一致")
        return self


class RuleInput(FrozenContract):
    role: Name
    metric_codes: tuple[Name, ...] = Field(min_length=1)
    periods_required: int = Field(ge=1, le=3, strict=True)
    period_kind: PeriodType


class RuleDefinition(FrozenContract):
    code: Annotated[str, Field(pattern=r"^R(?:0[1-9]|1[0-3])$")]
    version: Literal["1"] = "1"
    title: Name
    inputs: tuple[RuleInput, ...]
    evidence_requirements: tuple[Name, ...] = ()
    policies_required: tuple[Name, ...] = ()
    implementation: Literal["contract_only"] = "contract_only"

    @model_validator(mode="after")
    def unique_roles(self) -> Self:
        if len({i.role for i in self.inputs}) != len(self.inputs):
            raise ValueError("规则输入角色重复")
        return self


class RuleOutcome(StrEnum):
    TRIGGERED = "triggered"
    CLEAR = "clear"
    NOT_APPLICABLE = "not_applicable"
    UNASSESSED = "unassessed"


class RuleEvaluation(FrozenContract):
    rule_code: Name
    rule_version: Name
    snapshot_sha256: Sha256
    outcome: RuleOutcome
    input_fact_ids: tuple[UUID, ...]
    reason: GapReason | None
    explanation: Name
    policy_sha256: Sha256 | None

    @model_validator(mode="after")
    def explicit_outcome(self) -> Self:
        if len(set(self.input_fact_ids)) != len(self.input_fact_ids):
            raise ValueError("规则输入身份重复")
        if self.outcome == RuleOutcome.UNASSESSED and self.reason is None:
            raise ValueError("未评估必须带原因")
        if self.outcome in (RuleOutcome.TRIGGERED, RuleOutcome.CLEAR) and (
            self.reason is not None or not self.input_fact_ids or self.policy_sha256 is None
        ):
            raise ValueError("已评估结果必须有输入/政策且不能带缺口原因")
        return self


class FormulaInput(FrozenContract):
    role: Name
    fact_id: UUID


class NumericClaim(FrozenContract):
    claim_id: UUID
    snapshot_sha256: Sha256
    value: FinancialDecimal
    unit: Name
    scale: int = Field(gt=0, strict=True)
    currency: Name
    entity_id: UUID
    scope: Scope
    period: AnalysisPeriod
    source_kind: Literal["fact", "table_cell", "calculation"]
    source_id: UUID | None
    formula_id: Name | None
    formula_version: Name | None
    inputs: tuple[FormulaInput, ...] = ()

    @model_validator(mode="after")
    def legal_provenance(self) -> Self:
        if self.source_kind == "calculation":
            if self.source_id is not None or not self.formula_id or not self.formula_version:
                raise ValueError("派生值不冒充原文格，必须有公式身份/版本")
            if not self.inputs or len({i.role for i in self.inputs}) != len(self.inputs):
                raise ValueError("派生值必须有唯一角色的完整输入链")
        elif self.source_id is None or self.formula_id or self.formula_version or self.inputs:
            raise ValueError("直接值必须只有直接来源")
        return self


class HypothesisStatus(StrEnum):
    OPEN = "open"
    LOW_CONFIDENCE = "low_confidence"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class EvidenceLink(FrozenContract):
    evidence_id: UUID
    hypothesis_id: UUID
    polarity: Literal["supports", "refutes"]
    source_id: UUID
    source_sha256: Sha256
    source_kind: Literal["fact", "table_cell", "narrative", "calculation", "peer_stat"]
    citation_ids: tuple[UUID, ...] = Field(min_length=1)
    judgment: Name
    judge_id: Name
    qualification_sha256: Sha256


class Hypothesis(FrozenContract):
    hypothesis_id: UUID
    revision: int = Field(ge=1, strict=True)
    predecessor_sha256: Sha256 | None
    kind: Literal["observation", "cause"]
    statement: Name
    status: HypothesisStatus
    evidence: tuple[EvidenceLink, ...]
    reason: Name

    @model_validator(mode="after")
    def qualified_judgment(self) -> Self:
        if self.revision == 1 and self.predecessor_sha256 is not None:
            raise ValueError("初次判断不能有前序修订")
        if self.revision > 1 and self.predecessor_sha256 is None:
            raise ValueError("修订必须保留前序判断摘要")
        if any(e.hypothesis_id != self.hypothesis_id for e in self.evidence):
            raise ValueError("证据属于其他命题")
        if len({e.evidence_id for e in self.evidence}) != len(self.evidence):
            raise ValueError("证据身份重复")
        needed = {HypothesisStatus.CONFIRMED: "supports", HypothesisStatus.REJECTED: "refutes"}.get(
            self.status
        )
        if needed and not any(e.polarity == needed for e in self.evidence):
            raise ValueError("终态必须有对应命题的支持/反对证据")
        return self


class Citation(FrozenContract):
    citation_id: UUID
    source: Annotated[CellSource | NarrativeSource, Field(discriminator="kind")]
    claim_ids: tuple[UUID, ...]
    supports: Name


class Finding(FrozenContract):
    finding_id: UUID
    hypothesis_id: UUID
    assertion: Name
    severity: Literal["low", "medium", "high", "critical"]
    evidence_strength: Literal["insufficient", "qualified"]
    verified: bool = Field(strict=True)
    claim_ids: tuple[UUID, ...]
    citation_ids: tuple[UUID, ...]

    @model_validator(mode="after")
    def no_unsupported_assertion(self) -> Self:
        if self.verified and (not self.citation_ids or self.evidence_strength != "qualified"):
            raise ValueError("正式断言必须有合格引用")
        if self.severity in ("high", "critical") and not self.verified:
            raise ValueError("无依据重大断言须留作待核实命题")
        return self


class ReportSection(FrozenContract):
    name: Name
    status: Literal["completed", "unassessed", "not_applicable"]
    gap: InputGap | None

    @model_validator(mode="after")
    def visible_gap(self) -> Self:
        if (self.status == "unassessed") != (self.gap is not None):
            raise ValueError("未评估章节必须有且只有明确缺口")
        return self


class AnalysisReport(FrozenContract):
    schema_version: Literal["p5-analysis-report-v1"] = "p5-analysis-report-v1"
    snapshot_sha256: Sha256
    policy_sha256: Sha256
    status: Literal["completed", "degraded"]
    sections: tuple[ReportSection, ...] = Field(min_length=1)
    evaluations: tuple[RuleEvaluation, ...]
    claims: tuple[NumericClaim, ...]
    hypotheses: tuple[Hypothesis, ...]
    findings: tuple[Finding, ...]
    citations: tuple[Citation, ...]

    @model_validator(mode="after")
    def coherent_references(self) -> Self:
        for group, attr in (
            (self.claims, "claim_id"),
            (self.hypotheses, "hypothesis_id"),
            (self.findings, "finding_id"),
            (self.citations, "citation_id"),
        ):
            if len({getattr(item, attr) for item in group}) != len(group):
                raise ValueError("报告成员身份重复")
        claims = {c.claim_id for c in self.claims}
        citations = {c.citation_id for c in self.citations}
        hypotheses = {h.hypothesis_id for h in self.hypotheses}
        if len({s.name for s in self.sections}) != len(self.sections):
            raise ValueError("报告章节重复")
        if self.status == "completed" and any(s.status == "unassessed" for s in self.sections):
            raise ValueError("未评估章节不能伪装成完整报告")
        if any(c.snapshot_sha256 != self.snapshot_sha256 for c in self.claims) or any(
            e.snapshot_sha256 != self.snapshot_sha256 for e in self.evaluations
        ):
            raise ValueError("报告混入其他快照")
        for finding in self.findings:
            if (
                finding.hypothesis_id not in hypotheses
                or not set(finding.claim_ids) <= claims
                or not set(finding.citation_ids) <= citations
            ):
                raise ValueError("发现存在悬空命题/数字/引用")
            for claim_id in finding.claim_ids:
                if not any(
                    c.citation_id in finding.citation_ids and claim_id in c.claim_ids
                    for c in self.citations
                ):
                    raise ValueError("发现的数字缺少对应引用")
        if any(not set(c.claim_ids) <= claims for c in self.citations):
            raise ValueError("引用指向不存在的数字")
        for hypothesis in self.hypotheses:
            if any(not set(e.citation_ids) <= citations for e in hypothesis.evidence):
                raise ValueError("命题证据存在悬空引用")
        for finding in self.findings:
            hypothesis = next(
                h for h in self.hypotheses if h.hypothesis_id == finding.hypothesis_id
            )
            if finding.verified and hypothesis.status != HypothesisStatus.CONFIRMED:
                raise ValueError("已核实发现必须来自已确认命题")
        return self
