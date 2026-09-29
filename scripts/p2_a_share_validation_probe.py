"""三家 A 股真实年报候选与新浪辅助数据的期间口径比对。"""

from __future__ import annotations

import asyncio
import json
import math
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
from app.facts.metric_dict import by_code  # noqa: E402
from app.facts.models import FactCandidate, PeriodPrecision, Scope, UnitSource  # noqa: E402
from app.facts.validation import (  # noqa: E402
    OfficialObservation,
    ValidationResult,
    validate_candidate,
)

TICKERS = {
    "000001-annual.pdf": "sz000001",
    "600519-annual.pdf": "sh600519",
    "601318-annual.pdf": "sh601318",
}
STATEMENTS = ("资产负债表", "利润表", "现金流量表")


def clean(value: Any) -> Any:
    """移除新浪数据里的 NaN，保留精确原始数值文本。"""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def candidate_from_probe(fact: dict[str, Any]) -> FactCandidate | None:
    metric = by_code(fact["metric"])
    if metric is None or fact.get("scope") not in {"consolidated", "parent"}:
        return None
    return FactCandidate(
        fact["metric"],
        Decimal(fact["value"]),
        fact["table"],
        tuple(fact["cell"]),
        period_end=date.fromisoformat(fact["period"]),
        period_start=date.fromisoformat(fact["period_start"]) if fact.get("period_start") else None,
        scope=Scope(fact["scope"]),
        period_type=metric.period_type,
        unit=fact["unit"],
        scale=fact["scale"],
        currency=fact.get("currency"),
        period_precision=PeriodPrecision(fact.get("precision", "year")),
        unit_source=UnitSource.TABLE,
    )


def result_record(result: ValidationResult, *, sample: str, fact: dict[str, Any]) -> dict[str, Any]:
    return {
        "sample": sample,
        "metric": result.metric_code,
        "cell": fact["cell"],
        "table": fact["table"],
        "period": fact["period"],
        "period_start": fact.get("period_start"),
        "scope": fact["scope"],
        "currency": fact.get("currency"),
        "scale": fact["scale"],
        "agreement": result.agreement.value,
        "extracted_value": str(result.extracted_value)
        if result.extracted_value is not None
        else None,
        "reference_value": str(result.reference_value)
        if result.reference_value is not None
        else None,
        "difference": str(result.difference) if result.difference is not None else None,
        "reason": result.reason,
        "source_urls": list(result.source_urls),
    }


def classify_no_data_scope(
    candidate: FactCandidate,
    observations: list[OfficialObservation],
    *,
    entity_key: str,
) -> str:
    """Separate scope-only gaps from metrics absent at the candidate's exact period."""
    comparable_period = [
        observation
        for observation in observations
        if (
            observation.metric_code == candidate.metric_code
            and observation.entity_key == entity_key
            and observation.currency == candidate.currency
            and observation.period_type == candidate.period_type
            and observation.period_end == candidate.period_end
            and observation.period_start == candidate.period_start
        )
    ]
    if comparable_period and all(item.scope != candidate.scope for item in comparable_period):
        return "仅有不同主体范围的观察值"
    return "无该指标同期间观察值"


async def load_observations(ticker: str) -> tuple[list[OfficialObservation], dict[str, int]]:
    observations = []
    counts = {}
    for statement in STATEMENTS:
        cache = ROOT / f"backend/var/samples/a-share/sina-{ticker}-{statement}.json"
        cache.parent.mkdir(parents=True, exist_ok=True)
        if cache.exists():
            rows = json.loads(cache.read_text(encoding="utf-8"))
        else:
            rows = clean(await fetch_a_share_sina(ticker, statement))
            cache.write_text(
                json.dumps(rows, ensure_ascii=False, default=str, indent=2), encoding="utf-8"
            )
        refs, diagnostics = normalize_sina_report(rows, ticker=ticker, statement=statement)
        observations.extend(refs)
        counts[statement] = len(refs)
        if diagnostics:
            print(f"{ticker} {statement} 期间/字段诊断: {dict(Counter(diagnostics))}")
    return observations, counts


async def main() -> int:
    probe_path = ROOT / "backend/var/p2-a-share-priority.json"
    reports = json.loads(probe_path.read_text(encoding="utf-8"))
    all_results: list[dict[str, Any]] = []
    failures = 0
    total_agreements: Counter[str] = Counter()
    total_no_data_scope_classes: Counter[str] = Counter()
    total_observations = 0
    for report in reports:
        sample = report["sample"]
        ticker = TICKERS.get(sample)
        if ticker is None:
            continue
        observations, reference_counts = await load_observations(ticker)
        sample_results = []
        no_data_scope_classes: Counter[str] = Counter()
        for raw_fact in report["facts"]:
            candidate = candidate_from_probe(raw_fact)
            if candidate is None:
                continue
            result = validate_candidate(candidate, observations, entity_key=ticker)
            if (
                result.agreement.value == "no_data"
                and result.reason == "独立来源没有相同口径的数据"
            ):
                no_data_scope_classes[
                    classify_no_data_scope(candidate, observations, entity_key=ticker)
                ] += 1
            sample_results.append(result_record(result, sample=sample, fact=raw_fact))
        agreements = Counter(result["agreement"] for result in sample_results)
        total_agreements.update(agreements)
        no_data_reasons = Counter(
            result["reason"] for result in sample_results if result["agreement"] == "no_data"
        )
        mismatches = [result for result in sample_results if result["agreement"] == "mismatch"]
        failures += len(mismatches)
        all_results.extend(sample_results)
        total_no_data_scope_classes.update(no_data_scope_classes)
        observation_count = sum(reference_counts.values())
        total_observations += observation_count
        print(
            f"{sample} ({ticker}): 候选={len(sample_results)}，"
            f"新浪规范化观察值={observation_count}，"
            f"裁决={dict(agreements)}，no_data原因={dict(no_data_reasons)}，"
            f"no_data范围分类={dict(no_data_scope_classes)}"
        )
        for mismatch in mismatches:
            print(
                "数值差异:",
                mismatch["metric"],
                "cell=",
                mismatch["cell"],
                "抽取=",
                mismatch["extracted_value"],
                "参考=",
                mismatch["reference_value"],
            )

    output = ROOT / "backend/var/p2-a-share-validation.json"
    output.write_text(
        json.dumps(all_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"验证明细写入 Git 忽略文件：{output}")
    print(
        f"总计：候选={len(all_results)}，新浪规范化观察值="
        f"{total_observations}，"
        f"裁决={dict(total_agreements)}，no_data范围分类={dict(total_no_data_scope_classes)}"
    )
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
