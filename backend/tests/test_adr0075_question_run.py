"""Run the isolated ADR-0075 slice on an existing official PDF and actual P4 tables."""

import asyncio
import hashlib
import json
import os
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from os import getenv
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.answer import question_runs as runtime
from app.answer.question_runs import AnnualQuestionRuns, SubmitAnnualQuestion
from app.api.product_access import AccessEntry, allowed_documents, lock_allowed_documents
from app.api.routers.question_runs import conversation_task_router, router
from app.config.models import AShareProfile, AShareReport
from app.conversations.materials import current_sources, load_selected
from app.conversations.schemas import SourceIdentity
from app.conversations.task_lookup import task_detail, task_metric_filters
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.db.models.question_runs import AnnualQuestionRequest
from app.db.models.runs import (
    QUESTION_RUN_KIND,
    BudgetLedger,
    Run,
    RunEvent,
    RunStatus,
    RunStep,
    StepStatus,
)
from app.embed.jobs import digest
from app.rag.models import ProbeReason, RouteChannel, StructuredOutcome
from app.runs import repository
from tests.adr0079_question_worker import AFTER_COMMIT
from tests.p6_support import P6_TOKEN
from tests.test_adr0079_m2_report_probe import _ORIGINAL_SHA256, _ingest_report
from tests.test_answer_a_share import _scope
from tests.test_conversation_api_integration import ALICE, BOB, build_app
from tests.test_p4_runs_api_integration import factory  # noqa: F401
from tests.test_p7_read_model_integration import _headers, p7  # noqa: F401

_BACKEND = Path(__file__).resolve().parents[1]
_PATH = "/api/v1/question-runs"
_QUESTION = "天地科技2025年合并营业收入是多少"


@pytest.mark.integration
@pytest.mark.parametrize("revoke", [False, True])
async def test_trend_takeover_keeps_completed_report(factory, monkeypatch, revoke):  # noqa: F811
    profile, template = _scope(hybrid=False)
    docs = {
        template.source.doc_id: template,
        **{
            doc_id: replace(template, source=template.source.model_copy(update={"doc_id": doc_id}))
            for doc_id in (uuid4(), uuid4())
        },
    }
    reports = tuple(
        profile.reports[0].model_copy(update={"doc_id": doc_id, "fiscal_year": year})
        for year, doc_id in zip((2024, 2023, 2022), docs, strict=True)
    )
    profile = profile.model_copy(update={"reports": reports, "annual_trend_enabled": True})
    granted = set(docs)
    fetched = []

    async def authorize(_db, _principal, ids, _lock):
        return ids & granted

    async def sources(_db, ids, **_kwargs):
        return frozenset(docs[doc_id].source for doc_id in ids)

    async def materialize(_db, current):
        return tuple(docs[source.doc_id] for source in current)

    async def admit(_db, _profile, documents):
        return documents

    async def fetch(deps, _parsed, *, report_id, **_kwargs):
        async with factory() as db:
            await deps.authorize_read(db)
        fetched.append(report_id)
        return StructuredOutcome(RouteChannel.FACTS, ProbeReason.UNIQUE_FACT), None

    monkeypatch.setattr(runtime, "current_sources", sources)
    monkeypatch.setattr(runtime, "load_selected", materialize)
    monkeypatch.setattr(runtime, "admit_reports", admit)
    monkeypatch.setattr(runtime, "collect_annual_trend_evidence", fetch)
    service = AnnualQuestionRuns(factory, profile, authorize)
    submitted = await service.submit(
        "alice",
        SubmitAnnualQuestion(
            request_id=uuid4(), question="2022年至2024年某制造合并总资产的逐年金额和趋势是什么？"
        ),
    )
    run_id = submitted.run_id
    publish = repository.mark_step_succeeded

    async def interrupt_after_commit(*args, **kwargs):
        await publish(*args, **kwargs)
        raise RuntimeError("worker stopped after committing the report")

    with monkeypatch.context() as interrupted:
        interrupted.setattr(repository, "mark_step_succeeded", interrupt_after_commit)
        with pytest.raises(RuntimeError, match="worker stopped"):
            await service.run_once(run_id, worker="first-worker")

    steps = await repository.list_steps(factory, run_id)
    assert steps[0].status is StepStatus.SUCCEEDED
    assert not await service.run_once(run_id, worker="competing-worker")
    assert (await service.get("alice", run_id)).answer is None
    async with factory.begin() as db:
        await db.execute(
            update(Run).where(Run.run_id == run_id).values(lease_expires_at=datetime.now(UTC))
        )
    if revoke:
        granted.remove(reports[0].doc_id)
    assert await service.run_once(run_id, worker="takeover-worker")

    final = await repository.list_steps(factory, run_id)
    assert final[0].attempt == 1 and final[0].result == steps[0].result
    assert final[-1].canonical_args["inputs"] == [step.logical_step_id for step in final[:-1]]
    if revoke:
        assert final[1].error == "source_unavailable"
        assert final[-1].result is None and fetched == [reports[-1].doc_id]
    else:
        assert fetched == [report.doc_id for report in reversed(reports)]
        answer = (await service.get("alice", run_id)).answer
        assert answer["sufficiency"] == "insufficient"
        assert not answer["evidence"]["answer_slots"]


