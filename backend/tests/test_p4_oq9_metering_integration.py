"""逐次 HTTP 发送与真实 PostgreSQL 四表事务；复用随机 schema 工厂。"""

import asyncio
import hashlib

import httpx
import pytest
from sqlalchemy import text

from app.db.models.runs import RunStatus, StepStatus
from app.embed.client import EmbeddingClient
from app.runs import repository
from app.runs.metering import (
    ConfirmedNotSent,
    MeteredContext,
    MeteringDeniedError,
    MeteringUnknownError,
)
from tests.test_p4_oq9_usage import profile
from tests.test_p4_zero_budget_integration import factory as factory

pytestmark = pytest.mark.integration


async def ready(factory, *, tokens=100, tools=10):
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id="retrieve",
                operation="fixture.retrieve@1",
                canonical_args={"query": "q"},
            )
        ],
        budget_limits={"tokens": str(tokens), "tool_calls": str(tools), "replans": "0"},
        execution_config={"action_registry_version": "oq9-metering-fixture"},
    )
    claim = await repository.claim_run(factory, run.run_id, worker_instance="owner", lease_ttl_s=60)
    assert claim is not None
    step = (await repository.list_steps(factory, run.run_id))[0]
    await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance="owner", fencing_token=claim[0]
    )
    return run, step, claim[0]


def context(factory, run, step, token, *, lost=None):
    return MeteredContext(
        factory,
        run_id=run.run_id,
        step_id=step.step_id,
        worker_instance="owner",
        fencing_token=token,
        action_fingerprint=hashlib.sha256(str(run.run_id).encode()).hexdigest(),
        lease_uncertain=lost or asyncio.Event(),
    )


def client_for(ctx, handler, *, config=None, retries=0):
    config = config or profile(max_attempts=retries + 1)
    return EmbeddingClient(
        base_url=config.base_url,
        api_key="fixture",
        model=config.model,
        dim=2,
        batch_size=1,
        max_retries=retries,
        backoff_base_s=0,
        request_sender=ctx.sender(config),
        transport=httpx.MockTransport(handler),
    )


def response(tokens=2, *, status=200, missing=False, **extra):
    payload = {"data": [{"index": 0, "embedding": [1.0, 0.0]}], **extra}
    if not missing:
        payload["usage"] = {"prompt_tokens": tokens}
    return httpx.Response(status, json=payload)


async def ledger(factory, run):
    async with factory() as session:
        return (
            await session.execute(
                text(
                    "SELECT ref,dimension,op,amount FROM budget_ledger "
                    "WHERE run_id=:r ORDER BY entry_id"
                ),
                {"r": run.run_id},
            )
        ).all()


