"""真实独立 API 的活动 SSE 规模验收：1000 事件、20 断点、中途重启；无模型发送。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import socket
import sys
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import yaml
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings
from app.db.models.runs import Run
from app.runs import repository
from app.runs.usage import receipt_json
from scripts.p4_oq9_api_acceptance import (
    Child,
    child_environment,
    model_spy,
    require,
    stop_api,
    terminal,
    wait_api,
)
from scripts.p4_oq9_fixture import OQ9Fixture, oq9_fixture
from scripts.p4_oq9_p3_protection import write_new

TOTAL = 1000
BREAKPOINTS = 20
SEGMENT = 45


@asynccontextmanager
async def api_writer(ledger: OQ9Fixture, out: Path) -> AsyncIterator[str]:
    role = "p4_sse_writer_" + uuid.uuid4().hex
    password = uuid.uuid4().hex
    url = make_url(EnvSettings().database_url)
    write_new(
        out / "owned-target.json",
        {
            "schemas": [ledger.read_schema, ledger.write_schema],
            "roles": [ledger.role, role],
            "database": "postgres",
        },
    )
    ledger.admin_sql(
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(role), sql.Literal(password)
        )
    )
    try:
        for statement in (
            sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                sql.Identifier(ledger.write_schema), sql.Identifier(role)
            ),
            sql.SQL("GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA {} TO {}").format(
                sql.Identifier(ledger.write_schema), sql.Identifier(role)
            ),
            sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(
                sql.Identifier(ledger.write_schema), sql.Identifier(role)
            ),
            sql.SQL("ALTER ROLE {} IN DATABASE postgres SET search_path TO {},public").format(
                sql.Identifier(role), sql.Identifier(ledger.write_schema)
            ),
        ):
            ledger.admin_sql(statement)
        yield url.set(username=role, password=password).render_as_string(hide_password=False)
    finally:
        ledger.admin_sql(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
        ledger.admin_sql(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


def event_digest(event_id: int, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": event_id,
        "type": event_type,
        "payload_sha256": hashlib.sha256(receipt_json(payload).encode()).hexdigest(),
    }


async def consume(
    client: httpx.AsyncClient,
    run_id: str,
    cursor: int,
    count: int,
    publish,
) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    # 故意给出冲突的 after；有效 Last-Event-ID 必须优先。
    async with client.stream(
        "GET", f"/api/v1/runs/{run_id}/events?after=100000", headers={"Last-Event-ID": str(cursor)}
    ) as response:
        response.raise_for_status()
        require(response.headers["content-type"].startswith("text/event-stream"))
        await publish()
        event_id: str | None = None
        event_type: str | None = None
        data: list[str] = []
        async for line in response.aiter_lines():
            if not line:
                if event_id is not None:
                    if event_type is None or not data:
                        raise AssertionError("incomplete_sse_frame")
                    frames.append(
                        event_digest(int(event_id), event_type, json.loads("\n".join(data)))
                    )
                    if len(frames) == count:
                        break  # 完整 data 帧消费后才确认游标，并真实断开 TCP 流。
                event_id, event_type, data = None, None, []
            elif line.startswith("id: "):
                event_id = line[4:]
            elif line.startswith("event: "):
                event_type = line[7:]
            elif line.startswith("data: "):
                data.append(line[6:])
    require(len(frames) == count)
    require([frame["id"] for frame in frames] == list(range(cursor + 1, cursor + count + 1)))
    return frames


async def acceptance(out: Path) -> dict[str, Any]:
    url = make_url(EnvSettings().database_url)
    if (url.host, url.port, url.database) != ("192.168.100.128", 5432, "postgres"):
        raise ValueError("unregistered_ledger_target")
    out = await asyncio.to_thread(out.resolve)
    await asyncio.to_thread(out.mkdir, parents=True, exist_ok=False)
    await asyncio.to_thread((out / "storage").mkdir)
    sources = [
        *sorted((ROOT / "backend/app").rglob("*.py")),
        Path(__file__),
        ROOT / "scripts/p4_oq9_api_acceptance.py",
    ]
    write_new(
        out / "candidate.json",
        {
            path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sources
        },
    )
    children: list[Child] = []
    result: dict[str, Any] = {}
    with model_spy() as (base_url, attempts):
        async with oq9_fixture() as ledger, api_writer(ledger, out) as writer_url:
            config_path = out / "config.yaml"
            config_path.write_text(
                yaml.safe_dump(
                    {
                        "runs": {
                            "inline_worker": False,
                            "retrieval_manifest_path": None,
                            "workflow_enabled": False,
                            "sse_poll_s": 0.02,
                        },
                        "http": {"request_timeout_skip_paths": ["/api/v1/runs"]},
                        "storage": {"data_dir": str(out / "storage")},
                    }
                ),
                encoding="utf-8",
            )
            # 未启用检索 manifest；读连接也只给自有账本身份，不加载 P3 配置或副本。
            env = child_environment(writer_url, writer_url, config_path, base_url)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            command = [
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

            def start(name):
                child = Child(name, command, env, out)
                children.append(child)
                return child

            try:
                api = start("api-before-restart")
                async with httpx.AsyncClient(
                    base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False
                ) as client:
                    ready = await wait_api(client, api)
                    require(ready["data"]["status"] == "ok")
                    response = await client.post(
                        "/api/v1/runs",
                        json={
                            "plan": [
                                {
                                    "logical_step_id": "stream-fixture",
                                    "operation": "fake.noop@1",
                                    "canonical_args": {"max_tokens": 0},
                                }
                            ],
                            "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "0"},
                        },
                    )
                    require(response.status_code == 202)
                    run_id = response.json()["data"]["run_id"]
                    run_uuid = uuid.UUID(run_id)
                    claim = await repository.claim_run(
                        ledger.writer,
                        run_uuid,
                        worker_instance="live-sse-producer",
                        lease_ttl_s=300,
                    )
                    if claim is None:
                        raise AssertionError("live_run_claim_failed")
                    steps = await repository.list_steps(ledger.writer, run_uuid)
                    await repository.start_step(
                        ledger.writer,
                        run_uuid,
                        steps[0].step_id,
                        worker_instance="live-sse-producer",
                        fencing_token=claim[0],
                    )

                    async def publish_until(target):
                        async with ledger.writer() as session:
                            run = await session.get(Run, run_uuid, with_for_update=True)
                            if run is None:
                                raise AssertionError("live_run_missing")
                            require(run.status.value == "running")
                            while run.event_seq < target:
                                repository.append_event(
                                    session,
                                    run,
                                    "heartbeat",
                                    {
                                        "index": run.event_seq,
                                        "padding": "." * 4096,
                                    },
                                )
                            await session.commit()

                    received, breaks, cursor = [], [], 0
                    for index in range(BREAKPOINTS):
                        target = cursor + SEGMENT

                        async def publish_batch(target=target):
                            await publish_until(target + 5)

                        frames = await consume(client, run_id, cursor, SEGMENT, publish_batch)
                        received.extend(frames)
                        cursor = frames[-1]["id"]
                        view = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
                        require(view["status"] == "running" and view["last_event_id"] > cursor)
                        breaks.append(
                            {
                                "breakpoint": index + 1,
                                "cursor": cursor,
                                "persisted_head": view["last_event_id"],
                                "status": view["status"],
                            }
                        )
                        if index == BREAKPOINTS // 2 - 1:
                            await stop_api(api)
                            api = start("api-after-restart")
                            require((await wait_api(client, api))["data"]["status"] == "ok")

                    async def finish():
                        await publish_until(TOTAL - 2)
                        # 无网络动作的协议夹具：人工提交终态，检查 SSE 追平后才能收流。
                        await repository.mark_step_succeeded(
                            ledger.writer,
                            run_uuid,
                            steps[0].step_id,
                            worker_instance="live-sse-producer",
                            fencing_token=claim[0],
                            result={"fixture_only": True, "model_calls": 0},
                        )

                    received.extend(await consume(client, run_id, cursor, TOTAL - cursor, finish))
                    final = await terminal(client, run_id)
                    require(final["status"] == "succeeded" and final["last_event_id"] == TOTAL)
                    events = await repository.list_events(
                        ledger.writer, run_uuid, after=0, limit=TOTAL + 1
                    )
                    expected = [event_digest(e.event_id, e.type, e.payload) for e in events]
                    require(received == expected and len(received) == TOTAL)
                    require(
                        all(
                            item["spent"] == item["reserved"] == "0"
                            for item in final["budget_snapshot"].values()
                        )
                    )
                    write_new(out / "events.json", received)
                    write_new(out / "breakpoints.json", breaks)
                    write_new(out / "run.json", final)
                    await stop_api(api)
                    require(not attempts)
                    result = {
                        "schema_version": "p4-live-sse-v1",
                        "events": len(received),
                        "live_breakpoints": len(breaks),
                        "api_restarts_during_running": 1,
                        "event_ids_and_payloads_match_database": received == expected,
                        "model_http_attempts": len(attempts),
                        "real_model_calls": 0,
                        "p3_connections": 0,
                        "scope": "真实 HTTP/PG 活动流；诊断事件及终态由夹具生成",
                    }
            finally:
                for child in reversed(children):
                    await child.cleanup()
                write_new(
                    out / "children.json",
                    [{"pid": c.process.pid, "exit_code": c.process.returncode} for c in children],
                )
    owned = json.loads((out / "owned-target.json").read_bytes())
    admin = create_engine(
        url.set(drivername="postgresql+psycopg"), connect_args={"connect_timeout": 5}
    )
    try:
        with admin.connect() as conn:
            counts = {
                "schemas": conn.scalar(
                    text("SELECT count(*) FROM pg_namespace WHERE nspname IN (:a,:b)"),
                    dict(zip(("a", "b"), owned["schemas"], strict=True)),
                ),
                "roles": conn.scalar(
                    text("SELECT count(*) FROM pg_roles WHERE rolname IN (:a,:b)"),
                    dict(zip(("a", "b"), owned["roles"], strict=True)),
                ),
                "connections": conn.scalar(
                    text("SELECT count(*) FROM pg_stat_activity WHERE usename IN (:a,:b)"),
                    dict(zip(("a", "b"), owned["roles"], strict=True)),
                ),
            }
    finally:
        admin.dispose()
    require(all(value == 0 for value in counts.values()))
    write_new(out / "cleanup.json", counts)
    write_new(out / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(acceptance(args.out)), ensure_ascii=False, indent=2))
