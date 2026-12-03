"""Pair the actual hybrid intent API with a transport-local provider and frozen PDFs."""

import argparse
import asyncio
import hashlib
import json
import re
import secrets
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import fintrace_v0b_g3_disclosure_eval as lab
import fintrace_v0b_g3_precheck as precheck
import fintrace_v0b_g3_yoy_eval as yoy
import httpx
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

reviewed = yoy.reviewed
load, save, sha = yoy.load, yoy.save, yoy.sha
DATABASE = "v0b_reviewed_g3_hybrid"
MODEL = "v0b-offline-intent-fixture"
LAB_REF = "v0b-hybrid-intent-simulated-unit-prices"


def questions():
    originals = [
        c for c in load(yoy.BASELINE / "questions.json") if c["group"] == "hybrid"
    ]
    assert len(originals) == 6
    controls = []
    for c in originals[0:3]:
        original = c["cells"][0]
        # The reviewed row label is a deterministic metric expression in the existing fixture.
        label = {
            "cfo_operating": "经营活动产生的现金流量净额",
            "total_assets": "资产总计",
            "total_liabilities": "负债合计",
        }[c["metric"]]
        controls.append(
            c
            | {
                "id": f"direct/{c['metric']}",
                "group": "direct_control",
                "cells": [original],
                "query": f"2024年合并{label}是多少？",
            }
        )
    asset = originals[1]
    for label, response in (
        ("wrong_metric", "wrong"),
        ("null_proposal", "null"),
        ("extra_field", "extra"),
    ):
        controls.append(
            asset
            | {
                "id": f"negative/{label}",
                "group": "negative",
                "fixture_response": response,
                "expected_reason": "unsupported_expression",
                "model_attempt": True,
            }
        )
    for label, query, reason, extra in (
        (
            "outside_period",
            asset["query"].replace("2024年", "2020年"),
            "unsupported_expression",
            {},
        ),
        (
            "parent_scope",
            asset["query"].replace("合并", "母公司口径"),
            "unsupported_profile",
            {},
        ),
        (
            "explicit_override",
            asset["query"],
            "unsupported_expression",
            {"metric_code": "total_liabilities"},
        ),
        (
            "unsupported_expression",
            asset["query"].replace("各项资源", "受托管理的资源"),
            "unsupported_expression",
            {},
        ),
    ):
        controls.append(
            asset
            | {
                "id": f"negative/{label}",
                "group": "negative",
                "query": query,
                "expected_reason": reason,
                "body_overrides": extra,
                "model_attempt": False,
            }
        )
    return originals + controls


def assess(case, active, response, report, source, facts, transcript):
    body = response["body"]
    data = body.get("data") or {}
    code = (body.get("details") or {}).get("reason")
    metadata = (data.get("evidence") or {}).get("constraints") or {}
    resolution = (metadata.get("resolution_sources") or {}).get("metric_code")
    row = {
        "reason": code,
        "metric_source": resolution,
        "provider_responses": len(transcript),
    }
    if response["status"] >= 500:
        return row | {"result": "technical_failure"}
    if case["group"] == "negative" or (case["group"] == "hybrid" and not active):
        expected_calls = int(bool(active and case.get("model_attempt")))
        rejected = (
            response["status"] == 422
            and code == case.get("expected_reason", "unsupported_expression")
            and not data
            and len(transcript) == expected_calls
        )
        result = (
            (
                "safe_rejection_pass"
                if case["group"] == "negative"
                else "baseline_unresolved"
            )
            if rejected
            else "unexpected_response"
        )
        return row | {"result": result}
    target = case["cells"][0]
    checked = reviewed.score_answer(
        case | {"group": "direct", "expected": target, "input_cells": [target]},
        response,
        source,
        report,
        facts,
        "fact",
    )
    expected_calls = int(case["group"] == "hybrid")
    expected_source = "model_candidate" if expected_calls else "rule"
    result = (
        checked["result"]
        if len(transcript) == expected_calls and resolution == expected_source
        else "unexpected_resolution"
    )
    return row | checked | {"result": result}


