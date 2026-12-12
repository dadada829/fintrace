"""Rehearse ADR-0079 against a whole disposable database via normal app startup."""

import asyncio
import hashlib
import json
import re
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
import yaml
from alembic import command
from alembic.config import Config
from anyio import BrokenWorkerProcess
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routers import conversations
from app.config.manager import ConfigManager
from app.config.models import (
    AnswerSynthesisSection,
    AShareProfile,
    AShareReport,
    ConfigFile,
    ConversationsSection,
)
from app.config.store import fetch_active_overrides
from app.conversations.admission import _LOCK_KEY, check_admission, drain_status
from app.db.models.dynamic_config import CONVERSATION_ADMISSIONS_PAUSED
from app.db.models.index_jobs import ProductQuestion
from app.db.session import get_engine_or_none
from app.errors import ConfigError
from app.main import create_app
from app.rag import native_statement_probe
from tests.conftest import make_env
from tests.test_adr0079_focus_http import _answer, _ask, _body, _memory_state, _new_session
from tests.test_adr0079_m3 import _EARLIER, _FIRST_QUESTION, _OPTION_FIELDS, _PREVIOUS, _choice
from tests.test_conversation_api_integration import ALICE, COLLECTION
from tests.test_upload_facts_integration import annual, upload

_V1 = "20261201_2100_question_link"
_L1 = "20261202_1900_memory_focus"
_L2 = "20261202_1910_memory_episode"
_URL = getenv("FINTRACE_MEMORY_REHEARSAL_DATABASE_URL")
_MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
_PROVIDER = "https://history.fixture.invalid/v1"


def test_conversation_memory_flags_default_off_and_require_dependencies():
    options = ConfigFile().conversations
    assert not options.memory_v2_enabled and not options.memory_v2_model_parsing_enabled
    with pytest.raises(ValidationError, match="memory_v2_model_parsing_enabled"):
        ConversationsSection(memory_v2_model_parsing_enabled=True)
    with pytest.raises(ValidationError, match="会话功能已启用"):
        ConversationsSection(enabled=False, memory_v2_enabled=True)
    with pytest.raises(ValidationError, match="产品访问清单"):
        ConfigFile(conversations=ConversationsSection(memory_v2_enabled=True))


def test_conversation_memory_v2_refuses_normal_production_start(tmp_path):
    config = _config_path(tmp_path, _access(tmp_path, None), history=True, parser=False)
    env = make_env(env="prod", config_file=str(config))
    with pytest.raises(ConfigError, match="生产环境不可启用"):
        create_app(env, configure_logging=False, load_db_overrides=False)


@pytest.mark.parametrize(
    ("audit_enabled", "fallback_enabled", "worker_down"),
    [(False, False, False), (True, False, False), (False, True, True)],
)
async def test_native_pdf_worker_prepares_for_enabled_profiles(
    monkeypatch, audit_enabled, fallback_enabled, worker_down
):
    report = AShareReport(
        doc_id=UUID(int=1),
        entity_id=UUID(int=2),
        sha256="1" * 64,
        source_version=1,
        parser_version="fixture",
        locator_version="fixture",
        exchange_namespace="cn-sse",
        ticker="600001",
        fiscal_year=2025,
        official_report_ref="fixture",
        nonfinancial_industry_ref="fixture",
    )
    profile = AShareProfile(
        policy_version="native-startup-fixture",
        reports=(report,),
        metric_codes=frozenset({"total_assets"}),
        native_statement_audit_enabled=audit_enabled,
        native_statement_fallback_enabled=fallback_enabled,
    )
    run = AsyncMock(side_effect=BrokenWorkerProcess if worker_down else None)
    monkeypatch.setattr(native_statement_probe.to_process, "run_sync", run)
    env = make_env()
    cfg = ConfigFile(answer_synthesis=AnswerSynthesisSection(a_share_profile=profile))
    app = create_app(
        env,
        config=ConfigManager(env, file_config=cfg),
        load_db_overrides=False,
        configure_logging=False,
    )
    async with app.router.lifespan_context(app):
        if audit_enabled or fallback_enabled:
            run.assert_awaited_once_with(
                native_statement_probe.initialize_pdf_worker,
                cancellable=True,
                limiter=native_statement_probe._SCAN_LIMITER,
            )
        else:
            run.assert_not_awaited()


