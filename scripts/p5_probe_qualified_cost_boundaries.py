"""用真实成本输入重签篡改命题，证明登记门不因自报human_verified而放行。"""

import asyncio
import json
import sys
from dataclasses import replace
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.cost_sources import reviewed_case, validate_review_mapping, verify_cost_sources
from app.diligence.inputs import DiligenceInputs, R04CostPresentation, ReviewReceipt
from scripts.p5_register_sap_subtotal_sources import save
from scripts.p5_verify_sap_qualified_cost_workflow import prepare, source_context

BASE = ROOT / "docs/review/2026-10-29-p5-qualified-cost-acceptance-evidence"


def changed_source(value, field):
    data = value.model_dump(mode="json")
    record = data["r04_cost_presentations"][0]
    snapshot = data["target"]["snapshot"]
    fact = next(f for f in snapshot["facts"] if f["fact_id"] == record["cost_fact_id"])
    fact["source"][field] = str(uuid5(NAMESPACE_URL, "p5-cost-bad-" + field))
    if field == "table_id":
        for item in snapshot["facts"]:
            if item["period"] == fact["period"] and item["metric_code"] in (
                "total_revenue",
                "cost_of_revenue",
                "gross_profit",
            ):
                item["source"][field] = fact["source"][field]
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    cost = next(f for f in frozen.facts if str(f.fact_id) == record["cost_fact_id"])
    old_receipt = R04CostPresentation.model_validate(record).receipt.sha256
    record["cost_fact_sha256"] = cost.sha256
    payload = {k: v for k, v in record.items() if k != "receipt"}
    payload["cost_fact_id"] = UUID(payload["cost_fact_id"])
    proposition = R04CostPresentation.model_construct(**payload).proposition_sha256
    record["receipt"]["proposition_sha256"] = proposition
    new = R04CostPresentation.model_validate(record)
    data["policy"]["qualification_hashes"] = [
        new.receipt.sha256 if h == old_receipt else h
        for h in data["policy"]["qualification_hashes"]
    ]
    return DiligenceInputs.model_validate(data)


async def main():
    value = prepare("sap-2025")
    results = []
    async with source_context("sap-2025") as context:
        for field in ("chunk_id", "table_id"):
            modified = changed_source(value, field)
            try:
                await verify_cost_sources(modified, context)
            except ValueError as exc:
                if "实际来源" not in str(exc):
                    raise
                results.append(
                    {"attack": "self_resigned_" + field, "rejected": True, "reason": str(exc)}
                )
            else:
                raise ValueError("自签伪造真实源身份未被拒绝")
        record = value.r04_cost_presentations[0]
        cases = [
            (
                "unapproved_review_root",
                record,
                replace(context, approved_review_hashes=frozenset()),
            ),
            (
                "tampered_review_content",
                record,
                replace(context, evidence={**context.evidence, record.review_record_sha256: b"{}"}),
            ),
        ]
        data = record.model_dump(mode="json")
        data["review_case_id"] = "candidate:sap-2025:R04:2021-12-31"
        payload = {k: v for k, v in data.items() if k != "receipt"}
        payload["cost_fact_id"] = UUID(payload["cost_fact_id"])
        data["receipt"]["proposition_sha256"] = R04CostPresentation.model_construct(
            **payload
        ).proposition_sha256
        cases.append(
            ("self_resigned_wrong_review_case", R04CostPresentation.model_validate(data), context)
        )
        receipt = ReviewReceipt.model_validate(
            {**record.receipt.model_dump(mode="json"), "actor": "assistant"}
        )
        cases.append(
            (
                "self_claimed_human_verification",
                R04CostPresentation(
                    **{**record.model_dump(exclude={"receipt"}), "receipt": receipt}
                ),
                context,
            )
        )
        for name, candidate, source in cases:
            try:
                reviewed_case(candidate, source)
            except ValueError as exc:
                results.append({"attack": name, "rejected": True, "reason": str(exc)})
            else:
                raise ValueError("复核边界篡改未被拒绝")
        case = reviewed_case(record, context)
        cost = value.facts()[record.cost_fact_id]
        selected = tuple(
            f
            for f in value.target.snapshot.facts
            if f.period == cost.period
            and f.metric_code in ("total_revenue", "cost_of_revenue", "gross_profit")
        )
        another = prepare("sap-2024")
        # 选共同完整年度，检验同名同金额也不能跨原件版本借用签收。
        shared_record = next(
            r
            for r in value.r04_cost_presentations
            if str(value.facts()[r.cost_fact_id].period.end) == "2024-12-31"
        )
        shared_case = reviewed_case(shared_record, context)
        cross_original = tuple(
            f
            for f in another.target.snapshot.facts
            if str(f.period.end) == "2024-12-31"
            and f.metric_code in ("total_revenue", "cost_of_revenue", "gross_profit")
        )
        other_period = next(
            f.period
            for f in value.target.snapshot.facts
            if f.metric_code == "cost_of_revenue" and f.period != cost.period
        )
        pure_cases = [
            ("cross_original_version", shared_case, cross_original),
            (
                "cross_complete_period",
                case,
                tuple(f.model_copy(update={"period": other_period}) for f in selected),
            ),
            (
                "changed_cost_scale",
                case,
                tuple(
                    f.model_copy(update={"scale": 1}) if f.fact_id == cost.fact_id else f
                    for f in selected
                ),
            ),
        ]
        for name, reviewed, facts in pure_cases:
            try:
                validate_review_mapping(reviewed, facts)
            except ValueError as exc:
                results.append({"attack": name, "rejected": True, "reason": str(exc)})
            else:
                raise ValueError("跨原件、期间或倍率未被拒绝")
    BASE.mkdir(exist_ok=True)
    result = {
        "attacks": results,
        "rejected": len(results),
        "accepted": 0,
        "database_writes": 0,
        "model_calls": 0,
    }
    save(BASE / "boundary-probes-v2.json", result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
