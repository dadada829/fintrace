"""真实 R12 段落金额经过自有 PG schema 的八阶段与原子发布。"""

from uuid import uuid4

import pytest
from sqlalchemy import text

from app.diligence.action import DiligenceAction
from app.diligence.creation import create_diligence
from app.diligence.store import published_report, register_inputs
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository
from tests import test_p5_workflow_integration as workflow
from tests.test_p5_policy_timing import future_inputs
from tests.test_p5_reviewed_policies import saved

pytestmark = pytest.mark.integration
context = workflow.context


@pytest.mark.parametrize("case", ["reviewed_current", "announced_future"])
async def test_real_r12_numbers_survive_eight_states_and_atomic_publication(
    context, tmp_path, case
):
    # 未来材料是明确标注的工程接线夹具，不将政策选择伪作独立业务复核。
    inputs = future_inputs() if case == "announced_future" else saved()
    async with context.factory() as session:
        await register_inputs(session, inputs, prepared_by="codex-r12-owned-schema-verification")
        await session.commit()
    registry = ActionRegistry([DiligenceAction()])
    run = await create_diligence(
        context.factory,
        input_sha256=inputs.sha256,
        request_id=uuid4(),
        namespace="p5-r12-test",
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
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded"
    progress = await repository.load_progress(context.factory, run.run_id)
    assert len(progress["states"]) == 8
    assert all(s["status"] == "passed" for s in progress["states"])
    async with context.factory() as session:
        result = await published_report(session, run.run_id)
        report = result["report"]
        assert report["input_sha256"] == inputs.sha256
        assert len(report["rules"]) == (12 if case == "announced_future" else 32)
        assert sum(r["outcome"] == "triggered" for r in report["rules"]) == 1
        assert {str(a.fact_id) for a in inputs.narrative_amounts} <= {
            c["source_id"] for c in report["claims"]
        }
        assert "billion USD" in result["markdown"]
        if case == "announced_future":
            assert report["policy_changes"][0]["context"]["impact_measurement"] == "forecast"
            assert report["policy_changes"][0]["context"]["effective_period"]["end"] == "2023-06-30"
            assert "已宣布未来重大变更" in result["markdown"]
            assert result["markdown"].count("预测影响，尚未实现") == 2
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 1
        assert await session.scalar(text("SELECT count(*) FROM budget_ledger")) == 0
        assert (
            await session.scalar(text("SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL"))
            == 0
        )
    events = await core.list_events(context.factory, run.run_id, after=0)
    assert sum(e.type == "diligence_report_published" for e in events) == 1
