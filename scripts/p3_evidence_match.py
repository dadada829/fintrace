"""P3 Task 2：独立源快照上的统一证据覆盖判定；不做检索、调参或正式验收。"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from pydantic import Field, model_validator

from app.ingest.normalize import parse_number
from scripts.p3_gold_contract import (
    AnswerSlot,
    Case,
    Digest,
    Document,
    EvidenceGroup,
    FactTruth,
    Locator,
    Source,
    StrictModel,
    Text,
    canonical_sha256,
    content_sha256,
    normalize_quote,
)

MATCH_VERSION = "evidence-match-v1"
LOCATOR_VERSION = "locator-v1"


class SourceUnit(StrictModel):
    """从原文重放的原子块/原格；上下文同样保留真实定位，不从 row_qi 取引文。"""

    document_id: Text
    source_sha256: Digest
    locator: Locator
    quote: Text
    quote_sha256: Digest
    is_header: bool
    row_span: int = Field(ge=1)
    col_span: int = Field(ge=1)

    @model_validator(mode="after")
    def integrity(self) -> SourceUnit:
        if (
            not normalize_quote(self.quote)
            or content_sha256(normalize_quote(self.quote).encode()) != self.quote_sha256
        ):
            raise ValueError("源单元引用摘要与 quote-norm-v1 不一致")
        if self.locator.kind != "table_cell" and (
            (self.row_span, self.col_span) != (1, 1) or self.is_header
        ):
            raise ValueError("正文不得编造单元格跨度")
        return self

    @property
    def key(self) -> str:
        return canonical_sha256(self.model_dump(mode="json"))


class SourceContext(StrictModel):
    """PDF 原格到原页字形的显式映射，片段本身的 quote 不被改写。"""

    cell_key: Digest
    row_label_keys: list[Digest] = Field(min_length=1)
    period_header_keys: list[Digest] = Field(min_length=1)
    row_label_joiner: Literal["", " "]
    period_header_joiner: Literal["", " "]


class SourceCatalog(StrictModel):
    """独立来源目录。此离线记录不代替 Task 5/6 的实库 fingerprint guard。"""

    schema_version: Literal["p3-match-source-v1"]
    parser_version: Text
    locator_version: Literal["locator-v1"]
    normalization_version: Literal["quote-norm-v1"]
    documents: list[Document] = Field(min_length=1)
    units: list[SourceUnit] = Field(min_length=1)
    contexts: list[SourceContext] = Field(default_factory=list)

    @model_validator(mode="after")
    def source_bindings(self) -> SourceCatalog:
        docs = {doc.document_id: doc for doc in self.documents}
        if len(docs) != len(self.documents):
            raise ValueError("来源文档身份重复")
        if len({unit.key for unit in self.units}) != len(self.units):
            raise ValueError("原子来源重复")
        locations: set[str] = set()
        for unit in self.units:
            doc = docs.get(unit.document_id)
            if doc is None or doc.source_sha256 != unit.source_sha256:
                raise ValueError("原子来源未绑定文档字节")
            if doc.source_kind == "html_filing" and unit.locator.page is not None:
                raise ValueError("HTML 原子来源不能带 PDF 几何")
            if doc.source_kind == "native_pdf" and unit.locator.page is None:
                raise ValueError("PDF 原子来源必须有原页和坐标")
            key = canonical_sha256([unit.document_id, unit.locator.model_dump(mode="json")])
            if key in locations:
                raise ValueError("同一稳定位置出现多份原文，来源目录歧义")
            locations.add(key)
        index = {unit.key: unit for unit in self.units}
        if len({context.cell_key for context in self.contexts}) != len(self.contexts):
            raise ValueError("原格上下文映射重复")
        for context in self.contexts:
            cell = index.get(context.cell_key)
            if cell is None or cell.locator.kind != "table_cell" or cell.locator.bbox is None:
                raise ValueError("字形上下文必须绑定真实 PDF 原格")
            for kind, keys in (
                ("label", context.row_label_keys),
                ("header", context.period_header_keys),
            ):
                if len(set(keys)) != len(keys):
                    raise ValueError("字形片段不得重复凑上下文")
                boxes = []
                for key in keys:
                    fragment = index.get(key)
                    if (
                        fragment is None
                        or fragment.document_id != cell.document_id
                        or fragment.locator.kind != "pdf_region"
                        or fragment.locator.page != cell.locator.page
                        or fragment.locator.bbox is None
                    ):
                        raise ValueError("上下文必须是同页真实 PDF 区域")
                    boxes.append(fragment.locator.bbox)
                x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
                x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
                cx0, cy0, cx1, cy1 = cell.locator.bbox
                if kind == "label" and not (x1 <= cx0 and y0 < cy1 and cy0 < y1):
                    raise ValueError("行标签必须在原格左侧同一行带")
                if kind == "header" and not (y1 <= cy0 and x0 < cx1 and cx0 < x1):
                    raise ValueError("期间字形必须在原格上方对应列带")
        return self

    @property
    def fingerprint(self) -> str:
        payload = self.model_dump(mode="json")
        payload["documents"] = sorted(payload["documents"], key=lambda d: d["document_id"])
        payload["units"] = sorted(payload["units"], key=canonical_sha256)
        payload["contexts"] = sorted(payload["contexts"], key=canonical_sha256)
        return canonical_sha256(payload)


class SourceReference(StrictModel):
    unit_key: Digest
    quote: Text


class MatchCandidate(StrictModel):
    candidate_id: Text
    catalog_sha256: Digest
    parser_version: Text
    locator_version: Literal["locator-v1"]
    normalization_version: Literal["quote-norm-v1"]
    space: Literal["narrative", "table", "fact", "calc"]
    table_kind: Literal["row", "intro"] | None
    references: list[SourceReference] = Field(min_length=1)
    fact: FactTruth | None
    calculation: AnswerSlot | None

    @model_validator(mode="after")
    def carrier_pairing(self) -> MatchCandidate:
        if (self.fact is not None) != (self.space == "fact"):
            raise ValueError("Fact 类型与完整事实载体必须配对")
        if (self.calculation is not None) != (self.space == "calc"):
            raise ValueError("Calc 类型与完整计算载体必须配对")
        if self.calculation is not None and self.calculation.carrier != "deterministic_calc":
            raise ValueError("Calc 必须提供 deterministic_calc 载体")
        if (self.table_kind is not None) != (self.space == "table"):
            raise ValueError("仅 Table 类型声明 row/intro")
        if len({ref.unit_key for ref in self.references}) != len(self.references):
            raise ValueError("重复来源引用不能充当独立证据")
        return self


@dataclass(frozen=True)
class MatchResult:
    hit: bool
    group_id: str
    source_keys: tuple[str, ...] = ()
    reason: str | None = None


def _contains_once(whole: str, part: str) -> bool:
    """只接受可唯一定位的子引文；数字/词不能在更长 token 内假命中。"""
    if not whole or not part:
        return False
    starts = []
    offset = 0
    while (position := whole.find(part, offset)) >= 0:
        left = whole[position - 1] if position else ""
        end = position + len(part)
        right = whole[end] if end < len(whole) else ""
        valid = not (part[0].isascii() and part[0].isalnum() and left.isascii() and left.isalnum())
        valid = valid and not (
            part[-1].isascii() and part[-1].isalnum() and right.isascii() and right.isalnum()
        )
        if part[0].isdigit() and left in ("-", "+", "(", ".", ","):
            valid = False
        if part[-1].isdigit() and right in (".", ",", "%", ")"):
            valid = False
        if valid:
            starts.append(position)
        offset = position + 1
    return len(starts) == 1


def _locator_covers(actual: Locator, gold: Locator) -> bool:
    if actual.kind != gold.kind:
        return False
    if actual.kind == "html_anchor":
        return actual.source_anchor == gold.source_anchor
    if actual.kind == "table_cell" and (actual.table_ordinal, actual.row, actual.col) != (
        gold.table_ordinal,
        gold.row,
        gold.col,
    ):
        return False
    if gold.page is not None:
        if actual.page != gold.page or actual.bbox is None or gold.bbox is None:
            return False
        ax0, ay0, ax1, ay1 = (Decimal(str(v)) for v in actual.bbox)
        gx0, gy0, gx1, gy1 = (Decimal(str(v)) for v in gold.bbox)
        if not (ax0 <= gx0 < gx1 <= ax1 and ay0 <= gy0 < gy1 <= ay1):
            return False
    return True


def _units(
    candidate: MatchCandidate, catalog: SourceCatalog, case: Case
) -> tuple[list[SourceUnit], str | None]:
    if candidate.catalog_sha256 != catalog.fingerprint:
        return [], "source_catalog_mismatch"
    if candidate.parser_version != catalog.parser_version:
        return [], "parser_version_mismatch"
    index = {unit.key: unit for unit in catalog.units}
    found = []
    for ref in candidate.references:
        unit = index.get(ref.unit_key)
        if unit is None:
            return [], "source_missing"
        if unit.document_id not in case.allowed_document_ids:
            return [], "scope_violation"
        # 原子引用必须来自独立目录；模板、模型改写或只有坐标的声明都无效。
        if normalize_quote(ref.quote) != normalize_quote(unit.quote):
            return [], "candidate_quote_mismatch"
        found.append(unit)
    return found, None


def _source_covered(source: Source, units: list[SourceUnit], catalog: SourceCatalog) -> bool:
    eligible = [
        unit
        for unit in units
        if unit.document_id == source.document_id
        and unit.source_sha256 == source.source_sha256
        and _locator_covers(unit.locator, source.locator)
    ]
    expected = normalize_quote(source.quote)
    if source.locator.kind != "table_cell":
        return any(_contains_once(normalize_quote(unit.quote), expected) for unit in eligible)
    for cell in eligible:
        if cell.is_header or normalize_quote(cell.quote) != expected:
            continue
        row, col = cell.locator.row, cell.locator.col
        if row is None or col is None:
            continue
        same_table = [
            unit
            for unit in units
            if unit.document_id == cell.document_id
            and unit.source_sha256 == cell.source_sha256
            and unit.locator.kind == "table_cell"
            and unit.locator.table_ordinal == cell.locator.table_ordinal
        ]
        label = any(
            not unit.is_header
            and unit.locator.row is not None
            and unit.locator.col is not None
            and unit.locator.row <= row < unit.locator.row + unit.row_span
            and unit.locator.col < col
            and normalize_quote(unit.quote) == normalize_quote(source.row_label or "")
            for unit in same_table
        )
        period = any(
            unit.is_header
            and unit.locator.row is not None
            and unit.locator.col is not None
            and unit.locator.row < row
            and unit.locator.col <= col < unit.locator.col + unit.col_span
            and _contains_once(
                normalize_quote(unit.quote), normalize_quote(source.period_header or "")
            )
            for unit in same_table
        )
        if label and period:
            return True
        mapping = next(
            (context for context in catalog.contexts if context.cell_key == cell.key), None
        )
        if mapping is not None:
            index = {unit.key: unit for unit in units}
            if all(key in index for key in mapping.row_label_keys + mapping.period_header_keys):
                label_text = mapping.row_label_joiner.join(
                    index[key].quote for key in mapping.row_label_keys
                )
                header_text = mapping.period_header_joiner.join(
                    index[key].quote for key in mapping.period_header_keys
                )
                if normalize_quote(label_text) == normalize_quote(
                    source.row_label or ""
                ) and normalize_quote(header_text) == normalize_quote(source.period_header or ""):
                    return True
    return False


def _source_key(source: Source) -> str:
    return canonical_sha256(
        {
            "document_id": source.document_id,
            "source_sha256": source.source_sha256,
            "locator": source.locator.model_dump(mode="json"),
            "quote_sha256": source.quote_sha256,
            "row_label": normalize_quote(source.row_label or ""),
            "period_header": normalize_quote(source.period_header or ""),
        }
    )


def _fact_equal(
    actual: FactTruth, expected: FactTruth, units: list[SourceUnit], catalog: SourceCatalog
) -> bool:
    return (
        actual.identity == expected.identity
        and Decimal(actual.value) == Decimal(expected.value)
        and any(
            doc.document_id == actual.identity.document_id
            and doc.entity_key == actual.identity.entity_key
            for doc in catalog.documents
        )
        and all(parse_number(source.quote) == Decimal(actual.value) for source in actual.sources)
        and all(_source_covered(source, units, catalog) for source in actual.sources)
        and any(_source_covered(source, units, catalog) for source in expected.sources)
        and bool(
            {_source_key(s) for s in actual.sources} & {_source_key(s) for s in expected.sources}
        )
    )


def _structured_ok(
    candidate: MatchCandidate,
    group: EvidenceGroup,
    case: Case,
    units: list[SourceUnit],
    catalog: SourceCatalog,
) -> bool:
    alternatives = {_source_key(source) for source in group.alternatives}
    for slot in case.answer_slots or ():
        if (
            candidate.fact is not None
            and slot.fact is not None
            and alternatives <= {_source_key(s) for s in slot.fact.sources}
            and _fact_equal(candidate.fact, slot.fact, units, catalog)
        ):
            return True
        if candidate.calculation is not None and slot.calculation is not None:
            actual = candidate.calculation
            left, right = actual.calculation, slot.calculation
            if left is None:
                continue
            if not alternatives <= {_source_key(s) for fact in right.inputs for s in fact.sources}:
                continue
            if (left.formula_version, left.formula, left.input_roles) != (
                right.formula_version,
                right.formula,
                right.input_roles,
            ):
                continue
            if (Decimal(actual.value), actual.unit, actual.scale, actual.currency) != (
                Decimal(slot.value),
                slot.unit,
                slot.scale,
                slot.currency,
            ):
                continue
            if len(left.inputs) == len(right.inputs) and all(
                _fact_equal(a, b, units, catalog)
                for a, b in zip(left.inputs, right.inputs, strict=True)
            ):
                return True
    return False


def covers(
    candidate: MatchCandidate, group: EvidenceGroup, *, case: Case, catalog: SourceCatalog
) -> MatchResult:
    """组内 OR、组间 AND；不以当前 UUID、同数值、同一行或近似坐标代替证明。"""
    if group not in case.evidence_groups:
        raise ValueError("证据组不属于本题固定分母")
    if candidate.space != group.space:
        return MatchResult(False, group.group_id, reason="evidence_space_mismatch")
    if candidate.space == "table" and candidate.table_kind != "row":
        return MatchResult(False, group.group_id, reason="table_intro_not_cell_evidence")
    units, error = _units(candidate, catalog, case)
    if error:
        return MatchResult(False, group.group_id, reason=error)
    if group.space in ("fact", "calc"):
        if not case.answer_slots:
            return MatchResult(False, group.group_id, reason="structured_truth_incomplete")
        if not _structured_ok(candidate, group, case, units, catalog):
            return MatchResult(
                False, group.group_id, reason="structured_identity_value_or_inputs_mismatch"
            )
    keys = tuple(
        sorted(
            {
                _source_key(source)
                for source in group.alternatives
                if _source_covered(source, units, catalog)
            }
        )
    )
    return MatchResult(
        bool(keys), group.group_id, keys, None if keys else "source_or_context_not_covered"
    )


def evaluate_groups(
    candidates: list[MatchCandidate], *, case: Case, catalog: SourceCatalog
) -> dict:
    """跨 L0~L4 使用同一覆盖函数；排名位置保持输入次序，不因失败/重复压缩。"""
    covered: set[str] = set()
    seen_units: set[str] = set()
    rows = []
    first_rank = completion_rank = None
    for rank, candidate in enumerate(candidates, 1):
        results = [
            covers(candidate, group, case=case, catalog=catalog) for group in case.evidence_groups
        ]
        hits = {result.group_id for result in results if result.hit}
        units = {key for result in results for key in result.source_keys}
        new_units = units - seen_units
        if hits and first_rank is None:
            first_rank = rank
        covered.update(hits)
        seen_units.update(units)
        if len(covered) == len(case.evidence_groups) and completion_rank is None:
            completion_rank = rank
        rows.append(
            {
                "rank": rank,
                "candidate_id": candidate.candidate_id,
                "covered_groups": sorted(hits),
                "new_source_units": sorted(new_units),
                "duplicate_coverage": bool(units) and not new_units,
                "miss_reasons": sorted(
                    {result.reason for result in results if result.reason is not None}
                ),
            }
        )
    return {
        "match_version": MATCH_VERSION,
        "gold_id": case.gold_id,
        "matched_groups": sorted(covered),
        "numerator": len(covered),
        "denominator": len(case.evidence_groups),
        "complete": len(covered) == len(case.evidence_groups),
        "first_group_rank": first_rank,
        "completion_rank": completion_rank,
        "candidates": rows,
        "formal_acceptance": False,
        "corpus_binding_verified": False,
    }
