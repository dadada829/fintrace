"""本机 SQLite 报告导出：字节、目标占位及逐调用终态只有一个提交点。"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import stat
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.mcp.report_types import (
    MAX_RECEIPT_BYTES,
    ReportResult,
    ReportWire,
    manifest_digest,
    request_sha256,
    validate_call_identity,
)
from app.mcp.types import ToolOutput

SCHEMA_VERSION = "p6-report-sqlite-v1"
SCHEMA_SQL = (
    "CREATE TABLE manifest (identity TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE artifacts (effect_key TEXT PRIMARY KEY, business_sha TEXT NOT NULL, "
    "principal_id TEXT NOT NULL, report_key TEXT NOT NULL, target TEXT NOT NULL, "
    "bytes_sha TEXT NOT NULL, size INTEGER NOT NULL CHECK(size>0), payload BLOB NOT NULL, "
    "created_call_id TEXT NOT NULL, UNIQUE(principal_id,target))",
    "CREATE TABLE calls (call_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, "
    "request_sha TEXT NOT NULL, response TEXT NOT NULL)",
    "CREATE TRIGGER artifact_no_update BEFORE UPDATE ON artifacts "
    "BEGIN SELECT RAISE(ABORT,'immutable artifact'); END",
    "CREATE TRIGGER artifact_no_delete BEFORE DELETE ON artifacts "
    "BEGIN SELECT RAISE(ABORT,'immutable artifact'); END",
    "CREATE TRIGGER call_no_update BEFORE UPDATE ON calls "
    "BEGIN SELECT RAISE(ABORT,'immutable terminal'); END",
    "CREATE TRIGGER call_no_delete BEFORE DELETE ON calls "
    "BEGIN SELECT RAISE(ABORT,'immutable terminal'); END",
)


class ReportStoreError(RuntimeError):
    """没有可提交的权威终态，网关必须保留 unknown。"""


class ReportArtifactNotFound(ReportStoreError):  # noqa: N818 - 保留内容读取端已使用的异常接口
    """没有匹配部署/主体/报告的导出产物。"""


def checked_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise ReportStoreError("报告数据库必须使用冻结的绝对路径")
    for candidate in (path, *path.parents):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)
        ):
            raise ReportStoreError("报告数据库路径包含重解析点")
    return path


def initialize_store(manifest: dict[str, Any]) -> None:
    """仅部署 CLI 显式初始化；排他创建，失败文件保留，运行时不能自动建空库。"""
    path = checked_path(manifest["database_file"])
    if not path.parent.exists():
        path.parent.mkdir(mode=0o700)
    if any(path.parent.iterdir()):
        raise ReportStoreError("必须在空的自有目录初始化报告数据库")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    os.close(fd)
    connection = sqlite3.connect(str(path), isolation_level=None)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA_SQL:
            connection.execute(statement)
        connection.executemany(
            "INSERT INTO manifest(identity,value) VALUES (?,?)",
            [
                ("schema", SCHEMA_VERSION),
                ("digest", manifest_digest(manifest)),
            ],
        )
        connection.commit()
    finally:
        connection.close()


class ReportStore:
    def __init__(self, manifest: dict[str, Any], *, readonly: bool = False) -> None:
        self.manifest = dict(manifest)
        self.readonly = readonly
        self.path = checked_path(manifest["database_file"])
        with self.connection() as connection:
            if not readonly and connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ReportStoreError("报告数据库完整性检查失败")

    @contextlib.contextmanager
    def connection(self, *, readonly: bool = False) -> Iterator[sqlite3.Connection]:
        path = checked_path(str(self.path))
        for suffix in ("-wal", "-shm"):
            checked_path(str(path) + suffix)
        if not path.is_file():
            raise ReportStoreError("报告数据库缺失，禁止自动重建")
        readonly = readonly or self.readonly
        connection = sqlite3.connect(
            path.as_uri() + ("?mode=ro" if readonly else "?mode=rw"),
            uri=True,
            timeout=self.manifest["call_timeout_s"],
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        try:
            if not readonly:
                connection.execute("PRAGMA synchronous=FULL")
            if connection.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
                raise ReportStoreError("报告数据库未使用冻结的 WAL 模式")
            identity = dict(connection.execute("SELECT identity,value FROM manifest").fetchall())
            if identity != {"schema": SCHEMA_VERSION, "digest": manifest_digest(self.manifest)}:
                raise ReportStoreError("报告存储身份或部署清单不一致")
            yield connection
        finally:
            if connection.in_transaction:
                connection.rollback()
            connection.close()

    def _validated_response(
        self, connection: sqlite3.Connection, row: sqlite3.Row
    ) -> dict[str, Any]:
        if len(row["response"].encode("utf-8")) > MAX_RECEIPT_BYTES:
            raise ReportStoreError("持久终态超过冻结上限")
        try:
            output = ToolOutput.model_validate(json.loads(row["response"]))
            result = ReportResult.model_validate(output.result)
        except (ValueError, TypeError, UnicodeError):
            raise ReportStoreError("持久终态不符合冻结契约") from None
        if (
            result.call_id != row["call_id"]
            or result.call_id != output.receipt.get("call_id")
            or result.request_fingerprint != row["fingerprint"]
            or result.request_sha256 != row["request_sha"]
            or output.request_fingerprint != result.request_fingerprint
            or output.tool != "export_report"
            or not output.ok
            or output.receipt.get("request_fingerprint") != result.request_fingerprint
            or result.deployment_id != self.manifest["deployment_id"]
            or result.storage_id != self.manifest["storage_id"]
            or output.usage.tokens != 0
            or output.usage.tool_calls != 1
            or set(output.receipt) != {"call_id", "request_fingerprint", "sent_at"}
            or not isinstance(output.receipt["sent_at"], str)
        ):
            raise ReportStoreError("持久回执身份不一致")
        if result.artifact_ref is not None:
            data = self._read_artifact(
                connection, result.artifact_ref, result.principal_id, result.report_key
            )
            if (
                len(data) != result.exported_bytes
                or hashlib.sha256(data).hexdigest() != result.bytes_sha256
            ):
                raise ReportStoreError("持久回执与产物不一致")
            artifact = connection.execute(
                "SELECT * FROM artifacts WHERE effect_key=?", (result.artifact_ref,)
            ).fetchone()
            if artifact is None or (
                artifact["business_sha"] != result.business_sha256
                or artifact["target"] != result.target
                or artifact["created_call_id"] != result.created_call_id
            ):
                raise ReportStoreError("持久回执与产物来源或目标不一致")
        return output.model_dump(mode="json")

    def execute(self, wire: ReportWire, *, call_id: str, fingerprint: str) -> dict[str, Any]:
        validate_call_identity(call_id, fingerprint)
        if (
            wire.deployment_id != self.manifest["deployment_id"]
            or wire.storage_id != self.manifest["storage_id"]
        ):
            raise ReportStoreError("请求的部署/存储身份不一致")
        data = wire.checked_bytes()
        request_sha = request_sha256(wire, call_id, fingerprint)
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            old = connection.execute("SELECT * FROM calls WHERE call_id=?", (call_id,)).fetchone()
            if old is not None:
                if old["fingerprint"] != fingerprint or old["request_sha"] != request_sha:
                    raise ReportStoreError("同一调用身份绑定不同请求，拒绝覆盖终态")
                return self._validated_response(connection, old)
            if (
                connection.execute("SELECT count(*) FROM calls").fetchone()[0]
                >= self.manifest["max_receipt_rows"]
            ):
                raise ReportStoreError("回执容量耗尽，不能伪造拒绝证明")
            artifact = connection.execute(
                "SELECT * FROM artifacts WHERE effect_key=?", (wire.effect_key,)
            ).fetchone()
            reason = "none"
            if artifact is not None:
                if (
                    artifact["business_sha"] != wire.business_sha256
                    or artifact["payload"] != data
                    or artifact["principal_id"] != wire.principal_id
                    or artifact["report_key"] != wire.intent.report_id
                    or artifact["target"] != wire.intent.target
                    or artifact["bytes_sha"] != wire.intent.bytes_sha256
                    or artifact["size"] != len(data)
                ):
                    reason = "effect_conflict"
            elif connection.execute(
                "SELECT 1 FROM artifacts WHERE principal_id=? AND target=?",
                (wire.principal_id, wire.intent.target),
            ).fetchone():
                reason = "target_conflict"
            elif (
                connection.execute("SELECT coalesce(sum(size),0) FROM artifacts").fetchone()[0]
                + len(data)
                > self.manifest["max_storage_bytes"]
            ):
                reason = "quota_exhausted"
            result = {
                "schema_version": "p6-report-result-v1",
                "capability_version": "local-report-json-v1",
                "serialization_version": wire.intent.serialization_version,
                "final": True,
                "artifact_ref": None,
                "created_call_id": None,
                "deployment_id": wire.deployment_id,
                "storage_id": wire.storage_id,
                "call_id": call_id,
                "request_fingerprint": fingerprint,
                "request_sha256": request_sha,
                "principal_id": wire.principal_id,
                "report_key": wire.intent.report_id,
                "effect_key": wire.effect_key,
                "business_sha256": wire.business_sha256,
                "published_sha256": wire.intent.report_sha256,
                "bytes_sha256": wire.intent.bytes_sha256,
                "target": wire.intent.target,
                "reason": reason,
                "exported_bytes": 0,
                "new_stored_bytes": 0,
                "outcome": "rejected_not_executed",
            }
            if reason == "none":
                created_call_id = artifact["created_call_id"] if artifact else call_id
                result.update(
                    outcome="reused" if artifact else "created",
                    artifact_ref=wire.effect_key,
                    created_call_id=created_call_id,
                    exported_bytes=len(data),
                    new_stored_bytes=0 if artifact else len(data),
                )
                if artifact is None:
                    connection.execute(
                        "INSERT INTO artifacts VALUES (?,?,?,?,?,?,?,?,?)",
                        (
                            wire.effect_key,
                            wire.business_sha256,
                            wire.principal_id,
                            wire.intent.report_id,
                            wire.intent.target,
                            wire.intent.bytes_sha256,
                            len(data),
                            data,
                            call_id,
                        ),
                    )
            checked = ReportResult.model_validate(result)
            output = ToolOutput.model_validate(
                {
                    "ok": True,
                    "tool": "export_report",
                    "request_fingerprint": fingerprint,
                    "result": checked.model_dump(mode="json"),
                    "usage": {"tokens": 0, "tool_calls": 1},
                    "receipt": {
                        "call_id": call_id,
                        "request_fingerprint": fingerprint,
                        "sent_at": datetime.now(UTC).isoformat(),
                    },
                }
            ).model_dump(mode="json")
            encoded = json.dumps(output, ensure_ascii=False, separators=(",", ":"))
            if len(encoded.encode()) > MAX_RECEIPT_BYTES:
                raise ReportStoreError("终态回执超过冻结上限")
            connection.execute(
                "INSERT INTO calls VALUES (?,?,?,?)", (call_id, fingerprint, request_sha, encoded)
            )
            connection.commit()
            return output

    def lookup(self, call_id: str, fingerprint: str) -> dict[str, Any] | None:
        validate_call_identity(call_id, fingerprint)
        with self.connection(readonly=True) as connection:
            row = connection.execute("SELECT * FROM calls WHERE call_id=?", (call_id,)).fetchone()
            if row is None:
                return None
            if row["fingerprint"] != fingerprint:
                raise ReportStoreError("查询与原调用指纹不一致")
            return self._validated_response(connection, row)

    @staticmethod
    def _read_artifact(
        connection: sqlite3.Connection, ref: str, principal_id: str, report_key: str
    ) -> bytes:
        row = connection.execute(
            "SELECT * FROM artifacts WHERE effect_key=? AND principal_id=? AND report_key=?",
            (ref, principal_id, report_key),
        ).fetchone()
        if row is None:
            raise ReportArtifactNotFound("导出产物不存在")
        if not isinstance(row["payload"], bytes):
            raise ReportStoreError("已存报告不是受管字节")
        data = bytes(row["payload"])
        if len(data) != row["size"] or hashlib.sha256(data).hexdigest() != row["bytes_sha"]:
            raise ReportStoreError("已存报告字节身份不一致")
        return data

    def read(self, ref: str, principal_id: str, report_key: str) -> bytes:
        with self.connection(readonly=True) as connection:
            return self._read_artifact(connection, ref, principal_id, report_key)
