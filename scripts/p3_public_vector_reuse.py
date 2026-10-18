"""仅复用旧公开生产库的同原件、逐字同输入、同模型向量；拒绝覆盖和近似匹配。"""

from __future__ import annotations

import argparse
import ast
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.config.manager import ConfigManager
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_public_corpus import RUNTIME, inventory, runtime_dsn
from scripts.p3_public_runtime import registered
from scripts.p3_split_gold import write_new

LEGACY = registered(os.environ.get("FINTRACE_P3_VECTOR_SOURCE_RUNTIME", "legacy-v1"))
OLD_PACKET = ROOT / (
    "docs/implementation/2026-10-10-p3-public-corpus-evidence"
    if LEGACY.name == "legacy-v1"
    else "docs/implementation/2026-10-11-p3-public-vector-binding-evidence"
)
OLD_CLIENT = ROOT / (
    "backend/tests/fixtures/p3/legacy-embedding-client-v1.snapshot.txt"
    if LEGACY.name == "legacy-v1"
    else "backend/app/embed/client.py"
)
OLD_CORPUS = (
    "ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2"
    if LEGACY.name == "legacy-v1"
    else "6a394c0d112ddbbb1cf6eeb1e90d9b1f71c05b210d98156caffbbf82bda4661f"
)


def validate_pair(source: str, target: str) -> None:
    if (source, target) not in {
        ("legacy-v1", "public-v2-20261011"),
        ("public-v2-20261011", "public-v3-sourcefix-20261011"),
        ("public-v2-20261011", "public-v4-complete-source-20261011"),
    }:
        raise ValueError("vector_reuse_source_target_pair_not_registered")


def _project_unused_sender(tree: ast.Module) -> None:
    """仅折叠已登记、默认 None 的 OQ9 扩展；任何额外差异仍进入整树比较。

    公开生产器直接构造普通客户端且未传 request_sender。这里要求六处新增语法精确
    匹配，而不是忽略整个请求函数，因此 endpoint/body/重试/解码变化仍会拒绝复用。
    """

    def dump(node: ast.AST) -> str:
        return ast.dump(node, include_attributes=False)

    imported = ast.parse("from app.utils.model_request import ModelRequestSender").body[0]
    if not any(dump(node) == dump(imported) for node in tree.body):
        return
    classes = [
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "EmbeddingClient"
    ]
    if len(classes) != 1:
        raise ValueError("legacy_vector_encoding_protocol_changed")
    client = classes[0]
    initializers = [
        node
        for node in client.body
        if isinstance(node, ast.FunctionDef) and node.name == "__init__"
    ]
    if len(initializers) != 1:
        raise ValueError("legacy_vector_encoding_protocol_changed")
    initializer = initializers[0]
    expected_function = ast.parse(
        "def f(*, request_sender: ModelRequestSender | None = None): pass"
    ).body[0]
    if not isinstance(expected_function, ast.FunctionDef):
        raise ValueError("legacy_vector_encoding_protocol_changed")
    expected_arg = expected_function.args.kwonlyargs[0]
    indices = [
        index
        for index, arg in enumerate(initializer.args.kwonlyargs)
        if arg.arg == "request_sender"
    ]
    if len(indices) != 1:
        raise ValueError("legacy_vector_encoding_protocol_changed")
    index = indices[0]
    default = initializer.args.kw_defaults[index]
    if (
        dump(initializer.args.kwonlyargs[index]) != dump(expected_arg)
        or not isinstance(default, ast.Constant)
        or default.value is not None
    ):
        raise ValueError("legacy_vector_encoding_protocol_changed")
    del initializer.args.kwonlyargs[index]
    del initializer.args.kw_defaults[index]
    expected = {
        "attribute": ast.parse("self._request_sender = request_sender").body[0],
        "url": ast.parse('url = f"{self._base_url}/embeddings"').body[0],
        "bind": ast.parse(
            "bound = self._request_sender.bind(url, body) if self._request_sender else None"
        ).body[0],
        "response": ast.parse(
            "response = await bound(client, headers=headers) if bound is not None "
            "else await client.post(url, headers=headers, json=body)"
        ).body[0],
    }
    counts = dict.fromkeys(expected, 0)

    class Projection(ast.NodeTransformer):
        def visit_Assign(self, node: ast.Assign) -> ast.AST | None:
            for key, registered_node in expected.items():
                if dump(node) != dump(registered_node):
                    continue
                counts[key] += 1
                if key == "response":
                    return ast.parse(
                        'response = await client.post(f"{self._base_url}/embeddings", '
                        "headers=headers, json=body)"
                    ).body[0]
                return None
            return self.generic_visit(node)

    for method in client.body:
        if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and method.name in (
            "__init__",
            "_request_batch",
        ):
            Projection().visit(method)
    if any(count != 1 for count in counts.values()):
        raise ValueError("legacy_vector_encoding_protocol_changed")
    tree.body = [node for node in tree.body if dump(node) != dump(imported)]


