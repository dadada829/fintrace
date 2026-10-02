"""真实 Uvicorn/HTTP/PG/OCR：三类上传、进程终止后恢复、SSE 与幂等。

所有业务写入随机 schema；默认关闭外部模型密钥，--with-provider 额外验真实向量。
OCR 使用冻结的真实 CPU 权重。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection
from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.main import create_app

MODELS = (Document, Page, Block, Table, TableCell, Chunk)


def counts(connection) -> dict:
    return {
        model.__tablename__: connection.scalar(select(func.count()).select_from(model))
        for model in MODELS
    }


def worker(schema: str, port: int, pause: bool, with_provider: bool) -> int:
    for name in ("LLM_API_KEY", "EMBEDDING_API_KEY", "RERANK_API_KEY"):
        if name != "EMBEDDING_API_KEY" or not with_provider:
            os.environ[f"FINTRACE_{name}"] = ""
    env = EnvSettings(redis_enabled=False, log_level="ERROR")
    engine = create_async_engine(
        env.database_url,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    manager = ConfigManager(
        env,
        file_config=ConfigFile(ingest=IngestSection(sse_poll_s=0.03, sse_heartbeat_s=0.2)),
    )
    app = create_app(env, config=manager, load_db_overrides=False, ingest_session_factory=factory)
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        try:
            async with original(application):
                if pause:
                    parser = application.state.ingest.parser

                    def paused_parser(data, **kwargs):
                        callback = kwargs["on_page"]

                        def checkpoint(processed, total):
                            callback(processed, total)
                            # 可复现的真实解析提交窗口；只用于测试进程终止。
                            time.sleep(10)

                        return parser(data, **{**kwargs, "on_page": checkpoint})

                    application.state.ingest.parser = paused_parser
                yield
        finally:
            await engine.dispose()

    app.router.lifespan_context = lifespan
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="error")
    return 0


def launch(schema: str, port: int, *, pause: bool = False, with_provider: bool = False):
    path = ROOT / f"backend/var/p1-review/http-worker-{port}.log"
    output = path.open("ab")
    command = [
        sys.executable,
        __file__,
        "--worker",
        "--schema",
        schema,
        "--port",
        str(port),
    ]
    if pause:
        command.append("--pause-page")
    if with_provider:
        command.append("--with-provider")
    process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, cwd=ROOT)
    deadline = time.monotonic() + 60
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=2) as client:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"工作进程提前退出：{path}")
            try:
                if client.get("/healthz").status_code == 200:
                    return process, output
            except httpx.HTTPError:
                pass
            time.sleep(0.05)
    process.kill()
    process.wait(timeout=15)
    output.close()
    raise RuntimeError("Uvicorn 未按期启动")


def wait_job(client: httpx.Client, job_id: str) -> dict:
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/ingest-jobs/{job_id}")
        response.raise_for_status()
        job = response.json()["data"]
        if job["status"] in {"succeeded", "failed"}:
            if job["status"] != "succeeded":
                raise RuntimeError(f"摄取失败：{job}")
            return job
        time.sleep(0.05)
    raise TimeoutError("摄取未按期结束")


def upload(client: httpx.Client, path: Path) -> str:
    response = client.post("/api/v1/documents", files={"file": (path.name, path.read_bytes())})
    if response.status_code != 202:
        raise RuntimeError(f"上传失败：{response.status_code} {response.text}")
    return response.json()["data"]["job_id"]


def replay_ids(client: httpx.Client, job_id: str, cursor: int = 0) -> list[int]:
    response = client.get(f"/api/v1/ingest-events/{job_id}", headers={"Last-Event-ID": str(cursor)})
    response.raise_for_status()
    return [int(line[4:]) for line in response.text.splitlines() if line.startswith("id: ")]


def probe(with_provider: bool) -> int:
    schema = "p1_http_" + uuid.uuid4().hex
    admin = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    process = output = None
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with admin.begin() as connection:
        before_public = counts(connection)
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
        Base.metadata.create_all(connection, checkfirst=False)
    fixtures = json.loads(
        (ROOT / "backend/tests/fixtures/p1/upload-cases-v1.json").read_text(encoding="utf-8")
    )["cases"]
    rows = []
    try:
        process, output = launch(schema, port, pause=True, with_provider=with_provider)
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=300) as client:
            interrupted = upload(client, ROOT / fixtures[0]["path"])
            cursor = 0
            checkpoint_seen = heartbeat_seen = False
            with client.stream("GET", f"/api/v1/ingest-events/{interrupted}") as stream:
                for line in stream.iter_lines():
                    if line.startswith("id: "):
                        cursor = int(line[4:])
                    checkpoint_seen |= line == "event: page_parsed"
                    heartbeat_seen |= line.startswith(": heartbeat")
                    if checkpoint_seen and heartbeat_seen:
                        break
            if not checkpoint_seen or not heartbeat_seen:
                raise RuntimeError("未命中真实页进度/心跳窗口")
            before_crash = client.get(f"/api/v1/ingest-jobs/{interrupted}").json()["data"]
            if before_crash["status"] != "running" or before_crash["doc_id"] is not None:
                raise RuntimeError("进程终止窗口不是解析提交前")
        process.kill()
        process.wait(timeout=15)
        output.close()
        process, output = launch(schema, port, with_provider=with_provider)
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=300) as client:
            resumed = client.post(f"/api/v1/ingest-jobs/{interrupted}/resume")
            resumed.raise_for_status()
            recovered = wait_job(client, interrupted)
            if recovered["attempt"] != 2:
                raise RuntimeError("进程终止恢复没有计入新 attempt")
            replay = replay_ids(client, interrupted, cursor)
            if replay != list(range(cursor + 1, recovered["last_event_id"] + 1)):
                raise RuntimeError("真实断线重放丢失或重复事件")
            print(
                json.dumps(
                    {
                        "crash_recovery": "PASS",
                        "checkpoint": before_crash,
                        "recovered": recovered,
                        "resume_cursor": cursor,
                        "replayed_ids": replay,
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            paths = [
                (ROOT / f"backend/var/samples/html/{key}.htm", "html", None)
                for key in ("aapl-10k", "msft-10k", "jpm-10k")
            ]
            paths.extend((ROOT / item["path"], item["mode"], item) for item in fixtures)
            for path, kind, fixture in paths:
                data = path.read_bytes()
                if fixture and hashlib.sha256(data).hexdigest() != fixture["sha256"]:
                    raise ValueError("封存上传输入 hash 不一致")
                job = wait_job(client, upload(client, path))
                ids = replay_ids(client, job["job_id"])
                if ids != list(range(1, job["last_event_id"] + 1)):
                    raise RuntimeError("完整 SSE 事件序列不连续")
                # 每个合法断点回读，包括首/中/末，证明每一条事件可从水位恢复。
                for cursor in range(len(ids) + 1):
                    if replay_ids(client, job["job_id"], cursor) != ids[cursor:]:
                        raise RuntimeError("SSE 后缀重放错误")
                with admin.connect() as connection:
                    connection.execute(text(f'SET search_path TO "{schema}",public'))
                    doc = connection.execute(
                        select(Document.source_kind, Document.extractor).where(
                            Document.doc_id == uuid.UUID(job["doc_id"])
                        )
                    ).one()
                    stored_text = " ".join(
                        value or ""
                        for value in connection.scalars(
                            select(Block.text).where(Block.doc_id == uuid.UUID(job["doc_id"]))
                        ).all()
                        + connection.scalars(
                            select(TableCell.raw_text)
                            .join(Table, Table.table_id == TableCell.table_id)
                            .where(Table.doc_id == uuid.UUID(job["doc_id"]))
                        ).all()
                    )
                    if kind == "scan" and (
                        doc.source_kind.value != "scanned_pdf" or doc.extractor.value != "rapidocr"
                    ):
                        raise RuntimeError("扫描来源未明确记录")
                    if fixture and not all(
                        token in stored_text for token in fixture["expected_contains"]
                    ):
                        raise RuntimeError("原页关键标签未进入可检索文本")
                    before = counts(connection)
                repeated = wait_job(client, upload(client, path))
                with admin.connect() as connection:
                    connection.execute(text(f'SET search_path TO "{schema}",public'))
                    after = counts(connection)
                if repeated["doc_id"] != job["doc_id"] or before != after:
                    raise RuntimeError("重复上传新增业务行")
                row = {
                    "path": str(path.relative_to(ROOT)),
                    "kind": kind,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "job": job,
                    "events": ids,
                    "idempotent_business_delta": {
                        name: after[name] - before[name] for name in before
                    },
                }
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
            if with_provider:
                from app.db.models.chunk_embeddings import ChunkEmbedding

                payload = json.loads(
                    (ROOT / "backend/tests/fixtures/p1/jpm-rowspan-tail.json").read_text(
                        encoding="utf-8"
                    )
                )["html"].encode()
                # 独立校验 schema 不共用任务输入 hash，避免并行真库回归争同一全局锁。
                # 只加 HTML 注释；原表格、数值和版面内容保持真实来源。
                payload += b"\n<!-- P1 live embedding probe -->"
                response = client.post(
                    "/api/v1/documents?embed=true",
                    files={"file": ("jpm-real-slice.htm", payload)},
                )
                response.raise_for_status()
                job = wait_job(client, response.json()["data"]["job_id"])
                with admin.connect() as connection:
                    connection.execute(text(f'SET search_path TO "{schema}",public'))
                    vectors = connection.scalar(
                        select(func.count())
                        .select_from(ChunkEmbedding)
                        .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
                        .where(Chunk.doc_id == uuid.UUID(job["doc_id"]))
                    )
                if not vectors or vectors != job["progress"]["embed"]["total"]:
                    raise RuntimeError("真实供应商向量未完整落库")
                print(
                    json.dumps(
                        {
                            "real_embedding_provider": "PASS",
                            "vectors": vectors,
                            "job": job,
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
        log_path = ROOT / f"backend/var/p1-review/http-worker-{port}.log"
        if "Exception terminating connection" in log_path.read_text(encoding="utf-8"):
            raise RuntimeError("SSE 断连取消了数据库会话清理")
        print(json.dumps({"sse_disconnect_database_cleanup": "PASS"}), flush=True)
        return 0
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
        if output is not None and not output.closed:
            output.close()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            after_public = counts(connection)
            if before_public != after_public:
                raise RuntimeError("开发库业务计数改变")
        admin.dispose()
        print(
            json.dumps(
                {
                    "public_before": before_public,
                    "public_after": after_public,
                    "schema_removed": schema,
                    "completed_uploads": len(rows),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--schema", default="")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--pause-page", action="store_true")
    parser.add_argument(
        "--with-provider",
        action="store_true",
        help="额外用已配置真实供应商向量化一个小型真实表片段",
    )
    args = parser.parse_args()
    if args.worker:
        if not re.fullmatch(r"p1_http_[0-9a-f]{32}", args.schema):
            raise ValueError("拒绝非探针 schema")
        raise SystemExit(worker(args.schema, args.port, args.pause_page, args.with_provider))
    raise SystemExit(probe(args.with_provider))
