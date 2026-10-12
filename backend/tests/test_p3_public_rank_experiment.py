"""原生 PostgreSQL 与既有真实来源 golden 固定公开排名、分母和观察器行为。"""

from __future__ import annotations

import asyncio
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_adopted_protocol import load_adopted  # noqa: E402
from scripts.p3_bm25_rank import query_lexemes  # noqa: E402
from scripts.p3_evidence_match import MatchCandidate, SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import load_gold  # noqa: E402
from scripts.p3_public_rank_experiment import (  # noqa: E402
    choose_parameter,
    delivery_sequence,
    grid_parameters,
    percentile,
)
from scripts.p3_rank_metrics import aggregate, ranked_metrics  # noqa: E402
from scripts.p3_retrieval_trace import (  # noqa: E402
    RetrievalTrace,
    activate,
    observe_production,
    observed,
)

FIXTURES = ROOT / "backend/tests/fixtures/p3"


@pytest.fixture
def real():
    gold, _ = load_gold(
        FIXTURES / "public-gold-v2.json",
        FIXTURES / "public-gold-v2.access.json",
        operator="engineer",
    )
    catalog = SourceCatalog.model_validate_json((FIXTURES / "match-source-v1.json").read_bytes())
    raw = json.loads((FIXTURES / "match-candidates-v1.json").read_bytes())
    case = next(c for c in gold.cases if c.gold_id == "public-aapl-narrative")
    candidates = [MatchCandidate.model_validate(c) for c in raw[case.gold_id]]
    return case, catalog, candidates


def test_native_pg16_decoder_preserves_whitespace_and_numeric_tokens():
    fixture = json.loads((FIXTURES / "tsquery-native-v1.json").read_bytes())
    for row in fixture["rows"]:
        assert query_lexemes(bytes.fromhex(row["native_hex"])) == row["lexemes"]
    assert " " in fixture["rows"][1]["lexemes"]
    assert query_lexemes(b"\0\0\0\0") == []


@pytest.mark.parametrize(
    "binary",
    [
        b"",
        b"\0\0\0\1",
        b"\0\0\0\1\2\1",
        b"\0\0\0\1\1\0\1x\0",
        b"\0\0\0\0trailing",
        b"\0\0\0\2\1\0\0x\0\1\0\0y\0",
    ],
)
def test_native_decoder_refuses_unregistered_or_invalid_tree(binary):
    with pytest.raises(ValueError):
        query_lexemes(binary)


def test_failures_and_duplicate_sources_keep_original_rank(real):
    case, catalog, candidates = real
    c = candidates[0]
    row = ranked_metrics([None, c, c], [c], case=case, catalog=catalog, k=8)
    assert row["complete"] and row["recall"] == 1
    assert row["mrr"] == 0.5
    assert row["dcg"] == 3 / math.log2(3)
    assert row["idcg"] == 3
    assert row["ndcg"] == pytest.approx(1 / math.log2(3), abs=1e-15)
    assert row["ideal_unique_source_units"] == 1


def test_idcg_not_derived_from_returned_topk_and_zero_keeps_denominator(real):
    case, catalog, candidates = real
    miss = ranked_metrics([None], candidates, case=case, catalog=catalog, k=8)
    assert miss["idcg"] > 0 and miss["ndcg"] == 0 and not miss["complete"]
    zero = ranked_metrics([], [], case=case, catalog=catalog, k=8)
    hit = ranked_metrics(candidates, candidates, case=case, catalog=catalog, k=8)
    summary = aggregate([zero, hit])
    assert summary["cases"] == 2 and summary["complete"] == 0.5
    assert summary["macro_recall"] == 0.5 and summary["zero_idcg_cases"] == 1
    with pytest.raises(ValueError, match="missing_from_frozen"):
        ranked_metrics(candidates, [], case=case, catalog=catalog, k=8)


def test_registered_grid_sizes_tie_break_and_nearest_rank():
    gates = load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v1/gates.json")
    from app.rag.vector import EvidenceSpace

    assert len(grid_parameters(gates, EvidenceSpace.NARRATIVE)) == 16
    assert len(grid_parameters(gates, EvidenceSpace.TABLE)) == 9
    a = {
        "parameters": {"k1": 0.8, "b": 0.4},
        "metrics": {"complete": 0.5, "macro_recall": 0.8, "macro_mrr": 0.4, "zero_idcg_cases": 0},
    }
    b = {**a, "parameters": {"k1": 1.2, "b": 0.6}}
    assert choose_parameter([a, b]) == a
    assert percentile(list(range(1, 101)), 0.95) == 95
    assert percentile([8, 2, 5], 0.5) == 5
    assert percentile([], 0.95) is None


def test_actual_delivery_distractors_are_zero_at_original_rank():
    from scripts.p3_public_preaccept import ActualAdapter

    data = json.loads((FIXTURES / "rank-delivery-real-v1.json").read_bytes())
    # 离线重放实际输出与实际身份元数据，不构造已校验数据库上下文。
    adapter = object.__new__(ActualAdapter)
    adapter.catalog = SourceCatalog.model_validate(data["catalog"])
    adapter.documents = data["documents"]
    adapter.parser_version = data["parser_version"]
    adapter.relocated = data["relocated"]
    missing = [i for i in data["items"] if not adapter.references(i)]
    assert missing  # 真实错误触发条件：合法交付中含非注册来源干扰项。
    with pytest.raises(ValueError, match="no_returned_original"):
        adapter.candidate(missing[0])
    delivered, misses = delivery_sequence(data["items"], adapter)
    assert len(delivered) == 10 and len(misses) == len(missing)
    assert all(delivered[i["final_rank"] - 1] is None for i in missing)
    assert any(x is not None for x in delivered)
    with pytest.raises(ValueError, match="delivery_rank_duplicate"):
        delivery_sequence([missing[0], missing[0]], adapter)


async def test_observer_returns_unchanged_and_restores_on_exception():
    from app.rag import fanout

    original = fanout.retrieve_lexical_channel
    with pytest.raises(RuntimeError), observe_production(lambda: None):
        assert fanout.retrieve_lexical_channel is not original
        raise RuntimeError("test")
    assert fanout.retrieve_lexical_channel is original
    value = object()

    async def function():
        return value

    trace = RetrievalTrace()
    with activate(trace):
        assert await observed(function, "native")() is value
    assert len(trace.events) == 1 and trace.events[0]["elapsed_ms"] >= 0


async def test_observer_contexts_isolate_concurrent_calls_and_record_cancellation():
    async def work():
        await asyncio.sleep(0)

    traces = [RetrievalTrace(), RetrievalTrace()]

    async def run(trace):
        with activate(trace):
            await observed(work, "concurrent")()

    await asyncio.gather(*(run(t) for t in traces))
    assert [len(t.events) for t in traces] == [1, 1]

    async def cancelled():
        raise asyncio.CancelledError

    trace = RetrievalTrace()
    with activate(trace), pytest.raises(asyncio.CancelledError):
        await observed(cancelled, "cancel")()
    assert trace.events[0]["error_type"] == "CancelledError"
