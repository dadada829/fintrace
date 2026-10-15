"""仅 Train：固定真实交付窗口，对照范围前缀对重排分值的影响，不改生产。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.rag.query_analysis import retrieval_query
from app.rerank.client import RerankClient
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import content_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import archive_policy
from scripts.p3_public_calibration_probe import (
    archive_reviews,
    calibration_score,
    verify_delivery_scope,
)
from scripts.p3_public_corpus import inventory
from scripts.p3_public_fullchain_perf import observe_client_retries
from scripts.p3_score_calibration import fit_train
from scripts.p3_split_gold import write_new

_SCOPE_PREFIX = re.compile(
    r"^(?:Using only the frozen (?P<english>[A-Za-z0-9_-]+) report,\s*"
    r"|仅使用冻结的\s*(?P<chinese>[A-Za-z0-9_-]+)\s*报告，\s*)",
    re.IGNORECASE,
)


def require_registered_run(run: Path) -> None:
    if run.resolve() != (ROOT / "backend/var/p3-public-calibration-measurement-v2").resolve():
        raise ValueError("scope_probe_requires_registered_public_source_run")


def scope_variants(query: str, document_name: str, language: str) -> dict[str, str]:
    """只移除与硬范围相同的前缀，正文年度、主题及否定条件逐字保留。"""
    match = _SCOPE_PREFIX.match(query)
    if match is not None:
        named = match["english"] or match["chinese"]
        if named.casefold() != document_name.casefold():
            raise ValueError("scope_probe_prefix_conflicts_with_hard_document_scope")
        body = query[match.end() :]
        if not body.strip():
            raise ValueError("scope_probe_question_body_missing")
        return {"wrapped": query, "focused": body}
    if not query.strip():
        raise ValueError("scope_probe_question_body_missing")
    prefix = (
        f"仅使用冻结的 {document_name} 报告，"
        if language == "zh"
        else f"Using only the frozen {document_name} report, "
    )
    return {"wrapped": prefix + query, "focused": query}


def apply_scores(bundle: dict, responses: list[Any], item_indexes: list[int]) -> float | None:
    """固定窗口中的每项必须恰有一个本次分值；不能把响应下标当 evidence ID。"""
    if len(responses) != len(item_indexes) or {r.index for r in responses} != set(
        range(len(item_indexes))
    ):
        raise ValueError("scope_probe_response_does_not_cover_fixed_window")
    scored = copy.deepcopy(bundle)
    for item in scored["items"]:
        if item["source_type"] in {"table", "narrative"}:
            item["rerank_score"] = None
    for response in responses:
        scored["items"][item_indexes[response.index]]["rerank_score"] = response.score
    return calibration_score(scored, "rerank")


def delivered_documents(bundle: dict) -> tuple[list[int], list[str]]:
    """交付 ID 是请求内临时 ID；使用已核验原文片段，不冒充数据库切片主键。"""
    indexes, documents = [], []
    for index, item in enumerate(bundle["items"]):
        if item["source_type"] not in {"table", "narrative"}:
            continue
        text = "\n\n".join(f["quote"] for f in item["source_fragments"])
        if not text.strip():
            raise ValueError("scope_probe_delivered_original_text_missing")
        indexes.append(index)
        documents.append(text)
    if not indexes:
        raise ValueError("scope_probe_registered_probability_window_empty")
    return indexes, documents


def frozen_train_rows(run: Path) -> tuple[list[dict], dict]:
    require_registered_run(run)  # 在寻址/读取任何正文前排除其他目录及 Holdout。
    files_raw = (run / "files.sha256.json").read_bytes()
    for name, digest in json.loads(files_raw).items():
        path = (run / name).resolve(strict=True)
        if not path.is_relative_to(run.resolve()) or file_sha(path) != digest:
            raise ValueError("scope_probe_frozen_original_drift")
    inputs = json.loads((run / "inputs.json").read_bytes())
    summary = json.loads((run / "summary.json").read_bytes())
    if (
        summary["status"] != "public_calibration_measured"
        or summary["calls"] != 880
        or inputs["case_denominator"] != 220
        or inputs["score_contract"] != "production_requirement_eligible_scores_v2"
        or not summary["guard"]["before_after_equal"]
    ):
        raise ValueError("scope_probe_registered_batch_incomplete_or_wrong_contract")
    train_count = sum(r["split"] == "train" for r in inputs["cases"]) * len(inputs["paths"])
    # 原采样器固定先完成全部 Train。这里只解析该连续范围，不加载 Dev 标签。
    rows = [
        json.loads((run / "samples" / f"{index:03d}.json").read_bytes())
        for index in range(train_count)
    ]
    if any(r["split"] != "train" for r in rows):
        raise ValueError("scope_probe_train_window_contains_other_split")
    selected = [r for r in rows if r["path"] == "rerank" and r["calibration_applicable"]]
    if any(r["status"] != "executed" or r["support_label"] is None for r in selected):
        raise ValueError("scope_probe_original_train_sample_invalid")
    return selected, {
        "inputs": inputs,
        "files_manifest_sha256": content_sha256(files_raw),
        "train_rows_parsed": len(rows),
        "train_probability_rerank_rows": len(selected),
        "dev_label_rows_parsed": 0,
    }


def build_plan(ctx: Any, rows: list[dict], metadata: dict) -> tuple[list[dict], list[dict]]:
    cases = {r["query_id"]: r for r in metadata["inputs"]["cases"]}
    sources, _ = inventory()
    documents = {
        s.document.source_sha256: (s.document.document_id, s.document.language) for s in sources
    }
    live = ctx.connection.execute("SELECT doc_id,file_hash FROM documents").fetchall()
    actual = {str(r["doc_id"]): documents[r["file_hash"]] for r in live}
    hashes = {str(r["doc_id"]): r["file_hash"] for r in live}
    plans, excluded = [], []
    for row in rows:
        request = cases[row["query_id"]]["request"]
        allowed = request["allowed_doc_ids"]
        if len(allowed) != 1:
            excluded.append({"query_id": row["query_id"], "reason": "multiple_hard_documents"})
            continue
        name, language = actual[allowed[0]]
        original_request = RetrieveRequest.model_validate(request)
        verify_delivery_scope(row["bundle"], original_request, hashes)
        query = retrieval_query(_parse(original_request))
        variants = scope_variants(query, name, language)
        indexes, texts = delivered_documents(row["bundle"])
        plans.append(
            {
                "query_id": row["query_id"],
                "split": "train",
                "support_label": row["support_label"],
                "nominal_positive": row["nominal_positive"],
                "original_score": row["score"],
                "original_model_query": query,
                "variants": variants,
                "original_query_arm": "wrapped" if query == variants["wrapped"] else "focused",
                "wrapped_query_is_derived_variant": query != variants["wrapped"],
                "source_document": name,
                "allowed_doc_ids": allowed,
                "item_indexes": indexes,
                "evidence_ids": [row["bundle"]["items"][i]["evidence_id"] for i in indexes],
                "documents": texts,
                "bundle": row["bundle"],
            }
        )
    return plans, excluded


async def measure(plans: list[dict], output: Path, calibration: Any) -> dict:
    config = ConfigManager()
    c = config.file.rerank
    client = RerankClient(
        base_url=config.rerank_base_url,
        api_key=config.rerank_api_key,
        model=config.rerank_model,
        timeout_s=c.timeout_s,
        max_retries=c.max_retries,
    )
    if not client.configured or client.model != "Qwen/Qwen3-Reranker-8B":
        raise ValueError("scope_probe_original_model_required")
    samples, calls = [], 0
    try:
        for index, plan in enumerate(plans):
            arms = ("wrapped", "focused") if index % 2 == 0 else ("focused", "wrapped")
            sample = {
                k: plan[k]
                for k in ("query_id", "support_label", "original_score", "original_query_arm")
            }
            sample.update(order=list(arms), results={})
            for arm in arms:
                result = {"status": "executed", "score": None}
                try:
                    calls += 1
                    response = await client.rerank(
                        plan["variants"][arm], plan["documents"], top_n=len(plan["documents"])
                    )
                    result["score"] = apply_scores(plan["bundle"], response, plan["item_indexes"])
                    result["items"] = [{"index": r.index, "score": r.score} for r in response]
                except Exception as exc:  # noqa: BLE001 保留失败分母，不输出驱动或鉴权原文
                    result.update(status="measurement_error", error_type=type(exc).__name__)
                sample["results"][arm] = result
            write_new(output / "samples" / f"{index:03d}.json", sample)
            samples.append(sample)
            print(
                json.dumps({"completed_pairs": len(samples), "total_pairs": len(plans)}), flush=True
            )
    finally:
        await client.close()
    fitted = {}
    for arm in ("wrapped", "focused"):
        rows = [
            {
                "query_id": s["query_id"],
                "split": "train",
                "path": "rerank",
                "actual_path": "rerank",
                "support_label": s["support_label"],
                **s["results"][arm],
            }
            for s in samples
        ]
        fitted[arm] = fit_train(rows, calibration)["paths"]["rerank"]
    return {
        "status": "train_fixed_window_scope_probe_measured",
        "model_calls": calls,
        "pairs": len(samples),
        "arm_failures": dict(
            Counter(
                arm
                for s in samples
                for arm in s["results"]
                if s["results"][arm]["status"] != "executed"
            )
        ),
        "train_diagnostic": fitted,
        "original_model": client.model,
        "production_behavior_changed": False,
        "production_thresholds_registered": False,
        "dev_evaluated": False,
        "formal_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-run", "manifest", "binding", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--gates", type=Path, default=ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    )
    args = parser.parse_args()
    identity = engineering_identity()
    gates = load_adopted(args.gates)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        code = archive_source(args.output)
        launcher = ROOT / "scripts/p3_run_rerank_scope_probe.ps1"
        (args.output / "launcher.ps1").write_bytes(launcher.read_bytes())
        launcher_record = {
            "path": launcher.relative_to(ROOT).as_posix(),
            "sha256": file_sha(launcher),
        }
        code.append(launcher_record)
        write_new(args.output / "launcher-index.json", launcher_record)
        policy = archive_policy(args.gates, args.output)
        archive_reviews(args.output)
        rows, metadata = frozen_train_rows(args.source_run)
        with corpus_guard(
            args.manifest,
            args.binding,
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            plans, excluded = build_plan(ctx, rows, metadata)
            write_new(
                args.output / "plan.json",
                {
                    "scope": "train_only_fixed_delivered_window_model_input_ablation",
                    "source_files_manifest_sha256": metadata["files_manifest_sha256"],
                    "train_rows_parsed": metadata["train_rows_parsed"],
                    "train_probability_rerank_rows": metadata["train_probability_rerank_rows"],
                    "dev_label_rows_parsed": 0,
                    "support_labels_from_frozen_window_not_new_gold": True,
                    "full_top100_ranking_or_performance_acceptance": False,
                    "window_text_contract": (
                        "all_verified_delivered_fragments_joined_without_truncation"
                    ),
                    "window_is_original_reranker_chunk_payload": False,
                    "cases": plans,
                    "excluded": excluded,
                    "planned_model_calls": len(plans) * 2,
                    "formal_acceptance": False,
                },
            )
            with observe_client_retries("fintrace.rerank"):
                result = asyncio.run(measure(plans, args.output, gates.calibration))
        reviews = json.loads((args.output / "reviews-index.json").read_bytes())["files"]
        for record in [*code, *policy, *reviews]:
            if file_sha(ROOT / record["path"]) != record["sha256"]:
                raise ValueError("scope_probe_source_or_policy_changed")
        result.update(
            engineering_identity=identity,
            guard=ctx.receipt,
            planned_queries=len(plans),
            excluded_queries=excluded,
            private_holdout_read=False,
        )
        write_new(args.output / "summary.json", result)
        write_new(
            args.output / "files.sha256.json",
            {
                p.relative_to(args.output).as_posix(): file_sha(p)
                for p in sorted(args.output.rglob("*"))
                if p.is_file()
            },
        )
        return 0
    except Exception as exc:  # noqa: BLE001 已有证据保留，错误仅公开类型
        write_new(args.output / "invalid.json", {"error_type": type(exc).__name__, "valid": False})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
