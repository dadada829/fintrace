"""读取文档、配置、历史证据和评测库元数据；不写库、不调用模型。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
IMPLEMENTATION = ROOT / "docs/implementation"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_read(*args: str) -> str:
    git = shutil.which("git")
    if not git:
        raise SystemExit("Git 不可用")
    return subprocess.check_output([git, *args], cwd=ROOT).decode("utf-8").strip()  # noqa: S603 — 固定只读参数


async def main() -> None:
    baseline = json.loads((EVIDENCE / "baseline.json").read_text("utf-8"))
    draft_name = "docs/implementation/2026-10-06-p3-task0-protocol-gates-draft.md"
    draft = (EVIDENCE / baseline["originals"][draft_name]["snapshot"]).read_text("utf-8")
    gates = json.loads(re.search(r"```json\n(.*?)\n```", draft, re.S).group(1))
    config = yaml.safe_load((ROOT / "backend/config.yaml").read_text("utf-8"))
    historical = IMPLEMENTATION / "2026-10-06-p3-eval-instance-bootstrap-evidence"
    result = {
        "probe_script_sha256": sha(Path(__file__)),
        "original_draft_sha256": baseline["originals"][draft_name]["sha256"],
        "head": await asyncio.to_thread(git_read, "rev-parse", "HEAD"),
        "static_config": {
            "request_timeout_s": config["http"]["request_timeout_s"],
            "model_timeouts_s": {k: config[k]["timeout_s"] for k in ("embedding", "rerank", "llm")},
            "health_timeouts_s": {k: v["timeout_s"] for k, v in config["health"]["checks"].items()},
            "sha256": sha(ROOT / "backend/config.yaml"),
        },
        "gates": gates,
        "p2_commit_claimed_in_original_draft": await asyncio.to_thread(
            git_read, "show", "-s", "--format=%H %s", "695b5c3"
        ),
        "p2_v5_formal_commit": await asyncio.to_thread(
            git_read, "show", "-s", "--format=%H %s", "66537ed"
        ),
        "p2_integrity": {
            k: v
            for k, v in json.loads(
                (ROOT / "docs/reviews/p2-core-v5-first-run/integrity.json").read_bytes()
            ).items()
            if k in ("status", "p2_core_closed", "facts", "exit_code")
        },
        "historical_gate_counts": {
            name: len(re.findall(r"^\[PASS\]", (historical / name).read_text("utf-8"), re.M))
            for name in ("eval-instance-gate.txt", "fts-gate.txt")
        },
        "blocks_index_proved_by": [
            name
            for name in ("eval-instance-gate.txt", "fts-gate.txt")
            if "blocks_index_converged" in (historical / name).read_text("utf-8")
        ],
        "p3_scripts_count": len(list((ROOT / "scripts").glob("p3_*.py"))),
        "formal_protocol_exists": (ROOT / "docs/evaluation/p3/lexical-ab-protocol-v2.md").exists(),
        "formal_gates_exists": (ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json").exists(),
        "holdout_min_at_30": (30 + 4) // 5,
        "holdout_min_at_31": (31 + 4) // 5,
    }
    values = dotenv_values(ROOT / "backend/var/p3-eval/instance.env")
    urls = [
        make_url(values[key])
        for key in (
            "FINTRACE_DATABASE_URL",
            "FINTRACE_GATE_DATABASE_URL",
            "FINTRACE_MIGRATION_DATABASE_URL",
        )
    ]
    targets = [(u.host, u.port, u.database) for u in urls]
    result["explicit_targets_same_allowlisted_instance"] = all(
        t == ("192.168.100.128", 15432, "fintrace_eval") for t in targets
    )
    if not result["explicit_targets_same_allowlisted_instance"]:
        raise SystemExit("拒绝非登记评测目标；不输出凭证")
    engine = create_async_engine(values["FINTRACE_GATE_DATABASE_URL"], connect_args={"timeout": 10})
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            await conn.execute(text("SET LOCAL statement_timeout = '10s'"))
            database = {
                "transaction_read_only": (
                    await conn.execute(text("SHOW transaction_read_only"))
                ).scalar_one(),
                "identity": dict(
                    (
                        await conn.execute(
                            text(
                                "SELECT current_database() AS database, "
                                "current_user AS role, version() AS version"
                            )
                        )
                    )
                    .mappings()
                    .one()
                ),
                "revision": (await conn.execute(text("SELECT version_num FROM alembic_version")))
                .scalars()
                .all(),
                "rows": {
                    table: (
                        await conn.execute(text(f"SELECT count(*) FROM {table}"))  # noqa: S608 — 固定表名白名单
                    ).scalar_one()
                    for table in ("documents", "blocks", "chunks", "facts", "chunk_embeddings")
                },
                "roles": [
                    dict(row)
                    for row in (
                        await conn.execute(
                            text(
                                "SELECT rolname, rolsuper, rolcanlogin FROM pg_roles "
                                "WHERE rolname LIKE 'fintrace%' ORDER BY rolname"
                            )
                        )
                    ).mappings()
                ],
                "indexes": [
                    dict(row)
                    for row in (
                        await conn.execute(
                            text(
                                "SELECT indexname,indexdef FROM pg_indexes "
                                "WHERE schemaname='public' AND indexname IN "
                                "('ix_blocks_doc_id_page_no_order_index',"
                                "'ix_chunks_content_tsv','ix_chunk_embeddings_embedding_hnsw') "
                                "ORDER BY indexname"
                            )
                        )
                    ).mappings()
                ],
                "p3_columns": [
                    dict(row)
                    for row in (
                        await conn.execute(
                            text(
                                "SELECT c.relname, a.attname, "
                                "format_type(a.atttypid,a.atttypmod) AS type, "
                                "a.attgenerated::text AS generated FROM pg_attribute a "
                                "JOIN pg_class c ON c.oid=a.attrelid "
                                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                "WHERE n.nspname='public' AND a.attnum>0 "
                                "AND NOT a.attisdropped AND (c.relname,a.attname) IN "
                                "(('blocks','source_anchor'),('chunks','content_tsv'),"
                                "('chunk_embeddings','embedding')) ORDER BY c.relname,a.attname"
                            )
                        )
                    ).mappings()
                ],
            }
            result["database"] = database
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        # 驱动报错可能含 DSN；只记录异常类型，原始错误不落盘。
        result["database"] = {"error_type": type(exc).__name__, "verified": False}
    finally:
        await engine.dispose()
    (EVIDENCE / "probe-final-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    sys.stdout.write(
        json.dumps(
            {
                "database": result["database"],
                "historical_gate_counts": result["historical_gate_counts"],
                "p3_scripts_count": result["p3_scripts_count"],
                "model_timeouts_s": result["static_config"]["model_timeouts_s"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    if "error_type" in result["database"]:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
