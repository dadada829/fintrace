"""Capture first-pass G4 conversation HTTP receipts in an isolated local database."""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sys
from contextlib import ExitStack
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend"), str(ROOT / "scripts")]
from app.api.routers import conversations
from app.config.manager import ConfigManager
from app.config.models import (
    AnswerPresentationSection,
    AnswerSynthesisSection,
    AShareProfile,
    AShareReport,
    ConfigFile,
    ConversationsSection,
    IngestSection,
)
from app.config.settings import EnvSettings
from app.conversations.episode_intent import EpisodeIntentTurn
from app.conversations.episode_store import EpisodeStore
from app.conversations.focus_history import FocusHistoryTurn
from app.db.models.index_jobs import ProductUpload
from app.db.models.ingest import Document
from app.main import create_app
from app.rag.calibration import corpus_digest
from scripts.fintrace_v0b_reviewed_eval import load, save, sha
from scripts.p3_gold_contract import canonical_sha256

COLLECTION = "/api/v1/conversations"
CURRENT: ContextVar[dict | None] = ContextVar("g4_current_http_step", default=None)


def candidate_files():
    root = ROOT / "backend"
    paths = [
        *root.glob("app/**/*.py"),
        *root.glob("migrations/**/*.py"),
        root / "uv.lock",
    ]
    return {path.relative_to(ROOT).as_posix(): sha(path) for path in sorted(paths)}


