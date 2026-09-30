"""把 A 股 PDF 候选与上交所公司 XBRL 摘要数据逐身份独立比对。"""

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

from app.facts.models import Agreement
from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations
from app.facts.validation import validate_candidate
from scripts.p2_a_share_validation_probe import (
    _selected_candidates,
)
from scripts.p2_fetch_a_share import SEARCH_YEAR, TARGETS

SSE_CODES = {code for code, market, _company, _note in TARGETS if market == "sse"}
DEFAULT_PRIORITY = ROOT / "backend/var/p2-a-share-quarters-ytd-title-selected-priority.json"
DEFAULT_OUTPUT = ROOT / "backend/var/p2-sse-xbrl-validation.json"


def report_identity(sample: str) -> tuple[str, int, int, date] | None:
    quarterly = re.fullmatch(r"(?P<stock>\d{6})-q(?P<quarter>[13])-(?P<year>20\d{2})\.pdf", sample)
    if quarterly is not None:
        stock_code = quarterly.group("stock")
        year = int(quarterly.group("year"))
        quarter = int(quarterly.group("quarter"))
        end = date(year, 3, 31) if quarter == 1 else date(year, 9, 30)
        period_id = 4000 if quarter == 1 else 4400
        return stock_code, year, period_id, end
    annual = re.fullmatch(r"(?P<stock>\d{6})(?:-(?P<year>20\d{2}))?-annual\.pdf", sample)
    if annual is None:
        return None
    stock_code = annual.group("stock")
    year = int(annual.group("year") or SEARCH_YEAR)
    return stock_code, year, 5000, date(year, 12, 31)


def _comparison_record(fact: dict[str, Any], result: Any) -> dict[str, Any]:
    sql_id, field_id = SSE_FIELDS[result.metric_code]
    return {
        "metric": result.metric_code,
        "label": fact.get("label"),
        "period": fact.get("period"),
        "period_start": fact.get("period_start"),
        "scope": fact.get("scope"),
        "currency": fact.get("currency"),
        "precision": fact.get("precision"),
        "extracted_value": str(result.extracted_value)
        if result.extracted_value is not None
        else None,
        "official_value": str(result.reference_value)
        if result.reference_value is not None
        else None,
        "difference": str(result.difference) if result.difference is not None else None,
        "agreement": result.agreement.value,
        "reason": result.reason,
        "official_sql_id": sql_id,
        "official_field": field_id,
        "source_table": fact.get("table"),
        "source_cell": fact.get("cell"),
        "source_urls": list(result.source_urls),
    }


async def evaluate_reports(
    reports: list[dict[str, Any]],
    *,
    fetcher: Any = fetch_sse_xbrl_observations,
    client: httpx.AsyncClient,
) -> tuple[list[dict[str, Any]], int]:
    output: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for report in reports:
        sample = str(report.get("sample", ""))
        identity = report_identity(sample)
        if identity is None:
            output.append(
                {
                    "sample": sample,
                    "agreement": "incomplete",
                    "reason": "样本名不能解析股票代码/报告期",
                }
            )
            counts["incomplete"] += 1
            continue
        stock_code, year, report_period_id, period_end = identity
        if stock_code not in SSE_CODES:
            output.append(
                {
                    "sample": sample,
                    "stock_code": stock_code,
                    "agreement": "incomplete",
                    "reason": "样本不在本次上交所目标证券映射内",
                }
            )
            counts["incomplete"] += 1
            continue
        try:
            observations = await fetcher(
                stock_code,
                year,
                report_period_id,
                client=client,
            )
        except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
            output.append(
                {
                    "sample": sample,
                    "stock_code": stock_code,
                    "period": period_end.isoformat(),
                    "agreement": "incomplete",
                    "reason": f"上交所结构化数据获取/解析失败：{type(exc).__name__}: {exc}",
                }
            )
            counts["incomplete"] += 1
            continue

        selected = _selected_candidates(report.get("facts", []))
        comparisons = []
        for candidate, fact in selected:
            if candidate.metric_code not in SSE_FIELDS or candidate.period_end != period_end:
                continue
            result = validate_candidate(candidate, observations, entity_key=stock_code)
            comparisons.append(_comparison_record(fact, result))
            counts[result.agreement.value] += 1
        if not comparisons:
            counts["incomplete"] += 1
            output.append(
                {
                    "sample": sample,
                    "stock_code": stock_code,
                    "period": period_end.isoformat(),
                    "agreement": "incomplete",
                    "reason": "目标报告期没有已映射的候选参与比较",
                    "comparison_count": 0,
                    "comparisons": [],
                }
            )
            continue
        report_counts = Counter(item["agreement"] for item in comparisons)
        output.append(
            {
                "sample": sample,
                "stock_code": stock_code,
                "year": year,
                "report_period_id": report_period_id,
                "period": period_end.isoformat(),
                "comparison_count": len(comparisons),
                "agreements": dict(report_counts),
                "comparisons": comparisons,
            }
        )
    failures = sum(
        count for agreement, count in counts.items() if agreement != Agreement.MATCH.value
    )
    return output, failures


def run(
    priority_path: Path,
    output_path: Path,
    *,
    samples: list[str] | None = None,
) -> int:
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
        f"comparisons={sum(r.get('comparison_count', 0) for r in results)} "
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
        help="只验证指定样本名；可重复传入，不支持/缺失样本仍会 fail closed",
    )
    args = parser.parse_args()
    return run(args.priority, args.output, samples=args.samples)


if __name__ == "__main__":
    raise SystemExit(main())
