"""同源 L1–L4 指标；无证据/失败占原名次与分母，IDCG 来自独立候选全集。"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.p3_evidence_match import MatchCandidate, SourceCatalog, covers
from scripts.p3_gold_contract import Case

METRIC_VERSION = "p3-ranked-source-metrics-v1"


def coverage(
    candidate: MatchCandidate | None, case: Case, catalog: SourceCatalog
) -> tuple[set[str], tuple[str, ...]]:
    if candidate is None:
        return set(), ()
    results = [covers(candidate, g, case=case, catalog=catalog) for g in case.evidence_groups]
    return {r.group_id for r in results if r.hit}, tuple(
        sorted({k for r in results for k in r.source_keys})
    )


def ranked_metrics(
    ranked: list[MatchCandidate | None],
    ideal_universe: list[MatchCandidate | None],
    *,
    case: Case,
    catalog: SourceCatalog,
    k: int,
) -> dict[str, Any]:
    if k < 1 or not case.evidence_groups:
        raise ValueError("rank_metric_requires_positive_k_and_registered_groups")
    required = {g.group_id for g in case.evidence_groups}
    covered = set()
    seen = set()
    dcg, first_rank, completion_rank = 0.0, None, None
    for rank, candidate in enumerate(ranked[:k], 1):
        hits, key = coverage(candidate, case, catalog)
        if hits and first_rank is None:
            first_rank = rank
        covered.update(hits)
        if covered == required and completion_rank is None:
            completion_rank = rank
        # 保留首次出现的原始 rank，重复来源不增加 gain，不将失败项移出序列。
        if key and key not in seen:
            relevance = 2 if hits == required else int(bool(hits))
            dcg += (2**relevance - 1) / math.log2(rank + 1)
            seen.add(key)
    ideal: dict[tuple[str, ...], int] = {}
    for candidate in ideal_universe:
        hits, key = coverage(candidate, case, catalog)
        if key:
            relevance = 2 if hits == required else int(bool(hits))
            ideal[key] = max(ideal.get(key, 0), 2**relevance - 1)
    gains = sorted(ideal.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains))
    if dcg > idcg + 1e-12:
        raise ValueError("ranked_source_missing_from_frozen_ideal_universe")
    return {
        "metric_version": METRIC_VERSION,
        "k": k,
        "group_hits": len(covered),
        "group_total": len(required),
        "recall": len(covered) / len(required),
        "complete": covered == required,
        "first_complete_group_rank": first_rank,
        "all_groups_completion_rank": completion_rank,
        "mrr": 1 / first_rank if first_rank else 0,
        "dcg": dcg,
        "idcg": idcg,
        "ndcg": dcg / idcg if idcg else 0,
        "ideal_unique_source_units": len(ideal),
        "annotation_or_coverage_failure": idcg == 0,
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"cases": 0, "gate_eligible": False}
    return {
        "cases": len(rows),
        "complete_cases": sum(r["complete"] for r in rows),
        "complete": sum(r["complete"] for r in rows) / len(rows),
        "macro_recall": sum(r["recall"] for r in rows) / len(rows),
        "macro_mrr": sum(r["mrr"] for r in rows) / len(rows),
        "macro_ndcg": sum(r["ndcg"] for r in rows) / len(rows),
        "zero_idcg_cases": sum(r["annotation_or_coverage_failure"] for r in rows),
        "gate_eligible": True,
    }
