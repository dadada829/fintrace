"""固定两家已曝光开发公司，获取独立SEC表示；不触碰事实或Gold。"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-second-source-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from scripts.p1_fetch_samples import UA


def save(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") != data:
        raise ValueError("冻结证据不同，禁止覆盖: " + path.name)
    path.write_text(data, encoding="utf-8", newline="\n")


async def main():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location(
        "source_guards", ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py"
    )
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    cases = guard.sources()
    assert {(c["ticker"], c["cik"]) for c in cases} == {("CVX", "93410"), ("RBRK", "1943896")}
    sources = []
    async with httpx.AsyncClient(
        timeout=45, follow_redirects=False, headers={"User-Agent": UA, "Accept": "application/json"}
    ) as client:
        for case in cases:
            cik = case["cik"]
            target = PRIVATE / f"companyfacts-{cik}.json"
            receipt = PRIVATE / f"companyfacts-{cik}-receipt.json"
            if receipt.exists():
                item = json.loads(receipt.read_bytes())
                if item["status"] == "downloaded":
                    assert hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]
                sources.append(item)
                continue
            url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"
            item = {
                "ticker": case["ticker"],
                "cik": cik,
                "url": url,
                "retrieved_at_utc": datetime.now(UTC).isoformat(),
                "request_count": 1,
                "max_retries": 0,
                "status": "not_verified",
            }
            try:
                async with client.stream("GET", url) as response:
                    item.update(
                        http_status=response.status_code,
                        etag=response.headers.get("etag"),
                        last_modified=response.headers.get("last-modified"),
                        content_type=response.headers.get("content-type"),
                    )
                    response.raise_for_status()
                    parts = []
                    size = 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > 20 * 1024 * 1024:
                            raise ValueError("SEC response exceeds registered 20MiB bound")
                        parts.append(chunk)
                    body = b"".join(parts)
                payload = json.loads(body)
                if str(int(payload["cik"])) != cik or not isinstance(payload.get("facts"), dict):
                    raise ValueError("SEC companyfacts identity or shape mismatch")
                if target.exists():
                    raise ValueError("unregistered response file already exists")
                target.write_bytes(body)
                item.update(
                    status="downloaded",
                    sha256=hashlib.sha256(body).hexdigest(),
                    bytes=len(body),
                    private_path=target.relative_to(ROOT).as_posix(),
                    entity_name=payload.get("entityName"),
                    body_representation="decoded_HTTP_entity_bytes",
                )
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                item.update(
                    status="unavailable",
                    error_type=type(exc).__name__,
                    reason="official_source_fetch_or_validation_failed",
                )
            save(receipt, item)
            sources.append(item)
            await asyncio.sleep(0.4)
    result = {
        "sources": sources,
        "declared_source_ciks": ["93410", "1943896"],
        "requests_this_registered_batch": sum(x["request_count"] for x in sources),
        "new_original_filings": 0,
        "model_calls": 0,
        "paid_calls": 0,
        "fact_writes": 0,
        "gold_delta": 0,
        "production_enabled": False,
    }
    save(BASE / "download-receipts.json", result)
    print(
        json.dumps(
            {
                "sources": [
                    {
                        "ticker": x["ticker"],
                        "status": x["status"],
                        "http_status": x.get("http_status"),
                        "bytes": x.get("bytes"),
                    }
                    for x in sources
                ],
                "model_calls": 0,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
