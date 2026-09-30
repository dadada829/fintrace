"""Compare selected A-share annual candidates against CNINFO's public financial snapshot."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.facts.cninfo_snapshot import (
    CNINFO_FIELDS,
    fetch_cninfo_snapshot_observations,
)
from app.facts.validation import validate_candidate
from scripts.p2_a_share_validation_probe import _selected_candidates
from scripts.p2_fetch_a_share import SEARCH_YEAR

DEFAULT_PRIORITY = ROOT / "backend/var/p2-a-share-20-annual-priority.json"
DEFAULT_OUTPUT = ROOT / "backend/var/p2-cninfo-snapshot-validation.json"


def annual_identity(sample: str) -> tuple[str, int, date] | None:
    match = re.fullmatch(r"(?P<stock>\d{6})(?:-(?P<year>20\d{2}))?-annual\.pdf", sample)
    if match is None:
        return None
    stock_code = match.group("stock")
    year = int(match.group("year") or SEARCH_YEAR)
    return stock_code, year, date(year, 12, 31)


async def evaluate_reports(
    reports: list[dict[str, Any]],
    *,
    client: httpx.AsyncClient,
) -> tuple[list[dict[str, Any]], int]:
    results: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for report in reports:
        sample = str(report.get("sample", ""))
        identity = annual_identity(sample)
        if identity is None:
            results.append(
                {
                    "sample": sample,
                    "agreement": "incomplete",
                    "reason": "只支持年度报告样本名",
                }
            )
            counts["incomplete"] += 1
            continue
        stock_code, year, period_end = identity
        try:
            observations = await fetch_cninfo_snapshot_observations(
                stock_code,
                year,
                client=client,
            )
        except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
            results.append(
                {
                    "sample": sample,
                    "stock_code": stock_code,
                    "year": year,
                    "agreement": "incomplete",
                    "reason": f"CNINFO 数据获取/解析未完成：{type(exc).__name__}: {exc}",
                }
            )
            counts["incomplete"] += 1
            continue

        comparisons: list[dict[str, Any]] = []
        for candidate, fact in _selected_candidates(report.get("facts", [])):
            if candidate.metric_code not in CNINFO_FIELDS or candidate.period_end != period_end:
                continue
            comparison = validate_candidate(candidate, observations, entity_key=stock_code)
            group, label = CNINFO_FIELDS[candidate.metric_code]
            record = {
                "metric": comparison.metric_code,
                "label": fact.get("label"),
                "period": fact.get("period"),
                "period_start": fact.get("period_start"),
                "scope": fact.get("scope"),
                "currency": fact.get("currency"),
                "precision": fact.get("precision"),
                "extracted_value": str(comparison.extracted_value)
                if comparison.extracted_value is not None
                else None,
                "official_value": str(comparison.reference_value)
                if comparison.reference_value is not None
                else None,
                "difference": str(comparison.difference)
                if comparison.difference is not None
                else None,
                "agreement": comparison.agreement.value,
                "reason": comparison.reason,
                "official_group": group,
                "official_label": label,
                "official_unit": "百万元",
                "official_rounding_quantum_yuan": 1_000_000,
                "source_table": fact.get("table"),
                "source_cell": fact.get("cell"),
                "source_urls": list(comparison.source_urls),
            }
            comparisons.append(record)
            counts[comparison.agreement.value] += 1
        if not comparisons:
            counts["incomplete"] += 1
            results.append(
                {
                    "sample": sample,
                    "stock_code": stock_code,
                    "year": year,
                    "agreement": "incomplete",
                    "reason": "该报告期没有受支持的候选参与比较",
                    "comparison_count": 0,
                    "comparisons": [],
                }
            )
            continue
        report_counts = Counter(row["agreement"] for row in comparisons)
        results.append(
            {
                "sample": sample,
                "stock_code": stock_code,
                "year": year,
                "comparison_count": len(comparisons),
                "agreements": dict(report_counts),
                "comparisons": comparisons,
            }
        )
    failures = sum(value for agreement, value in counts.items() if agreement != "match")
    return results, failures


def run(priority_path: Path, output_path: Path, *, samples: list[str] | None = None) -> int:
    payload = json.loads(priority_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("[]\n", encoding="utf-8")
        print("ERROR: priority 输入为空或格式错误")
        return 1
    missing_samples: list[str] = []
    if samples:
        samples = list(dict.fromkeys(samples))
        by_sample = {str(report.get("sample", "")): report for report in payload}
        missing_samples = sorted(set(samples) - by_sample.keys())
        payload = [by_sample[sample] for sample in samples if sample in by_sample]

    async def evaluate() -> tuple[list[dict[str, Any]], int]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await evaluate_reports(payload, client=client)

    results, failures = asyncio.run(evaluate())
    if missing_samples:
        results.extend(
            {
                "sample": sample,
                "agreement": "incomplete",
                "reason": "priority 输入中没有用户指定的样本",
            }
            for sample in missing_samples
        )
        failures += len(missing_samples)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    agreements: Counter[str] = Counter()
    for report in results:
        agreements.update(report.get("agreements", {}))
        if report.get("agreement") == "incomplete":
            agreements["incomplete"] += 1
    print(
        f"reports={len(payload) + len(missing_samples)} "
        f"comparisons={sum(row.get('comparison_count', 0) for row in results)} "
        f"agreements={dict(agreements)} exit_failures={failures}"
    )
    print(f"JSON: {output_path}")
    return int(failures > 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--priority", type=Path, default=DEFAULT_PRIORITY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--sample",
        action="append",
        dest="samples",
        help="只验证指定年度样本名；可重复传入，缺失样本仍会 fail closed",
    )
    args = parser.parse_args()
    return run(args.priority, args.output, samples=args.samples)


if __name__ == "__main__":
    raise SystemExit(main())
