"""全链达标门保留失败与降级分母；原件在请求内真实读取。"""

import asyncio
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_public_fullchain_perf as probe
from scripts.p3_gold_contract import content_sha256
from scripts.p3_retrieval_trace import RetrievalTrace, activate, observed

from app.embed.client import EmbeddingClient
from app.embed.constants import EMBEDDING_DIM
from app.rerank.client import RerankClient

PERFORMANCE = SimpleNamespace(
    lexical_p95_abs_max_ms=50,
    whole_retrieval_p95_abs_max_ms=13000,
    load_profile=SimpleNamespace(formal_requests_per_round_min=100),
)


def row(i=0, elapsed=100, *, health="healthy", status="executed", lexical=40):
    return {
        "gold_id": str(i),
        "elapsed_ms": elapsed,
        "status": status,
        "health": health,
        "durations_ms": {"fanout_wall": 80, **dict.fromkeys(probe.LEXICAL_STAGES, lexical)},
        "spans": [
            {"stage": s, "elapsed_ms": lexical, "error_type": None, "result_status": "ok"}
            for s in probe.LEXICAL_STAGES
        ],
    }


def test_cycle_includes_every_registered_query_and_is_deterministic():
    cases = list(range(60))
    schedule = probe.cycle_cases(cases, 120, 20261006)
    assert schedule == probe.cycle_cases(cases, 120, 20261006)
    assert schedule[:60] == schedule[60:]
    assert sorted(schedule[:60]) == cases
    assert cases == list(range(60))
    with pytest.raises(ValueError):
        probe.cycle_cases(cases, 99, 0)
    with pytest.raises(ValueError):
        probe.cycle_cases(list(range(121)), 120, 0)


def test_exact_thresholds_pass_but_over_threshold_fails_without_rounding():
    rows = [row(i, 13000, lexical=50) for i in range(100)]
    assert probe.judge_round(rows, PERFORMANCE)["passed"]
    for r in rows:
        r["spans"][0]["elapsed_ms"] = 50.00001
    assert not probe.judge_round(rows, PERFORMANCE)["passed"]


@pytest.mark.parametrize("fault", ["timeout", "degraded", "channel_failed", "missing_channel"])
def test_failure_cannot_pass_despite_low_p95(fault):
    rows = [row(i) for i in range(100)]
    if fault == "timeout":
        rows[-1].update(status="execution_error", elapsed_ms=300000)
    elif fault == "degraded":
        rows[-1]["health"] = "degraded"
    elif fault == "channel_failed":
        rows[-1]["spans"][0]["result_status"] = "failed"
    else:
        rows[-1]["spans"].pop(0)
        rows[-1]["durations_ms"].pop(probe.LEXICAL_STAGES[0])
    result = probe.judge_round(rows, PERFORMANCE)
    assert result["timing"]["requests"] == 100
    assert result["timing"]["p95_ms"] == 100
    assert not result["passed"]


def test_under_minimum_and_missing_entire_space_never_pass():
    assert not probe.judge_round([row() for _ in range(99)], PERFORMANCE)["passed"]
    rows = [row() for _ in range(100)]
    for r in rows:
        r["spans"].pop()
        r["durations_ms"].pop(probe.LEXICAL_STAGES[1])
    assert not probe.judge_round(rows, PERFORMANCE)["passed"]


def test_original_read_failure_cannot_be_hidden_by_successful_response_status():
    rows = [row(i) for i in range(100)]
    rows[-1]["spans"].append(
        {"stage": "original_source_io", "elapsed_ms": 1, "error_type": "OSError"}
    )
    result = probe.judge_round(rows, PERFORMANCE)
    assert result["whole_passed"]
    assert result["original_io_failed"] == 1 and not result["passed"]


