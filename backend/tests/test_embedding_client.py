"""向量化客户端测试（**不发真实网络请求**）。

用 httpx 的 MockTransport 注入桩响应，所以这组测试在 CI 与本地行为一致，
也不会因为"对面限流"而偶发失败。

重点覆盖三类"看起来对但会静默出问题"的行为：

1. **顺序**：向量与文本错位的后果是"检索返回了结果、只是不是那一条"；
2. **契约**：维度/条数不符必须立刻失败（EmbeddingError 不重试），
   因为"维度对了但模型换了"污染检索质量且不会报任何错；
3. **失败分类**：能重试（超时/5xx/429）与不能重试（4xx）走不同的错误码 ——
   分类错了会让上层要么无意义重试、要么该重试却不重试。
"""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from app.config.models import EmbeddingSection
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.embed.client import EMBEDDING_DIM, EmbeddingClient, init_embedding
from app.errors import EmbeddingError, EmbeddingUnavailableError, RateLimitedError
from tests.conftest import count_async_client_constructions

MODEL = "BAAI/bge-m3"
KEY = "sk-fixtureA1b2C3d4E5f6"  # 带 fixture 标记：仓库防线据此识别为测试夹具
BASE_URL = "https://api.example.com/v1"


def _vector(seed: float = 0.0) -> list[float]:
    return [seed + index / 1000.0 for index in range(EMBEDDING_DIM)]


def _ok_payload(count: int, *, reverse: bool = False) -> dict[str, object]:
    items = [{"index": index, "embedding": _vector(float(index))} for index in range(count)]
    if reverse:
        # 故意倒序：服务端不保证数组有序，客户端必须按 index 重排
        items.reverse()
    return {
        "object": "list",
        "model": MODEL,
        "data": items,
        "usage": {"prompt_tokens": 7 * count},
    }


Handler = Callable[[httpx.Request], httpx.Response]


class _Recorder:
    """记录每次请求，便于断言"发了几次、发了什么"。"""

    def __init__(self, handler: Handler) -> None:
        self.requests: list[httpx.Request] = []
        self._handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._handler(request)


def _client(handler: Handler, *, batch_size: int = 32, max_retries: int = 2):
    recorder = _Recorder(handler)
    client = EmbeddingClient(
        base_url=BASE_URL,
        api_key=KEY,
        model=MODEL,
        batch_size=batch_size,
        max_retries=max_retries,
        backoff_base_s=0.0,  # 测试不等退避时间
        transport=httpx.MockTransport(recorder),
    )
    return client, recorder


def _json_ok(count: int | None = None, *, reverse: bool = False) -> Handler:
    """桩响应：默认按请求里的 input 条数返回同样多的向量（像真服务那样）。

    固定条数会让"分批"用例失败 —— 最后一批可能不足一整批（例如 5 条按 2 条分批 →
    最后一批只有 1 条），而真实服务端也是按 input 长度返回的。
    """

    def _handler(request: httpx.Request) -> httpx.Response:
        expected = count
        if expected is None:
            expected = len(json.loads(request.content.decode())["input"])
        return httpx.Response(200, json=_ok_payload(expected, reverse=reverse))

    return _handler


class TestInputValidation:
    async def test_empty_input_does_not_call_the_api(self):
        """空输入不发请求：省额度，且部分服务端对空数组直接 400。"""

        def _handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
            raise AssertionError("空输入不应该发请求")

        client, recorder = _client(_handler)
        result = await client.embed_texts([])

        assert result.vectors == []
        assert result.batches == 0
        assert recorder.requests == []

    async def test_blank_text_is_rejected(self):
        client, recorder = _client(_json_ok(1))
        with pytest.raises(ValueError, match="空文本"):
            await client.embed_texts(["   "])
        assert recorder.requests == []

    async def test_plain_string_is_rejected(self):
        """`embed_texts("abc")` 会被服务端理解成"一个字符一个向量"的歧义写法。"""
        client, _ = _client(_json_ok(1))
        with pytest.raises(ValueError, match="文本列表"):
            await client.embed_texts("abc")

    async def test_non_string_item_is_rejected(self):
        client, _ = _client(_json_ok(1))
        with pytest.raises(ValueError, match="不是字符串"):
            await client.embed_texts(["ok", 42])


