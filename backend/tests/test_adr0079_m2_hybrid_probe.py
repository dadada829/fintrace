"""Opt-in local comparison of four ranks over the M2 SQL authorization boundary."""

import hashlib
import sys
from os import getenv
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import pytest
from sqlalchemy import text

from app.conversations.episode_store import _ELIGIBLE, EpisodeCandidate, EpisodeStore
from app.conversations.episodes import _HISTORY, _YEAR, EpisodeTopic, episode_query
from app.conversations.history import history_reference
from app.facts.metric_dict import by_code
from app.rag.models import Intent
from tests.test_adr0079_m2_lexical_probe import (
    _CHECKED_SCOPE,
    _DOCS,
    ROOT,
    _legal,
    _load,
    _seed,
    _write,
    conversation_factory,  # noqa: F401
    episode_schema,  # noqa: F401
    memory_schema,  # noqa: F401
)
from tests.test_adr0079_storage import _statement

_POOL = text(f"""
    WITH eligible AS MATERIALIZED ({_ELIGIBLE})
    SELECT * FROM eligible
    WHERE (CAST(:entity AS uuid) IS NULL OR entity_id=CAST(:entity AS uuid))
      AND (cardinality(CAST(:topics AS text[]))=0 OR topic=ANY(CAST(:topics AS text[])))
      AND (cardinality(CAST(:metrics AS text[]))=0
           OR metric_code=ANY(CAST(:metrics AS text[])))
      AND (CAST(:year AS integer) IS NULL
           OR extract(year FROM CAST(period->>'period_end' AS date))=CAST(:year AS integer))
    ORDER BY source_seq DESC, episode_id
""")  # noqa: S608 - static SQL fragments and bound inputs
_TOPICS = {
    EpisodeTopic.REVENUE: "收入",
    EpisodeTopic.EARNINGS: "盈利",
    EpisodeTopic.CASH_FLOW: "现金流",
    EpisodeTopic.BALANCE_SHEET: "资产负债",
    EpisodeTopic.RISK: "财务风险与收入质量",
}
_INTENTS = {Intent.FACT_QUERY: "事实查询", Intent.COMPUTE: "同比计算", Intent.DIAGNOSTIC: "诊断"}
_ARMS = ("lexical", "vector", "rrf", "rerank")


def _ms(start):
    return (perf_counter_ns() - start) / 1_000_000


def _passage(row):
    definition = by_code(row.metric_code) if row.metric_code else None
    metric = definition.name_cn if definition else ""
    return f"{row.period.period_end.year}年 {_TOPICS[row.topic]} {metric} {_INTENTS[row.intent]}"


def _semantic_text(question):
    normalized = question.strip().casefold()
    marker = _HISTORY.match(normalized)
    if marker is None:
        return None
    suffix = normalized[marker.end() :].strip(" ？?。！!")
    if (
        not suffix
        or suffix.startswith(("不", "未", "没", "别"))
        or any(word in suffix for word in ("季度", "半年", "不要", "不需要", "无需", "别查"))
        or history_reference(suffix) is not None
        or len(set(_YEAR.findall(suffix))) > 1
    ):
        return None
    return suffix


class LocalModels:
    def __init__(self, directory, limits):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        self.version = ort.__version__
        self.vectors = {}
        options = ort.SessionOptions()
        options.intra_op_num_threads = limits["intra_op_threads"]
        options.inter_op_num_threads = 1
        self.models = {}
        for name in ("embedding", "reranker"):
            tokenizer = Tokenizer.from_file(str(directory / f"{name}-tokenizer.json"))
            tokenizer.enable_padding()
            tokenizer.enable_truncation(max_length=limits["max_model_tokens"])
            session = ort.InferenceSession(
                str(directory / f"{name}.onnx"), options, providers=["CPUExecutionProvider"]
            )
            self.models[name] = tokenizer, session

    def _infer(self, name, inputs):
        tokenizer, session = self.models[name]
        encodings = tokenizer.encode_batch(inputs)
        attributes = {
            "input_ids": "ids",
            "attention_mask": "attention_mask",
            "token_type_ids": "type_ids",
        }
        feed = {
            item.name: self.np.asarray(
                [getattr(encoding, attributes[item.name]) for encoding in encodings],
                dtype=self.np.int64,
            )
            for item in session.get_inputs()
        }
        return session.run(None, feed)[0]

    def _encode(self, passages):
        embeddings = self._infer("embedding", passages)[:, 0, :]
        return embeddings / self.np.linalg.norm(embeddings, axis=1, keepdims=True)

    def vector_scores(self, question, passages):
        missing = sorted(set(passages) - self.vectors.keys())
        started = perf_counter_ns()
        if missing:
            self.vectors.update(zip(missing, self._encode(missing), strict=True))
        index_ms = _ms(started) if missing else 0
        query_vector = self._encode(["为这个句子生成表示以用于检索相关文章：" + question])[0]
        scores = [float(self.vectors[passage] @ query_vector) for passage in passages]
        return scores, len(missing), index_ms

    def rerank(self, question, passages):
        return (
            self._infer("reranker", [(question, passage) for passage in passages]).ravel().tolist()
        )


