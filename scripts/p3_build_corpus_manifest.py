"""Task 5：登记公开生产语料、真实 FTS 环境及逐切片快照，不改签生产收据。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, BinaryIO, Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import Field, model_validator
from sqlalchemy.engine import make_url

from app.config.manager import ConfigManager
from scripts.p3_gold_contract import (
    Digest,
    StrictModel,
    canonical_sha256,
    content_sha256,
    load_gold,
    read_json,
)
from scripts.p3_public_corpus import TABLES, inventory, runtime_dsn, verified_bytes
from scripts.p3_public_runtime import ACTIVE as RUNTIME
from scripts.p3_public_runtime import registered
from scripts.p3_split_gold import write_new


class ContainerEvidence(StrictModel):
    schema_version: Literal["p3-public-container-evidence-v1"]
    host: str
    target_port: int
    container_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    container_name: str
    image_id: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    port_bindings: dict[str, Any]
    mounts: list[dict[str, Any]]

    @model_validator(mode="after")
    def registered_public_container(self) -> ContainerEvidence:
        ports = self.port_bindings.get("5432/tcp", [])
        if (self.host, self.target_port) != RUNTIME.target[:2] or not any(
            p.get("HostPort") == str(self.target_port) for p in ports
        ):
            raise ValueError("public_container_target_mismatch")
        if self.container_name != "/fintrace-eval-postgres":
            raise ValueError("public_container_identity_mismatch")
        return self


class RowInventory(StrictModel):
    rows: int = Field(ge=0)
    row_content_sha256: Digest


class CorpusContent(StrictModel):
    scope: Literal["public_train_dev"]
    runtime: dict[str, Any]
    source_bytes: dict[str, Digest]
    documents: list[dict[str, Any]]
    tables: dict[str, RowInventory]
    chunks_snapshot_sha256: Digest
    environment: dict[str, Any]
    production_versions: dict[str, str]
    embedding: dict[str, Any]
    statistics_reference_scope: Literal["public_train_dev_only"]

    @model_validator(mode="after")
    def complete_inventory(self) -> CorpusContent:
        if set(self.tables) != set(TABLES) or len(self.source_bytes) != 24:
            raise ValueError("public_corpus_inventory_incomplete")
        if self.tables["chunks"].rows != self.tables["chunk_embeddings"].rows:
            raise ValueError("public_embedding_coverage_incomplete")
        if self.runtime != registered(self.runtime.get("name", "")).describe():
            raise ValueError("public_manifest_runtime_mismatch")
        return self


class CorpusManifest(StrictModel):
    schema_version: Literal["p3-corpus-manifest-v1"]
    corpus: CorpusContent
    corpus_sha256: Digest
    input_bindings: dict[str, Digest]
    production_corpus_sha256: Digest
    private_holdout_read: Literal[False]
    formal_acceptance: Literal[False]

    @model_validator(mode="after")
    def authentic_content(self) -> CorpusManifest:
        if self.corpus_sha256 != canonical_sha256(self.corpus.model_dump(mode="json")):
            raise ValueError("corpus_manifest_content_hash_mismatch")
        return self


def public_connection() -> psycopg.Connection[dict[str, Any]]:
    """唯一注册只读目标；不接受任意 DSN、私有库或开发库回落。"""
    dsn = runtime_dsn("reader")
    RUNTIME.validate(dsn, "reader")
    return psycopg.Connection[dict[str, Any]].connect(
        make_url(dsn).set(drivername="postgresql").render_as_string(hide_password=False),
        connect_timeout=10,
        row_factory=dict_row,
    )


def binding_inputs(binding: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """权限 sidecar 先于 Gold 正文；运行绑定与语料内容摘要分开。"""
    gold, digest = load_gold(
        binding / "gold.json", binding / "gold.access.json", operator="engineer"
    )
    if len(gold.cases) != 160 or any(c.split == "holdout" for c in gold.cases):
        raise ValueError("public_manifest_gold_denominator_invalid")
    files = read_json((binding / "files.sha256.json").read_bytes())
    if not isinstance(files, dict):
        raise TypeError("public_binding_manifest_invalid")
    for name, expected in files.items():
        if Path(name).name != name or content_sha256((binding / name).read_bytes()) != expected:
            raise ValueError("public_binding_artifact_drift")
    required = (
        "gold.json",
        "gold.access.json",
        "sources.json",
        "unit-bindings.json",
        "producer.json",
        "corpus.json",
        "binding.json",
    )
    hashes = {name: content_sha256((binding / name).read_bytes()) for name in required}
    if hashes["gold.json"] != digest:
        raise ValueError("public_gold_digest_mismatch")
    recipe = json.loads((binding / "producer.json").read_bytes())
    if canonical_sha256(recipe["code_files"]) != recipe["code_sha256"]:
        raise ValueError("production_receipt_hash_mismatch")
    for name, expected in recipe["code_files"].items():
        if name.startswith("backend/app/rag/") or name in {
            "backend/app/api/routers/retrieve.py",
            "backend/app/api/schemas/retrieve.py",
        }:
            continue
        if content_sha256((ROOT / name).read_bytes()) != expected:
            raise ValueError("ingestion_dependency_changed_since_production")
    return recipe, hashes


def environment_snapshot(
    conn: psycopg.Connection[dict[str, Any]], container: ContainerEvidence
) -> dict[str, Any]:
    server = conn.execute(
        "SELECT current_setting('server_version') AS server_version, "
        "current_setting('server_encoding') AS encoding, datcollate,datctype "
        "FROM pg_database WHERE datname=current_database()"
    ).fetchone()
    extensions = conn.execute(
        "SELECT extname,extversion FROM pg_extension ORDER BY extname"
    ).fetchall()
    if not {"vector", "pg_jieba"} <= {r["extname"] for r in extensions}:
        raise ValueError("public_fts_or_vector_extension_missing")
    functions = conn.execute(
        "SELECT n.nspname AS schema,p.proname,pg_get_function_identity_arguments(p.oid) AS args,"
        "pg_get_functiondef(p.oid) AS definition,p.provolatile::text,p.proparallel::text "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='fts' ORDER BY p.proname,args"
    ).fetchall()
    generated = conn.execute(
        "SELECT a.attgenerated::text,pg_get_expr(d.adbin,d.adrelid) AS expression "
        "FROM pg_attribute a JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum "
        "WHERE a.attrelid='public.chunks'::regclass AND a.attname='content_tsv'"
    ).fetchone()
    configs = conn.execute(
        "SELECT n.nspname AS schema,c.cfgname,p.prsname,m.maptokentype,m.mapseqno,"
        "d.dictname,d.dictinitoption FROM pg_ts_config c "
        "JOIN pg_namespace n ON n.oid=c.cfgnamespace JOIN pg_ts_parser p ON p.oid=c.cfgparser "
        "JOIN pg_ts_config_map m ON m.mapcfg=c.oid JOIN pg_ts_dict d ON d.oid=m.mapdict "
        "WHERE c.cfgname IN ('jiebacfg','simple') "
        "ORDER BY schema,c.cfgname,m.maptokentype,m.mapseqno"
    ).fetchall()
    indexes = conn.execute(
        "SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public' "
        "AND tablename IN ('chunks','chunk_embeddings') ORDER BY indexname"
    ).fetchall()
    if (
        generated is None
        or generated["attgenerated"] != "s"
        or not any(r["cfgname"] == "jiebacfg" for r in configs)
        or not functions
        or not any(" using gin " in r["indexdef"].lower() for r in indexes)
    ):
        raise ValueError("public_fts_capability_incomplete")
    return {
        "server": server,
        "extensions": extensions,
        "functions": functions,
        "generated_fts": generated,
        "fts_configurations": configs,
        "indexes": indexes,
        "container": canonical_container_content(container),
    }


def canonical_container_content(container: ContainerEvidence) -> dict[str, Any]:
    """Docker 返回的挂载列表顺序不稳定；全部挂载内容仍进入冻结指纹。

    只归一化无语义的列表顺序，不删除、合并或忽略 Source/Destination/RW
    等字段。固定目标只有两项，按 Destination 排序也保持既存 manifest 字节。
    """
    content = container.model_dump(mode="json")
    content["mounts"] = sorted(
        content["mounts"],
        key=lambda mount: (str(mount.get("Destination", "")), canonical_sha256(mount)),
    )
    return content


def row_inventory(
    conn: psycopg.Connection[dict[str, Any]], name: str, schema: str = "public"
) -> RowInventory:
    hashes: list[str] = []
    with conn.cursor(name="manifest_" + name) as cursor:
        cursor.itersize = 10000
        cursor.execute(
            sql.SQL(
                "SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
                "AS digest FROM {} t"
            ).format(sql.Identifier(schema, name))
        )
        hashes.extend(r["digest"] for r in cursor)
    return RowInventory(rows=len(hashes), row_content_sha256=canonical_sha256(sorted(hashes)))


def capture_corpus(
    conn: psycopg.Connection[dict[str, Any]],
    recipe: dict[str, Any],
    container: ContainerEvidence,
    chunks_stream: BinaryIO | None = None,
) -> CorpusContent:
    """在调用方持有的同一只读快照里逐行核验；语料指纹不混入 ranker 参数或时间。"""
    identity = conn.execute(
        "SELECT current_database() AS database,current_user AS role,"
        "current_setting('transaction_read_only') AS readonly"
    ).fetchone()
    if identity != {
        "database": RUNTIME.target[2],
        "role": RUNTIME.reader,
        "readonly": "on",
    }:
        raise ValueError("public_snapshot_identity_or_readonly_mismatch")
    if conn.execute("SELECT version_num FROM alembic_version").fetchall() != [
        {"version_num": RUNTIME.revision}
    ]:
        raise ValueError("public_snapshot_revision_mismatch")
    sources, _ = inventory()
    source_bytes = {s.document.document_id: content_sha256(verified_bytes(s)) for s in sources}
    documents = conn.execute(
        "SELECT doc_id::text,file_hash AS source_sha256,version AS source_version,"
        "source_kind FROM documents ORDER BY file_hash"
    ).fetchall()
    if {d["source_sha256"] for d in documents} != set(source_bytes.values()):
        raise ValueError("public_snapshot_source_set_mismatch")
    tables = {}
    for name in TABLES:
        tables[name] = row_inventory(conn, name)
    chunk_digest = hashlib.sha256()
    chunk_count = 0
    with conn.cursor(name="manifest_chunk_records") as cursor:
        cursor.itersize = 10000
        cursor.execute(
            "SELECT c.chunk_id::text,c.doc_id::text,c.chunk_type,"
            "to_jsonb(c)-'text'-'content_tsv' AS source_and_locator,"
            "encode(sha256(convert_to(c.text,'UTF8')),'hex') AS text_sha256,"
            "encode(sha256(convert_to(c.content_tsv::text,'UTF8')),'hex') AS content_tsv_sha256,"
            "encode(sha256(convert_to(to_jsonb(c)::text,'UTF8')),'hex') AS row_sha256 "
            "FROM public.chunks c ORDER BY c.chunk_id"
        )
        for record in cursor:
            raw = (
                json.dumps(
                    record,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                    allow_nan=False,
                )
                + "\n"
            ).encode()
            chunk_digest.update(raw)
            if chunks_stream is not None:
                chunks_stream.write(raw)
            chunk_count += 1
    model = ConfigManager().embedding_model
    models = conn.execute(
        "SELECT model,count(*) AS rows FROM chunk_embeddings GROUP BY model ORDER BY model"
    ).fetchall()
    if models != [{"model": model, "rows": chunk_count}] or chunk_count != tables["chunks"].rows:
        raise ValueError("public_vector_model_or_coverage_mismatch")
    produced = recipe["code_files"]
    version_files = (
        "backend/app/chunking/tables.py",
        "backend/app/chunking/text.py",
        "backend/app/ingest/normalize.py",
    )
    if any(content_sha256((ROOT / n).read_bytes()) != produced[n] for n in version_files):
        raise ValueError("production_chunker_or_normalizer_drift")
    return CorpusContent(
        scope="public_train_dev",
        runtime=RUNTIME.describe(),
        source_bytes=source_bytes,
        documents=documents,
        tables=tables,
        chunks_snapshot_sha256=chunk_digest.hexdigest(),
        environment=environment_snapshot(conn, container),
        production_versions={
            "parser_version": recipe["parser_version"],
            **{n: produced[n] for n in version_files},
        },
        embedding={"model": model, "dimension": 1024, "covered_chunks": chunk_count},
        statistics_reference_scope="public_train_dev_only",
    )


def build_manifest(binding: Path, environment: Path, output: Path) -> CorpusManifest:
    recipe, hashes = binding_inputs(binding)
    container = ContainerEvidence.model_validate_json(environment.read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    with public_connection() as conn, (output / "chunks.jsonl").open("xb") as stream:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        corpus = capture_corpus(conn, recipe, container, stream)
    produced_corpus = json.loads((binding / "corpus.json").read_bytes())
    if {n: r.model_dump(mode="json") for n, r in corpus.tables.items()} != produced_corpus[
        "tables"
    ] or corpus.documents != produced_corpus["documents"]:
        raise ValueError("bound_production_corpus_drift")
    manifest = CorpusManifest(
        schema_version="p3-corpus-manifest-v1",
        corpus=corpus,
        corpus_sha256=canonical_sha256(corpus.model_dump(mode="json")),
        input_bindings=hashes,
        production_corpus_sha256=json.loads((binding / "corpus.json").read_bytes())[
            "corpus_sha256"
        ],
        private_holdout_read=False,
        formal_acceptance=False,
    )
    write_new(output / "manifest.json", manifest.model_dump(mode="json"))
    write_new(
        output / "files.sha256.json",
        {p.name: content_sha256(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()},
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--environment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = build_manifest(args.binding, args.environment, args.output)
        result = {
            "status": "public_corpus_manifest_built",
            "corpus_sha256": manifest.corpus_sha256,
            "chunks": manifest.corpus.tables["chunks"].rows,
            "source_documents": len(manifest.corpus.documents),
            "private_holdout_read": False,
            "formal_acceptance": False,
        }
        code = 0
    except Exception as exc:  # noqa: BLE001 — 驱动异常可能包含连接凭证，仅回传类型。
        result = {"status": "manifest_build_refused", "error_type": type(exc).__name__}
        code = 1
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
