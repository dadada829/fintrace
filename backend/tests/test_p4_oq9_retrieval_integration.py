"""检索动作、真实只读权限、复合调用恢复与 P3 语义透传的零付费回归。"""

import asyncio
import contextlib
import hashlib
import json
import uuid
from dataclasses import replace

import httpx
import pytest
import pytest_asyncio
from psycopg import sql
from scripts.p4_oq9_fixture import oq9_fixture
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.models.runs import RunStatus, StepStatus
from app.errors import ValidationError
from app.rag.evaluation import EvidenceBundle, RetrievalHealth, Sufficiency
from app.rag.models import Intent, ProbeReason, RouteChannel
from app.runs import repository
from app.runs.actions import ActionRegistry, NoopAction, registry_version
from app.runs.canonical import canonical_json
from app.runs.isolation import EnvironmentMismatchError, verify_environment
from app.runs.retrieval import RetrievalAction, RetrievalManifest
from app.runs.worker import RunWorker
from tests.test_p4_oq9_usage import profile

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def corpus():
    async with oq9_fixture() as fixture:
        yield fixture


def bundle(*, sufficiency=Sufficiency.INSUFFICIENT, health=RetrievalHealth.NORMAL):
    return EvidenceBundle(
        schema_version="evidence-bundle-v1",
        bundle_id=uuid.UUID(int=99),
        query="q",
        intent=Intent.TEXT_EVIDENCE,
        route=RouteChannel.TEXT_RETRIEVAL,
        probe_reason=ProbeReason.METRIC_UNKNOWN,
        constraints={},
        requirements=(),
        items=(),
        answer_slots=(),
        sufficiency=sufficiency,
        retrieval_health=health,
        reason_codes=("fixture_reason",),
        gaps=("fixture_gap",),
        warnings=("score_uncalibrated",),
        channel_diagnostics=(),
        ranking=None,
    )


def manifest(corpus):
    return RetrievalManifest(
        parser_version="fixture-parser-v1",
        allowed_doc_ids=[str(corpus.doc_id)],
        embedding=profile(),
        rerank=profile(kind="rerank", usage_schema="rerank-meta-v1"),
        reader=corpus.binding,
    )


def args(corpus):
    return {
        "query": "q",
        "allowed_doc_ids": [str(corpus.doc_id)],
        "manifest": {"parser_version": "fixture-parser-v1"},
    }


