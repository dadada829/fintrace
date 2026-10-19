"""真实审计意见日期分类，以及金额和非法日期的拒绝路径。"""

import hashlib
import json
from pathlib import Path

import pytest
from scripts.p5_admit_reviewed_audits import date_numbers

from app.diligence.contracts import NarrativeSource

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads(
    (
        ROOT / "docs/evaluation/p5/development-expansion-v3/batches/r11-audit-v1/cases.json"
    ).read_bytes()
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["source_id"])
def test_real_audit_opinion_dates(case):
    source = NarrativeSource.model_validate(case["narrative_source"])
    numbers = date_numbers(source)
    assert len(numbers) == (6 if case["source_id"] == "aapl-2025" else 5)
    assert all(n.kind == "date" and n.fact_id is None for n in numbers)
    assert case["period"]["end"][:4] in {source.raw_text[n.start : n.end] for n in numbers}


def source_with_text(text):
    data = CASES[0]["narrative_source"].copy()
    data.update(
        start=0, end=len(text), raw_text=text, raw_sha256=hashlib.sha256(text.encode()).hexdigest()
    )
    return NarrativeSource.model_validate(data)


@pytest.mark.parametrize("extra", ["Revenue was $1.4 billion.", "See note 10."])
def test_non_date_numbers_never_get_date_qualification(extra):
    source = source_with_text("At June 30, 2025 and 2024. " + extra)
    with pytest.raises(ValueError, match="非明确日历日期"):
        date_numbers(source)


@pytest.mark.parametrize("text", ["At February 30, 2025.", "At February 29, 2024 and 2023."])
def test_invalid_calendar_dates_are_rejected(text):
    with pytest.raises(ValueError, match="day is out of range"):
        date_numbers(source_with_text(text))
