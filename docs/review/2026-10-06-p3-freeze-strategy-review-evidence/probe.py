"""只读核验冻结策略文档的真实依赖；不建库、不迁移、不调用模型或消费 Gold。"""

from __future__ import annotations

import argparse
import ast
import asyncio
import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
P2_REVIEW = ROOT / "docs/reviews/p2-core-labels-v5"
PHASE_A_PATHS = (
    "docs/evaluation/p3/gold-v1.schema.json",
    "docs/evaluation/p3/evidence-match-v1.md",
    "docs/evaluation/p3/quote-normalization-v1.md",
    "scripts/p3_validate_gold.py",
    "scripts/p3_split_gold.py",
    "scripts/p3_build_corpus_manifest.py",
    "scripts/p3_corpus_guard.py",
    "scripts/p3_filter_ceiling.py",
)


def write_result(result: dict, name: str) -> None:
    (Path(__file__).parent / name).write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n")


async def main(*, skip_database: bool) -> None:
    from app.config.settings import EnvSettings
    from scripts.p2_consumption import ConsumptionRegistry
    from scripts.p2_gold_contract import Approval, load_manifest

    frozen = (P2_REVIEW / "manifest.json").read_bytes()
    local_path = ROOT / "backend/var/p2-data/core-labels-v5-final/manifest.json"
    local = local_path.read_bytes() if local_path.is_file() else None
    manifest = json.loads(frozen)
    integrity = json.loads((ROOT / "docs/reviews/p2-core-v5-first-run/integrity.json").read_bytes())
    _, ledger = ConsumptionRegistry().read()
    holdout_ids = {d["document_id"] for d in manifest["documents"] if d["split"] == "holdout"}
    consumed = sorted(
        {
            report.document_id
            for event in ledger.events
            for report in event.claim.documents
            if report.document_id in holdout_ids
        }
    )
    frozen_manifest, digest = load_manifest(P2_REVIEW / "manifest.json")
    formal_claim = next(
        event.claim
        for event in ledger.events
        if event.claim.mode == "acceptance" and holdout_ids.issubset(set(event.claim.holdout_ids))
    )
    Approval.model_validate_json((P2_REVIEW / "approval.json").read_bytes()).verify(
        digest, frozen_at=frozen_manifest.frozen_at, started_at=formal_claim.started_at
    )
    revisions = []
    for path in sorted((ROOT / "backend/migrations/versions").glob("*.py")):
        values = {}
        for node in ast.parse(path.read_text("utf-8")).body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in ("revision", "down_revision"):
                        values[target.id] = ast.literal_eval(node.value)
            elif (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id in ("revision", "down_revision")
            ):
                values[node.target.id] = ast.literal_eval(node.value)
        if values:
            revisions.append(values)
    parents = {item["down_revision"] for item in revisions if item.get("down_revision")}
    result = {
        "p2_core_closed": integrity["p2_core_closed"],
        "p2_acceptance_status": integrity["status"],
        "p2_gold_document_count": len(manifest["documents"]),
        "p2_gold_fact_count": len(manifest["facts"]),
        "p2_gold_sha256": hashlib.sha256(frozen).hexdigest(),
        "p2_approval_binding_validated": True,
        "local_gold_exists": local is not None,
        "local_and_repo_gold_identical": local == frozen if local is not None else None,
        "previous_p2_holdout_ids": sorted(holdout_ids),
        "previous_p2_holdout_consumed_ids": consumed,
        "consumption_chain_validated": True,
        "consumption_event_count": len(ledger.events),
        "v5_formal_consumption": [
            {
                "run_id": event.claim.run_id,
                "started_at": event.claim.started_at,
                "mode": event.claim.mode,
            }
            for event in ledger.events
            if holdout_ids.issubset(set(event.claim.holdout_ids))
        ],
        "original_proposal_unseen_document_upper_bound_assuming_two_fresh_reports": {
            "numerator": 2,
            "denominator": 30,
            "percent": 100 * 2 / 30,
        },
        "migration_count": len(revisions),
        "migration_heads": [
            item["revision"] for item in revisions if item["revision"] not in parents
        ],
        "existing_p3_scripts": sorted(p.name for p in (ROOT / "scripts").glob("p3_*.py")),
        "phase_a_artifact_exists": {name: (ROOT / name).is_file() for name in PHASE_A_PATHS},
    }
    if skip_database:
        result["database_probe_status"] = "not_attempted_in_static_mode"
        write_result(result, "probe-static-result.json")
        return
    engine = create_async_engine(EnvSettings().database_url, connect_args={"timeout": 5})
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SET TRANSACTION READ ONLY"))
            await connection.execute(text("SET LOCAL statement_timeout='5s'"))
            result["shared_development_database"] = {
                "transaction_read_only": await connection.scalar(
                    text("SHOW transaction_read_only")
                ),
                "alembic_revision": await connection.scalar(
                    text("SELECT version_num FROM alembic_version")
                ),
                "document_count": await connection.scalar(text("SELECT count(*) FROM documents")),
                "fact_count": await connection.scalar(text("SELECT count(*) FROM facts")),
                "content_tsv_exists": await connection.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name='chunks' "
                        "AND column_name='content_tsv')"
                    )
                ),
                "source_anchor_exists": await connection.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name='blocks' "
                        "AND column_name='source_anchor')"
                    )
                ),
            }
    except (SQLAlchemyError, TimeoutError, OSError) as exc:
        # 不输出 DSN、驱动错误正文或凭证。
        result["database_probe_error_type"] = type(exc).__name__
    finally:
        await engine.dispose()
    write_result(result, "probe-result.json")
    if "database_probe_error_type" in result:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-database", action="store_true", help="只核验仓库与历史产物")
    args = parser.parse_args()
    asyncio.run(main(skip_database=args.skip_database))