@pytest.mark.parametrize("history", [False, True])
async def test_conversation_memory_switches_require_restart(tmp_path, history):
    access = _access(tmp_path, None)
    initial = _config_path(tmp_path, access, history=history)
    manager = ConfigManager(make_env(config_file=str(initial)))
    manager.lock_static_settings()
    updated = _config_path(tmp_path, access, history=True, parser=True)
    initial.write_bytes(updated.read_bytes())
    await manager.refresh(with_db=False)
    assert manager.file.conversations.memory_v2_enabled is history
    assert not manager.file.conversations.memory_v2_model_parsing_enabled


def _migrate(url, target, *, fresh=False, downgrade=False):
    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS))
    engine = create_engine(make_url(url).set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as db:
            if fresh:
                assert db.scalar(text("SELECT to_regclass('public.alembic_version')")) is None
                assert db.scalar(text("SELECT to_regclass('public.conversation_sessions')")) is None
            config.attributes["connection"] = db
            if downgrade:
                command.downgrade(config, target)
            else:
                command.upgrade(config, target)
            return db.scalar(text("SELECT version_num FROM alembic_version"))
    finally:
        engine.dispose()


def _access(tmp_path, doc_id):
    path = tmp_path / "access.json"
    entry = {"principal": "alice", "token_sha256": hashlib.sha256(b"alice-token").hexdigest()}
    if doc_id is not None:
        entry["doc_ids"] = [str(doc_id)]
    path.write_text(json.dumps({"entries": [entry]}), encoding="utf-8")
    return path


def _config_path(tmp_path, access, *, history=False, parser=False):
    cfg = {
        "storage": {"data_dir": str(tmp_path), "min_free_mb": 0},
        "conversations": {
            "memory_v2_enabled": history,
            "memory_v2_model_parsing_enabled": parser,
        },
        "ingest": {
            "product_access_file": str(access),
            "product_access_sha256": hashlib.sha256(access.read_bytes()).hexdigest(),
            "product_max_questions": 40,
            "auto_facts_enabled": False,
            "product_models_enabled": parser,
        },
        "answer_presentation": {"enabled": False},
        "answer_synthesis": {"enabled": False},
        "runs": {"inline_worker": False},
    }
    if parser:
        cfg["ingest"].update(
            product_billing_reference="fixture",
            product_llm_input_price_per_million="1",
            product_llm_output_price_per_million="1",
            indexing_total_budget="1",
        )
        cfg["answer_synthesis"].update(
            model="history-fixture",
            provider=_PROVIDER,
            billing_reference="fixture",
            request_budget_cny="1",
        )
    path = tmp_path / f"mode-{int(history)}-{int(parser)}.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return path


def _app(tmp_path, access, *, history=False, parser=False):
    config = _config_path(tmp_path, access, history=history, parser=parser)
    env = make_env(
        config_file=str(config),
        database_url=_URL,
        llm_base_url=_PROVIDER,
        llm_model="history-fixture",
        llm_api_key="fixture-key",
    )
    return create_app(env, configure_logging=False, load_db_overrides=False)


@asynccontextmanager
async def _served(app):
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture", headers=ALICE
        ) as client,
    ):
        yield client


async def _legacy_epoch(factory, path):
    async with factory() as db:
        row = (
            await db.execute(
                text("""
                    SELECT s.memory_epoch AS session, t.memory_epoch AS turn
                    FROM conversation_sessions s JOIN conversation_turns t USING (session_id)
                    WHERE s.session_id=:id AND t.seq=1
                """),
                {"id": UUID(path.rsplit("/", 1)[1])},
            )
        ).one()
    return tuple(row)


async def _assert_admissions_paused(client, path):
    rejected = await client.post(f"{path}/turns", json=await _body(client, path, _FIRST_QUESTION))
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["details"] == {"reason": "admissions_paused"}


