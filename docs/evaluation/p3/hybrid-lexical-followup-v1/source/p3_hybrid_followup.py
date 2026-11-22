"""混合候选的同轮分项复计与零模型调用链路准备；不执行付费请求。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse
from app.rag.query_analysis import retrieval_query
from scripts.p3_corpus_guard import corpus_guard, file_sha, require_same
from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold
from scripts.p3_hybrid_rank_candidate import registration
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_rank_metrics import aggregate
from scripts.p3_split_gold import write_new

SPACES = ("narrative", "table")
ARMS = ("baseline", "candidate")


def read_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def verified_files(evidence: Path) -> set[str]:
    """归档索引只允许当前目录内的普通相对路径；逐项校验字节与摘要。"""
    index = read_json(evidence / "files.sha256.json")
    seen: set[str] = set()
    for row in index["files"]:
        name = row["path"]
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or "\\" in name
            or ":" in name
            or not relative.parts
            or name in seen
        ):
            raise ValueError("evidence_index_path_invalid")
        path = evidence.joinpath(*relative.parts)
        if not path.resolve().is_relative_to(evidence.resolve()):
            raise ValueError("evidence_index_path_invalid")
        require_same(row["sha256"], file_sha(path))
        require_same(row["bytes"], path.stat().st_size)
        seen.add(name)
    return seen


def paired(rows: list[dict[str, Any]], channel: str) -> dict[str, Any]:
    before = [r["metrics"]["baseline"][channel] for r in rows]
    after = [r["metrics"]["candidate"][channel] for r in rows]
    pairs = list(zip(before, after, strict=True))
    return {
        "order_changed": sum(a["candidate_ids"] != b["candidate_ids"] for a, b in pairs),
        "candidate_set_changed": sum(
            set(a["candidate_ids"]) != set(b["candidate_ids"]) for a, b in pairs
        ),
        **{
            metric: {
                "improved": sum(b[metric] > a[metric] + 1e-12 for a, b in pairs),
                "regressed": sum(b[metric] < a[metric] - 1e-12 for a, b in pairs),
                "tied": sum(abs(b[metric] - a[metric]) <= 1e-12 for a, b in pairs),
            }
            for metric in ("recall", "mrr", "ndcg")
        },
    }


def stratify(cases: list[Any], rows: dict[str, Any]) -> dict[str, Any]:
    """仅在每题相关组属于同一证据空间时复用整题指标，混合空间须重评分。"""
    populations: dict[str, list[str]] = {s: [] for s in SPACES}
    group_counts: dict[str, int] = {}
    for case in cases:
        if case.split != "dev":
            continue
        groups = [g for g in case.evidence_groups if g.space in SPACES]
        spaces = {g.space for g in groups}
        if len(spaces) > 1:
            raise ValueError("mixed_space_case_requires_group_rescoring")
        if spaces:
            populations[next(iter(spaces))].append(case.gold_id)
            group_counts[case.gold_id] = len(groups)
    require_same(sorted(rows), sorted(group_counts))
    for gold_id, row in rows.items():
        require_same(row["gold_id"], gold_id)
        require_same(sorted(row["metrics"]), sorted(ARMS))
        for arm in ARMS:
            require_same(sorted(row["metrics"][arm]), sorted(SPACES))
            for space in SPACES:
                require_same(row["metrics"][arm][space]["group_total"], group_counts[gold_id])
    return {
        required_space: {
            "population": "dev_cases_with_registered_groups_in_this_space",
            "gold_ids": sorted(ids),
            "cases": len(ids),
            "channels": {
                channel: {
                    **{
                        arm: aggregate([rows[i]["metrics"][arm][channel] for i in sorted(ids)])
                        for arm in ARMS
                    },
                    "paired": paired([rows[i] for i in sorted(ids)], channel),
                }
                for channel in SPACES
            },
        }
        for required_space, ids in populations.items()
    }


def summarize_saved(evidence: Path, binding: Path) -> dict[str, Any]:
    indexed = verified_files(evidence)
    required = {"candidate.json", "report.json", "guard/before.json", "guard/after.json"}
    if not required <= indexed:
        raise ValueError("evidence_index_incomplete")
    report, candidate = read_json(evidence / "report.json"), read_json(evidence / "candidate.json")
    if report["status"] != "lexical_only_completed" or not report["guard"]["before_after_equal"]:
        raise ValueError("lexical_run_not_validated")
    require_same(
        read_json(evidence / "guard/before.json"), read_json(evidence / "guard/after.json")
    )
    require_same(candidate["candidate_sha256"], report["candidate_sha256"])
    require_same(
        canonical_sha256({k: v for k, v in candidate.items() if k != "candidate_sha256"}),
        candidate["candidate_sha256"],
    )
    require_same(candidate["corpus_sha256"], report["guard"]["corpus_sha256"])
    for name, digest in candidate["bindings"].items():
        if Path(name).name != name or "\\" in name or ":" in name:
            raise ValueError("public_binding_path_invalid")
        require_same(digest, file_sha(binding / name))
    gold, digest = load_gold(
        binding / "gold.json", binding / "gold.access.json", operator="engineer"
    )
    require_same(digest, candidate["bindings"]["gold.json"])
    files = sorted((evidence / "queries").glob("*.json"))
    if any(f"queries/{p.name}" not in indexed for p in files):
        raise ValueError("query_evidence_not_indexed")
    rows = {p.stem: read_json(p) for p in files}
    return {
        "schema_version": "p3-hybrid-stratified-lexical-v1",
        "status": "offline_reaggregation_completed",
        "source_report_sha256": file_sha(evidence / "report.json"),
        "source_index_sha256": file_sha(evidence / "files.sha256.json"),
        "candidate_sha256": candidate["candidate_sha256"],
        "corpus_sha256": candidate["corpus_sha256"],
        "model_calls": 0,
        "new_live_measurement": False,
        "formal_promotion": False,
        "private_holdout_read": False,
        "populations": stratify(gold.cases, rows),
    }


def prepare_requests(env: Any, candidate: dict[str, Any]) -> dict[str, Any]:
    """固定真实请求和 embed_query 对应正文；只记录上限，不构造模型客户端。"""
    requests, unique = [], {}
    cases = sorted((c for c in env.gold.cases if c.split == "dev"), key=lambda c: c.gold_id)
    for case in cases:
        request = env.request(case)
        query = retrieval_query(_parse(request))
        body = {"model": env.config.embedding_model, "input": [query], "encoding_format": "float"}
        identifier = canonical_sha256(body)
        if identifier not in unique:
            unique[identifier] = {
                "request_sha256": identifier,
                "body": body,
                "input_utf8_bytes": len(query.encode("utf-8")),
                "case_ids": [],
            }
        unique[identifier]["case_ids"].append(case.gold_id)
        payload = request.model_dump(mode="json")
        requests.append(
            {
                "gold_id": case.gold_id,
                "evidence_spaces": sorted({g.space for g in case.evidence_groups}),
                "request": payload,
                "request_sha256": canonical_sha256(payload),
                "embedding_request_sha256": identifier,
            }
        )
    count = len(cases)
    return {
        "schema_version": "p3-hybrid-chain-preflight-v1",
        "status": "prepared_pending_model_budget",
        "candidate_sha256": candidate["candidate_sha256"],
        "corpus_sha256": candidate["corpus_sha256"],
        "tool_sha256": file_sha(Path(__file__)),
        "dev_cases": count,
        "ranked_dev_cases": sum(bool(set(r["evidence_spaces"]) & set(SPACES)) for r in requests),
        "requests": requests,
        "embedding_requests": [unique[k] for k in sorted(unique)],
        "model_calls_executed": 0,
        "private_holdout_read": False,
        "budget": {
            "authorized_to_execute": False,
            "execute_automatically": False,
            "max_retries": 0,
            "embedding": {
                "model": env.config.embedding_model,
                "dim": env.config.file.embedding.dim,
                "endpoint_sha256": content_sha256(env.config.embedding_base_url.encode("utf-8")),
                "max_logical_calls": len(unique),
                "input_utf8_bytes_total": sum(r["input_utf8_bytes"] for r in unique.values()),
                "input_token_count": None,
                "unit_price": None,
                "fee_cap": None,
            },
            "normal_rerank": {
                "model": env.config.rerank_model,
                "endpoint_sha256": content_sha256(env.config.rerank_base_url.encode("utf-8")),
                "max_logical_calls": 2 * count,
                "max_documents_per_call": 100,
                "top_n": 10,
                "exact_inputs": "pending_frozen_vectors_and_four_channel_candidates",
                "unit_price": None,
                "fee_cap": None,
            },
            "rerank_failed": {"injected_immediate_unavailable": True, "rerank_calls": 0},
            "total_fee_cap": None,
            "missing": [
                "embedding_platform_price_token_count_and_fee_cap",
                "frozen_query_vectors_and_complete_four_channel_candidates",
                "exact_normal_rerank_requests_and_fee_cap",
            ],
        },
        "quality_replay_latency_is_not_live_model_latency": True,
    }


def prepare_chains(manifest: Path, binding: Path, parameters: Path, output: Path) -> dict[str, Any]:
    candidate = registration(manifest, binding, parameters)
    write_new(output / "candidate.json", candidate)
    with corpus_guard(manifest, binding, audit_directory=output / "guard") as ctx:
        env = PublicRankEnvironment(ctx, binding)
        try:
            plan = prepare_requests(env, candidate)
        finally:
            asyncio.run(env.close())
    # after guard 失败时不发布有效的请求清单或预算包。
    plan["guard"] = ctx.receipt
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    summary = commands.add_parser("summarize")
    summary.add_argument("--evidence", type=Path, required=True)
    summary.add_argument("--binding", type=Path, required=True)
    summary.add_argument("--output", type=Path, required=True)
    prepare = commands.add_parser("prepare-chains")
    for name in ("manifest", "binding", "parameters", "output"):
        prepare.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = (
            summarize_saved(args.evidence, args.binding)
            if args.mode == "summarize"
            else prepare_chains(args.manifest, args.binding, args.parameters, args.output)
        )
    except Exception as exc:  # noqa: BLE001 — 驱动异常可能含凭据，只发布类型。
        write_new(
            args.output / "report.json", {"status": "blocked", "error_type": type(exc).__name__}
        )
        print(json.dumps({"status": "blocked", "error_type": type(exc).__name__}))
        return 2
    write_new(args.output / "report.json", result)
    print(json.dumps({"status": result["status"], "model_calls": 0}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