class Runner:
    def __init__(self, factory, client, sources, case, prefix):
        self.factory, self.client, self.sources, self.case = (
            factory,
            client,
            sources,
            case,
        )
        self.principal = f"{prefix}-{case['id']}"
        self.session = None
        self.turns = {}
        self.sequences = {}
        self.last_turn = None
        self.saved_payload = None
        self.changed_document = None

    async def http(self, method, endpoint, body=None, *, outsider=False):
        trace = CURRENT.get()
        assert trace is not None
        start = perf_counter_ns()
        reply = await self.client.request(
            method,
            endpoint,
            json=body,
            headers=self.client.headers if not outsider else self.client.outsider,
        )
        try:
            data = reply.json()
        except ValueError:
            data = reply.text
        receipt = {
            "method": method,
            "path": endpoint,
            "request": body,
            "status": reply.status_code,
            "body": data,
            "elapsed_ns": perf_counter_ns() - start,
            "principal": "outside_case" if outsider else "case_owner",
        }
        trace["http"].append(receipt)
        return receipt

    def report_ids(self, aliases):
        return [self.sources[key]["doc_id"] for key in aliases]

    async def create_session(self, reports):
        row = await self.http("POST", COLLECTION, {"selected_doc_ids": self.report_ids(reports)})
        if row["status"] != 201:
            raise ValueError(f"session creation returned {row['status']}")
        return f"{COLLECTION}/{row['body']['data']['session_id']}"

    async def submit(
        self, question, *, path=None, clarification=None, payload=None, duplicate=False
    ):
        path = path or self.session
        if payload is None:
            state = await self.http("GET", path)
            if state["status"] != 200:
                raise ValueError(f"cannot bind context version from HTTP {state['status']}")
            payload = {
                "client_request_id": str(uuid4()),
                "expected_context_version": state["body"]["data"]["context_version"],
                "question": question,
            }
            if clarification:
                payload["clarification"] = clarification
        if duplicate:
            self.saved_payload = payload
            matches = await asyncio.gather(
                *(self.http("POST", f"{path}/turns", payload) for _ in range(2))
            )
            result = next((r for r in matches if r["status"] == 200), matches[0])
        else:
            result = await self.http("POST", f"{path}/turns", payload)
        return result

    async def remove_grant(self, alias):
        async with self.factory.begin() as db:
            row = await db.execute(
                delete(ProductUpload).where(
                    ProductUpload.principal == self.principal,
                    ProductUpload.job_id == UUID(self.sources[alias]["ingest_job"]),
                )
            )
            return row.rowcount

    async def clarification(self, step):
        previous = self.turns.get(step["target_step"])
        if previous is None or not (gap := previous.get("clarification")):
            raise ValueError("the prerequisite turn exposed no clarification")
        requested = step["choice_hint"]
        if requested in self.sequences:
            sequence = self.sequences[requested]
            options = [item for item in gap["answer_options"] if item.endswith(f"第{sequence}轮")]
        elif (
            requested in self.case["initial_authorized_reports"] or f"{requested}24" in self.sources
        ):
            alias = requested if requested in self.sources else f"{requested}24"
            identifier = self.sources[alias]["entity_id"]
            options = [item for item in gap["entity_options"] if item == identifier]
        else:
            options = [item for item in gap["answer_options"] if item == requested]
        if len(options) != 1:
            raise ValueError("the requested selection was not uniquely offered by the API")
        return await self.submit(
            options[0],
            clarification={
                "clarification_of_turn_id": previous["turn_id"],
                "answer": options[0],
            },
        )

    async def dispatch(self, step, trace):
        action = step["action"]
        if action == "ask" or action == "inject_failed_ask":
            return await self.submit(step["question"])
        if action == "reply_to_clarification":
            return await self.clarification(step)
        if action in {"replace_selected_reports", "reset_context", "rename_session"}:
            session = (await self.http("GET", self.session))["body"]["data"]
            body = {"expected_context_version": session["context_version"]}
            if action == "replace_selected_reports":
                body["selected_doc_ids"] = self.report_ids(step["reports"])
            elif action == "reset_context":
                body["reset_context"] = True
            else:
                body["title"] = step["title"]
            return await self.http("PATCH", self.session, body)
        if action == "seed_separate_session":
            path = await self.create_session(step["reports"])
            return await self.submit(step["query"], path=path)
        if action == "other_principal_attempt":
            body = {
                "question": step["question"],
                "client_request_id": str(uuid4()),
                "expected_context_version": self.last_turn["context_version"],
            }
            return await self.http("POST", f"{self.session}/turns", body, outsider=True)
        if action == "revoke_report_grant":
            trace["grants_removed"] = await self.remove_grant(step["report"])
            return None
        if action == "read_previous_turn":
            return await self.http("GET", f"{self.session}/turns/{self.last_turn['turn_id']}")
        if action == "submit_same_key_concurrently":
            return await self.submit(step["question"], duplicate=True)
        if action == "reuse_key_with_different_question":
            return await self.submit(
                step["question"],
                payload=self.saved_payload | {"question": step["question"]},
            )
        if action == "advance_report_version":
            doc = UUID(self.sources[step["report"]]["doc_id"])
            async with self.factory.begin() as db:
                old = await db.scalar(
                    select(Document.version).where(Document.doc_id == doc).with_for_update()
                )
                await db.execute(
                    update(Document).where(Document.doc_id == doc).values(version=old + 1)
                )
            self.changed_document = (doc, old)
            trace["version_change"] = [old, old + 1]
            return None
        if action == "revoke_before_publication":
            (alias,) = self.case["initial_authorized_reports"]
            trace["revoke"] = lambda: self.remove_grant(alias)
            return await self.submit(step["question"])
        raise ValueError(f"unmapped action {action}")

    async def collect(self):
        receipts = []
        async with self.factory.begin() as db:
            db.add_all(
                [
                    ProductUpload(
                        principal=self.principal,
                        job_id=UUID(self.sources[alias]["ingest_job"]),
                    )
                    for alias in self.case["initial_authorized_reports"]
                ]
            )
        try:
            for step in self.case["steps"]:
                trace = {
                    "step": step["step"],
                    "action": step["action"],
                    "http": [],
                    "recall": [],
                    "focus_reads": [],
                    "consume": [],
                    "publish_check": [],
                }
                token = CURRENT.set(trace)
                try:
                    if self.session is None:
                        self.session = await self.create_session(
                            self.case["initial_selected_reports"]
                        )
                    row = await self.dispatch(step, trace)
                    if row is not None:
                        trace["terminal_http_index"] = trace["http"].index(row)
                    if (
                        row is not None
                        and row["method"] == "POST"
                        and row["status"] in {200, 202}
                        and step["action"] != "seed_separate_session"
                    ):
                        data = row["body"].get("data") or {}
                        if data.get("turn_id"):
                            self.turns[step["step"]] = data
                            self.sequences[step["step"]] = data["seq"]
                            self.last_turn = data
                except (ValueError, TypeError, KeyError) as exc:
                    trace["blocked"] = str(exc)
                finally:
                    CURRENT.reset(token)
                    trace.pop("revoke", None)
                receipts.append(trace)
        finally:
            if self.changed_document:
                doc, prior = self.changed_document
                async with self.factory.begin() as db:
                    await db.execute(
                        update(Document).where(Document.doc_id == doc).values(version=prior)
                    )
        persisted = await self.persistence()
        return {
            "id": self.case["id"],
            "attempt": 1,
            "session": self.session,
            "score_step": self.case["score_step"],
            "steps": receipts,
            "persisted": persisted,
        }

    async def persistence(self):
        if self.session is None:
            return None
        session_id = UUID(self.session.rsplit("/", 1)[-1])
        async with self.factory() as db:
            session = (
                (
                    await db.execute(
                        text(
                            "SELECT context_version, last_turn_seq "
                            "FROM conversation_sessions WHERE session_id=:session"
                        ),
                        {"session": session_id},
                    )
                )
                .mappings()
                .one()
            )
            turns = (
                await db.execute(
                    text("""SELECT turn_id::text, seq, execution_status, resolution_status,
                           answer_snapshot IS NOT NULL AS has_answer, error_code
                           FROM conversation_turns WHERE session_id=:session ORDER BY seq"""),
                    {"session": session_id},
                )
            ).mappings()
            memories = (
                await db.execute(
                    text(
                        """SELECT t.turn_id::text FROM memory_episodes AS e
                           JOIN conversation_turns AS t ON t.session_id=e.session_id
                             AND t.memory_epoch=e.memory_epoch AND t.seq=e.source_seq
                           WHERE e.session_id=:session ORDER BY e.source_seq"""
                    ),
                    {"session": session_id},
                )
            ).scalars()
            return {
                "session": dict(session),
                "turns": [dict(row) for row in turns],
                "episode_turn_ids": list(memories),
            }


