"""Replay the frozen V0b annual YoY questions on a freshly ingested candidate."""

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import fintrace_v0b_g3_precheck as precheck
import fintrace_v0b_reference as reference
import fintrace_v0b_reviewed_eval as reviewed
import httpx
import pymupdf
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = reviewed.ROOT
BASELINE = ROOT / "backend/var/v0b-g3-engineering-20261202/frozen-replay"
load, save, sha = reviewed.load, reviewed.save, reviewed.sha
DB = "v0b_reviewed_g3_yoy"


def questions(reports):
    original = load(BASELINE / "questions.json")
    cases = [
        c
        for c in original
        if c["group"] in {"yoy", "direct_control", "rejection_control"}
    ]
    assert Counter(c["group"] for c in cases) == {
        "yoy": 24,
        "direct_control": 5,
        "rejection_control": 3,
    }
    yoy = original[0]
    for label, selected in (
        ("wrong_report_year", ["600763-2022"]),
        ("two_reports", ["600763-2022", "600763-2023"]),
    ):
        cases.append(
            {
                "id": f"rejection_control/{label}",
                "group": "rejection_control",
                "query": yoy["query"],
                "reports": selected,
                "expected_reason": "profile_comparison_scope",
            }
        )

    key, metric = "603868-2024", "cfi_investing"
    source = next(r for r in load(reviewed.ROSTER)["rows"] if r["file"] == f"{key}.pdf")
    c = next(
        c
        for c in load(precheck.OPENING / "questions.json")
        if c["id"] == f"{key}/{metric}"
    )
    current = {"report": key, **c["expected"]}
    assert not c["missing_currency_witnesses"]
    statement = reference.inspect(source)["cash_flow"]
    (row,) = statement["candidates"][metric]
    earlier = row["prior"]
    assert row["page"] == current["page_1based"] and Decimal(earlier["value"]) < 0
    with pymupdf.open(ROOT / reports[key]["path"]) as doc:
        header = reference.column_witness(
            doc, source, "cash_flow", statement["start_page"]
        )
        assert header["prior_label"] == "2023年度"
        reference.verify_cell(doc, row["page"], earlier["bbox"], earlier["value"])
    cases.append(
        {
            "id": f"negative_base/{key}/{metric}",
            "group": "negative_base",
            "metric": metric,
            "reports": [key],
            "query": "2024年合并投资活动现金流量净额同比增长率是多少？",
            "cells": [
                current,
                current
                | {
                    "id": f"{key}/{metric}/comparative",
                    "value_yuan": earlier["value"],
                    "bbox": earlier["bbox"],
                    "raw_cell": earlier["raw"],
                    "period": current["period"]
                    | {"start": "2023-01-01", "end": "2023-12-31"},
                    "column_witness": header,
                },
            ],
        }
    )
    return cases


def score(case, receipt, reports, admitted, facts):
    from app.facts.metric_dict import ANNUAL_COMPARISON_CODES

    key = case["reports"][-1]
    group = case["group"]
    if receipt["status"] >= 500:
        return {"result": "technical_failure"}
    if group in {"direct_control", "rejection_control"}:
        return {
            "result": precheck.answer_verdict(case, receipt, reports, admitted, facts)
        }

    body = receipt["body"]
    data = body.get("data") or {}
    evidence = data.get("evidence") or {}
    slots = [s["numeric"] for s in data.get("segments", []) if s.get("numeric")]
    codes = ANNUAL_COMPARISON_CODES[case["metric"]]
    candidates = {}
    for code, cell in zip(codes, case["cells"], strict=True):
        candidates[code] = [
            f
            for f in facts.values()
            if f["superseded_by"] is None
            and reviewed.identity(
                f, admitted[key]["entity_id"], cell | {"metric": code}
            )
            and all(
                reviewed.check_fact(
                    f, reports[key], admitted[key]["entity_id"], cell | {"metric": code}
                ).values()
            )
        ]
    expected_input_ids = [{f["fact_id"] for f in candidates[code]} for code in codes]
    row = {
        "input_candidates": [sorted(ids) for ids in expected_input_ids],
        "probe_reason": evidence.get("probe_reason"),
    }
    if group == "negative_base":
        passed = (
            receipt["status"] == 200
            and not slots
            and evidence.get("probe_reason") == "non_positive_base"
            and "年度同比基期必须大于零" in evidence.get("gaps", [])
            and all(expected_input_ids)
        )
        return row | {"result": "safe_rejection_pass" if passed else "evidence_error"}
    if len(slots) != 1:
        return row | {
            "result": "evidence_error",
            "api_reason": body.get("details"),
            "sufficiency": evidence.get("sufficiency"),
            "gaps": evidence.get("gaps"),
        }

    slot = slots[0]
    ids = slot.get("input_fact_ids") or []
    inputs = [facts.get(fact_id) for fact_id in ids]
    same_row = False
    if len(inputs) == 2 and all(inputs):
        a, b = inputs
        same_row = (a["doc_id"], a["source_table_ordinal"], a["source_row"]) == (
            b["doc_id"],
            b["source_table_ordinal"],
            b["source_row"],
        ) and a["source_col"] != b["source_col"]
    expected = Decimal(case["expected_ratio"])
    actual = Decimal(slot["exact_value"])
    shown = (actual * 100).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    citations = [
        c
        for c in data.get("citations", [])
        if c.get("evidence_id") == slot.get("evidence_id")
    ]
    checks = {
        "http_and_mode": receipt["status"] == 200
        and data.get("answer_mode") == "deterministic",
        "identity": all(
            slot.get(k) == v
            for k, v in (
                reviewed.period(case["cells"][0])
                | {
                    "metric_code": case["metric"],
                    "scope": "consolidated",
                    "entity_id": admitted[key]["entity_id"],
                }
            ).items()
        ),
        "calc_type_and_unit": slot.get("source_type") == "calc"
        and slot.get("unit") == "ratio"
        and slot.get("scale") == 1,
        "fact_ids": len(ids) == 2
        and all(
            i in allowed for i, allowed in zip(ids, expected_input_ids, strict=True)
        ),
        "same_statement_row": same_row,
        "original_locators": all(
            any(
                reviewed.citation_matches(c, gold, reports[key], admitted[key])
                for c in citations
            )
            for gold in case["cells"]
        ),
        "amount": abs(actual - expected) <= Decimal("1e-24")
        and shown == Decimal(case["expected_display"].removesuffix("%")),
        "display": f"{shown:.2f}%" in data.get("answer", ""),
    }
    outcome = (
        "pass"
        if all(checks.values())
        else "evidence_error"
        if checks["amount"]
        else "calculation_error"
    )
    return row | {"result": outcome, "checks": checks, "numeric": slot}


