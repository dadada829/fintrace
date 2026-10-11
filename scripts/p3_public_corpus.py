"""公开 Train/Dev 生产摄入与实库快照；固定目标、保留历史、不访问 Holdout。"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.facts import Entity
from app.db.models.ingest import Document as StoredDocument
from app.facts.pipeline import run_facts_pipeline
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from scripts.p3_gold_contract import Document, canonical_sha256, content_sha256
from scripts.p3_split_contract import DocumentPlan
from scripts.p3_split_gold import write_new

PUBLIC = ROOT / "docs/evaluation/p3/public-source-completion-v1"
TARGET = ("192.168.100.128", 15432, "fintrace_eval")
REVISION = "20261005_1200_p3_blocks_anchor"
TABLES = (
    "documents",
    "pages",
    "blocks",
    "tables",
    "table_cells",
    "chunks",
    "chunk_embeddings",
    "entities",
    "metric_dict",
    "facts",
    "fact_gaps",
    "xbrl_facts",
    "concept_map",
)


class PublicProductionError(ValueError):
    """仅含固定安全错误码，可供 CLI 回显而不泄露驱动凭证。"""

    def __init__(self, code: str):
        if code not in {
            "production_preflight_requires_registered_reader",
            "production_preflight_reader_identity_mismatch",
            "production_preflight_schema_revision_mismatch",
            "production_preflight_business_count_missing",
            "public_production_target_not_empty_rebuild_required",
            "public_document_appeared_after_preflight",
            "public_store_reused_document_not_produced",
            "public_producer_changed_during_ingestion",
        }:
            raise ValueError("invalid_public_production_error_code")
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class PublicSource:
    document: Document
    path: Path
    year: int


def public_path(value: str, root: Path = ROOT) -> Path:
    path = root / value.replace("\\", "/")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to((root / "backend/var").resolve()) or any(
        p.is_symlink() for p in (path, *path.parents)
    ):
        raise ValueError("public_source_path_outside_registered_cache")
    return resolved


def inventory(root: Path = ROOT) -> tuple[list[PublicSource], DocumentPlan]:
    directory = root / PUBLIC.relative_to(ROOT)
    manifest = json.loads((directory / "completion-manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if content_sha256((directory / name).read_bytes()) != digest:
            raise ValueError("frozen_public_source_metadata_drift")
    plan = DocumentPlan.model_validate_json((directory / "document-split-v3.json").read_bytes())
    if plan.fingerprint != manifest["document_plan_sha256"]:
        raise ValueError("frozen_public_document_plan_drift")
    roster = json.loads((directory / "source-roster-snapshot-v2.json").read_bytes())
    original = {d["document_id"]: d for d in roster["known_documents"]}
    original.update({d["candidate_id"]: d for d in roster["new_candidates"]})
    completed = {
        d["document_id"]: d
        for d in json.loads((directory / "source-records.json").read_bytes())["records"]
    }
    result = []
    for entry in plan.roster.documents:
        split = plan.index()[entry.document_id].split
        if split == "holdout":
            continue  # 在寻址和读取正文前排除私有来源。
        if entry.exposure != "seen" or split not in {"train", "dev"}:
            raise ValueError("public_source_must_be_registered_seen_train_dev")
        source = original[entry.document_id]
        if any(
            k in source and source[k] != getattr(entry, k)
            for k in ("entity_key", "source_sha256", "source_kind", "family_id", "report_year")
        ):
            raise ValueError("public_source_identity_drift")
        path = source.get("source_path") or completed[entry.document_id]["path"]
        if entry.source_sha256 is None:
            raise ValueError("public_source_hash_missing")
        document = Document(
            document_id=entry.document_id,
            entity_key=entry.entity_key,
            market=entry.market,
            language=entry.language,
            source_kind=entry.source_kind,
            source_sha256=entry.source_sha256,
            source_url=source["source_url"],
            family_id=entry.family_id,
            split=split,
            exposure="seen",
        )
        result.append(PublicSource(document, public_path(path, root), entry.report_year))
    if len(result) != 24 or len({s.document.source_sha256 for s in result}) != 24:
        raise ValueError("public_source_roster_must_have_24_unique_sources")
    return result, plan


def verified_bytes(source: PublicSource) -> bytes:
    if source.document.split not in {"train", "dev"} or source.document.exposure != "seen":
        raise PermissionError("holdout_source_read_forbidden")
    raw = source.path.read_bytes()
    if content_sha256(raw) != source.document.source_sha256:
        raise ValueError("frozen_public_source_bytes_drift")
    return raw


def runtime_dsn(role: str, root: Path = ROOT) -> str:
    keys = {"writer": "FINTRACE_P3_INGEST_DATABASE_URL", "reader": "FINTRACE_P3_READ_DATABASE_URL"}
    values = dotenv_values(root / "backend/var/p3-eval/runtime.env")
    value = values.get(keys[role])
    if not value:
        raise ValueError("public_runtime_credentials_missing")
    url = make_url(value)
    expected = "fintrace_eval_ingest" if role == "writer" else "fintrace_eval_readonly"
    if (url.host, url.port, url.database) != TARGET or url.username != expected:
        raise ValueError("public_runtime_target_or_role_forbidden")
    return url.render_as_string(hide_password=False)


def production_preflight(dsn: str) -> dict[str, Any]:
    """本命令是新生产，不对已有语料改签生产者；只读预检先于写角色。"""
    url = make_url(dsn)
    if (url.host, url.port, url.database) != TARGET or url.username != "fintrace_eval_readonly":
        raise PublicProductionError("production_preflight_requires_registered_reader")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False), connect_timeout=10
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database(), current_user, current_setting('transaction_read_only')"
        ).fetchone()
        if identity != (TARGET[2], "fintrace_eval_readonly", "on"):
            raise PublicProductionError("production_preflight_reader_identity_mismatch")
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        if revision != [(REVISION,)]:
            raise PublicProductionError("production_preflight_schema_revision_mismatch")
        counts = {}
        for name in TABLES:
            if name == "metric_dict":
                continue  # 迁移预置词典允许保留；业务行须由本次生产产生。
            row = conn.execute(
                sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(name))
            ).fetchone()
            if row is None:
                raise PublicProductionError("production_preflight_business_count_missing")
            counts[name] = row[0]
        if any(counts.values()):
            raise PublicProductionError("public_production_target_not_empty_rebuild_required")
    return {
        "status": "empty_public_production_target_verified",
        "target": list(TARGET),
        "database_role": "fintrace_eval_readonly",
        "revision": REVISION,
        "table_counts": counts,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }


def producer() -> dict[str, Any]:
    files = sorted((ROOT / "backend/app").rglob("*.py"))
    files.extend(ROOT / "scripts" / n for n in ("p3_public_corpus.py", "p3_gold_contract.py"))
    hashes = {p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes()) for p in files}
    return {
        "code_sha256": canonical_sha256(hashes),
        "code_files": hashes,
        "dependency_lock_sha256": content_sha256((ROOT / "backend/uv.lock").read_bytes()),
        "parser_version": "p3-public-production-" + canonical_sha256(hashes)[:16],
        "llm_enabled": False,
        "official_observations_provided": False,
    }


def snapshot(dsn: str, *, sources: list[PublicSource] | None = None) -> dict[str, Any]:
    url = make_url(dsn)
    if (url.host, url.port, url.database) != TARGET or url.username != "fintrace_eval_readonly":
        raise ValueError("corpus_snapshot_requires_registered_reader")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False), connect_timeout=10
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database(), current_user, current_setting('transaction_read_only')"
        ).fetchone()
        if identity != (TARGET[2], "fintrace_eval_readonly", "on"):
            raise ValueError("public_live_reader_identity_mismatch")
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        if revision != [(REVISION,)]:
            raise ValueError("public_schema_revision_mismatch")
        docs = conn.execute(
            "SELECT doc_id::text,file_hash,version,source_kind FROM documents ORDER BY file_hash"
        ).fetchall()
        if sources is not None and {row[1] for row in docs} != {
            s.document.source_sha256 for s in sources
        }:
            raise ValueError("public_live_source_set_mismatch")
        tables = {}
        for name in TABLES:
            hashes = []
            with conn.cursor(name="snapshot_" + name) as cursor:
                cursor.itersize = 10_000
                cursor.execute(
                    sql.SQL(
                        "SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
                        "FROM public.{} t"
                    ).format(sql.Identifier(name))
                )
                for row in cursor:
                    hashes.append(row[0])
            tables[name] = {
                "rows": len(hashes),
                "row_content_sha256": canonical_sha256(sorted(hashes)),
            }
        result = {
            "schema_version": "p3-public-live-corpus-v1",
            "row_hash_encoding": "postgresql-jsonb-text-utf8-v1",
            "target": list(TARGET),
            "database_role": "fintrace_eval_readonly",
            "revision": REVISION,
            "documents": [
                {"doc_id": r[0], "source_sha256": r[1], "source_version": r[2], "source_kind": r[3]}
                for r in docs
            ],
            "tables": tables,
            "private_holdout_read": False,
            "formal_acceptance": False,
        }
        result["corpus_sha256"] = canonical_sha256(result)
        return result


async def ingest(output: Path) -> dict[str, Any]:
    sources, plan = inventory()
    for source in sources:
        verified_bytes(source)  # 所有原件先预检，任何漂移在写库之前失败。
    reader_dsn = runtime_dsn("reader")
    preflight = await asyncio.to_thread(production_preflight, reader_dsn)
    writer_dsn = runtime_dsn("writer")
    recipe = producer()
    write_new(output / "production-preflight.json", preflight)
    write_new(output / "producer.json", recipe)
    writer_engine = create_async_engine(writer_dsn, connect_args={"timeout": 10})
    writer = async_sessionmaker(writer_engine, expire_on_commit=False)
    records = []
    try:
        for source in sources:
            doc = source.document
            receipt = output / (doc.document_id + "-ingest.json")
            async with writer() as session:
                existing = await session.scalar(
                    select(StoredDocument.doc_id).where(
                        StoredDocument.file_hash == doc.source_sha256
                    )
                )
            if existing is not None:
                raise PublicProductionError("public_document_appeared_after_preflight")
            started = time.monotonic()
            raw = verified_bytes(source)
            parsed = await asyncio.to_thread(parse_document, raw, filename=source.path.name)
            async with writer() as session, session.begin():
                entity = await session.scalar(
                    select(Entity).where(
                        Entity.cik == doc.entity_key
                        if doc.market == "SEC"
                        else (Entity.ticker == doc.entity_key) & (Entity.market == "A_SHARE")
                    )
                )
                if entity is None:
                    entity = Entity(
                        name=doc.document_id,
                        cik=doc.entity_key if doc.market == "SEC" else None,
                        ticker=doc.entity_key if doc.market == "A_SHARE" else None,
                        market=doc.market,
                        reporting_currency="USD" if doc.market == "SEC" else "CNY",
                    )
                    session.add(entity)
                    await session.flush()
                stored = await store_document(
                    session, data=raw, result=parsed, filename=source.path.name
                )
                if not stored.created:
                    raise PublicProductionError("public_store_reused_document_not_produced")
                facts = await run_facts_pipeline(
                    session,
                    entity_id=entity.entity_id,
                    document_id=stored.doc_id,
                    parsed=parsed,
                    entity_key=doc.entity_key,
                )
                await session.flush()
            record = {
                "document_id": doc.document_id,
                "source_sha256": doc.source_sha256,
                "split": doc.split,
                "entity_id": str(entity.entity_id),
                "status": "production_ingested",
                "store": {**asdict(stored), "doc_id": str(stored.doc_id)},
                "facts_commit": asdict(facts.commit),
                "extraction_gaps_written": facts.extraction_gaps_written,
                "pipeline_warnings": facts.warnings,
                "parse_warning_count": len(parsed.warnings),
                "elapsed_s": round(time.monotonic() - started, 3),
                "private_holdout_read": False,
            }
            del parsed, raw, facts
            gc.collect()
            write_new(receipt, record)
            records.append(record)
            print(
                json.dumps({k: record[k] for k in ("document_id", "status")}, ensure_ascii=False),
                flush=True,
            )
        if producer() != recipe:
            raise PublicProductionError("public_producer_changed_during_ingestion")
        live = await asyncio.to_thread(snapshot, reader_dsn, sources=sources)
        write_new(output / "corpus-before-embedding.json", live)
        result = {
            "status": "public_production_ingestion_complete",
            "documents": len(records),
            "split_documents": {
                s: sum(x.document.split == s for x in sources) for s in ("train", "dev")
            },
            "document_plan_sha256": plan.fingerprint,
            "producer_code_sha256": recipe["code_sha256"],
            "table_counts": {n: v["rows"] for n, v in live["tables"].items()},
            "corpus_sha256": live["corpus_sha256"],
            "private_holdout_read": False,
            "formal_acceptance": False,
            "fact_independent_validation": "not_run_no_official_observations",
        }
        write_new(output / "ingestion.json", result)
        return result
    finally:
        await writer_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "ingest", "snapshot"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise FileExistsError("public_stage_output_exists_never_overwrite")
        args.output.mkdir(parents=True)
        sources, plan = inventory()
        if args.command == "inventory":
            for source in sources:
                verified_bytes(source)
            result = {
                "status": "public_inventory_verified",
                "documents": len(sources),
                "document_plan_sha256": plan.fingerprint,
                "private_holdout_read": False,
            }
            write_new(args.output / "inventory.json", result)
        elif args.command == "snapshot":
            result = snapshot(runtime_dsn("reader"), sources=sources)
            write_new(args.output / "corpus.json", result)
        else:
            result = asyncio.run(ingest(args.output))
    except Exception as exc:  # noqa: BLE001 — 数据库/模型驱动异常不能回显凭证。
        print(
            json.dumps(
                {
                    "status": "public_stage_failed",
                    "error_type": type(exc).__name__,
                    "error_code": exc.code
                    if isinstance(exc, PublicProductionError)
                    else "unclassified",
                    "private_holdout_read": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