def protocol_tree(raw: bytes) -> str:
    """直接构造公开客户端时的有效协议；精确投影未使用的配置及默认计量入口。"""
    tree = ast.parse(raw)
    _project_unused_sender(tree)
    tree.body = [
        n for n in tree.body if not isinstance(n, ast.FunctionDef) or n.name != "init_embedding"
    ]
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "EmbeddingClient":
            node.body = [
                n
                for n in node.body
                if not isinstance(n, ast.FunctionDef) or n.name != "reconfigure"
            ]
    return ast.dump(tree, include_attributes=False)


def compatible(
    old: dict[str, Any], current: dict[str, Any], old_client: bytes, current_client: bytes
) -> dict[str, Any]:
    for key in ("model", "dimension", "endpoint_sha256", "config_file_sha256"):
        if old[key] != current[key]:
            raise ValueError("legacy_vector_configuration_not_identical")
    if protocol_tree(old_client) != protocol_tree(current_client):
        raise ValueError("legacy_vector_encoding_protocol_changed")
    return {
        "old_client_sha256": content_sha256(old_client),
        "current_client_sha256": content_sha256(current_client),
        "encoding_and_response_protocol_ast_identical": True,
        "excluded_unused_entries": [
            "EmbeddingClient.reconfigure",
            "init_embedding",
            "EmbeddingClient.request_sender(default=None)",
        ],
        "descriptor": current,
    }


def index_rows(
    rows: list[dict[str, Any]], *, model: str, dimension: int
) -> dict[tuple[str, str], dict[str, Any] | None]:
    result: dict[tuple[str, str], dict[str, Any] | None] = {}
    for row in rows:
        vector = json.loads(row["vector"])
        if (
            row["model"] != model
            or not isinstance(vector, list)
            or len(vector) != dimension
            or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in vector
            )
        ):
            raise ValueError("legacy_actual_vector_invalid")
        key = (row["file_hash"], row["text"])
        if key not in result:
            result[key] = row
            continue
        prior = result[key]
        if prior is None or prior["vector"] != row["vector"]:
            result[key] = None  # 同逐字输入已有不同向量，不猜一个；留给新 API。
        elif row["chunk_id"] < prior["chunk_id"]:
            result[key] = row
    return result


def old_snapshot(output: Path, name: str) -> dict[str, Any]:
    """旧目标在独立进程中显式选择，避免篡改当前新目标的注册常量。"""
    directory = output / name
    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/p3_public_corpus.py"),
            "snapshot",
            "--output",
            str(directory),
        ],
        cwd=ROOT,
        env={**os.environ, "FINTRACE_P3_PUBLIC_RUNTIME": LEGACY.name},
        capture_output=True,
        check=False,
    )
    (output / (name + ".log")).write_bytes(completed.stdout + completed.stderr)
    if completed.returncode:
        raise ValueError("legacy_public_fingerprint_probe_failed")
    result: dict[str, Any] = json.loads((directory / "corpus.json").read_bytes())
    if result["corpus_sha256"] != OLD_CORPUS:
        raise ValueError("legacy_public_vector_corpus_changed")
    return result


