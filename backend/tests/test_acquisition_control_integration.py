"""Real API/P4/P1 controls with explicitly synthetic offline report content."""

import asyncio
import importlib.util
import uuid
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import undefer

from app.acquisition.actions import AcquisitionAction
from app.api.product_access import AccessEntry, allowed_documents
from app.db.models.acquisition import AcquisitionJob, ReportDisclosure, ReportDocumentBinding
from app.db.models.governance import GovernancePrincipal
from app.db.models.index_jobs import ProductUpload
from app.db.models.jobs import IngestJob, JobStatus
from app.db.models.runs import Run, RunEvent, RunStep, StepStatus
from app.runs import repository as core
from app.runs.worker import RunWorker
from tests.p6_support import seed_principal
from tests.test_acquisition_actions_integration import synthetic_parse
from tests.test_acquisition_api_integration import OTHER_TOKEN
from tests.test_acquisition_api_integration import application as application
from tests.test_acquisition_api_integration import deployment as deployment
from tests.test_acquisition_source import make_store as make_store
from tests.test_acquisition_source import unpaced as unpaced

pytestmark = pytest.mark.integration


async def create(client, args):
    response = await client.post("/api/v1/report-acquisitions", json=args["intent"])
    assert response.status_code == 202, response.text
    return "/api/v1/report-acquisitions/" + response.json()["data"]["acquisition_id"]


async def drive(app, path, client):
    status = (await client.get(path)).json()["data"]
    worker = RunWorker(
        app.state.acquisition.factory,
        acquisition_registry=app.state.acquisition.registry,
        instance_id="isolated-control-worker",
    )
    claimed = await core.claim_run(
        app.state.acquisition.factory,
        uuid.UUID(status["run_id"]),
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_acquisitions=True,
    )
    assert claimed is not None
    await worker.execute_run(uuid.UUID(status["run_id"]), claimed[0])
    return (await client.get(path)).json()["data"]


async def finish(app, path, client):
    status = (await client.get(path)).json()["data"]
    if status["ingest_job_id"]:
        async with asyncio.timeout(20):
            while True:
                async with app.state.acquisition.factory() as session:
                    job = await session.get(IngestJob, uuid.UUID(status["ingest_job_id"]))
                    if job.status not in {JobStatus.PENDING, JobStatus.RUNNING}:
                        break
                await asyncio.sleep(0.02)
        assert job.status == JobStatus.SUCCEEDED, job.error
    status = await drive(app, path, client)
    assert status["stage"] == "completed", status
    return status


def confirm_body(candidates):
    candidate = candidates["eligible"][0]
    return {
        "request_id": str(uuid.uuid4()),
        "expected_version": candidates["version"],
        "candidate_id": candidate["candidate_id"],
        "source_record_sha256": candidate["source_record_sha256"],
        "reason": "isolated owner version decision",
    }