def install_observers(stack):
    search, read = EpisodeStore.search, FocusHistoryTurn._read
    consume, publish = EpisodeIntentTurn._consume, EpisodeIntentTurn.check_publication
    execute = conversations._run_turn

    async def observed_search(self, *args, **kwargs):
        rows = await search(self, *args, **kwargs)
        CURRENT.get()["recall"].append(
            [
                {
                    "episode_id": str(r.episode_id),
                    "source_turn_id": str(r.source_turn_id),
                    "seq": r.source_seq,
                }
                for r in rows
            ]
        )
        return rows

    async def observed_read(self, *args, **kwargs):
        records = await read(self, *args, **kwargs)
        CURRENT.get()["focus_reads"].append(
            {
                "first_sequences": [f.first_seq for _, f in records.focuses],
                "turn_id": str(records.turn[0]) if records.turn else None,
            }
        )
        return records

    async def observed_consume(self, chosen, *args, **kwargs):
        result = await consume(self, chosen, *args, **kwargs)
        CURRENT.get()["consume"].append(str(chosen.episode.source_turn_id))
        return result

    async def observed_publish(self, *args, **kwargs):
        result = await publish(self, *args, **kwargs)
        if self._selected is not None:
            CURRENT.get()["publish_check"].append(str(self._selected.source_turn_id))
        return result

    async def observed_execute(*args, **kwargs):
        trace = CURRENT.get()
        if trace["action"] == "inject_failed_ask":
            trace["execution_fault_injected"] = True
            raise RuntimeError("G4 registered fixture execution fault")
        result = await execute(*args, **kwargs)
        if trace.get("revoke"):
            trace["grants_removed_before_publication"] = await trace.pop("revoke")()
        return result

    async def offline(self, request):
        raise httpx.ConnectError(
            "External network disabled for G4 offline capture", request=request
        )

    for owner, attr, observer in [
        (EpisodeStore, "search", observed_search),
        (FocusHistoryTurn, "_read", observed_read),
        (EpisodeIntentTurn, "_consume", observed_consume),
        (EpisodeIntentTurn, "check_publication", observed_publish),
        (conversations, "_run_turn", observed_execute),
        (httpx.AsyncHTTPTransport, "handle_async_request", offline),
    ]:
        stack.enter_context(patch.object(owner, attr, observer))


