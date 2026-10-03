"""已消费主表的真实模型响应和独立原格回读验收，不消费保留集。"""

import argparse
import asyncio
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import httpx

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / "backend"))
from app.config.models import ConfigFile
from app.config.settings import EnvSettings
from app.facts.extractor import resolve_scopes
from app.facts.llm_extractor import SuggestionBatch, extract_table_llm
from app.ingest.parser import parse_document
from app.llm.client import LLMClient
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p2_annotate_sec_core import original_amount
from scripts.p2_gold_contract import load_manifest
from scripts.p2_original_html import OriginalDOM


class RecordingClient(LLMClient):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.calls: list[dict[str, Any]] = []

    async def structured_completion(self, *, prompt: str, schema: dict[str, Any]) -> str:
        try:
            content = await super().structured_completion(prompt=prompt, schema=schema)
            self.calls.append(
                {
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "schema": schema,
                    "content": content,
                    "status": "returned",
                }
            )
            return content
        except Exception as exc:
            self.calls.append(
                {
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "schema": schema,
                    "error_type": type(exc).__name__,
                    "status": "failed",
                }
            )
            raise


def acceptance_checks(result: dict[str, Any]) -> dict[str, bool]:
    return {
        "model_batches_completed": bool(result["calls"])
        and all(c["status"] == "returned" for c in result["calls"]),
        "every_selected_table_has_grounded_fact": bool(result["tables"])
        and all(t["candidates"] for t in result["tables"]),
        "original_cells_match": all(
            s["match"] for t in result["tables"] for s in t["original_cells"]
        ),
        "production_unchanged": result["unchanged"],
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--table", type=int, action="append")
    args = parser.parse_args()
    frozen_code = fingerprint()
    manifest, gold_hash = load_manifest(root / "backend/tests/fixtures/p2/p2-gold-v1.json")
    document = next(d for d in manifest.documents if d.document_id == "msft-2025")
    if not document.previously_consumed or document.split != "development":
        raise ValueError("仅允许已消费开发报告实测线上通道")
    raw = document.artifact.read(root)
    parsed = parse_document(raw, filename=Path(document.artifact.path).name)
    scopes = resolve_scopes(parsed.tables, parsed.blocks)
    dom = OriginalDOM(raw)
    originals = list(dom.root.iter("table"))
    env = EnvSettings()
    defaults = ConfigFile().llm
    client = RecordingClient(
        base_url=env.llm_base_url or defaults.base_url,
        api_key=env.llm_api_key.get_secret_value() if env.llm_api_key else None,
        model=env.llm_model or defaults.model,
        timeout_s=60,
    )
    output = args.out_dir
    output.mkdir(exist_ok=False)
    results: list[dict[str, Any]] = []
    http_calls: list[dict[str, Any]] = []
    http = await client._http.get()

    async def capture_response(response: httpx.Response) -> None:
        await response.aread()
        body = response.json()
        safe_body = dict(body)
        if "choices" in safe_body:
            safe_body["choices"] = []
            for choice in body["choices"]:
                recorded = {**choice, "message": dict(choice["message"])}
                reasoning = recorded["message"].pop("reasoning_content", None)
                if reasoning is not None:
                    recorded["reasoning_text_length"] = len(reasoning)
                    recorded["reasoning_text_sha256"] = hashlib.sha256(
                        reasoning.encode()
                    ).hexdigest()
                safe_body["choices"].append(recorded)
        http_calls.append(
            {
                "status_code": response.status_code,
                "request": json.loads(response.request.content),
                "response": safe_body,
                "raw_body_sha256": hashlib.sha256(response.content).hexdigest(),
            }
        )

    http.event_hooks["response"].append(capture_response)
    try:
        for ordinal in args.table or (23, 25, 26):
            table = next(t for t in parsed.tables if t.ordinal == ordinal)
            candidates, gaps = await extract_table_llm(
                table, scope=scopes.get(ordinal), client=client
            )
            locations = {at: cell for cell, at in dom.table_locations(originals[ordinal]).items()}
            source_checks = []
            for candidate in candidates:
                if candidate.source_cell is None:
                    raise ValueError("生产候选没有原格坐标")
                expected, proof = original_amount(dom, locations[candidate.source_cell])
                source_checks.append(
                    {
                        "metric": candidate.metric_code,
                        "source_cell": candidate.source_cell,
                        "value": str(candidate.value),
                        "original_value": str(expected),
                        "match": candidate.value == expected,
                        "original_sign_proof": proof,
                    }
                )
            valid_batches = []
            for call in client.calls:
                if call["status"] == "returned":
                    valid_batches.append(
                        len(SuggestionBatch.model_validate_json(call["content"]).suggestions)
                    )
            row = {
                "table_ordinal": ordinal,
                "source_sha256": document.artifact.sha256,
                "scope": scopes.get(ordinal),
                "candidates": [asdict(c) for c in candidates],
                "gaps": [asdict(g) for g in gaps],
                "original_cells": source_checks,
                "returned_batches": valid_batches,
            }
            results.append(row)
            print(
                json.dumps(
                    {
                        "table_ordinal": ordinal,
                        "candidates": len(candidates),
                        "gaps": [asdict(g) for g in gaps],
                        "source_checks": source_checks,
                    },
                    ensure_ascii=False,
                    default=str,
                ),
                flush=True,
            )
    finally:
        await client.close()
    result: dict[str, Any] = {
        "schema_version": "p2-live-llm-grounding-v1",
        "configured": client.configured,
        "model": client.model,
        "production_sha256": frozen_code,
        "unchanged": fingerprint() == frozen_code,
        "manifest_sha256": gold_hash,
        "artifact": document.artifact.model_dump(),
        "calls": client.calls,
        "http_calls": http_calls,
        "tables": results,
        "boundary": (
            "只检查已消费MSFT主表的真实模型响应及确定性原格绑定；"
            "不替代人工金标准或核心业务评分；HTTP记录省略推理文本，"
            "仅保留长度/摘要，不记录鉴权头"
        ),
    }
    result["checks"] = acceptance_checks(result)
    (output / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    failed = sum(c["status"] == "failed" for c in client.calls)
    mismatch = sum(not s["match"] for t in results for s in t["original_cells"])
    print(
        json.dumps(
            {
                "model": client.model,
                "calls": len(client.calls),
                "failed": failed,
                "grounded": sum(len(t["candidates"]) for t in results),
                "source_mismatch": mismatch,
                "unchanged": result["unchanged"],
                "checks": result["checks"],
                "http_results": [
                    {
                        "status": c["status_code"],
                        "usage": c["response"].get("usage"),
                        "finish": [
                            r.get("finish_reason") for r in c["response"].get("choices", [])
                        ],
                        "reasoning_length": [
                            r.get("reasoning_text_length") for r in c["response"].get("choices", [])
                        ],
                    }
                    for c in http_calls
                ],
            },
            ensure_ascii=False,
        )
    )
    return 0 if all(result["checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
