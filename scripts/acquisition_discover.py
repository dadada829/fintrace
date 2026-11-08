"""ADR-0072 bounded official metadata discovery, without PDF download or database writes.

Run from the repository root with backend/.venv/Scripts/python.exe.
Each output directory is exclusive; use its frozen intent/result when resuming later work.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.acquisition.cninfo import CninfoDiscovery
from app.acquisition.contracts import AcquisitionRequest, SourcePolicy, select_candidate


async def discover(args: argparse.Namespace) -> None:
    request = AcquisitionRequest.model_validate_json(args.request.read_bytes())
    policy = SourcePolicy.model_validate_json(args.policy.read_bytes())
    intent = request.freeze(datetime.now(UTC))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "intent.json").write_text(
        intent.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (args.output / "policy.json").write_text(
        policy.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    async with httpx.AsyncClient(trust_env=False) as client:
        source = CninfoDiscovery(policy, args.output / "metadata", client)
        body = {"status": "interrupted"}
        try:
            issuer = await source.resolve(intent)
            result = await source.search(intent, issuer)
            selected = select_candidate(intent, result)
            body = {
                "version": "acquisition-discovery-result-v1",
                "policy_sha256": policy.sha256,
                "issuer": issuer.model_dump(mode="json"),
                "discovery": result.model_dump(mode="json"),
                "selection": selected.model_dump(mode="json"),
                "document_acquired": False,
            }
        except (httpx.HTTPError, ValueError) as exc:
            body = {"status": "failed", "reason": str(exc)}
            raise
        finally:
            body["http_requests"] = source.http_requests
            body["evidence_refs"] = source.evidence_refs
            (args.output / "result.json").write_text(
                json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    print(
        json.dumps(
            {
                "selection": selected.status,
                "candidate_id": selected.candidate.candidate_id if selected.candidate else None,
                "http_requests": source.http_requests,
                "output": str(args.output),
            },
            ensure_ascii=True,
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(discover(parser.parse_args()))


if __name__ == "__main__":
    main()