@pytest.mark.parametrize(
    "question,filters",
    [
        ("继续上次的年报任务", {None}),
        ("上次的财报任务做到哪了？", {None}),
        ("查看2025年报任务", {None}),
        ("查找之前的年报任务", {None}),
        ("请帮我恢复刚才的天地科技２０２５年营收年报问答任务。", {"total_revenue"}),
        ("查看600582的2025年度合并总资产财报查询", {"total_assets"}),
        ("恢复2024年的年报任务", set()),
        ("继续中国神华2025年营收年报任务", set()),
        ("恢复上次的2025年母公司营收年报任务", set()),
        ("不要继续上次的年报任务", None),
        ("重新创建上次的年报任务", None),
        ("那同比呢", None),
        ("继续第一个问题", None),
        ("继续上次的尽调任务", None),
    ],
)
def test_annual_task_lookup_language(question, filters):
    detail = task_detail(question)
    result = (
        task_metric_filters(
            detail, ("天地科技", "600582"), 2025, frozenset({"total_revenue", "total_assets"})
        )
        if detail is not None
        else None
    )
    assert result == filters


async def _exercise_conversation_link(client, service, doc_id, body, visible, grants):
    collection = "/api/v1/conversations"
    for index in range(2):
        response = await client.post(
            collection, headers=ALICE, json={"selected_doc_ids": [str(doc_id)]}
        )
        assert response.status_code == 201, response.text
        if index == 0:
            current = response.json()["data"]["session_id"]
    other = response.json()["data"]["session_id"]
    session = f"{collection}/{current}"
    links = f"{session}/question-runs"

    async def locate(question="继续上次的年报任务", *, path=links, headers=ALICE, status=200):
        response = await client.post(f"{path}/locate", headers=headers, json={"question": question})
        assert response.status_code == status, response.text
        if status == 200:
            assert response.headers["Cache-Control"] == "no-store"
            return response.json()["data"]

    next_request = {**body, "request_id": str(uuid4())}
    created = await client.post(_PATH, headers=ALICE, json=next_request)
    assert created.status_code == 202, created.text
    run_id = UUID(created.json()["data"]["run_id"])
    standalone, linked = f"{_PATH}/{run_id}", f"{links}/{run_id}"
    link = {"run_id": str(run_id), "expected_scope_revision": 0}
    before = (await client.get(standalone, headers=ALICE)).json()["data"]
    assert (await client.get(linked, headers=ALICE)).status_code == 404
    assert (await locate())["outcome"] == "unavailable"
    assert (await client.post(links, headers=BOB, json=link)).status_code == 404
    first = await client.post(links, headers=ALICE, json=link)
    assert first.status_code == 200 and first.json()["data"]["task"] == before
    assert (await client.post(links, headers=ALICE, json=link)).json()["data"] == first.json()[
        "data"
    ]
    assert (await client.get(linked, headers=ALICE)).json()["data"] == first.json()["data"]
    assert (await client.get(linked, headers=BOB)).status_code == 404
    elsewhere = f"{collection}/{other}/question-runs"
    assert (await locate(path=elsewhere))["outcome"] == "unavailable"
    await locate(headers=BOB, status=404)
    assert (await client.get(f"{elsewhere}/{run_id}", headers=ALICE)).status_code == 404
    assert (await client.post(elsewhere, headers=ALICE, json=link)).status_code == 409
    assert (
        await client.post(
            f"{standalone}/pause",
            headers=ALICE,
            json={
                "request_id": str(uuid4()),
                "expected_version": 0,
            },
        )
    ).status_code == 202
    lookup = await locate("恢复刚才的天地科技2025年营收年报任务")
    assert lookup["outcome"] == "found" and lookup["scope_revision"] == 0
    (candidate,) = lookup["candidates"]
    assert candidate["run_id"] == str(run_id) and candidate["can_resume"]
    assert candidate["paused"] and candidate["control_version"] == 1
    assert candidate["metric_code"] == "total_revenue" and candidate["ticker"] == "600582"
    assert "answer" not in candidate and "question" not in candidate
    paused_view = (await client.get(linked, headers=ALICE)).json()["data"]["task"]
    assert candidate["event_watermark"] == paused_view["event_watermark"]
    assert paused_view["paused"] and paused_view["control_version"] == 1
    assert (await locate("那同比呢"))["outcome"] == "unsupported"
    assert (await locate("查看2024年年报任务"))["outcome"] == "unavailable"

    grant = grants.pop("alice")
    revoked = await locate()
    assert revoked["outcome"] == "unavailable" and revoked["candidates"] == []
    grants["alice"] = grant
    resume = {"request_id": str(uuid4()), "expected_version": 1}
    assert (
        await client.post(f"{standalone}/resume", headers=ALICE, json=resume)
    ).status_code == 409
    command = {**resume, "expected_scope_revision": 0, "confirmed": True}
    assert (
        await client.post(
            f"{linked}/resume",
            headers=ALICE,
            json={
                **command,
                "confirmed": False,
            },
        )
    ).status_code == 422
    async with service.factory.begin() as db:
        await db.execute(
            update(RunStep).where(RunStep.run_id == run_id).values(status=StepStatus.UNKNOWN)
        )
    blocked = (await locate())["candidates"][0]
    assert not blocked["can_resume"] and blocked["resume_blocked_reason"] == "unknown_step"
    assert (await client.post(f"{linked}/resume", headers=ALICE, json=command)).status_code == 409
    async with service.factory.begin() as db:
        await db.execute(
            update(RunStep).where(RunStep.run_id == run_id).values(status=StepStatus.PENDING)
        )

    # A second selection in this fixture exercises removal without changing Run authorization.
    decoy = uuid4()
    visible["alice"].add(decoy)

    async def select_material(material, context_version):
        changed = await client.patch(
            session,
            headers=ALICE,
            json={
                "selected_doc_ids": [str(material)],
                "expected_context_version": context_version,
            },
        )
        assert changed.status_code == 200, changed.text
        return changed.json()["data"]["scope_revision"]

    removed = await select_material(decoy, 0)
    assert (await locate())["outcome"] == "unavailable"
    assert (await client.get(linked, headers=ALICE)).status_code == 403
    assert (await client.post(f"{linked}/resume", headers=ALICE, json=command)).status_code == 409
    assert (
        await client.post(
            f"{linked}/resume",
            headers=ALICE,
            json={
                **command,
                "expected_scope_revision": removed,
            },
        )
    ).status_code == 403
    restored = await select_material(doc_id, 1)
    command["expected_scope_revision"] = restored
    async with service.factory.begin() as db:
        document = await db.get(Document, doc_id)
        original_version = document.version
        document.version += 1
    assert (await locate())["outcome"] == "unavailable"
    assert (await client.post(f"{linked}/resume", headers=ALICE, json=command)).status_code == 403
    async with service.factory.begin() as db:
        document = await db.get(Document, doc_id)
        document.version = original_version

    accepted = await client.post(f"{linked}/resume", headers=ALICE, json=command)
    assert accepted.status_code == 202, accepted.text
    assert (await client.post(f"{linked}/resume", headers=ALICE, json=command)).json()[
        "data"
    ] == accepted.json()["data"]
    assert await service.run_once(run_id, worker="conversation-resume")
    answer = (await client.get(linked, headers=ALICE)).json()["data"]["task"]
    assert answer["status"] == "succeeded" and answer["answer"]["citations"]
    assert answer["run_id"] == str(run_id)
    blocked = (await locate())["candidates"][0]
    assert not blocked["can_resume"] and blocked["resume_blocked_reason"] == "terminal"

    # Scope can change again between an accepted resume and the next worker claim.
    extra = await client.post(
        _PATH,
        headers=ALICE,
        json={"question": "天地科技2025年合并总资产是多少", "request_id": str(uuid4())},
    )
    assert extra.status_code == 202, extra.text
    another_id = UUID(extra.json()["data"]["run_id"])
    assert (
        await client.post(
            links,
            headers=ALICE,
            json={
                "run_id": str(another_id),
                "expected_scope_revision": restored,
            },
        )
    ).status_code == 200
    ambiguous = await locate("上次的年报任务做到哪了？")
    assert ambiguous["outcome"] == "choose_task" and not ambiguous["has_more"]
    assert {item["run_id"] for item in ambiguous["candidates"]} == {str(run_id), str(another_id)}
    narrowed = await locate("继续2025年总资产年报任务")
    assert narrowed["outcome"] == "found" and narrowed["candidates"][0]["run_id"] == str(another_id)
    for _ in range(4):
        duplicate = await client.post(
            _PATH, headers=ALICE, json={**body, "request_id": str(uuid4())}
        )
        assert duplicate.status_code == 202, duplicate.text
        attached = await client.post(
            links,
            headers=ALICE,
            json={
                "run_id": duplicate.json()["data"]["run_id"],
                "expected_scope_revision": restored,
            },
        )
        assert attached.status_code == 200, attached.text
    capped = await locate()
    assert capped["outcome"] == "choose_task" and capped["has_more"]
    assert len(capped["candidates"]) == 5
    assert (
        await client.post(
            f"{_PATH}/{another_id}/pause",
            headers=ALICE,
            json={
                "request_id": str(uuid4()),
                "expected_version": 0,
            },
        )
    ).status_code == 202
    assert (
        await client.post(
            f"{links}/{another_id}/resume",
            headers=ALICE,
            json={
                **command,
                "request_id": str(uuid4()),
            },
        )
    ).status_code == 202
    await select_material(decoy, 2)
    assert await service.run_once(another_id, worker="scope-changed-after-resume")
    rejected = (await client.get(f"{_PATH}/{another_id}", headers=ALICE)).json()["data"]
    assert rejected["status"] == "failed" and rejected["answer"] is None
    assert rejected["reason"] == "source_unavailable"
    assert (await client.delete(session, headers=ALICE)).status_code == 204
    await locate(status=404)
    assert (await client.get(linked, headers=ALICE)).status_code == 404
    assert (await client.get(standalone, headers=ALICE)).json()["data"] == answer
    async with service.factory() as db:
        events = (await db.scalars(select(RunEvent.type).where(RunEvent.run_id == run_id))).all()
        assert events.count("question_resumed") == events.count("step_succeeded") == 1
        payload = await db.scalar(
            select(RunEvent.payload).where(
                RunEvent.run_id == run_id, RunEvent.type == "question_resumed"
            )
        )
        assert payload["conversation_sha256"] == digest(
            {"conversation_id": current, "scope_revision": restored}
        )
        assert current not in str(payload)
        assert await db.scalar(select(func.count()).select_from(BudgetLedger)) == 0


