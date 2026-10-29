"""沿用99标签全分母，接续已签收现金源格快照的六条规则结果。"""

import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules
from scripts.p5_admit_sap_reviewed_cash import BASE as CASH
from scripts.p5_evaluate_reviewed_rule_denominators import score
from scripts.p5_evaluate_sap_signed_denominators import CODES
from scripts.p5_evaluate_sap_signed_denominators import build as previous
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_register_sap_signed_development_labels import BASE as LABELS
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-sap-reviewed-cash-denominators-evidence"


def build():
    result = previous()
    predictions = result.pop("native_results")
    result.pop("native_predictions")
    result.pop("blocked_without_native_prediction")
    labels = [
        RuleGold.model_validate(r)
        for r in json.loads((LABELS / "combined-development-gold.json").read_bytes())
    ]
    for row in result["cases"]:
        identity = row["case_id"]
        if identity.startswith("candidate:sap-") and row["rule"] == "R05":
            key = identity.split(":")[1]
            path = CASH / key / "inputs.json"
            raw = path.read_bytes()
            value = DiligenceInputs.model_validate_json(raw)
            label = next(g for g in labels if g.case_id == identity)
            documents = [
                d
                for d in value.target.snapshot.analysis.documents
                if d.file_sha256 == label.source_sha256
            ]
            if len(documents) != 1:
                raise ValueError("源格复核快照没有唯一原件身份")
            matches = [
                r
                for r in evaluate_rules(value, codes=("R05",))
                if r.period.end.isoformat() == identity.rsplit(":", 1)[1]
            ]
            if len(matches) != 1:
                raise ValueError("没有唯一同期间R05规则结果")
            observed = matches[0]
            predictions[identity] = observed.model_dump(mode="json")
            row.update(
                outcome=observed.outcome.value,
                prediction_produced=True,
                prediction_origin="new_reviewed_source_cell_snapshot",
                native_fact_extraction_complete=False,
                actual_doc_id=str(documents[0].doc_id),
                input_path=path.relative_to(ROOT).as_posix(),
                input_bytes_sha256=sha(raw),
                input_sha256=value.sha256,
                policy_sha256=value.policy.sha256,
                result_sha256=observed.sha256,
            )
            row.pop("reason", None)
        elif row["prediction_produced"]:
            row["prediction_origin"] = (
                "new_native_fact_snapshot"
                if identity.startswith("candidate:sap-")
                else "archived_frozen_snapshot"
            )
        else:
            row["prediction_origin"] = "blocked_native_fact_extraction"
    result["scores"] = [
        score(
            [g for g in labels if g.rule_code == code],
            [r for r in result["cases"] if r["rule"] == code],
            code,
        ).model_dump(mode="json")
        for code in CODES
    ]
    result.update(
        rule_predictions=len(predictions),
        rule_results=predictions,
        blocked_without_rule_prediction=sum(not r["prediction_produced"] for r in result["cases"]),
        prediction_origins={
            origin: sum(r["prediction_origin"] == origin for r in result["cases"])
            for origin in (
                "archived_frozen_snapshot",
                "new_native_fact_snapshot",
                "new_reviewed_source_cell_snapshot",
                "blocked_native_fact_extraction",
            )
        },
        pending_native_fact_extraction_views=12,
        new_reviewed_cash_rule_views=6,
        l3_facts_written_this_stage=0,
        source_preparation_sha256=sha(
            (ROOT / "scripts/p5_admit_sap_reviewed_cash.py").read_bytes()
        ),
        label_records_unchanged=True,
    )
    return result


def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线评测禁止联网")):
        result = build()
    BASE.mkdir(exist_ok=True)
    save(BASE / "result.json", result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "all_development_labels",
                    "scoped_gold_records",
                    "rule_predictions",
                    "blocked_without_rule_prediction",
                    "scores",
                    "prediction_origins",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
