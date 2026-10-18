"""Metering protocol with explicit local fake responses, never real online proof."""

import json
from uuid import NAMESPACE_URL, uuid4, uuid5

import httpx
import pytest
from sqlalchemy import text

from app.diligence.action import DiligenceAction
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.online import AttributionAction
from app.diligence.store import published_report, register_inputs
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from tests.test_p5_evidence import repaired_inputs
from tests.test_p5_quality_online import profile
from tests.test_p5_workflow_integration import context as context

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("missing_usage", [False, True])
async def test_bounded_model_send_settles_or_remains_unknown_without_resend(
    context, tmp_path, missing_usage
):
    base = repaired_inputs()
    data = base.model_dump(mode="json")
    p = profile().model_copy(update={"max_input_bytes": 8192})
    data["attribution"] = {
        "profile": p.model_dump(mode="json"),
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
        payload = {
            "model": "test",
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": json.dumps(
                            {"proposals": [{"hypothesis_id": str(hid), "source_ids": [str(sid)]}]}
                        )
                    },
                }
            ],
        }
        if not missing_usage:
            payload["usage"] = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        return httpx.Response(200, json=payload)

    action = AttributionAction("fake-key", transport=httpx.MockTransport(response))
    registry = ActionRegistry([DiligenceAction(), action])
    async with context.factory() as session:
        await register_inputs(session, bundle, prepared_by="synthetic-online-protocol-test")
        await session.commit()
    run = await create_diligence(
        context.factory,
        input_sha256=bundle.sha256,
        request_id=uuid4(),
        namespace="online-protocol",
        budget_limits={"tokens": "1000", "tool_calls": "1", "replans": "2"},
        execution_config={"action_registry_version": registry_version(registry)},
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
    await worker.execute_run(run.run_id, claimed[0])
    result = await core.get_run(context.factory, run.run_id)
    steps = await core.list_steps(context.factory, run.run_id)
    remote = next(s for s in steps if s.operation == action.operation)
    assert len(sends) == 1
    if missing_usage:
        assert remote.status.value == "unknown"
        assert result.budget_snapshot["tokens"]["reserved"] == "1000"
        assert result.budget_snapshot["tokens"]["spent"] == "0"
        await worker.execute_run(run.run_id, claimed[0])
        assert len(sends) == 1
        after = await core.get_run(context.factory, run.run_id)
        assert after.budget_snapshot == result.budget_snapshot
        async with context.factory() as session:
            assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 0
    else:
        assert result.status.value == "succeeded" and remote.status.value == "succeeded"
        assert remote.result["independent_qualification"] is False
        assert remote.result["actual_cost"] == "0.0000045"
        assert (
            result.budget_snapshot["tokens"]["spent"] == "15"
            and result.budget_snapshot["tokens"]["reserved"] == "0"
        )
        async with context.factory() as session:
            published = await published_report(session, run.run_id)
            assert all(
                h["evidence"]
                for h in published["report"]["hypotheses"]
                if h["status"] == "confirmed"
            )