async def test_disk_originals_are_read_each_call_and_scope_and_hash_are_verified(
    tmp_path, monkeypatch
):
    path = tmp_path / "original.pdf"
    body = b"registered original bytes"
    path.write_bytes(body)
    digest = content_sha256(body)
    source = SimpleNamespace(
        path=path, document=SimpleNamespace(source_sha256=digest, split="dev", exposure="seen")
    )
    monkeypatch.setattr(probe, "inventory", lambda: ([source], None))
    env = SimpleNamespace(adapter=SimpleNamespace(documents={digest: {"doc_id": str(UUID(int=1))}}))
    loader = probe.DiskOriginalSource(env)
    trace = RetrievalTrace()
    with activate(trace):
        assert await loader(UUID(int=1), digest) == body
        path.write_bytes(b"changed source")
        with pytest.raises(ValueError, match="source_bytes_drift"):
            await loader(UUID(int=1), digest)
        with pytest.raises(ValueError, match="scope_changed"):
            await loader(UUID(int=2), digest)
    assert [s["error_type"] for s in trace.events] == [None, "ValueError", "ValueError"]


async def test_trace_captures_returned_channel_failure_without_exception():
    async def channel():
        return SimpleNamespace(status="failed")

    trace = RetrievalTrace()
    with activate(trace):
        result = await observed(channel, "lexical_wall_narrative")()
    assert result.status == "failed"
    assert trace.events[0]["error_type"] is None
    assert trace.events[0]["result_status"] == "failed"


@pytest.mark.parametrize("failure", ["ReadTimeout", "HTTP 429", "HTTP 503"])
async def test_real_rerank_retries_keep_reason_without_changing_requests(failure, capsys):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            if failure == "ReadTimeout":
                raise httpx.ReadTimeout("fixture transport failure", request=request)
            return httpx.Response(int(failure.split()[1]))
        return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.7}]})

    client = RerankClient(
        base_url="https://example.com/v1",
        api_key="sk-fixtureRetryMetadata123",
        model="fixture-model",
        max_retries=1,
        backoff_base_s=0,
        transport=httpx.MockTransport(respond),
    )
    trace = RetrievalTrace()
    try:
        with (
            activate(trace),
            probe.observe_rerank_retries(),
            probe.observe_model_http(SimpleNamespace(embedding=None, rerank=client)),
        ):
            result = await client.rerank("fixture query", ["fixture document"], top_n=1)
    finally:
        await client.close()
    assert len(requests) == 2 and requests[0] == requests[1]
    assert requests[0]["documents"] == ["fixture document"]
    assert requests[0]["query"] == "fixture query" and requests[0]["top_n"] == 1
    assert len(result) == 1 and result[0].index == 0 and result[0].score == 0.7
    metadata = json.loads(capsys.readouterr().err.strip())
    assert metadata["reason"] == failure and metadata["event"] == "rerank_retry"
    assert metadata["attempt"] == metadata["max_retries"] == 1 and metadata["delay_s"] == 0
    assert set(metadata) == {"ts", "event", "reason", "attempt", "max_retries", "delay_s"}
    assert len(trace.events) == 2
    assert all(s["stage"] == "model_http_rerank" for s in trace.events)
    assert all(s["input_count"] == 1 and s["input_chars"] == 16 for s in trace.events)
    assert trace.events[-1]["status_code"] == 200


def test_retry_metadata_ignores_unknown_reason_and_untrusted_extra(capsys):
    logger = logging.getLogger("fintrace.rerank")
    with probe.observe_rerank_retries():
        logger.warning(
            "rerank_retry",
            extra={
                "reason": "fixture secret reason",
                "attempt": "fixture secret count",
                "max_retries": True,
                "delay_s": float("nan"),
                "query": "fixture private query",
                "headers": {"Authorization": "fixture private authorization"},
                "body_preview": "fixture private response",
            },
        )
    raw = capsys.readouterr().err.strip()
    metadata = json.loads(raw)
    assert metadata["reason"] == "unknown_retry_reason"
    assert set(metadata) == {"ts", "event", "reason"}
    assert "fixture" not in raw and "Authorization" not in raw


def test_retry_observer_restores_logger_on_exception(monkeypatch):
    logger = logging.getLogger("fintrace.rerank")
    monkeypatch.setattr(logger, "level", logging.ERROR)
    handlers = list(logger.handlers)
    with pytest.raises(RuntimeError, match="fixture failure"), probe.observe_rerank_retries():
        assert logger.level == logging.WARNING
        raise RuntimeError("fixture failure")
    assert logger.level == logging.ERROR and logger.handlers == handlers


