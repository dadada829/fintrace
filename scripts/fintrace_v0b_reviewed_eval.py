"""Run the reviewed V0b reference through isolated PostgreSQL and /api/v1/answers."""

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import traceback
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from uuid import UUID

import httpx
import pymupdf
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / ".git").exists()
)
DOCS = ROOT / "docs/evaluation"
REFERENCE = DOCS / "fintrace-v1-v0b-non-independent-reference-v1.json"
ROSTER = DOCS / "fintrace-v1-v0b-source-review-20261202.json"
REVISION = "20261201_2030_question_control"
INGEST_WORKERS = 6
SETTINGS = {
    "ingest": {
        "auto_embed_enabled": False,
        "ocr_enabled": False,
        "product_models_enabled": False,
        "product_max_questions": 100000,
    },
    "answer_presentation": {"v2_enabled": True},
    "answer_synthesis": {
        "enabled": False,
        "text_evidence_enabled": False,
        "composite_enabled": False,
    },
    "profile": {
        "policy_version": "v0b-reviewed-engineering",
        "lexical_rewrite_enabled": True,
        "adaptive_retrieval_enabled": True,
    },
}
FACT_SQL = text("""
SELECT f.*, e.ticker, t.doc_id, d.file_hash, t.statement_kind, t.ordinal, t.title,
       coalesce(c.page_no,t.page_no) AS page_no, c.bbox, c.raw_text
FROM facts f JOIN entities e USING (entity_id)
JOIN table_cells c ON c.cell_id=f.source_cell_id JOIN tables t USING (table_id)
JOIN documents d USING (doc_id)
ORDER BY t.doc_id, f.metric_code, f.period_end, f.fact_id
""")


def load(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2, default=str)
        out.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value or "")).replace(
        "−", "-"
    )


def currency_review(report, pdf):
    unknown = [v for v in report["direct"].values() if v["currency"] != "CNY"]
    if not unknown:
        return None
    pattern = re.compile(
        r"(?:列报货币|列报币种|呈报货币|记账本位币|"
        r"(?:人民币元为单位|以人民币(?:列报|表示|表述|列示|呈列|为单位))|"
        r"财务附注中报表的单位为:|(?:单位:人民币|币种:人民币)|"
        r"(?:外币财务报表的折算|境外经营的财务报表)|"
        r"财务报表.{0,15}人民币)"
    )
    evidence = []
    first = min(h["heading_page"] for h in report["headers"].values())
    for index, page in enumerate(pdf):
        source = normalized(page.get_text())
        matches = [
            m
            for m in pattern.finditer(source)
            if first - 5 <= index <= first + 60
            or "人民币" in source[m.start() - 20 : m.end() + 20]
        ]
        if matches:
            evidence.append(
                {
                    "page_1based": index + 1,
                    "excerpts": list(
                        dict.fromkeys(
                            source[max(0, m.start() - 20) : m.end() + 45]
                            for m in matches
                        )
                    ),
                }
            )
    code = report["issuer_code"]
    reasons = {
        "002273": "主表仅写元，记账本位币说明区分本公司、境内外子公司。外币交易折算段未声明三表列报币种。",
        "002372": "财务报表章节开头写「财务附注中报表的单位为：人民币元」，财务报表附注标题也写人民币元。主表自身写元，查得声明明指附注，未找到明确覆盖三张合并主表的列报声明。",
        "002468": "主表和财务报表章节的单位声明均仅写元。外汇风险敞口人民币列示仅覆盖该附注明细。",
        "300012": "主表仅写元，附注人民币说明是记账本位币。外币报表折算政策未明确指定三表的列报币种。",
    }
    return {
        "report": f"{code}-{report['report_year']}",
        "sha256": report["pdf_sha256"],
        "finding": reasons[code],
        "search_pages": len(pdf),
        "evidence": evidence,
        "missing_direct": [g["id"] for g in unknown],
        "missing_opening": [
            g["id"]
            for g in report["opening_witnesses"].values()
            if g["currency"] != "CNY"
        ],
        "missing_derived": [
            f"{code}-{report['report_year']}/{k}"
            for k, g in report["derived"].items()
            if g["status"] == "币种见证待复核"
        ],
    }