async def _exercise_control(client, service, grants, body, monkeypatch):
    submitted = await client.post(_PATH, headers=ALICE, json={**body, "request_id": str(uuid4())})
    assert submitted.status_code == 202, submitted.text
    run_id = UUID(submitted.json()["data"]["run_id"])
    url = f"{_PATH}/{run_id}"
    ready, release = asyncio.Event(), asyncio.Event()
    fetch = runtime.run_evidence_retrieval

    async def hold_after_fact(*args, **kwargs):
        bundle = await fetch(*args, **kwargs)
        ready.set()
        await release.wait()
        return bundle

    with monkeypatch.context() as patch:
        patch.setattr(runtime, "run_evidence_retrieval", hold_after_fact)
        in_flight = asyncio.create_task(service.run_once(run_id, worker="paused-worker"))
        try:
            await asyncio.wait_for(ready.wait(), timeout=8)
            pause = {"request_id": str(uuid4()), "expected_version": 0}
            assert (await client.post(f"{url}/pause", headers=BOB, json=pause)).status_code == 404
            first, duplicate = await asyncio.gather(
                *(client.post(f"{url}/pause", headers=ALICE, json=pause) for _ in range(2))
            )
            assert first.status_code == duplicate.status_code == 202, first.text
            pause_receipt = first.json()["data"]
            assert duplicate.json()["data"] == pause_receipt
            assert pause_receipt["paused"] and pause_receipt["control_version"] == 1
            assert (
                await client.post(f"{url}/resume", headers=ALICE, json=pause)
            ).status_code == 409
            assert not await service.run_once(run_id, worker="must-not-claim-while-paused")
        finally:
            release.set()
            with pytest.raises(repository.LeaseLostError):
                await in_flight

    paused_id = pause_receipt["event_id"]
    paused = (await client.get(url, headers=ALICE)).json()["data"]
    assert paused["paused"] and paused["answer"] is None and paused["event_watermark"] == paused_id
    paused_events = await client.get(
        f"{url}/events", headers={**ALICE, "Last-Event-ID": str(paused_id - 1)}
    )
    assert paused_events.status_code == 200 and "event: question_paused" in paused_events.text
    assert paused_events.headers["Cache-Control"] == "no-store"
    assert pause["request_id"] not in paused_events.text
    assert (await client.get(f"{url}/events", headers=BOB)).status_code == 404

    resume = {"request_id": str(uuid4()), "expected_version": 1}
    alice = grants.pop("alice")
    assert (await client.post(f"{url}/resume", headers=ALICE, json=resume)).status_code == 403
    assert (await client.get(f"{url}/events", headers=ALICE)).status_code == 403
    grants["alice"] = alice
    resumed = await client.post(f"{url}/resume", headers=ALICE, json=resume)
    assert resumed.status_code == 202 and resumed.json()["data"]["control_version"] == 2
    assert await service.run_once(run_id, worker="resumed-worker")
    replay = await client.post(f"{url}/resume", headers=ALICE, json=resume)
    assert replay.json()["data"] == resumed.json()["data"]
    assert (await client.post(f"{url}/pause", headers=ALICE, json=pause)).json()[
        "data"
    ] == pause_receipt
    completed = (await client.get(url, headers=ALICE)).json()["data"]
    assert completed["status"] == "succeeded" and not completed["paused"]
    recovered = await client.get(
        f"{url}/events", headers={**ALICE, "Last-Event-ID": str(paused_id)}
    )
    assert recovered.status_code == 200
    assert (
        "event: question_resumed" in recovered.text
        and "event: step_recovered_pending" in recovered.text
    )
    assert "event: question_paused" not in recovered.text and "paused-worker" not in recovered.text
    assert "29242405598.11" not in recovered.text
    event_ids = [
        int(line.removeprefix("id: "))
        for line in recovered.text.splitlines()
        if line.startswith("id: ")
    ]
    assert event_ids == list(range(paused_id + 1, completed["event_watermark"] + 1))
    bad = await client.get(
        f"{url}/events", headers={**ALICE, "Last-Event-ID": str(event_ids[-1] + 1)}
    )
    assert bad.status_code == 422

    async with service.factory() as db:
        types = (await db.scalars(select(RunEvent.type).where(RunEvent.run_id == run_id))).all()
        assert all(
            types.count(name) == 1
            for name in ("question_paused", "question_resumed", "step_succeeded")
        )
        assert await db.scalar(select(func.count()).select_from(BudgetLedger)) == 0


