"""Single-host source journal shared by discovery and the internal downloader.

SQLite owns HTTP counters/receipts, never FinTrace documents. A kernel file lock
serializes transfers across processes; it is released on process exit. Unknown
requests remain charged and are not automatically resent.
"""

from __future__ import annotations

import asyncio
import errno
import hashlib
import json
import sqlite3
import sys
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, closing, contextmanager
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import Field

from app.acquisition.contracts import FrozenModel, SourcePolicy, digest


class SourceLimitError(ValueError):
    pass


class SourceUnknownError(RuntimeError):
    pass


STATUS_DDL = """
    CREATE TABLE IF NOT EXISTS source_status_events (
        version INTEGER PRIMARY KEY AUTOINCREMENT,
        enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
        reason TEXT NOT NULL, actor TEXT NOT NULL, changed_at REAL NOT NULL
    )
"""


class SourceDeployment(FrozenModel):
    version: Literal["acquisition-source-v1"] = "acquisition-source-v1"
    deployment_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    root: str
    enabled: bool = False
    mode: Literal["development"] = "development"
    policy: SourcePolicy


class SourceStore:
    def __init__(self, manifest_path: Path, expected_sha256: str) -> None:
        self.path, self.expected_sha256 = manifest_path.resolve(), expected_sha256
        self.manifest = self.read_manifest()
        self.root = Path(self.manifest.root)
        if not self.root.is_absolute():
            raise ValueError("来源存储目录必须使用绝对路径")
        self.database = self.root / "source.sqlite3"
        with self.connect() as conn:
            row = conn.execute("SELECT deployment_id FROM deployment").fetchone()
            if row is None or row[0] != self.manifest.deployment_id:
                raise ValueError("来源存储身份不一致")

    @classmethod
    def initialize(cls, path: Path, expected_sha256: str) -> SourceStore:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("来源部署清单摘要不一致")
        manifest = SourceDeployment.model_validate_json(raw)
        root = Path(manifest.root)
        if not root.is_absolute():
            raise ValueError("来源存储目录必须使用绝对路径")
        root.mkdir(parents=True, exist_ok=True)
        database = root / "source.sqlite3"
        # Explicit initialization only. Opening a worker never creates a new
        # empty journal and therefore cannot silently replenish quotas.
        with database.open("xb"):
            pass
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.executescript("""
                CREATE TABLE deployment (deployment_id TEXT PRIMARY KEY);
                CREATE TABLE tasks (
                    task_id TEXT PRIMARY KEY, scope_sha TEXT NOT NULL,
                    policy_sha TEXT NOT NULL, max_requests INTEGER NOT NULL
                );
                CREATE TABLE requests (
                    request_key TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id),
                    purpose TEXT NOT NULL, url TEXT NOT NULL, request_sha TEXT NOT NULL,
                    state TEXT NOT NULL, observed_bytes INTEGER NOT NULL DEFAULT 0,
                    byte_count INTEGER, body_sha TEXT, status_code INTEGER,
                    receipt TEXT, started_at REAL NOT NULL, finished_at REAL
                );
                CREATE TABLE calls (
                    fingerprint TEXT PRIMARY KEY, call_id TEXT NOT NULL, tool TEXT NOT NULL,
                    input_sha TEXT NOT NULL, state TEXT NOT NULL, output TEXT
                );
                CREATE TABLE pacing (singleton INTEGER PRIMARY KEY, finished_at REAL NOT NULL);
                INSERT INTO pacing VALUES (1, 0);
            """)
            conn.execute("INSERT INTO deployment VALUES (?)", (manifest.deployment_id,))
        for name in ("metadata", "files", "partial"):
            (root / name).mkdir()
        return cls(path, expected_sha256)

    def read_manifest(self) -> SourceDeployment:
        raw = self.path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.expected_sha256:
            raise SourceLimitError("来源部署配置已变更，停止新的发送")
        return SourceDeployment.model_validate_json(raw)

    def require_enabled(self) -> None:
        if not self.read_manifest().enabled:
            raise SourceLimitError("该来源当前停用")
        with self.connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_status_events'"
            ).fetchone()
            status = (
                conn.execute(
                    "SELECT enabled FROM source_status_events ORDER BY version DESC LIMIT 1"
                ).fetchone()
                if exists
                else None
            )
        if status is not None and not status[0]:
            raise SourceLimitError("该来源当前停用")

    async def set_enabled(self, enabled: bool, *, actor: str, reason: str) -> dict[str, Any]:
        """仅供部署方 CLI；显式追加可回查状态，不修改不可变清单或补充配额。"""
        if not actor.strip() or not reason.strip():
            raise ValueError("来源状态变更需要操作者与原因")
        async with self.transfer_lock():
            manifest = self.read_manifest()
            if enabled and not manifest.enabled:
                raise SourceLimitError("不可用状态记录启用未获部署清单授权的来源")
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                # 旧账目只在显式管理操作中升级，普通启动/读取从不创建表。
                conn.execute(STATUS_DDL)
                changed_at = time.time()
                cursor = conn.execute(
                    "INSERT INTO source_status_events(enabled,reason,actor,changed_at) "
                    "VALUES (?,?,?,?)",
                    (int(enabled), reason, actor, changed_at),
                )
                return {
                    "version": cursor.lastrowid,
                    "enabled": enabled,
                    "actor": actor,
                    "reason": reason,
                    "changed_at": changed_at,
                }

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with (
            closing(
                sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=30)
            ) as conn,
            conn,
        ):
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn

    def register_task(self, task_id: str, scope: dict[str, Any]) -> None:
        policy = self.manifest.policy
        with self.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO tasks VALUES (?, ?, ?, ?)",
                (task_id, digest(scope), policy.sha256, policy.max_http_requests),
            )
            row = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if (row["scope_sha"], row["policy_sha"]) != (digest(scope), policy.sha256):
                raise SourceLimitError("原获取任务的范围或来源配置发生变化")

    @asynccontextmanager
    async def transfer_lock(self) -> AsyncIterator[None]:
        stream = (self.root / "transfer.lock").open("a+b")
        locked = False
        try:
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            while not locked:
                stream.seek(0)
                try:
                    if sys.platform == "win32":
                        import msvcrt

                        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    await asyncio.sleep(0.05)
            yield
        finally:
            if locked:
                stream.seek(0)
                if sys.platform == "win32":
                    import msvcrt

                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            stream.close()

    async def pace(self) -> None:
        with self.connect() as conn:
            last = conn.execute("SELECT finished_at FROM pacing WHERE singleton=1").fetchone()[0]
        await asyncio.sleep(max(0.0, last + self.manifest.policy.request_interval_s - time.time()))

    def reserve(
        self, task_id: str, request_key: str, purpose: str, url: str, request_sha: str
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute(
                "SELECT * FROM requests WHERE request_key=?", (request_key,)
            ).fetchone()
            if prior is not None:
                if (prior["task_id"], prior["url"], prior["purpose"], prior["request_sha"]) != (
                    task_id,
                    url,
                    purpose,
                    request_sha,
                ):
                    raise SourceLimitError("原来源请求身份发生变化")
                if prior["state"] != "completed":
                    raise SourceUnknownError("原 HTTP 请求没有完整回执，保留消耗且不盲重发")
                return cast(dict[str, Any], json.loads(prior["receipt"]))
            self.require_enabled()
            task = conn.execute(
                "SELECT max_requests FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            used = conn.execute(
                "SELECT count(*) FROM requests WHERE task_id=?", (task_id,)
            ).fetchone()[0]
            if task is None or used >= task[0]:
                raise SourceLimitError("获取任务 HTTP 请求额度已耗尽或未登记")
            conn.execute(
                "INSERT INTO requests(request_key,task_id,purpose,url,request_sha,"
                "state,started_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (request_key, task_id, purpose, url, request_sha, "dispatched", time.time()),
            )
        return None

    def observe(self, request_key: str, byte_count: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE requests SET observed_bytes=? WHERE request_key=?",
                (byte_count, request_key),
            )

    def request_receipt(self, request_key: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT state,receipt FROM requests WHERE request_key=?", (request_key,)
            ).fetchone()
            if row is None or row["state"] != "completed":
                return None
            return cast(dict[str, Any], json.loads(row["receipt"]))

    def finish(self, request_key: str, receipt: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE requests SET state='completed',byte_count=?,body_sha=?,status_code=?,"
                "receipt=?,finished_at=? WHERE request_key=?",
                (
                    receipt["byte_count"],
                    receipt["sha256"],
                    receipt["status_code"],
                    json.dumps(receipt),
                    time.time(),
                    request_key,
                ),
            )

    def finish_interval(self) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE pacing SET finished_at=? WHERE singleton=1", (time.time(),))

    def usage(self, task_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT count(*),sum(byte_count),sum(state!='completed'),sum(observed_bytes) "
                "FROM requests WHERE task_id=?",
                (task_id,),
            ).fetchone()
            return {
                "http_requests": row[0],
                "confirmed_bytes": row[1] or 0,
                "unconfirmed_requests": row[2] or 0,
                "observed_bytes": row[3] or 0,
            }

    def cleanup_expired(self) -> int:
        """Caller holds transfer_lock; journals and counters are never pruned."""
        cutoff = time.time() - self.manifest.policy.retention_hours * 3600
        removed = 0
        for name in ("metadata", "files", "partial"):
            for path in (self.root / name).iterdir():
                if path.is_file() and path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed += 1
        return removed

    def staging_bytes(self) -> int:
        return sum(
            p.stat().st_size
            for name in ("metadata", "files", "partial")
            for p in (self.root / name).iterdir()
            if p.is_file()
        )

    def call(self, fingerprint: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM calls WHERE fingerprint=?", (fingerprint,)).fetchone()
            return dict(row) if row is not None else None

    def begin_call(
        self, fingerprint: str, call_id: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute(
                "SELECT * FROM calls WHERE fingerprint=?", (fingerprint,)
            ).fetchone()
            if prior is not None:
                if (prior["call_id"], prior["tool"], prior["input_sha"]) != (
                    call_id,
                    tool,
                    digest(arguments),
                ):
                    raise ValueError("MCP 原调用身份或输入发生变化")
                if prior["state"] != "completed":
                    raise SourceUnknownError("MCP 原调用尚无完整回执，不重新发送")
                return cast(dict[str, Any], json.loads(prior["output"]))
            conn.execute(
                "INSERT INTO calls VALUES (?,?,?,?,?,NULL)",
                (fingerprint, call_id, tool, digest(arguments), "started"),
            )
            return None

    def complete_call(self, fingerprint: str, output: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE calls SET state='completed',output=? WHERE fingerprint=?",
                (json.dumps(output, ensure_ascii=False), fingerprint),
            )