class TestBatchingAndOrder:
    async def test_single_request_has_auth_and_model(self):
        client, recorder = _client(_json_ok(2))
        await client.embed_texts(["甲公司应收账款", "乙公司净利润"])

        assert len(recorder.requests) == 1
        request = recorder.requests[0]
        assert str(request.url) == f"{BASE_URL}/embeddings"
        assert request.headers["Authorization"] == f"Bearer {KEY}"
        body = request.content.decode()
        assert MODEL in body and "input" in body

    async def test_splits_into_batches_and_keeps_order(self):
        """5 条 / 每批 2 → 3 次请求；且返回顺序与入参一致（按 index 重排）。"""
        client, recorder = _client(_json_ok(reverse=True), batch_size=2)
        result = await client.embed_texts(["a", "b", "c", "d", "e"])

        assert len(recorder.requests) == 3
        assert result.batches == 3
        assert len(result.vectors) == 5
        # 向量第 0 位是"批内下标"：每批都从 0 开始（最后一批只有 1 条 → 下标 0）
        assert result.vectors[0][0] == 0.0
        assert result.vectors[1][0] == 1.0
        assert result.vectors[2][0] == 0.0
        assert result.vectors[4][0] == 0.0

    async def test_usage_tokens_are_summed(self):
        client, _ = _client(_json_ok(), batch_size=1)
        result = await client.embed_texts(["a", "b"])
        assert result.prompt_tokens == 14  # 7 * 2（usage 是按批返回的，要累加）

    async def test_embed_query_returns_single_vector(self):
        client, recorder = _client(_json_ok(1))
        vector = await client.embed_query("应收账款是多少")
        assert len(vector) == EMBEDDING_DIM
        assert len(recorder.requests) == 1


class TestContractViolations:
    """契约不符 → EmbeddingError（不可重试）：重试一百次也是同一个结果。"""

    async def test_dimension_mismatch_fails_fast(self):
        payload = {"data": [{"index": 0, "embedding": [0.1, 0.2]}]}
        client, recorder = _client(lambda request: httpx.Response(200, json=payload))

        with pytest.raises(EmbeddingError, match="维度不符") as excinfo:
            await client.embed_texts(["一条文本"])

        assert excinfo.value.details["got_dim"] == 2
        assert len(recorder.requests) == 1, "维度错误不该重试"

    async def test_zero_vector_fails_fast(self):
        payload = {"data": [{"index": 0, "embedding": [0.0] * EMBEDDING_DIM}]}
        client, recorder = _client(lambda request: httpx.Response(200, json=payload))

        with pytest.raises(EmbeddingError, match="零向量"):
            await client.embed_texts(["一条文本"])

        assert len(recorder.requests) == 1, "零向量属于响应契约错误，不该重试"

    async def test_count_mismatch_fails_fast(self):
        client, _ = _client(_json_ok(1))
        with pytest.raises(EmbeddingError, match="条数与请求不符"):
            await client.embed_texts(["a", "b"])

    async def test_missing_data_field_fails_fast(self):
        client, _ = _client(lambda request: httpx.Response(200, json={"error": "?"}))
        with pytest.raises(EmbeddingError, match="条数与请求不符"):
            await client.embed_texts(["a"])

    async def test_invalid_json_fails_fast(self):
        client, _ = _client(lambda request: httpx.Response(200, text="<html>502</html>"))
        with pytest.raises(EmbeddingError, match="合法 JSON"):
            await client.embed_texts(["a"])

    async def test_401_is_not_retried_and_redacts_key(self):
        """鉴权失败重试无意义；且**响应体里的密钥必须被脱敏后才进错误详情**。"""
        body = '{"error": "invalid key sk-fixtureA1b2C3d4E5f6"}'
        client, recorder = _client(lambda request: httpx.Response(401, text=body))

        with pytest.raises(EmbeddingError, match="401") as excinfo:
            await client.embed_texts(["a"])

        assert len(recorder.requests) == 1
        assert KEY not in str(excinfo.value.details)
        assert "检查 key" in excinfo.value.message

    async def test_404_hints_at_base_url_and_model(self):
        client, _ = _client(lambda request: httpx.Response(404, text="model not found"))
        with pytest.raises(EmbeddingError, match="base_url"):
            await client.embed_texts(["a"])


