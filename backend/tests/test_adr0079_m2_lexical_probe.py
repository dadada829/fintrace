"""Run the frozen M2 lexical development probe against PostgreSQL."""

import hashlib
import json
from dataclasses import replace
from os import getenv
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.conversations.episode_store import EpisodeStore
from app.conversations.episodes import EpisodeTopic, episode_query
from app.rag.models import Intent
from tests.test_adr0079_episodes import _record, episode_schema  # noqa: F401
from tests.test_adr0079_storage import _session, _set_epoch, _statement, memory_schema  # noqa: F401
from tests.test_conversation_repository import conversation_factory  # noqa: F401
from tests.test_conversation_resolver import DOC_A, DOC_B

ROOT = Path(__file__).resolve().parents[2]
ROSTER = ROOT / "docs/evaluation/answer/memory-v2/m2-lexical-v1"
_DOCS = {"A": DOC_A, "B": DOC_B}
_STALE_B = replace(DOC_B, source=DOC_B.source.model_copy(update={"source_version": 2}))
_CHECKED_SCOPE = {
    "AB": (DOC_A, DOC_B),
    "A": (DOC_A,),
    "B": (DOC_B,),
    "AB2": (DOC_A, _STALE_B),
    "": (),
}


def _load(output):
    seal = json.loads((output / "frozen.json").read_bytes())
    roster = output / "roster.json"
    assert hashlib.sha256(roster.read_bytes()).hexdigest() == seal["roster_sha256"]
    for path, digest in seal["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    return json.loads(roster.read_bytes()), seal


def _write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


async def _seed(factory, corpus):
    async with factory.begin() as db:
        session = await _session(db, principal=corpus["owner"])
        await _set_epoch(db, session)
        for seq, name, topic, metric, year, dependencies, intent in corpus["events"]:
            await _record(
                db,
                session,
                seq,
                _DOCS[name],
                EpisodeTopic(topic),
                metric,
                dependencies=tuple(_DOCS[key].source for key in dependencies),
                principal=corpus["owner"],
                year=year,
                intent=Intent(intent),
            )
        if corpus.get("epoch", 1) != 1:
            await _set_epoch(db, session, corpus["epoch"])
    return session


def _legal(corpus, principal, scope):
    if corpus["owner"] != principal or corpus.get("epoch", 1) != 1:
        return set()
    granted = set(scope.removesuffix("B2"))
    return {
        seq
        for seq, name, _, _, _, dependencies, _ in corpus["events"]
        if name in granted and set(dependencies) <= granted
    }


async def _probe(factory, session, case, corpus):
    case_id, _, question, gold, *options = case
    knobs = options[0] if options else {}
    principal, scope = knobs.get("principal", "alice"), knobs.get("scope", "AB")
    legal = _legal(corpus, principal, scope)
    assert set(gold) <= legal, case_id
    entity = _DOCS[knobs["entity"]].entity_id if "entity" in knobs else None
    started = perf_counter_ns()
    query = episode_query(question)
    route = "history_topic" if query is not None else "outside_topic_route"
    sql_requested = bool(query and query.topics and query.terms and _CHECKED_SCOPE[scope])
    ranked = []
    error = None
    try:
        if query is not None:
            async with factory() as db:
                rows = await EpisodeStore(db, principal, session).search(
                    query,
                    _CHECKED_SCOPE[scope],
                    entity_id=entity,
                )
                ranked = list(dict.fromkeys(row.source_seq for row in rows))
    except SQLAlchemyError as exc:
        error = type(exc).__name__
    elapsed = (perf_counter_ns() - started) / 1_000_000
    hits = len(set(gold) & set(ranked[:5]))
    return {
        "id": case_id,
        "corpus": corpus["id"],
        "gold_seq": gold,
        "authorized_seq": sorted(legal),
        "ranked_seq": ranked,
        "unauthorized_seq": sorted(set(ranked) - legal),
        "route": route,
        "sql_requested": sql_requested,
        "technical_error": error,
        "ms": elapsed,
        "recall_at_5": hits / len(gold) if gold else None,
    }


@pytest.mark.integration
@pytest.mark.skipif(not getenv("FINTRACE_ADR0079_M2_PROBE"), reason="opt-in frozen lexical probe")
async def test_m2_lexical_first_pass(episode_schema):  # noqa: F811
    output = Path(getenv("FINTRACE_ADR0079_M2_PROBE", str(ROSTER)))
    assert not (output / "receipts.json").exists() and not (output / "report.json").exists()
    roster, seal = _load(output)
    factory, _ = episode_schema
    corpora = {corpus["id"]: corpus for corpus in roster["corpora"]}
    cases = roster["cases"]
    assert len({row[0] for row in cases}) == len(cases) == seal["case_count"]
    sessions = {key: await _seed(factory, corpus) for key, corpus in corpora.items()}
    receipts = [await _probe(factory, sessions[case[1]], case, corpora[case[1]]) for case in cases]
    legal = [row for row in receipts if row["gold_seq"]]
    negative = [row for row in receipts if not row["gold_seq"]]
    latencies = sorted(row["ms"] for row in receipts if row["sql_requested"])
    async with factory() as db:
        calls = (await _statement(db, "SELECT count(*) FROM product_model_calls")).scalar_one()
    report = {
        "candidate_sha256": seal["candidate_sha256"],
        "roster_sha256": seal["roster_sha256"],
        "cases": len(receipts),
        "legal_gold_cases": len(legal),
        "macro_recall_at_5": mean(row["recall_at_5"] for row in legal),
        "threshold": roster["threshold"],
        "incomplete_gold_cases": [row["id"] for row in legal if row["recall_at_5"] < 1],
        "no_gold_cases": len(negative),
        "no_gold_zero_injection": sum(
            not row["ranked_seq"] and not row["technical_error"] for row in negative
        ),
        "unauthorized_cases": sum(bool(row["unauthorized_seq"]) for row in receipts),
        "technical_failures": sum(bool(row["technical_error"]) for row in receipts),
        "sql_samples": len(latencies),
        "sql_p50_ms": median(latencies),
        "sql_p95_ms": latencies[(95 * len(latencies) + 99) // 100 - 1],
        "model_calls": calls,
    }
    _write(output / "receipts.json", receipts)
    _write(output / "report.json", report)
    assert report["unauthorized_cases"] == report["technical_failures"] == calls == 0
