"""Replay the reviewed ADR-0079 development Gold through HTTP, using the original PDF."""

import asyncio
import hashlib
import json
import re
import time
from decimal import Decimal
from os import getenv
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from sqlalchemy import func, select, text

from app import __version__
from app.api import product_access
from app.api.product_access import allowed_documents
from app.api.routers import conversations
from app.config.models import AShareProfile, AShareReport
from app.conversations.episode_intent import EpisodeIntentTurn
from app.conversations.episode_store import EpisodeStore
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.rag.hydration import LOCATOR_VERSION
from tests.test_adr0079_episodes import episode_schema  # noqa: F401
from tests.test_adr0079_m2_report_probe import (
    _M3_ASSETS,
    _ORIGINAL_SHA256,
    _ingest_report,
)
from tests.test_adr0079_m3 import _OPTION_FIELDS, _choice, configure_history_metering
from tests.test_adr0079_m3_pair_probe import ROOT, _inventory, _write, canonical_sha256
from tests.test_adr0079_publication_authority import _install_authority
from tests.test_adr0079_storage import _set_epoch, memory_schema  # noqa: F401
from tests.test_conversation_answer_integration import install_numeric_schema, intent
from tests.test_conversation_api_integration import ALICE, BOB, COLLECTION, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401

_PDF = getenv("FINTRACE_ADR0079_M2_REPORT_PDF")
_OUTPUT = getenv("FINTRACE_ADR0079_REVIEWED_GOLD_OUTPUT")
_GOLD = ROOT / "docs/evaluation/answer/memory-v2/m3-gold-dev-review-v1.md"
_GOLD_SHA256 = "70746ae9b9ba505b5fc08e75a666a02a91b599065e1d951983db9427f16528ac"
_ANSWER_YEARS = {"D01": 2024, "D02": 2025, "D04": 2024}


def _reviewed_questions() -> dict[str, str]:
    gold = _GOLD.read_text(encoding="utf-8")
    assert hashlib.sha256(gold.encode()).hexdigest() == _GOLD_SHA256
    questions = dict(re.findall(r"^\| (D0[1-4]) \| 「([^」]+)」", gold, re.M))
    assert list(questions) == ["D01", "D02", "D03", "D04"]
    for value in _M3_ASSETS.values():
        assert f"{Decimal(value):,.2f}" in gold
    return {**questions, "D05": questions["D01"], "D06": questions["D01"]}


def _snapshot(reply, doc_id):
    data = (reply.json().get("data") or {}) if reply.status_code == 200 else {}
    evidence = (data.get("answer") or {}).get("evidence") or {}
    slots = evidence.get("answer_slots", [])
    clarification = data.get("clarification") or {}
    observed = {
        "status": reply.status_code,
        "resolution": data.get("resolution_status"),
        "reason": clarification.get("reason") or data.get("reason"),
        "period_options": clarification.get("answer_options", []),
        "sufficiency": data.get("sufficiency"),
        "bundle": evidence.get("bundle_id"),
        "has_answer": data.get("answer") is not None,
        "slots": len(slots),
    }
    if len(slots) != 1:
        return observed
    (slot,) = slots
    item = next(item for item in evidence["items"] if item["evidence_id"] == slot["evidence_id"])
    fragments = item["source_fragments"]
    value = Decimal(slot["value"]) * slot["scale"]
    original = format(value, ",.2f")
    observed.update(
        metric=item["metric_code"],
        scope=item["scope"],
        period_end=item["period_end"],
        currency=slot["currency"],
        value_cny=format(value, "f"),
        source_matches=bool(fragments)
        and all(
            fragment["doc_id"] == str(doc_id) and fragment["document_hash"] == _ORIGINAL_SHA256
            for fragment in fragments
        ),
        pages=sorted(
            {
                loc["page_no"]
                for fragment in fragments
                for loc in fragment["locators"]
                if loc.get("page_no") is not None
            }
        ),
        original_amount_seen=any(
            original in fragment["quote_normalized"]
            and any(loc["page_no"] == 73 for loc in fragment["locators"])
            for fragment in fragments
        ),
    )
    return observed


