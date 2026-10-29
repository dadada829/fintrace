"""真实签收现金源格路径及完整分母，不等同于L3原生抽取。"""

# ruff: noqa: S101
import json
from pathlib import Path

from scripts.p5_admit_sap_reviewed_cash import BASE as CASH
from scripts.p5_evaluate_reviewed_sap_cash_followup import build

from app.diligence.analysis import analyze_diligence
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules

BASE = Path(__file__).resolve().parent


def test_all_reviewed_cash_cells_keep_original_sign_and_receipts():
    for key in ("sap-2025", "sap-2024"):
        value = DiligenceInputs.model_validate_json((CASH / key / "inputs.json").read_bytes())
        source = json.loads((CASH / key / "source-cells.json").read_bytes())
        assert len(source["cells"]) == 18 and source["source_l3_facts"] == 6
        assert source["read_only"] and source["database_writes"] == 0
        assert len(value.cash_compositions) == 3
        assert all(
            c.receipt.actor == "user" and value.admits(c.receipt) for c in value.cash_compositions
        )
        cash = [f for f in value.target.snapshot.facts if f.period.kind.value == "duration"]
        assert len(cash) == 18 and all(f.value == f.source.cell_value for f in cash)
        assert any(f.metric_code == "cff_financing" and f.value < 0 for f in cash)


def test_revoked_qualification_restores_unassessed():
    value = json.loads((CASH / "sap-2025/inputs.json").read_bytes())
    value["policy"]["qualification_hashes"] = []
    revoked = DiligenceInputs.model_validate(value)
    rules = evaluate_rules(revoked, codes=("R05",))
    assert len(rules) == 3 and all(r.outcome.value == "unassessed" for r in rules)


def test_full_denominator_keeps_six_r04_gaps_and_source_modes():
    result = build()
    assert result == json.loads((BASE / "result.json").read_bytes())
    assert (result["all_development_labels"], result["scoped_gold_records"]) == (99, 43)
    assert result["rule_predictions"] == 37 and result["blocked_without_rule_prediction"] == 6
    assert result["pending_native_fact_extraction_views"] == 12
    scores = {r["rule_code"]: r for r in result["scores"]}
    assert (scores["R05"]["tp"], scores["R05"]["tn"], scores["R05"]["unassessed"]) == (3, 12, 0)
    assert scores["R04"]["fn"] == 4 and scores["R04"]["unassessed"] == 6
    assert all(not s["ready"] for s in scores.values())


def test_actual_cash_publications_match_frozen_reports():
    workflow = BASE.parent / "2026-10-29-p5-sap-reviewed-cash-workflow-evidence"
    for key in ("sap-2025", "sap-2024"):
        value = DiligenceInputs.model_validate_json((CASH / key / "inputs.json").read_bytes())
        actual = json.loads((workflow / key / "publication.json").read_bytes())
        assert actual["report"] == analyze_diligence(value).model_dump(mode="json")
        result = json.loads((workflow / key / "result.json").read_bytes())
        assert result["states_passed"] == 8 and result["publications"] == 1
        assert (
            result["budget_ledger"]
            == result["supplier_receipts"]
            == result["source_l3_writes"]
            == 0
        )
        assert result["source_mode"] == "reviewed_source_cell_snapshot"
        assert not result["native_fact_extraction_complete"]