def reuse(output: Path, ingestion: Path) -> dict[str, Any]:
    executed_digest = content_sha256(Path(__file__).read_bytes())
    validate_pair(LEGACY.name, RUNTIME.name)
    completed = json.loads((ingestion / "ingestion.json").read_bytes())
    recipe = json.loads((ingestion / "producer.json").read_bytes())
    if (
        completed["status"] != "public_production_ingestion_complete"
        or completed["documents"] != 24
        or completed["producer_code_sha256"] != recipe["code_sha256"]
        or recipe["public_runtime"] != RUNTIME.describe()
    ):
        raise ValueError("vector_reuse_new_production_not_complete_or_wrong_target")
    for name, digest in recipe["code_files"].items():
        if content_sha256((ROOT / name).read_bytes()) != digest:
            raise ValueError("vector_reuse_new_production_code_changed")
    manifest = json.loads((OLD_PACKET / "files.sha256.json").read_bytes())
    for name in ("producer.json", "embedding-config.json", "embedding.json"):
        if content_sha256((OLD_PACKET / name).read_bytes()) != manifest[name]:
            raise ValueError("legacy_vector_production_receipt_drift")
    old_recipe = json.loads((OLD_PACKET / "producer.json").read_bytes())
    old_client = OLD_CLIENT.read_bytes()
    if content_sha256(old_client) != old_recipe["code_files"]["backend/app/embed/client.py"]:
        raise ValueError("legacy_vector_client_snapshot_drift")
    config = ConfigManager()
    descriptor = {
        "model": config.embedding_model,
        "dimension": config.file.embedding.dim,
        "endpoint_sha256": content_sha256(config.embedding_base_url.encode()),
        "config_file_sha256": content_sha256((ROOT / "backend/config.yaml").read_bytes()),
    }
    proof = compatible(
        json.loads((OLD_PACKET / "embedding-config.json").read_bytes()),
        descriptor,
        old_client,
        (ROOT / "backend/app/embed/client.py").read_bytes(),
    )
    for name in ("backend/app/embed/store.py", "backend/app/embed/constants.py"):
        if content_sha256((ROOT / name).read_bytes()) != old_recipe["code_files"][name]:
            raise ValueError("legacy_vector_store_protocol_changed")
    output.mkdir(parents=True, exist_ok=False)
    write_new(output / "compatibility.json", proof)
    before = old_snapshot(output, "legacy-before")
    sources, _ = inventory()
    old_dsn = dotenv_values(ROOT / LEGACY.private_directory / "runtime.env")[
        "FINTRACE_P3_READ_DATABASE_URL"
    ]
    if not old_dsn:
        raise ValueError("legacy_vector_reader_missing")
    LEGACY.validate(old_dsn, "reader")
    urls = [
        make_url(v).set(drivername="postgresql")
        for v in (old_dsn, runtime_dsn("reader"), runtime_dsn("writer"))
    ]
    records: list[dict[str, Any]] = []
    mapping = []
    with (
        psycopg.connect(
            urls[0].render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
        ) as old,
        psycopg.connect(
            urls[1].render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
        ) as new,
        psycopg.connect(
            urls[2].render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
        ) as writer,
    ):
        old.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        new.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        actual = new.execute("SELECT file_hash FROM documents").fetchall()
        if {r["file_hash"] for r in actual} != {s.document.source_sha256 for s in sources}:
            raise ValueError("vector_reuse_new_source_roster_drift")
        models = {r["model"] for r in new.execute("SELECT DISTINCT model FROM chunk_embeddings")}
        if models - {config.embedding_model}:
            raise ValueError("vector_reuse_existing_target_model_mismatch")
        if models:
            raise ValueError("vector_reuse_target_not_empty_requires_verified_resume")
        for conn, role, database in (
            (old, LEGACY.reader, LEGACY.target[2]),
            (new, RUNTIME.reader, RUNTIME.target[2]),
        ):
            row = conn.execute(
                "SELECT current_database() AS database,current_user AS role,"
                "current_setting('transaction_read_only') AS readonly"
            ).fetchone()
            if row != {"database": database, "role": role, "readonly": "on"}:
                raise ValueError("vector_reuse_registered_reader_identity_mismatch")
        identity = writer.execute(
            "SELECT current_database() AS database,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"database": RUNTIME.target[2], "role": RUNTIME.writer, "readonly": "off"}:
            raise ValueError("vector_reuse_registered_writer_identity_mismatch")
        writer.commit()  # 后续每批独立提交，不退化为外层保存点。
        for source in sources:
            digest = source.document.source_sha256
            prior = old.execute(
                "SELECT d.file_hash,c.chunk_id::text,c.text,e.model,e.embedding::text AS vector "
                "FROM chunks c JOIN documents d USING(doc_id) "
                "JOIN chunk_embeddings e USING(chunk_id) "
                "WHERE d.file_hash=%s ORDER BY c.chunk_id",
                (digest,),
            ).fetchall()
            index = index_rows(
                prior, model=config.embedding_model, dimension=config.file.embedding.dim
            )
            pending = new.execute(
                "SELECT d.file_hash,c.chunk_id::text,c.text "
                "FROM chunks c JOIN documents d USING(doc_id) "
                "LEFT JOIN chunk_embeddings e USING(chunk_id) "
                "WHERE d.file_hash=%s AND e.chunk_id IS NULL ORDER BY c.chunk_id",
                (digest,),
            ).fetchall()
            reused = 0
            for start in range(0, len(pending), 256):
                pairs = [
                    (row, origin)
                    for row in pending[start : start + 256]
                    if (origin := index.get((row["file_hash"], row["text"]))) is not None
                ]
                if not pairs:
                    continue
                with writer.transaction(), writer.cursor() as cursor:
                    cursor.executemany(
                        "INSERT INTO chunk_embeddings(chunk_id,model,embedding) "
                        "VALUES (%s,%s,%s::public.vector) ON CONFLICT(chunk_id) DO NOTHING "
                        "RETURNING embedding::text AS vector",
                        [
                            (row["chunk_id"], origin["model"], origin["vector"])
                            for row, origin in pairs
                        ],
                        returning=True,
                    )
                    for row, origin in pairs:
                        saved = cursor.fetchone()
                        if saved is None:
                            raise ValueError("vector_reuse_existing_target_never_overwrite")
                        if saved["vector"] != origin["vector"]:
                            raise ValueError("vector_reuse_stored_value_changed")
                        mapping.append(
                            {
                                "new_chunk_id": row["chunk_id"],
                                "old_chunk_id": origin["chunk_id"],
                                "source_sha256": row["file_hash"],
                                "exact_utf8_input_sha256": content_sha256(row["text"].encode()),
                                "stored_vector_sha256": content_sha256(origin["vector"].encode()),
                            }
                        )
                        cursor.nextset()
                reused += len(pairs)
            record = {
                "document_id": source.document.document_id,
                "new_pending_chunks": len(pending),
                "reused_verified_vectors": reused,
                "remaining_for_api": len(pending) - reused,
            }
            records.append(record)
            print(json.dumps(record), flush=True)
    after = old_snapshot(output, "legacy-after")
    if before != after:
        raise ValueError("legacy_vector_source_changed_during_copy")
    if content_sha256(Path(__file__).read_bytes()) != executed_digest:
        raise ValueError("vector_reuse_runner_changed_during_copy")
    write_new(output / "mappings.json", mapping)
    result = {
        "status": "public_exact_vector_reuse_complete",
        "documents": len(records),
        "records": records,
        "reused_vectors": sum(r["reused_verified_vectors"] for r in records),
        "remaining_for_api": sum(r["remaining_for_api"] for r in records),
        "legacy_corpus_sha256": before["corpus_sha256"],
        "target_runtime": RUNTIME.describe(),
        "source_runtime": LEGACY.describe(),
        "compatibility_sha256": canonical_sha256(proof),
        "model_api_calls": 0,
        "development_or_private_vectors_read": False,
        "source_code_sha256": executed_digest,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "reuse.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ingestion", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = reuse(args.output, args.ingestion)
    except Exception as exc:  # noqa: BLE001 — 不回显驱动凭证。
        print(json.dumps({"status": "vector_reuse_failed", "error_type": type(exc).__name__}))
        return 1
    print(
        json.dumps(
            {
                "status": result["status"],
                "reused_vectors": result["reused_vectors"],
                "remaining_for_api": result["remaining_for_api"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