async def _exercise_cancellation(client, service, doc_id, grants, body, monkeypatch):
    session = await client.post(
        "/api/v1/conversations", headers=ALICE, json={"selected_doc_ids": [str(doc_id)]}
    )
    assert session.status_code == 201, session.text
    session_id = session.json()["data"]["session_id"]
    links = f"/api/v1/conversations/{session_id}/question-runs"
    created = await client.post(_PATH, headers=ALICE, json={**body, "request_id": str(uuid4())})
    assert created.status_code == 202, created.text
    run_id = UUID(created.json()["data"]["run_id"])
    standalone, scoped = f"{_PATH}/{run_id}", f"{links}/{run_id}"
    linked = await client.post(
        links, headers=ALICE, json={"run_id": str(run_id), "expected_scope_revision": 0}
    )
    assert linked.status_code == 200, linked.text
    command = {"request_id": str(uuid4()), "expected_version": 0}
    confirmed = {**command, "confirmed": True, "expected_scope_revision": 0}
    assert (
        await client.post(f"{standalone}/cancel", headers=ALICE, json=command)
    ).status_code == 409
    assert (await client.post(f"{scoped}/cancel", headers=BOB, json=confirmed)).status_code == 404
    assert (
        await client.post(f"{scoped}/cancel", headers=ALICE, json={**confirmed, "confirmed": False})
    ).status_code == 422
    assert (
        await client.post(
            f"{scoped}/cancel", headers=ALICE, json={**confirmed, "expected_scope_revision": 1}
        )
    ).status_code == 409

    ready, release = asyncio.Event(), asyncio.Event()
    publish = repository.mark_step_succeeded

    async def hold_before_commit(*args, **kwargs):
        ready.set()
        await release.wait()
        await publish(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(repository, "mark_step_succeeded", hold_before_commit)
        worker = asyncio.create_task(service.run_once(run_id, worker="cancel-before-publish"))
        try:
            await asyncio.wait_for(ready.wait(), timeout=15)
            first, duplicate = await asyncio.gather(
                *(client.post(f"{scoped}/cancel", headers=ALICE, json=confirmed) for _ in range(2))
            )
            assert first.status_code == duplicate.status_code == 202, first.text
            receipt = first.json()["data"]
            assert receipt == duplicate.json()["data"]
            requested = (await client.get(scoped, headers=ALICE)).json()["data"]["task"]
            assert requested["cancel_requested"] and requested["answer"] is None
            assert requested["control_version"] == receipt["control_version"] == 1
            resume = {**confirmed, "request_id": str(uuid4()), "expected_version": 1}
            assert (
                await client.post(f"{scoped}/resume", headers=ALICE, json=resume)
            ).status_code == 409
        finally:
            release.set()
            with pytest.raises(repository.LeaseLostError):
                await worker

    grant = grants.pop("alice")
    assert (await client.post(f"{scoped}/cancel", headers=ALICE, json=confirmed)).status_code == 403
    assert await service.run_once(run_id, worker="finish-revoked-cancel")
    grants["alice"] = grant
    canceled = (await client.get(scoped, headers=ALICE)).json()["data"]["task"]
    assert canceled["status"] == "canceled" and canceled["answer"] is None
    assert (await client.post(f"{scoped}/cancel", headers=ALICE, json=confirmed)).json()[
        "data"
    ] == receipt
    assert not await service.run_once(run_id, worker="already-canceled")
    stream = await client.get(
        f"{standalone}/events", headers={**ALICE, "Last-Event-ID": str(receipt["event_id"] - 1)}
    )
    assert stream.status_code == 200
    assert (
        stream.text.count("event: cancel_requested")
        == stream.text.count("event: run_canceled")
        == 1
    )
    assert "event: step_succeeded" not in stream.text and confirmed["request_id"] not in stream.text

    created = await client.post(_PATH, headers=ALICE, json={**body, "request_id": str(uuid4())})
    assert created.status_code == 202, created.text
    paused_id = UUID(created.json()["data"]["run_id"])
    paused = f"{_PATH}/{paused_id}"
    assert (await client.post(f"{paused}/pause", headers=ALICE, json=command)).status_code == 202
    conflict = await client.post(f"{paused}/cancel", headers=ALICE, json=command)
    assert conflict.status_code == 409
    cancel = {"request_id": str(uuid4()), "expected_version": 1}
    assert (await client.post(f"{paused}/cancel", headers=ALICE, json=cancel)).status_code == 202
    assert paused_id in await repository.list_claimable_run_ids(
        service.factory, question_runs_only=True
    )
    assert await service.run_once(paused_id, worker="cancel-paused")
    assert (await client.get(paused, headers=ALICE)).json()["data"]["status"] == "canceled"
    async with service.factory() as db:
        saved = (await db.scalars(select(RunStep).where(RunStep.run_id == run_id))).one()
        assert saved.result is None
        assert await db.scalar(select(func.count()).select_from(BudgetLedger)) == 0
        assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0


async def _kill_worker_at(service, run_id, point, probe):
    async with service.factory() as db:
        schema = await db.scalar(text("SHOW search_path"))
        database_url = db.bind.url.render_as_string(hide_password=False)
    config = {
        "search_path": schema,
        "database_url": database_url,
        "profile": service.profile.model_dump(mode="json"),
        "run_id": str(run_id),
    }
    env = {key: value for key, value in os.environ.items() if not key.startswith("P4_CRASH_")}
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "tests.adr0079_question_worker",
        cwd=_BACKEND,
        env={**env, "P4_CRASH_POINT": point, "P4_PROBE": str(probe)},
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(json.dumps(config).encode()), 45
        )
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode and probe.is_file(), stderr.decode(errors="replace")
    (record,) = probe.read_text(encoding="utf-8").splitlines()
    event = json.loads(record)
    assert event["point"] == point and event["run_id"] == str(run_id)
    # Windows virtual environments can start the interpreter behind a launcher PID.
    assert f"WORKER_PID={event['pid']}".encode() in stdout.splitlines()


