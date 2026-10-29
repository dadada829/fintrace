"""原文中的数字也须分类；核验文本不提供绕过财务数字锚定的通道。"""

import re

from app.diligence.contracts import NarrativeSource
from app.diligence.inputs import DiligenceInputs
from app.diligence.narrative import NUMBER, NarrativeAmount
from app.ingest.normalize import parse_number

REFERENCE = re.compile(
    r"(?:\b(?i:Topic|Note) [0-9]+\b|(?:\bASU |\(ASU\) )[0-9]{4}-[0-9]{2}\b)"
    r"(?!\.\d|[0-9,]|\s*%|\s+(?:thousand|million|billion|trillion|percent)\b)"
)


def reference_number_spans(text: str) -> frozenset[tuple[int, int]]:
    """只识别明确的准则／附注编号；区间仍使用共享数字分词器。"""
    return frozenset(
        (reference.start() + number.start(), reference.start() + number.end())
        for reference in REFERENCE.finditer(text)
        for number in NUMBER.finditer(reference[0])
    )


def verify_text_numbers(source: NarrativeSource, inputs: DiligenceInputs) -> tuple:
    spans = [n for n in inputs.text_numbers if n.source_sha256 == source.raw_sha256]
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(source.raw_text)}
    if len({(s.start, s.end) for s in spans}) != len(spans) or actual != {
        (s.start, s.end) for s in spans
    }:
        raise ValueError("原文数字未逐个分类或标注区间不正确")
    facts = inputs.facts()
    measurements = {
        d.change_context.impact_measurement
        for d in inputs.disclosures
        if d.source == source and d.change_context is not None
    }
    references = reference_number_spans(source.raw_text)
    for span in spans:
        if span.sha256 not in inputs.policy.qualification_hashes:
            raise ValueError("文本数字分类尚无冻结的核验资格")
        if span.kind == "reference" and (span.start, span.end) not in references:
            raise ValueError("引用编号必须逐字位于支持的准则或附注编号中")
        if span.kind == "financial":
            fact = facts.get(span.fact_id) if span.fact_id is not None else None
            value = parse_number(source.raw_text[span.start : span.end])
            if (
                fact is None
                or value != fact.value
                or fact.source.doc_id != source.doc_id
                or fact.source.file_sha256 != source.file_sha256
                or (
                    measurements
                    and (
                        not isinstance(fact, NarrativeAmount)
                        or measurements != {fact.impact_measurement}
                    )
                )
                or (
                    isinstance(fact, NarrativeAmount)
                    and (
                        fact.source != source
                        or (fact.start, fact.end) != (span.start, span.end)
                        or fact.sha256 not in inputs.policy.qualification_hashes
                    )
                )
            ):
                raise ValueError("原文财务数字不匹配同一文档的已冻结事实")
    return tuple(spans)