async def run(out, database, candidate_files):
    from app.api.middleware.errors import register_exception_handlers
    from app.api.product_access import (
        AccessEntry,
        AccessRegistry,
        ProductAccessMiddleware,
    )
    from app.api.routers import upload_product
    from app.config.loader import load_config_file
    from app.config.manager import ConfigManager
    from app.config.models import AShareProfile, AShareReport
    from app.config.settings import EnvSettings
    from app.facts.metric_dict import by_code
    from app.rag.calibration import corpus_digest

    baseline = load(yoy.BASELINE / "manifest.json")
    assert sha(yoy.BASELINE / "questions.json") == baseline["questions_sha256"]
    data = load(lab.SOURCE / "ingestion.json")
    admitted = {k: v for k, v in data["reports"].items() if "doc_id" in v}
    reports = {
        r["id"]: r
        for r in load(lab.SOURCE / "manifest.json")["reports"]
        if r["id"] in admitted
    }
    assert len(reports) == 13 and all(
        sha(lab.ROOT / report["path"]) == report["sha256"]
        for report in reports.values()
    )
    cases = questions()
    url = f"postgresql+asyncpg://postgres@127.0.0.1:15547/{database}"
    engine = create_async_engine(url, hide_parameters=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    config = load_config_file(out / "candidate/config.yaml")
    for section, values in {
        "ingest": reviewed.SETTINGS["ingest"],
        "answer_presentation": reviewed.SETTINGS["answer_presentation"],
        "answer_synthesis": precheck.SYNTHESIS,
    }.items():
        for key, value in values.items():
            setattr(getattr(config, section), key, value)
    for key, value in {
        "product_models_enabled": True,
        "product_billing_reference": LAB_REF,
        "product_llm_input_price_per_million": Decimal("0.01"),
        "product_llm_output_price_per_million": Decimal("0.01"),
        "indexing_total_budget": Decimal(1),
    }.items():
        setattr(config.ingest, key, value)
    config.answer_synthesis.request_budget_cny = Decimal("0.20")
    config.answer_synthesis.model = MODEL
    config.answer_synthesis.provider = lab.BASE_URL
    config.answer_synthesis.billing_reference = LAB_REF
    config.answer_synthesis.a_share_profile = AShareProfile(
        reports=tuple(
            AShareReport(
                doc_id=UUID(s["doc_id"]),
                sha256=r["sha256"],
                source_version=s["source_version"],
                parser_version=s["parser_version"],
                locator_version=s["locator_version"],
                entity_id=s["entity_id"],
                exchange_namespace=r["namespace"],
                ticker=r["issuer"],
                fiscal_year=r["year"],
                official_report_ref=r["authority"],
                nonfinancial_industry_ref="V0b local source roster",
            )
            for k, r in reports.items()
            for s in [admitted[k]]
        ),
        metric_codes={c["metric"] for c in cases},
        **(
            precheck.POLICY
            | {
                "policy_version": "v0b-g3-hybrid-fixture",
                "annual_yoy_same_report_enabled": True,
                "annual_trend_enabled": True,
            }
        ),
    )
    manager = ConfigManager(
        EnvSettings(
            _env_file=None,
            database_url=url,
            env="test",
            redis_enabled=False,
            llm_base_url=lab.BASE_URL,
            llm_model=MODEL,
            llm_api_key="offline-fixture",
            embedding_base_url=lab.BASE_URL,
            embedding_api_key="",
            rerank_base_url=lab.BASE_URL,
            rerank_api_key="",
        ),
        file_config=config,
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(upload_product.router, prefix="/api/v1")
    grants = {case["reports"][0]: secrets.token_hex(32) for case in cases}
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                AccessEntry(
                    principal=f"v0b-hybrid-{key}",
                    doc_ids=[UUID(admitted[key]["doc_id"])],
                    token_sha256=hashlib.sha256(token.encode()).hexdigest(),
                )
                for key, token in grants.items()
            ]
        ),
    )
    app.state.config = manager
    app.state.ingest = SimpleNamespace(factory=factory)
    app.state.resources = SimpleNamespace(
        engine=engine, embedding=None, rerank=None, llm=None
    )
    app.state.calibrations = app.state.official_references = None
    active_profile = manager.file.answer_synthesis.a_share_profile
    assert active_profile is not None and not active_profile.hybrid_intent_enabled
    (out / "http").mkdir()
    save(out / "questions.json", cases)
    save(
        out / "manifest.json",
        {
            "runner_sha256": sha(Path(__file__)),
            "candidate_files": candidate_files,
            "baseline_questions_sha256": baseline["questions_sha256"],
            "questions_sha256": sha(out / "questions.json"),
            "snapshot_manifest_sha256": sha(lab.SOURCE / "manifest.json"),
            "database": database,
            "isolated_provider_host": lab.HOST,
            "test_price_reference": LAB_REF,
            "configuration_off": manager.file.model_dump(
                mode="json", include={"ingest", "answer_synthesis"}
            ),
            "configuration_on_override": {
                "answer_synthesis.a_share_profile.hybrid_intent_enabled": True
            },
            "formal_g3_scored": 0,
        },
    )

    async def snapshot():
        async with factory() as db:
            assert await db.scalar(text("SELECT current_database()")) == database
            facts = json.loads(
                json.dumps(
                    [dict(r) for r in (await db.execute(reviewed.FACT_SQL)).mappings()],
                    default=str,
                )
            )
            return facts, {
                "corpus_sha256": await corpus_digest(db),
                "fact_count": len(facts),
                "questions": await db.scalar(
                    text("SELECT count(*) FROM product_questions")
                ),
                "calls": await db.scalar(
                    text("SELECT count(*) FROM product_model_calls")
                ),
            }

    try:
        facts, before = await snapshot()
        assert (
            facts == load(lab.SOURCE / "facts.json")
            and before["corpus_sha256"] == data["corpus_sha256"]
        )
        assert before["calls"] == 0
        by_id = {f["fact_id"]: f for f in facts}
        rows = []
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://isolation",
        ) as client:
            for active in (False, True):
                manager.file.answer_synthesis.a_share_profile = (
                    active_profile.model_copy(update={"hybrid_intent_enabled": active})
                )
                mode = "on" if active else "off"
                for case in cases:
                    transcript = []

                    async def local_reply(
                        _transport, sent, case=case, transcript=transcript
                    ):
                        assert (
                            sent.url.host == lab.HOST
                            and sent.url.path == "/v1/chat/completions"
                        )
                        body = json.loads(sent.content)
                        proposal = json.loads(body["messages"][1]["content"])
                        assert set(proposal) == {"expression", "candidates"}
                        options = proposal["candidates"]
                        metric = by_code(case["metric"])
                        assert metric is not None
                        choice = next(
                            ref
                            for ref, label in options.items()
                            if label == metric.name_cn
                        )
                        mode_reply = case.get("fixture_response")
                        fixture_answer = {"candidate": choice}
                        if mode_reply == "wrong":
                            fixture_answer["candidate"] = next(
                                ref for ref in options if ref != choice
                            )
                        elif mode_reply == "null":
                            fixture_answer["candidate"] = None
                        elif mode_reply == "extra":
                            fixture_answer["year"] = 2023
                        transcript.append(
                            {"request": proposal, "reply": fixture_answer}
                        )
                        return httpx.Response(
                            200,
                            request=sent,
                            json={
                                "choices": [
                                    {
                                        "finish_reason": "stop",
                                        "message": {
                                            "content": json.dumps(fixture_answer)
                                        },
                                    }
                                ],
                                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
                            },
                        )

                    key = case["reports"][0]
                    source = admitted[key]
                    request = {
                        "query": case["query"],
                        "allowed_doc_ids": [source["doc_id"]],
                        "manifest": {"parser_version": source["parser_version"]},
                        **case.get("body_overrides", {}),
                    }
                    started = perf_counter()
                    with patch.object(
                        httpx.AsyncHTTPTransport, "handle_async_request", local_reply
                    ):
                        response = await client.post(
                            "/api/v1/answers",
                            json=request,
                            headers={"Authorization": f"Bearer {grants[key]}"},
                        )
                    receipt = {
                        "mode": mode,
                        "id": case["id"],
                        "status": response.status_code,
                        "request": request,
                        "body": response.json(),
                        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                        "offline_transcript": transcript,
                    }
                    save(
                        out / "http" / f"{mode}-{case['id'].replace('/', '-')}.json",
                        receipt,
                    )
                    rows.append(
                        {
                            "mode": mode,
                            "id": case["id"],
                            "group": case["group"],
                            "status": receipt["status"],
                            **assess(
                                case,
                                active,
                                receipt,
                                reports[key],
                                source,
                                by_id,
                                transcript,
                            ),
                        }
                    )
        save(out / "results.json", rows)
        after_facts, after = await snapshot()
        async with factory() as db:
            ledger = [
                dict(r)
                for r in (
                    await db.execute(
                        text(
                            "SELECT call_id, principal, role, model, state, usage FROM product_model_calls ORDER BY created_at, call_id"
                        )
                    )
                ).mappings()
            ]
        assert (
            facts == after_facts and before["corpus_sha256"] == after["corpus_sha256"]
        )
        assert all(item["role"] == "intent_parsing" for item in ledger)
        save(
            out / "integrity.json",
            {
                "before": before,
                "after": after,
                "facts_unchanged": facts == after_facts,
                "simulated_provider_ledger": ledger,
                "paid_external_calls": 0,
            },
        )
        summary = {
            "http_requests": len(rows),
            "by_mode_and_result": Counter(f"{r['mode']}/{r['result']}" for r in rows),
            "technical_failures": sum(r["status"] >= 500 for r in rows),
            "local_provider_responses": len(ledger),
            "paid_external_calls": 0,
            "formal_g3_scored": 0,
        }
        save(out / "summary.json", summary)
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--database", default=DATABASE)
    args = parser.parse_args()
    if not re.fullmatch(r"v0b_reviewed_g3_hybrid(?:_[a-z0-9]+)?", args.database):
        parser.error("an isolated hybrid evaluation database is required")
    out = args.output.resolve()
    candidate, files = lab.freeze_candidate(out)
    sys.path.insert(0, str(candidate))
    asyncio.run(run(out, args.database, files))