async def _exercise_publication_crashes(client, service, doc_id, body, tmp_path):
    session = await client.post(
        "/api/v1/conversations", headers=ALICE, json={"selected_doc_ids": [str(doc_id)]}
    )
    assert session.status_code == 201, session.text
    session_id = session.json()["data"]["session_id"]
    tasks = f"/api/v1/conversations/{session_id}/question-runs"
    for point in ("OQ9_parent_flushed_before_commit", AFTER_COMMIT):
        request = {**body, "request_id": str(uuid4())}
        created = await client.post(_PATH, headers=ALICE, json=request)
        assert created.status_code == 202, created.text
        initial = created.json()["data"]
        run_id = UUID(initial["run_id"])
        linked = await client.post(
            tasks, headers=ALICE, json={"run_id": str(run_id), "expected_scope_revision": 0}
        )
        assert linked.status_code == 200, linked.text
        async with service.factory() as db:
            step_id = await db.scalar(select(RunStep.step_id).where(RunStep.run_id == run_id))
        await _kill_worker_at(service, run_id, point, tmp_path / f"{point}.jsonl")
        path = f"{tasks}/{run_id}"
        crashed = (await client.get(path, headers=ALICE)).json()["data"]["task"]
        if point != AFTER_COMMIT:
            assert crashed["status"] == "running" and crashed["answer"] is None
            async with service.factory() as db:
                step = await db.get(RunStep, step_id)
                assert step.status is StepStatus.RUNNING and step.result is None
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(RunEvent)
                        .where(
                            RunEvent.run_id == run_id,
                            RunEvent.type.in_(("step_succeeded", "run_succeeded")),
                        )
                    )
                    == 0
                )
            assert not await service.run_once(run_id, worker="before-lease-expiry")
            async with service.factory.begin() as db:
                await db.execute(
                    update(Run)
                    .where(Run.run_id == run_id)
                    .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
                )
            competing = await asyncio.gather(
                service.run_once(run_id, worker="restart-first"),
                service.run_once(run_id, worker="restart-second"),
            )
            assert sum(competing) == 1
        else:
            assert crashed["status"] == "succeeded" and crashed["answer"]["citations"]
        assert not await service.run_once(run_id, worker="terminal-restart")
        completed = (await client.get(path, headers=ALICE)).json()["data"]["task"]
        replay = await client.post(_PATH, headers=ALICE, json=request)
        assert replay.status_code == 202 and replay.json()["data"] == completed
        assert completed["status"] == "succeeded"
        assert completed["answer"]["evidence"]["answer_slots"][0]["value"] == "29242405598.11"
        if point == AFTER_COMMIT:
            assert completed == crashed
        events = await client.get(
            f"{_PATH}/{run_id}/events",
            headers={**ALICE, "Last-Event-ID": str(initial["event_watermark"])},
        )
        assert events.status_code == 200
        assert (
            events.text.count("event: step_succeeded")
            == events.text.count("event: run_succeeded")
            == 1
        )
        assert events.text.count("event: step_recovered_pending") == int(point != AFTER_COMMIT)
        async with service.factory() as db:
            (step,) = (await db.scalars(select(RunStep).where(RunStep.run_id == run_id))).all()
            assert step.step_id == step_id and step.status is StepStatus.SUCCEEDED
            assert await db.scalar(select(func.count()).select_from(BudgetLedger)) == 0
            assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0


