"""Bounded discovery of real revision boundaries through the registered source journal."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.acquisition.contracts import annual_title
from app.acquisition.http import SourceHTTP, source_client
from app.acquisition.source_store import SourceStore
from scripts.adr0072_gate_closure import OUT, save


async def main() -> None:
    source = SourceStore(
        ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json",
        "5bc47328825013bb0c1e0b25bdf6f50e0a43abdb1cef6bd9f6ad61e8f17e2095",
    )
    task = str(uuid4())
    save(
        OUT / "revision-discovery-intent-v1.json",
        {
            "task_id": task,
            "registered_at": datetime.now(UTC).isoformat(),
            "purpose": "Find real annual-report revision boundaries; not independent samples",
            "queries": 3,
            "max_pages_per_query": 1,
            "production_enabled": False,
        },
    )
    source.register_task(task, {"purpose": "ADR0072 real revision boundary discovery"})
    found = []
    async with source_client() as client:
        requester = SourceHTTP(source, client)
        for market in ("sse", "szse", "bj"):
            raw, ref = await requester.post(
                task,
                source.manifest.policy.query_url,
                {
                    "pageNum": "1",
                    "pageSize": "30",
                    "column": market,
                    "tabName": "fulltext",
                    "plate": "",
                    "stock": "",
                    "searchkey": "2024年年度报告 修订",
                    "secid": "",
                    "category": "category_ndbg_szsh",
                    "trade": "",
                    "seDate": "2025-01-01~2026-11-17",
                    "sortName": "",
                    "sortType": "",
                    "isHLtitle": "false",
                },
            )
            rows = raw.get("announcements") or []
            found.append(
                {
                    "market": market,
                    "evidence_ref": ref,
                    "total": raw.get("totalAnnouncement"),
                    "has_more": raw.get("hasMore"),
                    "coverage_complete": raw.get("hasMore") is False,
                    "full_reports": [
                        row
                        for row in rows
                        if annual_title(row["announcementTitle"])[1] == "annual_full"
                    ],
                }
            )
    save(
        OUT / "revision-discovery-result-v1.json",
        {"task_id": task, "queries": found, "usage": source.usage(task)},
    )
    print(json.dumps({"full_reports": [len(q["full_reports"]) for q in found]}))


if __name__ == "__main__":
    asyncio.run(main())