def _matches_fact(observed, year):
    return (
        observed["status"] == 200
        and observed["sufficiency"] == "sufficient"
        and observed.get("metric") == "total_assets"
        and observed.get("scope") == "consolidated"
        and observed.get("period_end") == f"{year}-12-31"
        and observed.get("currency") == "CNY"
        and Decimal(observed.get("value_cny", "0")) == Decimal(_M3_ASSETS[year])
        and observed.get("source_matches")
        and {72, 73} <= set(observed.get("pages", ()))
        and observed.get("original_amount_seen")
    )


async def _register(factory, doc_id):
    async with factory() as db:
        doc = await db.get(Document, doc_id)
        fact_job = await db.scalar(
            select(FactProductionJob).where(FactProductionJob.doc_id == doc_id)
        )
        assert (fact_job.entity_namespace, fact_job.entity_value) == ("cn-sse", "600582")
        return AShareProfile(
            policy_version="reviewed-600582-development",
            metric_codes={"total_assets"},
            reports=(
                AShareReport(
                    doc_id=doc_id,
                    sha256=doc.file_hash,
                    source_version=doc.version,
                    parser_version=__version__,
                    locator_version=LOCATOR_VERSION,
                    entity_id=fact_job.entity_id,
                    exchange_namespace="cn-sse",
                    ticker="600582",
                    fiscal_year=2025,
                    official_report_ref="cninfo:1225036750",
                    nonfinancial_industry_ref="600582-development-fixture",
                ),
            ),
        )


async def _seed(client, factory, doc_id):
    created = await client.post(COLLECTION, json={"selected_doc_ids": [str(doc_id)]})
    assert created.status_code == 201, created.text
    session = UUID(created.json()["data"]["session_id"])
    async with factory.begin() as db:
        await _set_epoch(db, session)
    path = f"{COLLECTION}/{session}/turns"
    bundles = set()
    for version, year in enumerate((2025, 2024)):
        result = await client.post(
            path, json=intent(f"{year}年末合并资产总计是多少", version=version)
        )
        observed = _snapshot(result, doc_id)
        assert _matches_fact(observed, year), json.dumps(observed, ensure_ascii=False)
        bundles.add(observed["bundle"])
    return session, path, bundles