def test_retry_observer_keeps_unrelated_warnings_visible(capsys):
    logger = logging.getLogger("fintrace.rerank")
    with probe.observe_rerank_retries():
        logger.warning("fixture unrelated warning")
    assert capsys.readouterr().err.strip() == "fixture unrelated warning"


@pytest.mark.parametrize("failure", ["ReadTimeout", "HTTP 429", "HTTP 503"])
async def test_embedding_retry_and_http_attempts_preserve_real_client_contract(failure, capsys):
    requests = []

    async def respond(request):
        requests.append(json.loads(request.content))
        callback = request.extensions["trace"]
        info = {"headers": {"Authorization": "fixture private authorization"}}
        await callback("http11.receive_response_headers.started", info)
        await asyncio.sleep(0)
        await callback("http11.receive_response_headers.complete", info)
        if len(requests) == 1:
            if failure == "ReadTimeout":
                raise httpx.ReadTimeout("fixture transport failure", request=request)
            return httpx.Response(int(failure.split()[1]))
        return httpx.Response(
            200, json={"data": [{"index": 0, "embedding": [0.25] * EMBEDDING_DIM}]}
        )

    client = EmbeddingClient(
        base_url="https://example.com/v1",
        api_key="sk-fixtureRetryMetadata123",
        model="fixture-model",
        max_retries=1,
        backoff_base_s=0,
        transport=httpx.MockTransport(respond),
    )
    trace = RetrievalTrace()
    deps = SimpleNamespace(embedding=client, rerank=None)
    try:
        with (
            activate(trace),
            probe.observe_client_retries("fintrace.embed"),
            probe.observe_model_http(deps),
        ):
            result = await client.embed_query("fixture query")
        assert "get" not in vars(client._http)
        assert "post" not in vars(await client._http.get())
    finally:
        await client.close()
    assert result == [0.25] * EMBEDDING_DIM
    assert len(requests) == 2 and requests[0] == requests[1]
    assert requests[0]["input"] == ["fixture query"]
    metadata = json.loads(capsys.readouterr().err.strip())
    assert metadata["event"] == "embedding_retry" and metadata["reason"] == failure
    assert metadata["attempt"] == metadata["max_retries"] == 1
    assert metadata["delay_s"] == 0
    assert [s["error_type"] for s in trace.events] == (
        ["ReadTimeout", None] if failure == "ReadTimeout" else [None, None]
    )
    assert [s["status_code"] for s in trace.events] == (
        [None, 200] if failure == "ReadTimeout" else [int(failure.split()[1]), 200]
    )
    assert all(s["stage"] == "model_http_embedding" for s in trace.events)
    assert all(s["input_count"] == 1 and s["input_chars"] == 13 for s in trace.events)
    assert all(s["http_phases_ms"]["http11.receive_response_headers"] > 0 for s in trace.events)
    assert "private" not in json.dumps(trace.events)


@pytest.mark.parametrize(
    "event,logger_name",
    [("rerank_retry", "fintrace.rerank"), ("embedding_retry", "fintrace.embed")],
)
def test_both_retry_loggers_hide_untrusted_values_and_restore_levels(
    event, logger_name, capsys, monkeypatch
):
    logger = logging.getLogger(logger_name)
    monkeypatch.setattr(logger, "level", logging.ERROR)
    handlers = list(logger.handlers)
    with pytest.raises(RuntimeError), probe.observe_client_retries(logger_name):
        logger.warning(
            event,
            extra={
                "reason": "fixture private reason",
                "delay_s": float("inf"),
                "model": "fixture private model",
            },
        )
        raise RuntimeError("fixture failure")
    assert logger.level == logging.ERROR and logger.handlers == handlers
    metadata = json.loads(capsys.readouterr().err.strip())
    assert metadata["event"] == event and metadata["reason"] == "unknown_retry_reason"
    assert set(metadata) == {"ts", "event", "reason"}


