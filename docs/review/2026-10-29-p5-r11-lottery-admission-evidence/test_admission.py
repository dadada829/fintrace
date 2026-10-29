"""实际后继意见的准入和撤销，不迁移旧案。"""

# ruff: noqa: S101
import json
from pathlib import Path

from app.diligence.analysis import analyze_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs

BASE = Path(__file__).resolve().parent


def test_real_qualified_opinion_replays_with_all_numbers_and_citation():
    value = DiligenceInputs.model_validate_json((BASE / "inputs.json").read_bytes())
    report = analyze_diligence(value)
    verify_diligence(report, value)
    assert report.model_dump(mode="json") == json.loads((BASE / "report.json").read_bytes())
    r11 = next(r for r in report.rules if r.code == "R11")
    assert r11.outcome.value == "triggered"
    assert value.disclosures[0].classification == "qualified"
    assert len(value.text_numbers) == 11
    assert sum(n.kind == "reference" for n in value.text_numbers) == 1


def test_revoked_real_review_cannot_keep_r11_triggered():
    data = json.loads((BASE / "inputs.json").read_bytes())
    digest = DiligenceInputs.model_validate(data).disclosures[0].receipt.sha256
    data["policy"]["qualification_hashes"].remove(digest)
    report = analyze_diligence(DiligenceInputs.model_validate(data))
    assert next(r for r in report.rules if r.code == "R11").outcome.value == "unassessed"
