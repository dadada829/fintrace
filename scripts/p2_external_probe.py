"""真实 SEC companyfacts × 原报告抽取；不把 no_data 算成通过。"""

from __future__ import annotations

import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.authority import candidate_rank
from app.facts.extractor import extract_facts
from app.facts.validation import (
    export_validation_report,
    validate_candidate,
)
from app.facts.xbrl import (
    CONCEPT_MAP,
    fetch_companyfacts,
    parse_companyfacts,
)
from app.ingest.parser import parse_html_filing
from scripts.p1_fetch_samples import UA


async def main() -> int:
    samples = [("aapl-10k", "320193"), ("msft-10k", "789019"), ("jpm-10k", "19617")]
    failed = False
    async with httpx.AsyncClient(timeout=45) as client:
        for name, cik in samples:
            cache = ROOT / f"backend/var/samples/xbrl/{cik}.json"
            try:
                if cache.exists():
                    payload = json.loads(cache.read_text(encoding="utf-8"))
                else:
                    payload = await fetch_companyfacts(cik, user_agent=UA, client=client)
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    cache.write_text(json.dumps(payload, default=str), encoding="utf-8")
            except Exception as exc:  # noqa: BLE001 -- 官方数据批量探针隔离网络、缓存与解析错误
                status = (
                    exc.response.status_code
                    if isinstance(exc, httpx.HTTPStatusError)
                    else "无 HTTP 状态"
                )
                print(f"{name}: 官方数据获取失败 {type(exc).__name__} / {status}（未验证）")
                failed = True
                continue
            observations = parse_companyfacts(payload)
            path = ROOT / f"backend/var/samples/html/{name}.htm"
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            candidates, _ = extract_facts(result.tables, result.blocks)
            chosen = {}
            for candidate in sorted(candidates, key=candidate_rank, reverse=True):
                key = (
                    candidate.metric_code,
                    candidate.period_end,
                    candidate.scope,
                    candidate.currency,
                    candidate.period_type,
                    candidate.period_start,
                )
                chosen.setdefault(key, candidate)
            comparisons = [
                validate_candidate(c, observations, entity_key=cik) for c in chosen.values()
            ]
            counts = Counter(result.agreement.value for result in comparisons)
            print(name, dict(counts))
            print("缺口原因:", dict(Counter(r.reason for r in comparisons if r.reason)))
            for candidate, comparison in zip(chosen.values(), comparisons, strict=True):
                if comparison.agreement.value == "mismatch":
                    print(
                        f"  差异 {comparison.metric_code}: 原文={comparison.extracted_value} "
                        f"官方={comparison.reference_value}"
                    )
                    print(
                        "  来源",
                        candidate.source_table_ordinal,
                        candidate.source_cell,
                        candidate.label,
                        candidate.period_end,
                        candidate.source_authority,
                    )
                if name == "msft-10k" and candidate.metric_code in {
                    "total_assets",
                    "net_income",
                    "total_revenue",
                }:
                    print(
                        "  MSFT口径",
                        candidate.metric_code,
                        candidate.period_end,
                        candidate.period_start,
                        candidate.currency,
                        candidate.period_precision,
                        candidate.source_table_ordinal,
                    )
            export_validation_report(ROOT / f"backend/var/p2-{name}-validation.json", comparisons)
            # 原始官方记录子集用于离线回归；不从候选生成真值。
            subset = {
                "cik": payload["cik"],
                "entityName": payload.get("entityName"),
                "facts": {"us-gaap": {}},
            }
            for concept, definition in payload.get("facts", {}).get("us-gaap", {}).items():
                if concept not in {
                    concept for concepts in CONCEPT_MAP.values() for concept in concepts
                }:
                    continue
                units = {
                    unit: [
                        record
                        for record in records
                        if record.get("end", "").startswith(("2024", "2025"))
                    ]
                    for unit, records in definition.get("units", {}).items()
                }
                if any(units.values()):
                    subset["facts"]["us-gaap"][concept] = {"units": units}
            fixture = ROOT / f"backend/tests/fixtures/p2/{cik}-companyfacts.json"
            fixture.write_text(
                json.dumps(subset, default=str, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