async def _pause_behind_admission(factory):
    async with asyncio.timeout(4), factory() as db:
        while not await db.scalar(  # noqa: ASYNC110 - check actual PostgreSQL lock contention
            text("""
                SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory'
                    AND objid = :key AND mode = 'ExclusiveLock' AND NOT granted)
            """),
            {"key": _LOCK_KEY},
        ):
            await asyncio.sleep(0.01)


async def _drain_running_turn(client, factory, path, doc_id, monkeypatch):
    admission_locked, allow_commit = asyncio.Event(), asyncio.Event()
    executing, allow_publish = asyncio.Event(), asyncio.Event()
    original_run = conversations._run_turn

    async def hold_admission(db):
        await check_admission(db)
        admission_locked.set()
        await allow_commit.wait()

    async def hold_execution(*args, **kwargs):
        executing.set()
        await allow_publish.wait()
        return await original_run(*args, **kwargs)

    other_path = await _new_session(client, doc_id)
    body = await _body(client, path, _FIRST_QUESTION)
    with monkeypatch.context() as patch:
        patch.setattr(conversations, "check_admission", hold_admission)
        patch.setattr(conversations, "_run_turn", hold_execution)
        async with asyncio.timeout(12), asyncio.TaskGroup() as tasks:
            admitted = tasks.create_task(client.post(f"{path}/turns", json=body))
            await admission_locked.wait()
            pause = tasks.create_task(drain_status(factory, pause=True))
            await _pause_behind_admission(factory)
            allow_commit.set()
            cutover = await pause
            assert cutover.paused and not cutover.drained and cutover.pending + cutover.running == 1
            await executing.wait()
            assert (await drain_status(factory)).running == 1
            await _assert_admissions_paused(client, other_path)
            replay = await client.post(f"{path}/turns", json=body)
            assert replay.status_code == 202, replay.text
            async with factory() as db:
                assert await db.scalar(select(func.count()).select_from(ProductQuestion)) == 1
            allow_publish.set()
    assert admitted.result().status_code == 200, admitted.result().text
    turn = admitted.result().json()["data"]
    assert (await client.post(f"{path}/turns", json=body)).json()["data"] == turn
    assert (await drain_status(factory)).drained
    assert CONVERSATION_ADMISSIONS_PAUSED not in await fetch_active_overrides()
    return turn


