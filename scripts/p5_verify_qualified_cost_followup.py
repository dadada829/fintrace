"""双发布后按冻结99标签复放全43分母；实际核对自有验收schema清理。"""

import asyncio
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import EnvSettings
from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules
from scripts.p5_evaluate_reviewed_rule_denominators import score
from scripts.p5_evaluate_reviewed_sap_cash_followup import build as previous
from scripts.p5_evaluate_sap_signed_denominators import CODES
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_register_sap_signed_development_labels import BASE as LABELS
from scripts.p5_register_sap_subtotal_sources import save
from scripts.p5_verify_sap_qualified_cost_workflow import BASE as WORKFLOW

BASE = ROOT / "docs/review/2026-10-29-p5-qualified-cost-acceptance-evidence"


def denominator():
    result = previous()
    labels = [
        RuleGold.model_validate(r)
        for r in json.loads((LABELS / "combined-development-gold.json").read_bytes())
    ]
    previous_label_sha = json.loads(
        (
            ROOT / "docs/review/2026-10-29-p5-sap-reviewed-cash-denominators-evidence/result.json"
        ).read_bytes()
    )["label_sha256"]
    if result["label_sha256"] != previous_label_sha:
        raise ValueError("99标签字节变化")
    replaced = 0
    for row in result["cases"]:
        if not (row["case_id"].startswith("candidate:sap-") and row["rule"] == "R04"):
            continue
        key = row["case_id"].split(":")[1]
        folder = WORKFLOW / key
        receipt = json.loads((folder / "result.json").read_bytes())
        raw = (folder / "inputs.json").read_bytes()
        value = DiligenceInputs.model_validate_json(raw)
        published = json.loads((folder / "publication.json").read_bytes())
        report = analyze_diligence(value)
        verify_diligence(report, value)
        if (
            value.sha256 != receipt["input_sha256"]
            or receipt["states_passed"] != 8
            or receipt["publications"] != 1
            or report.model_dump(mode="json") != published["report"]
            or render_diligence(report).markdown.encode() != (folder / "report.md").read_bytes()
        ):
            raise ValueError("全分母必须使用同一已发布输入和报告")
        gold = next(g for g in labels if g.case_id == row["case_id"])
        docs = [
            d
            for d in value.target.snapshot.analysis.documents
            if d.file_sha256 == gold.source_sha256
        ]
        if len(docs) != 1:
            raise ValueError("新R04没有唯一原件绑定")
        observed = [
            r
            for r in evaluate_rules(value, codes=("R04",))
            if str(r.period.end) == row["case_id"].rsplit(":", 1)[1]
        ]
        if len(observed) != 1 or observed[0].version != "4":
            raise ValueError("新R04实际版本或期间不唯一")
        rule = observed[0]
        result["rule_results"][row["case_id"]] = rule.model_dump(mode="json")
        row.update(
            outcome=rule.outcome.value,
            prediction_produced=True,
            prediction_origin="new_qualified_negative_cost_source_cell_snapshot",
            native_fact_extraction_complete=False,
            actual_doc_id=str(docs[0].doc_id),
            input_path=(folder / "inputs.json").relative_to(ROOT).as_posix(),
            input_bytes_sha256=sha(raw),
            input_sha256=value.sha256,
            policy_sha256=value.policy.sha256,
            result_sha256=rule.sha256,
        )
        row.pop("reason", None)
        replaced += 1
    if replaced != 6 or len(result["cases"]) != 43:
        raise ValueError("新结果或完整分母数量不符")
    for row in result["cases"]:
        row["rule_version"] = result["rule_results"][row["case_id"]]["version"]
    result["scores"] = [
        score(
            [g for g in labels if g.rule_code == code],
            [r for r in result["cases"] if r["rule"] == code],
            code,
        ).model_dump(mode="json")
        for code in CODES
    ]
    result.update(
        rule_predictions=len(result["rule_results"]),
        blocked_without_rule_prediction=sum(not r["prediction_produced"] for r in result["cases"]),
        prediction_origins={
            origin: sum(r["prediction_origin"] == origin for r in result["cases"])
            for origin in sorted({r["prediction_origin"] for r in result["cases"]})
        },
        rule_versions={
            version: sum(r["rule_version"] == version for r in result["cases"])
            for version in ("2", "4")
        },
        new_qualified_cost_rule_views=replaced,
        source_preparation_sha256=sha(
            (ROOT / "scripts/p5_verify_sap_qualified_cost_workflow.py").read_bytes()
        ),
        dependency_group="SAP consolidated issuer",
        independent_issuers_added=0,
        different_sap_income_years=4,
        new_independent_events_from_overlapping_reports=0,
        same_business_policy_all_inputs=False,
        formal_independent_sample_gate_passed=False,
    )
    return result


async def cleanup_check():
    summary = json.loads((WORKFLOW / "summary.json").read_bytes())
    engine = create_async_engine(EnvSettings().database_url)
    rows = []
    try:
        async with engine.connect() as connection:
            for run in summary["runs"]:
                exists = await connection.scalar(
                    text("SELECT count(*) FROM pg_namespace WHERE nspname=:name"),
                    {"name": run["owned_schema"]},
                )
                if exists != 0:
                    raise ValueError("实际验收schema尚未清理")
                rows.append({"schema": run["owned_schema"], "actual_remaining": exists})
    finally:
        await engine.dispose()
    return {"schemas": rows, "checks_passed": len(rows), "database_writes": 0, "model_calls": 0}


async def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("完整分母复放禁止联网")):
        result = denominator()
    cleanup = await cleanup_check()
    BASE.mkdir(exist_ok=True)
    save(BASE / "denominator.json", result)
    save(BASE / "cleanup.json", cleanup)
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
                    "rule_versions",
                )
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
