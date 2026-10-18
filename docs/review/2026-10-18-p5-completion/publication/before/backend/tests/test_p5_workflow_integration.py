"""Real deterministic P5 workflow on a random owned PG schema; no model sends."""

import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.diligence_guards import GUARD_DDL
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.creation import create_diligence
from app.diligence.store import published_report, register_inputs
from app.errors import NotFoundError, RunStateConflictError
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID, TemplateSnapshot
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository
from tests.test_p5_business import inputs

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]


@pytest_asyncio.fixture
async def context(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from scripts.p5_local_probe import local_probe

    async with local_probe() as probe:
        async with probe.factory() as session:
            for ddl in GUARD_DDL:
                await session.execute(text(ddl))
            template = TemplateSnapshot(
                template_id=DEFAULT_TEMPLATE_ID,
                version=1,
                content=DEFAULT_TEMPLATE,
                content_sha256=__import__("hashlib").sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
                variables=("task", "subject", "periods", "documents"),
            )
            session.add(
                PromptTemplate(
                    template_id=template.template_id,
                    version=1,
                    content=template.content,
                    content_sha256=template.content_sha256,
                    variables=list(template.variables),
                    active=True,
                )
            )
            await register_inputs(session, inputs(), prepared_by="p5-owned-schema-test")
            await session.commit()
        yield probe


async def create(context, tmp_path, *, request_id=None):
    registry = ActionRegistry([DiligenceAction()])
    run = await create_diligence(
        context.factory,
        input_sha256=inputs().sha256,
        request_id=request_id or uuid4(),
        namespace="p5-test",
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
    return run, worker, claimed[0]


async def test_eight_real_states_publish_one_version_without_supplier_receipts(context, tmp_path):
    run, worker, token = await create(context, tmp_path)
    async with context.factory() as session:
        with pytest.raises(NotFoundError):
            await published_report(session, run.run_id)
    await worker.execute_run(run.run_id, token)
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded"
    progress = await repository.load_progress(context.factory, run.run_id)
    assert len(progress["states"]) == 8 and all(s["status"] == "passed" for s in progress["states"])
    async with context.factory() as session:
        result = await published_report(session, run.run_id)
        assert result["report"]["status"] == "degraded"
        assert len(result["report"]["rules"]) == 32
        assert result["markdown"].startswith("# 尽调报告")
        assert await session.scalar(text("SELECT count(*) FROM budget_ledger")) == 0
        assert (
            await session.scalar(text("SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL"))
            == 0
        )
        assert await session.scalar(text("SELECT count(*) FROM diligence_bindings")) == 1
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 1
    events = await core.list_events(context.factory, run.run_id, after=0)
    assert [e.event_id for e in events] == list(range(1, final.event_seq + 1))
    assert sum(e.type == "diligence_report_published" for e in events) == 1


async def test_same_request_concurrently_returns_same_run(context, tmp_path):
    rid = uuid4()

    async def submit():
        return await create_diligence(
            context.factory,
            input_sha256=inputs().sha256,
            request_id=rid,
            namespace="parallel",
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": "test"},
        )

    first, second = await asyncio.gather(submit(), submit())
    assert first.run_id == second.run_id
    with pytest.raises(RunStateConflictError):
        await create_diligence(
            context.factory,
            input_sha256=inputs().sha256,
            request_id=rid,
            namespace="parallel",
            budget_limits={"tokens": "1", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": "test"},
        )


async def test_immutable_artifact_and_publication_gate(context, tmp_path):
    run, worker, token = await create(context, tmp_path)
    await worker.execute_run(run.run_id, token)
    for sql in (
        "UPDATE diligence_artifacts SET payload='{}'::jsonb",
        "DELETE FROM diligence_publications",
        "UPDATE runs SET status='failed'",
        "UPDATE run_workflows SET phase='state_executor'",
    ):
        async with context.factory() as session:
            with pytest.raises(DBAPIError):
                await session.execute(text(sql))
                await session.commit()


async def test_cancel_keeps_final_report_unpublished(context, tmp_path):
    run, worker, token = await create(context, tmp_path)
    await core.request_cancel(context.factory, run.run_id)
    await worker.execute_run(run.run_id, token)
    assert (await core.get_run(context.factory, run.run_id)).status.value == "canceled"
    async with context.factory() as session:
        with pytest.raises(NotFoundError):
            await published_report(session, run.run_id)


async def test_cancel_during_local_compute_discards_result_and_converges(
    context, tmp_path, monkeypatch
):
    import threading

    from app.diligence import action

    ready, release = threading.Event(), threading.Event()
    original = action.compute

    def held(*args, **kwargs):
        if args[1] == "equations":
            ready.set()
            assert release.wait(timeout=8)
        return original(*args, **kwargs)

    monkeypatch.setattr(action, "compute", held)
    run, worker, token = await create(context, tmp_path)
    task = asyncio.create_task(worker.execute_run(run.run_id, token))
    try:
        assert await asyncio.to_thread(ready.wait, 8)
        await core.request_cancel(context.factory, run.run_id)
    finally:
        release.set()
    await asyncio.wait_for(task, 10)
    assert (await core.get_run(context.factory, run.run_id)).status.value == "canceled"
    async with context.factory() as session:
        assert (
            await session.scalar(
                text("SELECT count(*) FROM diligence_artifacts WHERE business_key='equations/0'")
            )
            == 0
        )
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 0


async def test_publication_insert_requires_terminal_state_and_matching_publish_event(
    context, tmp_path
):
    from app.db.models.diligence import DiligenceArtifact, DiligencePublication
    from app.diligence.store import content

    run, _, _ = await create(context, tmp_path)
    async with context.factory() as session:
        row = DiligenceArtifact(
            run_id=run.run_id,
            artifact_id=uuid4(),
            business_key="report/0",
            kind="report",
            **content({}),
        )
        session.add(row)
        await session.flush()
        session.add(
            DiligencePublication(
                run_id=run.run_id, artifact_id=row.artifact_id, sha256=row.sha256, event_id=1
            )
        )
        with pytest.raises(DBAPIError, match="publication must share"):
            await session.commit()


async def test_qualified_suffix_repair_retains_hypothesis_history_and_joins(context, tmp_path):
    from tests.test_p5_evidence import repaired_inputs

    bundle = repaired_inputs(polarity="refutes")
    registry = ActionRegistry([DiligenceAction()])
    async with context.factory() as session:
        await register_inputs(session, bundle, prepared_by="synthetic-protocol-test")
        await session.commit()
    run = await create_diligence(
        context.factory,
        input_sha256=bundle.sha256,
        request_id=uuid4(),
        namespace="repair",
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
    await worker.execute_run(run.run_id, claimed[0])
    progress = await repository.load_progress(context.factory, run.run_id)
    assert len(progress["states"]) == 9
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded" and final.budget_snapshot["replans"]["spent"] == "1"
    async with context.factory() as session:
        published = await published_report(session, run.run_id)
        assert any(
            h["kind"] == "cause" and h["status"] == "rejected"
            for h in published["report"]["hypotheses"]
        )
        assert await session.scalar(text("SELECT count(*) FROM hypotheses WHERE revision=3")) == 1
        assert await session.scalar(text("SELECT count(*) FROM evidence_citations")) > 0
        assert await session.scalar(text("SELECT count(*) FROM finding_citations")) > 0


@pytest.mark.parametrize(
    "point,stage",
    [
        ("P5_business_before_commit", "evidence"),
        ("P5_business_after_commit", "evidence"),
        ("P5_business_binding_committed", "rank"),
        ("P4B_progress_flushed_before_commit", "report_generation"),
        ("P4B_progress_committed", "report_generation"),
    ],
)
async def test_independent_process_death_and_natural_recovery(context, tmp_path, point, stage):
    registry = ActionRegistry([DiligenceAction()])
    run = await create_diligence(
        context.factory,
        input_sha256=inputs().sha256,
        request_id=uuid4(),
        namespace="process",
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
        execution_config={
            "action_registry_version": registry_version(registry),
            "lease_ttl_s": 6,
            "heartbeat_interval_s": 1,
            "max_attempts": 3,
            "suspect_after_missed_heartbeats": 2,
        },
    )
    proof = tmp_path / "crash.jsonl"
    env = dict(
        os.environ,
        P4_CRASH_POINT=point,
        P4_CRASH_STAGE=stage,
        P4_PROBE=str(proof),
        PYTHONIOENCODING="utf-8",
    )
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(ROOT / "scripts/p5_workflow_probe.py"),
        "--schema",
        context.schema,
        "--run-id",
        str(run.run_id),
        "--provider-root",
        str(tmp_path / "provider"),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=45)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode != 0 and await asyncio.to_thread(proof.exists), stderr.decode(
        errors="replace"
    )
    before = await core.get_run(context.factory, run.run_id)
    worker = RunWorker(
        context.factory,
        registry=registry,
        provider_root=str(tmp_path / "provider"),
        workflow_enabled=True,
    )
    if before.status.value != "succeeded":
        claimed = None
        async with asyncio.timeout(12):
            while claimed is None:
                claimed = await core.claim_run(
                    context.factory,
                    run.run_id,
                    worker_instance=worker.instance_id,
                    lease_ttl_s=60,
                    include_workflows=True,
                )
                if claimed is None:
                    await asyncio.sleep(0.1)
        await worker.execute_run(run.run_id, claimed[0])
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded"
    async with context.factory() as session:
        result = await published_report(session, run.run_id)
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 1
        assert await session.scalar(text("SELECT count(*) FROM diligence_bindings")) == 1
        assert await session.scalar(text("SELECT count(*) FROM budget_ledger")) == 0
        assert await session.scalar(text("SELECT count(*) FROM diligence_artifacts")) == 10
    evidence = os.environ.get("P5_COMPLETION_EVIDENCE_DIR")
    if evidence:
        record = {
            "point": point,
            "stage": stage,
            "child_exit": process.returncode,
            "lease_expiry": "natural",
            "final_status": final.status.value,
            "report_sha256": result["sha256"],
            "probe": json.loads(await asyncio.to_thread(proof.read_text, encoding="utf-8")),
            "schema": context.schema,
            "model_send_attempts": 0,
        }
        await asyncio.to_thread(
            (Path(evidence) / f"{point}-{stage}.json").write_text,
            json.dumps(record, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
