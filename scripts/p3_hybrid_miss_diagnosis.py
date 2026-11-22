"""离线重放已封存四路融合，定位失效交付漏题；不请求模型或访问数据库。"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.rag.rerank_stage import RERANK_TOP_N, build_ranking_chain
from app.rag.rrf import RankedCandidate, fuse_channels
from scripts.p3_corpus_guard import file_sha, require_same
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_hybrid_followup import read_json, verified_files
from scripts.p3_split_gold import write_new

POLICY_FILES = tuple(
    f"backend/app/rag/{name}.py" for name in ("rrf", "rerank_stage", "hydration", "evaluation")
)


def replay_row(row: dict[str, Any]) -> dict[str, Any]:
    """重放实际生产纯函数，并核对捕获的重排请求及融合顺序。"""
    calls = row["normal_rerank_inputs"]
    if len(calls) != 1:
        raise ValueError("one_captured_rerank_input_required")
    call = calls[0]
    require_same(call["request_sha256"], canonical_sha256(call["body"]))
    channels = {}
    for channel in row["frozen_channels"]["channels"]:
        if channel["status"] == "ok":
            channels[channel["channel"]] = tuple(
                RankedCandidate(UUID(c["chunk_id"]), c["text"], c["score"], c["channel"])
                for c in channel["candidates"]
            )
    fused = fuse_channels(channels)
    saved = row["frozen_channels"]["rrf"]
    require_same([str(c.chunk_id) for c in fused.candidates], [c["chunk_id"] for c in saved])
    for actual, expected in zip(fused.candidates, saved, strict=True):
        require_same(dict(actual.channel_ranks), expected["channel_ranks"])
        if not math.isclose(actual.rrf_score, expected["rrf_score"], abs_tol=1e-15):
            raise ValueError("rrf_score_replay_mismatch")
    require_same([c.text for c in fused.candidates], call["body"]["documents"])
    chain = build_ranking_chain(
        fused,
        query=call["body"]["query"],
        rerank_items=None,
        model=call["body"]["model"],
        degraded=True,
        reason_code=row["frozen_channels"]["rerank_reason"],
    )
    result: dict[str, Any] = {
        "gold_id": row["gold_id"],
        "replay_equal": True,
        "normal_input_sha256": call["request_sha256"],
        "fallback_hydration_prefix": len(chain.effective_top),
    }
    ranking = row["ranking"]
    if ranking["L4_delivered8"]["complete"]:
        return result
    rank = ranking["L2_rrf100"]["first_complete_group_rank"]
    if ranking["L2_rrf100"]["group_total"] != 1 or rank is None:
        raise ValueError("miss_requires_per_group_diagnosis")
    hit = fused.candidates[rank - 1]
    result["miss"] = {
        "chunk_id": str(hit.chunk_id),
        "L1_narrative_rank": ranking["L1_narrative40"]["first_complete_group_rank"],
        "L1_table_rank": ranking["L1_table30"]["first_complete_group_rank"],
        "L2_rank": rank,
        "channel_ranks": dict(hit.channel_ranks),
        "rrf_score": hit.rrf_score,
        "target_in_fallback_hydration_input": hit.chunk_id
        in {c.chunk_id for c in chain.effective_top},
        "target_in_captured_normal_rerank_input": call["body"]["documents"][rank - 1] == hit.text,
        "reason": "outside_fallback_hydration_prefix"
        if rank > RERANK_TOP_N
        else "requires_hydration_or_delivery_diagnosis",
        "successful_hydration_in_source_scorer": True,
        "normal_model_ranking": "not_measured",
    }
    return result


def diagnose(evidence: Path) -> dict[str, Any]:
    indexed = verified_files(evidence)
    required = {
        "rerank-failed/report.json",
        "rerank-failed/candidate.json",
        "rerank-failed/guard/before.json",
        "rerank-failed/guard/after.json",
        "chain-preflight/report.json",
    }
    if not required <= indexed:
        raise ValueError("required_chain_evidence_not_indexed")
    report = read_json(evidence / "rerank-failed/report.json")
    require_same(report["status"], "rerank_failed_completed")
    require_same(report["guard"]["before_after_equal"], True)
    require_same(
        file_sha(evidence / "rerank-failed/guard/before.json"),
        file_sha(evidence / "rerank-failed/guard/after.json"),
    )
    candidate = read_json(evidence / "rerank-failed/candidate.json")
    require_same(candidate["candidate_sha256"], report["candidate_sha256"])
    for name in POLICY_FILES:
        require_same(file_sha(ROOT / name), candidate["source_sha256"][name])
    requests = {
        r["gold_id"]: r for r in read_json(evidence / "chain-preflight/report.json")["requests"]
    }
    arms, families = {}, {}
    for arm in ("baseline", "candidate"):
        directory = evidence / "rerank-failed/rerank_failed" / arm
        files = sorted(directory.glob("*.json"))
        require_same([p.stem for p in files], sorted(requests))
        rows = []
        for path in files:
            if path.relative_to(evidence).as_posix() not in indexed:
                raise ValueError("unindexed_chain_row")
            row = read_json(path)
            require_same(row["gold_id"], path.stem)
            require_same(row["status"], "executed")
            rows.append(row)
        ranked = [r for r in rows if r["ranking"]["applicable"]]
        replayed = [replay_row(r) for r in ranked]
        misses = [r for r in replayed if "miss" in r]
        for row in misses:
            key = requests[row["gold_id"]]["embedding_request_sha256"]
            key += ":" + row["miss"]["chunk_id"]
            families.setdefault(key, set()).add(row["gold_id"])
        arms[arm] = {
            "executed_cases": len(rows),
            "replayed_ranking_cases": len(ranked),
            "misses": misses,
            "ranked_sufficiency": dict(Counter(r["bundle"]["sufficiency"] for r in ranked)),
            "ranked_reason_codes": dict(
                Counter(code for r in ranked for code in r["bundle"]["reason_codes"])
            ),
            "rrf_prefix_complete_before_hydration": {
                str(k): sum(
                    (rank := r["ranking"]["L2_rrf100"]["all_groups_completion_rank"]) is not None
                    and rank <= k
                    for r in ranked
                )
                for k in (8, 10, 20, 40, 100)
            },
        }
    return {
        "schema_version": "p3-hybrid-miss-diagnosis-v1",
        "status": "offline_production_replay_completed",
        "source_index_sha256": file_sha(evidence / "files.sha256.json"),
        "source_report_sha256": file_sha(evidence / "rerank-failed/report.json"),
        "candidate_sha256": report["candidate_sha256"],
        "policy_source_sha256": {name: file_sha(ROOT / name) for name in POLICY_FILES},
        "fallback_hydration_limit": RERANK_TOP_N,
        "arms": arms,
        "distinct_miss_retrieval_source_families": len(families),
        "miss_families": {key: sorted(ids) for key, ids in families.items()},
        "prefix_coverage_is_not_final_delivery_or_counterfactual_measurement": True,
        "new_live_measurement": False,
        "model_calls": 0,
        "database_calls": 0,
        "private_holdout_read": False,
        "production_policy_changed": False,
        "formal_promotion": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = diagnose(args.evidence)
    write_new(args.output, result)
    print(json.dumps({"status": result["status"], "model_calls": 0}))


if __name__ == "__main__":
    main()
