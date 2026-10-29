"""真实 Chevron 采用声明中的编号不是金额，也不能为金额提供豁免。"""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.diligence.contracts import NarrativeSource
from app.diligence.inputs import DiligenceInputs, Disclosure, TextNumber
from app.diligence.narrative import NUMBER
from app.grounding.text import reference_number_spans, verify_text_numbers

ROOT = Path(__file__).resolve().parents[2]
DISCLOSURE = ROOT / "docs/review/2026-10-26-p5-r12-cvx-binding-evidence/disclosure.json"


def number_inputs(source, numbers):
    return SimpleNamespace(
        text_numbers=numbers,
        disclosures=(),
        facts=lambda: {},
        policy=SimpleNamespace(qualification_hashes=tuple(n.sha256 for n in numbers)),
    )


def test_real_chevron_identifiers_and_date_remain_distinct():
    source = Disclosure.model_validate_json(DISCLOSURE.read_bytes()).source
    references = reference_number_spans(source.raw_text)
    numbers = tuple(
        TextNumber(
            source_sha256=source.raw_sha256,
            start=m.start(),
            end=m.end(),
            kind="reference" if m.span() in references else "date",
        )
        for m in NUMBER.finditer(source.raw_text)
    )
    assert [(source.raw_text[n.start : n.end], n.kind) for n in numbers] == [
        ("740", "reference"),
        ("2023", "reference"),
        ("-09", "reference"),
        ("15", "date"),
        ("2024", "date"),
        ("17", "reference"),
    ]
    assert verify_text_numbers(source, number_inputs(source, numbers)) == numbers


@pytest.mark.parametrize(
    "suffix",
    [
        " Expense was $500 million.",
        " Expense was 9%.",
        " Reference 2026.",
        " Note 500 million.",
        " Note 9%.",
        " Topic 740.25.",
    ],
)
def test_new_amount_or_unrecognized_number_cannot_be_laundered_as_reference(suffix):
    original = Disclosure.model_validate_json(DISCLOSURE.read_bytes()).source
    text = original.raw_text + suffix
    source = NarrativeSource.model_validate(
        {
            **original.model_dump(mode="json"),
            "raw_text": text,
            "end": len(text),
            "raw_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
    )
    numbers = tuple(
        TextNumber(
            source_sha256=source.raw_sha256,
            start=m.start(),
            end=m.end(),
            kind="reference"
            if m.span() in reference_number_spans(original.raw_text)
            or m.start() >= len(original.raw_text)
            else "date",
        )
        for m in NUMBER.finditer(text)
    )
    with pytest.raises(ValueError, match="引用编号"):
        verify_text_numbers(source, number_inputs(source, numbers))


def test_reference_still_requires_frozen_qualification_and_no_financial_fact():
    source = Disclosure.model_validate_json(DISCLOSURE.read_bytes()).source
    refs = reference_number_spans(source.raw_text)
    numbers = tuple(
        TextNumber(
            source_sha256=source.raw_sha256,
            start=m.start(),
            end=m.end(),
            kind="reference" if m.span() in refs else "date",
        )
        for m in NUMBER.finditer(source.raw_text)
    )
    value = number_inputs(source, numbers)
    value.policy.qualification_hashes = ()
    with pytest.raises(ValueError, match="核验资格"):
        verify_text_numbers(source, value)
    with pytest.raises(ValueError, match="财务数值必须绑定事实"):
        TextNumber(**{**numbers[0].model_dump(), "fact_id": source.doc_id})


def test_reference_kind_and_input_schema_are_frozen():
    base = ROOT / "docs/evaluation/p5/schemas/business-v2"
    assert json.loads((base / "TextNumber.json").read_bytes()) == TextNumber.model_json_schema()
    assert (
        DiligenceInputs.model_json_schema()["$defs"]["TextNumber"] == TextNumber.model_json_schema()
    )


def test_real_lottery_lowercase_note_is_reference_but_tax_years_are_not():
    record = json.loads(
        (ROOT / "docs/review/2026-10-29-p5-r11-lottery-runtime-evidence/readback.json").read_bytes()
    )
    source = NarrativeSource.model_validate(record["source"])
    references = reference_number_spans(source.raw_text)
    assert [source.raw_text[a:b] for a, b in sorted(references)] == ["11"]
    assert "note 11" in source.raw_text


@pytest.mark.parametrize("text", ["note 500 million", "note 9%", "topic 740.25", "NOTE 1,000"])
def test_case_insensitive_reference_words_still_reject_amounts(text):
    assert not reference_number_spans(text)
