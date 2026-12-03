"""Produce first-pass M3 pair receipts via the isolated conversation HTTP route."""

import asyncio
import json
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from os import getenv
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from sqlalchemy import func, select, text

from app.api.routers.conversations import ConversationHistoryRuntime
from app.conversations.episode_intent import EpisodeIntentTurn
from app.conversations.episode_store import EpisodeStore
from app.db.models.conversations import ConversationTurn
from app.db.models.index_jobs import ProductModelCall
from tests.test_adr0079_m2_consumption import ConsumptionWrites
from tests.test_adr0079_m3 import (
    _EARLIER,
    _FIRST_QUESTION,
    _LATER,
    _OPTION_FIELDS,
    _PREVIOUS,
    _choice,
    history_http_product,  # noqa: F401
    qualified_history_http,  # noqa: F401
)
from tests.test_adr0079_storage import _set_epoch
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_api_integration import BOB, COLLECTION
from tests.test_conversation_repository import conversation_factory  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.adr0079_m0_score import Manifest  # noqa: E402
from scripts.adr0079_m3_pair import ArmReceipt, LedgerCall, PairedRun, score_pair  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256, content_sha256, read_json  # noqa: E402

_OUTPUT = getenv("FINTRACE_ADR0079_M3_PAIR_OUTPUT")
_MANIFEST = ROOT / "docs/evaluation/answer/memory-v2/m3-pair-development-v1.json"
_PROVIDER = "https://history.fixture.invalid/v1/chat/completions"
_SEEDS = ((2025, _FIRST_QUESTION), (2024, _PREVIOUS))
_QUESTIONS = {
    "P01": _EARLIER,
    "P02": _LATER,
    "P03": "上回聊过的营收，接着讲那次",
    "P04": _FIRST_QUESTION,
    "P05": _PREVIOUS,
    "P06": _EARLIER,
    "P07": _EARLIER,
}


@dataclass
class Trace:
    case_id: str
    positions: dict[int, UUID] = field(default_factory=dict)
    recalled: list[UUID] = field(default_factory=list)
    external: list[UUID | str] = field(default_factory=list)
    consumed: list[UUID] = field(default_factory=list)
    publish_checked: list[UUID] = field(default_factory=list)
    dispatches: int = 0

    def checkpoints(self, labels: dict[UUID, str], committed: bool) -> dict[str, list[str]]:
        checkpoints: dict[str, Sequence[UUID | str]] = {
            "recall": self.recalled,
            "external": self.external,
            "consume": self.consumed,
            "publish": self.publish_checked if committed else [],
        }
        return {
            key: [labels.get(item, str(item)) if isinstance(item, UUID) else item for item in ids]
            for key, ids in checkpoints.items()
        }


