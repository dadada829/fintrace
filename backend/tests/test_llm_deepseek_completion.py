"""真实 DeepSeek 现金流调用的 8192 思考 token 截断回归。"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from unittest import mock

import httpx
import pytest

import app.llm.client as llm_client_module
from app.errors import LLMError, LLMUnavailableError
from app.llm.client import LLMClient
from app.utils.http_pool import SharedHttpClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_llm_live_acceptance import acceptance_checks  # noqa: E402


def failure():
    return json.loads((ROOT / "docs/reviews/p2-development-v1/live-llm-failure.json").read_bytes())


async def test_official_deepseek_disables_thinking_in_primary_and_fallback_with_model_snapshot():
    captured = failure()["http_calls"]
    sent = []
    client = LLMClient(
        base_url="https://api.deepseek.com", api_key="fixture-key", model="deepseek-flash"
    )

    def handle(request):
        body = json.loads(request.content)
        sent.append(body)
        assert body["model"] == "deepseek-flash"
        assert body["thinking"] == {"type": "disabled"}
        assert body["max_tokens"] == 8192
        if len(sent) == 1:
            client.reconfigure(model="changed-during-request", timeout_s=1)
            return httpx.Response(captured[0]["status_code"], json=captured[0]["response"])
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
        )

    client._http = SharedHttpClient(timeout_s=1, transport=httpx.MockTransport(handle))
    try:
        result = await client.structured_completion(prompt="JSON", schema={"type": "object"})
        assert result == "{}" and len(sent) == 2
    finally:
        await client.close()


@pytest.mark.parametrize(
    "base_url,model,options",
    [
        ("https://api.deepseek.com/v1", "deepseek-v4-pro", {"thinking": {"type": "disabled"}}),
        ("https://third-party.invalid/v1", "deepseek-flash", {}),
        ("https://api.deepseek.com.third-party.invalid", "deepseek-flash", {}),
        ("https://api.deepseek.com", "unknown-alias", {}),
        ("https://third-party.invalid/v1", "qwen3", {"enable_thinking": False}),
    ],
)
async def test_provider_options_do_not_leak_to_unknown_hosts_or_model_aliases(
    base_url, model, options
):
    def handle(request):
        body = json.loads(request.content)
        assert {k: body[k] for k in ("thinking", "enable_thinking") if k in body} == options
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
        )

    client = LLMClient(base_url=base_url, api_key="fixture-key", model=model)
    client._http = SharedHttpClient(timeout_s=1, transport=httpx.MockTransport(handle))
    try:
        await client.structured_completion(prompt="JSON", schema={"type": "object"})
    finally:
        await client.close()


async def test_real_truncated_cashflow_response_still_fails_after_provider_fix():
    captured = failure()["http_calls"]
    response = captured[-1]["response"]
    assert response["usage"]["completion_tokens"] == 8192
    assert response["choices"][0]["finish_reason"] == "length"
    client = LLMClient(
        base_url="https://api.deepseek.com", api_key="fixture-key", model="deepseek-flash"
    )
    client._http = SharedHttpClient(
        timeout_s=1, transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response))
    )
    try:
        with pytest.raises(ValueError, match="未完整结束：length"):
            await client.structured_completion(prompt="JSON", schema={"type": "object"})
    finally:
        await client.close()


def test_completed_response_with_zero_grounded_cashflow_cannot_pass_acceptance():
    result = json.loads((ROOT / "docs/reviews/p2-llm-v1/coordinates-failure.json").read_bytes())
    checks = acceptance_checks(result)
    assert checks["model_batches_completed"]
    assert not checks["every_selected_table_has_grounded_fact"]
    assert not all(checks.values())


def test_real_llm_evidence_bytes_remain_frozen():
    directory = ROOT / "docs/reviews/p2-llm-v1"
    for record in json.loads((directory / "ledger.json").read_bytes()):
        assert (
            hashlib.sha256((directory / record["file"]).read_bytes()).hexdigest()
            == record["sha256"]
        )
    result = json.loads((directory / "indexed-success.json").read_bytes())
    assert all(acceptance_checks(result).values())


class TestLlmClientErrorSurfaces:
    """LLM 客户端的失败出口必须走 AppError 体系，不能是裸 httpx/KeyError。

    裸异常会绕过 `app/api/middleware/errors.py`：响应体既不是信封、也不带
    trace_id。`LLMError` / `LLMUnavailableError` 两个码早就定义好了，却在这条
    路径上从未被用过（embed / rerank 客户端都有对应分级，只有 llm 没有）。
    """

    @staticmethod
    def _client(handle) -> LLMClient:
        """注入桩 transport（LLMClient 不像另两个客户端那样暴露 transport 入参）。

        用 monkeypatch 而不是直接赋值：`SharedHttpClient` 在模块里是个类对象，
        直接替换会让 mypy 报 "Cannot assign to a type"。
        """
        transport = httpx.MockTransport(handle)
        original = llm_client_module.SharedHttpClient

        def _patched(**kwargs):
            return original(transport=transport, **kwargs)

        with mock.patch.object(llm_client_module, "SharedHttpClient", _patched):
            return LLMClient(base_url="https://x.invalid", api_key="k", model="m")

    def test_5xx_maps_to_retryable_llm_unavailable(self):
        client = self._client(lambda _r: httpx.Response(503, json={"error": "overloaded"}))
        with pytest.raises(LLMUnavailableError) as excinfo:
            asyncio.run(client.structured_completion(prompt="p", schema={"type": "object"}))
        assert excinfo.value.retryable is True
        assert excinfo.value.details["status"] == 503

    def test_4xx_maps_to_non_retryable_llm_error(self):
        client = self._client(
            lambda _r: httpx.Response(400, json={"error": {"message": "bad request"}})
        )
        with pytest.raises(LLMError) as excinfo:
            asyncio.run(client.structured_completion(prompt="p", schema={"type": "object"}))
        assert excinfo.value.retryable is False

    def test_missing_choices_is_llm_error_not_keyerror(self):
        client = self._client(lambda _r: httpx.Response(200, json={"unexpected": True}))
        with pytest.raises(LLMError, match="choices"):
            asyncio.run(client.structured_completion(prompt="p", schema={"type": "object"}))

    def test_400_with_array_body_does_not_raise_attribute_error(self):
        """错误体是 JSON 数组时 `.get` 不存在——以前只捕 ValueError，AttributeError 会逃逸。"""
        client = self._client(lambda _r: httpx.Response(400, json=["not", "a", "dict"]))
        # 不该抛 AttributeError；回退后仍是 4xx → LLMError
        with pytest.raises(LLMError):
            asyncio.run(client.structured_completion(prompt="p", schema={"type": "object"}))
