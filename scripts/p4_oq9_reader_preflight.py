"""独立真实语料副本的接线验收：测试能力仅 loopback，所有模型 HTTP 均禁止。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.config.settings import EnvSettings
from app.errors import ConfigError
from app.runs import repository
from app.runs.actions import ActionRegistry, NoopAction, registry_version
from app.runs.isolation import EnvironmentBinding, verify_environment
from app.runs.retrieval import RetrievalAction, RetrievalManifest
from app.runs.usage import ProviderProfile
from app.runs.wiring import build_action_registry
from app.runs.worker import RunWorker
from scripts.p4_oq9_fixture import oq9_fixture
from scripts.p4_oq9_p3_protection import write_new


def fixture_profile(kind: str) -> ProviderProfile:
    return ProviderProfile.model_validate(
        {
            "provider": "preflight-no-http-fixture",
            "base_url": "http://127.0.0.1:9/v1",
            "kind": kind,
            "model": "BAAI/bge-m3" if kind == "embedding" else "Qwen/Qwen3-Reranker-8B",
            "usage_schema": "embedding-usage-v1" if kind == "embedding" else "rerank-meta-v1",
            "tokens_per_input": 1,
            "max_attempts": 1,
            "verified": True,
            "test_only": True,
            "evidence_url": "fixture://forbidden-model-http",
            "evidence_sha256": "0" * 64,
        }
    )


async def preflight(copy_dir: Path, out: Path) -> dict[str, Any]:
    copied = json.loads((copy_dir / "copy.json").read_bytes())
    draft = json.loads((copy_dir / "retrieval-manifest.draft.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json(
        (copy_dir / "reader-binding.json").read_bytes()
    )
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("reader_credentials_outside_private_directory")
    dsn = dotenv_values(private).get("FINTRACE_RUNS_RETRIEVAL_DATABASE_URL")
    if not dsn:
        raise ValueError("reader_credentials_missing")
    manifest = RetrievalManifest(
        parser_version=draft["parser_version"],
        allowed_doc_ids=draft["allowed_doc_ids"],
        reader=binding,
        embedding=fixture_profile("embedding"),
        rerank=fixture_profile("rerank"),
        request_timeout_s=120.0,
    )
    await asyncio.to_thread(out.mkdir, parents=True, exist_ok=False)
    path = out / "fixture-only-manifest.json"
    write_new(path, manifest.model_dump(mode="json"))
    settings = EnvSettings(
        _env_file=None,
        env="test",
        database_url=EnvSettings().database_url,
        runs_retrieval_database_url=dsn,
        embedding_api_key=SecretStr("preflight-fixture-only"),
    )

    def config(manifest_path: Path) -> ConfigManager:
        return ConfigManager(
            settings,
            file_config=ConfigFile.model_validate(
                {"runs": {"retrieval_manifest_path": str(manifest_path.resolve())}}
            ),
        )

    registry = await build_action_registry(settings, config(path))
    attempts: list[str] = []

    def forbidden(request: httpx.Request) -> httpx.Response:
        attempts.append(request.url.path)
        raise AssertionError("preflight_model_http_forbidden")

    try:
        registered_action = registry.get("p3.retrieve@1")
        if not isinstance(registered_action, RetrievalAction):
            raise ValueError("retrieval_action_not_wired")
        factory = registered_action.reader_factory
        before = await verify_environment(factory, binding)
        async with factory() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            original = await session.scalar(
                text(
                    "SELECT source_data FROM ingest_jobs WHERE doc_id=:doc AND status='succeeded'"
                ),
                {"doc": copied["doc_id"]},
            )
            fact = (
                (
                    await session.execute(
                        text(
                            "SELECT f.* FROM facts f "
                            "JOIN table_cells c ON c.cell_id=f.source_cell_id "
                            "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=:doc "
                            "AND f.superseded_by IS NULL ORDER BY (f.metric_code='revenue') DESC,"
                            "f.confidence DESC,f.fact_id LIMIT 1"
                        ),
                        {"doc": copied["doc_id"]},
                    )
                )
                .mappings()
                .one()
            )
            lexical = await session.scalar(
                text(
                    "SELECT count(*) FROM chunks WHERE content_tsv @@ "
                    "plainto_tsquery('public.jiebacfg','revenue')"
                )
            )
        original_matches = (
            original is not None and hashlib.sha256(original).hexdigest() == copied["source_sha256"]
        )
        if not original_matches:
            raise ValueError("copied_original_bytes_mismatch")
        write_denied = False
        async with factory() as session:
            await session.execute(text("SET TRANSACTION READ WRITE"))
            try:
                await session.execute(text("UPDATE documents SET filename=filename WHERE false"))
            except DBAPIError as exc:
                write_denied = getattr(exc.orig, "sqlstate", None) == "42501"
        if not write_denied:
            raise ValueError("copy_reader_still_can_write")
        action = RetrievalAction(
            manifest,
            factory,
            embedding_api_key="fixture-only",
            rerank_api_key="fixture-only",
            transports={name: httpx.MockTransport(forbidden) for name in ("embedding", "rerank")},
        )
        run_registry = ActionRegistry([NoopAction(), action])
        body = {
            "query": f"{fact['period_end'].year}年{fact['metric_code']}是多少？",
            "allowed_doc_ids": draft["allowed_doc_ids"],
            "entity_id": str(fact["entity_id"]),
            "metric_code": fact["metric_code"],
            "scope": fact["scope"],
            "period_end": fact["period_end"].isoformat(),
            "period_start": fact["period_start"].isoformat() if fact["period_start"] else None,
            "period_type": fact["period_type"],
            "currency": fact["currency"],
            "manifest": {"parser_version": manifest.parser_version},
        }
        async with oq9_fixture() as ledger:
            run = await repository.create_run(
                ledger.writer,
                kind="linear_audit",
                plan=[
                    repository.PlanStep(
                        logical_step_id="actual-copy",
                        operation=action.operation,
                        canonical_args=body,
                    )
                ],
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
                execution_config={
                    "action_registry_version": registry_version(run_registry),
                    **action.frozen_config(),
                },
            )
            worker = RunWorker(ledger.writer, registry=run_registry)
            claim = await repository.claim_run(
                ledger.writer, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=300
            )
            if claim is None:
                raise ValueError("preflight_run_claim_failed")
            await worker.execute_run(run.run_id, claim[0])
            final = await repository.get_run(ledger.writer, run.run_id)
            step = (await repository.list_steps(ledger.writer, run.run_id))[0]
            bundle = step.result or {}
            if final.status.value != "succeeded" or attempts:
                write_new(
                    out / "failed-run.json",
                    {
                        "status": final.status.value,
                        "error": step.error,
                        "result": bundle,
                        "model_http_attempts": attempts,
                    },
                )
                raise ValueError("actual_copy_zero_model_run_failed")
            exact_fact = any(
                item.get("fact_id") == str(fact["fact_id"])
                and Decimal(item["value"]) == fact["value_num"]
                for item in bundle.get("items", [])
            )
            if not exact_fact:
                raise ValueError("actual_copied_fact_not_delivered")
            write_new(out / "bundle.json", bundle)
            budget = final.budget_snapshot
        after = await verify_environment(factory, binding)
        blocked = manifest.model_copy(
            update={"embedding": manifest.embedding.model_copy(update={"verified": False})}
        )
        blocked_path = out / "unverified-fixture-manifest.json"
        write_new(blocked_path, blocked.model_dump(mode="json"))
        rejected = False
        try:
            unexpected = await build_action_registry(settings, config(blocked_path))
        except ConfigError:
            rejected = True
        else:
            await unexpected.close()
        if not rejected or before != after:
            raise ValueError("preflight_guard_or_environment_changed")
        result = {
            "schema_version": "p4-reader-preflight-v1",
            "database": identity[0],
            "role": identity[1],
            "readonly": identity[2],
            "write_denied": write_denied,
            "original_bytes_match": original_matches,
            "lexical_matching_chunks": lexical,
            "run_status": final.status.value,
            "delivered_fact_matches": exact_fact,
            "budget_snapshot": budget,
            "model_http_attempts": len(attempts),
            "model_api_calls": 0,
            "reader_before_after_equal": before == after,
            "unverified_capability_rejected": rejected,
            "real_supplier_verified": False,
            "fixture_profile_only": True,
        }
        write_new(out / "preflight.json", result)
        return result
    finally:
        await registry.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(preflight(args.copy, args.out)), ensure_ascii=False, indent=2))
