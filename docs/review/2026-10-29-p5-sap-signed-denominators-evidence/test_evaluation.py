"""完整分母、独立签收历史及实际报告回放。"""

# ruff: noqa: S101
import json
from pathlib import Path

import pytest
from scripts.p5_evaluate_reviewed_rule_denominators import score
from scripts.p5_evaluate_sap_signed_denominators import build
from scripts.p5_register_sap_signed_development_labels import BASE as LABELS
from scripts.p5_register_sap_signed_development_labels import PARENT

from app.diligence.analysis import analyze_diligence
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs

BASE = Path(__file__).resolve().parent


def test_all_signed_labels_and_blocked_denominator_retained():
    value = build()
    assert value == json.loads((BASE / "result.json").read_bytes())
    assert (
        value["scoped_gold_records"],
        value["native_predictions"],
        value["blocked_without_native_prediction"],
    ) == (43, 31, 12)
    scores = {s["rule_code"]: s for s in value["scores"]}
    assert (scores["R01"]["tp"], scores["R01"]["tn"]) == (1, 9)
    assert scores["R04"]["fn"] == 4 and scores["R05"]["fn"] == 3
    assert all(not row["ready"] for row in scores.values())


def test_parent_eighty_three_and_no_prediction_for_blocked_labels():
    old = json.loads((PARENT / "combined-development-gold.json").read_bytes())
    current = json.loads((LABELS / "combined-development-gold.json").read_bytes())
    assert len(current) == 99 and current[:83] == old
    bindings = json.loads((LABELS / "added-label-bindings.json").read_bytes())
    blocked = [b for b in bindings if not b["native_prediction_produced"]]
    assert len(blocked) == 12
    assert all(b["input_sha256"] is None and b["outcome"] == "unassessed" for b in blocked)


def test_removing_blocked_record_rejected():
    labels = [
        RuleGold.model_validate(r)
        for r in json.loads((LABELS / "combined-development-gold.json").read_bytes())
        if r["rule_code"] == "R04"
    ]
    result = json.loads((BASE / "result.json").read_bytes())
    rows = [r for r in result["cases"] if r["rule"] == "R04"]
    with pytest.raises(ValueError, match="分母"):
        score(labels, [r for r in rows if r["prediction_produced"]], "R04")


def test_native_r01_report_and_actual_publication_match():
    root = BASE.parent
    for key in ("sap-2025", "sap-2024"):
        admission = root / "2026-10-29-p5-sap-r01-admission-evidence" / key
        workflow = root / "2026-10-29-p5-sap-r01-workflow-evidence" / key
        value = DiligenceInputs.model_validate_json((admission / "inputs.json").read_bytes())
        report = analyze_diligence(value).model_dump(mode="json")
        assert report == json.loads((admission / "report.json").read_bytes())
        assert json.loads((workflow / "publication.json").read_bytes())["report"] == report
        receipt = json.loads((workflow / "result.json").read_bytes())
        assert receipt["states_passed"] == 8 and receipt["publications"] == 1
        assert receipt["budget_ledger"] == receipt["supplier_receipts"] == 0