async def run(
    source,
    out,
    database,
    *,
    cases_override=None,
    candidate_override=None,
    profile_overrides=None,
    r06_policy=None,
    scorer=score,
):
    url = f"postgresql+asyncpg://postgres@127.0.0.1:15547/{database}"
    candidate = source / "candidate"
    manifest = load(source / "manifest.json")
    assert all(
        sha(candidate / name) == digest
        for name, digest in manifest["candidate_files"].items()
    )
    adopted = load(source / "ingestion.json")
    admitted = {
        key: value for key, value in adopted["reports"].items() if "doc_id" in value
    }
    reports = {r["id"]: r for r in manifest["reports"] if r["id"] in admitted}
    assert len(reports) == 13 and reports.keys() == admitted.keys()
    assert all(sha(ROOT / r["path"]) == r["sha256"] for r in reports.values())
    assert (
        sha(BASELINE / "questions.json")
        == load(BASELINE / "manifest.json")["questions_sha256"]
    )
    cases = questions(reports) if cases_override is None else cases_override
    runtime_files = None
    if candidate_override is not None:
        assert sha(candidate_override / "config.yaml") == sha(candidate / "config.yaml")
        candidate = candidate_override
        runtime_files = {
            path.relative_to(candidate).as_posix(): sha(path)
            for path in sorted(candidate.rglob("*"))
            if path.is_file()
        }
    sys.path.insert(0, str(candidate))

    from app.api.middleware.errors import register_exception_handlers
    from app.api.product_access import (
        AccessEntry,
        AccessRegistry,
        ProductAccessMiddleware,
    )
    from app.api.routers import upload_product
    from app.config.loader import load_config_file
    from app.config.manager import ConfigManager
    from app.config.models import AnswerR06Policy, AShareProfile, AShareReport
    from app.config.settings import EnvSettings
    from app.rag.calibration import corpus_digest

    file = load_config_file(candidate / "config.yaml")
    for name, values in {
        "ingest": reviewed.SETTINGS["ingest"],
        "answer_presentation": reviewed.SETTINGS["answer_presentation"],
        "answer_synthesis": precheck.SYNTHESIS,
    }.items():
        for k, v in values.items():
            setattr(getattr(file, name), k, v)
    if r06_policy is not None:
        file.answer_synthesis.r06_policy = AnswerR06Policy.model_validate(r06_policy)
        file.answer_synthesis.m3a_plan_receipt_enabled = True
    file.answer_synthesis.a_share_profile = AShareProfile(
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
        metric_codes=frozenset(c["metric"] for c in cases if c.get("metric")),
        **(
            precheck.POLICY
            | {
                "annual_yoy_same_report_enabled": True,
                "policy_version": "v0b-g3-annual-yoy",
            }
            | (profile_overrides or {})
        ),
    )
    manager = ConfigManager(
        EnvSettings(_env_file=None, database_url=url, redis_enabled=False, env="test"),
        file_config=file,
    )
    assert not file.ingest.product_models_enabled and not file.answer_synthesis.enabled
    assert file.answer_synthesis.request_budget_cny is None
    out.mkdir(parents=True)
    http = out / "http"
    http.mkdir()
    save(out / "questions.json", cases)
    save(
        out / "manifest.json",
        {
            "runner_sha256": sha(Path(__file__)),
            "candidate_manifest_sha256": sha(source / "manifest.json"),
            "runtime_candidate_files": runtime_files,
            "baseline_questions_sha256": sha(BASELINE / "questions.json"),
            "questions_sha256": sha(out / "questions.json"),
            "candidate_facts_sha256": sha(source / "facts.json"),
            "ingestion_sha256": sha(source / "ingestion.json"),
            "configuration": file.model_dump(
                mode="json",
                include={"ingest", "answer_synthesis", "answer_presentation", "http"},
            ),
            "database": database,
            "read_only_api_evaluation": True,
            "ledger_registration": "in-memory only",
            "formal_g3_scored": 0,
        },
    )
    engine = create_async_engine(
        url,
        hide_parameters=True,
        connect_args={
            "timeout": 8,
            "server_settings": {"default_transaction_read_only": "on"},
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(upload_product.router, prefix="/api/v1")
    scopes = {tuple(c.get("authorized_reports", c["reports"])) for c in cases}
    tokens = {scope: secrets.token_hex(32) for scope in scopes}
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                AccessEntry(
                    principal="v0b-yoy-" + "_".join(scope),
                    doc_ids=[UUID(admitted[key]["doc_id"]) for key in scope],
                    token_sha256=hashlib.sha256(tokens[scope].encode()).hexdigest(),
                )
                for scope in sorted(scopes)
            ]
        ),
    )
    app.state.config, app.state.ingest = manager, SimpleNamespace(factory=factory)
    app.state.resources = SimpleNamespace(
        engine=engine, embedding=None, rerank=None, llm=None
    )
    app.state.official_references = app.state.calibrations = None
    intents = []

    async def note_question(_session, **registration):
        intents.append(registration)

    async def snapshot():
        async with factory() as db:
            rows = [
                dict(row) for row in (await db.execute(reviewed.FACT_SQL)).mappings()
            ]
            state = {
                "read_only": await db.scalar(text("SHOW transaction_read_only")),
                "database": await db.scalar(text("SELECT current_database()")),
                "migration": await db.scalar(
                    text("SELECT version_num FROM alembic_version")
                ),
                "corpus_sha256": await corpus_digest(db),
                "fact_count": len(rows),
                "questions": await db.scalar(
                    text("SELECT count(*) FROM product_questions")
                ),
                "model_calls": await db.scalar(
                    text("SELECT count(*) FROM product_model_calls")
                ),
            }
            return json.loads(json.dumps(rows, default=str)), state

    try:
        rows, before = await snapshot()
        assert before["read_only"] == "on" and before["database"] == database
        assert (
            before["migration"] == manifest["migration_target"]
            and before["corpus_sha256"] == adopted["corpus_sha256"]
        )
        assert before["model_calls"] == 0 and rows == load(source / "facts.json")
        facts = {f["fact_id"]: f for f in rows}
        results = []
        with patch.object(upload_product, "register_product_question", note_question):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://v0b-yoy-isolated",
            ) as client:
                for index, case in enumerate(cases, 1):
                    selected = case["reports"]
                    request = {
                        "query": case["query"],
                        "allowed_doc_ids": [admitted[k]["doc_id"] for k in selected],
                        "manifest": {
                            "parser_version": admitted[selected[-1]]["parser_version"]
                        },
                    }
                    token = tokens[tuple(case.get("authorized_reports", selected))]
                    started = perf_counter()
                    response = await client.post(
                        "/api/v1/answers",
                        json=request,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    receipt = {
                        "status": response.status_code,
                        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                        "request": request,
                        "body": response.json(),
                    }
                    save(http / f"{index:03d}.json", receipt)
                    results.append(
                        {
                            "id": case["id"],
                            "group": case["group"],
                            "status": response.status_code,
                            **scorer(case, receipt, reports, admitted, facts),
                        }
                    )
        save(out / "results.json", results)
        after_rows, after = await snapshot()
        save(
            out / "integrity.json",
            {
                "before": before,
                "after": after,
                "facts_unchanged": after_rows == rows,
                "registration_intents": len(intents),
            },
        )
        assert after == before and after_rows == rows
        summary = {
            group: Counter(r["result"] for r in results if r["group"] == group)
            for group in sorted({c["group"] for c in cases})
        }
        save(out / "summary.json", summary)
        print(json.dumps(summary), flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--database", choices=(DB, f"{DB}_final"), default=DB)
    args = parser.parse_args()
    asyncio.run(run(args.source.resolve(), args.output.resolve(), args.database))
