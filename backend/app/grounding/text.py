"""原文中的数字也须分类；核验文本不提供绕过财务数字锚定的通道。"""

import re

from app.diligence.contracts import NarrativeSource
from app.diligence.inputs import DiligenceInputs
from app.ingest.normalize import parse_number

NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")


def verify_text_numbers(source: NarrativeSource, inputs: DiligenceInputs) -> tuple:
    spans = [n for n in inputs.text_numbers if n.source_sha256 == source.raw_sha256]
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(source.raw_text)}
    if len({(s.start, s.end) for s in spans}) != len(spans) or actual != {
        (s.start, s.end) for s in spans
    }:
        raise ValueError("原文数字未逐个分类或标注区间不正确")
    facts = inputs.facts()
    for span in spans:
        if span.sha256 not in inputs.policy.qualification_hashes:
            raise ValueError("文本数字分类尚无冻结的核验资格")
        if span.kind == "financial":
            fact = facts.get(span.fact_id) if span.fact_id is not None else None
            value = parse_number(source.raw_text[span.start : span.end])
            if (
                fact is None
                or value != fact.value
                or fact.source.doc_id != source.doc_id
                or fact.source.file_sha256 != source.file_sha256
            ):
                raise ValueError("原文财务数字不匹配同一文档的已冻结事实")
    return tuple(spans)
