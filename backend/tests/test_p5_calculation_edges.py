"""Synthetic numerical boundary fixtures; no financial labels or independent reviews."""

import copy
import json
from uuid import uuid4

import pytest

from app.diligence.contracts import FactsSnapshot
from app.diligence.inputs import DiligenceInputs, ReviewReceipt
from app.diligence.plan import initial_plan, repair_plan
from app.rules.engine import evaluate_rules
from app.runs.canonical import canonical_args_sha256
from tests.test_p5_business import changed, inputs, synthetic_value
from tests.test_p5_evidence import repaired_inputs, source


@pytest.mark.parametrize(
    "metric,code,threshold,outcome",
    [
        ("accounts_receivable_net", "R07", "182", "clear"),
        ("accounts_receivable_net", "R07", "181.99", "triggered"),
        ("inventories", "R08", "182", "clear"),
        ("inventories", "R08", "181.99", "triggered"),
    ],
)
def test_turnover_uses_two_complete_average_balances_and_actual_days(
    metric, code, threshold, outcome
):
    bundle = synthetic_value(inputs(), metric, "100")
    bundle = synthetic_value(bundle, "net_sales", "100")
    bundle = synthetic_value(bundle, "cost_of_revenue", "100")
    bundle = synthetic_value(bundle, metric, "200", at="2025-09-27")
    data = bundle.model_dump(mode="json")
    snapshot = data["target"]["snapshot"]
    opening = copy.deepcopy(
        next(
            f
            for f in snapshot["facts"]
            if f["metric_code"] == metric and f["period"]["end"] == "2024-09-28"
        )
    )
    opening["fact_id"], opening["source"]["cell_id"] = str(uuid4()), str(uuid4())
    opening["period"]["end"] = "2023-09-30"
    snapshot["analysis"]["periods"].append(opening["period"])
    snapshot["facts"].append(opening)
    data["target"]["snapshot_sha256"] = FactsSnapshot.model_validate(snapshot).sha256
    data["resources"]["max_facts"] = 100
    bundle = changed(
        DiligenceInputs.model_validate(data),
        max_period_day_difference=7,
        receivable_days_increase=threshold,
        inventory_days_increase=threshold,
    )
    result = next(
        r for r in evaluate_rules(bundle, codes=(code,)) if str(r.period.end) == "2025-09-27"
    )
    assert result.outcome == outcome
    assert [m.value for m in result.measures] == [546, 364, 182]
    assert len(result.inputs) == 6


def test_cash_composition_requires_declared_adjustments_and_retains_source():
    bundle = inputs()
    period = max(
        (p for p in bundle.target.snapshot.analysis.periods if p.kind == "duration"),
        key=lambda p: p.end,
    )
    composition = {
        "period": period.model_dump(mode="json"),
        "component_metrics": [
            "cash_at_beginning_of_period",
            "cfo_operating",
            "cfi_investing",
            "cff_financing",
            "fx_adjustment",
        ],
        "source": source(bundle),
    }
    receipt = ReviewReceipt(
        source_sha256=composition["source"]["raw_sha256"],
        proposition_sha256=canonical_args_sha256(composition),
        actor="synthetic-test",
        version="test",
        mode="human_verified",
        reason="Not an actual completeness review",
    )
    data = bundle.model_dump(mode="json")
    data["cash_compositions"] = [{**composition, "receipt": receipt.model_dump(mode="json")}]
    data["policy"]["qualification_hashes"] = [receipt.sha256]
    data["resources"]["max_text_bytes"] = 10000
    result = next(
        r
        for r in evaluate_rules(DiligenceInputs.model_validate(data), codes=("R05",))
        if r.period == period
    )
    assert result.outcome == "unassessed" and result.reason == "missing_input"


def retrieval_inputs():
    bundle = repaired_inputs(admitted=False)
    data = bundle.model_dump(mode="json")
    candidate = bundle.candidate_causes[0]
    from uuid import uuid5

    request = {
        "query": "Synthetic missing-evidence protocol request",
        "allowed_doc_ids": [str(bundle.target.snapshot.analysis.documents[0].doc_id)],
        "entity_id": str(bundle.target.snapshot.analysis.entity_id),
        "manifest": {"parser_version": bundle.target.snapshot.analysis.documents[0].parser_version},
    }
    data["retrieval_manifest_sha256"] = "0" * 64
    data["evidence_revisions"][1]["retrieval_requests"] = [
        {
            "hypothesis_id": str(uuid5(candidate.observation_id, candidate.category)),
            "requirement": "synthetic-support-or-refutation",
            "args_json": json.dumps(request),
        }
    ]
    return DiligenceInputs.model_validate(data)


def test_frozen_retrieval_is_inserted_before_evaluation_without_rewriting_prefix():
    bundle = retrieval_inputs()
    old = initial_plan(uuid4(), bundle)
    new = repair_plan(uuid4(), bundle, old, old.states[5].state_id)
    assert old.states[:6] == new.states[:6]
    assert new.states[6].groups[0][0].operation == "p3.retrieve@1"
    assert new.states[6].groups[1][0].operation == "p5.local@2"


def test_identical_frozen_retrieval_and_out_of_scope_entity_are_rejected():
    bundle = retrieval_inputs()
    data = bundle.model_dump(mode="json")
    data["evidence_revisions"].append(
        {"revision": 2, "retrieval_requests": data["evidence_revisions"][1]["retrieval_requests"]}
    )
    with pytest.raises(ValueError, match="重复发送"):
        DiligenceInputs.model_validate(data)
    data = bundle.model_dump(mode="json")
    query = data["evidence_revisions"][1]["retrieval_requests"][0]
    args = json.loads(query["args_json"])
    args["entity_id"] = str(uuid4())
    query["args_json"] = json.dumps(args)
    with pytest.raises(ValueError, match="检索主体"):
        DiligenceInputs.model_validate(data)