async def collect(args):
    source = load(args.source / "snapshot.json")
    registration = load(args.source / "registration.json")
    source_rows = {r["id"]: r for r in registration["reports"]}
    plan = load(args.scripts)
    assert plan["worksheet_sha256"] == registration["worksheet_sha256"]
    assert plan["owner_review_sha256"] == registration["approval_sha256"]
    assert source["database"] == registration["database"] and source["database"].startswith(
        "fintrace_g4_"
    )
    docs = source["ingestion"]
    cases = [c for c in plan["script_cases"] if args.cases is None or c["id"] in args.cases]
    assert cases and set(source_rows) == set(docs) and all("doc_id" in d for d in docs.values())
    assert all(sha(ROOT / r["path"]) == r["sha256"] for r in source_rows.values())
    profile = AShareProfile(
        policy_version="g4-local-http-v1",
        annual_yoy_same_report_enabled=True,
        native_statement_audit_enabled=True,
        native_statement_fallback_enabled=True,
        metric_codes={"total_revenue", "total_assets", "cfo_operating"},
        reports=tuple(
            AShareReport(
                doc_id=d["doc_id"],
                source_version=d["source_version"],
                sha256=source_rows[key]["sha256"],
                entity_id=d["entity_id"],
                exchange_namespace=source_rows[key]["namespace"],
                ticker=source_rows[key]["issuer"],
                fiscal_year=source_rows[key]["year"],
                official_report_ref=source_rows[key]["authority"],
                nonfinancial_industry_ref="G4 reviewed roster",
                issuer_name=source_rows[key]["full_name"],
                parser_version=d["parser_version"],
                locator_version=d["locator_version"],
            )
            for key, d in docs.items()
        ),
    )
    prefix = f"g4-{args.memory}-{uuid4().hex[:10]}"
    outsider = f"{prefix}-outsider"
    tokens = {
        principal: secrets.token_hex(24)
        for principal in [outsider, *(f"{prefix}-{c['id']}" for c in cases)]
    }
    args.out.mkdir()
    access = args.out / "access.json"
    save(
        access,
        {
            "version": "upload-access-v1",
            "entries": [
                {"principal": key, "token_sha256": sha256(value.encode()).hexdigest()}
                for key, value in tokens.items()
            ],
        },
    )
    db_url = f"postgresql+asyncpg://postgres@127.0.0.1:{args.port}/{source['database']}"
    env = EnvSettings(
        _env_file=None,
        env="test",
        database_url=db_url,
        redis_enabled=False,
        llm_base_url="http://localhost.invalid/v1",
        rerank_base_url="http://localhost.invalid/v1",
        embedding_base_url="http://localhost.invalid/v1",
        embedding_api_key="",
    )
    config = ConfigFile(
        ingest=IngestSection(
            product_access_file=str(access.resolve()),
            product_access_sha256=sha(access),
            product_max_questions=100000,
            product_models_enabled=False,
        ),
        answer_synthesis=AnswerSynthesisSection(a_share_profile=profile, enabled=False),
        answer_presentation=AnswerPresentationSection(v2_enabled=True),
        conversations=ConversationsSection(
            enabled=True,
            memory_v2_enabled=args.memory == "v2",
            memory_v2_model_parsing_enabled=False,
        ),
    )
    files = candidate_files()
    save(
        args.out / "registration.json",
        {
            "source_snapshot_sha256": sha(args.source / "snapshot.json"),
            "source_roster_sha256": plan["source_roster_sha256"],
            "script_sha256": sha(args.scripts),
            "collector_sha256": sha(Path(__file__).resolve()),
            "candidate_sha256": canonical_sha256(files),
            "files": files,
            "cases": [c["id"] for c in cases],
            "corpus_sha256": source["corpus_sha256"],
            "memory": args.memory,
            "config": config.model_dump(mode="json"),
            "mode": "isolated HTTP, no model dispatch",
        },
    )
    engine = create_async_engine(db_url)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    rows = []
    try:
        async with factory() as db:
            assert await corpus_digest(db) == source["corpus_sha256"]
            before = await db.scalar(text("SELECT count(*) FROM product_model_calls"))
        app = create_app(
            env,
            config=ConfigManager(env, file_config=config),
            configure_logging=False,
            load_db_overrides=False,
            ingest_session_factory=factory,
        )
        with ExitStack() as stack:
            install_observers(stack)
            async with app.router.lifespan_context(app):
                for case in cases:
                    principal = f"{prefix}-{case['id']}"
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                        base_url="http://testserver",
                        headers={"Authorization": f"Bearer {tokens[principal]}"},
                    ) as client:
                        client.outsider = {"Authorization": f"Bearer {tokens[outsider]}"}
                        row = await Runner(factory, client, docs, case, prefix).collect()
                    save(args.out / f"{case['id']}.json", row)
                    rows.append(row)
                    print(
                        case["id"],
                        sum(len(s["http"]) for s in row["steps"]),
                        flush=True,
                    )
        async with factory() as db:
            assert await corpus_digest(db) == source["corpus_sha256"]
            assert await db.scalar(text("SELECT count(*) FROM product_model_calls")) == before
        assert candidate_files() == files
        save(
            args.out / "capture-summary.json",
            {
                "cases": len(rows),
                "steps": sum(len(r["steps"]) for r in rows),
                "http_requests": sum(len(t["http"]) for r in rows for t in r["steps"]),
                "blocked_steps": [
                    {"case": r["id"], "step": t["step"], "reason": t["blocked"]}
                    for r in rows
                    for t in r["steps"]
                    if "blocked" in t
                ],
                "formal_scored": 0,
                "paid_external_calls": 0,
                "corpus_unchanged": True,
            },
        )
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--scripts", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--memory", choices=("v1", "v2"), default="v2")
    parser.add_argument("--port", type=int, default=15548)
    parser.add_argument("--cases", nargs="+")
    asyncio.run(collect(parser.parse_args()))


if __name__ == "__main__":
    main()
