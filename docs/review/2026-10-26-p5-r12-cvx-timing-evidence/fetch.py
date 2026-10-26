"""只补已曝光 Chevron 指定申报的官方元数据和字节对照，不打开新发行人正文。"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r12-cvx-timing-20261026"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("已有证据不一致，禁止覆盖")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


URLS = {
    "filing-index.html": "https://www.sec.gov/Archives/edgar/data/93410/000009341026000078/0000093410-26-000078-index.html",
    "submissions.json": "https://data.sec.gov/submissions/CIK0000093410.json",
    "current-original.htm": "https://www.sec.gov/Archives/edgar/data/93410/000009341026000078/cvx-20251231.htm",
}


def fetch(item):
    name, url = item
    if url not in {*URLS.values(), "https://www.sec.gov/files/company_tickers.json"}:
        raise ValueError("只允许固定官方 HTTPS 元数据及已曝光原件")
    target = PRIVATE / name
    if target.exists():
        return {
            "name": name,
            "url": url,
            "cached": True,
            "sha256": sha(target.read_bytes()),
            "bytes": target.stat().st_size,
        }
    request = urllib.request.Request(  # noqa: S310 -- 上方固定官方 HTTPS 白名单
        url,
        headers={
            "User-Agent": "FinTrace research research@example.com",
            "Accept-Encoding": "identity",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 -- 同一白名单
            raw = response.read(16_000_001)
            if response.status != 200 or len(raw) > 16_000_000:
                raise ValueError("响应或大小越界")
            record = {
                "name": name,
                "url": url,
                "status": response.status,
                "sha256": sha(raw),
                "bytes": len(raw),
                "retrieved_at_utc": datetime.now(UTC).isoformat(),
                "content_type": response.headers.get("Content-Type"),
            }
            write_new(target, raw)
            return record
    except urllib.error.HTTPError as exc:
        return {"name": name, "url": url, "error": "HTTPError", "status": exc.code}
    except (OSError, ValueError) as exc:
        return {"name": name, "url": url, "error": type(exc).__name__}


def main():
    from scripts.p3_public_corpus import inventory

    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    exposure = json.loads(
        (
            ROOT
            / "docs/review/2026-10-25-p5-r10-comparability-evidence/dataset-with-comparability.json"
        ).read_bytes()
    )
    prior = next(
        c
        for c in json.loads(
            (
                ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence/candidates.json"
            ).read_bytes()
        )
        if c["display_id"] == "C4"
    )
    if "93410" in protected or not any(
        d["file_sha256"] == prior["source"]["sha256"] and d["content_exposed"]
        for d in exposure["documents"]
    ):
        raise ValueError("主体保护或原曝光资格不符，不读正文")
    write_new(
        BASE / "source-plan.json",
        encoded(
            {
                "entity_key": "93410",
                "accession": "0000093410-26-000078",
                "primary_document": "cvx-20251231.htm",
                "existing_source_sha256": prior["source"]["sha256"],
                "existing_source_bytes": prior["source"]["bytes"],
                "urls": URLS,
                "protected_overlap": 0,
                "new_issuer_bodies_to_open": 0,
            }
        ),
    )
    PRIVATE.mkdir(parents=True, exist_ok=True)
    if (BASE / "download-receipt.json").exists():
        result = json.loads((BASE / "download-receipt.json").read_bytes())
        if any(
            "sha256" not in r or sha((PRIVATE / r["name"]).read_bytes()) != r["sha256"]
            for r in result
        ):
            raise ValueError("已有下载证据失败或变化，不自动重试")
        sys.stdout.write(encoded(result).decode())
        return
    with ThreadPoolExecutor(max_workers=3) as pool:
        result = list(pool.map(fetch, URLS.items()))
    write_new(BASE / "download-receipt.json", encoded(result))
    sys.stdout.write(encoded(result).decode())


if __name__ == "__main__":
    main()
