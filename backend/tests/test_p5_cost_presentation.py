"""ADR-0066真实成本源格的冻结命题；不代表来源登记已通过。"""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest
from pydantic import ValidationError

from app.diligence.analysis import analyze_diligence, render_diligence
from app.diligence.contracts import SnapshotFact
from app.diligence.inputs import DiligenceInputs, R04CostPresentation, ReviewReceipt

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-evidence"
BASELINE = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-review-evidence"


def real_costs():
    for key in ("sap-2025", "sap-2024"):
        evidence = json.loads((EVIDENCE / (key + "-source-cells.json")).read_bytes())
        old = DiligenceInputs.model_validate_json(
            (
                ROOT / "docs/review/2026-10-29-p5-sap-r01-admission-evidence" / key / "inputs.json"
            ).read_bytes()
        )
        for row in evidence["cells"]:
            if row["concept"] != "CostOfSales":
                continue
            end, start = row["period_end_start"]
            yield (
                SnapshotFact(
                    fact_id=uuid5(NAMESPACE_URL, "r04-contract:" + row["source"]["cell_id"]),
                    entity_id=old.target.snapshot.analysis.entity_id,
                    metric_code="cost_of_revenue",
                    scope="consolidated",
                    period={"kind": "duration", "start": start, "end": end},
                    unit="million",
                    scale=1000000,
                    currency="EUR",
                    value=row["source"]["cell_value"],
                    label="Cost of sales",
                    extractor="rule",
                    confidence="1",
                    unit_source="table",
                    period_precision="exact",
                    xbrl_agreement="no_data",
                    source_authority="unknown",
                    source_format="html_table",
                    source=row["source"],
                ),
                key,
            )


def presentation(fact, key):
    review = json.loads((EVIDENCE / "contract-probe.json").read_bytes())
    payload = {
        "cost_fact_id": fact.fact_id,
        "cost_fact_sha256": fact.sha256,
        "presentation": "expense_negative",
        "review_record_sha256": review["decision_sha256"],
        "review_case_id": f"candidate:{key}:R04:{fact.period.end}",
    }
    draft = R04CostPresentation.model_construct(**payload)
    receipt = ReviewReceipt(
        source_sha256=fact.source.raw_sha256,
        proposition_sha256=draft.proposition_sha256,
        actor="user",
        version="adr0066-contract-test",
        mode="human_verified",
        reason="仅引用真实签收测试命题绑定，不冒充来源登记资格",
    )
    return R04CostPresentation(**payload, receipt=receipt)


@pytest.mark.parametrize("fact,key", list(real_costs()))
def test_real_negative_cost_proposition_keeps_literal_value(fact, key):
    original = fact.model_dump_json()
    record = presentation(fact, key)
    record.validate_fact(fact, ("million",))
    assert fact.value < 0 and fact.value == fact.source.cell_value
    assert fact.model_dump_json() == original
    assert record.proposition_sha256 == record.receipt.proposition_sha256


@pytest.mark.parametrize(
    "field,value",
    [
        ("review_case_id", "another-case"),
        ("review_record_sha256", "0" * 64),
        ("cost_fact_sha256", "0" * 64),
    ],
)
def test_original_receipt_rejects_modified_proposition(field, value):
    fact, key = next(real_costs())
    data = presentation(fact, key).model_dump(mode="json")
    data[field] = value
    with pytest.raises(ValidationError, match="完整命题"):
        R04CostPresentation.model_validate(data)


def test_wrong_fact_raw_source_and_automatic_review_rejected():
    costs = list(real_costs())
    fact, key = costs[0]
    record = presentation(fact, key)
    with pytest.raises(ValueError, match="身份或摘要"):
        record.validate_fact(costs[1][0], ("million",))
    data = record.model_dump(mode="json")
    data["receipt"]["source_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="原格摘要"):
        R04CostPresentation.model_validate(data).validate_fact(fact, ("million",))
    data["receipt"]["mode"] = "qualified_automatic"
    with pytest.raises(ValidationError, match="独立签收"):
        R04CostPresentation.model_validate(data)


@pytest.mark.parametrize("index", [1, 2, 3])
def test_legacy_input_and_reports_remain_byte_identical(index):
    meta = json.loads((BASELINE / "result.json").read_bytes())["legacy_baselines"][index - 1]
    value = DiligenceInputs.model_validate_json((ROOT / meta["input_path"]).read_bytes())
    assert value.sha256 == meta["input_sha256"]
    assert value.policy.sha256 == meta["policy_sha256"]
    report = analyze_diligence(value)
    assert (
        report.model_dump_json().encode()
        == (BASELINE / f"legacy-v{index}-report.json").read_bytes()
    )
    assert (
        render_diligence(report).markdown.encode()
        == (BASELINE / f"legacy-v{index}-report.md").read_bytes()
    )
