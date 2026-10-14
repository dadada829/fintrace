"""Task 6：正式公开评测的实库只读快照入口；校验成功前不发放上下文。"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config.manager import ConfigManager
from scripts.p3_build_corpus_manifest import (
    ROOT,
    ContainerEvidence,
    CorpusManifest,
    binding_inputs,
    capture_corpus,
    public_connection,
    row_inventory,
)
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_public_corpus import runtime_dsn
from scripts.p3_public_preaccept import candidate_code
from scripts.p3_split_gold import write_new


class CorpusInvalidError(ValueError):
    """当前数据、环境或绑定改变；整个评测结果无效。"""


def container_snapshot() -> ContainerEvidence:
    # 正式公开入口走工程身份的固定只读助手，不要求工程方持有 root SSH。
    helper = "/usr/local/sbin/fintrace-public-container-snapshot"
    expected = content_sha256((ROOT / "scripts/p3_public_container_snapshot.sh").read_bytes())
    command = "sha256sum " + helper + "; sudo -n " + helper
    result = subprocess.run(
        [
            shutil.which("ssh") or "C:/Windows/System32/OpenSSH/ssh.exe",
            "-i",
            os.environ.get(
                "FINTRACE_P3_PUBLIC_METADATA_SSH_KEY", str(Path.home() / ".ssh/fintrace_engineer")
            ),
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ConnectTimeout=8",
            "-o",
            "ForwardAgent=no",
            "fintrace-engineer@192.168.100.128",
            command,
        ],
        capture_output=True,
        timeout=30,
        check=True,
    )
    digest_line, body = result.stdout.split(b"\n", 1)
    if digest_line.split()[0].decode("ascii") != expected:
        raise CorpusInvalidError("public_metadata_helper_changed")
    return ContainerEvidence.model_validate_json(body)


def file_sha(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as f:
        while data := f.read(1024 * 1024):
            digest.update(data)
    return digest.hexdigest()


def load_manifest(path: Path) -> CorpusManifest:
    manifest = CorpusManifest.model_validate_json(path.read_bytes())
    files = json.loads((path.parent / "files.sha256.json").read_bytes())
    if set(files) != {"manifest.json", "chunks.jsonl"}:
        raise CorpusInvalidError("corpus_snapshot_file_set_changed")
    for name, expected in files.items():
        if file_sha(path.parent / name) != expected:
            raise CorpusInvalidError("corpus_snapshot_bytes_changed")
    if files["chunks.jsonl"] != manifest.corpus.chunks_snapshot_sha256:
        raise CorpusInvalidError("corpus_chunk_manifest_changed")
    return manifest


def require_same(expected: Any, actual: Any) -> None:
    if expected != actual:
        raise CorpusInvalidError("live_corpus_or_environment_changed")


_TOKEN = object()


class ValidatedCorpus:
    def __init__(self, token: object, conn: Any, manifest: CorpusManifest, snapshot: str) -> None:
        if token is not _TOKEN:
            raise CorpusInvalidError("validated_context_requires_live_guard")
        self.connection, self.manifest, self.snapshot = conn, manifest, snapshot
        self.active = True
        self.receipt: dict[str, Any] | None = None

    def require_active(self) -> None:
        if not self.active:
            raise CorpusInvalidError("validated_context_expired")

    def async_engine(
        self, *, transaction_start: Literal["separate", "driver"] = "separate"
    ) -> AsyncEngine:
        self.require_active()
        if not re.fullmatch(r"[0-9A-Fa-f]+-[0-9A-Fa-f]+-[0-9]+", self.snapshot):
            raise CorpusInvalidError("database_snapshot_identifier_invalid")
        if transaction_start not in {"separate", "driver"}:
            raise CorpusInvalidError("database_transaction_start_invalid")
        if transaction_start == "driver":
            # 启动包钉只读默认值；驱动 BEGIN 自带隔离级别，省去独立 SET。
            # 只用于当前只读评测引擎；仍在第一次查询前导入同一个快照。
            engine = create_async_engine(
                runtime_dsn("reader"),
                isolation_level="REPEATABLE READ",
                connect_args={
                    "timeout": 10,
                    "server_settings": {"default_transaction_read_only": "on"},
                },
            )
        else:
            engine = create_async_engine(runtime_dsn("reader"), connect_args={"timeout": 10})

        @event.listens_for(engine.sync_engine, "begin")
        def import_snapshot(connection: Any) -> None:
            self.require_active()
            if transaction_start == "separate":
                connection.exec_driver_sql(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                )
            connection.exec_driver_sql("SET TRANSACTION SNAPSHOT '" + self.snapshot + "'")

        return engine


@contextmanager
def corpus_guard(
    manifest_path: Path,
    binding: Path,
    *,
    audit_directory: Path | None = None,
    guard_original_store: bool = False,
) -> Iterator[ValidatedCorpus]:
    manifest = load_manifest(manifest_path)
    recipe, hashes = binding_inputs(binding)
    require_same(manifest.input_bindings, hashes)
    candidate = candidate_code(recipe)
    config_sha = canonical_sha256(ConfigManager().file.model_dump(mode="json"))
    tool_files = {
        p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes())
        for p in sorted(
            [*(ROOT / "scripts").glob("p3_*.py"), ROOT / "scripts/p3_public_container_snapshot.sh"]
        )
    }
    with public_connection() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        before = capture_corpus(conn, recipe, container_snapshot())
        originals_before = (
            {
                name: row_inventory(conn, name).model_dump(mode="json")
                for name in ("ingest_jobs", "ingest_events")
            }
            if guard_original_store
            else None
        )
        if audit_directory is not None:
            write_new(audit_directory / "before.json", before.model_dump(mode="json"))
            if originals_before is not None:
                write_new(audit_directory / "original-store-before.json", originals_before)
        require_same(manifest.corpus, before)
        row = conn.execute("SELECT pg_export_snapshot() AS snapshot").fetchone()
        if row is None:
            raise CorpusInvalidError("database_snapshot_missing")
        snapshot = row["snapshot"]
        context = ValidatedCorpus(_TOKEN, conn, manifest, snapshot)
        try:
            yield context
            # 用新快照检测运行期间的写入，不能拿原事务重复读冒充 after 检查。
            with public_connection() as after_conn:
                after_conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                after = capture_corpus(after_conn, recipe, container_snapshot())
                originals_after = (
                    {
                        name: row_inventory(after_conn, name).model_dump(mode="json")
                        for name in ("ingest_jobs", "ingest_events")
                    }
                    if guard_original_store
                    else None
                )
            if audit_directory is not None:
                write_new(audit_directory / "after.json", after.model_dump(mode="json"))
                if originals_after is not None:
                    write_new(audit_directory / "original-store-after.json", originals_after)
            require_same(before, after)
            require_same(originals_before, originals_after)
            require_same(hashes, binding_inputs(binding)[1])
            require_same(candidate, candidate_code(recipe))
            require_same(config_sha, canonical_sha256(ConfigManager().file.model_dump(mode="json")))
            require_same(manifest, load_manifest(manifest_path))
            require_same(
                tool_files,
                {
                    p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes())
                    for p in sorted(
                        [
                            *(ROOT / "scripts").glob("p3_*.py"),
                            ROOT / "scripts/p3_public_container_snapshot.sh",
                        ]
                    )
                },
            )
            context.receipt = {
                "schema_version": "p3-live-corpus-guard-receipt-v1",
                "corpus_sha256": manifest.corpus_sha256,
                "candidate_code_sha256": candidate["code_sha256"],
                "evaluator_code_sha256": canonical_sha256(tool_files),
                "model_config_sha256": config_sha,
                "public_metadata_role": "fintrace-engineer",
                "public_metadata_helper_sha256": content_sha256(
                    (ROOT / "scripts/p3_public_container_snapshot.sh").read_bytes()
                ),
                "before_after_equal": True,
                "database_snapshot_shared": True,
                "private_holdout_read": False,
                "formal_acceptance": False,
            }
            if originals_before is not None:
                context.receipt["original_store_before_after_equal"] = True
                context.receipt["original_store_sha256"] = canonical_sha256(originals_before)
        finally:
            context.active = False
