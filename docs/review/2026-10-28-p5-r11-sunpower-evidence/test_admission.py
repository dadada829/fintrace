"""完整原段落与附注编号的真实后继准入及拒绝路径。"""

# ruff: noqa: S101
import copy
import importlib.util
import json
import socket
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sunpower_admission", BASE / "admit.py")
admission = importlib.util.module_from_spec(spec)
spec.loader.exec_module(admission)


@pytest.fixture(scope="module")
def prepared():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")):
        return admission.prepare()


def test_full_original_source_and_two_references(prepared):
    _, after, _, record = prepared
    assert after.disclosures[0].source.raw_text == record["source"]["raw_text"]
    assert len(after.text_numbers) == 2
    assert all(row.kind == "reference" and row.fact_id is None for row in after.text_numbers)
    assert len(after.target.snapshot.facts) == 0


def test_only_r11_changes(prepared):
    before, after, _, _ = prepared
    old = admission.analyze_diligence(before)
    current = admission.analyze_diligence(after)
    assert len(current.rules) == len(old.rules) == 12
    for left, right in zip(old.rules, current.rules, strict=True):
        assert (left.code, left.period) == (right.code, right.period)
        if right.code == "R11":
            assert str(left.outcome) == "unassessed"
            assert str(right.outcome) == "triggered"
        else:
            assert (left.outcome, left.reason, left.inputs, left.measures) == (
                right.outcome,
                right.reason,
                right.inputs,
                right.measures,
            )


def test_missing_number_classification_rejected(prepared):
    _, after, _, _ = prepared
    data = after.model_dump(mode="json")
    data["text_numbers"] = data["text_numbers"][:1]
    broken = admission.DiligenceInputs.model_validate(data)
    with pytest.raises(ValueError):
        admission.verify_text_numbers(broken.disclosures[0].source, broken)


def test_missing_reference_qualification_rejected(prepared):
    _, after, _, _ = prepared
    data = after.model_dump(mode="json")
    data["policy"]["qualification_hashes"].remove(after.text_numbers[0].sha256)
    broken = admission.DiligenceInputs.model_validate(data)
    with pytest.raises(ValueError, match="冻结"):
        admission.verify_text_numbers(broken.disclosures[0].source, broken)


def test_money_cannot_be_classified_as_reference(prepared):
    _, after, _, _ = prepared
    data = after.disclosures[0].source.model_dump(mode="json")
    data["raw_text"] += " Costs were $5 million."
    data["end"] = len(data["raw_text"])
    data["raw_sha256"] = admission.legacy().sha(data["raw_text"].encode())
    source = admission.legacy().NarrativeSource.model_validate(data)
    with pytest.raises(ValueError, match="金额或其他数字"):
        admission.numbers_for(source)


def test_full_context_cannot_be_shortened(prepared):
    _, _, case, record = prepared
    broken = copy.deepcopy(record)
    broken["context_blocks"] = broken["context_blocks"][1:]
    previous = admission.legacy()
    broken["context_sha256"] = previous.sha(previous.json_bytes(broken["context_blocks"]))
    with pytest.raises(ValueError, match="完整报告"):
        previous.checked_source(broken, case)


def test_removed_user_receipt_does_not_trigger(prepared):
    _, after, _, _ = prepared
    data = after.model_dump(mode="json")
    data["policy"]["qualification_hashes"].remove(after.disclosures[0].receipt.sha256)
    report = admission.analyze_diligence(admission.DiligenceInputs.model_validate(data))
    result = next(row for row in report.rules if row.code == "R11")
    assert str(result.outcome) == "unassessed"


def test_no_unbound_report_numbers(prepared):
    _, after, _, _ = prepared
    report = admission.analyze_diligence(after)
    admission.verify_diligence(report, after)
    rendered = admission.render_diligence(report)
    assert rendered.unbound_occurrences == 0
    expected = json.loads((BASE / "after-report.json").read_bytes())
    assert report.model_dump(mode="json") == expected
