"""重排客户端测试（**不发真实网络请求**）。

用 httpx 的 MockTransport 注入桩响应，CI 与本地行为一致（同 test_embedding_client.py）。

重点覆盖三类"看起来对但会静默出问题"的行为：

1. **index 原样返回**：调用方按 index 映射回自己的候选集，任何重编号都是错位的开始；
2. **契约**：条数/下标越界/NaN 必须立刻失败（RerankError 不重试）——重排是给候选
   集打分，响应结构与请求对不上属于契约问题；
3. **失败分类**：能重试（超时/5xx/429）与不能重试（4xx）走不同的错误码，
   429 单列 RateLimitedError（"能连上但要慢一点"与"服务不可用"告警语义不同）。
"""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from app.errors import RateLimitedError, RerankError, RerankUnavailableError
from app.rerank.client import RerankClient, RerankItem
from tests.conftest import count_async_client_constructions

MODEL = "Qwen/Qwen3-Reranker-8B"
KEY = "sk-fixtureA1b2C3d4E5f6"  # 带 fixture 标记：仓库防线据此识别为测试夹具
BASE_URL = "https://api.example.com/v1"

DOCS = [
    "Total assets: 206803",
    "We refer to customers who purchase products",
    "Goodwill 20.8 billion",
]


def _ok_payload(scores: list[float]) -> dict[str, object]:
    return {
        "object": "rerank",
        "model": MODEL,
        "results": [
            {"index": index, "relevance_score": score} for index, score in enumerate(scores)
        ],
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


def _client(handler: Handler, *, max_retries: int = 2, max_documents: int = 100):
    recorder = _Recorder(handler)
    client = RerankClient(
        base_url=BASE_URL,
        api_key=KEY,
        model=MODEL,
        max_retries=max_retries,
        max_documents=max_documents,
        backoff_base_s=0.0,  # 测试不等退避时间
        transport=httpx.MockTransport(recorder),
    )
    return client, recorder


class TestRerankHappyPath:
    async def test_returns_sorted_items_with_original_indices(self):
        client, recorder = _client(
            lambda request: httpx.Response(200, json=_ok_payload([0.2, 0.9, 0.5]))
        )

        items = await client.rerank("total assets?", DOCS)

        # 按分数降序，index 是候选集内的原始下标（不重编号）
        assert items == [
            RerankItem(index=1, score=0.9),
            RerankItem(index=2, score=0.5),
            RerankItem(index=0, score=0.2),
        ]
        assert len(recorder.requests) == 1
        body = json.loads(recorder.requests[0].content.decode())
        assert body["model"] == MODEL
        assert body["query"] == "total assets?"
        assert body["documents"] == DOCS
        assert body["return_documents"] is False

    async def test_top_n_truncates_after_sorting(self):
        client, recorder = _client(
            lambda request: httpx.Response(200, json=_ok_payload([0.2, 0.9, 0.5]))
        )

        items = await client.rerank("q", DOCS, top_n=2)

        assert [item.index for item in items] == [1, 2]
        # top_n 下传给服务端（少传一条是一条的响应体积），本地也再截一次
        # （服务端忽略 top_n 时不能把 3 条结果当 2 条用）
        body = json.loads(recorder.requests[0].content.decode())
        assert body["top_n"] == 2

    async def test_ties_keep_candidate_order(self):
        """同分时按 index 升序：排序稳定，"谁在前"不依赖服务端返回顺序。"""
        client, _ = _client(lambda request: httpx.Response(200, json=_ok_payload([0.5, 0.5, 0.5])))

        items = await client.rerank("q", DOCS)

        assert [item.index for item in items] == [0, 1, 2]


class TestInputValidation:
    async def test_empty_documents_raises_without_request(self):
        client, recorder = _client(lambda request: httpx.Response(200, json=_ok_payload([])))

        with pytest.raises(ValueError, match="候选文档不能为空"):
            await client.rerank("q", [])
        assert recorder.requests == []

    async def test_blank_document_raises(self):
        client, _ = _client(lambda request: httpx.Response(200, json=_ok_payload([0.1])))

        with pytest.raises(ValueError, match="空文本"):
            await client.rerank("q", ["ok", "   "])

    async def test_blank_query_raises(self):
        client, _ = _client(lambda request: httpx.Response(200, json=_ok_payload([0.1])))

        with pytest.raises(ValueError, match="query 不能为空"):
            await client.rerank("  ", ["ok"])

    async def test_over_max_documents_raises_instead_of_truncating(self):
        """超限必须报错：静默截断会丢掉候选片（包括答案片），症状是"排名变差"而非报错。"""
        client, recorder = _client(
            lambda request: httpx.Response(200, json=_ok_payload([0.1, 0.2])),
            max_documents=2,
        )

        with pytest.raises(ValueError, match="max_documents"):
            await client.rerank("q", ["a", "b", "c"])
        assert recorder.requests == []


class TestResponseContract:
    async def test_more_results_than_candidates_raises(self):
        client, _ = _client(
            lambda request: httpx.Response(200, json=_ok_payload([0.1, 0.2, 0.3, 0.4]))
        )

        with pytest.raises(RerankError, match="多于候选数"):
            await client.rerank("q", DOCS)

    async def test_index_out_of_range_raises(self):
        """index 越界比分数异常更危险：调用方会按 index 取到错误的候选。"""
        payload = {
            "results": [
                {"index": 0, "relevance_score": 0.5},
                {"index": 9, "relevance_score": 0.4},
            ]
        }
        client, _ = _client(lambda request: httpx.Response(200, json=payload))

        with pytest.raises(RerankError, match="越界"):
            await client.rerank("q", DOCS)

    async def test_duplicate_index_raises(self):
        payload = {
            "results": [
                {"index": 1, "relevance_score": 0.5},
                {"index": 1, "relevance_score": 0.4},
            ]
        }
        client, _ = _client(lambda request: httpx.Response(200, json=payload))

        with pytest.raises(RerankError, match="重复"):
            await client.rerank("q", DOCS)

    async def test_missing_results_array_raises(self):
        client, _ = _client(lambda request: httpx.Response(200, json={"object": "rerank"}))

        with pytest.raises(RerankError, match="results"):
            await client.rerank("q", DOCS)

    async def test_non_numeric_score_raises(self):
        client, _ = _client(
            lambda request: httpx.Response(
                200, json={"results": [{"index": 0, "relevance_score": "high"}]}
            )
        )

        with pytest.raises(RerankError, match="分数不是数值"):
            await client.rerank("q", DOCS)

    async def test_nan_score_raises(self):
        """NaN 会让排序结果不确定（NaN 参与比较永远为 False）。

        用原始报文而不是 json= 构造：标准 JSON 不允许 NaN，但服务端（或中间层）
        真可能吐出它，而 Python 的 json.loads 默认接受 —— 客户端必须自己拦。
        """
        raw = '{"results": [{"index": 0, "relevance_score": NaN}]}'
        client, _ = _client(
            lambda request: httpx.Response(
                200, content=raw, headers={"content-type": "application/json"}
            )
        )

        with pytest.raises(RerankError, match="NaN"):
            await client.rerank("q", DOCS)

    async def test_bool_score_is_rejected(self):
        """bool 是 int 的子类：True 当 1.0 用会是静默的口径错误。"""
        client, _ = _client(
            lambda request: httpx.Response(
                200, json={"results": [{"index": 0, "relevance_score": True}]}
            )
        )

        with pytest.raises(RerankError, match="分数不是数值"):
            await client.rerank("q", DOCS)


class TestFailureClassification:
    async def test_429_after_retries_raises_rate_limited(self):
        client, recorder = _client(lambda request: httpx.Response(429), max_retries=2)

        with pytest.raises(RateLimitedError, match="限流"):
            await client.rerank("q", DOCS)
        assert len(recorder.requests) == 3  # 1 + 2 次重试

    async def test_503_after_retries_raises_unavailable(self):
        client, recorder = _client(lambda request: httpx.Response(503), max_retries=1)

        with pytest.raises(RerankUnavailableError, match="不可用"):
            await client.rerank("q", DOCS)
        assert len(recorder.requests) == 2

    async def test_401_is_not_retried(self):
        client, recorder = _client(lambda request: httpx.Response(401), max_retries=3)

        with pytest.raises(RerankError, match="key"):
            await client.rerank("q", DOCS)
        assert len(recorder.requests) == 1  # 契约错误不重试

    async def test_transient_503_then_success(self):
        calls = {"n": 0}

        def _handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(503)
            return httpx.Response(200, json=_ok_payload([0.7, 0.2, 0.1]))

        client, recorder = _client(_handler, max_retries=2)

        items = await client.rerank("q", DOCS)

        assert items[0].index == 0 and items[0].score == pytest.approx(0.7)
        assert len(recorder.requests) == 2


class TestHealthAndSingleton:
    async def test_health_reports_missing_key_without_request(self):
        client = RerankClient(base_url=BASE_URL, api_key=None, model=MODEL)

        ok, message = await client.health()

        assert ok is False
        assert "未配置" in message

    async def test_health_probe_gets_models_endpoint(self):
        client, recorder = _client(lambda request: httpx.Response(200, json={"data": []}))

        ok, _ = await client.health(probe=True)

        assert ok is True
        assert recorder.requests[0].url.path.endswith("/models")

    def test_singleton_requires_init(self):
        from app.rerank import client as module

        module.reset_rerank()
        with pytest.raises(RuntimeError, match="尚未初始化"):
            module.get_rerank()
        created = module.init_rerank(base_url=BASE_URL, api_key=KEY, model=MODEL)
        assert module.get_rerank() is created
        module.reset_rerank()
        assert module.get_rerank_or_none() is None


class TestConnectionReuse:
    """重排的连接池复用（2026-09-21 优化审查 O-11 第 2 步）。

    检索路径每个用户查询都要 `embed_query` + `rerank` 各建一次连接（实测 38.4 ms/次），
    而这条路径正是 P3 的门面 —— 白付的建连直接变成体感延迟。
    """

    async def test_http_client_is_created_once_across_calls(self, monkeypatch):
        built = count_async_client_constructions(monkeypatch)
        client, _ = _client(lambda request: httpx.Response(200, json=_ok_payload([0.5])))

        await client.rerank("q", ["d1"])
        await client.rerank("q", ["d2"])

        assert len(built) == 1, "同一客户端的多次调用不该重复建连"
        await client.close()

    async def test_close_releases_the_pool(self, monkeypatch):
        built = count_async_client_constructions(monkeypatch)
        client, _ = _client(lambda request: httpx.Response(200, json=_ok_payload([0.5])))

        await client.rerank("q", ["d1"])
        await client.close()
        await client.rerank("q", ["d2"])

        assert len(built) == 2
        await client.close()
