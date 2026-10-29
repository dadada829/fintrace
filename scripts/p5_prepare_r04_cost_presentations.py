"""准备已签收六成本展示命题；不登记输入、不授予技术资格或生成规则结果。"""

import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.contracts import CellSource, SnapshotFact
from app.diligence.inputs import R04CostPresentation, ReviewReceipt
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_sap_subtotal_sources import save

SOURCE = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-r04-cost-presentation-preparation-evidence"
METRICS = {
    "Revenue": "total_revenue",
    "CostOfSales": "cost_of_revenue",
    "GrossProfit": "gross_profit",
}


def main():
    cases, _, review_sha = reviewed_cases()
    BASE.mkdir(exist_ok=True)
    mappings = []
    for key in ("sap-2025", "sap-2024"):
        evidence = json.loads((SOURCE / (key + "-source-cells.json")).read_bytes())
        if evidence["decision_sha256"] != review_sha:
            raise ValueError("实际来源导出与本批签收不一致")
        facts, records = [], []
        for row in evidence["cells"]:
            source = CellSource.model_validate(row["source"])
            end, start = row["period_end_start"]
            case_id = f"candidate:{key}:R04:{end}"
            reviewed = next(c for c in cases if c["case_id"] == case_id)
            prepared = next(c for c in reviewed["cells"] if c["concept"] == row["concept"])
            if (
                row["period_end_start"] != reviewed["period_end_start"]
                or source.file_sha256 != prepared["source_sha256"]
                or source.file_sha256 != evidence["source_sha256"]
                or (evidence["table"]["currency"], evidence["table"]["scale"]) != ("EUR", 1000000)
            ):
                raise ValueError("期间、原件或币种倍率与已签收范围不符")
            if (source.row, source.col, source.raw_text, str(source.cell_value)) != (
                prepared["row"],
                prepared["col"],
                prepared["raw_text"],
                prepared["displayed_value"],
            ):
                raise ValueError("源格与原签收案例不一致")
            fact = SnapshotFact(
                fact_id=uuid5(NAMESPACE_URL, "p5-reviewed-income-v1:" + source.sha256),
                entity_id=evidence["entity_id"],
                metric_code=METRICS[row["concept"]],
                scope="consolidated",
                period={"kind": "duration", "start": start, "end": end},
                unit="million",
                scale=1000000,
                currency="EUR",
                value=source.cell_value,
                label=prepared["row_text"][0],
                extractor="rule",
                confidence="1",
                unit_source="table",
                period_precision="exact",
                xbrl_agreement="no_data",
                source_authority="unknown",
                source_format="html_table",
                source=source,
            )
            facts.append(fact.model_dump(mode="json"))
            if row["concept"] != "CostOfSales":
                continue
            payload = {
                "cost_fact_id": fact.fact_id,
                "cost_fact_sha256": fact.sha256,
                "presentation": "expense_negative",
                "review_record_sha256": review_sha,
                "review_case_id": case_id,
            }
            draft = R04CostPresentation.model_construct(**payload)
            record = R04CostPresentation(
                **payload,
                receipt=ReviewReceipt(
                    source_sha256=source.raw_sha256,
                    proposition_sha256=draft.proposition_sha256,
                    actor="user",
                    version="p5-r04-user-signature-20261029-v1",
                    mode="human_verified",
                    reason="仅绑定已签收R04复核卡的负展示费用语义；技术来源登记资格待核验",
                ),
            )
            record.validate_fact(fact, ("million",))
            records.append(record.model_dump(mode="json"))
            mappings.append(
                {
                    "case_id": case_id,
                    "cost_fact_sha256": fact.sha256,
                    "cell_source_sha256": source.sha256,
                    "technical_registration_qualified": False,
                }
            )
        if len(facts) != 9 or len(records) != 3:
            raise ValueError("每原件三期损益及展示命题不完整")
        save(
            BASE / (key + ".json"),
            {
                "source_sha256": evidence["source_sha256"],
                "facts": facts,
                "cost_presentations": records,
                "qualification_hashes": [],
                "actual_l1_statement_kind": evidence["table"]["statement_kind"],
                "source_l3_facts": evidence["source_l3_facts"],
                "technical_registration_qualified": False,
            },
        )
    summary = {
        "cost_presentations": len(mappings),
        "literal_income_facts": 18,
        "mappings": mappings,
        "registered_inputs": 0,
        "rule_results": 0,
        "database_writes": 0,
        "model_calls": 0,
        "new_gold": 0,
    }
    save(BASE / "summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "mappings"}))


if __name__ == "__main__":
    main()