class TestRetryClassification:
    async def test_retries_on_503_then_succeeds(self):
        calls = {"n": 0}

        def _handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(503, text="overloaded")
            return httpx.Response(200, json=_ok_payload(1))

        client, recorder = _client(_handler)
        result = await client.embed_texts(["a"])

        assert len(result.vectors) == 1
        assert len(recorder.requests) == 2

    async def test_gives_up_after_max_retries(self):
        client, recorder = _client(lambda request: httpx.Response(500, text="boom"), max_retries=2)
        with pytest.raises(EmbeddingUnavailableError, match="500"):
            await client.embed_texts(["a"])
        assert len(recorder.requests) == 3  # 首次 + 2 次重试

    async def test_rate_limit_is_reported_as_rate_limited(self):
        """429 的语义是"能连上、但要慢一点"，与"服务不可用"分开告警。"""
        client, _ = _client(lambda request: httpx.Response(429, text="too many"), max_retries=1)
        with pytest.raises(RateLimitedError):
            await client.embed_texts(["a"])

    async def test_transport_error_becomes_unavailable(self):
        def _handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("dns failure", request=request)

        client, recorder = _client(_handler, max_retries=1)
        with pytest.raises(EmbeddingUnavailableError, match="不可达"):
            await client.embed_texts(["a"])
        assert len(recorder.requests) == 2


class TestHealth:
    async def test_unconfigured_is_reported_without_request(self):
        client = EmbeddingClient(base_url=BASE_URL, api_key=None, model=MODEL)
        ok, message = await client.health(probe=True)
        assert ok is False and "未配置" in message

    async def test_config_only_mode_does_not_probe(self):
        client, recorder = _client(_json_ok(1))
        ok, _message = await client.health(probe=False)
        assert ok is True and recorder.requests == []

    async def test_probe_success(self):
        client, recorder = _client(lambda request: httpx.Response(200, json={"data": []}))
        ok, message = await client.health(probe=True)
        assert ok is True and message == "探活成功"
        assert str(recorder.requests[0].url) == f"{BASE_URL}/models"

    async def test_probe_auth_failure(self):
        client, _ = _client(lambda request: httpx.Response(401, text="bad key"))
        ok, message = await client.health(probe=True)
        assert ok is False and "鉴权失败" in message


class TestDimensionContract:
    """维度是 schema 契约：三处数字必须一致（这条测试是唯一的一致性守卫）。"""

    def test_embedding_dim_is_consistent(self):
        column_type = ChunkEmbedding.__table__.c.embedding.type
        column_dim = getattr(column_type, "dim", None)
        assert EmbeddingSection().dim == EMBEDDING_DIM == column_dim == 1024

    def test_shipped_config_yaml_embedding_section_matches_code(self):
        """仓库里的 config.yaml 也必须与代码一致。

        配置文件写错键名/类型只有启动时才会暴露（extra=forbid / Pydantic 校验），
        而这里的断言把它提前到 CI。
        """
        from pathlib import Path

        from app.config.loader import load_config_file
        from app.config.settings import BACKEND_DIR

        config = load_config_file(Path(BACKEND_DIR) / "config.yaml")
        assert config.embedding.dim == EMBEDDING_DIM
        assert config.embedding.batch_size >= 1
        assert config.embedding.probe_on_ready is False

    def test_singleton_lifecycle(self):
        from app.embed import client as client_module

        try:
            assert client_module.get_embedding_or_none() is None
            with pytest.raises(RuntimeError, match="init_embedding"):
                client_module.get_embedding()

            created = client_module.init_embedding(base_url=BASE_URL, api_key=KEY, model=MODEL)
            assert client_module.get_embedding() is created
            assert created.configured is True

            client_module.reset_embedding()
            assert client_module.get_embedding_or_none() is None
        finally:
            client_module.reset_embedding()

    async def test_missing_api_key_raises_instead_of_sending_anonymous_request(self):
        """没有 key 时必须显式失败 —— 静默发出无鉴权请求会让"为什么 401"无从解释。"""
        client = EmbeddingClient(base_url=BASE_URL, api_key=None, model=MODEL)
        with pytest.raises(RuntimeError, match="api_key"):
            await client.embed_texts(["a"])