async def create(corpus, action, *, raw=None, tools=10):
    registry = ActionRegistry([NoopAction(), action])
    run = await repository.create_run(
        corpus.writer,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id="retrieve",
                operation=action.operation,
                canonical_args=raw or args(corpus),
            )
        ],
        budget_limits={"tokens": "1000", "tool_calls": str(tools), "replans": "0"},
        execution_config={
            "action_registry_version": registry_version(registry),
            **action.frozen_config(),
        },
    )
    worker = RunWorker(corpus.writer, registry=registry)
    claim = await repository.claim_run(
        corpus.writer, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claim is not None
    return run, worker, claim[0]


def action_for(corpus, retrieve, handler=None):
    return RetrievalAction(
        manifest(corpus),
        corpus.reader,
        embedding_api_key="fixture",
        rerank_api_key="fixture",
        retrieval_function=retrieve,
        transports={kind: httpx.MockTransport(handler) for kind in ("embedding", "rerank")}
        if handler
        else {},
    )


async def test_read_role_cannot_write_even_after_requesting_read_write_transaction(corpus):
    before = await verify_environment(corpus.reader, corpus.binding)
    async with corpus.reader() as session:
        await session.execute(text("SET TRANSACTION READ WRITE"))
        with pytest.raises(DBAPIError):
            await session.execute(text("UPDATE documents SET filename='forbidden'"))
    after = await verify_environment(corpus.reader, corpus.binding)
    assert before == after
    assert "documents" in before["tables"] and "alembic_version" in before["tables"]


async def test_environment_identity_and_protected_database_fail_closed(corpus):
    changes = {
        "host": "different-host",
        "port": 6543,
        "database": "different_database",
        "role": "different_role",
        "search_path": ["public"],
        "migration_revisions": ["different_revision"],
        "forbidden_databases": [corpus.binding.database],
    }
    for field, value in changes.items():
        with pytest.raises(EnvironmentMismatchError):
            await verify_environment(
                corpus.reader, corpus.binding.model_copy(update={field: value})
            )


async def test_runs_api_validates_and_freezes_retrieval_before_creation(corpus, tmp_path):
    from tests.test_p4_runs_api_integration import _app

    async def retrieve(deps, **kwargs):
        return bundle()

    action = action_for(corpus, retrieve)
    app = _app(corpus.writer, tmp_path, inline_worker=False)
    async with app.router.lifespan_context(app):
        app.state.runs.registry = ActionRegistry([NoopAction(), action])
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            payload = {
                "kind": "linear_audit",
                "plan": [
                    {
                        "logical_step_id": "retrieve",
                        "operation": action.operation,
                        "canonical_args": args(corpus),
                    }
                ],
                "budget_limits": {"tokens": "1000", "tool_calls": "10", "replans": "0"},
            }
            payload["plan"][0]["canonical_args"]["query"] = 5
            rejected = await client.post("/api/v1/runs", json=payload)
            assert rejected.status_code == 422
            async with corpus.writer() as session:
                assert await session.scalar(text("SELECT count(*) FROM runs")) == 0
            payload["plan"][0]["canonical_args"] = args(corpus)
            accepted = await client.post("/api/v1/runs", json=payload)
            assert accepted.status_code == 202, accepted.text
            run_id = uuid.UUID(accepted.json()["data"]["run_id"])
            run = await repository.get_run(corpus.writer, run_id)
            assert run.execution_config["retrieval_manifest_sha256"] == action.manifest.fingerprint


async def test_actual_p3_pipeline_consumes_scoped_readonly_corpus(corpus):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(
            200, json={"data": [{"embedding": [1.0] + [0.0] * 1023}], "usage": {"prompt_tokens": 2}}
        )

    action = RetrievalAction(
        manifest(corpus),
        corpus.reader,
        embedding_api_key="fixture",
        rerank_api_key="fixture",
        transports={"embedding": httpx.MockTransport(handler)},
    )
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    step = (await repository.list_steps(corpus.writer, run.run_id))[0]
    assert step.status is StepStatus.SUCCEEDED, step.error
    assert step.result["schema_version"] == "evidence-bundle-v1"
    assert step.result["sufficiency"] == "insufficient"
    assert calls == ["/v1/embeddings"]
    assert not repository.pending_model_calls(step)


async def test_reader_detects_content_and_schema_drift(corpus):
    corpus.admin_sql(
        sql.SQL("UPDATE {}.documents SET filename='drift'").format(
            sql.Identifier(corpus.read_schema)
        )
    )
    with pytest.raises(EnvironmentMismatchError, match="tables"):
        await verify_environment(corpus.reader, corpus.binding)
    corpus.admin_sql(
        sql.SQL("ALTER TABLE {}.documents ADD COLUMN oq9_drift integer").format(
            sql.Identifier(corpus.read_schema)
        )
    )
    with pytest.raises(EnvironmentMismatchError, match="schema_sha256"):
        await verify_environment(corpus.reader, corpus.binding)


@pytest.mark.parametrize("state", list(Sufficiency))
async def test_legal_sufficiency_states_are_passed_through_without_external_calls(corpus, state):
    calls = 0

    async def retrieve(deps, **kwargs):
        nonlocal calls
        calls += 1
        return bundle(sufficiency=state)

    action = action_for(corpus, retrieve)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    final = await repository.get_run(corpus.writer, run.run_id)
    step = (await repository.list_steps(corpus.writer, run.run_id))[0]
    assert final.status is RunStatus.SUCCEEDED
    assert calls == 1
    assert step.result["sufficiency"] == state.value
    assert step.result["warnings"] == ["score_uncalibrated"]
    assert step.result["reason_codes"] == ["fixture_reason"]
    assert step.result["gaps"] == ["fixture_gap"]
    assert final.budget_snapshot["tool_calls"]["spent"] == "0"


async def test_missing_usage_cannot_be_hidden_by_a_legal_degraded_bundle(corpus):
    sends = 0

    def respond(request):
        nonlocal sends
        sends += 1
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.0] * 1024}]})

    async def retrieve(deps, **kwargs):
        with contextlib.suppress(RuntimeError):
            await deps.embedding.embed_query("q")
        # 模拟现有 P3 捕获模型故障并返回合法降级结果。
        return bundle(health=RetrievalHealth.DEGRADED)

    action = action_for(corpus, retrieve, respond)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    assert sends == 1
    assert (await repository.get_run(corpus.writer, run.run_id)).status is RunStatus.RUNNING
    assert (await repository.list_steps(corpus.writer, run.run_id))[0].status is StepStatus.UNKNOWN
    await worker.execute_run(run.run_id, token)
    assert sends == 1  # 无可查询回执时，恢复不能盲重发。