async def test_owner_confirmation_resumes_frozen_selection_and_replays_receipt(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config, result_mode="ambiguous") as (app, client, calls):
        path = await create(client, args)
        waiting = await drive(app, path, client)
        assert waiting["stage"] == "awaiting_confirmation" and len(calls) == 2
        candidates = (await client.get(path + "/candidates")).json()["data"]
        assert len(candidates["eligible"]) == 2
        body = confirm_body(candidates)
        assert (
            await client.post(
                path + "/confirm", json={**body, "expected_version": body["expected_version"] - 1}
            )
        ).status_code == 409
        assert (
            await client.post(path + "/confirm", json={**body, "source_record_sha256": "0" * 64})
        ).status_code == 409
        for suffix in ("", "/candidates", "/events"):
            assert (
                await client.get(path + suffix, headers={"Authorization": "Bearer " + OTHER_TOKEN})
            ).status_code == 404
        assert (
            await client.post(
                path + "/confirm", json=body, headers={"Authorization": "Bearer " + OTHER_TOKEN}
            )
        ).status_code == 404
        accepted = await client.post(path + "/confirm", json=body)
        assert accepted.status_code == 202, accepted.text
        assert (await client.post(path + "/confirm", json=body)).json()["data"] == accepted.json()[
            "data"
        ]
        assert (
            await client.post(path + "/confirm", json={**body, "reason": "changed reason"})
        ).status_code == 409
        await drive(app, path, client)
        done = await finish(app, path, client)
        assert done["confirmation"]["actor"] == "local-operator"
        assert (await client.post(path + "/confirm", json=body)).json()["data"] == accepted.json()[
            "data"
        ]
        assert (
            await client.post(
                path + "/resume",
                json={"request_id": str(uuid.uuid4()), "expected_version": done["version"]},
            )
        ).status_code == 409
        async with p6_factory() as session:
            binding = await session.scalar(select(ReportDocumentBinding))
            disclosure = await session.get(ReportDisclosure, binding.disclosure_id)
            assert disclosure.candidate_id == body["candidate_id"]
            assert await session.scalar(select(func.count()).select_from(IngestJob)) == 1
        page = (await client.get(path + "/events?limit=2")).json()["data"]
        assert len(page["events"]) == 2
        tail = (await client.get(path + f"/events?after={page['next_cursor']}")).json()["data"]
        ids = [e["event_id"] for e in page["events"] + tail["events"]]
        assert ids == list(range(1, tail["next_cursor"] + 1))
        assert sum(e["event_type"] == "acquisition_control_accepted" for e in tail["events"]) == 1
        assert (await client.get(path + "/events?limit=1001")).status_code == 422
        assert len(calls) == source.usage(done["acquisition_id"])["http_requests"] == 3


async def test_concurrent_decisions_accept_only_one_version(p6_factory, deployment, application):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config, result_mode="ambiguous") as (app, client, _):
        path = await create(client, args)
        await drive(app, path, client)
        candidates = (await client.get(path + "/candidates")).json()["data"]
        a = confirm_body(candidates)
        b = {
            **a,
            "request_id": str(uuid.uuid4()),
            "candidate_id": candidates["eligible"][1]["candidate_id"],
            "source_record_sha256": candidates["eligible"][1]["source_record_sha256"],
        }
        responses = await asyncio.gather(
            client.post(path + "/confirm", json=a), client.post(path + "/confirm", json=b)
        )
        assert sorted(r.status_code for r in responses) == [202, 409]
        assert (await client.get(path)).json()["data"]["version"] == candidates["version"] + 1