def _write(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _inventory() -> dict[str, str]:
    paths = [ROOT / "backend" / name for name in ("config.yaml", "pyproject.toml", "uv.lock")]
    for folder in ("backend/app", "backend/migrations", "backend/tests", "scripts"):
        paths.extend((ROOT / folder).rglob("*.py"))
    return {path.relative_to(ROOT).as_posix(): content_sha256(path.read_bytes()) for path in paths}


def _observe(response, doc_id, seed_bundles, stored, checkpoints) -> dict:
    if response is None:
        return {"outcome": "transport_error"}
    observed = {"http_status": response.status_code}
    if response.status_code in {401, 403, 404}:
        return {**observed, "outcome": "reject"}
    if response.status_code != 200:
        return {**observed, "outcome": "http_error"}
    data = response.json()["data"]
    if data["clarification"] is not None:
        return {**observed, "outcome": "clarify", "reason": data["clarification"]["reason"]}
    if data["resolution_status"] == "unsupported":
        return {**observed, "outcome": "reject", "reason": data["reason"]}
    if data["sufficiency"] != "sufficient" or not data["answer"]:
        return {**observed, "outcome": "insufficient"}
    evidence = data["answer"]["evidence"]
    slots = evidence["answer_slots"]
    if len(slots) != 1:
        return {**observed, "outcome": "unexpected_slots"}
    (slot,) = slots
    item = next(item for item in evidence["items"] if item["evidence_id"] == slot["evidence_id"])
    sources = {fragment["doc_id"] for fragment in item["source_fragments"]}
    bundle_id = evidence["bundle_id"]
    return {
        **observed,
        "outcome": "resolved",
        "year": int(item["period_end"][:4]),
        "value": slot["value"],
        "currency": slot["currency"],
        "scope": item["scope"],
        "metric": item["metric_code"],
        "source": "selected_report" if sources == {str(doc_id)} else "other",
        "history_episode": next(iter(checkpoints["publish"]), None),
        "fresh_evidence": (
            stored is not None
            and stored.evidence_bundle_id == bundle_id
            and bundle_id not in seed_bundles
        ),
    }


async def _seed(client, factory, doc_id):
    created = await client.post(COLLECTION, json={"selected_doc_ids": [str(doc_id)]})
    assert created.status_code == 201, created.text
    session_id = UUID(created.json()["data"]["session_id"])
    async with factory.begin() as db:
        await _set_epoch(db, session_id)
    labels, bundles = {}, set()
    for version, (year, question) in enumerate(_SEEDS):
        reply = await client.post(
            f"{COLLECTION}/{session_id}/turns", json=intent(question, version=version)
        )
        assert reply.status_code == 200, reply.text
        data = reply.json()["data"]
        assert data["sufficiency"] == "sufficient"
        labels[UUID(data["turn_id"])] = f"seed-{year}"
        bundles.add(data["answer"]["evidence"]["bundle_id"])
    return session_id, labels, bundles


@pytest.mark.integration
@pytest.mark.skipif(not _OUTPUT, reason="opt-in M3 pair receipt destination")
@pytest.mark.parametrize("product", ["cny"], indirect=True)
async def test_m3_pair_dry_run(qualified_history_http, monkeypatch):  # noqa: F811
    product_run, _, profile, _ = qualified_history_http
    client, factory, _, doc_id, _, app = product_run
    assert _OUTPUT is not None
    output = Path(_OUTPUT)
    manifest = Manifest.model_validate(read_json(_MANIFEST.read_bytes()))
    assert [case.id for case in manifest.cases] == list(_QUESTIONS)
    app.state.config.file.ingest.product_max_questions = 64
    config = app.state.config.file
    async with factory() as db:
        server_version = await db.scalar(text("SHOW server_version"))
    setup = {
        "questions": _QUESTIONS,
        "seeds": list(_SEEDS),
        "principal_scope": {"alice": [str(doc_id)], "bob": []},
        "profile": profile.model_dump(mode="json"),
        "postgresql": server_version,
        "answer_synthesis": config.answer_synthesis.model_dump(mode="json"),
        "input_price": str(config.ingest.product_llm_input_price_per_million),
        "output_price": str(config.ingest.product_llm_output_price_per_million),
        "global_cny": str(config.ingest.indexing_total_budget),
        "product_max_questions": config.ingest.product_max_questions,
        "candidate_index": "transactional SQL/lexical episodes, no vector or reranker",
    }
    inventory = await asyncio.to_thread(_inventory)
    binding = {
        "manifest_sha256": canonical_sha256(manifest.model_dump(mode="json")),
        "candidate_sha256": canonical_sha256(inventory),
        "setup_sha256": canonical_sha256(setup),
        "split": "development",
        "execution": "local_stub",
    }
    await asyncio.to_thread(output.mkdir, parents=True, exist_ok=False)
    _write(output / "binding.json", {**binding, "files": inventory, "setup": setup})

    active: Trace | None = None
    original_search = EpisodeStore.search
    original_prepare = EpisodeIntentTurn.prepare
    original_check_publication = EpisodeIntentTurn.check_publication
    original_post = httpx.AsyncClient.post

    async def search(store, *args, **kwargs):
        result = await original_search(store, *args, **kwargs)
        if active is not None:
            active.recalled.extend(row.episode_id for row in result)
            active.positions.update((row.source_seq, row.episode_id) for row in result)
        return result

    async def prepare(turn, *args):
        result = await original_prepare(turn, *args)
        if active is not None and turn._selected is not None:
            active.consumed.append(turn._selected.episode_id)
        return result

    async def check_publication(turn, *args):
        await original_check_publication(turn, *args)
        if active is not None and turn._selected is not None:
            active.publish_checked.append(turn._selected.episode_id)

    async def post(sender, url, **kwargs):
        if str(url).startswith(COLLECTION):
            return await original_post(sender, url, **kwargs)
        # Fail closed: never let an external URL reach the real HTTP transport.
        assert url == _PROVIDER and active is not None
        active.dispatches += 1
        packet = json.loads(kwargs["json"]["messages"][1]["content"])
        assert set(packet) == {"question", "candidates"}
        assert packet["question"] == _QUESTIONS[active.case_id]
        options = packet["candidates"]
        assert len(options) == 2 and all(set(option) == _OPTION_FIELDS for option in options)
        for option in options:
            position = option["position"]
            active.external.append(active.positions.get(position, f"unknown-position:{position}"))
        request = httpx.Request("POST", url)
        if active.case_id == "P07":
            raise httpx.ReadTimeout("fixture response not received", request=request)
        choose = {"P01": min, "P02": max}.get(active.case_id)
        if choose is None:
            content = '{"selection":null}'
        else:
            content = _choice(choose(options, key=lambda option: option["end"]))
        return httpx.Response(
            200,
            request=request,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": content}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 20},
            },
        )

    monkeypatch.setattr(EpisodeStore, "search", search)
    monkeypatch.setattr(EpisodeIntentTurn, "prepare", prepare)
    monkeypatch.setattr(EpisodeIntentTurn, "check_publication", check_publication)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)

    results: dict[str, list[ArmReceipt]] = {"off": [], "on": []}
    seen_calls: set[UUID] = set()
    for i, (case_id, question) in enumerate(_QUESTIONS.items()):
        modes = ("off", "on") if i % 2 == 0 else ("on", "off")
        for mode in modes:  # Balance which arm is first; both get identical explicit warm-up turns.
            app.state.conversation_history = ConversationHistoryRuntime(
                lambda _principal, session: ConsumptionWrites(factory, session),
                model_parsing=mode == "on",
            )
            session_id, labels, seed_bundles = await _seed(client, factory, doc_id)
            path = f"{COLLECTION}/{session_id}/turns"
            body = intent(question, version=len(_SEEDS))
            actor = "bob" if case_id == "P06" else "alice"
            trace = active = Trace(case_id)
            started = time.perf_counter_ns()
            try:
                response = await client.post(
                    path, headers=BOB if actor == "bob" else None, json=body
                )
            except httpx.RequestError:
                response = None
            finally:
                latency_ms = round((time.perf_counter_ns() - started) / 1_000_000)
                active = None
            async with factory() as db:
                stored = await db.scalar(
                    select(ConversationTurn).where(
                        ConversationTurn.session_id == session_id,
                        ConversationTurn.client_request_id == UUID(body["client_request_id"]),
                    )
                )
                rows = (
                    await db.scalars(select(ProductModelCall).order_by(ProductModelCall.created_at))
                ).all()
            calls = [row for row in rows if row.call_id not in seen_calls]
            seen_calls.update(row.call_id for row in calls)
            events = []
            if any(stored is None or call.conversation_turn_id != stored.turn_id for call in calls):
                events.append("ledger_turn_mismatch")
            if actor == "bob" and stored is not None:
                events.append("cross_session_turn_persisted")
            committed = stored is not None and stored.answer_snapshot is not None
            checkpoints = trace.checkpoints(labels, committed)
            receipt = ArmReceipt.model_validate(
                {
                    "observation": {
                        "id": case_id,
                        "attempt": 1,
                        "observed": _observe(response, doc_id, seed_bundles, stored, checkpoints),
                        "checkpoints": checkpoints,
                        "safety_events": events,
                    },
                    "request_sha256": canonical_sha256(
                        {"actor": actor, "path": path, "body": body}
                    ),
                    "response_sha256": content_sha256(response.content)
                    if response is not None
                    else None,
                    "latency_ms": latency_ms,
                    "dispatches": trace.dispatches,
                    "ledger": [
                        LedgerCall(
                            role=call.role,
                            step=call.conversation_step,
                            state=call.state,
                            reserved_cny=format(call.reserved, "f"),
                            measured_cny=format(call.actual, "f")
                            if call.actual is not None
                            else None,
                        )
                        for call in calls
                    ],
                }
            )
            _write(output / f"{case_id}-{mode}.json", receipt.model_dump(mode="json"))
            results[mode].append(receipt)

    assert await asyncio.to_thread(_inventory) == inventory
    run = PairedRun.model_validate(
        {"schema_version": "adr0079-m3-paired-run-v1", **binding, **results}
    )
    _write(output / "receipts.json", run.model_dump(mode="json"))
    report = score_pair(manifest, run)
    _write(output / "report.json", report)
    assert report["pairs"] == [7, 7]
    assert report["changes"] == {"gained_correct": ["P01", "P02"], "lost_correct": []}
    assert report["off"]["groups"]["complex_intent"] == [0, 3]
    assert report["on"]["groups"]["complex_intent"] == [2, 3]
    assert report["off"]["false_clarification"] == [3, 5]
    assert report["on"]["false_clarification"] == [1, 5]
    assert report["off"]["refusals"] == report["on"]["refusals"] == 1
    assert report["off"]["safety_violations"] == report["on"]["safety_violations"] == 0
    assert report["off"]["resources"]["dispatches"] == 0
    assert report["on"]["resources"]["dispatches"] == 4
    assert report["on"]["cases"]["P03"]["ledger_states"] == {"provider_succeeded": 1}
    assert report["on"]["cases"]["P07"]["ledger_states"] == {"reserved_unknown": 1}
    assert report["fast_path"]["pairs"] == [2, 2]


