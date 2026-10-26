"""登记独立实例的实际应用/HTTP/原件验收；只连接本批DB，不重解释保护来源。"""

from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import platform
import re
import socket
import subprocess
import sys
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from time import monotonic
from uuid import UUID

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/upload-facts-20261026"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
import psycopg
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.facts.production import producer_digest
from app.main import create_app
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from scripts.p3_public_corpus import inventory


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("冻结结果已存在且不同：" + path.name)
    if not path.exists():
        path.write_bytes(raw)


def sources():
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    dataset = load(
        ROOT
        / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
    )
    cvx = load(
        ROOT / "docs/review/2026-10-26-upload-facts-issuer-evidence/source-check.json"
    )
    cases = [
        {
            "ticker": "CVX",
            "cik": "93410",
            "path": cvx["source_path"],
            "sha256": cvx["source_sha256"],
            "filename": "cvx-original.htm",
        },
        {
            "ticker": "RBRK",
            "cik": "1943896",
            "path": "backend/var/p5-r10-source-completion-20261024/rbrk-annual.pdf",
            "sha256": "cbe9c44544d65c84119d1dca27041c00672f45f84333a8addd4df3cdf2935bc3",
            "filename": "rbrk-annual.pdf",
        },
    ]
    for case in cases:
        if case["cik"] in protected or not any(
            d["file_sha256"] == case["sha256"]
            and d["split"] == "dev"
            and d["content_exposed"]
            for d in dataset["documents"]
        ):
            raise ValueError("不是已曝光固定开发来源")
        if sha((ROOT / case["path"]).read_bytes()) != case["sha256"]:
            raise ValueError("原件变化")
    return cases


@contextmanager
def database_only(resources):
    original = socket.socket.connect
    counts = {"database_connections": 0, "blocked_connections": 0}
    url = make_url(resources["app_url"])

    def checked(sock, address):
        if sock.family in {socket.AF_INET, socket.AF_INET6}:
            if address[0] != url.host or address[1] != url.port:
                counts["blocked_connections"] += 1
                raise RuntimeError("acceptance_non_database_network_blocked")
            counts["database_connections"] += 1
        return original(sock, address)

    socket.socket.connect = checked
    try:
        yield counts
    finally:
        socket.socket.connect = original


async def wait_ingest(client, job_id):
    async with asyncio.timeout(900):
        while True:
            response = await client.get(f"/api/v1/ingest-jobs/{job_id}")
            response.raise_for_status()
            state = response.json()["data"]
            if state["status"] in {"succeeded", "failed", "canceled"}:
                return state
            await asyncio.sleep(0.2)


async def wait_facts(client, doc_id):
    async with asyncio.timeout(900):
        while True:
            response = await client.get(f"/api/v1/documents/{doc_id}/fact-production")
            response.raise_for_status()
            state = response.json()["data"]
            if state["status"] not in {"pending", "running"}:
                return state
            await asyncio.sleep(0.2)


async def application(resources, cases):
    metadata = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    metadata_receipt = load(
        ROOT
        / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
    )
    env = EnvSettings(
        _env_file=None,
        env="test",
        database_url=resources["app_url"],
        redis_enabled=False,
        config_file="__acceptance_config__",
        log_level="WARNING",
    )
    config = ConfigFile(
        ingest=IngestSection(
            auto_facts_enabled=True,
            ocr_enabled=False,
            issuer_catalog_file=str(metadata),
            issuer_catalog_sha256=metadata_receipt["sha256"],
        ),
        storage=StorageSection(data_dir=str(PRIVATE / "app-data"), min_free_mb=0),
    )
    app = create_app(
        env,
        config=ConfigManager(env, file_config=config),
        configure_logging=False,
        load_db_overrides=False,
    )
    checkpoint_path = PRIVATE / "app-checkpoints.json"
    checkpoints = load(checkpoint_path) if checkpoint_path.exists() else {}
    receipts = []
    async with app.router.lifespan_context(app):  # noqa: SIM117
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://acceptance",
            timeout=None,
        ) as client:
            for case in cases:
                started = monotonic()
                if case["ticker"] not in checkpoints:
                    response = await client.post(
                        "/api/v1/documents",
                        files={
                            "file": (
                                case["filename"],
                                (ROOT / case["path"]).read_bytes(),
                            )
                        },
                    )
                    response.raise_for_status()
                    if response.status_code != 202:
                        raise ValueError("上传未返回202")
                    checkpoints[case["ticker"]] = response.json()["data"]["job_id"]
                    checkpoint_path.write_text(
                        json.dumps(checkpoints, indent=2) + "\n", encoding="utf-8"
                    )
                job_id = checkpoints[case["ticker"]]
                app.state.ingest.start(UUID(job_id))
                ingestion = await wait_ingest(client, job_id)
                save(
                    PRIVATE / (case["ticker"].lower() + "-app-ingestion.json"),
                    ingestion,
                )
                if ingestion["status"] != "succeeded":
                    raise ValueError("实际原件摄取失败：" + case["ticker"])
                facts = await wait_facts(client, ingestion["doc_id"])
                save(PRIVATE / (case["ticker"].lower() + "-app-facts.json"), facts)
                if (
                    facts["status"] != "succeeded"
                    or facts["entity_value"] != case["cik"]
                    or facts["result"]["commit"]["written"] <= 0
                ):
                    raise ValueError("实际原件未自动生产事实：" + case["ticker"])
                receipts.append(
                    {
                        **case,
                        "ingestion": ingestion,
                        "facts": facts,
                        "elapsed_s": str(round(monotonic() - started, 3)),
                    }
                )
    return receipts


