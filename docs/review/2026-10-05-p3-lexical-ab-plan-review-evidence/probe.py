"""计划审查的只读核验；不迁移、不建统计、不访问 Gold 或模型。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))


async def main() -> None:
    # 独立证据脚本先定位项目，再导入其真实实现。
    from app.config.settings import EnvSettings
    from app.rag.fanout import DEFAULT_LIMITS
    from app.rag.hydration import QUOTE_NORMALIZATION_VERSION, normalize_quote

    baseline = json.loads(Path(__file__).with_name("baseline.json").read_text("utf-8"))
    decomposed = "Cafe\u0301"
    audit = json.loads((ROOT / "docs/reviews/p2-core-labels-v5/audit.json").read_text("utf-8"))
    result = {
        "head": baseline["head"],
        "original_plan_sha256": baseline["original_plan_sha256"],
        "protocol_v1_1_exists": (ROOT / "docs/evaluation/p3/lexical-ab-protocol-v1.1.md").exists(),
        "p3_evaluation_directory_exists": (ROOT / "docs/evaluation/p3").exists(),
        "production_channel_limits": dict(DEFAULT_LIMITS),
        "quote_normalization_version": QUOTE_NORMALIZATION_VERSION,
        "quote_nfc_probe": {
            "input": decomposed,
            "runtime": normalize_quote(decomposed),
            "proposed_nfc": unicodedata.normalize("NFC", decomposed),
            "identical": normalize_quote(decomposed) == unicodedata.normalize("NFC", decomposed),
        },
        "p2_consumption_current_sha256": hashlib.sha256(
            (ROOT / "docs/evaluation/p2-consumption-v1.json").read_bytes()
        ).hexdigest(),
        "p2_audit_consumption_bindings": [
            line.strip()
            for line in json.dumps(audit, ensure_ascii=False, indent=2).splitlines()
            if "consumption" in line or "687481ae" in line
        ],
    }
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            await conn.execute(text("SET LOCAL statement_timeout = '5s'"))
            result["database"] = {
                "transaction_read_only": await conn.scalar(text("SHOW transaction_read_only")),
                "version": await conn.scalar(text("SHOW server_version")),
                "alembic_version": await conn.scalar(
                    text("SELECT version_num FROM alembic_version")
                ),
                "content_tsv_exists": await conn.scalar(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name='chunks' "
                        "AND column_name='content_tsv')"
                    )
                ),
                "source_anchor_exists": await conn.scalar(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name='blocks' "
                        "AND column_name='source_anchor')"
                    )
                ),
            }
            rows = []
            for case, vector in (
                ("position_clamp", "x:16382,16383,16384,16385"),
                ("term_position_cap", "x:" + ",".join(map(str, range(1, 261)))),
            ):
                row = (
                    (
                        await conn.execute(
                            text(
                                "SELECT CAST(CAST(:vector AS tsvector) AS text) AS stored, "
                                "cardinality(positions) AS stored_tf "
                                "FROM unnest(CAST(:vector AS tsvector))"
                            ),
                            {"vector": vector},
                        )
                    )
                    .mappings()
                    .one()
                )
                rows.append({"case": case, "input_tf": vector.count(",") + 1, **dict(row)})
            result["postgres_literal_position_probes"] = rows
    except (SQLAlchemyError, TimeoutError, OSError) as exc:
        # 不输出 DSN、连接地址或驱动异常正文。
        result["database_probe_error_type"] = type(exc).__name__
    finally:
        await engine.dispose()
    output = Path(__file__).with_name("probe-result.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if "database_probe_error_type" in result:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
