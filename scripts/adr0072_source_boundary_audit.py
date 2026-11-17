"""Read the real source journal for identical PDF bytes under distinct official URLs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.acquisition.source_store import SourceStore
from scripts.adr0072_gate_closure import OUT, save


def main() -> None:
    source = SourceStore(
        ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json",
        "5bc47328825013bb0c1e0b25bdf6f50e0a43abdb1cef6bd9f6ad61e8f17e2095",
    )
    groups = defaultdict(set)
    with sqlite3.connect(source.database.as_uri() + "?mode=ro", uri=True) as conn:
        conn.execute("BEGIN")
        rows = conn.execute(
            "SELECT url,body_sha,receipt FROM requests WHERE state='completed' "
            "AND status_code=200 AND lower(url) LIKE '%.pdf'"
        ).fetchall()
    for url, digest, encoded in rows:
        receipt = json.loads(encoded)
        raw = (source.root / "files" / digest).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest or len(raw) != receipt["byte_count"]:
            raise ValueError("Source journal body no longer matches its receipt")
        groups[digest].add(url)
    repeated = [
        {"sha256": digest, "urls": sorted(urls)} for digest, urls in groups.items() if len(urls) > 1
    ]
    result = {
        "scope": "Completed retained real official PDF receipts in the development source journal",
        "completed_pdf_receipts": len(rows),
        "distinct_bytes": len(groups),
        "identical_bytes_distinct_official_urls": repeated,
        "real_boundary_obtained": bool(repeated),
        "limitations": "Does not prove absence outside the scanned retained receipts",
        "external_requests": 0,
    }
    save(OUT / "same-byte-boundary-audit-v1.json", result)
    print(
        json.dumps(
            {
                "receipts": len(rows),
                "distinct_bytes": len(groups),
                "same_byte_distinct_urls": len(repeated),
            }
        )
    )


if __name__ == "__main__":
    main()