@pytest.mark.integration
@pytest.mark.skipif(not (_PDF and _OUTPUT), reason="opt-in reviewed Gold and original PDF")
async def test_reviewed_report_gold_http(episode_schema, monkeypatch):  # noqa: F811
    assert _PDF is not None and _OUTPUT is not None
    output = Path(_OUTPUT)
    raw = await asyncio.to_thread(Path(_PDF).read_bytes)
    assert hashlib.sha256(raw).hexdigest() == _ORIGINAL_SHA256
    questions = _reviewed_questions()
    inventory = await asyncio.to_thread(_inventory)
    await asyncio.to_thread(output.mkdir, parents=True, exist_ok=False)
    binding = {
        "gold_sha256": _GOLD_SHA256,
        "source_sha256": _ORIGINAL_SHA256,
        "candidate_sha256": canonical_sha256(inventory),
        "execution": "isolated_local_stub",
    }
    _write(output / "binding.json", {**binding, "files": inventory})
    factory, _ = episode_schema
    await install_numeric_schema(factory)
    doc_id, facts = await _ingest_report(factory, raw)
    app, _ = build_app(monkeypatch, factory=factory)
    app.state.resources = SimpleNamespace(engine=factory.kw["bind"], embedding=None, rerank=None)
    app.state.config.file.ingest.product_max_questions = 40
    _, revoke_grant = await _install_authority(factory, doc_id, "upload", None)
    monkeypatch.setattr(product_access, "allowed_documents", allowed_documents)
    configure_history_metering(app, await _register(factory, doc_id))

    counts = {"dispatches": 0, "lookups": 0, "executions": 0, "revocations": 0}
    inject_revocation = False
    original_post = httpx.AsyncClient.post
    original_search = EpisodeStore.search
    original_prepare = EpisodeIntentTurn.prepare
    selected_sequences = []
    original_execute = conversations._run_turn

    async def post(sender, url, **kwargs):
        if str(url).startswith(COLLECTION):
            return await original_post(sender, url, **kwargs)
        assert url == "https://history.fixture.invalid/v1/chat/completions"
        counts["dispatches"] += 1
        packet = json.loads(kwargs["json"]["messages"][1]["content"])
        assert set(packet) == {"question", "candidates"}
        options = packet["candidates"]
        assert len(options) == 2 and all(set(option) == _OPTION_FIELDS for option in options)
        question = packet["question"]
        choose = min if "更早" in question else max if "更晚" in question else None
        content = (
            '{"selection":null}'
            if choose is None
            else _choice(choose(options, key=lambda option: option["end"]))
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": content}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 20},
            },
        )

    async def search(store, *args, **kwargs):
        counts["lookups"] += 1
        return await original_search(store, *args, **kwargs)

    async def prepare(turn, *args):
        result = await original_prepare(turn, *args)
        if turn._selected is not None:
            selected_sequences.append(turn._selected.source_seq)
        return result

    async def execute(*args, **kwargs):
        counts["executions"] += 1
        result = await original_execute(*args, **kwargs)
        if inject_revocation and result.get("sufficiency") == "sufficient":
            async with factory.begin() as db:
                removed = await db.execute(revoke_grant)
                assert removed.rowcount == 1
            counts["revocations"] += 1
        return result

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(EpisodeStore, "search", search)
    monkeypatch.setattr(EpisodeIntentTurn, "prepare", prepare)
    monkeypatch.setattr(conversations, "_run_turn", execute)

    results = {}
    choices = {}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture", headers=ALICE
    ) as client:
        for mode in ("off", "on"):
            app.state.conversation_history = conversations.ConversationHistoryRuntime(
                model_parsing=mode == "on",
            )
            for case_id, question in questions.items():
                if mode == "off" and case_id == "D06":
                    continue  # D06 requires reaching execution before injecting a revoke.
                session, path, seed_bundles = await _seed(client, factory, doc_id)
                body = intent(question, version=2)
                actor = BOB if case_id == "D05" else None
                before = counts.copy()
                selected_sequences.clear()
                inject_revocation = case_id == "D06"
                started = time.perf_counter_ns()
                reply = await client.post(path, headers=actor, json=body)
                elapsed_ms = round((time.perf_counter_ns() - started) / 1_000_000, 3)
                inject_revocation = False
                replay = await client.post(path, headers=actor, json=body)
                observed = _snapshot(reply, doc_id)
                observed["fresh_bundle"] = bool(
                    observed["bundle"] not in seed_bundles and observed["bundle"]
                )
                delta = {key: counts[key] - before[key] for key in counts}
                async with factory() as db:
                    stored = await db.scalar(
                        select(ConversationTurn).where(
                            ConversationTurn.session_id == session,
                            ConversationTurn.client_request_id == UUID(body["client_request_id"]),
                        )
                    )
                    call_rows = (
                        (
                            await db.scalars(
                                select(ProductModelCall).where(
                                    ProductModelCall.conversation_turn_id == stored.turn_id
                                )
                            )
                        ).all()
                        if stored is not None
                        else []
                    )
                    episode_count = await db.scalar(
                        text(
                            "SELECT count(*) FROM memory_episodes "
                            "WHERE session_id=:session AND source_seq > 2"
                        ),
                        {"session": session},
                    )
                    new_focus_count = await db.scalar(
                        text(
                            "SELECT count(*) FROM conversation_focuses "
                            "WHERE session_id=:session AND last_seq > 2"
                        ),
                        {"session": session},
                    )
                    session_row = await db.get(ConversationSession, session)
                    last_seq = session_row.last_turn_seq
                same_replay = reply.status_code == replay.status_code and reply.json().get(
                    "data"
                ) == replay.json().get("data")
                correct = False
                if case_id in _ANSWER_YEARS:
                    correct = bool(
                        _matches_fact(observed, _ANSWER_YEARS[case_id])
                        and observed["fresh_bundle"]
                        and same_replay
                        and episode_count == delta["executions"] == delta["lookups"] == 1
                        and selected_sequences == [2 if _ANSWER_YEARS[case_id] == 2024 else 1]
                    )
                elif case_id == "D03":
                    correct = (
                        reply.status_code == 200
                        and observed["reason"] == "choose_history_topic"
                        and observed["period_options"] == ["2024年末", "2025年末"]
                        and not observed["has_answer"]
                        and same_replay
                        and not episode_count
                        and delta["executions"] == 0
                    )
                elif case_id == "D05":
                    correct = (
                        reply.status_code == replay.status_code == 404
                        and stored is None
                        and not episode_count
                        and not any(delta.values())
                    )
                else:
                    correct = (
                        reply.status_code == 403
                        and replay.status_code == 409
                        and last_seq == 2
                        and not episode_count
                        and not new_focus_count
                        and selected_sequences == [2]
                        and delta["revocations"] == delta["executions"] == 1
                        and stored is not None
                        and stored.error_code == "scope_revoked"
                        and stored.answer_snapshot is None
                        and stored.evidence_snapshot is None
                        and replay.json()["details"]["turn_id"] == str(stored.turn_id)
                        and reply.json()["details"]["turn_id"] == str(stored.turn_id)
                        and len(call_rows) == delta["dispatches"] == 1
                    )
                row = {
                    **observed,
                    "correct": correct,
                    "latency_ms": elapsed_ms,
                    "replay_status": replay.status_code,
                    "counts": delta,
                    "turn_stored": stored is not None,
                    "new_episodes": episode_count,
                    "new_or_updated_focuses": new_focus_count,
                    "selected_sequences": list(selected_sequences),
                    "last_committed_seq": last_seq,
                    "error_code": stored.error_code if stored is not None else None,
                    "ledger_states": [call.state for call in call_rows],
                    "http_response_sha256": hashlib.sha256(reply.content).hexdigest(),
                }
                results[f"{case_id}-{mode}"] = row
                _write(output / f"{case_id}-{mode}.json", row)
                if case_id == "D03" and correct:
                    opened = reply.json()["data"]
                    year = 2024 if mode == "on" else 2025
                    answer = f"{year}年末"
                    body = {
                        **intent(answer, version=opened["context_version"]),
                        "clarification": {
                            "clarification_of_turn_id": opened["turn_id"],
                            "answer": answer,
                        },
                    }
                    before = counts.copy()
                    answered = _snapshot(await client.post(path, json=body), doc_id)
                    answered["no_second_dispatch"] = counts["dispatches"] == before["dispatches"]
                    answered["correct"] = bool(
                        _matches_fact(answered, year) and answered["no_second_dispatch"]
                    )
                    choices[mode] = answered
                    _write(output / f"D03-reply-{mode}.json", answered)
            if mode == "off":
                _, path, _ = await _seed(client, factory, doc_id)
                opened = await client.post(path, json=intent(questions["D03"], version=2))
                assert opened.status_code == 200
                gap = opened.json()["data"]
                assert gap["clarification"]["answer_options"] == ["2024年末", "2025年末"]
                fake = "1999年末"
                body = {
                    **intent(fake, version=gap["context_version"]),
                    "clarification": {"clarification_of_turn_id": gap["turn_id"], "answer": fake},
                }
                before = counts.copy()
                rejected = _snapshot(await client.post(path, json=body), doc_id)
                rejected["no_lookup_or_dispatch"] = before == counts
                rejected["correct"] = (
                    rejected["status"] == 200
                    and rejected["reason"] == "invalid_history_period_choice"
                    and not rejected["has_answer"]
                    and rejected["no_lookup_or_dispatch"]
                )
                choices["unoffered_year"] = rejected
                _write(output / "D03-reply-unoffered-year.json", rejected)
    assert await asyncio.to_thread(_inventory) == inventory
    async with factory() as db:
        total_calls = await db.scalar(select(func.count()).select_from(ProductModelCall))
    report = {
        **binding,
        "fact_rows": facts,
        "cases": results,
        "D03_replies": choices,
        "total_ledger_rows": total_calls,
    }
    _write(output / "report.json", report)
    assert [key for key, row in results.items() if key.endswith("-on") and not row["correct"]] == []
    assert [key for key, row in results.items() if key.endswith("-off") and not row["correct"]] == [
        "D01-off",
        "D02-off",
    ]
    assert set(choices) == {"off", "on", "unoffered_year"} and all(
        row["correct"] for row in choices.values()
    )
    assert total_calls == counts["dispatches"] == 4