async def test_model_http_cancellation_restores_lazy_client_and_records_failure():
    async def respond(request):
        raise asyncio.CancelledError

    client = RerankClient(
        base_url="https://example.com/v1",
        api_key="sk-fixtureRetryMetadata123",
        model="fixture-model",
        transport=httpx.MockTransport(respond),
    )
    trace = RetrievalTrace()
    deps = SimpleNamespace(embedding=None, rerank=client)
    try:
        with pytest.raises(asyncio.CancelledError), activate(trace), probe.observe_model_http(deps):
            assert not client._http.created
            await client.rerank("fixture query", ["fixture document"], top_n=1)
        assert "get" not in vars(client._http)
        assert "post" not in vars(await client._http.get())
    finally:
        await client.close()
    assert len(trace.events) == 1
    assert trace.events[0]["stage"] == "model_http_rerank"
    assert trace.events[0]["error_type"] == "CancelledError"
    assert trace.events[0]["status_code"] is None


async def test_model_http_observer_records_real_httpcore_phases_and_preserves_existing_trace():
    received, prior_events = [], []

    async def respond(reader, writer):
        try:
            headers = await reader.readuntil(b"\r\n\r\n")
            length = next(
                int(line.split(b":", 1)[1])
                for line in headers.split(b"\r\n")
                if line.lower().startswith(b"content-length:")
            )
            received.append(json.loads(await reader.readexactly(length)))
            body = b'{"results":[{"index":0,"relevance_score":0.7}]}'
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(body)).encode()
                + b"\r\nConnection: close\r\n\r\n"
                + body
            )
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    async def prior_trace(name, info):
        prior_events.append(name)

    server = await asyncio.start_server(respond, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    client = RerankClient(
        base_url=f"http://127.0.0.1:{port}/v1",
        api_key="sk-fixtureRetryMetadata123",
        model="fixture-model",
    )
    trace = RetrievalTrace()
    try:
        async with server:
            http = await client._http.get()
            # 本机端口不依赖调用环境的代理配置，直接使用标准 HTTP 传输。
            await http.aclose()
            client._http._client = httpx.AsyncClient(trust_env=False)
            with (
                activate(trace),
                probe.observe_model_http(SimpleNamespace(embedding=None, rerank=client)),
            ):
                http = await client._http.get()
                response = await http.post(
                    f"{client.base_url}/rerank",
                    json={"query": "fixture query", "documents": ["fixture document"], "top_n": 1},
                    extensions={"trace": prior_trace},
                )
            assert response.json()["results"][0]["relevance_score"] == 0.7
    finally:
        await client.close()
        server.close()
        await server.wait_closed()
    assert received == [{"query": "fixture query", "documents": ["fixture document"], "top_n": 1}]
    assert "http11.receive_response_headers.complete" in prior_events
    assert trace.events[0]["status_code"] == 200
    assert set(trace.events[0]["http_phases_ms"]) == {
        "connection.connect_tcp",
        "http11.send_request_headers",
        "http11.send_request_body",
        "http11.receive_response_headers",
        "http11.receive_response_body",
    }
    assert all(value >= 0 for value in trace.events[0]["http_phases_ms"].values())


def test_model_diagnostics_separates_model_wait_from_combined_cost_without_adding_p95s():
    rows = [row(i, elapsed) for i, elapsed in enumerate((13000, 13001, 14000))]
    rows[1]["durations_ms"].update(embedding_wall=13000, rerank_wall=0)
    rows[2]["durations_ms"].update(embedding_wall=400, rerank_wall=13500)
    attempt = {
        "stage": "model_http_rerank",
        "elapsed_ms": 13490,
        "status_code": 200,
        "error_type": None,
        "http_phases_ms": {"http11.receive_response_headers": 13400},
    }
    rows[2]["spans"].append(attempt)
    report = probe.model_http_diagnostics(rows, 13000)
    assert report["over_budget_requests"] == 2
    assert report["model_stage_alone_over_budget_requests"] == 1
    assert report["http_attempts"] == 1 and report["http_phase_observation_available"]
    assert report["non_200_attempts"] == report["transport_error_attempts"] == 0
    assert report["over_budget"][1]["http_attempts"] == [attempt]
    assert report["response_header_wait_is_not_pure_model_compute"]
    assert report["nested_and_parallel_spans_are_not_additive"]
    legacy = probe.model_http_diagnostics(rows[:2], 13000)
    assert not legacy["http_phase_observation_available"] and legacy["http_attempts"] == 0
