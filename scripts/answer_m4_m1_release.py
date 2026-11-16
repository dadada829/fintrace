"""M1-scoped M4 checks on the existing isolated financial-report snapshot."""

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
import time
from decimal import Decimal
from pathlib import Path

import httpx
import yaml
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.api.product_budget import spent
from app.api.routers.upload_product import render_answer
from app.api.schemas.retrieve import EvidenceBundleModel
from app.config.manager import ConfigManager
from app.config.models import IngestSection, RetrievalSection
from app.config.settings import EnvSettings
from app.db.models.index_jobs import ProductModelCall
from app.main import create_app
from app.rag.calibration import corpus_digest, pipeline_digest
from scripts.answer_m3_calibration import isolated_engine
from scripts.export_score_calibration import load, save, sha


def stable_presentation(data):
    """跨请求仅归一化请求内证据 UUID，保留全部数值与来源身份。"""
    keys = (
        "answer_mode",
        "answer",
        "segments",
        "sources",
        "citations",
        "sufficiency",
        "health",
        "gaps",
        "warnings",
    )
    serialized = json.dumps({key: data[key] for key in keys}, ensure_ascii=False)
    for index, segment in enumerate(data["segments"]):
        evidence_id = segment["evidence_id"]
        assert evidence_id == segment["numeric"]["evidence_id"]
        serialized = serialized.replace(evidence_id, f"numeric-slot-{index}")
    return json.loads(serialized)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--issuers", nargs="+", default=["FAST", "LECO", "POOL"])
    parser.add_argument("--file-refresh", action="store_true")
    args = parser.parse_args()
    evidence = ROOT / "docs/evaluation/answer/m1-table-fallback-20261116"
    out = ROOT / "backend/var/adr0073-m4-m1-20261116" / args.run
    out.mkdir(parents=True, exist_ok=False)
    acceptance = load(evidence / "m1-acceptance.json")
    assert pipeline_digest() == acceptance["pipeline_sha256"]
    calibration = evidence / "calibration.json"
    assert sha(calibration) == acceptance["calibration_sha256"]
    cases = load(evidence / "questions-frozen-v1.json")
    selected = [
        next(c for c in cases if c["issuer_group"] == issuer and c["expected_complete"])
        for issuer in args.issuers
    ]
    token = secrets.token_urlsafe(32)
    access = out / "access.json"
    save(
        access,
        {
            "version": "upload-access-v1",
            "entries": [
                {
                    "principal": "adr0073-m4-m1",
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "doc_ids": sorted({c["request"]["allowed_doc_ids"][0] for c in cases}),
                }
            ],
        },
    )
    resources = ROOT / "backend/var/adr0073-m1-20261114/independent-v4/resources.json"
    async with isolated_engine(resources) as engine:
        factory = async_sessionmaker(engine)
        async with factory() as session:
            corpus = await corpus_digest(session)
            assert corpus == acceptance["corpus_sha256"]
            before = await spent(session)
            count_before = await session.scalar(select(func.count()).select_from(ProductModelCall))
        env = EnvSettings().model_copy(
            update={
                "database_url": engine.url.render_as_string(hide_password=False),
                "redis_enabled": False,
                "env": "test",
                "log_level": "CRITICAL",
            }
        )
        manager = ConfigManager(env)
        cfg = load(ROOT / "backend/var/upload-processing-20261027/final/ingest-config.json")
        cfg.update(
            product_access_file=str(access),
            product_access_sha256=sha(access),
            product_models_enabled=False,
            product_max_questions=100000,
            auto_embed_enabled=False,
            auto_facts_enabled=False,
        )
        manager.file.ingest = IngestSection.model_validate(cfg)
        manager.file.retrieval = RetrievalSection(
            calibration_file=str(calibration), calibration_sha256=sha(calibration)
        )
        manager.file.answer_presentation.enabled = True
        manager.file.answer_synthesis.enabled = False
        manager.file.http.request_timeout_s = 120
        manager.file.storage.data_dir = str(out / "storage")
        manager.file.storage.min_free_mb = 0
        config_path = out / "runtime.yaml"
        if args.file_refresh:
            config_path.write_text(
                yaml.safe_dump(manager.file.model_dump(mode="json")), encoding="utf-8"
            )
            env = env.model_copy(update={"config_file": str(config_path)})
            manager = ConfigManager(env)
        initial_config = manager.file.model_dump(mode="json")

        async def presentation_enabled(enabled, case_id):
            if args.file_refresh:
                payload = manager.file.model_dump(mode="json")
                payload["answer_presentation"]["enabled"] = enabled
                config_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
                await manager.refresh(with_db=False)
                save(
                    out / f"{case_id}-refresh-{enabled}.json",
                    {
                        "requested_enabled": enabled,
                        "effective_enabled": manager.file.answer_presentation.enabled,
                        "runtime_config_sha256": sha(config_path),
                        "applied": manager.file.answer_presentation.enabled == enabled,
                    },
                )
            else:
                manager.file.answer_presentation.enabled = enabled
            assert manager.file.answer_presentation.enabled == enabled
            expected_config = {**initial_config, "answer_presentation": {"enabled": enabled}}
            assert manager.file.model_dump(mode="json") == expected_config

        save(
            out / "start.json",
            {
                "pipeline_sha256": pipeline_digest(),
                "config_manager_sha256": sha(ROOT / "backend/app/config/manager.py"),
                "corpus_sha256": corpus,
                "calibration_sha256": sha(calibration),
                "request_timeout_s": 120,
                "ledger_before_cny": str(before),
                "model_calls_before": count_before,
                "presentation_enabled": True,
                "synthesis_enabled": False,
                "product_models_enabled": False,
                "concurrency": 1,
            },
        )
        app = create_app(env, config=manager, configure_logging=False, load_db_overrides=False)
        checks = []
        async with app.router.lifespan_context(app):
            assert app.state.calibrations.all()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://m4-isolated",
                headers={"Authorization": f"Bearer {token}"},
            ) as client:
                for case in selected:
                    started = time.monotonic()
                    response = await client.post("/api/v1/answers", json=case["request"])
                    save(
                        out / f"{case['id']}-enabled.json",
                        {
                            "status": response.status_code,
                            "body": response.json(),
                            "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
                        },
                    )
                    assert response.status_code == 200
                    data = response.json()["data"]
                    assert data["answer_mode"] == "deterministic"
                    (numeric,) = [segment["numeric"] for segment in data["segments"]]
                    reference = case["reference"]
                    assert Decimal(numeric["value"]) == Decimal(reference["value"])
                    assert (
                        Decimal(numeric["exact_value"])
                        == Decimal(reference["value"]) * reference["scale"]
                    )
                    assert all(
                        numeric[key] == reference[key]
                        for key in (
                            "unit",
                            "scale",
                            "currency",
                            "period_type",
                            "period_start",
                            "period_end",
                        )
                    )
                    bundle = EvidenceBundleModel.model_validate(data["evidence"])
                    baseline = render_answer(bundle, [i.evidence_id for i in bundle.items[:3]])
                    # The old renderer defines the actual legacy response contract.
                    assert isinstance(data["answer"], str) and data["answer"]
                    legacy = {key: value for key, value in baseline.items() if key != "answer"}
                    assert all(data[key] == value for key, value in legacy.items())
                    await presentation_enabled(False, case["id"])
                    rolled = await client.post("/api/v1/answers", json=case["request"])
                    save(
                        out / f"{case['id']}-disabled.json",
                        {
                            "status": rolled.status_code,
                            "body": rolled.json(),
                        },
                    )
                    assert rolled.status_code == 200
                    old = rolled.json()["data"]
                    old_bundle = EvidenceBundleModel.model_validate(old["evidence"])
                    expected = render_answer(
                        old_bundle, [i.evidence_id for i in old_bundle.items[:3]]
                    )
                    assert old == expected
                    await presentation_enabled(True, case["id"])
                    restored = await client.post("/api/v1/answers", json=case["request"])
                    save(
                        out / f"{case['id']}-restored.json",
                        {
                            "status": restored.status_code,
                            "body": restored.json(),
                        },
                    )
                    assert restored.status_code == 200
                    restored_data = restored.json()["data"]
                    assert stable_presentation(restored_data) == stable_presentation(data)
                    checks.append(
                        {
                            "id": case["id"],
                            "legacy_fields_equal": True,
                            "rollback_matches_renderer": True,
                            "reenabled_response_equal": True,
                            "configuration_equivalent_except_flag": True,
                            "elapsed_pair_ms": round((time.monotonic() - started) * 1000, 2),
                        }
                    )
                    save(out / f"{case['id']}-checks.json", checks[-1])
                    print(args.run, case["id"], "compatible / rolled back", flush=True)
                denied = await client.post(
                    "/api/v1/answers",
                    json=selected[0]["request"],
                    headers={"Authorization": "Bearer invalid"},
                )
                save(
                    out / "invalid-auth.json", {"status": denied.status_code, "body": denied.json()}
                )
                assert denied.status_code in (401, 403)
                invalid = await client.post(
                    "/api/v1/answers", json={**selected[0]["request"], "query": ""}
                )
                save(
                    out / "invalid-query.json",
                    {"status": invalid.status_code, "body": invalid.json()},
                )
                assert invalid.status_code == 422
        async with factory() as session:
            after = await spent(session)
            count_after = await session.scalar(select(func.count()).select_from(ProductModelCall))
            assert await corpus_digest(session) == corpus
        assert before == after and count_before == count_after
        assert pipeline_digest() == acceptance["pipeline_sha256"]
        save(
            out / "summary.json",
            {
                "passed": True,
                "run": args.run,
                "pipeline_sha256": pipeline_digest(),
                "config_manager_sha256": sha(ROOT / "backend/app/config/manager.py"),
                "corpus_sha256": corpus,
                "calibration_sha256": sha(calibration),
                "calibration_loaded": True,
                "issuer_checks": checks,
                "invalid_auth_status": denied.status_code,
                "invalid_request_status": invalid.status_code,
                "new_model_calls": count_after - count_before,
                "ledger_before_cny": str(before),
                "ledger_after_cny": str(after),
                "production_modified": False,
                "file_refresh_exercised": args.file_refresh,
            },
        )


if __name__ == "__main__":
    asyncio.run(main())
