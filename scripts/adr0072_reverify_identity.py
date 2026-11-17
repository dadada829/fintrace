"""Recheck acquired real originals with the frozen identity fix, without parsing or publishing."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.acquisition.contracts import AcquisitionRequest
from app.acquisition.verification import verify_document
from app.config.settings import EnvSettings
from app.db.models.ingest import Document
from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import DATABASE, OUT, PRIVATE, save


async def main(version):
    frozen = json.loads((OUT / f"candidate-roster-v{version}.json").read_bytes())
    if frozen["candidate"] != candidate():
        raise ValueError("Identity candidate changed")
    engine = create_async_engine(make_url(EnvSettings().database_url).set(database=DATABASE))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        results = []
        for case in ("600519", "603598-original", "603598-revision", "v2-603993"):
            work = PRIVATE / case
            state = json.loads((work / "frozen-request.json").read_bytes())
            measured = [json.loads(p.read_bytes()) for p in work.glob("result-*.json")]
            measured = [value for value in measured if value.get("binding")]
            if len(measured) != 1:
                raise ValueError("No unique retained parsed original")
            acquisition = measured[0]
            request = AcquisitionRequest.model_validate(state["request"])
            async with factory() as session:
                await session.execute(text("SET TRANSACTION READ ONLY"))
                document = await session.get(Document, UUID(acquisition["binding"]["doc_id"]))
                result = await verify_document(session, document, request.freeze(request.as_of))
            results.append(
                {
                    "case": case,
                    "doc_id": str(document.doc_id),
                    "file_sha256": document.file_hash,
                    "qualified": result["qualified"],
                    "reasons": result["reasons"],
                    "issuer": result["issuer"],
                    "no_reparse": True,
                    "no_download": True,
                    "no_access_grant_written": True,
                }
            )
        save(
            OUT / f"identity-readback-v{version}.json",
            {"candidate": candidate(), "cases": results},
        )
        print(json.dumps([{k: r[k] for k in ("case", "qualified", "reasons")} for r in results]))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", type=int, default=4)
    asyncio.run(main(parser.parse_args().version))