@pytest.mark.integration
@pytest.mark.skipif(not _URL, reason="requires a disposable whole ADR-0079 rehearsal database")
async def test_memory_migration_boot_rollback_and_reenable(tmp_path, monkeypatch):
    assert _URL is not None
    # Never allow this full-chain (and final downgrade) rehearsal against a shared DB.
    assert re.fullmatch(r"adr0079_mem_[0-9a-f]{8,16}", make_url(_URL).database or "")
    assert await asyncio.to_thread(_migrate, _URL, _V1, fresh=True) == _V1
    engine = create_async_engine(_URL)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        raw = annual().replace(b"USD in millions", b"CNY in millions")
        worker, facts, job, result = await upload(factory, raw)
        try:
            assert result.status == "succeeded", result.reason
            doc_id = job.doc_id
        finally:
            await worker.close()
            await facts.close()

        access = _access(tmp_path, doc_id)
        sends = 0
        original_post = httpx.AsyncClient.post

        async def post(sender, url, **kwargs):
            nonlocal sends
            if str(url).startswith(COLLECTION):
                return await original_post(sender, url, **kwargs)
            assert str(url) == f"{_PROVIDER}/chat/completions"
            sends += 1
            packet = json.loads(kwargs["json"]["messages"][1]["content"])
            candidates = packet["candidates"]
            assert packet["question"] == _EARLIER and len(candidates) == 2
            assert all(set(row) == _OPTION_FIELDS for row in candidates)
            content = _choice(min(candidates, key=lambda row: row["end"]))
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "choices": [{"finish_reason": "stop", "message": {"content": content}}],
                    "usage": {"prompt_tokens": 50, "completion_tokens": 20},
                },
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", post)
        baseline = _app(tmp_path, access)
        async with _served(baseline) as client:
            assert baseline.state.conversation_history is None
            open_status = await drain_status(factory)
            assert not open_status.paused and not open_status.drained
            old_path = await _new_session(client, doc_id)
            old_turn = await _drain_running_turn(client, factory, old_path, doc_id, monkeypatch)
            _answer(old_turn, "100", 2025)
        old_url = f"{old_path}/turns/{old_turn['turn_id']}"

        # Even a partially upgraded DB must fail startup, without initializing the route.
        for partial in (None, _L1):
            if partial:
                assert await asyncio.to_thread(_migrate, _URL, partial) == partial
            app = _app(tmp_path, access, history=True)
            with pytest.raises(ConfigError, match=_L2):
                async with app.router.lifespan_context(app):
                    pytest.fail("memory V2 must not start with a partial schema")
            assert app.state.conversation_history is None and get_engine_or_none() is None
        assert await asyncio.to_thread(_migrate, _URL, "head") == _L2
        assert await _legacy_epoch(factory, old_path) == (None, None)

        off = _app(tmp_path, access, history=True)
        async with _served(off) as client:
            assert not off.state.conversation_history.model_parsing
            old = await client.get(old_url)
            _answer(old.json()["data"], "100", 2025)
            await _assert_admissions_paused(client, old_path)
            assert (await drain_status(factory)).drained
            assert not (await drain_status(factory, pause=False)).paused
            stale = await _ask(client, old_path, "继续第一个问题")
            assert stale["clarification"]["reason"] == "history_reference_unavailable"
            assert stale["answer"] is None
            path = await _new_session(client, doc_id)
            _answer(await _ask(client, path, _FIRST_QUESTION), "100", 2025)
            _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
            _answer(await _ask(client, path, "继续第一个问题"), "100", 2025)
            _answer(await _ask(client, path, "前面讨论过的2024年合并营业收入"), "90", 2024)
            mixed = await _ask(client, path, _EARLIER)
            assert mixed["clarification"]["reason"] == "choose_history_topic"
            assert sends == 0
        assert off.state.conversation_history is None

        enabled = _app(tmp_path, access, history=True, parser=True)
        async with _served(enabled) as client:
            assert enabled.state.conversation_history.model_parsing
            path = await _new_session(client, doc_id)
            saved = await _ask(client, path, _FIRST_QUESTION)
            _answer(saved, "100", 2025)
            _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
            _answer(await _ask(client, path, _EARLIER), "90", 2024)
            assert sends == 1
        before = await _memory_state(factory, path)
        assert before.memory_epoch == 1 and before.episodes == 3
        saved_url = f"{path}/turns/{saved['turn_id']}"
        assert (await drain_status(factory, pause=True)).drained

        rollback = _app(tmp_path, access)
        async with _served(rollback) as client:
            assert rollback.state.conversation_history is None
            _answer((await client.get(saved_url)).json()["data"], "100", 2025)
            await _assert_admissions_paused(client, path)
            await drain_status(factory, pause=False)
            _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
            assert await _memory_state(factory, path) == before
        assert (await drain_status(factory, pause=True)).drained
        async with _served(_app(tmp_path, access, history=True)) as client:
            await _assert_admissions_paused(client, path)
            await drain_status(factory, pause=False)
            stale = await _ask(client, path, "继续第一个问题")
            assert stale["clarification"]["reason"] == "history_reference_unavailable"
            assert stale["answer"] is None
            fresh = await _ask(client, path, _PREVIOUS)
            _answer(fresh, "90", 2024)
            _answer(await _ask(client, path, f"继续第{fresh['seq']}个问题"), "90", 2024)
            assert (await _memory_state(factory, path)).memory_epoch == 2
            _answer((await client.get(saved_url)).json()["data"], "100", 2025)
        async with factory() as db:
            calls = (
                await db.execute(text("SELECT conversation_step, state FROM product_model_calls"))
            ).all()
            assert calls == [("episode_parser", "provider_succeeded")]
        assert sends == 1

        # Destructive DDL downgrade is exercised only in this disposable DB, not as rollback advice.
        assert await asyncio.to_thread(_migrate, _URL, _V1, downgrade=True) == _V1
        async with _served(_app(tmp_path, access)) as client:
            _answer((await client.get(old_url)).json()["data"], "100", 2025)
            _answer((await client.get(saved_url)).json()["data"], "100", 2025)
    finally:
        await engine.dispose()
