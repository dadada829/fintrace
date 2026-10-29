"""全分母不能删掉图片案、重复案例或将重叠视图称独立样本。"""

# ruff: noqa: S101
import importlib.util
import json
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
spec = importlib.util.spec_from_file_location(
    "reviewed_rule_eval", ROOT / "scripts/p5_evaluate_reviewed_rule_denominators.py"
)
evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluation)


def test_actual_full_denominator_keeps_blocked_positive_as_fn():
    result = json.loads((BASE / "result.json").read_bytes())
    assert result["scoped_gold_records"] == 26 and result["native_predictions"] == 25
    blocked = [r for r in result["cases"] if not r["prediction_produced"]]
    assert len(blocked) == 1 and "ltry-2022" in blocked[0]["case_id"]
    assert blocked[0]["case_id"] not in result["native_results"]
    score = next(s for s in result["scores"] if s["rule_code"] == "R11")
    assert (score["tp"], score["fn"], score["tn"], score["unassessed"]) == (6, 1, 5, 1)
    assert all(not s["ready"] for s in result["scores"])
    assert result["sap_views"] == 8 and result["sap_unique_rule_times"] == 6


@pytest.mark.parametrize("mutation", ["drop_blocked", "duplicate"])
def test_denominator_change_is_rejected(mutation):
    gold = [
        evaluation.RuleGold.model_validate(x)
        for x in json.loads((evaluation.LABELS / "combined-development-gold.json").read_bytes())
        if x["rule_code"] == "R11"
    ]
    rows = [
        r for r in json.loads((BASE / "result.json").read_bytes())["cases"] if r["rule"] == "R11"
    ]
    if mutation == "drop_blocked":
        rows = [r for r in rows if r["prediction_produced"]]
    else:
        rows.append(rows[0])
    with pytest.raises(ValueError, match="分母"):
        evaluation.score(gold, rows, "R11")