@pytest.mark.parametrize(
    "mode", ["incomplete", "same_day", "identity_conflict", "content_conflict"]
)
async def test_confirmation_does_not_override_missing_evidence(
    p6_factory, deployment, application, mode
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    if mode == "same_day":
        args["intent"]["as_of"] = "2025-04-03T12:00:00+08:00"
    result_mode = (
        "incomplete"
        if mode == "incomplete"
        else ("" if mode == "content_conflict" else "ambiguous")
    )
    async with application(source, config, result_mode=result_mode) as (app, client, calls):
        if mode == "content_conflict":
            app.state.ingest.parser = partial(synthetic_parse, year=2023)
        path = await create(client, args)
        status = await drive(app, path, client)
        if mode == "content_conflict":
            async with asyncio.timeout(20):
                while True:
                    async with p6_factory() as session:
                        p1 = await session.get(IngestJob, uuid.UUID(status["ingest_job_id"]))
                    if p1.status == JobStatus.SUCCEEDED:
                        break
                    await asyncio.sleep(0.02)
            status = await drive(app, path, client)
            assert status["stage"] == "awaiting_confirmation" and not status["access_granted"]
        candidates = (await client.get(path + "/candidates")).json()["data"]
        candidate = next(
            c
            for c in candidates["discovery"]["candidates"]
            if c["report_type"] == "annual_full"
            and c["fiscal_year"] == args["intent"]["fiscal_year"]
            and c["language"] == "zh"
        )
        body = {
            "request_id": str(uuid.uuid4()),
            "expected_version": candidates["version"],
            "candidate_id": candidate["candidate_id"],
            "source_record_sha256": candidate["source_record_sha256"],
            "reason": "isolated decision",
        }
        if mode == "identity_conflict":
            async with p6_factory() as session:
                job = await session.get(AcquisitionJob, uuid.UUID(path.rsplit("/", 1)[-1]))
                job.discovery = {
                    **job.discovery,
                    "candidates": [
                        *job.discovery["candidates"],
                        {
                            **candidate,
                            "org_id": "conflicting-org",
                            "source_record_sha256": "a" * 64,
                        },
                    ],
                }
                await session.commit()
        response = await client.post(path + "/confirm", json=body)
        assert response.status_code == 409, response.text
        assert len(calls) == (3 if mode == "content_conflict" else 2)


async def test_source_pause_and_restore_preserve_original_request(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (app, client, calls):
        path = await create(client, args)
        await source.set_enabled(False, actor="deployment", reason="isolated pause")
        paused = await drive(app, path, client)
        assert paused["stage"] == "paused" and not calls
        assert uuid.UUID(paused["run_id"]) not in await core.list_claimable_run_ids(
            p6_factory, include_acquisitions=True
        )
        body = {"request_id": str(uuid.uuid4()), "expected_version": paused["version"]}
        assert (await client.post(path + "/resume", json=body)).status_code == 422
        await source.set_enabled(True, actor="deployment", reason="isolated restore")
        frozen_run = await core.get_run(p6_factory, uuid.UUID(paused["run_id"]))
        response = await client.post(path + "/resume", json=body)
        assert response.status_code == 202, response.text
        assert (await client.post(path + "/resume", json=body)).json()["data"] == response.json()[
            "data"
        ]
        resumed_run = await core.get_run(p6_factory, uuid.UUID(paused["run_id"]))
        assert resumed_run.budget_limits == frozen_run.budget_limits
        assert resumed_run.budget_snapshot == frozen_run.budget_snapshot
        assert resumed_run.execution_config == frozen_run.execution_config
        await drive(app, path, client)
        done = await finish(app, path, client)
        assert done["intent"] == paused["intent"] and done["run_id"] == paused["run_id"]
        assert len(calls) == 3


async def test_failed_p1_requires_explicit_successor_without_another_download(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (app, client, calls):

        def fail_parse(*a, **kw):
            raise ValueError("isolated P1 failure")

        app.state.ingest.parser = fail_parse
        path = await create(client, args)
        first = await drive(app, path, client)
        async with asyncio.timeout(20):
            while True:
                async with p6_factory() as session:
                    failed = await session.get(IngestJob, uuid.UUID(first["ingest_job_id"]))
                if failed.status == JobStatus.FAILED:
                    break
                await asyncio.sleep(0.02)
        paused = await drive(app, path, client)
        assert paused["stage"] == "paused" and paused["reason"] == "ingest_failed"
        body = {"request_id": str(uuid.uuid4()), "expected_version": paused["version"]}
        assert (await client.post(path + "/resume", json=body)).status_code == 409
        app.state.ingest.parser = synthetic_parse
        body["retry_ingest"] = True
        response = await client.post(path + "/resume", json=body)
        assert response.status_code == 202, response.text
        successor = response.json()["data"]["ingest_job_id"]
        assert successor != first["ingest_job_id"]
        assert (await client.post(path + "/resume", json=body)).json()["data"] == response.json()[
            "data"
        ]
        done = await finish(app, path, client)
        async with p6_factory() as session:
            jobs = (
                await session.scalars(
                    select(IngestJob)
                    .options(undefer(IngestJob.source_data))
                    .order_by(IngestJob.attempt)
                )
            ).all()
            assert [j.attempt for j in jobs] == [1, 2]
            assert jobs[0].status == JobStatus.FAILED and jobs[0].source_data == jobs[1].source_data
            saved = await session.get(AcquisitionJob, uuid.UUID(done["acquisition_id"]))
            assert len(saved.handoff_history) == 2
        assert len(calls) == source.usage(done["acquisition_id"])["http_requests"] == 3


async def test_disabled_source_pauses_before_download_and_resumes_same_attempt(
    p6_factory, deployment, application, monkeypatch
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    original = AcquisitionAction._local
    disabled = False

    async def disable_after_selection(self, *a, **kw):
        nonlocal disabled
        await original(self, *a, **kw)
        if self.operation == "acquisition.select@1" and not disabled:
            disabled = True
            await source.set_enabled(False, actor="deployment", reason="isolated download pause")

    monkeypatch.setattr(AcquisitionAction, "_local", disable_after_selection)
    async with application(source, config) as (app, client, calls):
        path = await create(client, args)
        paused = await drive(app, path, client)
        assert paused["stage"] == "paused" and len(calls) == 2
        async with p6_factory() as session:
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(RunEvent)
                    .where(
                        RunEvent.type == "dispatch_intent",
                        RunEvent.payload["request_fingerprint"]["operation"].astext
                        == "acquisition.download@1",
                    )
                )
                == 0
            )
        await source.set_enabled(True, actor="deployment", reason="isolated restoration")
        response = await client.post(
            path + "/resume",
            json={"request_id": str(uuid.uuid4()), "expected_version": paused["version"]},
        )
        assert response.status_code == 202, response.text
        await drive(app, path, client)
        done = await finish(app, path, client)
        steps = await core.list_steps(p6_factory, uuid.UUID(done["run_id"]))
        assert steps[2].attempt == 1 and len(calls) == 3


async def test_disabled_source_recovers_download_receipt_without_a_new_send(
    p6_factory, deployment, application, monkeypatch
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    original = core.settle_and_succeed

    async def lose_settlement(*a, **kw):
        if kw.get("detail", {}).get("usage_schema") == "internal-http-v1":
            raise RuntimeError("isolated lost download commit")
        return await original(*a, **kw)

    async with application(source, config) as (app, client, calls):
        path = await create(client, args)
        monkeypatch.setattr(core, "settle_and_succeed", lose_settlement)
        with pytest.raises(RuntimeError, match="lost download"):
            await drive(app, path, client)
        monkeypatch.setattr(core, "settle_and_succeed", original)
        assert len(calls) == 3
        status = (await client.get(path)).json()["data"]
        await source.set_enabled(False, actor="deployment", reason="isolated pause after receipt")
        async with p6_factory() as session:
            run = await session.get(Run, uuid.UUID(status["run_id"]))
            run.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await session.commit()
        recovered = await drive(app, path, client)
        assert recovered["stage"] == "paused" and recovered["binding_status"] == "bytes_verified"
        assert recovered["ingest_job_id"] is None and len(calls) == 3
        await source.set_enabled(True, actor="deployment", reason="isolated restoration")
        response = await client.post(
            path + "/resume",
            json={"request_id": str(uuid.uuid4()), "expected_version": recovered["version"]},
        )
        assert response.status_code == 202, response.text
        await drive(app, path, client)
        done = await finish(app, path, client)
        assert len(calls) == source.usage(done["acquisition_id"])["http_requests"] == 3


@pytest.mark.parametrize(
    "blocked", ["unknown", "cancel", "active_lease", "authorization", "registry"]
)
async def test_resume_requires_an_available_original_execution(
    p6_factory, deployment, application, blocked
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (app, client, calls):
        path = await create(client, args)
        await source.set_enabled(False, actor="deployment", reason="isolated pause")
        status = await drive(app, path, client)
        await source.set_enabled(True, actor="deployment", reason="isolated restore")
        async with p6_factory() as session:
            run = await session.get(Run, uuid.UUID(status["run_id"]))
            if blocked == "unknown":
                step = await session.scalar(
                    select(RunStep).where(
                        RunStep.run_id == run.run_id, RunStep.logical_step_id == "discover"
                    )
                )
                step.status = StepStatus.UNKNOWN
            elif blocked == "cancel":
                run.cancel_requested_at = datetime.now(UTC)
            elif blocked == "active_lease":
                await core.claim_run(
                    p6_factory,
                    run.run_id,
                    worker_instance="isolated-holder",
                    lease_ttl_s=60,
                    include_acquisitions=True,
                )
            elif blocked == "authorization":
                principal = await session.get(GovernancePrincipal, "local-operator")
                principal.authorization_version += 1
            else:
                run.execution_config = {
                    **run.execution_config,
                    "action_registry_version": "unavailable-version",
                }
            await session.commit()
        response = await client.post(
            path + "/resume",
            json={"request_id": str(uuid.uuid4()), "expected_version": status["version"]},
        )
        assert response.status_code == (403 if blocked == "authorization" else 409), response.text
        assert not calls
        async with p6_factory() as session:
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(RunEvent)
                    .where(RunEvent.type == "acquisition_control_accepted")
                )
                == 0
            )


async def test_disable_removes_only_acquisition_grant_and_preserves_history(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (app, client, _):
        path = await create(client, args)
        await drive(app, path, client)
        done = await finish(app, path, client)
        doc_id = uuid.UUID(done["doc_id"])
        entry = AccessEntry(principal="product-user", token_sha256="0" * 64)
        assert await allowed_documents(p6_factory, entry) == {doc_id}
        await source.set_enabled(False, actor="deployment", reason="isolated disable")
        historical = (await client.get(path)).json()["data"]
        assert historical["access_granted"] and not historical["consumption_allowed"]
        assert (
            historical["doc_id"] == done["doc_id"]
            and historical["verification"] == done["verification"]
        )
        assert (await client.get("/api/v1/product-documents")).json()["data"]["documents"] == []
        assert await allowed_documents(
            p6_factory, entry.model_copy(update={"doc_ids": [doc_id]})
        ) == {doc_id}
        async with p6_factory() as session:
            session.add(
                ProductUpload(principal=entry.principal, job_id=uuid.UUID(done["ingest_job_id"]))
            )
            await session.commit()
        assert await allowed_documents(p6_factory, entry) == {doc_id}
        await source.set_enabled(True, actor="deployment", reason="isolated restore")
        assert (await client.get(path)).json()["data"]["consumption_allowed"]


async def test_confirmation_migration_roundtrip_and_evidence_guard(
    p6_factory, deployment, application
):
    path = (
        Path(__file__).parents[1] / "migrations/versions/20261109_1200_acquisition_confirmation.py"
    )
    spec = importlib.util.spec_from_file_location("confirmation_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    async with p6_factory() as session:

        def roundtrip(conn):
            with Operations.context(MigrationContext.configure(conn)):
                migration.downgrade()
                migration.upgrade()
            assert "confirmation" in {
                c["name"] for c in inspect(conn).get_columns("acquisition_jobs")
            }

        await (await session.connection()).run_sync(roundtrip)
        await session.commit()
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config, result_mode="ambiguous") as (app, client, _):
        route = await create(client, args)
        await drive(app, route, client)
        candidates = (await client.get(route + "/candidates")).json()["data"]
        assert (
            await client.post(route + "/confirm", json=confirm_body(candidates))
        ).status_code == 202
        async with p6_factory() as session:

            def reject(conn):
                with (
                    Operations.context(MigrationContext.configure(conn)),
                    pytest.raises(RuntimeError, match="持久证据"),
                ):
                    migration.downgrade()

            await (await session.connection()).run_sync(reject)