def _rank(rows, scores, minimum, limit):
    scored = zip(rows, scores, strict=True)
    ranked = sorted(scored, key=lambda pair: (-pair[1], -pair[0].source_seq))
    return [row for row, score in ranked if score >= minimum][:limit]


def _fuse(lexical, vector, limits):
    rows, scores = {}, {}
    for rank in (lexical, vector):
        for position, row in enumerate(rank, 1):
            seq = row.source_seq
            rows[seq] = row
            scores[seq] = scores.get(seq, 0) + 1 / (limits["rrf_k"] + position)
    return _rank(rows.values(), scores.values(), 0, limits["candidate_top_k"])


async def _probe(factory, session, case, corpus, models, limits):
    case_id, _, question, gold, *options = case
    knobs = options[0] if options else {}
    principal, scope = knobs.get("principal", "alice"), knobs.get("scope", "AB")
    legal = _legal(corpus, principal, scope)
    assert set(gold) <= legal, case_id
    entity = _DOCS[knobs["entity"]].entity_id if "entity" in knobs else None
    documents = _CHECKED_SCOPE[scope]
    started = perf_counter_ns()
    query = episode_query(question)
    semantic = _semantic_text(question)
    parse_ms = _ms(started)
    vector, fused, reranked = [], [], []
    pool, lexical = (), ()
    index_count = index_ms = pool_ms = embed_ms = rerank_ms = 0
    vector_scores, rerank_scores = [], []
    async with factory() as db:
        store = EpisodeStore(db, principal, session)
        started = perf_counter_ns()
        if query is not None:
            lexical = await store.search(query, documents, entity_id=entity)
        lexical_ms = _ms(started)
        scope_params = store._scope(documents)
        if semantic and scope_params is not None:
            assert query is not None
            started = perf_counter_ns()
            result = await db.execute(
                _POOL,
                {
                    **scope_params,
                    "entity": entity,
                    "topics": [topic.value for topic in query.topics],
                    "metrics": list(query.required_metrics),
                    "year": query.year,
                },
            )
            pool = tuple(EpisodeCandidate.from_row(row) for row in result.mappings())
            pool_ms = _ms(started)
    assert {row.source_seq for row in (*lexical, *pool)} <= legal, case_id
    if pool:
        started = perf_counter_ns()
        vector_scores, index_count, index_ms = models.vector_scores(
            semantic, [_passage(row) for row in pool]
        )
        vector = _rank(pool, vector_scores, limits["min_cosine"], limits["candidate_top_k"])
        embed_ms = _ms(started) - index_ms
    started = perf_counter_ns()
    if semantic:
        fused = _fuse(lexical, vector, limits)
    fuse_ms = _ms(started)
    if fused:
        assert {row.source_seq for row in fused} <= legal, case_id
        started = perf_counter_ns()
        rerank_scores = models.rerank(semantic, [_passage(row) for row in fused])
        reranked = _rank(fused, rerank_scores, limits["min_reranker_logit"], limits["output_top_k"])
        rerank_ms = _ms(started)
    return {
        "id": case_id,
        "gold": gold,
        "authorized": sorted(legal),
        "vector_pool": [row.source_seq for row in pool],
        "cosines": vector_scores,
        "reranker_logits": rerank_scores,
        "ranked": {
            arm: [row.source_seq for row in rank]
            for arm, rank in zip(_ARMS, (lexical, vector, fused, reranked), strict=True)
        },
        "ms": {
            "lexical": parse_ms + lexical_ms,
            "vector": parse_ms + pool_ms + embed_ms,
            "rrf": parse_ms + lexical_ms + pool_ms + embed_ms + fuse_ms,
            "rerank": parse_ms + lexical_ms + pool_ms + embed_ms + fuse_ms + rerank_ms,
            "indexing": index_ms,
        },
        "local_calls": {
            "query_embedding": int(bool(pool)),
            "reranker": int(bool(fused)),
            "candidate_embeddings": index_count,
        },
    }


