"""重排客户端（OpenAI 兼容风格 `POST /rerank`，cross-encoder 模型）。

位置说明：与 `app/embed/`（向量化）并列的第二个模型通道，同属检索链路但角色不同 ——
向量化在**摄取期**把切片编码成向量（决定候选集从哪来），重排在**检索期**按查询给
候选集重新打分（决定候选集内谁排前面）。失败语义因此也不同：向量化失败丢的是一批
切片的向量（可断点续跑），重排失败丢的是一次查询的排序（可直接降级为向量序返回）。

选型依据（2026-09-20 四模型两真实案例 A/B，docs/reviews/2026-09-20-p3-reranker-ab.md）：
Qwen3-Reranker-8B 两案例均第一（nvda 第 1 / gs 第 3），4B 为性价比备选；
bge-reranker-v2-m3 与 Qwen3-Reranker-0.6B 两案例均失败（答案片垫底），不采用。
同一供应商（硅基流动）与 embedding 共用一个 key，manager 层回退（ConfigManager.rerank_api_key）。

**不在这里做的事**：候选集生成。重排只对调用方给的文档排序，"候选集里没有答案片"
不是本模块能发现或补救的——那属于 `app/embed/store.py` 的 `nearest_chunks`
（HNSW ef_search 与后过滤的配合，见该函数 docstring）。
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from app.errors import RateLimitedError, RerankError, RerankUnavailableError
from app.observability.logging import get_logger
from app.observability.redaction import redact_text
from app.utils.http_pool import SharedHttpClient
from app.utils.model_request import ModelRequestSender

_logger = get_logger("fintrace.rerank")

# 可重试的 HTTP 状态：与 embedding 同一组（网络/限流/服务端问题）
_RETRYABLE_STATUS = frozenset({408, 409, 425, 429})

_BACKOFF_BASE_S = 0.5
_BACKOFF_MAX_S = 8.0


@dataclass(frozen=True, slots=True)
class RerankItem:
    """一条重排结果：候选集内的下标 + 相关性分数。

    只回下标不回文本：候选文本由调用方持有（它就是调用方传进来的），
    回传一份副本只会让"两份文本会不会不一致"成为新问题。
    """

    index: int
    score: float


class RerankClient:
    """OpenAI 兼容风格的重排客户端（硅基流动 `/rerank`）。"""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_s: float = 60.0,
        max_documents: int = 100,
        max_retries: int = 3,
        backoff_base_s: float = _BACKOFF_BASE_S,
        transport: httpx.AsyncBaseTransport | None = None,
        request_sender: ModelRequestSender | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        self._max_documents = max(1, int(max_documents))
        self._max_retries = max(0, int(max_retries))
        self._backoff_base_s = max(0.0, backoff_base_s)
        # 连接池按需创建、跨调用复用（O-11 第 2 步）：检索路径每个查询要
        # embed_query + rerank 各建一次连接，实测 38.4 ms/次直接叠在交互延迟上。
        self._http = SharedHttpClient(timeout_s=timeout_s, transport=transport)
        self._request_sender = request_sender

    # ---- 只读属性 ----

    @property
    def model(self) -> str:
        return self._model

    def reconfigure(
        self, *, model: str, timeout_s: float, max_documents: int, max_retries: int
    ) -> None:
        # 同 EmbeddingClient.reconfigure：钳制必须在两个入口一致。max_documents
        # 被改成 0 时，`_parse_items` 的 `0 <= raw_index < expected` 会让**每一条**
        # 响应都判越界，重排从此永远失败——而报错信息指向"供应商返回坏数据"，
        # 实际是本地配置。
        self._model = model
        self._timeout_s = timeout_s
        self._max_documents = max(1, int(max_documents))
        self._max_retries = max(0, int(max_retries))
        self._http.set_timeout(timeout_s)

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def max_documents(self) -> int:
        return self._max_documents

    @property
    def configured(self) -> bool:
        return bool(self._api_key) and bool(self._base_url)

    # ---- 核心调用 ----

    async def rerank(
        self,
        query: str,
        documents: Sequence[str],
        *,
        top_n: int | None = None,
    ) -> list[RerankItem]:
        """按 query 给候选文档重排，返回按分数降序的 `(index, score)` 列表。

        三条保证：
        1. **index 原样返回**（不重编号）：调用方按 index 映射回自己的候选集，
           任何"重新编号"都是错位的开始。
        2. **条数/下标越界立即失败**（RerankError，不重试）：响应结构与请求对不上
           属于契约问题，重发一百次也是同一个坏响应。
        3. **文档数超 `max_documents` 直接报错，不静默截断**：截断会静默丢掉候选
           （包括答案片），症状是"重排后排名变差"而不是报错。候选集规模由调用方
           在调用前控制（见 `nearest_chunks` 的 ef_search 契约）。
        """
        _validate_query(query)
        _validate_documents(documents)
        if top_n is not None and (type(top_n) is not int or top_n <= 0):
            raise ValueError("top_n 必须是正整数")
        if len(documents) > self._max_documents:
            raise ValueError(
                f"候选文档数 {len(documents)} 超过 max_documents={self._max_documents}："
                "重排不做静默截断（会丢掉候选片且无任何报错），请先控制候选集规模"
            )

        body: dict[str, Any] = {
            "model": self._model,
            "query": query,
            "documents": list(documents),
            "return_documents": False,
        }
        if top_n is not None:
            body["top_n"] = top_n

        started = time.perf_counter()
        client = await self._http.get()
        payload = await self._request(client, body)
        elapsed = time.perf_counter() - started

        items = self._parse_items(payload, expected=len(documents))
        items.sort(key=lambda item: (-item.score, item.index))
        if top_n is not None:
            items = items[:top_n]
        _logger.info(
            "rerank_completed",
            extra={
                "model": self._model,
                "query_chars": len(query),
                "documents": len(documents),
                "returned": len(items),
                "elapsed_s": round(elapsed, 3),
            },
        )
        return items

    async def health(self, *, probe: bool = False) -> tuple[bool, str]:
        """返回 (是否可用, 说明)。不抛异常，由调用方决定如何记录（同 EmbeddingClient）。"""
        if not self.configured:
            return False, "未配置：缺少 api_key 或 base_url"

        if not probe:
            return True, "配置就绪（未开启探活）"

        try:
            client = await self._http.get()
            response = await client.get(f"{self._base_url}/models", headers=self._headers())
        except Exception as exc:  # noqa: BLE001 -- 健康检查边界必须把客户端构造失败也转为状态
            return False, f"探活失败：{type(exc).__name__} {redact_text(str(exc))}"

        if response.status_code == 200:
            return True, "探活成功"
        if response.status_code in (401, 403):
            return False, f"鉴权失败（HTTP {response.status_code}）"
        return False, f"探活返回异常状态 HTTP {response.status_code}"

    async def close(self) -> None:
        """释放共享连接池（幂等）。由应用 lifespan 在关闭时调用。"""
        await self._http.aclose()

    # ---- 内部实现 ----

    def _headers(self) -> dict[str, str]:
        # 同 EmbeddingClient：显式检查而不是 assert —— assert 会被 `python -O`
        # 剥掉，剥掉之后会静默发出一个没有鉴权头的请求
        api_key = self._api_key
        if not api_key:
            raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    @staticmethod
    def _is_retryable_status(status: int) -> bool:
        return status in _RETRYABLE_STATUS or status >= 500

    async def _sleep_backoff(self, attempt: int, *, reason: str) -> None:
        delay = min(self._backoff_base_s * (2 ** (attempt - 1)), _BACKOFF_MAX_S)
        _logger.warning(
            "rerank_retry",
            extra={
                "attempt": attempt,
                "max_retries": self._max_retries,
                "delay_s": round(delay, 2),
                "reason": reason,
                "model": self._model,
            },
        )
        if delay > 0:
            await asyncio.sleep(delay)

    async def _request(
        self, client: httpx.AsyncClient, body: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """发一次 rerank 请求，带指数退避。失败按"能不能重试"归到两个不同的错误码。"""
        # 鉴权头在循环外构造：缺 key 是配置错误，必须立刻抛出（同 EmbeddingClient 的教训：
        # 放在重试循环里会被"网络异常"分支吞掉，配置问题伪装成网络问题）
        headers = self._headers()
        url = f"{self._base_url}/rerank"
        bound = self._request_sender.bind(url, body) if self._request_sender else None
        attempt = 0
        while True:
            attempt += 1
            try:
                response = (
                    await bound(client, headers=headers)
                    if bound is not None
                    else await client.post(url, headers=headers, json=dict(body))
                )
            except httpx.TransportError as exc:
                if attempt > self._max_retries:
                    raise RerankUnavailableError(
                        f"重排请求不可达：{type(exc).__name__} {redact_text(str(exc))}",
                        details={"model": self._model, "attempts": attempt},
                    ) from exc
                await self._sleep_backoff(attempt, reason=type(exc).__name__)
                continue

            status = response.status_code
            if status == 200:
                return self._json_object(response)

            if self._is_retryable_status(status):
                if attempt <= self._max_retries:
                    await self._sleep_backoff(attempt, reason=f"HTTP {status}")
                    continue
                details = {
                    "model": self._model,
                    "status": status,
                    "body_preview": redact_text(response.text[:200]),
                }
                # 429 单独归类：语义是"能连上、但要慢一点"，与"服务不可用"在告警
                # 与重试策略上不该混在一起（同 EmbeddingClient，SYS_1006）
                if status == 429:
                    raise RateLimitedError("重排服务限流：重试后仍返回 429", details=details)
                raise RerankUnavailableError(f"重排服务不可用：HTTP {status}", details=details)

            hint = ""
            if status in (401, 403):
                hint = "；检查 key 是否有效、是否有该模型的权限"
            elif status == 404:
                hint = "；检查 base_url 与模型名（以对方 /models 接口为准）"
            raise RerankError(
                f"重排请求被拒绝：HTTP {status}{hint}",
                details={
                    "model": self._model,
                    "status": status,
                    "body_preview": redact_text(response.text[:200]),
                },
            )

    @staticmethod
    def _json_object(response: httpx.Response) -> Mapping[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            raise RerankError(
                "重排返回的不是合法 JSON",
                details={"body_preview": redact_text(response.text[:200])},
            ) from exc
        if not isinstance(payload, Mapping):
            raise RerankError(
                "重排返回的 JSON 顶层不是对象", details={"type": type(payload).__name__}
            )
        return payload

    @staticmethod
    def _parse_items(payload: Mapping[str, Any], *, expected: int) -> list[RerankItem]:
        """解析 results，做三道硬校验（存在性、下标范围、分数类型）。

        index 越界比"分数是 NaN"更危险：调用方会按 index 去自己的候选集里取文本，
        越界意味着取到错误的候选（或直接 IndexError 崩在检索路径上）。
        """
        items = payload.get("results")
        if not isinstance(items, list):
            raise RerankError(
                "重排响应缺少 results 数组",
                details={"model": "见请求", "type": type(items).__name__},
            )
        if len(items) > expected:
            raise RerankError(
                f"重排返回条数多于候选数：候选 {expected} 条，返回 {len(items)} 条",
                details={"expected": expected, "got": len(items)},
            )

        parsed: list[RerankItem] = []
        seen: set[int] = set()
        for position, item in enumerate(items):
            if not isinstance(item, Mapping):
                raise RerankError(
                    f"重排结果第 {position} 项不是对象", details={"type": type(item).__name__}
                )
            raw_index = item.get("index")
            raw_score = item.get("relevance_score")
            if not isinstance(raw_index, int) or isinstance(raw_index, bool):
                raise RerankError(
                    f"重排结果第 {position} 项的 index 不是整数", details={"value": repr(raw_index)}
                )
            if not 0 <= raw_index < expected:
                raise RerankError(
                    f"重排结果第 {position} 项的 index 越界：{raw_index} 不在 [0, {expected})",
                    details={"index": raw_index, "candidates": expected},
                )
            if raw_index in seen:
                raise RerankError(
                    f"重排结果里 index {raw_index} 重复出现",
                    details={"index": raw_index},
                )
            seen.add(raw_index)
            # bool 是 int 的子类，先排掉；NaN 会让排序结果不确定，同样拒收
            if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
                raise RerankError(
                    f"重排结果第 {position} 项的分数不是数值",
                    details={"value": repr(raw_score)},
                )
            score = float(raw_score)
            if score != score:  # NaN
                raise RerankError(
                    f"重排结果第 {position} 项的分数是 NaN", details={"index": raw_index}
                )
            if not math.isfinite(score):
                raise RerankError("重排分数必须是有限数值", details={"index": raw_index})
            parsed.append(RerankItem(index=raw_index, score=score))
        return parsed


def _validate_query(query: str) -> None:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("rerank 的 query 不能为空：空查询没有可排序的依据")


def _validate_documents(documents: Sequence[str]) -> None:
    if isinstance(documents, str):
        raise ValueError("rerank 需要文档列表（单条请包成列表）")
    if not documents:
        raise ValueError("rerank 的候选文档不能为空")
    for position, document in enumerate(documents):
        if not isinstance(document, str):
            raise ValueError(f"第 {position} 条候选不是字符串：{type(document).__name__}")
        if not document.strip():
            raise ValueError(f"第 {position} 条候选是空文本：空文本没有可打分的依据")


# ---------------------------------------------------------------------------
# 进程级单例（与 app/llm/client.py、app/embed/client.py 同一套形状：
# 显式 init / get / reset，刻意不在导入时构造）
# ---------------------------------------------------------------------------
_rerank: RerankClient | None = None


def init_rerank(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    timeout_s: float = 60.0,
    max_documents: int = 100,
    max_retries: int = 3,
) -> RerankClient:
    """由调用方（P3 检索路径 / 验证脚本）初始化；构造不发起任何网络请求。"""
    global _rerank
    _rerank = RerankClient(
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout_s=timeout_s,
        max_documents=max_documents,
        max_retries=max_retries,
    )
    return _rerank


def get_rerank() -> RerankClient:
    if _rerank is None:
        raise RuntimeError("重排客户端尚未初始化，请先调用 init_rerank()")
    return _rerank


def get_rerank_or_none() -> RerankClient | None:
    """取当前全局客户端，未初始化时返回 None（供 lifespan 的 owner 判定）。"""
    return _rerank


def reset_rerank() -> None:
    global _rerank
    _rerank = None


__all__ = [
    "RerankClient",
    "RerankItem",
    "get_rerank",
    "get_rerank_or_none",
    "init_rerank",
    "reset_rerank",
]