async def test_successful_zero_usage_and_replay_preserve_one_physical_send(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(0)

    for _ in range(2):
        ctx = context(factory, run, step, token)
        client = client_for(ctx, handle)
        try:
            assert await client.embed_query("q") == [1.0, 0.0]
        finally:
            await client.close()
    assert calls == 1
    final = await repository.get_run(factory, run.run_id)
    assert final.budget_snapshot["tokens"]["spent"] == "0"
    assert final.budget_snapshot["tokens"]["reserved"] == "0"
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"
    assert len(await ledger(factory, run)) == 5
    await repository.mark_step_succeeded(
        factory,
        run.run_id,
        step.step_id,
        worker_instance="owner",
        fencing_token=token,
        result={"ok": True},
    )
    assert (await repository.get_run(factory, run.run_id)).status is RunStatus.SUCCEEDED


async def test_identical_batches_are_distinct_but_each_replays_once(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(1)

    for _ in range(2):
        client = client_for(context(factory, run, step, token), handle)
        try:
            assert len(await client.embed_texts(["same", "same"])) == 2
        finally:
            await client.close()
    assert calls == 2
    assert (await repository.get_run(factory, run.run_id)).budget_snapshot["tool_calls"][
        "spent"
    ] == "2"


async def test_each_confirmed_response_retry_is_separately_settled(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(0, status=429) if calls == 1 else response(3)

    client = client_for(context(factory, run, step, token), handle, retries=1)
    try:
        assert await client.embed_query("q") == [1.0, 0.0]
    finally:
        await client.close()
    final = await repository.get_run(factory, run.run_id)
    assert calls == 2
    assert final.budget_snapshot["tokens"]["spent"] == "3"
    assert final.budget_snapshot["tool_calls"]["spent"] == "2"
    assert len({row.ref for row in await ledger(factory, run)}) == 2


@pytest.mark.parametrize("zero_bound", [False, True])
async def test_missing_usage_blocks_retry_and_success_even_after_p3_fallback(factory, zero_bound):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(missing=True, status=503)

    ctx = context(factory, run, step, token)
    client = client_for(
        ctx,
        handle,
        config=profile(tokens_per_input=0 if zero_bound else 10, max_attempts=4),
        retries=3,
    )
    try:
        with pytest.raises(MeteringUnknownError):
            await client.embed_query("q")
    finally:
        await client.close()
    assert calls == 1
    current = (await repository.list_steps(factory, run.run_id))[0]
    assert current.status is StepStatus.UNKNOWN
    assert len(repository.pending_model_calls(current)) == 1
    with pytest.raises(repository.InvalidTransitionError, match="未确认模型发送"):
        await repository.mark_step_succeeded(
            factory,
            run.run_id,
            step.step_id,
            worker_instance="owner",
            fencing_token=token,
            result={"fallback": "legal bundle"},
        )


async def test_confirmed_not_sent_releases_attempt_before_retry(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ConfirmedNotSent("测试发送层证明未发出")
        return response(2)

    client = client_for(context(factory, run, step, token), handle, retries=1)
    try:
        await client.embed_query("q")
    finally:
        await client.close()
    final = await repository.get_run(factory, run.run_id)
    assert calls == 2
    assert final.budget_snapshot["tokens"]["spent"] == "2"
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"
    assert final.budget_snapshot["tool_calls"]["released"] == "1"


async def test_ordinary_transport_exception_does_not_prove_not_sent(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("无法证明具体发送阶段")

    client = client_for(context(factory, run, step, token), handle, retries=3)
    try:
        with pytest.raises(MeteringUnknownError):
            await client.embed_query("q")
    finally:
        await client.close()
    final = await repository.get_run(factory, run.run_id)
    assert calls == 1
    assert final.budget_snapshot["tool_calls"]["reserved"] == "1"
    assert final.budget_snapshot["tokens"]["reserved"] == "10"


async def test_over_bound_preserves_observed_usage_without_truncation(factory):
    run, step, token = await ready(factory)
    client = client_for(context(factory, run, step, token), lambda request: response(11))
    try:
        with pytest.raises(MeteringUnknownError):
            await client.embed_query("q")
    finally:
        await client.close()
    current = (await repository.list_steps(factory, run.run_id))[0]
    attempt = repository.pending_model_calls(current)[0]
    assert attempt["observation"]["usage"]["prompt_tokens"] == 11
    assert all(row.op != "settle" for row in await ledger(factory, run))


async def test_cancellation_persists_unknown_before_context_drain(factory):
    run, step, token = await ready(factory)
    started = asyncio.Event()

    async def handle(request):
        started.set()
        await asyncio.Event().wait()

    ctx = context(factory, run, step, token)
    client = client_for(ctx, handle)
    task = asyncio.create_task(client.embed_query("q"))
    try:
        await asyncio.wait_for(started.wait(), 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await ctx.drain()
    finally:
        await client.close()
    assert (await repository.list_steps(factory, run.run_id))[0].status is StepStatus.UNKNOWN
    assert (await repository.get_run(factory, run.run_id)).budget_snapshot["tokens"][
        "reserved"
    ] == "10"


async def test_exhausted_tool_budget_prevents_second_send(factory):
    run, step, token = await ready(factory, tools=1)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(1)

    client = client_for(context(factory, run, step, token), handle)
    try:
        await client.embed_query("first")
        with pytest.raises(MeteringDeniedError):
            await client.embed_query("second")
    finally:
        await client.close()
    assert calls == 1


async def test_v2_probe_rejects_oversize_text_before_intent_or_http(factory):
    run, step, token = await ready(factory)
    calls = 0

    def handle(request):
        nonlocal calls
        calls += 1
        return response(1)

    config = profile(
        schema_version="provider-capabilities-v2",
        max_inputs=1,
        max_input_bytes=256,
        fixed_parameters_json='{"encoding_format":"float"}',
    )
    client = client_for(context(factory, run, step, token), handle, config=config)
    try:
        with pytest.raises(MeteringDeniedError, match="超过已冻结限制"):
            await client.embed_query("四" * 86)
    finally:
        await client.close()
    assert calls == 0
    assert await ledger(factory, run) == []
    current = (await repository.list_steps(factory, run.run_id))[0]
    assert not repository.pending_model_calls(current)


async def test_changed_input_for_stable_slot_is_rejected(factory):
    run, step, token = await ready(factory)
    client = client_for(context(factory, run, step, token), lambda request: response(1))
    try:
        await client.embed_query("first")
    finally:
        await client.close()
    client = client_for(context(factory, run, step, token), lambda request: pytest.fail("不得重发"))
    try:
        with pytest.raises(MeteringDeniedError, match="请求或能力已变化"):
            await client.embed_query("changed")
    finally:
        await client.close()


async def test_settlement_flush_failure_rolls_back_receipt_and_ledger(factory, monkeypatch):
    run, step, token = await ready(factory)

    def interrupt(point, **kwargs):
        if point == "OQ9_call_settle_flushed_before_commit":
            raise RuntimeError("事务中断回归")

    monkeypatch.setattr(repository, "crash", interrupt)
    client = client_for(context(factory, run, step, token), lambda request: response(2))
    try:
        with pytest.raises(MeteringUnknownError):
            await client.embed_query("q")
    finally:
        await client.close()
    assert all(row.op == "reserve" for row in await ledger(factory, run))
    current = (await repository.list_steps(factory, run.run_id))[0]
    assert repository.pending_model_calls(current)[0]["state"] == "unknown"


async def test_old_fencing_token_is_rejected_before_http_send(factory):
    run, step, token = await ready(factory)
    async with factory() as session:
        await session.execute(
            text(
                "UPDATE runs SET lease_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE run_id=:r"
            ),
            {"r": run.run_id},
        )
        await session.commit()
    assert await repository.claim_run(factory, run.run_id, worker_instance="next", lease_ttl_s=60)
    client = client_for(
        context(factory, run, step, token), lambda request: pytest.fail("旧 owner 不得发送")
    )
    try:
        with pytest.raises(repository.LeaseLostError):
            await client.embed_query("q")
    finally:
        await client.close()
    assert await ledger(factory, run) == []


async def test_invalid_jsonb_response_is_still_persistently_unknown(factory):
    run, step, token = await ready(factory)
    client = client_for(context(factory, run, step, token), lambda request: response(1, bad="\x00"))
    try:
        with pytest.raises(MeteringUnknownError):
            await client.embed_query("q")
    finally:
        await client.close()
    assert (await repository.list_steps(factory, run.run_id))[0].status is StepStatus.UNKNOWN