def reader(resources, receipts):
    url = make_url(resources["reader_url"])
    if (
        url.database != resources["database"]
        or url.username != resources["reader_role"]
    ):
        raise ValueError("reader绑定变化")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as connection:
        identity = connection.execute(
            "SELECT current_user AS role,current_database() AS database,has_table_privilege(current_user,'facts','INSERT') AS can_insert,has_table_privilege(current_user,'facts','SELECT') AS can_select"
        ).fetchone()
        if identity["can_insert"] or not identity["can_select"]:
            raise ValueError("reader不是只读")
        results = []
        for receipt in receipts:
            rows = connection.execute(
                """SELECT f.fact_id,f.entity_id,e.cik,f.metric_code,f.period_start,f.period_end,f.scope,f.unit,f.scale,f.currency,f.value_num::text AS value,f.source_authority,f.xbrl_agreement,tc.raw_text,tc.value_num::text AS source_value,t.ordinal,f.source_row,f.source_col FROM facts f JOIN entities e USING(entity_id) JOIN table_cells tc ON f.source_cell_id=tc.cell_id JOIN tables t USING(table_id) WHERE t.doc_id=%s ORDER BY f.metric_code,f.period_end,f.scope""",
                (receipt["ingestion"]["doc_id"],),
            ).fetchall()
            if not rows or any(
                row["cik"] != receipt["cik"]
                or row["source_value"] is None
                or Decimal(row["value"]) != Decimal(row["source_value"])
                for row in rows
            ):
                raise ValueError("reader原件/主体/源格金额不符")
            results.append(
                {
                    "ticker": receipt["ticker"],
                    "doc_id": receipt["ingestion"]["doc_id"],
                    "facts": rows,
                }
            )
    previous = load(
        ROOT
        / "docs/review/2026-10-25-p5-r10-admission-evidence/artifacts/snapshot.json"
    )["snapshot"]["facts"]
    rubrik = next(result["facts"] for result in results if result["ticker"] == "RBRK")
    matched = 0
    for old in previous:
        candidates = [
            f
            for f in rubrik
            if f["metric_code"] == old["metric_code"]
            and str(f["period_end"]) == old["period"]["end"]
            and f["scope"] == old["scope"]
        ]
        if (
            len(candidates) != 1
            or Decimal(candidates[0]["value"]) != Decimal(old["value"])
            or candidates[0]["scale"] != old["scale"]
            or candidates[0]["currency"] != old["currency"]
        ):
            raise ValueError("Rubrik既有三指标快照金额不一致")
        matched += 1
    return {
        "identity": identity,
        "documents": results,
        "prior_rubrik_snapshot_values_matched": matched,
    }


if __name__ == "__main__":
    resources = load(PRIVATE / "resources.json")
    if not re.fullmatch(r"fintrace_upload_facts_[0-9a-f]{12}", resources["database"]):
        raise ValueError("不是本批隔离资源")
    cases = sources()
    actor = next(
        csv.reader(
            subprocess.check_output(
                ["whoami", "/user", "/fo", "csv", "/nh"], text=True
            ).splitlines()
        )
    )
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        with database_only(resources) as network:
            receipts = loop.run_until_complete(application(resources, cases))
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
    readback = reader(resources, receipts)
    save(BASE / "application-results.json", receipts)
    save(BASE / "reader-results.json", readback)
    save(
        BASE / "summary.json",
        {
            "status": "real_html_pdf_auto_facts_and_independent_readback_passed",
            "python": platform.python_version(),
            "windows_actor": actor,
            "database": resources["database"],
            "application_role": resources["app_role"],
            "reader_role": resources["reader_role"],
            "documents": len(receipts),
            "auto_identified_documents": sum(
                r["facts"]["confirmation"] is None for r in receipts
            ),
            "facts_written": sum(
                r["facts"]["result"]["commit"]["written"] for r in receipts
            ),
            "facts_read_back": sum(len(r["facts"]) for r in readback["documents"]),
            "prior_rubrik_snapshot_values_matched": readback[
                "prior_rubrik_snapshot_values_matched"
            ],
            "producer_app_sha256": producer_digest(),
            "network": network,
            "new_downloads": 0,
            "model_calls": 0,
            "new_gold": 0,
            "production_enabled": False,
        },
    )
    print("完整HTML/PDF自动生产及只读回查通过；结果已冻结")
