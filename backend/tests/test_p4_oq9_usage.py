"""OQ9 冻结协议与通用客户端发送入口的零付费回归。"""

from decimal import Decimal

import httpx
import pytest
from pydantic import ValidationError

from app.embed.client import EmbeddingClient
from app.rerank.client import RerankClient
from app.runs.usage import ProviderProfile, UsageError, receipt_json


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), "\x00", "\ud800"])
def test_receipt_json_rejects_values_that_cannot_be_persisted(invalid):
    with pytest.raises(UsageError):
        receipt_json({"nested": [invalid]})


def test_receipt_json_preserves_finite_vector_and_score_values():
    assert receipt_json({"score": 0.7, "vector": [1.0, 0.0]}) == '{"score":0.7,"vector":[1.0,0.0]}'


def profile(**changes):
    return ProviderProfile.model_validate(
        {
            "provider": "local-test",
            "base_url": "http://127.0.0.1:17891/v1",
            "kind": "embedding",
            "model": "fixture",
            "usage_schema": "embedding-usage-v1",
            "tokens_per_input": 10,
            "verified": True,
            "test_only": True,
            "evidence_url": "fixture://provider-contract-v1",
            "evidence_sha256": "0" * 64,
            **changes,
        }
    )


@pytest.mark.parametrize("value", [None, True, -1, 1.5, "1", float("nan"), float("inf")])
def test_usage_does_not_convert_invalid_or_missing_tokens_to_zero(value):
    with pytest.raises(UsageError):
        profile().usage({"usage": {"prompt_tokens": value}})


def test_embedding_explicit_zero_is_valid_and_missing_is_not():
    assert profile().usage({"usage": {"prompt_tokens": 0}}).amount == Decimal(0)
    for payload in ({}, {"usage": {}}, {"usage": None}):
        with pytest.raises(UsageError):
            profile().usage(payload)


def test_embedding_total_and_inapplicable_generation_are_verified():
    for usage in (
        {"prompt_tokens": 2, "completion_tokens": 1},
        {"prompt_tokens": 2, "total_tokens": 3},
    ):
        with pytest.raises(UsageError):
            profile().usage({"usage": usage})
    usage = profile().usage({"usage": {"prompt_tokens": 2, "total_tokens": 2}})
    assert usage.amount == Decimal(2)
    assert usage.detail["completion_tokens"] == 0
    assert usage.detail["reasoning_tokens"] is None


@pytest.mark.parametrize("included,expected", [(True, 12), (False, 15)])
def test_reasoning_containment_prevents_double_counting(included, expected):
    config = profile(usage_schema="completion-usage-v1", reasoning_in_completion=included)
    usage = config.usage(
        {
            "usage": {
                "prompt_tokens": 7,
                "completion_tokens": 5,
                "completion_tokens_details": {"reasoning_tokens": 3},
                "total_tokens": expected,
            }
        }
    )
    assert usage.amount == Decimal(expected)
    assert usage.detail["reasoning_tokens"] == 3


@pytest.mark.parametrize(
    "included,usage",
    [
        (False, {"prompt_tokens": 2, "completion_tokens": 3}),
        (True, {"prompt_tokens": 2, "completion_tokens": 3, "reasoning_tokens": 4}),
    ],
)
def test_missing_or_impossible_reasoning_is_rejected(included, usage):
    with pytest.raises(UsageError):
        profile(usage_schema="completion-usage-v1", reasoning_in_completion=included).usage(
            {"usage": usage}
        )


def test_rerank_actual_tokens_are_not_replaced_by_billed_units():
    config = profile(kind="rerank", usage_schema="rerank-meta-v1")
    usage = config.usage(
        {
            "meta": {
                "tokens": {"input_tokens": 20, "output_tokens": 1, "image_tokens": 0},
                "billed_units": {"input_tokens": 3, "output_tokens": 0},
            }
        }
    )
    assert usage.amount == Decimal(21)
    with pytest.raises(UsageError):
        config.usage({"meta": {"billed_units": {"input_tokens": 20}}})


@pytest.mark.parametrize(
    "changes",
    [
        {"base_url": "http://api.example.com/v1", "test_only": False},
        {"base_url": "https://user:secret@example.com/v1", "test_only": False},
        {"base_url": "https://example.com/v1?api_key=x", "test_only": False},
        {"base_url": "https://example.com/v1/", "test_only": False},
        {"base_url": "https://example.com/v1", "test_only": True},
        {"tokens_per_input": True},
        {"tokens_per_input": -1},
        {"max_attempts": 0},
    ],
)
def test_invalid_profile_is_rejected(changes):
    with pytest.raises(ValidationError):
        profile(**changes)


@pytest.mark.parametrize(
    "body",
    [
        {"model": "other", "input": ["a"]},
        {"model": "fixture", "input": []},
        {"model": "fixture", "input": [""]},
        {"model": "fixture", "input": [1]},
        {"model": "fixture", "input": ["a", "b", "c"]},
        {"model": "fixture", "input": ["abcdef"]},
    ],
)
def test_bound_rejects_unverified_inputs_without_truncation(body):
    config = profile(max_inputs=2, max_input_bytes=5)
    with pytest.raises(UsageError):
        config.bound(config.endpoint, body)


def test_bound_uses_verified_provider_limit_instead_of_character_estimate():
    config = profile()
    assert config.bound(config.endpoint, {"model": "fixture", "input": ["a", "四"]}) == 20
    with pytest.raises(UsageError):
        profile(verified=False).bound(config.endpoint, {"model": "fixture", "input": ["a"]})
    with pytest.raises(UsageError):
        config.bound("https://other.example/embeddings", {"model": "fixture", "input": ["a"]})
    assert profile().fingerprint == config.fingerprint
    assert profile(max_attempts=2).fingerprint != config.fingerprint


class RecordingSender:
    def __init__(self):
        self.bindings = []
        self.sends = []

    def bind(self, url, body):
        slot = len(self.bindings)
        self.bindings.append((url, body))

        async def send(client, *, headers):
            self.sends.append(slot)
            return await client.post(url, headers=dict(headers), json=dict(body))

        return send


async def test_embedding_bindings_distinguish_batches_and_reuse_retry_identity():
    sender = RecordingSender()
    calls = 0

    def respond(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"message": "retry"})
        return httpx.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": [1.0, 0.0]}],
                "usage": {"prompt_tokens": 1},
            },
        )

    client = EmbeddingClient(
        base_url="http://fixture",
        api_key="fixture",
        model="fixture",
        dim=2,
        batch_size=1,
        max_retries=1,
        backoff_base_s=0,
        transport=httpx.MockTransport(respond),
        request_sender=sender,
    )
    try:
        result = await client.embed_texts(["same", "same"])
    finally:
        await client.close()
    assert len(sender.bindings) == 2
    assert sender.sends == [0, 0, 1]
    assert result.vectors == [[1.0, 0.0], [1.0, 0.0]]
    assert result.retries == 1


async def test_rerank_retry_uses_same_binding_and_ordinary_results():
    sender = RecordingSender()
    calls = 0

    def respond(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"message": "retry"})
        return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.5}]})

    client = RerankClient(
        base_url="http://fixture",
        api_key="fixture",
        model="fixture",
        max_retries=1,
        backoff_base_s=0,
        transport=httpx.MockTransport(respond),
        request_sender=sender,
    )
    try:
        result = await client.rerank("q", ["doc"])
    finally:
        await client.close()
    assert len(sender.bindings) == 1
    assert sender.sends == [0, 0]
    assert [(item.index, item.score) for item in result] == [(0, 0.5)]