def freeze(out):
    out.mkdir(parents=True)
    reference = load(REFERENCE)
    roster = load(ROSTER)
    assert (
        sha(REFERENCE)
        == "3773f34f4e4efe1e0e5b2ced954cd454b9cc13403a2a215d9d1753f16f754a40"
    )
    assert sha(ROSTER) == reference["source_roster_sha256"]
    rows = {(r["issuer_code"], r["year"]): r for r in roster["rows"]}
    reviews, reports, cases = [], [], []
    for report in reference["reports"]:
        code, year = report["issuer_code"], report["report_year"]
        report_id = f"{code}-{year}"
        row = rows[(code, year)]
        path = ROOT / report["pdf"]
        assert sha(path) == report["pdf_sha256"] == row["sha256"]
        with pymupdf.open(path) as pdf:
            review = currency_review(report, pdf)
        if review:
            reviews.append(review)
        reports.append(
            {
                "id": report_id,
                "path": report["pdf"],
                "sha256": row["sha256"],
                "issuer": code,
                "name": report["issuer_name"],
                "year": year,
                "namespace": "cn-szse" if row["exchange"] == "SZSE" else "cn-sse",
                "authority": row["attachment_url"],
            }
        )
        sources = {**report["direct"], **report["opening_witnesses"]}
        for group in ("direct", "derived"):
            for metric, gold in report[group].items():
                specs = (
                    [gold]
                    if group == "direct"
                    else [sources[i["key"]] for i in gold["inputs"]]
                )
                missing = [g["id"] for g in specs if g["currency"] != "CNY"]
                cases.append(
                    {
                        "id": f"{report_id}/{metric}",
                        "report": report_id,
                        "group": group,
                        "metric": metric,
                        "query": f"{year}年合并口径{gold['label']}是多少？",
                        "missing_currency_witnesses": missing,
                        "expected": gold,
                        "input_cells": specs,
                    }
                )
    save(
        out / "currency-review.json",
        {
            "policy": "明确覆盖目标合并报表的人民币原文见证。元、记账本位币和仅限定于附注的币种不外推。",
            "new_primary_statement_witnesses": [],
            "reviews": reviews,
        },
    )
    save(out / "questions.json", cases)
    candidate = out / "candidate"
    candidate.mkdir()
    for dirname in ("app", "migrations"):
        shutil.copytree(
            ROOT / "backend" / dirname,
            candidate / dirname,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    for name in ("alembic.ini", "config.yaml", "pyproject.toml", "uv.lock"):
        shutil.copy2(ROOT / "backend" / name, candidate / name)
    shutil.copy2(__file__, candidate / "runner.py")
    files = {
        p.relative_to(candidate).as_posix(): sha(p)
        for p in sorted(candidate.rglob("*"))
        if p.is_file()
    }
    distributions = sorted(
        (d.metadata["Name"], d.version) for d in importlib.metadata.distributions()
    )
    save(
        out / "manifest.json",
        {
            "revision": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
            "candidate_files": files,
            "python": sys.version,
            "dependencies": distributions,
            "migration_target": REVISION,
            "settings_overrides": SETTINGS,
            "runtime_configuration": "Frozen config.yaml, clean EnvSettings, no model clients or calibration",
            "ingestion_order": f"earliest to latest per issuer; up to {INGEST_WORKERS} issuer workers",
            "reports": reports,
            "reference_sha256": sha(REFERENCE),
            "roster_sha256": sha(ROSTER),
            "signoff_sha256": sha(DOCS / "fintrace-v1-v0b-signoff.md"),
            "reference_md_sha256": sha(
                DOCS / "fintrace-v1-v0b-non-independent-reference-v1.md"
            ),
            "currency_review_sha256": sha(out / "currency-review.json"),
            "questions_sha256": sha(out / "questions.json"),
            "counts": {
                group: dict(
                    Counter(
                        "missing_evidence"
                        if c["missing_currency_witnesses"]
                        else "eligible"
                        for c in cases
                        if c["group"] == group
                    )
                )
                | {"planned": sum(c["group"] == group for c in cases)}
                for group in ("direct", "derived")
            },
        },
    )


def period(gold):
    p = gold["period"]
    return {
        "period_type": "duration" if p["start"] else "point_in_time",
        "period_end": p["end"],
        "period_start": p["start"],
    }


def identity(fact, entity, gold):
    return (
        fact.get("entity_id") == entity
        and fact.get("metric_code") == gold["metric"]
        and all(
            fact.get(k) == v
            for k, v in dict(period(gold), scope="consolidated", currency="CNY").items()
        )
    )


def cell_bbox(actual, expected):
    if not actual or not expected:
        return False
    a, b = pymupdf.Rect(actual), pymupdf.Rect(expected)
    middle = (b.tl + b.br) / 2
    return a.contains(middle) and (a & b).get_area() >= 0.65 * b.get_area()


def decimal_cell(raw):
    value = normalized(raw).replace(",", "")
    return Decimal(
        "-" + value[1:-1] if value.startswith("(") and value.endswith(")") else value
    )


def eq_cell(raw, gold):
    try:
        return decimal_cell(raw) == Decimal(gold["value_yuan"])
    except ArithmeticError:
        return False


def check_fact(fact, report, entity, gold):
    metric = gold.get("metric")
    if gold["period"]["type"] == "opening_of_same_report_period":
        opening_metric = gold["id"].split("/")[-1]
        allowed_metrics = {opening_metric, opening_metric.removeprefix("opening_")}
        expected_period = {
            "period_type": "point_in_time",
            "period_start": None,
            "period_end": f"{report['year'] - 1}-12-31",
        }
    else:
        expected_period = period(gold)
        allowed_metrics = {metric}
    return {
        "issuer": fact["entity_id"] == entity and fact["ticker"] == report["issuer"],
        "metric": fact["metric_code"] in allowed_metrics,
        "period": all(fact[k] == v for k, v in expected_period.items())
        and fact["period_precision"] == "exact",
        "scope": fact["scope"] == gold["scope"],
        "currency": fact["currency"] == "CNY",
        "unit_and_scale": fact["unit"] in {"CNY", "元", "人民币元"}
        and fact["scale"] == 1,
        "amount": Decimal(fact["value_num"]) * fact["scale"]
        == Decimal(gold["value_yuan"]),
        "report": fact["file_hash"] == report["sha256"],
        "locator": fact["page_no"] == gold["page_1based"]
        and cell_bbox(fact["bbox"], gold["bbox"])
        and eq_cell(fact["raw_text"], gold),
    }


async def ingest(factory, report, config):
    from app.facts.issuer import IssuerIdentity
    from app.facts.production import FactProductionRuntime
    from app.facts.production import get_job as get_fact_job
    from app.ingest.jobs import IngestRuntime, get_job, submit_job

    async def finished(job_id):
        async with asyncio.timeout(300):
            while True:
                admitted = await get_fact_job(factory, job_id)
                if admitted.status not in {"pending", "running"}:
                    return admitted
                await asyncio.sleep(0.1)

    path = ROOT / report["path"]
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == report["sha256"]
    facts = FactProductionRuntime(factory)
    runtime = IngestRuntime(factory, config, None, facts=facts)
    try:
        job = await submit_job(
            factory, data=raw, filename=path.name, embed=False, trace_id="v0b-reviewed"
        )
        await runtime.run(job.job_id)
        job = await get_job(factory, job.job_id)
        if job.status.value != "succeeded":
            raise RuntimeError(f"Ingest {job.status}: {job.progress}")
        produced = await finished(UUID(job.progress["facts"]["job_id"]))
        if produced.status == "awaiting_entity":
            await facts.confirm(
                produced.job_id,
                IssuerIdentity(report["namespace"], report["issuer"], report["name"]),
                actor="v0b-reviewed",
                reason="Same-version PDF bound to the announcement roster",
            )
            produced = await finished(produced.job_id)
        if produced.status != "succeeded" or produced.entity_id is None:
            raise RuntimeError(f"Fact production {produced.status}: {produced.error}")
        async with factory() as db:
            stored = await db.scalar(
                text("SELECT source_data FROM ingest_jobs WHERE job_id=:id"),
                {"id": job.job_id},
            )
            assert bytes(stored) == raw
        return {
            "doc_id": str(job.doc_id),
            "entity_id": str(produced.entity_id),
            "ingest_job": str(job.job_id),
            "fact_job": str(produced.job_id),
        }
    finally:
        await runtime.close()
        await facts.close()


def ingest_issuer(url, reports, ingest_config, admissions_dir):
    from app.config.models import IngestSection

    async def run_issuer():
        engine = create_async_engine(
            url, hide_parameters=True, connect_args={"timeout": 8}
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        try:
            output = {}
            for report in sorted(reports, key=lambda r: r["year"]):
                report_id = report["id"]
                try:
                    result = await ingest(
                        factory, report, IngestSection.model_validate(ingest_config)
                    )
                except Exception:  # noqa: BLE001 - retain failed report receipts and continue the cohort
                    result = {"error": traceback.format_exc()}
                output[report_id] = result
                save(admissions_dir / f"{report_id}.json", result)
                print(
                    "ingest",
                    report_id,
                    "error" if "error" in result else result["doc_id"],
                    flush=True,
                )
            return output
        finally:
            await engine.dispose()

    return asyncio.run(run_issuer())


def score_g1(cases, reports, admitted, facts):
    results = []
    for c in cases:
        if c["group"] != "direct":
            continue
        source = admitted[c["report"]]
        report, gold = reports[c["report"]], c["expected"]
        row = {
            "id": c["id"],
            "report": c["report"],
            "metric": c["metric"],
            "table": gold["table"],
        }
        if c["missing_currency_witnesses"]:
            row.update(
                result="qualification_insufficient",
                missing=c["missing_currency_witnesses"],
            )
        elif "error" in source:
            row.update(result="technical_failure", error=source["error"])
        else:
            entity = source["entity_id"]
            same_metric = [
                f
                for f in facts
                if f["metric_code"] == c["metric"]
                and (
                    f["doc_id"] == source["doc_id"]
                    or (
                        f["entity_id"] == entity
                        and f["period_end"] == gold["period"]["end"]
                    )
                )
            ]
            matches = [
                f
                for f in same_metric
                if f["superseded_by"] is None and identity(f, entity, gold)
            ]
            # A wrong period kind or currency on an existing Fact is an ingestion failure.
            gap = not any(
                f["superseded_by"] is None
                and f["entity_id"] == entity
                and f["scope"] == gold["scope"]
                and f["period_end"] == gold["period"]["end"]
                for f in same_metric
            )
            candidates = [
                {
                    "fact_id": f["fact_id"],
                    "active": f["superseded_by"] is None,
                    "checks": check_fact(f, report, entity, gold),
                }
                for f in same_metric
            ]
            correct = [
                v for v in candidates if v["active"] and all(v["checks"].values())
            ]
            row.update(
                result="pass"
                if len(correct) == 1 and len(matches) == 1
                else "ingestion_error",
                natural_gap=gap,
                active_identity_facts=[f["fact_id"] for f in matches],
                candidates=candidates,
            )
        results.append(row)
    return results


def citation_matches(citation, gold, report, source):
    # Some versions emit all cells in the row. The amount cell must match on its own.
    return (
        citation.get("doc_id") == source["doc_id"]
        and citation.get("document_hash") == report["sha256"]
        and citation.get("source_version") == source["source_version"]
        and citation.get("parser_version") == source["parser_version"]
        and citation.get("locator_version") == source["locator_version"]
        and eq_cell(citation.get("quote"), gold)
        and any(
            loc.get("page_no") == gold["page_1based"]
            and cell_bbox(loc.get("bbox"), gold["bbox"])
            for loc in citation.get("locators", [])
        )
    )


def score_answer(case, receipt, source, report, facts_by_id, expected_source):
    if receipt["status"] >= 500:
        return {"result": "technical_failure"}
    data = receipt["body"].get("data") or {}
    segments = data.get("segments") or []
    slots = [s["numeric"] for s in segments if s.get("numeric")]
    if len(slots) != 1:
        return {
            "result": "evidence_error",
            "numeric_slots": len(slots),
            "api_reason": (
                receipt["body"].get("details") or data.get("evidence") or {}
            ),
        }
    actual = slots[0]
    gold = case["expected"]
    is_derived = case["group"] == "derived"
    from app.facts.metric_dict import by_code

    metric = by_code(case["metric"])
    if is_derived:
        p = {
            "period_start": None
            if metric.period_type.value == "point_in_time"
            else f"{report['year']}-01-01",
            "period_end": f"{report['year']}-12-31",
            "period_type": metric.period_type.value,
        }
        is_percent = gold["display"].endswith("%")
        scaled = Decimal(actual["exact_value"]) * (100 if is_percent else 1)
        shown = scaled.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        amount = shown == Decimal(gold["display"].removesuffix("%").removesuffix(" 倍"))
        exact = abs(
            Decimal(actual["exact_value"])
            - Decimal(gold["ratio_decimal_50digit_context"])
        ) <= Decimal("1e-24")
        unit = actual.get("unit") == "ratio" and actual.get("scale") == 1
        inputs = [
            facts_by_id.get(fact_id) for fact_id in actual.get("input_fact_ids") or []
        ]
        input_identity = len(inputs) == len(case["input_cells"]) and all(
            sum(
                f is not None
                and all(check_fact(f, report, source["entity_id"], cell).values())
                for f in inputs
            )
            == 1
            for cell in case["input_cells"]
        )
    else:
        p = period(gold)
        amount = Decimal(actual["exact_value"]) == Decimal(gold["value_yuan"])
        exact = amount
        unit = (
            actual.get("unit") in {"CNY", "元", "人民币元"} and actual.get("scale") == 1
        )
        input_identity = True
    citations = [
        v
        for v in data.get("citations", [])
        if v.get("evidence_id") == actual.get("evidence_id")
    ]
    checks = {
        "http_and_answer_mode": receipt["status"] == 200
        and data.get("answer_mode") == "deterministic",
        "source_type": actual.get("source_type") == expected_source,
        "identity": all(
            actual.get(k) == v
            for k, v in dict(
                p,
                entity_id=source["entity_id"],
                metric_code=case["metric"],
                scope="consolidated",
            ).items()
        ),
        "currency": actual.get("currency") == "CNY"
        if not is_derived
        else all(f and f["currency"] == "CNY" for f in inputs),
        "unit_and_scale": unit,
        "citations": all(
            any(citation_matches(v, g, report, source) for v in citations)
            for g in case["input_cells"]
        ),
        "inputs": input_identity,
        "amount": amount and exact,
    }
    if all(checks.values()):
        result = "pass"
    elif not checks["amount"] and is_derived:
        result = "calculation_error"
    else:
        result = "evidence_error"
    return {"result": result, "checks": checks, "numeric": actual}


async def request(client, case, source, out, side):
    payload = {"allowed_doc_ids": [source["doc_id"]], "query": case["query"]}
    start = perf_counter()
    try:
        response = await client.post("/api/v1/answers", json=payload)
        receipt = {"status": response.status_code, "body": response.json()}
    except (httpx.HTTPError, ValueError):
        receipt = {"status": 599, "error": traceback.format_exc(), "body": {}}
    receipt.update(
        {
            "id": case["id"],
            "side": side,
            "request": payload,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        }
    )
    name = case["id"].replace("/", "--") + f"--{side}.json"
    save(out / name, receipt)
    return receipt


def distribution(rows, key):
    counts = Counter(row[key] for row in rows)
    return dict(counts) | {
        "planned": len(rows),
        "executed": len(rows) - counts["qualification_insufficient"],
    }


async def run(out, dbname, reuse=None, derived_only=False, opening_balances_only=False):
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
    from app.conversations.materials import current_sources
    from app.rag.calibration import corpus_digest, pipeline_digest

    manifest = load(out / "manifest.json")
    expected = manifest["candidate_files"]
    candidate = out / "candidate"
    assert sha(Path(__file__)) == expected["runner.py"]
    assert all(sha(candidate / name) == digest for name, digest in expected.items())
    assert sha(out / "questions.json") == manifest["questions_sha256"]
    assert sha(out / "currency-review.json") == manifest["currency_review_sha256"]
    assert sha(REFERENCE) == manifest["reference_sha256"]
    assert sha(DOCS / "fintrace-v1-v0b-signoff.md") == manifest["signoff_sha256"]
    assert (
        sha(DOCS / "fintrace-v1-v0b-non-independent-reference-v1.md")
        == manifest["reference_md_sha256"]
    )
    assert re.fullmatch(r"v0b_reviewed_[a-z0-9_]+", dbname)
    url = f"postgresql+asyncpg://postgres@127.0.0.1:15547/{dbname}"
    engine = create_async_engine(url, hide_parameters=True, connect_args={"timeout": 8})
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    receipts = out / "http"
    receipts.mkdir()
    cases = load(out / "questions.json")
    reports = {r["id"]: r for r in manifest["reports"]}
    if opening_balances_only:
        selected = {
            c["report"]
            for c in cases
            if c["metric"] in {"roe", "roa"} and not c["missing_currency_witnesses"]
        }
        reports = {key: report for key, report in reports.items() if key in selected}
        cases = [
            c
            for c in cases
            if c["report"] in selected
            and (c["group"] == "direct" or c["metric"] in {"roe", "roa"})
        ]

    def config():
        file = load_config_file(candidate / "config.yaml")
        for section, values in SETTINGS.items():
            if section != "profile":
                for key, value in values.items():
                    setattr(getattr(file, section), key, value)
        return ConfigManager(
            EnvSettings(
                _env_file=None, database_url=url, redis_enabled=False, env="test"
            ),
            file_config=file,
        )

    try:
        async with factory() as db:
            if reuse is None:
                assert (
                    await db.scalar(
                        text(
                            "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"
                        )
                    )
                    == 0
                )
            else:
                assert (
                    await db.scalar(text("SELECT version_num FROM alembic_version"))
                    == REVISION
                )
            version = await db.scalar(text("SELECT version()"))
        if reuse is None:
            migration = dict(
                os.environ,
                FINTRACE_MIGRATION_DATABASE_URL=url.replace("+asyncpg", "+psycopg"),
            )
            await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-m", "alembic", "upgrade", REVISION],
                cwd=candidate,
                env=migration,
                check=True,
            )
        effective = config().file
        save(
            out / "runtime.json",
            {
                "postgres": version,
                "database": dbname,
                "migration": REVISION,
                "pipeline_digest": pipeline_digest(),
                "effective_ingest": effective.ingest.model_dump(mode="json"),
                "effective_numeric_settings": SETTINGS,
                "opening_balances_only": opening_balances_only,
            },
        )
        if reuse is None:
            admissions_dir = out / "admissions"
            admissions_dir.mkdir()
            by_issuer = {}
            for report in reports.values():
                by_issuer.setdefault(report["issuer"], []).append(report)
            with ProcessPoolExecutor(max_workers=INGEST_WORKERS) as workers:
                loop = asyncio.get_running_loop()
                batches = await asyncio.gather(
                    *(
                        loop.run_in_executor(
                            workers,
                            ingest_issuer,
                            url,
                            issuer_reports,
                            effective.ingest.model_dump(mode="json"),
                            admissions_dir,
                        )
                        for issuer_reports in by_issuer.values()
                    )
                )
            admitted = {
                report_id: a for batch in batches for report_id, a in batch.items()
            }
        else:
            original_manifest = load(reuse / "manifest.json")
            assert original_manifest["questions_sha256"] == manifest["questions_sha256"]
            original_ingest = load(reuse / "ingestion.json")
            previous = original_ingest["reports"]
            eligible_reports = {
                case["report"]
                for case in cases
                if not case["missing_currency_witnesses"]
            }
            if missing := eligible_reports - previous.keys():
                raise ValueError(f"复用快照缺少可计分报告 {', '.join(sorted(missing))}")
            admitted = {
                key: previous.get(
                    key, {"error": "report_ineligible_for_currency_review"}
                )
                for key in reports
            }
        async with factory() as db:
            documents = [UUID(v["doc_id"]) for v in admitted.values() if "doc_id" in v]
            originals = {
                str(s.doc_id): s for s in await current_sources(db, set(documents))
            }
            facts = json.loads(
                json.dumps(
                    [dict(row) for row in (await db.execute(FACT_SQL)).mappings()],
                    default=str,
                )
            )
            digest = await corpus_digest(db)
        if reuse is not None:
            assert digest == original_ingest["corpus_sha256"] and facts == load(
                reuse / "facts.json"
            )
            save(
                out / "reused-ingest.json",
                {
                    "source": str(reuse),
                    "facts_sha256": sha(reuse / "facts.json"),
                    "corpus_sha256": digest,
                },
            )
        save(out / "facts.json", facts)
        for value in admitted.values():
            if "doc_id" in value:
                src = originals[value["doc_id"]]
                value.update(
                    source_version=src.source_version,
                    parser_version=src.parser_version,
                    locator_version=src.locator_version,
                )
        save(out / "ingestion.json", {"corpus_sha256": digest, "reports": admitted})
        g1 = score_g1(cases, reports, admitted, facts)
        save(out / "g1.json", g1)
        print("G1", distribution(g1, "result"), flush=True)
        natural = {r["id"] for r in g1 if r.get("natural_gap")}
        pair_fallback = not derived_only and len(natural) >= 12
        save(
            out / "fallback-roster.json",
            {
                "corpus_sha256": digest,
                "natural_missing_identities": sorted(natural),
                "minimum": 12,
                "pair_enabled": pair_fallback,
            },
        )
        by_fact_id = {f["fact_id"]: f for f in facts}
        metric_codes = frozenset(c["metric"] for c in cases)
        tokens = {
            report_id: hashlib.sha256(os.urandom(32)).hexdigest()
            for report_id in reports
        }
        entries = [
            AccessEntry(
                principal=f"v0b-review-{report_id}",
                doc_ids=[UUID(a["doc_id"])],
                token_sha256=hashlib.sha256(tokens[report_id].encode()).hexdigest(),
            )
            for report_id, a in admitted.items()
            if "doc_id" in a
        ]
        profile_reports = [
            AShareReport(
                doc_id=UUID(a["doc_id"]),
                sha256=r["sha256"],
                source_version=a["source_version"],
                parser_version=a["parser_version"],
                locator_version=a["locator_version"],
                entity_id=a["entity_id"],
                exchange_namespace=r["namespace"],
                ticker=r["issuer"],
                fiscal_year=r["year"],
                official_report_ref=r["authority"],
                nonfinancial_industry_ref="V0b local source roster",
            )
            for k, r in reports.items()
            if "doc_id" in (a := admitted[k])
        ]

        def client(adaptive):
            manager = config()
            if profile_reports:
                manager.file.answer_synthesis.a_share_profile = AShareProfile(
                    reports=tuple(profile_reports),
                    metric_codes=metric_codes,
                    **(SETTINGS["profile"] | {"adaptive_retrieval_enabled": adaptive}),
                )
            app = FastAPI()
            register_exception_handlers(app)
            app.include_router(upload_product.router, prefix="/api/v1")
            app.add_middleware(
                ProductAccessMiddleware,
                registry=AccessRegistry(entries=entries),
                prefix="/api/v1",
            )
            app.state.config = manager
            app.state.ingest = SimpleNamespace(factory=factory)
            app.state.resources = SimpleNamespace(
                engine=engine, embedding=None, rerank=None, llm=None
            )
            app.state.official_references = app.state.calibrations = None
            return httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://v0b-isolated",
            )

        g2, fallback, controls = [], [], []
        g1_by_id = {r["id"]: r for r in g1}
        async with client(True) as on, client(False) as off:
            for c in cases:
                if derived_only and c["group"] != "derived":
                    continue
                report_id = c["report"]
                report, source = reports[report_id], admitted[report_id]
                row = {k: c[k] for k in ("id", "metric", "group", "report")}
                if c["missing_currency_witnesses"]:
                    g2.append(
                        row
                        | {
                            "result": "qualification_insufficient",
                            "missing": c["missing_currency_witnesses"],
                        }
                    )
                    continue
                if "error" in source:
                    g2.append(
                        row | {"result": "technical_failure", "http_attempted": False}
                    )
                    continue
                for http in (on, off):
                    http.headers.update(
                        {
                            "Authorization": "Bearer " + tokens[report_id],
                            "X-FinTrace-Answer-View": "1",
                        }
                    )
                first = await request(on, c, source, receipts, "on")
                expected_type = "calc" if c["group"] == "derived" else "fact"
                verdict = score_answer(
                    c, first, source, report, by_fact_id, expected_type
                )
                g2.append(
                    row
                    | verdict
                    | {"status": first["status"], "elapsed_ms": first["elapsed_ms"]}
                )
                if pair_fallback and (
                    c["id"] in natural
                    or g1_by_id.get(c["id"], {}).get("result") == "pass"
                ):
                    baseline = await request(off, c, source, receipts, "off")
                    if c["id"] in natural:
                        fallback.append(
                            row
                            | {
                                "on": score_answer(
                                    c, first, source, report, by_fact_id, "table"
                                ),
                                "off": score_answer(
                                    c, baseline, source, report, by_fact_id, "table"
                                ),
                            }
                        )
                    else:
                        controls.append(
                            {
                                "id": c["id"],
                                "on": verdict["result"],
                                "off": score_answer(
                                    c, baseline, source, report, by_fact_id, "fact"
                                )["result"],
                            }
                        )
                if len(g2) % 28 == 0:
                    print("G2", len(g2), flush=True)
        save(out / "g2.json", g2)
        save(
            out / "fallback.json",
            {
                "natural_pairs": fallback,
                "direct_controls": controls,
                "unverified": not pair_fallback,
            },
        )
        async with factory() as db:
            model_calls = await db.scalar(
                text("SELECT count(*) FROM product_model_calls")
            )
            assert await corpus_digest(db) == digest
        summary = {
            "g1": distribution(g1, "result"),
            "g2": {
                group: distribution([r for r in g2 if r["group"] == group], "result")
                for group in ("direct", "derived")
            },
            "http_requests": len(list(receipts.glob("*.json"))),
            "model_calls": model_calls,
            "natural_gaps": len(natural),
            "paired_fallback": len(fallback),
            "fallback_on_pass": sum(r["on"]["result"] == "pass" for r in fallback),
            "fallback_off_pass": sum(r["off"]["result"] == "pass" for r in fallback),
            "direct_controls": len(controls),
            "direct_control_regressions": sum(
                r["off"] == "pass" and r["on"] != "pass" for r in controls
            ),
        }
        save(out / "summary.json", summary)
        print(json.dumps(summary), flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--run", metavar="ISOLATED_DATABASE")
    parser.add_argument("--reuse", type=Path, metavar="PREVIOUS_RUN")
    parser.add_argument("--derived-only", action="store_true")
    parser.add_argument("--opening-balances-only", action="store_true")
    args = parser.parse_args()
    output = args.out.resolve()
    if args.run:
        sys.path[:0] = [str(output / "candidate"), str(ROOT)]
        logging.getLogger().setLevel(logging.ERROR)
        asyncio.run(
            run(
                output,
                args.run,
                args.reuse.resolve() if args.reuse else None,
                args.derived_only,
                args.opening_balances_only,
            )
        )
    else:
        freeze(output)
