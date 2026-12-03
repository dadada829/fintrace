"""Same-report columns stay distinct from ordinary two-report inputs."""

from hashlib import sha256
from uuid import uuid4

import pytest

from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES
from app.rules.engine import evaluate_rules
from tests.test_p5_business import inputs


@pytest.mark.parametrize(
    ("defect", "outcome", "reason"),
    [
        (None, "triggered", None),
        ("missing", "unassessed", "missing_input"),
        ("wrong_version", "unassessed", "source_identity_unavailable"),
        ("conflicting", "unassessed", "ambiguous"),
        ("wrong_row", "unassessed", "source_identity_unavailable"),
    ],
)
def test_r06_same_report_columns(defect, outcome, reason):
    bundle = inputs()
    policy = BusinessPolicy.model_validate(
        bundle.policy.model_dump()
        | {
            "r06_input_basis": "same_report_annual_statement_columns",
            "revenue_metric": "total_revenue",
            "divergence_threshold": "0.05",
            "max_period_day_difference": 1,
        }
    )
    base = bundle.target.snapshot.model_dump(mode="json")
    doc = base["analysis"]["documents"][0]
    old_doc = doc | {"doc_id": str(uuid4()), "file_sha256": "f" * 64, "version": 2}
    current = {"kind": "duration", "start": "2024-01-01", "end": "2024-12-31"}
    prior = {"kind": "duration", "start": "2023-01-01", "end": "2023-12-31"}
    base["analysis"].update(currency="CNY", periods=[current, prior])
    template = next(f for f in base["facts"] if f["period"]["kind"] == "duration")
    base.update(facts=[], gaps=[])
    for index, (metric, values) in enumerate(
        (
            ("total_revenue", ("91", "100")),
            ("cfo_operating", ("49", "100")),
        )
    ):
        table_id = str(uuid4())
        for column, (code, period, value) in enumerate(
            zip(ANNUAL_COMPARISON_CODES[metric], (current, prior), values, strict=True)
        ):
            identity_doc = old_doc if defect == "wrong_version" and index == column == 1 else doc
            source = template["source"] | {
                "doc_id": identity_doc["doc_id"],
                "file_sha256": identity_doc["file_sha256"],
                "table_id": table_id,
                "row": index,
                "col": column,
                "cell_id": str(uuid4()),
                "raw_text": value,
                "cell_value": value,
            }
            source["raw_sha256"] = sha256(value.encode()).hexdigest()
            fact = template | {
                "fact_id": str(uuid4()),
                "metric_code": code,
                "period": period,
                "currency": "CNY",
                "unit": "元",
                "scale": 1,
                "value": value,
                "source": source,
            }
            if index == column == 1:
                if defect == "missing":
                    # A regular prior Fact cannot substitute for the comparative cell.
                    fact["metric_code"] = metric
                elif defect == "conflicting":
                    base["facts"].append(fact | {"fact_id": str(uuid4()), "scale": 1000})
                elif defect == "wrong_row":
                    source["row"] += 1
            base["facts"].append(fact)
    if defect == "wrong_version":
        base["analysis"]["documents"].append(old_doc)
    snapshot = FactsSnapshot.model_validate(base)
    prepared = DiligenceInputs(
        target=SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256),
        policy=policy,
        resources=bundle.resources.model_copy(
            update={
                "max_documents": 2,
                "max_original_bytes": bundle.resources.max_original_bytes * 2,
            }
        ),
    )
    result = next(r for r in evaluate_rules(prepared, codes=("R06",)) if r.period.end.year == 2024)
    assert (result.outcome, result.reason) == (outcome, reason)
    if outcome == "triggered":
        assert len({i.fact_id for i in result.inputs}) == 4
        assert {m.name: str(m.value) for m in result.measures} == {
            "revenue_growth": "-0.09",
            "cfo_growth": "-0.51",
            "growth_divergence": "0.42",
        }
    else:
        assert not result.measures
