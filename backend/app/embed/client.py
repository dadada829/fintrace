"""向量化统一调用层（OpenAI 兼容 `POST /embeddings`）。

位置说明：ARCHITECTURE §4 的规划里向量化属于 `app/embed/`（"BGE-M3 批量向量化"），
与 `app/llm/`（对话/补全）分开。两者都是模型调用，但**用途与失败语义不同**：

- llm 是推理期调用（短、偶发，重试也快），embedding 是摄取期**批量**调用
  （一次几千条、按 token 计费、必须能断点续跑）；
- 供应商往往不是同一家（DeepSeek 不提供 embedding 接口，见 ADR-0019）。

分开之后，换掉其中一侧（例如向量改成本地推理）不会牵动另一侧。

为什么这个类只做"文本 → 向量"：落库在 `app/embed/store.py`，切片在
`app/chunking/`。把"取向量"和"写向量"分开，是因为两者的失败处置完全不同 ——
编码失败要重试，写入失败要回滚，混在一起就很难说清某个 chunk_id 到底写没写。

**不在这里做的事**：批量并发。摄取期的向量化是离线任务，串行分批已经足够快，
而并发只会让"按分钟计费的限流"更容易被触发（对方 429 之后整批都要退避，净效果
反而更慢）。真要提速，调大 `embedding.batch_size` 比加并发安全得多。
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from app.embed.constants import EMBEDDING_DIM
from app.errors import EmbeddingError, EmbeddingUnavailableError, RateLimitedError
from app.observability.logging import get_logger
from app.observability.redaction import redact_text
from app.utils.http_pool import SharedHttpClient
from app.utils.model_request import ModelRequestSender

_logger = get_logger("fintrace.embed")

# 向量维度。**必须**与下面两处一致（tests/test_embedding_client.py 钉死）：
#   app/db/models/chunk_embeddings.py  → Vector(1024)
#   config.yaml                        → embedding.dim
# 刻意不做成"从配置读"：维度是列类型的一部分，配置改了列不会变，
# 让它看起来可配只会把"改配置"和"建迁移"这两件事混为一谈（ADR-0019）。

# 可重试的 HTTP 状态：网络/限流/服务端问题。
# 408 请求超时、409 冲突、425 太早、429 限流，再加全部 5xx（按 >=500 判断）。
_RETRYABLE_STATUS = frozenset({408, 409, 425, 429})

_BACKOFF_BASE_S = 0.5
_BACKOFF_MAX_S = 8.0


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    """一次（可能分批的）向量化结果。

    带上用量与耗时，是因为"按量计费 + 免费额度"是这个通道的主要约束：
    没有 token 数就只能靠感觉判断成本，而 P4 的 BudgetTracker 也要有数可计。
    """

    vectors: list[list[float]]
    model: str
    batches: int
    prompt_tokens: int
    elapsed_s: float
    # 重试次数（attempt-1 的累计）。为什么单列出来：它是"服务端慢"与"服务端限速"
    # 的分水岭 —— 前者每批耗时高但 retries=0，后者耗时里混着退避等待。
    # 没有这个数，"要不要加并发/调 batch_size"只能靠猜（2026-09-21 优化审查 O-11）。
    retries: int = 0

    def __len__(self) -> int:
        return len(self.vectors)


class EmbeddingClient:
    """OpenAI Compatible 向量化客户端。"""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        dim: int = EMBEDDING_DIM,
        timeout_s: float = 60.0,
        batch_size: int = 32,
        max_retries: int = 3,
        backoff_base_s: float = _BACKOFF_BASE_S,
        transport: httpx.AsyncBaseTransport | None = None,
        request_sender: ModelRequestSender | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._dim = dim
        self._timeout_s = timeout_s
        self._batch_size = max(1, int(batch_size))
        self._max_retries = max(0, int(max_retries))
        self._backoff_base_s = max(0.0, backoff_base_s)
        # 连接池按需创建、跨调用复用（O-11 第 2 步）：此前每次调用都新建一个
        # AsyncClient，实测建连 38.4 ms/次，检索路径每查询白付两次。
        self._http = SharedHttpClient(timeout_s=timeout_s, transport=transport)
        self._request_sender = request_sender

    # ---- 只读属性 ----

    @property
    def model(self) -> str:
        return self._model

    def reconfigure(
        self, *, model: str, timeout_s: float, batch_size: int, max_retries: int
    ) -> None:
        # 钳制必须和 __init__ 完全一致。以前 reconfigure 是裸赋值，于是运行期
        # 配置可以把 batch_size 改成 0 或负数：
        #   batch_size=-1 → range(0, n, -1) 为空 → embed_texts 返回
        #     `EmbeddingResult(vectors=[], batches=0, prompt_tokens=0)`，
        #     **一次 API 都没调却报告成功**，ingest/jobs.py 会当成功继续走，
        #     下一轮 select_pending_chunks 又挑回同几条，形成静默空转；
        #   batch_size=0 → `ValueError: range() arg 3 must not be zero`，
        #     没有任何上下文，看不出是配置问题。
        # 生产路径有 pydantic `ge=1` 挡着，但 reconfigure 是公开 API
        # （脚本与测试直接调），不变量不能只在一半入口成立。
        self._model = model
        self._timeout_s = timeout_s
        self._batch_size = max(1, int(batch_size))
        self._max_retries = max(0, int(max_retries))
        self._http.set_timeout(timeout_s)

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def batch_size(self) -> int:
        return self._batch_size

    @property
    def configured(self) -> bool:
        return bool(self._api_key) and bool(self._base_url)

    # ---- 核心调用 ----

    async def embed_texts(self, texts: Sequence[str]) -> EmbeddingResult:
        """把一批文本编码成向量。

        三条保证：
        1. **顺序与入参严格一致**：按服务端返回的 `index` 重排，而不是相信数组顺序。
           向量错位属于"写进去了、检索也返回结果、只是结果不对"的静默错误。
        2. **维度必须等于 `dim`**：不符直接失败（EmbeddingError，不重试）。
           "维度对了、模型换错了"是看不出来的，所以这里把它当契约错误抛出来。
        3. 空输入不发请求（省额度，且部分服务端对空数组返回 400）。
        """
        _validate_texts(texts)
        if not texts:
            return EmbeddingResult(
                vectors=[], model=self._model, batches=0, prompt_tokens=0, elapsed_s=0.0
            )

        batches = [
            list(texts[start : start + self._batch_size])
            for start in range(0, len(texts), self._batch_size)
        ]
        model = self._model
        vectors: list[list[float]] = []
        prompt_tokens = 0
        retries = 0
        started = time.perf_counter()

        client = await self._http.get()
        for batch in batches:
            payload, attempts = await self._request_batch(client, batch, model=model)
            retries += attempts - 1
            vectors.extend(self._parse_vectors(payload, expected=len(batch)))
            usage = payload.get("usage")
            if isinstance(usage, Mapping):
                prompt_tokens += int(usage.get("prompt_tokens") or 0)

        elapsed = time.perf_counter() - started
        _logger.info(
            "embedding_batch_completed",
            extra={
                "model": self._model,
                "texts": len(texts),
                "batches": len(batches),
                "prompt_tokens": prompt_tokens,
                "retries": retries,
                "elapsed_s": round(elapsed, 3),
            },
        )
        return EmbeddingResult(
            vectors=vectors,
            model=model,
            batches=len(batches),
            prompt_tokens=prompt_tokens,
            elapsed_s=elapsed,
            retries=retries,
        )

    async def embed_query(self, text: str) -> list[float]:
        """单条文本的向量（检索期用：查询词与切片走同一条路径，保证口径一致）。"""
        result = await self.embed_texts([text])
        return result.vectors[0]

    async def health(self, *, probe: bool = False) -> tuple[bool, str]:
        """返回 (是否可用, 说明)。不抛异常，由调用方决定如何记录（同 LLMClient）。"""
        if not self.configured:
            return False, "未配置：缺少 api_key 或 base_url"

        if not probe:
            return True, "配置就绪（未开启探活）"

        try:
            client = await self._http.get()
            response = await client.get(f"{self._base_url}/models", headers=self._headers())
        except Exception as exc:  # noqa: BLE001 -- 健康检查边界必须把客户端构造失败也转为状态
            # 同 LLMClient：只回传异常类型与脱敏后的描述，避免把 base_url 里的
            # 内网信息或 key 带进日志
            return False, f"探活失败：{type(exc).__name__} {redact_text(str(exc))}"

        if response.status_code == 200:
            return True, "探活成功"
        if response.status_code in (401, 403):
            return False, f"鉴权失败（HTTP {response.status_code}）"
        return False, f"探活返回异常状态 HTTP {response.status_code}"

    async def close(self) -> None:
        """释放共享连接池（幂等）。由应用 lifespan 在关闭时调用。

        此前这里是空实现（"每次调用自建 client，无长连接"）—— 复用连接后
        必须真的关掉，否则每次 `init_embedding` 都会留下一个不回收的连接池
        （测试里反复构造 app 时会累积）。
        """
        await self._http.aclose()

    # ---- 内部实现 ----

    def _headers(self) -> dict[str, str]:
        # 调用方（health / 上层）会先判 configured；这里仍显式检查而不是 assert：
        # 生产代码里的 assert 会被 `python -O` 剥掉，剥掉之后会静默发出一个没有
        # 鉴权头的请求，"失败原因"就变得无法解释（同 LLMClient 的理由）。
        api_key = self._api_key
        if not api_key:
            raise RuntimeError("向量化未配置 api_key，无法构造鉴权头")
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
            "embedding_retry",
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

    async def _request_batch(
        self, client: httpx.AsyncClient, batch: list[str], *, model: str | None = None
    ) -> tuple[Mapping[str, Any], int]:
        """发一批，带指数退避。失败按"能不能重试"归到两个不同的错误码。

        返回 `(payload, attempts)`：`attempts == 1` 表示一次就过，`> 1` 说明中间
        吃过退避等待 —— 调用方用 `attempts - 1` 累计重试次数（O-11 的计量依据）。
        """
        body = {"model": model or self._model, "input": batch, "encoding_format": "float"}
        # 鉴权头在**循环之外**构造：缺 key 属于配置错误，必须立刻抛出。
        # 放在 try 里会被下面的"网络异常"分支吞掉并重试三次，最后报成
        # "请求不可达：RuntimeError" —— 一个配置问题伪装成网络问题，日志还会
        # 显示三次重试，排查方向直接跑偏（这条是测试先发现、再修的）。
        headers = self._headers()
        url = f"{self._base_url}/embeddings"
        bound = self._request_sender.bind(url, body) if self._request_sender else None
        attempt = 0
        while True:
            attempt += 1
            try:
                response = (
                    await bound(client, headers=headers)
                    if bound is not None
                    else await client.post(url, headers=headers, json=body)
                )
            except httpx.TransportError as exc:
                # 网络/DNS/TLS/超时：换一个时间点大概率能成，所以可重试
                if attempt > self._max_retries:
                    raise EmbeddingUnavailableError(
                        f"向量化请求不可达：{type(exc).__name__} {redact_text(str(exc))}",
                        details={"model": self._model, "attempts": attempt},
                    ) from exc
                await self._sleep_backoff(attempt, reason=type(exc).__name__)
                continue

            status = response.status_code
            if status == 200:
                return self._json_object(response), attempt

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
                # 与重试策略上不该混在一起（SYS_1006 已定义好限流语义）
                if status == 429:
                    raise RateLimitedError("向量化服务限流：重试后仍返回 429", details=details)
                raise EmbeddingUnavailableError(f"向量化服务不可用：HTTP {status}", details=details)

            # 其余 4xx：请求本身有问题（密钥/模型名/超长输入），重试一百次也一样
            hint = ""
            if status in (401, 403):
                hint = "；检查 key 是否有效、是否有该模型的权限"
            elif status == 404:
                hint = "；检查 base_url 与模型名（以对方 /models 接口为准）"
            raise EmbeddingError(
                f"向量化请求被拒绝：HTTP {status}{hint}",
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
            raise EmbeddingError(
                "向量化返回的不是合法 JSON",
                details={"body_preview": redact_text(response.text[:200])},
            ) from exc
        if not isinstance(payload, Mapping):
            raise EmbeddingError(
                "向量化返回的 JSON 顶层不是对象", details={"type": type(payload).__name__}
            )
        return payload

    def _parse_vectors(self, payload: Mapping[str, Any], *, expected: int) -> list[list[float]]:
        """从响应里取出向量，并做两道硬校验（条数、维度）。"""
        items = payload.get("data")
        if not isinstance(items, list) or len(items) != expected:
            got = len(items) if isinstance(items, list) else None
            raise EmbeddingError(
                f"向量化返回条数与请求不符：期望 {expected} 条，实际 {got}",
                details={"model": self._model, "expected": expected, "got": got},
            )

        # 按 index 重排：OpenAI 兼容接口保证 index 是请求内的下标，但不保证数组
        # 本身有序（并发实现里很常见）。而错位的后果是静默的。
        indexed: dict[int, Mapping[str, Any]] = {}
        for item in items:
            index = item.get("index") if isinstance(item, Mapping) else None
            if type(index) is not int or not 0 <= index < expected or index in indexed:
                raise EmbeddingError("向量化 index 缺失、重复、越界或不是整数")
            indexed[index] = item
        ordered = [indexed[index] for index in range(expected)]

        vectors: list[list[float]] = []
        for item in ordered:
            raw = item.get("embedding") if isinstance(item, Mapping) else None
            if not isinstance(raw, list) or not raw:
                raise EmbeddingError(
                    "向量化返回项缺少 embedding 字段", details={"model": self._model}
                )
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in raw):
                raise EmbeddingError("向量化 embedding 必须全部是有限数值")
            vector = [float(value) for value in raw]
            if len(vector) != self._dim:
                raise EmbeddingError(
                    f"向量维度不符：期望 {self._dim}，返回 {len(vector)}"
                    "；请核对配置的模型与 chunk_embeddings.embedding 的列维度（ADR-0019）",
                    details={
                        "model": self._model,
                        "expected_dim": self._dim,
                        "got_dim": len(vector),
                    },
                )
            if not any(vector):
                raise EmbeddingError("向量化返回了零向量：余弦距离没有定义且 HNSW 不会索引")
            vectors.append(vector)
        return vectors


def _validate_texts(texts: Sequence[str]) -> None:
    """入参校验。空文本在部分服务端会返回零向量或 400 —— 两种都不是我们想要的。"""
    if isinstance(texts, str):
        raise ValueError("embed_texts 需要文本列表（单条请用 embed_query）")
    for position, text in enumerate(texts):
        if not isinstance(text, str):
            raise ValueError(f"第 {position} 条不是字符串：{type(text).__name__}")
        if not text.strip():
            raise ValueError(f"第 {position} 条是空文本：空文本的向量没有检索意义")


# ---------------------------------------------------------------------------
# 进程级单例（与 app/llm/client.py 同一套形状：显式 init / get / reset，
# 刻意不在导入时构造 —— 否则 import 顺序会决定"用哪份配置"，测试里也没法替换）
# ---------------------------------------------------------------------------
_embedding: EmbeddingClient | None = None


def init_embedding(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    dim: int = EMBEDDING_DIM,
    timeout_s: float = 60.0,
    batch_size: int = 32,
    max_retries: int = 3,
) -> EmbeddingClient:
    """由应用 lifespan 调用（构造不发起任何网络请求）。

    `dim` 必须等于 `EMBEDDING_DIM`（`chunk_embeddings.embedding` 的 `vector(N)`
    列宽，`app/embed/store.py::_validated_vector` 用同一个常量卡边界）。

    为什么在这里就拒：`dim` 来自 `config.yaml` 的 `embedding.dim`，而落库侧
    校验用的是模块常量。两者不一致时，**每一批都会先付费调完 embedding API，
    再在 `build_embedding_rows` 抛"维度必须是 1024"**——报错还指向"向量/模型
    换错了"，把排查方向带偏，且 `chunk_embeddings` 零写入。检索侧同样在
    `rag/vector.py` 才炸。放到启动期，错误在花第一分钱之前就出现。
    """
    if dim != EMBEDDING_DIM:
        raise ValueError(
            f"embedding.dim={dim} 与索引列宽 EMBEDDING_DIM={EMBEDDING_DIM} 不一致："
            f"chunk_embeddings.embedding 是 vector({EMBEDDING_DIM})，"
            "改维度需要新迁移与新索引，不能只改配置"
        )
    global _embedding
    _embedding = EmbeddingClient(
        base_url=base_url,
        api_key=api_key,
        model=model,
        dim=dim,
        timeout_s=timeout_s,
        batch_size=batch_size,
        max_retries=max_retries,
    )
    return _embedding


def get_embedding() -> EmbeddingClient:
    if _embedding is None:
        raise RuntimeError("向量化客户端尚未初始化，请先调用 init_embedding()")
    return _embedding


def get_embedding_or_none() -> EmbeddingClient | None:
    """取当前全局客户端，未初始化时返回 None（用于 lifespan 的 owner 判定）。"""
    return _embedding


def reset_embedding() -> None:
    global _embedding
    _embedding = None


__all__ = [
    "EMBEDDING_DIM",
    "EmbeddingClient",
    "EmbeddingResult",
    "get_embedding",
    "get_embedding_or_none",
    "init_embedding",
    "reset_embedding",
]
