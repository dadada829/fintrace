"""真实PG上的v3登记、八State与发布；业务画像缺项不得隐藏。"""

from uuid import uuid4

import pytest
from sqlalchemy import text

from app.diligence.action import DiligenceAction
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_sources import ProfileSourceContext
from app.diligence.store import published_report, register_inputs
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository
from tests.test_p5_business import inputs
from tests.test_p5_workflow_integration import context as context

pytestmark = pytest.mark.integration


async def test_v3_eight_states_publish_source_validation_and_profile_gaps(context, tmp_path):
    data = inputs().model_dump(mode="json")
    data["schema_version"] = "p5-diligence-inputs-v3"
    value = DiligenceInputs.model_validate(data)
    async with context.factory() as session:
        digest = await register_inputs(
            session,
            value,
            prepared_by="engineering-v3-missing-profile",
            profile_sources=ProfileSourceContext({}, frozenset(), frozenset(), {}),
        )
        await session.commit()
    registry = ActionRegistry([DiligenceAction()])
    run = await create_diligence(
        context.factory,
        input_sha256=digest,
        request_id=uuid4(),
        namespace="v3-engineering",
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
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
    assert claimed
    await worker.execute_run(run.run_id, claimed[0])
    assert (await core.get_run(context.factory, run.run_id)).status.value == "succeeded"
    progress = await repository.load_progress(context.factory, run.run_id)
    assert len(progress["states"]) == 8 and all(s["status"] == "passed" for s in progress["states"])
    async with context.factory() as session:
        result = await published_report(session, run.run_id)
        report = result["report"]
        assert report["schema_version"] == "p5-diligence-report-v3"
        assert len(report["source_validation"]) == len(value.target.snapshot.facts)
        assert report["status"] == "degraded"
        assert any("missing_profile" in gap for gap in report["gaps"])
        assert await session.scalar(text("SELECT count(*) FROM budget_ledger")) == 0
