"""真实 DeepSeek 现金流调用的 8192 思考 token 截断回归。"""

import hashlib
import json
import sys
from pathlib import Path

import httpx
import pytest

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