async def test_composite_resume_reuses_embedding_and_only_sends_unfinished_rerank(corpus):
    sends = []
    first = True

    def respond(request):
        sends.append(request.url.path)
        if request.url.path.endswith("embeddings"):
            return httpx.Response(
                200,
                json={
                    "data": [{"index": 0, "embedding": [1.0] + [0.0] * 1023}],
                    "usage": {"prompt_tokens": 2},
                },
            )
        return httpx.Response(
            200,
            json={
                "results": [{"index": 0, "relevance_score": 0.7}],
                "meta": {"tokens": {"input_tokens": 4, "output_tokens": 1}},
            },
        )

    async def retrieve(deps, **kwargs):
        nonlocal first
        await deps.embedding.embed_query("q")
        if first:
            first = False
            raise asyncio.CancelledError  # 硬终止另由独立进程矩阵验证。
        await deps.rerank.rerank("q", ["doc"])
        return bundle()

    action = action_for(corpus, retrieve, respond)
    run, worker, token = await create(corpus, action)
    with pytest.raises(asyncio.CancelledError):
        await worker.execute_run(run.run_id, token)
    await worker.execute_run(run.run_id, token)
    final = await repository.get_run(corpus.writer, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert sends == ["/v1/embeddings", "/v1/rerank"]
    assert final.budget_snapshot["tokens"]["spent"] == "7"
    assert final.budget_snapshot["tool_calls"]["spent"] == "2"


async def test_unknown_bundle_schema_is_rejected(corpus):
    async def retrieve(deps, **kwargs):
        return replace(bundle(), schema_version="evidence-bundle-v999")

    action = action_for(corpus, retrieve)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    assert (await repository.get_run(corpus.writer, run.run_id)).status is RunStatus.FAILED


async def test_scope_parser_and_eval_fields_are_rejected_before_creation(corpus):
    action = action_for(corpus, lambda **kwargs: None)
    for raw in (
        {**args(corpus), "allowed_doc_ids": [str(uuid.uuid4())]},
        {**args(corpus), "manifest": {"parser_version": "other"}},
        {
            **args(corpus),
            "manifest": {
                "parser_version": "fixture-parser-v1",
                "evaluation_schema_id": "forbidden",
            },
        },
        {**args(corpus), "database_url": "not-accepted"},
    ):
        with pytest.raises(ValidationError):
            action.validate_args(raw)


def queryable_action(
    corpus, *, found=True, wrong_hash=False, query_missing_usage=False, malformed=False
):
    sends = []
    receipts = {}
    dropped = False

    def handle(request):
        nonlocal dropped
        sends.append(request.url.path)
        body = json.loads(request.content)
        if request.url.path.endswith("receipts"):
            saved = receipts.get(body["input"][0]) if found else None
            if malformed:
                saved = {
                    "call_id": body["input"][0],
                    "request_hash": body["request_hash"],
                    "response": {"status_code": 200, "payload": []},
                }
            if saved and wrong_hash:
                saved = {**saved, "request_hash": "f" * 64}
            payload = {"receipt": saved}
            if not query_missing_usage:
                payload["usage"] = {"prompt_tokens": 0}
            return httpx.Response(200, json=payload)
        if request.url.path.endswith("embeddings"):
            payload = {
                "data": [{"index": 0, "embedding": [1.0] + [0.0] * 1023}],
                "usage": {"prompt_tokens": 2},
            }
        else:
            payload = {
                "results": [{"index": 0, "relevance_score": 0.7}],
                "meta": {"tokens": {"input_tokens": 4, "output_tokens": 1}},
            }
        call_id = request.headers["X-Trace-Id"]
        receipts[call_id] = {
            "call_id": call_id,
            "request_hash": hashlib.sha256(canonical_json(body).encode()).hexdigest(),
            "response": {"status_code": 200, "payload": payload},
        }
        if not dropped:
            dropped = True
            raise httpx.ReadError("测试供应商已落回执但响应丢失")
        return httpx.Response(200, json=payload)

    async def retrieve(deps, **kwargs):
        await deps.embedding.embed_query("q")
        await deps.rerank.rerank("q", ["doc"])
        return bundle()

    caps = manifest(corpus).model_copy(
        update={
            "embedding": profile(request_id_header="X-Trace-Id"),
            "rerank": profile(
                kind="rerank", usage_schema="rerank-meta-v1", request_id_header="X-Trace-Id"
            ),
            "receipt_lookups": {"embedding": profile(kind="lookup", tokens_per_input=0)},
        }
    )
    action = RetrievalAction(
        caps,
        corpus.reader,
        embedding_api_key="fixture",
        rerank_api_key="fixture",
        retrieval_function=retrieve,
        transports={
            kind: httpx.MockTransport(handle) for kind in ("embedding", "rerank", "lookup")
        },
    )
    return action, sends


async def test_remote_receipt_lookup_is_budgeted_and_does_not_resend_original(corpus):
    action, sends = queryable_action(corpus)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    assert (await repository.list_steps(corpus.writer, run.run_id))[0].status is StepStatus.UNKNOWN
    await worker.execute_run(run.run_id, token)
    final = await repository.get_run(corpus.writer, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert sends == ["/v1/embeddings", "/v1/receipts", "/v1/rerank"]
    assert final.budget_snapshot["tokens"]["spent"] == "7"
    assert final.budget_snapshot["tool_calls"]["spent"] == "3"


@pytest.mark.parametrize(
    "kwargs",
    [{"found": False}, {"wrong_hash": True}, {"query_missing_usage": True}, {"malformed": True}],
)
async def test_unconfirmed_lookup_stays_unknown_and_never_polls_without_bound(corpus, kwargs):
    action, sends = queryable_action(corpus, **kwargs)
    run, worker, token = await create(corpus, action)
    for _ in range(3):
        await worker.execute_run(run.run_id, token)
    assert (await repository.list_steps(corpus.writer, run.run_id))[0].status is StepStatus.UNKNOWN
    assert sends == ["/v1/embeddings", "/v1/receipts"]


async def test_no_remaining_tool_budget_also_blocks_remote_lookup(corpus):
    action, sends = queryable_action(corpus)
    run, worker, token = await create(corpus, action, tools=1)
    await worker.execute_run(run.run_id, token)
    await worker.execute_run(run.run_id, token)
    assert sends == ["/v1/embeddings"]
    assert (await repository.list_steps(corpus.writer, run.run_id))[0].status is StepStatus.UNKNOWN


async def test_recovery_registry_drift_blocks_receipt_lookup(corpus, monkeypatch):
    action, sends = queryable_action(corpus)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    monkeypatch.setattr("app.runs.worker.registry_version", lambda registry: "changed-version")
    await worker.execute_run(run.run_id, token)
    assert sends == ["/v1/embeddings"]
    step = (await repository.list_steps(corpus.writer, run.run_id))[0]
    assert step.status is StepStatus.UNKNOWN
    assert "冻结版本不一致" in step.error


async def test_lookup_commit_is_replayed_after_parent_interruption(corpus, monkeypatch):
    from app.db.models.runs import BudgetDimension

    action, sends = queryable_action(corpus)
    run, worker, token = await create(corpus, action)
    await worker.execute_run(run.run_id, token)
    original = repository.finish_model_call
    interrupt = True

    async def stop_once(*args, **kwargs):
        nonlocal interrupt
        if interrupt and kwargs["usage"][BudgetDimension.TOKENS] == 2:
            interrupt = False
            raise asyncio.CancelledError
        return await original(*args, **kwargs)

    monkeypatch.setattr(repository, "finish_model_call", stop_once)
    with pytest.raises(asyncio.CancelledError):
        await worker.execute_run(run.run_id, token)
    await worker.execute_run(run.run_id, token)
    assert sends == ["/v1/embeddings", "/v1/receipts", "/v1/rerank"]
    assert (await repository.get_run(corpus.writer, run.run_id)).status is RunStatus.SUCCEEDED


async def test_cancel_between_confirmed_calls_preserves_spend_without_new_send(corpus):
    sends = 0
    interrupted = False

    def handle(request):
        nonlocal sends
        sends += 1
        return httpx.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": [1.0] + [0.0] * 1023}],
                "usage": {"prompt_tokens": 2},
            },
        )

    async def retrieve(deps, **kwargs):
        nonlocal interrupted
        await deps.embedding.embed_query("q")
        if not interrupted:
            interrupted = True
            raise asyncio.CancelledError
        await deps.rerank.rerank("q", ["doc"])
        return bundle()

    action = action_for(corpus, retrieve, handle)
    run, worker, token = await create(corpus, action)
    with pytest.raises(asyncio.CancelledError):
        await worker.execute_run(run.run_id, token)
    await repository.request_cancel(corpus.writer, run.run_id)
    await worker.execute_run(run.run_id, token)
    final = await repository.get_run(corpus.writer, run.run_id)
    assert final.status is RunStatus.CANCELED
    assert final.budget_snapshot["tokens"]["spent"] == "2"
    assert final.budget_snapshot["tool_calls"]["reserved"] == "0"
    assert sends == 1
