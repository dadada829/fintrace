"""冻结真实请求的费用/次数边界及丢失输入、失败后不发布成绩。"""

import json
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.errors import RerankUnavailableError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_hybrid_chain_run as chain  # noqa: E402

PLAN = chain.ROOT / "docs/evaluation/p3/hybrid-lexical-followup-v1/chain-preflight/report.json"


def inputs():
    plan = json.loads(PLAN.read_bytes())
    budget = {
        "preflight_sha256": chain.file_sha(PLAN),
        "authorized_to_execute": True,
        "currency": "CNY",
        "total_fee_cap": "1",
        "max_retries": 0,
        "max_embedding_calls": 45,
        "max_rerank_calls": 120,
    }
    return plan, budget


def frozen_inputs():
    plan, _ = inputs()
    plan["budget"]["embedding"]["dim"] = 2
    frozen = {
        "model": chain.FREE_MODEL,
        "dim": 2,
        "records": {
            r["request_sha256"]: {"body": r["body"], "vector": [0.125, 0.25]}
            for r in plan["embedding_requests"]
        },
    }
    return plan, frozen


def test_real_60_request_plan_has_45_exact_queries_and_passes_user_call_caps():
    plan, budget = inputs()
    chain.validate_plan(plan, budget, chain.file_sha(PLAN))
    assert len(plan["requests"]) == 60
    assert len(plan["embedding_requests"]) == 45
    assert sum(r["input_utf8_bytes"] for r in plan["embedding_requests"]) == 3855


@pytest.mark.parametrize(
    "field,value",
    [
        ("authorized_to_execute", False),
        ("total_fee_cap", "nan"),
        ("total_fee_cap", "2"),
        ("total_fee_cap", "-1"),
        ("max_retries", 1),
        ("max_embedding_calls", 44),
        ("max_rerank_calls", 119),
        ("preflight_sha256", "different"),
    ],
)
def test_budget_or_binding_cannot_be_silently_expanded(field, value):
    plan, budget = inputs()
    budget[field] = value
    with pytest.raises(ValueError):
        chain.validate_plan(plan, budget, chain.file_sha(PLAN))


def test_free_embedding_never_substitutes_a_pro_or_different_endpoint():
    plan, budget = inputs()
    plan["embedding_requests"][0]["body"]["model"] = "Pro/BAAI/bge-m3"
    with pytest.raises(ValueError, match="body_invalid"):
        chain.validate_plan(plan, budget, chain.file_sha(PLAN))
    plan, budget = inputs()
    plan["budget"]["embedding"]["endpoint_sha256"] = "other"
    with pytest.raises(ValueError):
        chain.validate_plan(plan, budget, chain.file_sha(PLAN))


@pytest.mark.parametrize("vector", [[0, 0], [float("nan"), 1], [1], [True, 1]])
def test_invalid_vectors_cannot_enter_a_frozen_replay(vector):
    plan, frozen = frozen_inputs()
    next(iter(frozen["records"].values()))["vector"] = vector
    with pytest.raises(ValueError, match="vector_invalid"):
        chain.FrozenEmbedding(frozen, plan)


async def test_frozen_vectors_are_exact_query_bound_copies_and_missing_is_observable():
    plan, frozen = frozen_inputs()
    embedding = chain.FrozenEmbedding(frozen, plan)
    query = plan["embedding_requests"][0]["body"]["input"][0]
    vector = await embedding.embed_query(query)
    vector[0] = 999
    assert await embedding.embed_query(query) == [0.125, 0.25]
    with pytest.raises(ValueError, match="request_missing"):
        await embedding.embed_query(query + " changed")
    assert len(embedding.missing) == 1
    frozen["records"].pop(next(iter(frozen["records"])))
    with pytest.raises(ValueError):
        chain.FrozenEmbedding(frozen, plan)


async def test_embedding_failure_counts_attempt_and_never_retries(tmp_path):
    class Client:
        calls = 0

        async def embed_texts(self, texts):
            self.calls += 1
            raise TimeoutError("fixture timeout")

    client, attempts = Client(), []
    plan, _ = inputs()
    with pytest.raises(TimeoutError):
        await chain.capture(client, plan, tmp_path, attempts)
    assert client.calls == len(attempts) == 1
    assert not (tmp_path / "frozen.json").exists()


async def test_failure_capture_keeps_actual_rerank_body_and_raises_production_error():
    client = chain.CaptureUnavailable("Qwen/Qwen3-Reranker-8B")
    plan, _ = inputs()
    query = plan["embedding_requests"][0]["body"]["input"][0]
    with pytest.raises(RerankUnavailableError):
        await client.rerank(query, [query], top_n=1)
    body = client.calls[0]["body"]
    assert body == {
        "model": client.model,
        "query": query,
        "documents": [query],
        "return_documents": False,
        "top_n": 1,
    }
    assert client.calls[0]["request_sha256"] == chain.canonical_sha256(body)


def test_after_guard_failure_cannot_publish_chain_metrics(tmp_path, monkeypatch):
    plan, budget = inputs()
    preflight, approval, frozen = (
        tmp_path / name for name in ("preflight.json", "budget.json", "frozen.json")
    )
    preflight.write_text(json.dumps(plan))
    budget["preflight_sha256"] = chain.file_sha(preflight)
    approval.write_text(json.dumps(budget))
    frozen.write_text(json.dumps({"preflight_sha256": chain.file_sha(preflight)}))
    monkeypatch.setattr(chain, "FrozenEmbedding", lambda *a: object())
    monkeypatch.setattr(
        chain,
        "registration",
        lambda *a: {"candidate_sha256": "a" * 64, "corpus_sha256": plan["corpus_sha256"]},
    )

    @contextmanager
    def fail_after(*a, **k):
        yield SimpleNamespace(receipt=None)
        raise ValueError("live_corpus_or_environment_changed")

    async def intermediate(*a):
        return {"normal_rerank_requests": 1, "arms": {"candidate": {"quality": 1}}}

    monkeypatch.setattr(chain, "corpus_guard", fail_after)
    monkeypatch.setattr(chain, "run_failure", intermediate)
    output = tmp_path / "output"
    args = [
        "rerank-failed",
        "--preflight",
        str(preflight),
        "--budget",
        str(approval),
        "--frozen",
        str(frozen),
        "--manifest",
        "m",
        "--binding",
        "b",
        "--parameters",
        "p",
        "--output",
        str(output),
    ]
    assert chain.main(args) == 2
    report = json.loads((output / "report.json").read_bytes())
    assert report["status"] == "blocked"
    assert "chains" not in report
    assert report["external_model_calls"] == 0
