"""同一候选三轮公开全链性能验收；真实模型、逐请求原件读取，正式就绪单独判断。"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import random
import re
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import httpx
from fastapi import Request

from app.api.routers.retrieve import RetrievalDeps, _deps
from app.observability.redaction import redact_text
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_protocol_contract import AccuracyFirstPerformance
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_public_rank_experiment import execute, percentile, timing_summary
from scripts.p3_retrieval_trace import CURRENT, observe_production, observed
from scripts.p3_split_gold import write_new

LEXICAL_STAGES = ("lexical_wall_narrative", "lexical_wall_table")
_TRANSPORT_REASONS = frozenset(
    name
    for name, value in vars(httpx).items()
    if isinstance(value, type) and issubclass(value, httpx.TransportError)
)


class _RetryMetadataFormatter(logging.Formatter):
    """保留重试分类和次数；不序列化请求、响应或任意附加字段。"""

    def format(self, record: logging.LogRecord) -> str:
        if record.msg not in ("rerank_retry", "embedding_retry"):
            return redact_text(record.getMessage())
        reason = getattr(record, "reason", None)
        known_reason = isinstance(reason, str) and (
            reason in _TRANSPORT_REASONS or re.fullmatch(r"HTTP [1-5][0-9]{2}", reason)
        )
        metadata: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "event": record.msg,
            "reason": reason if known_reason else "unknown_retry_reason",
        }
        for name in ("attempt", "max_retries", "delay_s"):
            value = getattr(record, name, None)
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
            ):
                metadata[name] = value
        return json.dumps(metadata, ensure_ascii=False)


@contextmanager
def observe_client_retries(logger_name: str) -> Iterator[None]:
    """只给真实客户端重试日志添加元数据输出，退出时恢复 logger。"""
    logger = logging.getLogger(logger_name)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_RetryMetadataFormatter())
    handler.setLevel(logging.WARNING)
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(min(logger.getEffectiveLevel(), logging.WARNING))
    try:
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
        handler.close()


@contextmanager
def observe_rerank_retries() -> Iterator[None]:
    with observe_client_retries("fintrace.rerank"):
        yield


@contextmanager
def observe_model_http(deps: RetrievalDeps) -> Iterator[None]:
    """懒加载仍在原位置；逐次 POST 观察等待区间，不读取正文或响应头。"""
    saved: list[tuple[Any, str, Any, bool]] = []

    def patch(target: Any, name: str, replacement: Any) -> None:
        saved.append((target, name, getattr(target, name), name in vars(target)))
        setattr(target, name, replacement)

    def wrap_post(post: Any, stage: str) -> Any:
        async def call(*args: Any, **kwargs: Any) -> Any:
            trace = CURRENT.get()
            if trace is None:
                return await post(*args, **kwargs)
            started = time.perf_counter()
            spans: dict[str, float] = {}
            pending: dict[str, float] = {}
            status, error_type = None, None
            extensions = dict(kwargs.get("extensions") or {})
            original_trace = extensions.get("trace")

            async def http_trace(name: str, info: dict[str, Any]) -> None:
                # info 可能包含鉴权头、完整请求与连接对象，禁止落盘。
                phase, _, event = name.rpartition(".")
                if phase in HTTP_PHASES:
                    if event == "started":
                        pending[phase] = time.perf_counter()
                    elif event in ("complete", "failed") and phase in pending:
                        elapsed = (time.perf_counter() - pending.pop(phase)) * 1000
                        spans[phase] = spans.get(phase, 0) + elapsed
                if original_trace is not None:
                    await original_trace(name, info)

            extensions["trace"] = http_trace
            kwargs["extensions"] = extensions
            try:
                response = await post(*args, **kwargs)
                status = response.status_code
                return response
            except BaseException as exc:
                error_type = type(exc).__name__
                raise
            finally:
                body = kwargs.get("json") or {}
                documents = body.get("documents") or body.get("input") or []
                trace.events.append(
                    {
                        "stage": stage,
                        "elapsed_ms": (time.perf_counter() - started) * 1000,
                        "error_type": error_type,
                        "status_code": status,
                        "input_count": len(documents),
                        "input_chars": sum(len(doc) for doc in documents),
                        "http_phases_ms": spans,
                    }
                )

        return call

    def wrap_get(get: Any, stage: str) -> Any:
        patched: set[int] = set()

        async def get_client() -> Any:
            client = await get()
            if id(client) not in patched:
                patch(client, "post", wrap_post(client.post, stage))
                patched.add(id(client))
            return client

        return get_client

    try:
        for name in ("embedding", "rerank"):
            model = getattr(deps, name)
            if model is not None:
                holder = model._http
                patch(holder, "get", wrap_get(holder.get, "model_http_" + name))
        yield
    finally:
        for target, name, original, was_instance_attr in reversed(saved):
            if was_instance_attr:
                setattr(target, name, original)
            else:
                delattr(target, name)


HTTP_PHASES = frozenset(
    f"{protocol}.{phase}"
    for protocol, phases in (
        ("connection", ("connect_tcp", "start_tls")),
        (
            "http11",
            (
                "send_request_headers",
                "send_request_body",
                "receive_response_headers",
                "receive_response_body",
            ),
        ),
        (
            "http2",
            (
                "send_request_headers",
                "send_request_body",
                "receive_response_headers",
                "receive_response_body",
            ),
        ),
    )
    for phase in phases
)


def cycle_cases(cases: list[Any], count: int, seed: int) -> list[Any]:
    if not cases or count < 100 or count < len(cases):
        raise ValueError("fullchain_population_or_request_count_invalid")
    ordered = list(cases)
    random.Random(seed).shuffle(ordered)  # noqa: S311 可复现评测顺序，非密码学
    return [ordered[i % len(ordered)] for i in range(count)]


class DiskOriginalSource:
    """按绑定身份读取已登记公开原件；每次执行真实读取及摘要校验，无响应缓存。"""

    def __init__(self, env: PublicRankEnvironment) -> None:
        self.env = env
        sources, _ = inventory()
        self.sources = {s.document.source_sha256: s for s in sources}

    async def __call__(self, doc_id: UUID, digest: str) -> bytes:
        started, error = time.perf_counter(), None
        try:
            if self.env.adapter.documents[digest]["doc_id"] != str(doc_id):
                raise ValueError("fullchain_original_scope_changed")
            return await asyncio.to_thread(verified_bytes, self.sources[digest])
        except BaseException as exc:
            error = type(exc).__name__
            raise
        finally:
            trace = CURRENT.get()
            if trace is not None:
                trace.events.append(
                    {
                        "stage": "original_source_io",
                        "elapsed_ms": (time.perf_counter() - started) * 1000,
                        "error_type": error,
                        "source_sha256": digest,
                    }
                )


def judge_round(
    rows: list[dict[str, Any]], performance: Any, reliability: Any = None
) -> dict[str, Any]:
    summary = timing_summary(rows)
    lexical = {}
    for stage in LEXICAL_STAGES:
        spans = [s for r in rows for s in r["spans"] if s["stage"] == stage]
        values = [s["elapsed_ms"] for s in spans]
        p95 = percentile(values, 0.95)
        failed = sum(
            s.get("error_type") is not None or s.get("result_status") != "ok" for s in spans
        )
        missing_calls = sum(
            "fanout_wall" in row["durations_ms"] and stage not in row["durations_ms"]
            for row in rows
        )
        lexical[stage] = {
            "calls": len(spans),
            "failed": failed,
            "p95_ms": p95,
            "missing_calls": missing_calls,
            "passed": bool(values)
            and not failed
            and not missing_calls
            and p95 <= performance.lexical_p95_abs_max_ms,
        }
    whole_pass = (
        summary["requests"] >= performance.load_profile.formal_requests_per_round_min
        and summary["failed"] == 0
        and summary["degraded"] == 0
        and summary["p95_ms"] is not None
        and summary["p95_ms"] <= performance.whole_retrieval_p95_abs_max_ms
    )
    original_spans = [s for row in rows for s in row["spans"] if s["stage"] == "original_source_io"]
    original_failed = sum(s.get("error_type") is not None for s in original_spans)
    accuracy_first = isinstance(performance, AccuracyFirstPerformance)
    if accuracy_first and reliability is None:
        raise ValueError("accuracy_first_reliability_policy_missing")
    sufficient_load = summary["requests"] >= performance.load_profile.formal_requests_per_round_min
    reliable = (
        sufficient_load
        and summary["failed"] == 0
        and summary["degraded"] / summary["requests"]
        <= (reliability.degraded_ratio_max if accuracy_first else 0)
        and not original_failed
    )
    target_met = summary["p95_ms"] is not None and (
        summary["p95_ms"] <= performance.whole_retrieval_p95_abs_max_ms
    )
    lexical_passed = all(v["passed"] for v in lexical.values())
    # 缺失某路不能当作该路 0ms。两路正常执行才接受全链性能结果。
    return {
        "timing": summary,
        "lexical": lexical,
        "whole_passed": whole_pass,
        "original_io_calls": len(original_spans),
        "original_io_failed": original_failed,
        "whole_latency_policy": "report_target" if accuracy_first else "blocking",
        "whole_latency_target_met": target_met,
        "latency_status": "target_met" if target_met else "latency_target_missed",
        "lexical_budget_passed": lexical_passed,
        "reliability_passed": reliable,
        "passed": reliable and lexical_passed
        if accuracy_first
        else (whole_pass and not original_failed and lexical_passed),
    }


def model_http_diagnostics(rows: list[dict[str, Any]], budget_ms: float) -> dict[str, Any]:
    """逐请求定位长尾；HTTP 等待包含传输和供应商处理，不能当作纯模型计算。"""
    attempts = [s for row in rows for s in row["spans"] if s["stage"].startswith("model_http_")]
    slow = []
    for row in rows:
        if row["elapsed_ms"] <= budget_ms:
            continue
        model_spans = [s for s in row["spans"] if s["stage"].startswith("model_http_")]
        durations = row["durations_ms"]
        slow.append(
            {
                "gold_id": row["gold_id"],
                "index": row.get("index"),
                "elapsed_ms": row["elapsed_ms"],
                "embedding_ms": durations.get("embedding_wall"),
                "rerank_ms": durations.get("rerank_wall"),
                "a_model_stage_exceeds_whole_budget": any(
                    durations.get(stage, 0) > budget_ms
                    for stage in ("embedding_wall", "rerank_wall")
                ),
                "http_attempts": model_spans,
                "local_stages_ms": {
                    stage: durations[stage]
                    for stage in (
                        "structured_probe",
                        "fanout_wall",
                        "hydrate_ranking_wall",
                        "hydrate_structured_wall",
                        "original_source_io",
                    )
                    if stage in durations
                },
            }
        )
    return {
        "requests": len(rows),
        "over_budget_requests": len(slow),
        "model_stage_alone_over_budget_requests": sum(
            s["a_model_stage_exceeds_whole_budget"] for s in slow
        ),
        "http_attempts": len(attempts),
        "transport_error_attempts": sum(s["error_type"] is not None for s in attempts),
        "non_200_attempts": sum(s["status_code"] not in (None, 200) for s in attempts),
        "http_phase_observation_available": bool(attempts),
        "nested_and_parallel_spans_are_not_additive": True,
        "response_header_wait_is_not_pure_model_compute": True,
        "over_budget": slow,
    }


def model_config(env: PublicRankEnvironment) -> dict[str, Any]:
    c = env.config
    return {
        "sections": c.file.model_dump(mode="json"),
        "embedding": {
            "model": c.embedding_model,
            "base_url": c.embedding_base_url,
            "configured": bool(c.embedding_api_key),
        },
        "rerank": {
            "model": c.rerank_model,
            "base_url": c.rerank_base_url,
            "configured": bool(c.rerank_api_key),
        },
    }


def performance_config(env: PublicRankEnvironment) -> dict[str, Any]:
    # 与采纳协议中的 pilot 生效配置采用相同字段，不能用任意新快照替代其摘要。
    c = env.config
    return {
        "embedding": {
            "model": c.embedding_model,
            "base_url": c.embedding_base_url,
            "timeout_s": c.file.embedding.timeout_s,
            "dim": c.file.embedding.dim,
        },
        "rerank": {
            "model": c.rerank_model,
            "base_url": c.rerank_base_url,
            "timeout_s": c.file.rerank.timeout_s,
        },
        "request_timeout_s": c.file.http.request_timeout_s,
    }


async def run(ctx: Any, args: Any, gates: Any) -> dict[str, Any]:
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        config = model_config(env)
        effective = performance_config(env)
        config_matched = canonical_sha256(effective) == gates.performance.effective_config_sha256
        write_new(
            args.output / "model-config.json",
            {
                "model": config,
                "effective": effective,
                "protocol_effective_config_matched": config_matched,
            },
        )
        deps = env.model_dependencies()
        if args.original_provider == "http":
            # 直接用生产 _deps 读取器，避免复制 SQL 后与 HTTP 行为漂移。
            request = Request(
                {
                    "type": "http",
                    "app": SimpleNamespace(
                        state=SimpleNamespace(
                            resources=SimpleNamespace(
                                engine=env.engine, rerank=deps.rerank, embedding=deps.embedding
                            )
                        )
                    ),
                }
            )
            deps = _deps(request)
            loader = deps.original_source
            if loader is None:
                raise ValueError("fullchain_http_original_loader_missing")
            originals = []
            for digest, doc in sorted(env.adapter.documents.items()):
                raw = await loader(UUID(doc["doc_id"]), digest)
                originals.append(
                    {
                        "source_sha256": digest,
                        "doc_id": doc["doc_id"],
                        "present": raw is not None,
                        "digest_valid": raw is not None and content_sha256(raw) == digest,
                    }
                )
            write_new(args.output / "original-preflight.json", {"documents": originals})
            if not all(r["digest_valid"] for r in originals):
                raise ValueError("fullchain_http_originals_missing_or_changed")
            deps = RetrievalDeps(
                deps.session_factory,
                deps.rerank,
                deps.embedding,
                observed(loader, "original_source_io"),
            )
        else:
            deps = RetrievalDeps(
                deps.session_factory, deps.rerank, deps.embedding, DiskOriginalSource(env)
            )
        cases = [c for c in env.gold.cases if c.split == "dev"]
        p = gates.performance
        schedule = cycle_cases(cases, args.requests_per_round, p.load_profile.round_order_seed)
        write_new(
            args.output / "population.json",
            {
                "gold_sha256": env.gold_sha,
                "all_dev_ids": [c.gold_id for c in cases],
                "query_order": [c.gold_id for c in schedule],
                "requests": [env.request(c).model_dump(mode="json") for c in schedule],
            },
        )
        deadline = float(env.config.file.http.request_timeout_s)
        rounds = []
        with ExitStack() as observers:
            observers.enter_context(observe_production())
            observers.enter_context(observe_rerank_retries())
            observers.enter_context(observe_client_retries("fintrace.embed"))
            observers.enter_context(observe_model_http(deps))
            for round_no in range(1, p.rounds + 1):
                warmup_failed = 0
                for i in range(p.load_profile.warmup_requests):
                    row, _ = await execute(env, deps, schedule[i % len(schedule)], deadline)
                    write_new(
                        args.output / f"round-{round_no}" / "warmup" / f"{i:03d}.json",
                        row,
                    )
                    warmup_failed += row["status"] != "executed" or row.get("health") == "degraded"
                rows = []
                for i, case in enumerate(schedule):
                    row, _ = await execute(env, deps, case, deadline)
                    row.update(round=round_no, index=i)
                    write_new(args.output / f"round-{round_no}" / "outputs" / f"{i:03d}.json", row)
                    # 来源质量评分在计时已停止后做；失败仍保留对应来源分母。
                    try:
                        row["full_score"] = (
                            env.adapter.score(case, row["bundle"])
                            if "bundle" in row
                            else {
                                "complete": False,
                                "group_numerator": 0,
                                "group_denominator": len(case.evidence_groups),
                            }
                        )
                    except Exception as exc:  # noqa: BLE001 评分错误不删除已执行请求
                        row["full_score"] = {
                            "complete": False,
                            "group_numerator": 0,
                            "group_denominator": len(case.evidence_groups),
                            "error_type": type(exc).__name__,
                        }
                    write_new(
                        args.output / f"round-{round_no}" / "samples" / f"{i:03d}.json",
                        row,
                    )
                    rows.append(row)
                    print(
                        json.dumps({k: row[k] for k in ("round", "index", "status", "elapsed_ms")}),
                        flush=True,
                    )
                summary = judge_round(rows, p, gates.dev_winner)
                summary.update(
                    round=round_no,
                    source_complete=sum(r["full_score"]["complete"] for r in rows),
                    source_cases=len(rows),
                    source_scoring_failed=sum("error_type" in r["full_score"] for r in rows),
                    warmup_failed=warmup_failed,
                    model_http_diagnostics=model_http_diagnostics(
                        rows, p.whole_retrieval_p95_abs_max_ms
                    ),
                )
                summary["passed"] = summary["passed"] and warmup_failed == 0
                write_new(args.output / f"round-{round_no}" / "summary.json", summary)
                rounds.append(summary)
        if model_config(env) != config:
            raise ValueError("fullchain_model_config_changed")
        missing = gates.readiness(require_bindings=True)
        perf_pass = len(rounds) == p.rounds and all(r["passed"] for r in rounds)
        return {
            "schema_version": "p3-public-fullchain-performance-v1",
            "rounds": rounds,
            "performance_gates_passed": perf_pass,
            "protocol_version": gates.protocol,
            "whole_latency_policy": "report_target"
            if isinstance(p, AccuracyFirstPerformance)
            else "blocking",
            "whole_latency_target_met": all(r["whole_latency_target_met"] for r in rounds),
            "lexical_budget_passed": all(r["lexical_budget_passed"] for r in rounds),
            "reliability_passed": all(r["reliability_passed"] for r in rounds),
            "quality_acceptance_passed": None,
            "formal_qualification_ready": not missing,
            "all_public_cases_source_complete": all(
                r["source_complete"] == r["source_cases"] and r["source_scoring_failed"] == 0
                for r in rounds
            ),
            "formal_missing_bindings": missing,
            "formal_acceptance": False,
            "formal_performance_qualified": perf_pass
            and not missing
            and config_matched
            and args.original_provider == "http",
            "protocol_effective_config_matched": config_matched,
            "p3_remaining_prerequisites": [
                "calibration",
                "p2_compatibility",
                "negative_review",
                "boundary",
                "holdout",
            ],
            "model_config_sha256": canonical_sha256(config),
            "real_models_and_original_io_included": True,
            "quality_scoring_in_timer": False,
            "original_provider": args.original_provider,
            "original_provider_differs_from_http_ingest_jobs_store": args.original_provider
            != "http",
            "no_response_cache": True,
            "concurrency": 1,
            "private_holdout_read": False,
        }
    finally:
        await env.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "binding", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--requests-per-round", type=int, default=120)
    parser.add_argument("--original-provider", choices=("http", "public_files"), default="http")
    parser.add_argument(
        "--gates", type=Path, default=ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    )
    args = parser.parse_args()
    identity = engineering_identity()
    gates_path = args.gates
    gates = load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        files = archive_source(args.output)
        write_new(
            args.output / "registration.json",
            {
                "engineering_identity": identity,
                "policy_sha256": file_sha(gates_path),
                "requests_per_round": args.requests_per_round,
                "performance": gates.performance.model_dump(mode="json"),
                "formal_missing_bindings": gates.readiness(require_bindings=True),
                "formal_acceptance": False,
                "scope": "public_dev_performance",
                "original_provider": args.original_provider,
            },
        )
        with corpus_guard(
            args.manifest,
            args.binding,
            audit_directory=args.output / "guard",
            guard_original_store=args.original_provider == "http",
        ) as ctx:
            result = asyncio.run(run(ctx, args, gates))
        if any(content_sha256((ROOT / r["path"]).read_bytes()) != r["sha256"] for r in files):
            raise ValueError("archived_source_changed_during_fullchain")
        result.update(guard=ctx.receipt, engineering_identity=identity)
        write_new(args.output / "summary.json", result)
        return 0 if result["performance_gates_passed"] else 1
    except Exception as exc:  # noqa: BLE001 只保存类型，避免驱动/模型凭证进入结果
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