class TestConnectionReuse:
    """连接池复用与重试计数（2026-09-21 优化审查 O-11）。

    两件事都属于"坏了不报错、只是慢/查不清"的那类：
    - 每次调用新建 `AsyncClient`（实测建连 38.4 ms/次，检索路径每查询两次）；
    - 重试次数不落账，于是"服务端慢"与"服务端限速"在数据上分不开。
    """

    async def test_http_client_is_created_once_across_calls(self, monkeypatch):
        built = count_async_client_constructions(monkeypatch)
        client, _ = _client(_json_ok())

        await client.embed_texts(["a", "b"])
        await client.embed_texts(["c"])

        assert len(built) == 1, "同一客户端的多次调用不该重复建连"
        await client.close()

    async def test_close_releases_the_pool_so_a_new_loop_gets_a_fresh_client(self, monkeypatch):
        """`close()` 之后必须能重建：摄取脚本与测试都可能换事件循环。"""
        built = count_async_client_constructions(monkeypatch)
        client, _ = _client(_json_ok())

        await client.embed_texts(["a"])
        await client.close()
        await client.embed_texts(["b"])

        assert len(built) == 2
        await client.close()

    async def test_retries_are_counted_in_the_result(self):
        calls = {"n": 0}

        def _handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(503, text="overloaded")
            return httpx.Response(200, json=_ok_payload(1))

        client, _ = _client(_handler)

        result = await client.embed_texts(["a"])

        assert result.retries == 1, "重试一次必须记账（限速与慢的分水岭）"
        await client.close()

    async def test_no_retries_is_zero(self):
        client, _ = _client(_json_ok())

        result = await client.embed_texts(["a"])

        assert result.retries == 0
        await client.close()


class TestReconfigureKeepsClamps:
    """`reconfigure` 必须和 `__init__` 一样钳制，否则运行期配置能造出静默空转。

    `batch_size=-1` → `range(0, n, -1)` 为空 → `embed_texts` 返回
    `EmbeddingResult(vectors=[], batches=0, prompt_tokens=0)`：**一次 API 都没调
    却报告成功**，`ingest/jobs.py` 会当成功继续走，下一轮又挑回同几条。
    `batch_size=0` 则是没有任何上下文的 `range() arg 3 must not be zero`。
    """

    def test_negative_batch_size_is_clamped(self):
        client = EmbeddingClient(base_url="https://x.invalid", api_key="k", model="m")
        client.reconfigure(model="m", timeout_s=1.0, batch_size=-1, max_retries=1)
        assert client.batch_size >= 1

    def test_zero_batch_size_is_clamped(self):
        client = EmbeddingClient(base_url="https://x.invalid", api_key="k", model="m")
        client.reconfigure(model="m", timeout_s=1.0, batch_size=0, max_retries=1)
        assert client.batch_size >= 1

    def test_negative_max_retries_is_clamped(self):
        client = EmbeddingClient(base_url="https://x.invalid", api_key="k", model="m")
        client.reconfigure(model="m", timeout_s=1.0, batch_size=4, max_retries=-5)
        assert client._max_retries == 0

    @pytest.mark.asyncio
    async def test_clamped_batch_size_still_issues_requests(self):
        """钳制后必须真的发起调用——这条守住"静默空转"本身。"""
        client, recorder = _client(_json_ok(), batch_size=2)
        client.reconfigure(model="m", timeout_s=1.0, batch_size=-1, max_retries=0)
        result = await client.embed_texts(["a", "b", "c"])
        assert len(result.vectors) == 3
        assert recorder.requests, "batch_size 被改成负数后一次请求都没发（静默空转）"


class TestDimMustMatchIndexWidth:
    """`embedding.dim` 与索引列宽不一致时，必须在启动期就拒。

    落库侧 `store.py::_validated_vector` 用模块常量 `EMBEDDING_DIM` 卡边界，
    而客户端用配置值校验。两者不一致时每批都**先付费调完 embedding API，再在
    落库处抛"维度必须是 1024"**——报错还指向"向量/模型换错了"，排查方向被带偏。
    """

    def test_mismatched_dim_is_rejected_at_init(self):
        with pytest.raises(ValueError, match="EMBEDDING_DIM"):
            init_embedding(
                base_url="https://x.invalid",
                api_key="k",
                model="m",
                dim=EMBEDDING_DIM + 1,
            )

    def test_matching_dim_is_accepted(self):
        client = init_embedding(
            base_url="https://x.invalid", api_key="k", model="m", dim=EMBEDDING_DIM
        )
        assert client.dim == EMBEDDING_DIM