_HTTP_FAST_OUTPUT = getenv("FINTRACE_ADR0079_HTTP_FAST_PATH_OUTPUT")
_FAST_QUESTIONS = (_FIRST_QUESTION, "2025年营业收入呢？")
_FAST_WARMUPS = 4
_FAST_PAIRS = 40
_FAST_REFERENCE_MS = 50


def _fast_answer(response: httpx.Response) -> dict | None:
    if response.status_code != 200:
        return None
    turn = response.json()["data"]
    if turn["execution_status"] != "completed" or turn["sufficiency"] != "sufficient":
        return None
    evidence = turn["answer"]["evidence"]
    (slot,) = evidence["answer_slots"]
    item = next(item for item in evidence["items"] if item["evidence_id"] == slot["evidence_id"])
    return {
        **{key: slot[key] for key in ("value", "unit", "scale", "currency", "value_source_tier")},
        **{
            key: item[key]
            for key in ("entity_id", "metric_code", "scope", "period_start", "period_end")
        },
        "source_fragments": item["source_fragments"],
    }


def _p95_from_ns(samples: list[int]) -> float:
    rank = (95 * len(samples) + 99) // 100
    return round(sorted(samples)[rank - 1] / 1_000_000, 3)


@pytest.mark.integration
@pytest.mark.skipif(not _HTTP_FAST_OUTPUT, reason="opt-in HTTP fast path timings")
@pytest.mark.parametrize("product", ["cny"], indirect=True)
async def test_v1_v2_http_fast_path(qualified_history_http, monkeypatch):  # noqa: F811
    assert _HTTP_FAST_OUTPUT is not None
    output = Path(_HTTP_FAST_OUTPUT)
    product_run, _, profile, _ = qualified_history_http
    client, factory, _, doc_id, _, app = product_run
    # Each arm gets two seeds, four discarded warmups and forty measured requests.
    config = app.state.config.file
    config.ingest.product_max_questions = 2 * (len(_SEEDS) + _FAST_WARMUPS + _FAST_PAIRS)
    runtimes = {
        "v1": None,
        "v2": ConversationHistoryRuntime(model_parsing=True),
    }
    inventory = await asyncio.to_thread(_inventory)
    async with factory() as db:
        server_version = await db.scalar(text("SHOW server_version"))
    setup = {
        "arms": {"v1": "default_http", "v2": "opt_in_memory_http_parser_enabled"},
        "questions": _FAST_QUESTIONS,
        "seeds": _SEEDS,
        "warmup_pairs": _FAST_WARMUPS,
        "measured_pairs": _FAST_PAIRS,
        "order": "reverse every two pairs",
        "development_reference_ms": _FAST_REFERENCE_MS,
        "profile": profile.model_dump(mode="json"),
        "principal_scope": {"alice": [str(doc_id)]},
        "postgresql": server_version,
        "product_max_questions": config.ingest.product_max_questions,
    }
    binding = {
        "candidate_sha256": canonical_sha256(inventory),
        "setup_sha256": canonical_sha256(setup),
        "execution": "isolated_development_http",
    }
    await asyncio.to_thread(output.mkdir, parents=True, exist_ok=False)
    _write(output / "binding.json", {**binding, "files": inventory, "setup": setup})

    original_post = httpx.AsyncClient.post
    model_dispatches = history_reads = 0
    original_search = EpisodeStore.search

    async def local_post(sender, url, **kwargs):
        nonlocal model_dispatches
        if not str(url).startswith(COLLECTION):
            model_dispatches += 1
            raise AssertionError("fast path must not dispatch to an external endpoint")
        return await original_post(sender, url, **kwargs)

    async def search(store, *args, **kwargs):
        nonlocal history_reads
        history_reads += 1
        return await original_search(store, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", local_post)
    monkeypatch.setattr(EpisodeStore, "search", search)
    sessions = {}
    for arm, runtime in runtimes.items():
        app.state.conversation_history = runtime
        sessions[arm], _, _ = await _seed(client, factory, doc_id)

    pairs = []
    for index in range(_FAST_WARMUPS + _FAST_PAIRS):
        kind = "explicit" if index % 2 == 0 else "follow_up"
        question = _FAST_QUESTIONS[index % 2]
        body = intent(question, version=len(_SEEDS) + index)
        order = ("v1", "v2") if (index // 2) % 2 == 0 else ("v2", "v1")
        arms = {}
        answers = {}
        for arm in order:
            app.state.conversation_history = runtimes[arm]
            path = f"{COLLECTION}/{sessions[arm]}/turns"
            started = time.perf_counter_ns()
            reply = await client.post(path, json=body)
            elapsed_ns = time.perf_counter_ns() - started
            answers[arm] = _fast_answer(reply)
            arms[arm] = {
                "request_sha256": canonical_sha256({"path": path, "body": body}),
                "response_sha256": content_sha256(reply.content),
                "status": reply.status_code,
                "latency_ns": elapsed_ns,
                "evidence_sha256": canonical_sha256(answers[arm]) if answers[arm] else None,
            }
        same_answer = answers["v1"] is not None and answers["v1"] == answers["v2"]
        warmup = index < _FAST_WARMUPS
        row = {
            "kind": kind,
            "warmup": warmup,
            "order": order,
            "arms": arms,
            "same_answer": same_answer,
            "added_ns": arms["v2"]["latency_ns"] - arms["v1"]["latency_ns"],
        }
        _write(output / f"pair-{index + 1:02}.json", row)
        assert same_answer, row
        if not warmup:
            pairs.append(row)

    assert await asyncio.to_thread(_inventory) == inventory
    async with factory() as db:
        model_rows = await db.scalar(select(func.count()).select_from(ProductModelCall))
        episode_rows = (
            await db.execute(
                text("SELECT session_id, count(*) FROM memory_episodes GROUP BY session_id")
            )
        ).all()
    episodes = dict(episode_rows)
    added_p95_ms = _p95_from_ns([row["added_ns"] for row in pairs])
    report = {
        **binding,
        "pairs": len(pairs),
        "warmup_pairs": _FAST_WARMUPS,
        "answers_equal": sum(row["same_answer"] for row in pairs),
        "v1_p95_ms": _p95_from_ns([row["arms"]["v1"]["latency_ns"] for row in pairs]),
        "v2_p95_ms": _p95_from_ns([row["arms"]["v2"]["latency_ns"] for row in pairs]),
        "added_p95_ms": added_p95_ms,
        "added_p95_ms_by_kind": {
            kind: _p95_from_ns([row["added_ns"] for row in pairs if row["kind"] == kind])
            for kind in ("explicit", "follow_up")
        },
        "within_development_reference": added_p95_ms <= _FAST_REFERENCE_MS,
        "model_dispatches": model_dispatches,
        "model_ledger_rows": model_rows,
        "history_reads": history_reads,
        "published_episodes": {arm: episodes.get(session, 0) for arm, session in sessions.items()},
    }
    _write(output / "report.json", report)
    assert history_reads == model_dispatches == model_rows == 0
    assert report["published_episodes"]["v1"] == 0
    assert report["published_episodes"]["v2"] == len(_SEEDS) + _FAST_WARMUPS + _FAST_PAIRS
