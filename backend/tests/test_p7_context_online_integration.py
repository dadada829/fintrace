"""P7 上下文审计的在线接线集成：真实归因步骤发送前写审计，不发送内容变更。"""

from __future__ import annotations

import json
from uuid import NAMESPACE_URL, uuid4, uuid5

import httpx
import pytest
from sqlalchemy import select

from app.db.models.diligence import DiligenceArtifact
from app.diligence.action import DiligenceAction
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.online import AttributionAction
from app.diligence.store import register_inputs
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from tests.test_p5_evidence import repaired_inputs
from tests.test_p5_quality_online import profile
from tests.test_p5_workflow_integration import context as context

pytestmark = pytest.mark.integration


async def test_attribution_send_writes_audit_before_model_call(context, tmp_path) -> None:
    base = repaired_inputs()
    data = base.model_dump(mode="json")
    data["attribution"] = {
        "profile": profile().model_copy(update={"max_input_bytes": 8192}).model_dump(mode="json"),
        "max_output_tokens": 100,
        "max_proposals": 4,
        "timeout_s": 5,
        "currency": "test-units",
        "price_per_million_total_tokens": "0.3",
        "price_basis_sha256": "0" * 64,
    }
    bundle = DiligenceInputs.model_validate(data)
    candidate = bundle.candidate_causes[0]
    hid = uuid5(candidate.observation_id, candidate.category)
    sid = uuid5(
        NAMESPACE_URL, "p5-source:" + bundle.evidence_revisions[1].evidence[0].source.sha256
    )
    sends = []

    async def response(request):
        sends.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": "test",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "proposals": [
                                        {"hypothesis_id": str(hid), "source_ids": [str(sid)]}
                                    ]
                                }
                            )
                        },
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            },
        )

    action = AttributionAction("fake-key", transport=httpx.MockTransport(response))
    registry = ActionRegistry([DiligenceAction(), action])
    async with context.factory() as session:
        await register_inputs(session, bundle, prepared_by="p7-context-online-test")
        await session.commit()
    run = await create_diligence(
        context.factory,
        input_sha256=bundle.sha256,
        request_id=uuid4(),
        namespace="p7-context-online",
        budget_limits={"tokens": "1000", "tool_calls": "1", "replans": "2"},
        execution_config={
            "action_registry_version": registry_version(registry),
            "p7_context_audit": {"enabled": True, "policy_version": "p7-context-v1"},
        },
    )
    worker = RunWorker(
        context.factory, registry=registry, provider_root=str(tmp_path), workflow_enabled=True
    )
    claimed = await core.claim_run(
        context.factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])

    assert len(sends) == 1
    async with context.factory() as session:
        rows = list(
            (
                await session.scalars(
                    select(DiligenceArtifact).where(
                        DiligenceArtifact.run_id == run.run_id,
                        DiligenceArtifact.business_key.like("p7-context/%"),
                    )
                )
            ).all()
        )
    assert len(rows) == 1
    audit = rows[0].payload["audit"]
    assert audit["policy_version"] == "p7-context-v1"
    assert audit["before_bytes"] == audit["after_bytes"]
    assert audit["status"] == "unchanged"
    assert audit["token_metrics_available"] is False
    assert "system" in audit["protected_fields"]
    assert "candidates" in audit["protected_fields"]
