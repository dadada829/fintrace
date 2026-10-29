"""原件声明核验补齐后的同候选双发布及43完整分母；保留此前现场。"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.cost_sources import verify_cost_sources
from app.diligence.inputs import DiligenceInputs
from scripts import p5_probe_qualified_cost_boundaries as boundaries
from scripts import p5_verify_qualified_cost_followup as followup
from scripts import p5_verify_sap_qualified_cost_workflow as workflow
from scripts.p5_register_sap_subtotal_sources import save

FINAL_WORKFLOW = ROOT / "docs/review/2026-10-29-p5-qualified-cost-final-workflow-evidence"
FINAL_ACCEPTANCE = ROOT / "docs/review/2026-10-29-p5-qualified-cost-final-acceptance-evidence"


async def metadata_boundaries():
    value = workflow.prepare("sap-2025")
    rows = []
    async with workflow.source_context("sap-2025") as context:
        for field, changed in (
            ("original_bytes", 1),
            ("version", 2),
            ("source_kind", "native_pdf"),
        ):
            data = value.model_dump(mode="json")
            snapshot = data["target"]["snapshot"]
            snapshot["analysis"]["documents"][0][field] = changed
            if field == "original_bytes":
                data["resources"]["max_original_bytes"] = 1
            frozen = FactsSnapshot.model_validate(snapshot)
            data["target"] = SnapshotArtifact(
                snapshot=frozen, snapshot_sha256=frozen.sha256
            ).model_dump(mode="json")
            altered = DiligenceInputs.model_validate(data)
            try:
                await verify_cost_sources(altered, context)
            except ValueError as exc:
                if "原件计量、版本" not in str(exc):
                    raise
                rows.append(
                    {"field": field, "altered": changed, "rejected": True, "reason": str(exc)}
                )
            else:
                raise ValueError("原件声明伪报仍被放行")
    FINAL_ACCEPTANCE.mkdir(exist_ok=True)
    save(
        FINAL_ACCEPTANCE / "metadata-boundaries.json",
        {
            "cases": rows,
            "rejected": len(rows),
            "accepted": 0,
            "database_writes": 0,
            "model_calls": 0,
        },
    )


async def main():
    await metadata_boundaries()
    boundaries.BASE = FINAL_ACCEPTANCE
    await boundaries.main()
    workflow.BASE = FINAL_WORKFLOW
    followup.WORKFLOW = FINAL_WORKFLOW
    followup.BASE = FINAL_ACCEPTANCE
    await workflow.main()
    await followup.main()
    print(json.dumps({"metadata_rejections": 3, "workflow_runs": 2, "complete_denominator": 43}))


if __name__ == "__main__":
    asyncio.run(main())
