"""独立 API/worker 的真实 PG 零模型验收；仅复用登记副本，账本用随机自有 schema。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

import httpx
import yaml
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.config.manager import ConfigManager
from app.config.settings import EnvSettings
from app.runs import repository
from app.runs.isolation import EnvironmentBinding, verify_environment
from app.runs.retrieval import RetrievalAction, RetrievalManifest
from app.runs.wiring import build_action_registry
from scripts.p4_oq9_fixture import oq9_fixture
from scripts.p4_oq9_p3_protection import write_new
from scripts.p4_oq9_reader_preflight import fixture_profile


def require(condition: bool) -> None:
    if not condition:
        raise AssertionError("acceptance_check_failed")


@contextmanager
def model_spy():
    """测试能力仅指向此 loopback 服务；记录任何意外模型 HTTP，绝不转发。"""
    attempts: list[dict[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            attempts.append({"method": self.command, "path": self.path})
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"model-http-forbidden")

        do_GET = do_POST  # noqa: N815 - BaseHTTPRequestHandler 的协议方法名

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", attempts
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class Child:
    def __init__(self, name: str, command: list[str], env: dict[str, str], out: Path):
        self.name = name
        self.log = (out / f"{name}.log").open("x", encoding="utf-8")
        self.process = subprocess.Popen(
            command,
            cwd=ROOT / "backend",
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )

    async def wait(self, wait_s: float = 45) -> int:
        return await asyncio.to_thread(self.process.wait, timeout=wait_s)

    async def stop(self) -> dict[str, Any]:
        if self.process.poll() is None:
            self.process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
            try:
                await self.wait(15)
            except subprocess.TimeoutExpired:
                self.process.kill()
                await self.wait(5)
                raise RuntimeError(f"child_graceful_stop_timeout:{self.name}") from None
        return {"name": self.name, "pid": self.process.pid, "exit_code": self.process.returncode}

    async def cleanup(self):
        try:
            await self.stop()
        finally:
            if self.process.poll() is None:
                self.process.kill()
                await self.wait(5)
            self.log.close()


async def wait_api(client: httpx.AsyncClient, child: Child):
    async with asyncio.timeout(30):
        while True:
            if child.process.poll() is not None:
                raise RuntimeError("api_start_failed_see_child_log")
            try:
                response = await client.get("/readyz")
                if response.status_code == 200:
                    return response.json()
            except httpx.TransportError:
                pass
            await asyncio.sleep(0.1)


async def stop_api(child: Child) -> None:
    result = await child.stop()
    log = await asyncio.to_thread(Path(child.log.name).read_text, encoding="utf-8")
    # Uvicorn 在 lifespan 关闭后重新触发信号；Windows Ctrl+Break 的正常退出码为 3。
    expected = {0, 3} if os.name == "nt" else {0, -signal.SIGTERM}
    require(result["exit_code"] in expected)
    require(
        all(
            marker in log
            for marker in (
                '"message": "app_stopping"',
                '"message": "db_engine_disposed"',
                '"message": "Application shutdown complete."',
            )
        )
    )


async def view(client: httpx.AsyncClient, run_id: str) -> dict[str, Any]:
    response = await client.get(f"/api/v1/runs/{run_id}")
    response.raise_for_status()
    return cast(dict[str, Any], response.json()["data"])


async def terminal(client: httpx.AsyncClient, run_id: str) -> dict[str, Any]:
    async with asyncio.timeout(60):
        while True:
            result = await view(client, run_id)
            if result["status"] in {"succeeded", "failed", "canceled"}:
                return result
            await asyncio.sleep(0.1)


async def event_ids(client: httpx.AsyncClient, run_id: str, *, after: int = 0, take: int = 0):
    ids: list[int] = []
    async with client.stream(
        "GET", f"/api/v1/runs/{run_id}/events?after=0", headers={"Last-Event-ID": str(after)}
    ) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            if line.startswith("id: "):
                ids.append(int(line[4:]))
                if take and len(ids) >= take:
                    break  # 确实断开正在读取的 TCP 流，再用持久游标重连。
    return ids


def child_environment(writer_url: str, reader_url: str, config: Path, base_url: str):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("FINTRACE_", "P4_CRASH_")) and key != "P4_PROBE"
    }
    env.update(
        {
            "PYTHONPATH": str(ROOT / "backend"),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
            "FINTRACE_ENV": "test",
            "FINTRACE_CONFIG_FILE": str(config),
            "FINTRACE_DATABASE_URL": writer_url,
            "FINTRACE_RUNS_RETRIEVAL_DATABASE_URL": reader_url,
            "FINTRACE_REDIS_ENABLED": "false",
        }
    )
    for kind in ("LLM", "EMBEDDING", "RERANK"):
        env[f"FINTRACE_{kind}_API_KEY"] = "zero-model-fixture-only"
        env[f"FINTRACE_{kind}_BASE_URL"] = base_url
    return env


async def acceptance(copy_dir: Path, out: Path) -> dict[str, Any]:
    url = make_url(EnvSettings().database_url)
    if (url.host, url.port, url.database) != ("192.168.100.128", 5432, "postgres"):
        raise ValueError("unregistered_ledger_target")
    out = await asyncio.to_thread(out.resolve)
    await asyncio.to_thread(out.mkdir, parents=True, exist_ok=False)
    await asyncio.to_thread((out / "storage").mkdir)
    sources = sorted((ROOT / "backend/app").rglob("*.py")) + [Path(__file__)]
    write_new(
        out / "candidate.json",
        {
            path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sources
        },
    )
    copied = json.loads((copy_dir / "copy.json").read_bytes())
    draft = json.loads((copy_dir / "retrieval-manifest.draft.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json(
        (copy_dir / "reader-binding.json").read_bytes()
    )
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("reader_credentials_outside_private_directory")
    reader_url = dotenv_values(private).get("FINTRACE_RUNS_RETRIEVAL_DATABASE_URL")
    if not reader_url:
        raise ValueError("reader_credentials_missing")
    children: list[Child] = []
    cleanup: dict[str, Any] = {"children": []}
    result: dict[str, Any] = {}
    with model_spy() as (base_url, attempts):
        manifest = RetrievalManifest(
            parser_version=draft["parser_version"],
            allowed_doc_ids=draft["allowed_doc_ids"],
            reader=binding,
            embedding=fixture_profile("embedding").model_copy(update={"base_url": base_url}),
            rerank=fixture_profile("rerank").model_copy(update={"base_url": base_url}),
            request_timeout_s=30.0,
        )
        manifest_path = out / "fixture-only-manifest.json"
        write_new(manifest_path, manifest.model_dump(mode="json"))
        config_path = out / "isolated-config.yaml"
        config_path.write_text(
            yaml.safe_dump(
                {
                    "runs": {
                        "retrieval_manifest_path": str(manifest_path),
                        "workflow_enabled": False,
                        "inline_worker": False,
                        "lease_ttl_s": 6,
                        "heartbeat_interval_s": 2.0,
                        "scanner_poll_s": 0.1,
                        "max_attempts": 1,
                        "sse_poll_s": 0.05,
                        "fake_provider_dir": str(out / "fake-provider"),
                    },
                    "storage": {"data_dir": str(out / "storage")},
                    "http": {"request_timeout_skip_paths": ["/api/v1/runs"]},
                }
            ),
            encoding="utf-8",
        )
        async with oq9_fixture() as ledger:
            token = uuid.uuid4().hex
            role, password = "p4_api_worker_" + token, uuid.uuid4().hex
            write_new(
                out / "owned-target.json",
                {
                    "schema": ledger.write_schema,
                    "role": role,
                    "database": url.database,
                    "fixture_read_schema": ledger.read_schema,
                    "fixture_reader_role": ledger.role,
                },
            )
            ledger.admin_sql(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} INHERIT").format(
                    sql.Identifier(role), sql.Literal(password)
                )
            )
            writer_engine = None
            registry = None
            try:
                for statement in (
                    sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                        sql.Identifier(ledger.write_schema), sql.Identifier(role)
                    ),
                    sql.SQL(
                        "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA {} TO {}"
                    ).format(sql.Identifier(ledger.write_schema), sql.Identifier(role)),
                    sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(
                        sql.Identifier(ledger.write_schema), sql.Identifier(role)
                    ),
                    sql.SQL("ALTER ROLE {} IN DATABASE {} SET search_path TO {},public").format(
                        sql.Identifier(role),
                        sql.Identifier(cast(str, url.database)),
                        sql.Identifier(ledger.write_schema),
                    ),
                ):
                    ledger.admin_sql(statement)
                writer_url = url.set(username=role, password=password).render_as_string(
                    hide_password=False
                )
                writer_engine = create_async_engine(writer_url)
                factory = async_sessionmaker(writer_engine, expire_on_commit=False, autoflush=False)
                settings = EnvSettings(
                    _env_file=None,
                    env="test",
                    config_file=str(config_path),
                    database_url=writer_url,
                    runs_retrieval_database_url=reader_url,
                    embedding_api_key="zero-model-fixture-only",
                )
                registry = await build_action_registry(settings, ConfigManager(settings))
                action = registry.get("p3.retrieve@1")
                if not isinstance(action, RetrievalAction):
                    raise ValueError("retrieval_not_wired")
                before = await verify_environment(action.reader_factory, binding)
                async with action.reader_factory() as session:
                    fact = (
                        (
                            await session.execute(
                                text(
                                    "SELECT f.* FROM facts f "
                                    "JOIN table_cells c ON c.cell_id=f.source_cell_id "
                                    "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=:doc "
                                    "AND f.superseded_by IS NULL "
                                    "ORDER BY (f.metric_code='revenue') DESC,"
                                    "f.confidence DESC,f.fact_id LIMIT 1"
                                ),
                                {"doc": copied["doc_id"]},
                            )
                        )
                        .mappings()
                        .one()
                    )
                args = {
                    "query": f"{fact['period_end'].year}年{fact['metric_code']}是多少？",
                    "allowed_doc_ids": draft["allowed_doc_ids"],
                    **{
                        key: str(fact[key]) if fact[key] is not None else None
                        for key in (
                            "entity_id",
                            "metric_code",
                            "scope",
                            "period_end",
                            "period_start",
                            "period_type",
                            "currency",
                        )
                    },
                    "manifest": {"parser_version": manifest.parser_version},
                }
                env = child_environment(writer_url, reader_url, config_path, base_url)
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                api_command = [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:create_app",
                    "--factory",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--no-access-log",
                ]

                def start(name, command, selected_env=None):
                    child = Child(name, command, selected_env or env, out)
                    children.append(child)
                    return child

                worker_command = [sys.executable, "-m", "app.runs.worker"]
                api = start("api-1", api_command)
                async with httpx.AsyncClient(
                    base_url=f"http://127.0.0.1:{port}", timeout=65, trust_env=False
                ) as client:
                    ready = await wait_api(client, api)
                    require(ready["data"]["status"] == "ok")

                    async def create(count=1):
                        response = await client.post(
                            "/api/v1/runs",
                            json={
                                "plan": [
                                    {
                                        "logical_step_id": f"fact-{index}",
                                        "operation": "p3.retrieve@1",
                                        "canonical_args": args,
                                    }
                                    for index in range(count)
                                ],
                                "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "0"},
                            },
                        )
                        response.raise_for_status()
                        require(response.status_code == 202)
                        body = response.json()["data"]
                        require(body["status"] == "pending")  # API 进程没有 inline worker。
                        return body["run_id"]

                    success_id = await create()
                    prefix = await event_ids(client, success_id, take=2)
                    require(prefix == [1, 2])
                    worker = start("worker-1", worker_command)
                    success = await terminal(client, success_id)
                    require(success["status"] == "succeeded")
                    suffix = await event_ids(client, success_id, after=prefix[-1])
                    require(prefix + suffix == list(range(1, success["last_event_id"] + 1)))
                    write_new(out / "success-view.json", success)
                    step = (await repository.list_steps(factory, uuid.UUID(success_id)))[0]
                    bundle = step.result
                    if bundle is None:
                        raise AssertionError("successful_fact_bundle_missing")
                    require(
                        any(
                            item.get("fact_id") == str(fact["fact_id"])
                            and Decimal(item["value"]) == fact["value_num"]
                            for item in bundle.get("items", [])
                        )
                    )
                    write_new(out / "bundle.json", bundle)
                    replay_checks = []
                    for index in range(20):
                        cursor = index % (success["last_event_id"] + 1)
                        replay = await event_ids(client, success_id, after=cursor)
                        require(replay == list(range(cursor + 1, success["last_event_id"] + 1)))
                        replay_checks.append({"cursor": cursor, "received": replay})
                    write_new(
                        out / "sse.json",
                        {
                            "live_prefix": prefix,
                            "reconnected_suffix": suffix,
                            "terminal_replays": replay_checks,
                        },
                    )
                    require((await worker.stop())["exit_code"] == 0)
                    canceled_id = await create()
                    cancel = await client.post(f"/api/v1/runs/{canceled_id}/cancel")
                    require(cancel.status_code == 202)
                    require(cancel.json()["data"]["cancel_requested_at"] is not None)
                    worker = start("worker-2", worker_command)
                    canceled = await terminal(client, canceled_id)
                    require(canceled["status"] == "canceled")
                    require(all(step["status"] == "pending" for step in canceled["steps"]))
                    conflict = await client.post(f"/api/v1/runs/{canceled_id}/cancel")
                    require(conflict.status_code == 409)
                    write_new(out / "canceled-view.json", canceled)
                    require((await worker.stop())["exit_code"] == 0)

                    recovery_id = await create(2)
                    crash_env = {
                        **env,
                        "P4_CRASH_POINT": "OQ9_parent_committed",
                        "P4_PROBE": str(out / "crash-probe.jsonl"),
                    }
                    crashed = start("worker-crash", worker_command, crash_env)
                    crash_exit = await crashed.wait()
                    require(crash_exit != 0)
                    require((out / "crash-probe.jsonl").is_file())
                    crashed_view = await view(client, recovery_id)
                    require(
                        [step["status"] for step in crashed_view["steps"]]
                        == [
                            "succeeded",
                            "pending",
                        ]
                    )
                    first = (await repository.list_steps(factory, uuid.UUID(recovery_id)))[0]
                    first_hash = hashlib.sha256(
                        json.dumps(first.result, sort_keys=True).encode()
                    ).hexdigest()
                    started_at = time.monotonic()
                    worker = start("worker-recovered", worker_command)
                    recovered = await terminal(client, recovery_id)
                    recovery_elapsed = time.monotonic() - started_at
                    require(recovered["status"] == "succeeded" and recovered["fencing_token"] == 2)
                    steps = await repository.list_steps(factory, uuid.UUID(recovery_id))
                    require(
                        hashlib.sha256(
                            json.dumps(steps[0].result, sort_keys=True).encode()
                        ).hexdigest()
                        == first_hash
                    )
                    events = await repository.list_events(factory, uuid.UUID(recovery_id), after=0)
                    require(
                        sum(
                            event.type == "step_started"
                            and event.payload.get("step_id") == str(first.step_id)
                            for event in events
                        )
                        == 1
                    )
                    write_new(
                        out / "recovery.json",
                        {
                            "before": crashed_view,
                            "after": recovered,
                            "crash_exit_code": crash_exit,
                            "elapsed_s": recovery_elapsed,
                            "completed_result_preserved": True,
                        },
                    )
                    require((await worker.stop())["exit_code"] == 0)
                    await stop_api(api)
                    api = start("api-restarted", api_command)
                    await wait_api(client, api)
                    require(await view(client, success_id) == success)
                    require(
                        await event_ids(client, success_id)
                        == list(range(1, success["last_event_id"] + 1))
                    )
                    await stop_api(api)
                    after = await verify_environment(action.reader_factory, binding)
                    require(before == after and not attempts)
                    for run_id in (success_id, canceled_id, recovery_id):
                        run = await repository.get_run(factory, uuid.UUID(run_id))
                        require(
                            all(
                                item["spent"] == item["reserved"] == "0"
                                for item in run.budget_snapshot.values()
                            )
                        )
                    result = {
                        "schema_version": "p4-api-worker-zero-model-v1",
                        "reader_database": binding.database,
                        "checks": {
                            "http_ready": True,
                            "create_query_real_fact": True,
                            "live_sse_disconnect_reconnect": True,
                            "terminal_sse_replays": len(replay_checks),
                            "cancel_and_conflict": True,
                            "natural_lease_crash_recovery": True,
                            "completed_step_not_reexecuted": True,
                            "api_restart_persistence": True,
                            "reader_before_after_equal": True,
                        },
                        "run_ids": [success_id, canceled_id, recovery_id],
                        "model_http_attempts": len(attempts),
                        "real_supplier_calls": 0,
                        "real_supplier_verified": False,
                        "ledger_setup": "random_owned_schema_orm_create_all",
                        "workflow_enabled": False,
                        "ready": ready,
                    }
            finally:
                try:
                    for child in reversed(children):
                        await child.cleanup()
                        cleanup["children"].append(
                            {
                                "name": child.name,
                                "pid": child.process.pid,
                                "exit_code": child.process.returncode,
                            }
                        )
                finally:
                    if registry is not None:
                        await registry.close()
                    if writer_engine is not None:
                        await writer_engine.dispose()
                    ledger.admin_sql(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
                    ledger.admin_sql(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
                    cleanup["writer_role_removed"] = True
                    write_new(out / "cleanup.json", cleanup)
        # 夹具负责销毁；再从 PG 系统目录独立确认本次登记资源已消失。
        admin = create_engine(
            url.set(drivername="postgresql+psycopg"), connect_args={"connect_timeout": 5}
        )
        try:
            with admin.connect() as connection:
                schemas = connection.scalar(
                    text("SELECT count(*) FROM pg_namespace WHERE nspname IN (:write,:read)"),
                    {"write": ledger.write_schema, "read": ledger.read_schema},
                )
                roles = connection.scalar(
                    text("SELECT count(*) FROM pg_roles WHERE rolname IN (:writer,:reader)"),
                    {"writer": role, "reader": ledger.role},
                )
                connections = connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity WHERE usename IN (:writer,:reader)"
                    ),
                    {"writer": role, "reader": ledger.role},
                )
        finally:
            admin.dispose()
        require(schemas == roles == connections == 0)
        cleanup["fixture_context_exited"] = True
        cleanup["remaining_owned_schemas"] = schemas
        cleanup["remaining_owned_roles"] = roles
        cleanup["remaining_owned_connections"] = connections
        write_new(out / "cleanup-final.json", cleanup)
    write_new(out / "acceptance.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(acceptance(args.copy, args.out)), ensure_ascii=False, indent=2))
