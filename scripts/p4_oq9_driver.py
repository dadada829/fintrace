"""OQ9 进程终止验收的单 run 驱动；只接受 loopback 测试能力与固定协议夹具。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.rag.evaluation import EvidenceBundle, RetrievalHealth, Sufficiency
from app.rag.models import Intent, ProbeReason, RouteChannel
from app.runs import repository
from app.runs.actions import ActionRegistry, NoopAction
from app.runs.retrieval import RetrievalAction, RetrievalManifest
from app.runs.worker import RunWorker


async def fixture_retrieval(deps, *, body, deadline):
    vector = await deps.embedding.embed_query(body.query)
    ranked = await deps.rerank.rerank(body.query, ["OQ9 protocol fixture document"])
    return EvidenceBundle(
        schema_version="evidence-bundle-v1",
        bundle_id=uuid.UUID(int=99),
        query=body.query,
        intent=Intent.TEXT_EVIDENCE,
        route=RouteChannel.TEXT_RETRIEVAL,
        probe_reason=ProbeReason.METRIC_UNKNOWN,
        constraints={},
        requirements=(),
        items=(),
        answer_slots=(),
        sufficiency=Sufficiency.INSUFFICIENT,
        retrieval_health=RetrievalHealth.NORMAL,
        reason_codes=("protocol_fixture_only",),
        gaps=(),
        warnings=(),
        channel_diagnostics=(),
        ranking=None,
        manifest_ref={
            "vector_sha256": hashlib.sha256(json.dumps(vector).encode()).hexdigest(),
            "ranking": [{"index": item.index, "score": item.score} for item in ranked],
        },
    )


async def main() -> None:
    manifest = RetrievalManifest.model_validate_json(
        await asyncio.to_thread(Path(os.environ["OQ9_MANIFEST"]).read_bytes)
    )
    if not manifest.embedding.test_only or not manifest.rerank.test_only:
        raise ValueError("本驱动只允许本地测试供应商")
    write_engine = create_async_engine(
        os.environ["FINTRACE_DATABASE_URL"],
        connect_args={
            "server_settings": {
                "search_path": os.environ["OQ9_WRITE_SCHEMA"] + ",public",
            }
        },
    )
    read_engine = create_async_engine(
        os.environ["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"],
        connect_args={
            "server_settings": {
                "search_path": ",".join(manifest.reader.search_path),
                "default_transaction_read_only": "on",
            }
        },
    )
    writer = async_sessionmaker(write_engine, expire_on_commit=False, autoflush=False)
    reader = async_sessionmaker(read_engine, expire_on_commit=False, autoflush=False)
    action = RetrievalAction(
        manifest,
        reader,
        embedding_api_key="fixture-drop-response"
        if os.environ.get("OQ9_DROP_RESPONSE") == "1"
        else "fixture",
        rerank_api_key="fixture",
        retrieval_function=fixture_retrieval,
    )
    worker = RunWorker(writer, registry=ActionRegistry([NoopAction(), action]))
    run_id = uuid.UUID(os.environ["OQ9_RUN_ID"])
    deadline = time.monotonic() + 180
    try:
        while time.monotonic() < deadline:
            run = await repository.get_run(writer, run_id)
            if run.status.value in {"succeeded", "failed", "canceled"}:
                return
            claim = await repository.claim_run(
                writer, run_id, worker_instance=worker.instance_id, lease_ttl_s=60
            )
            if claim is not None:
                break
            await asyncio.sleep(0.2)
        else:
            raise RuntimeError("OQ9 driver 领取超时")
        await worker.execute_run(run_id, claim[0])
        print(
            json.dumps({"status": (await repository.get_run(writer, run_id)).status.value}),
            flush=True,
        )
    finally:
        await read_engine.dispose()
        await write_engine.dispose()


if __name__ == "__main__":
    Path(os.environ["OQ9_PID_FILE"]).write_text(str(os.getpid()), encoding="ascii")
    asyncio.run(main())
