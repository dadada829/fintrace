"""LLM 统一调用层。

P0 阶段只实现"配置就绪判定 + 可选探活"，不实现真正的推理调用 —— 推理调用
需要配合结构化输出校验、重试、token 计量一起做，属于 P2/P3 的范畴。这里先把
"模型是否可用"这一件事做成可被 /readyz 消费的检查项，避免 P0 就引入还未定型
的调用协议。

一个刻意的默认值：probe_on_ready 默认 False。理由是本地开发与 CI 不应该依赖
外网可达；"配置齐全"已经能覆盖 90% 的启动期误配（漏填 key / 地址写错）。
需要真实探活时在 config.yaml 打开 llm.probe_on_ready。
"""

from __future__ import annotations

from app.observability.logging import get_logger
from app.observability.redaction import redact_text
from app.utils.http_pool import SharedHttpClient

_logger = get_logger("fintrace.llm")


class LLMClient:
    """OpenAI Compatible 客户端（P0：仅健康检查能力）。"""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_s: float = 60.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        # 连接池按需创建、跨调用复用（O-11 第 2 步）：探活此前每次新建 client。
        self._http = SharedHttpClient(timeout_s=timeout_s)

    @property
    def model(self) -> str:
        return self._model

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def configured(self) -> bool:
        return bool(self._api_key) and bool(self._base_url)

    def _headers(self) -> dict[str, str]:
        # 调用方（health）已经先判过 configured；这里再做一次显式检查而不是
        # assert：生产代码里的 assert 会被 `python -O` 剥掉，剥掉之后就会
        # 静默发出一个没有鉴权头的请求，"探活失败"的原因会变得难以解释。
        api_key = self._api_key
        if not api_key:
            raise RuntimeError("LLM 未配置 api_key，无法构造鉴权头")
        return {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}

    async def health(self, *, probe: bool = False) -> tuple[bool, str]:
        """返回 (是否可用, 说明)。不抛异常，由调用方决定如何记录。"""
        if not self.configured:
            return False, "未配置：缺少 api_key 或 base_url"

        if not probe:
            return True, "配置就绪（未开启探活）"

        url = f"{self._base_url}/models"
        try:
            client = await self._http.get()
            response = await client.get(url, headers=self._headers())
        except Exception as exc:
            # 探活失败的原因可能是网络、DNS、证书、鉴权。这里只回传异常类型
            # 与脱敏后的描述，避免把 base_url 里的内网信息或 key 带进日志。
            return False, f"探活失败：{type(exc).__name__} {redact_text(str(exc))}"

        if response.status_code == 200:
            return True, "探活成功"
        if response.status_code in (401, 403):
            return False, f"鉴权失败（HTTP {response.status_code}）"
        return False, f"探活返回异常状态 HTTP {response.status_code}"

    async def close(self) -> None:
        """释放共享连接池（幂等）。由应用 lifespan 在关闭时调用。"""
        await self._http.aclose()


_client: LLMClient | None = None


def init_llm(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    timeout_s: float = 60.0,
) -> LLMClient:
    global _client
    _client = LLMClient(base_url=base_url, api_key=api_key, model=model, timeout_s=timeout_s)
    return _client


def get_llm() -> LLMClient:
    if _client is None:
        raise RuntimeError("LLM 客户端尚未初始化，请先调用 init_llm()")
    return _client


def get_llm_or_none() -> LLMClient | None:
    """取当前全局客户端，未初始化时返回 None（用于 lifespan 的 owner 判定）。"""
    return _client


def reset_llm() -> None:
    global _client
    _client = None


__all__: list[str] = ["LLMClient", "get_llm", "get_llm_or_none", "init_llm", "reset_llm"]
