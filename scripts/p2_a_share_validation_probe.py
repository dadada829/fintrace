"""A 股真实年报/季度候选与新浪辅助数据的期间口径比对。"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.a_share import fetch_a_share_sina, normalize_sina_report
from app.facts.authority import candidate_order_key
from app.facts.metric_dict import by_code
from app.facts.models import (
    ExtractorKind,
    FactCandidate,
    PeriodPrecision,
    Scope,
    UnitSource,
)
from app.facts.validation import (
    OfficialObservation,
    ValidationResult,
    validate_candidate,
)
from scripts.p2_fetch_a_share import TARGETS

TICKERS = {
    f"{stock}-annual.pdf": f"{'sh' if market == 'sse' else 'sz'}{stock}"
    for stock, market, _company, _note in TARGETS
}


def ticker_for_sample(sample: str) -> str | None:
    """Resolve current and year-qualified annual sample names to the ticker."""
    match = re.fullmatch(
        r"(?P<stock>\d{6})(?:-\d{4}-annual|-q[13]-\d{4}|-annual)\.pdf",
        sample,
    )
    if match is None:
        return None
    return TICKERS.get(f"{match.group('stock')}-annual.pdf")


TICKERS["000001-q1-2024.pdf"] = "sz000001"
TICKERS["000001-q3-2024.pdf"] = "sz000001"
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
        extractor=ExtractorKind(fact.get("extractor", "rule")),
        source_authority=fact.get("source_authority", "unknown"),
        source_format=fact.get("source_format", "unknown"),
    )


def _identity(candidate: FactCandidate) -> tuple[Any, ...]:
    """Match the batch identity used by Facts Committer before source validation."""
    return (
        candidate.metric_code,
        candidate.period_end,
        candidate.scope.value if candidate.scope else Scope.CONSOLIDATED.value,
        candidate.unit or "",
        candidate.scale or 0,
        candidate.period_type.value if candidate.period_type else None,
        candidate.period_start,
        candidate.currency,
    )


def _selected_candidates(
    facts: list[dict[str, Any]],
) -> list[tuple[FactCandidate, dict[str, Any]]]:
    """Keep the same top-ranked candidate the committer would try first per identity."""
    candidates = [
        (candidate, fact) for fact in facts if (candidate := candidate_from_probe(fact)) is not None
    ]
    selected: dict[tuple[Any, ...], tuple[FactCandidate, dict[str, Any]]] = {}
    for candidate, fact in sorted(candidates, key=lambda pair: candidate_order_key(pair[0])):
        selected.setdefault(_identity(candidate), (candidate, fact))
    return list(selected.values())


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


async def load_observations(
    ticker: str,
) -> tuple[list[OfficialObservation], dict[str, int]]:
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
                json.dumps(rows, ensure_ascii=False, default=str, indent=2),
                encoding="utf-8",
            )
        refs, diagnostics = normalize_sina_report(rows, ticker=ticker, statement=statement)
        observations.extend(refs)
        counts[statement] = len(refs)
        if diagnostics:
            print(f"{ticker} {statement} 期间/字段诊断: {dict(Counter(diagnostics))}")
    return observations, counts


async def main(probe_path: Path | None = None) -> int:
    probe_path = probe_path or ROOT / "backend/var/p2-a-share-priority.json"
    reports = json.loads(probe_path.read_text(encoding="utf-8"))
    all_results: list[dict[str, Any]] = []
    failures = 0
    incomplete_reports = 0
    compared_candidates = 0
    total_agreements: Counter[str] = Counter()
    total_no_data_reasons: Counter[str] = Counter()
    total_no_data_scope_classes: Counter[str] = Counter()
    total_observations = 0
    if not reports:
        print("验证不完整：探针文件中没有报告")
        failures += 1
        total_agreements["incomplete"] += 1
    for report in reports:
        sample = report["sample"]
        raw_count = sum(candidate_from_probe(fact) is not None for fact in report["facts"])
        selected_facts = _selected_candidates(report["facts"])
        ticker = TICKERS.get(sample) or ticker_for_sample(sample)
        if ticker is None:
            reason = "证券代码无法映射到内置 A 股参考数据源"
            all_results.append(
                {
                    "sample": sample,
                    "ticker": None,
                    "agreement": "incomplete",
                    "reason": reason,
                    "candidate_count": len(selected_facts),
                    "source_candidate_count": raw_count,
                }
            )
            total_agreements["incomplete"] += 1
            failures += 1
            incomplete_reports += 1
            print(f"{sample}: 验证不完整，{reason}")
            continue
        if not selected_facts:
            reason = "报告没有可比较的已支持候选"
            all_results.append(
                {
                    "sample": sample,
                    "ticker": ticker,
                    "agreement": "incomplete",
                    "reason": reason,
                    "candidate_count": 0,
                    "source_candidate_count": raw_count,
                }
            )
            total_agreements["incomplete"] += 1
            failures += 1
            incomplete_reports += 1
            print(f"{sample} ({ticker}): 验证不完整，{reason}")
            continue
        observations, reference_counts = await load_observations(ticker)
        sample_results = []
        no_data_scope_classes: Counter[str] = Counter()
        for candidate, raw_fact in selected_facts:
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
        compared_candidates += len(sample_results)
        total_agreements.update(agreements)
        no_data_reasons = Counter(
            result["reason"] for result in sample_results if result["agreement"] == "no_data"
        )
        total_no_data_reasons.update(no_data_reasons)
        mismatches = [result for result in sample_results if result["agreement"] == "mismatch"]
        failures += len(mismatches)
        all_results.extend(sample_results)
        total_no_data_scope_classes.update(no_data_scope_classes)
        observation_count = sum(reference_counts.values())
        total_observations += observation_count
        print(
            f"{sample} ({ticker}): 候选={len(sample_results)}，"
            f"源候选={raw_count}，"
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

    probe_stem = probe_path.stem.removesuffix("-priority")
    output = ROOT / f"backend/var/{probe_stem}-validation.json"
    output.write_text(
        json.dumps(all_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"验证明细写入 Git 忽略文件：{output}")
    print(
        f"总计：报告={len(reports)}，已比较候选={compared_candidates}，"
        f"新浪规范化观察值={total_observations}，"
        f"裁决={dict(total_agreements)}，"
        f"不完整报告={incomplete_reports}，"
        f"no_data原因={dict(total_no_data_reasons)}，"
        f"no_data范围分类={dict(total_no_data_scope_classes)}"
    )
    # A clean mismatch count does not make a partial validation pass: candidates
    # without an exact comparable observation remain an acceptance gap.
    return int(failures > 0 or incomplete_reports > 0 or total_agreements["no_data"] > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--probe",
        type=Path,
        default=ROOT / "backend/var/p2-a-share-priority.json",
        help="p2_priority_probe.py 的 JSON 输出文件",
    )
    raise SystemExit(asyncio.run(main(parser.parse_args().probe)))
