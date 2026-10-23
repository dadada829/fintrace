"""真实审计原件的准入拒绝路径；不把附注编号、图片或断章来源当合格输入。"""
# ruff: noqa: S101

import copy
import importlib.util
import json
from pathlib import Path

import pytest

OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("positive_r11_admission", OUT / "admit.py")
admission = importlib.util.module_from_spec(spec)
spec.loader.exec_module(admission)
CASES = json.loads((admission.registration.PREPARATION.OUT / "cases.json").read_bytes())


@pytest.fixture(scope="module")
def sources():
    return json.loads((OUT / "sources.json").read_bytes())


@pytest.mark.parametrize("index", range(4))
def test_real_complete_conclusion_with_full_report_context(sources, index):
    source = admission.eligible_source(sources[index], CASES[index])
    assert "substantial doubt" in source.raw_text
    assert source.raw_text.endswith("going concern.")
    assert len(sources[index]["context_blocks"]) >= 10


def test_sunpower_note_reference_stays_unqualified(sources):
    assert "Note 1" in sources[4]["source"]["raw_text"]
    with pytest.raises(ValueError, match="附注引用"):
        admission.eligible_source(sources[4], CASES[4])


def test_removed_full_context_is_rejected(sources):
    broken = copy.deepcopy(sources[0])
    broken["context_blocks"] = broken["context_blocks"][1:]
    broken["context_sha256"] = admission.sha(admission.json_bytes(broken["context_blocks"]))
    with pytest.raises(ValueError, match="完整报告"):
        admission.checked_source(broken, CASES[0])


def test_rewritten_context_is_rejected_even_with_updated_hash(sources):
    broken = copy.deepcopy(sources[0])
    broken["context_blocks"][0]["text"] = "Different audit report"
    broken["context_sha256"] = admission.sha(admission.json_bytes(broken["context_blocks"]))
    with pytest.raises(ValueError, match="上下文被改写"):
        admission.checked_source(broken, CASES[0])


def test_wrong_report_period_is_rejected(sources):
    broken = copy.deepcopy(sources[0])
    broken["period"]["end"] = "2022-12-31"
    with pytest.raises(ValueError, match="期间绑定"):
        admission.checked_source(broken, CASES[0])


def test_quote_not_in_actual_chunk_is_rejected(sources):
    broken = copy.deepcopy(sources[0])
    broken["chunk_text"] = "Replacement text"
    broken["chunk_sha256"] = admission.sha(broken["chunk_text"].encode())
    with pytest.raises(ValueError, match="同一原句"):
        admission.checked_source(broken, CASES[0])


def test_image_opinion_does_not_gain_runtime_source():
    image_case = CASES[5]
    assert image_case["evidence_kind"] == "embedded_audit_images"
    assert "source" not in image_case
    assert not image_case["visual_transcription"]["independent_verification"]


def test_missing_qualification_returns_to_unassessed():
    path = OUT / "ffie-2023/inputs.json"
    inputs = admission.DiligenceInputs.model_validate_json(path.read_bytes())
    broken = inputs.model_dump(mode="json")
    broken["policy"]["qualification_hashes"] = []
    report = admission.analyze_diligence(admission.DiligenceInputs.model_validate(broken))
    result = next(r for r in report.rules if r.code == "R11")
    assert str(result.outcome) == "unassessed"
    assert result.reason == "unqualified_evidence"
