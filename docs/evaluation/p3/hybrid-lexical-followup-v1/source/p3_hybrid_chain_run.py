"""冻结免费查询向量、实测立即重排失效，并保存完整四路与正常重排输入。"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import RetrievalDeps
from app.config.manager import ConfigManager
from app.config.settings import EnvSettings
from app.embed.client import EmbeddingClient
from app.errors import RerankUnavailableError
from scripts.p3_bm25_rank import build_reference
from scripts.p3_corpus_guard import corpus_guard, file_sha, require_same
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_hybrid_followup import read_json
from scripts.p3_hybrid_rank_candidate import HybridLexicalRanker, observe_candidate, registration
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_public_rank_experiment import execute, score_layers, timing_summary
from scripts.p3_rank_metrics import aggregate
from scripts.p3_split_gold import write_new

FREE_MODEL = "BAAI/bge-m3"
OFFICIAL_ENDPOINT = "https://api.siliconflow.cn/v1"


def validate_plan(plan: dict[str, Any], budget: dict[str, Any], digest: str) -> None:
    require_same(budget["preflight_sha256"], digest)
    if plan["status"] != "prepared_pending_model_budget" or not plan["guard"]["before_after_equal"]:
        raise ValueError("preflight_not_validated")
    if (
        budget.get("authorized_to_execute") is not True
        or budget["currency"] != "CNY"
        or budget["max_retries"] != 0
    ):
        raise ValueError("budget_contract_invalid")
    if not 0 <= float(budget["total_fee_cap"]) <= 1 or not math.isfinite(
        float(budget["total_fee_cap"])
    ):
        raise ValueError("budget_fee_cap_invalid")
    require_same(plan["budget"]["embedding"]["model"], FREE_MODEL)
    require_same(
        plan["budget"]["embedding"]["endpoint_sha256"],
        content_sha256(OFFICIAL_ENDPOINT.encode("utf-8")),
    )
    requests = plan["embedding_requests"]
    if len(requests) > budget["max_embedding_calls"]:
        raise ValueError("embedding_call_cap_exceeded")
    if plan["budget"]["normal_rerank"]["max_logical_calls"] > budget["max_rerank_calls"]:
        raise ValueError("rerank_call_cap_exceeded")
    seen = set()
    for request in requests:
        body = request["body"]
        if (
            set(body) != {"model", "input", "encoding_format"}
            or body["model"] != FREE_MODEL
            or body["encoding_format"] != "float"
            or not isinstance(body["input"], list)
            or len(body["input"]) != 1
            or not isinstance(body["input"][0], str)
            or not body["input"][0].strip()
        ):
            raise ValueError("embedding_request_body_invalid")
        identifier = canonical_sha256(body)
        require_same(request["request_sha256"], identifier)
        require_same(request["input_utf8_bytes"], len(body["input"][0].encode("utf-8")))
        if identifier in seen:
            raise ValueError("duplicate_frozen_embedding_request")
        seen.add(identifier)
    require_same(len(requests), plan["budget"]["embedding"]["max_logical_calls"])
    require_same(
        sum(r["input_utf8_bytes"] for r in requests),
        plan["budget"]["embedding"]["input_utf8_bytes_total"],
    )
    for request in plan["requests"]:
        if request["embedding_request_sha256"] not in seen:
            raise ValueError("request_embedding_binding_missing")
        require_same(request["request_sha256"], canonical_sha256(request["request"]))


async def capture(
    client: Any, plan: dict[str, Any], output: Path, attempts: list[str]
) -> dict[str, Any]:
    records = {}
    for request in plan["embedding_requests"]:
        identifier = request["request_sha256"]
        # 在 await 前计数，失败和取消也占调用上限；不补发、不重试。
        attempts.append(identifier)
        result = await client.embed_texts(request["body"]["input"])
        require_same(result.model, FREE_MODEL)
        record = {
            "request_sha256": identifier,
            "body": request["body"],
            "vector": result.vectors[0],
            "prompt_tokens": result.prompt_tokens,
            "elapsed_s": result.elapsed_s,
            "retries": result.retries,
        }
        if result.retries != 0:
            raise ValueError("unexpected_embedding_retry")
        write_new(output / "responses" / f"{identifier}.json", record)
        records[identifier] = record
        print(
            json.dumps(
                {
                    "stage": "embedding",
                    "completed": len(records),
                    "total": len(plan["embedding_requests"]),
                }
            ),
            flush=True,
        )
    frozen = {
        "schema_version": "p3-frozen-query-embeddings-v1",
        "model": FREE_MODEL,
        "dim": plan["budget"]["embedding"]["dim"],
        "records": records,
    }
    FrozenEmbedding(frozen, plan)
    return frozen


class FrozenEmbedding:
    configured = True
    model = FREE_MODEL

    def __init__(self, frozen: dict[str, Any], plan: dict[str, Any]) -> None:
        require_same(frozen["model"], FREE_MODEL)
        require_same(frozen["dim"], plan["budget"]["embedding"]["dim"])
        expected = {r["request_sha256"] for r in plan["embedding_requests"]}
        require_same(sorted(frozen["records"]), sorted(expected))
        for identifier, record in frozen["records"].items():
            require_same(canonical_sha256(record["body"]), identifier)
            vector = record["vector"]
            if (
                len(vector) != frozen["dim"]
                or any(type(x) not in (int, float) or not math.isfinite(x) for x in vector)
                or not any(vector)
            ):
                raise ValueError("frozen_embedding_vector_invalid")
        self.records = frozen["records"]
        self.missing: list[str] = []

    async def embed_query(self, query: str) -> list[float]:
        identifier = canonical_sha256(
            {"model": self.model, "input": [query], "encoding_format": "float"}
        )
        if identifier not in self.records:
            self.missing.append(identifier)
            raise ValueError("frozen_embedding_request_missing")
        return list(self.records[identifier]["vector"])


class CaptureUnavailable:
    """记录生产层实际交给客户端的文本后抛真实不可用异常；不发模型请求。"""

    configured = True
    max_documents = 100

    def __init__(self, model: str) -> None:
        self.model = model
        self.calls: list[dict[str, Any]] = []

    async def rerank(self, query: str, documents: Any, *, top_n: int | None = None) -> Any:
        if not 0 < len(documents) <= self.max_documents:
            raise ValueError("rerank_input_count_invalid")
        body = {
            "model": self.model,
            "query": query,
            "documents": list(documents),
            "return_documents": False,
        }
        if top_n is not None:
            body["top_n"] = top_n
        self.calls.append({"request_sha256": canonical_sha256(body), "body": body})
        raise RerankUnavailableError("candidate_injected_unavailable")


def snapshot_outcome(outcome: Any) -> dict[str, Any] | None:
    if outcome is None:
        return None
    return {
        "embedding_shared": outcome.fanout.embedding_shared,
        "channels": [
            {
                "channel": run.channel,
                "status": run.status,
                "reason_code": run.reason_code,
                "requested": run.requested,
                "shortfall_reason": run.shortfall_reason,
                "scan_config": dict(run.scan_config),
                "candidates": [
                    {
                        "chunk_id": str(c.chunk_id),
                        "text": c.text,
                        "score": c.score,
                        "channel": c.channel,
                    }
                    for c in run.candidates
                ],
            }
            for run in outcome.fanout.runs
        ],
        "rrf": [
            {
                "chunk_id": str(c.chunk_id),
                "text": c.text,
                "rrf_score": c.rrf_score,
                "channel_ranks": dict(c.channel_ranks),
                "channel_scores": dict(c.channel_scores),
            }
            for c in outcome.rrf.candidates
        ],
        "rerank_reason": outcome.rerank.chain.reason_code,
    }


async def failure_chains(
    env: Any, ranker: Any, embedding: FrozenEmbedding, plan: dict[str, Any], output: Path
) -> dict[str, Any]:
    requests = {r["gold_id"]: r for r in plan["requests"]}
    cases = sorted((c for c in env.gold.cases if c.split == "dev"), key=lambda c: c.gold_id)
    require_same(sorted(requests), [c.gold_id for c in cases])
    arms = {}
    total_calls = 0
    for arm, override in (("baseline", None), ("candidate", ranker)):
        rerank = CaptureUnavailable(plan["budget"]["normal_rerank"]["model"])
        deps = RetrievalDeps(env.sessions, rerank, embedding, env.original)
        rows = []
        # 不替换客户端异常处理、RRF 或原文核验；异常由记录器在真实 rerank 调用点注入。
        with observe_candidate(override):
            for case in cases:
                require_same(
                    canonical_sha256(env.request(case).model_dump(mode="json")),
                    requests[case.gold_id]["request_sha256"],
                )
                before = len(rerank.calls)
                row, outcome = await execute(
                    env, deps, case, float(env.config.file.http.request_timeout_s)
                )
                if embedding.missing:
                    raise ValueError("frozen_embedding_request_missing")
                row["ranking"] = await score_layers(env, case, row, outcome)
                row["frozen_channels"] = snapshot_outcome(outcome)
                calls = rerank.calls[before:]
                if len(calls) > 1:
                    raise ValueError("unexpected_multiple_rerank_calls")
                row["normal_rerank_inputs"] = calls
                write_new(output / "rerank_failed" / arm / f"{case.gold_id}.json", row)
                rows.append(row)
                print(
                    json.dumps(
                        {
                            "stage": "rerank_failed",
                            "arm": arm,
                            "completed": len(rows),
                            "total": len(cases),
                        }
                    ),
                    flush=True,
                )
        total_calls += len(rerank.calls)
        ranked = [r for r in rows if r["ranking"]["applicable"]]
        names = ("L1_narrative40", "L1_table30", "L2_rrf100", "L3_rerank10", "L4_delivered8")
        arms[arm] = {
            "timing": timing_summary(rows),
            "layers": {name: aggregate([r["ranking"][name] for r in ranked]) for name in names},
            "sufficiency": {
                s: sum(r.get("bundle", {}).get("sufficiency") == s for r in rows)
                for s in ("sufficient", "insufficient", "ambiguous", "conflicting")
            },
            "normal_rerank_requests": len(rerank.calls),
        }
    if total_calls > plan["budget"]["normal_rerank"]["max_logical_calls"]:
        raise ValueError("rerank_call_cap_exceeded")
    return {
        "arms": arms,
        "normal_rerank_requests": total_calls,
        "fault_mode": "injected_immediate_unavailable_after_input_capture",
        "external_rerank_calls": 0,
    }


async def capture_with_credentials(
    args: Any, plan: dict[str, Any], attempts: list[str]
) -> dict[str, Any]:
    config = ConfigManager()
    settings = EnvSettings(_env_file=str(args.engineering_env))
    if settings.embedding_base_url not in (
        None,
        OFFICIAL_ENDPOINT,
    ) or settings.embedding_model not in (None, FREE_MODEL):
        raise ValueError("engineering_model_config_differs_from_frozen_plan")
    key = settings.embedding_api_key
    if key is None:
        raise ValueError("engineering_embedding_key_missing")
    client = EmbeddingClient(
        base_url=OFFICIAL_ENDPOINT,
        api_key=key.get_secret_value(),
        model=FREE_MODEL,
        dim=plan["budget"]["embedding"]["dim"],
        batch_size=1,
        timeout_s=max(30.0, config.file.embedding.timeout_s),
        max_retries=0,
    )
    try:
        return await capture(client, plan, args.output, attempts)
    finally:
        await client.close()


async def run_failure(
    ctx: Any, args: Any, embedding: FrozenEmbedding, plan: dict[str, Any]
) -> dict[str, Any]:
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        ranker = HybridLexicalRanker(ctx, build_reference(ctx), read_json(args.parameters))
        return await failure_chains(env, ranker, embedding, plan, args.output)
    finally:
        await env.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("capture-embeddings", "rerank-failed"))
    for name in ("preflight", "budget", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("prices", "engineering-env", "frozen", "manifest", "binding", "parameters"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    attempts: list[str] = []
    report: dict[str, Any] = {
        "status": "blocked",
        "external_model_calls": 0,
        "paid_fee_cny": "0",
        "private_holdout_read": False,
        "formal_promotion": False,
        "tool_sha256": file_sha(Path(__file__)),
        "preflight_sha256": file_sha(args.preflight),
        "budget_sha256": file_sha(args.budget),
    }
    try:
        plan, budget = read_json(args.preflight), read_json(args.budget)
        validate_plan(plan, budget, file_sha(args.preflight))
        if args.mode == "capture-embeddings":
            if args.prices is None or args.engineering_env is None:
                raise ValueError("capture_requires_public_price_and_engineering_config")
            prices = read_json(args.prices)
            free = [r for r in prices["models"] if r["model"] == FREE_MODEL]
            if (
                prices["source_url"] != "https://www.siliconflow.cn/pricing"
                or len(free) != 1
                or free[0]["price"] != "0"
            ):
                raise ValueError("exact_embedding_model_not_verified_free")
            frozen = asyncio.run(capture_with_credentials(args, plan, attempts))
            frozen["preflight_sha256"] = file_sha(args.preflight)
            frozen["budget_sha256"] = file_sha(args.budget)
            write_new(args.output / "frozen.json", frozen)
            report.update(
                status="embedding_capture_completed",
                records=len(frozen["records"]),
                external_model_calls=len(attempts),
                prices_sha256=file_sha(args.prices),
            )
        else:
            if any(
                getattr(args, n) is None for n in ("frozen", "manifest", "binding", "parameters")
            ):
                raise ValueError("failure_run_inputs_missing")
            frozen = read_json(args.frozen)
            require_same(frozen["preflight_sha256"], file_sha(args.preflight))
            embedding = FrozenEmbedding(frozen, plan)
            candidate = registration(args.manifest, args.binding, args.parameters)
            require_same(candidate["corpus_sha256"], plan["corpus_sha256"])
            write_new(args.output / "candidate.json", candidate)
            with corpus_guard(
                args.manifest, args.binding, audit_directory=args.output / "guard"
            ) as ctx:
                measured = asyncio.run(run_failure(ctx, args, embedding, plan))
            report.update(
                status="rerank_failed_completed",
                candidate_sha256=candidate["candidate_sha256"],
                frozen_sha256=file_sha(args.frozen),
                guard=ctx.receipt,
                chains={"rerank_failed": measured, "normal": {"status": "not_run"}},
                quality_replay_latency_is_not_live_model_latency=True,
            )
    except Exception as exc:  # noqa: BLE001 — 供应商异常可能含凭据，不输出原文。
        report.update(error_type=type(exc).__name__, external_model_calls=len(attempts))
        write_new(args.output / "report.json", report)
        print(
            json.dumps(
                {
                    "status": "blocked",
                    "error_type": type(exc).__name__,
                    "external_model_calls": len(attempts),
                }
            )
        )
        return 2
    write_new(args.output / "report.json", report)
    print(
        json.dumps(
            {"status": report["status"], "external_model_calls": report["external_model_calls"]}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
