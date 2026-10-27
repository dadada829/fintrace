"""新独立实例的真实上传、索引、事实、授权问答验收；总预算五元、无自动重试。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import httpx
import uvicorn
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.db.models import Base
from app.facts.production import producer_digest
from app.main import create_app

PRIVATE = ROOT / "backend/var/upload-processing-20261027/final"
EVIDENCE = ROOT / "docs/review/2026-10-27-upload-processing-evidence"


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, default=str)
        stream.write("\n")


def registered():
    r = load(PRIVATE / "resources.json")
    if (
        r["database"] != load(PRIVATE / "plan.json")["database"]
        or make_url(r["app_url"]).database != r["database"]
    ):
        raise ValueError("不是本批新登记目标")
    return r


def cases():
    original = load(ROOT / "docs/review/2026-10-26-upload-facts-issuer-evidence/source-check.json")
    pdfs = load(ROOT / "docs/review/2026-10-26-upload-facts-issuer-evidence/pdf-source-check.json")
    result = [{"ticker": "CVX", "kind": "SEC HTML", **original}]
    result += [
        {"kind": "PDF" if c["ticker"] == "RBRK" else "合订本 PDF", **c}
        for c in pdfs
        if c["ticker"] in {"RBRK", "OKTA"}
    ]
    for case in result:
        raw = (ROOT / case["source_path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != case["source_sha256"]:
            raise ValueError("已登记原件摘要发生变化")
    return result


def prepare():
    registered()
    if not (PRIVATE / "tokens.json").exists():
        tokens = {"owner": secrets.token_urlsafe(40), "other": secrets.token_urlsafe(40)}
        save(PRIVATE / "tokens.json", tokens)
        save(
            PRIVATE / "access.json",
            {
                "version": "upload-access-v1",
                "entries": [
                    {
                        "principal": name,
                        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                        "upload": name == "owner",
                        "doc_ids": [],
                    }
                    for name, token in tokens.items()
                ],
            },
        )
    manifest = (
        ROOT
        / "docs/review/2026-10-27-upload-facts-official-binding-evidence"
        / "official-reference-manifest.json"
    )
    c = IngestSection(
        auto_embed_enabled=True,
        auto_facts_enabled=True,
        ocr_enabled=False,
        product_access_file=str(PRIVATE / "access.json"),
        product_access_sha256=hashlib.sha256((PRIVATE / "access.json").read_bytes()).hexdigest(),
        product_models_enabled=True,
        indexing_request_cap="0",
        indexing_price_per_million="0",
        indexing_document_budget="5",
        indexing_total_budget="5",
        indexing_max_attempts=1,
        indexing_billing_reference="https://www.siliconflow.cn/pricing#BAAI/bge-m3; 2026-10-27",
        product_rerank_price_per_million="0.28",
        product_llm_input_price_per_million="1.5",
        product_llm_output_price_per_million="6",
        product_billing_reference="siliconflow.cn/pricing + 用户提供TokenFlux换算；按高峰保守计量",
        issuer_catalog_file=str(
            ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
        ),
        issuer_catalog_sha256="6f9cc4500a98fb4c048328d7df392ed48c092613ec0c3e93cd6c7a3502886074",
        official_reference_manifest_file=str(manifest),
        official_reference_manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
    )
    save(PRIVATE / "ingest-config.json", c.model_dump(mode="json"))
    save(
        EVIDENCE / "acceptance-plan.json",
        {
            "version": "upload-processing-acceptance-v1",
            "database": registered()["database"],
            "source_cases": cases(),
            "budget_cny": "5",
            "max_questions": 6,
            "automatic_retries": 0,
            "models": {
                "embedding": "BAAI/bge-m3",
                "rerank": "Qwen/Qwen3-Reranker-8B",
                "llm": "deepseek-flash",
            },
            "price_cny_per_million": {
                "embedding": "0",
                "rerank": ".28",
                "llm_peak_input": "1.5",
                "llm_peak_output": "6",
                "llm_offpeak_input": ".75",
                "llm_offpeak_output": "3",
                "llm_offpeak_cache_read": ".015",
            },
            "pricing_sources": [
                "https://www.siliconflow.cn/pricing",
                "https://docs.tokenflux.dev/docs/tokenflux/billing.html",
                "用户本次提供的截图与人民币换算",
            ],
            "product_sha256": producer_digest(),
        },
    )
    print("本批真实验收配置已登记；凭据未输出")


def build_app():
    r = registered()
    env = EnvSettings().model_copy(
        update={
            "database_url": r["app_url"],
            "redis_enabled": False,
            "log_level": "WARNING",
            "env": "test",
        }
    )
    c = ConfigFile(
        ingest=IngestSection.model_validate(load(PRIVATE / "ingest-config.json")),
        storage=StorageSection(data_dir=str(PRIVATE / "app-data"), min_free_mb=0),
        http={"request_timeout_s": 180},
        embedding={"max_retries": 0},
        rerank={"max_retries": 0},
    )
    return create_app(
        env,
        config=ConfigManager(env, file_config=c),
        configure_logging=True,
        load_db_overrides=False,
    )


async def wait_ingest(client, job_id):
    async with asyncio.timeout(600):
        while True:
            r = await client.get("/api/v1/ingest-jobs/" + job_id)
            r.raise_for_status()
            state = r.json()["data"]
            if state["status"] not in {"pending", "running"}:
                return state
            await asyncio.sleep(0.5)


async def wait_processing(client, doc_id):
    async with asyncio.timeout(900):
        while True:
            r = await client.get("/api/v1/documents/" + doc_id + "/processing")
            r.raise_for_status()
            state = r.json()["data"]
            if all(state[k]["status"] not in {"pending", "running"} for k in ("indexing", "facts")):
                return state
            await asyncio.sleep(0.5)


async def application(base_url):
    plan = load(EVIDENCE / "acceptance-plan.json")
    if not producer_digest() == plan["product_sha256"]:
        raise ValueError("候选发生变化，停止实际调用")
    tokens = load(PRIVATE / "tokens.json")
    headers = {"Authorization": "Bearer " + tokens["owner"]}
    outputs = []
    async with httpx.AsyncClient(base_url=base_url, headers=headers, timeout=240) as client:
        for case in cases():
            raw = (ROOT / case["source_path"]).read_bytes()
            response = await client.post(
                "/api/v1/documents", files={"file": (Path(case["source_path"]).name, raw)}
            )
            response.raise_for_status()
            submitted = response.json()["data"]
            if submitted["embed_requested"] is not True:
                raise ValueError("acceptance_check_failed")
            ingest = await wait_ingest(client, submitted["job_id"])
            if not ingest["status"] == "succeeded":
                raise ValueError(ingest)
            state = await wait_processing(client, ingest["doc_id"])
            save(EVIDENCE / (case["ticker"].lower() + "-processing.json"), state)
            if not state["indexing"]["status"] == "succeeded":
                raise ValueError(state["indexing"])
            if not state["facts"]["status"] == "succeeded":
                raise ValueError(state["facts"])
            if not state["facts"]["result"]["commit"]["written"] > 0:
                raise ValueError("acceptance_check_failed")
            outputs.append(
                {
                    "ticker": case["ticker"],
                    "doc_id": state["doc_id"],
                    "chunks": state["indexing"]["total"],
                    "facts": state["facts"]["result"]["commit"]["written"],
                    "validation": state["facts"]["result"]["active_fact_validation_counts"],
                }
            )
            print(case["ticker"] + " 上传、索引、事实生产完成", flush=True)
        for ticker, query, extra in [
            (
                "CVX",
                "2025 total revenue",
                {
                    "metric_code": "total_revenue",
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "period_type": "duration",
                    "scope": "consolidated",
                    "currency": "USD",
                },
            ),
            (
                "RBRK",
                "2026 total revenue",
                {
                    "metric_code": "total_revenue",
                    "period_start": "2025-02-01",
                    "period_end": "2026-01-31",
                    "period_type": "duration",
                    "scope": "consolidated",
                    "currency": "USD",
                },
            ),
            ("RBRK", "What does Rubrik do to protect enterprise data?", {}),
            ("OKTA", "What does Okta do for workforce identity?", {}),
        ]:
            target = next(d for d in outputs if d["ticker"] == ticker)
            response = await client.post(
                "/api/v1/answers",
                json={"query": query, "allowed_doc_ids": [target["doc_id"]], **extra},
            )
            response.raise_for_status()
            body = response.json()["data"]
            save(
                EVIDENCE / (ticker.lower() + ("-numeric" if extra else "-text") + "-answer.json"),
                body,
            )
            if not (
                body["citations"]
                and all(c["doc_id"] == target["doc_id"] for c in body["citations"])
            ):
                raise ValueError("acceptance_check_failed")
            if extra and not (
                body["sufficiency"] == "sufficient" and body["evidence"]["answer_slots"]
            ):
                raise ValueError("数字证据不足")
            print(ticker + " " + ("数字" if extra else "文字") + "问答完成", flush=True)
        first = outputs[0]
        for endpoint in ("/answers", "/retrieve"):
            denied = await client.post(
                "/api/v1" + endpoint,
                headers={"Authorization": "Bearer " + tokens["other"]},
                json={"query": "revenue", "allowed_doc_ids": [first["doc_id"]]},
            )
            if not denied.status_code == 403:
                raise ValueError("acceptance_check_failed")
        budget = (await client.get("/api/v1/product-budget")).json()["data"]
        save(
            EVIDENCE / "application-summary.json",
            {
                "documents": outputs,
                "budget": budget,
                "question_requests": 4,
                "permission_negative_checks": 2,
                "product_sha256": producer_digest(),
            },
        )
    if not producer_digest() == plan["product_sha256"]:
        raise ValueError("acceptance_check_failed")


def readback():
    r = registered()
    engine = create_engine(
        make_url(r["reader_url"]).set(drivername="postgresql+psycopg"), hide_parameters=True
    )
    with engine.connect() as conn:
        identity = conn.execute(
            text("SELECT current_database(),current_user,current_setting('transaction_read_only')")
        ).one()
        if not (
            identity[0] == r["database"]
            and identity[1] == r["reader_role"]
            and (identity[2] == "on")
        ):
            raise ValueError("acceptance_check_failed")
        counts = {
            name: conn.execute(
                select(func.count()).select_from(Base.metadata.tables[name])
            ).scalar_one()
            for name in [
                "documents",
                "chunks",
                "chunk_embeddings",
                "fact_production_jobs",
                "facts",
                "index_jobs",
                "index_batches",
                "product_model_calls",
                "product_questions",
            ]
        }
        calls = [
            dict(row._mapping)
            for row in conn.execute(
                text(
                    "SELECT role,model,reserved,actual,usage,state FROM product_model_"
                    "calls ORDER BY created_at"
                )
            )
        ]
        indices = [
            dict(row._mapping)
            for row in conn.execute(
                text(
                    "SELECT status,count(*) AS jobs,sum(total) AS total,sum(processed)"
                    " AS processed FROM index_jobs GROUP BY status"
                )
            )
        ]
    engine.dispose()
    save(
        EVIDENCE / "reader-results.json",
        {
            "identity": {"database": identity[0], "reader": identity[1], "read_only": identity[2]},
            "counts": counts,
            "index_jobs": indices,
            "model_calls": calls,
        },
    )
    print(json.dumps({"counts": counts, "model_calls": len(calls)}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "serve", "run", "readback"])
    parser.add_argument("--base-url", default="http://127.0.0.1:8769")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
    elif args.action == "serve":
        uvicorn.run(build_app(), host="127.0.0.1", port=8769, log_level="warning")
    elif args.action == "run":
        asyncio.run(application(args.base_url))
    else:
        readback()


if __name__ == "__main__":
    main()