@pytest.mark.integration
async def test_question_kind_is_hidden_from_legacy_and_governance_run_views(p7):  # noqa: F811
    run = await repository.create_run(
        p7.factory,
        kind=QUESTION_RUN_KIND,
        plan=[
            repository.PlanStep(
                logical_step_id="fact", operation="annual_report_question.fact@1", canonical_args={}
            )
        ],
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
        execution_config={"action_registry_version": "fixture"},
    )
    for root in ("/api/v1/p7/runs", "/api/v1/runs"):
        for suffix in ("", "/events"):
            response = await p7.client.get(
                f"{root}/{run.run_id}{suffix}", headers=_headers(P6_TOKEN)
            )
            assert response.status_code == 404
        cancel = await p7.client.post(f"{root}/{run.run_id}/cancel", headers=_headers(P6_TOKEN))
        assert cancel.status_code == 404
    listing = await p7.client.get("/api/v1/p7/runs", headers=_headers(P6_TOKEN))
    assert listing.status_code == 200
    assert listing.json()["data"]["items"] == []
    assert (await repository.get_run(p7.factory, run.run_id)).status is RunStatus.PENDING


@pytest.mark.integration
async def test_same_key_replay_works_with_one_database_connection(factory, monkeypatch):  # noqa: F811
    run = await repository.create_run(
        factory,
        kind=QUESTION_RUN_KIND,
        plan=[
            repository.PlanStep(
                logical_step_id="fact", operation="annual_report_question.fact@1", canonical_args={}
            )
        ],
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
        execution_config={"action_registry_version": "fixture"},
    )
    engine = factory.kw["bind"]
    async with factory.begin() as db:
        schema = await db.scalar(select(func.current_schema()))
        body = SubmitAnnualQuestion(request_id=uuid4(), question=_QUESTION)
        db.add(
            AnnualQuestionRequest(
                principal_id="alice",
                request_id=body.request_id,
                request_sha256=digest({"question": body.question}),
                run_id=run.run_id,
                source=SourceIdentity(
                    doc_id=uuid4(),
                    document_hash="a" * 64,
                    source_version=1,
                    parser_version="fixture",
                    locator_version="fixture",
                ).model_dump(mode="json"),
                parsed={},
                deadline=datetime.now(UTC) + timedelta(minutes=1),
            )
        )
    single = create_async_engine(
        engine.url,
        pool_size=1,
        max_overflow=0,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    try:

        async def unexpected_grant(*_args):
            pytest.fail("A replay must not look up a new report")

        async def source_ok(*_args, **_kwargs):
            pass

        service = AnnualQuestionRuns(
            async_sessionmaker(single, expire_on_commit=False),
            AShareProfile.model_construct(),
            unexpected_grant,
        )
        monkeypatch.setattr(service, "_source", source_ok)
        async with asyncio.timeout(5):
            replay = await service.submit("alice", body)
        assert replay.run_id == run.run_id and replay.control_version == 0
    finally:
        await single.dispose()


@pytest.mark.integration
@pytest.mark.skipif(
    not getenv("FINTRACE_ADR0079_M2_REPORT_PDF"), reason="requires the registered PDF"
)
async def test_real_question_run_is_owned_recoverable_and_published_once(
    factory,  # noqa: F811
    monkeypatch,
    tmp_path,
):
    pdf = Path(getenv("FINTRACE_ADR0079_M2_REPORT_PDF", ""))
    raw = await asyncio.to_thread(pdf.read_bytes)
    assert hashlib.sha256(raw).hexdigest() == _ORIGINAL_SHA256
    doc_id, _ = await _ingest_report(factory, raw)
    async with factory() as db:
        (source,) = await current_sources(db, {doc_id})
        (document,) = await load_selected(db, frozenset({source}))
    profile = AShareProfile(
        policy_version="adr0075-facts-isolated",
        reports=(
            AShareReport(
                doc_id=doc_id,
                sha256=source.document_hash,
                source_version=source.source_version,
                parser_version=source.parser_version,
                locator_version=source.locator_version,
                entity_id=document.entity_id,
                exchange_namespace="cn-sse",
                ticker="600582",
                fiscal_year=2025,
                official_report_ref="600582-2025 verified development original",
                nonfinancial_industry_ref="previous development admission",
            ),
        ),
        metric_codes=frozenset({"total_revenue", "total_assets"}),
    )
    grants = {"alice": AccessEntry(principal="alice", token_sha256="a" * 64, doc_ids=[doc_id])}

    async def authorize(db, principal, ids, lock):
        entry = grants.get(principal)
        if entry is None:
            return set()
        if lock:
            return await lock_allowed_documents(db, entry, ids)
        return await allowed_documents(factory, entry, db=db)

    service = AnnualQuestionRuns(factory, profile, authorize)
    app, visible = build_app(monkeypatch, factory=factory)
    visible["alice"].add(doc_id)
    app.state.annual_question_runs = service
    app.include_router(router, prefix="/api/v1")
    app.include_router(conversation_task_router, prefix="/api/v1")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        body = {"request_id": str(uuid4()), "question": _QUESTION}
        first, repeated = await asyncio.gather(
            client.post(_PATH, headers=ALICE, json=body),
            client.post(_PATH, headers=ALICE, json=body),
        )
        assert first.status_code == repeated.status_code == 202, (first.text, repeated.text)
        run_id = UUID(first.json()["data"]["run_id"])
        assert repeated.json()["data"]["run_id"] == str(run_id)
        path = f"{_PATH}/{run_id}"
        assert first.headers["Cache-Control"] == "no-store"
        assert (await client.get(path, headers=BOB)).status_code == 404
        conflict = await client.post(
            _PATH, headers=ALICE, json={**body, "question": "2025年总资产是多少"}
        )
        assert conflict.status_code == 409
        assert run_id not in await repository.list_claimable_run_ids(factory)
        assert run_id in await repository.list_claimable_run_ids(factory, question_runs_only=True)
        assert (
            await repository.claim_run(factory, run_id, worker_instance="old", lease_ttl_s=10)
            is None
        )

        interrupted = await repository.claim_run(
            factory,
            run_id,
            worker_instance="crash-before-fact",
            lease_ttl_s=30,
            question_runs_only=True,
        )
        assert interrupted is not None
        owner = {"worker_instance": "crash-before-fact", "fencing_token": interrupted[0]}
        step = await repository.get_next_step(factory, run_id, **owner)
        assert step is not None
        await repository.start_step(factory, run_id, step.step_id, **owner)
        async with factory.begin() as db:
            await db.execute(
                update(Run)
                .where(Run.run_id == run_id)
                .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
        assert await service.scan_once(worker="recovery") == 1
        assert not await service.run_once(run_id, worker="already-terminal")

        result = await client.get(path, headers=ALICE)
        assert result.status_code == 200
        data = result.json()["data"]
        assert data["status"] == "succeeded"
        assert data["answer"]["sufficiency"] == "sufficient"
        assert data["answer"]["evidence"]["answer_slots"][0]["value"] == "29242405598.11"
        assert any(
            locator.get("page_no") == 76
            for citation in data["answer"]["citations"]
            for locator in citation["locators"]
        )
        assert (await client.get(path, headers=ALICE)).json()["data"] == data
        assert (await client.post(_PATH, headers=ALICE, json=body)).json()["data"]["run_id"] == str(
            run_id
        )
        async with factory() as db:
            assert await db.scalar(select(func.count()).select_from(AnnualQuestionRequest)) == 1
            assert await db.scalar(select(func.count()).select_from(BudgetLedger)) == 0
            assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0
            events = (
                await db.scalars(
                    select(RunEvent.type)
                    .where(RunEvent.run_id == run_id)
                    .order_by(RunEvent.event_id)
                )
            ).all()
            assert events.count("step_recovered_pending") == events.count("step_succeeded") == 1
            assert "dispatch_intent" not in events

        await _exercise_control(client, service, grants, body, monkeypatch)
        await _exercise_conversation_link(client, service, doc_id, body, visible, grants)
        await _exercise_cancellation(client, service, doc_id, grants, body, monkeypatch)
        await _exercise_publication_crashes(client, service, doc_id, body, tmp_path)

        # Revoke immediately before the commit hook while the computed answer is in flight.
        pending = await client.post(_PATH, headers=ALICE, json={**body, "request_id": str(uuid4())})
        rejected_id = UUID(pending.json()["data"]["run_id"])
        original_publish = repository.mark_step_succeeded

        async def revoke_before_publish(*args, **kwargs):
            grants.clear()
            return await original_publish(*args, **kwargs)

        monkeypatch.setattr(repository, "mark_step_succeeded", revoke_before_publish)
        assert await service.run_once(rejected_id, worker="revoked")
        assert (await client.get(path, headers=ALICE)).status_code == 403
        assert (await client.get(f"{_PATH}/{rejected_id}", headers=ALICE)).status_code == 403
        async with factory() as db:
            rejected = await db.get(Run, rejected_id)
            saved = (await db.scalars(select(RunStep).where(RunStep.run_id == rejected_id))).one()
            assert rejected.status is RunStatus.FAILED
            assert saved.error == "source_unavailable" and saved.result is None