def _summarize(receipts, arm, top_k):
    legal = [row for row in receipts if row["gold"]]
    negative = [row for row in receipts if not row["gold"]]
    recall = {
        row["id"]: len(set(row["gold"]) & set(row["ranked"][arm][:top_k])) / len(row["gold"])
        for row in legal
    }
    samples = sorted(row["ms"][arm] for row in receipts)
    return {
        "macro_recall_at_5": mean(recall.values()),
        "incomplete_gold_cases": [case for case, score in recall.items() if score < 1],
        "no_gold_injections": [row["id"] for row in negative if row["ranked"][arm]],
        "unauthorized_cases": [
            row["id"] for row in receipts if set(row["ranked"][arm]) - set(row["authorized"])
        ],
        "p50_ms": median(samples),
        "p95_ms": samples[(95 * len(samples) + 99) // 100 - 1],
    }


@pytest.mark.integration
@pytest.mark.skipif(not getenv("FINTRACE_ADR0079_M2_HYBRID"), reason="opt-in local hybrid probe")
async def test_m2_local_hybrid(episode_schema):  # noqa: F811
    output = ROOT / "docs/evaluation/answer/memory-v2/m2-hybrid-v1"
    results = Path(getenv("FINTRACE_ADR0079_M2_HYBRID", str(output)))
    assert not (results / "receipts.json").exists() and not (results / "report.json").exists()
    roster, seal = _load(output)
    models_dir = ROOT / "backend/var/adr0079-bge-local-v1"
    for name, digest in seal["model_files"].items():
        with (models_dir / name).open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == digest, name
    sys.path.insert(0, str(models_dir / "deps"))
    started = perf_counter_ns()
    models = LocalModels(models_dir, roster["limits"])
    startup_ms = _ms(started)
    factory, _ = episode_schema
    corpora = {corpus["id"]: corpus for corpus in roster["corpora"]}
    cases = roster["cases"]
    assert len({row[0] for row in cases}) == len(cases) == seal["case_count"]
    sessions = {key: await _seed(factory, corpus) for key, corpus in corpora.items()}
    receipts = [
        await _probe(factory, sessions[case[1]], case, corpora[case[1]], models, roster["limits"])
        for case in cases
    ]
    async with factory() as db:
        provider_calls = (
            await _statement(db, "SELECT count(*) FROM product_model_calls")
        ).scalar_one()
        pg_version = (await _statement(db, "SHOW server_version")).scalar_one()
    arms = {arm: _summarize(receipts, arm, roster["limits"]["output_top_k"]) for arm in _ARMS}
    report = {
        "candidate_sha256": seal["candidate_sha256"],
        "roster_sha256": seal["roster_sha256"],
        "cases": len(receipts),
        "legal_gold_cases": sum(bool(row["gold"]) for row in receipts),
        "no_gold_cases": sum(not row["gold"] for row in receipts),
        "arms": arms,
        "local_calls": {
            key: sum(row["local_calls"][key] for row in receipts)
            for key in receipts[0]["local_calls"]
        },
        "product_model_calls": provider_calls,
        "model_startup_ms": startup_ms,
        "total_indexing_ms": sum(row["ms"]["indexing"] for row in receipts),
        "onnxruntime": models.version,
        "postgresql": pg_version,
    }
    _write(results / "receipts.json", receipts)
    _write(results / "report.json", report)
    assert provider_calls == 0
    assert all(not arm["unauthorized_cases"] for arm in arms.values())
