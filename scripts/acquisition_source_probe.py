"""Exercise real discovery MCP + internal download against a development source deployment.

Original PDFs/source journal stay under the deployment root. Reusing --output
replays the same frozen calls; this command never treats an unknown call as new.
This is a WP03 development probe, not the P4/P1 or independent G1/G2 gate.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.acquisition.contracts import (
    AcquisitionRequest,
    DiscoveryResult,
    IssuerRecord,
    digest,
    select_candidate,
)
from app.acquisition.http import QualifiedReportDownloader, SourceHTTP, source_client
from app.acquisition.source_store import SourceStore
from app.acquisition.tools import SearchReportsInput, build_tool_registry
from app.mcp.client import McpClientPool


async def probe(args: argparse.Namespace) -> dict:
    store = SourceStore(args.manifest, args.sha256)
    request = AcquisitionRequest.model_validate_json(args.request.read_bytes())
    issuer = IssuerRecord.model_validate(json.loads(args.issuer.read_bytes())["issuer"])
    state_path = args.output / "frozen-call.json"
    if state_path.exists():
        state = json.loads(state_path.read_bytes())
        if state["request_sha256"] != digest(request.model_dump(mode="json")):
            raise ValueError("原探针的获取请求不能修改")
        wire = SearchReportsInput.model_validate(state["input"])
        if wire.source_policy_sha256 != store.manifest.policy.sha256:
            raise ValueError("原探针的来源策略不能修改")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        wire = SearchReportsInput(
            acquisition_id=str(uuid.uuid4()),
            intent=request.freeze(datetime.now(UTC)),
            issuer=issuer,
            source_policy_sha256=store.manifest.policy.sha256,
        )
        call_id = str(uuid.uuid4())
        state = {
            "request_sha256": digest(request.model_dump(mode="json")),
            "input": wire.model_dump(mode="json"),
            "call_id": call_id,
            "fingerprint": digest({"input": wire.model_dump(mode="json"), "call_id": call_id}),
            "metadata_call_id": str(uuid.uuid4()),
        }
        state_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    pool = McpClientPool(
        registry=build_tool_registry(store.manifest.policy),
        command=[
            sys.executable,
            "-m",
            "app.mcp.acquisition_server",
            "--manifest",
            str(store.path),
            "--sha256",
            store.expected_sha256,
        ],
        call_timeout_s=(store.manifest.policy.timeout_s + store.manifest.policy.request_interval_s)
        * store.manifest.policy.max_http_requests
        + 5,
    )
    report = {
        "version": "acquisition-source-probe-v1",
        "acquisition_id": wire.acquisition_id,
        "development_only": True,
        "p1_handoff": False,
        "g1_closed": False,
        "g2_closed": False,
    }
    result_path = args.output / ("result-" + uuid.uuid4().hex + ".json")
    try:
        discovered = await pool.call_tool(
            "search_reports",
            wire.model_dump(mode="json"),
            call_id=state["call_id"],
            request_fingerprint=state["fingerprint"],
        )
        if discovered.is_error or not discovered.structured["ok"]:
            raise ValueError("发现工具明确失败：" + str(discovered.structured["result"]))
        result = DiscoveryResult.model_validate(discovered.structured["result"]["discovery"])
        chosen = select_candidate(wire.intent, result)
        report.update(
            discovery=result.model_dump(mode="json"), selection=chosen.model_dump(mode="json")
        )
        if chosen.status != "selected" or chosen.candidate is None:
            report["status"] = chosen.status
            return report
        candidate = chosen.candidate
        metadata_input = {
            "discovery_fingerprint": state["fingerprint"],
            "candidate_id": candidate.candidate_id,
            "source_record_sha256": candidate.source_record_sha256,
        }
        metadata = await pool.call_tool(
            "get_report_metadata",
            metadata_input,
            call_id=state["metadata_call_id"],
            request_fingerprint=digest(metadata_input),
        )
        if metadata.is_error:
            raise ValueError("原始官方元数据回查未成功")
        report["metadata"] = metadata.structured["result"]
        async with source_client() as client:
            downloader = QualifiedReportDownloader(SourceHTTP(store, client))
            receipt = await downloader.download(
                wire.acquisition_id,
                digest(
                    {
                        "discovery": state["fingerprint"],
                        "candidate": candidate.model_dump(mode="json"),
                    }
                ),
                wire.intent,
                candidate,
            )
            report.update(status="downloaded", receipt=receipt)
    except Exception as exc:
        report.update(status="failed_or_unknown", error_type=type(exc).__name__)
        raise
    finally:
        await pool.close()
        report["source_usage"] = store.usage(wire.acquisition_id)
        report["deployment_id"] = store.manifest.deployment_id
        report["policy_sha256"] = store.manifest.policy.sha256
        report["staging_bytes"] = store.staging_bytes()
        result_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--issuer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    result = asyncio.run(probe(parser.parse_args()))
    print(
        json.dumps(
            {key: result.get(key) for key in ("status", "acquisition_id", "source_usage")},
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
