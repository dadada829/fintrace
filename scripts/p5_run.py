"""Register a trusted, reviewed P5 input bundle or create a run using the existing API.

Registration is an operator command against the configured write DB. It never admits
raw browser/model qualifications. It does not start workers, migrate, or call models.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import register_inputs


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    register = sub.add_parser("register")
    register.add_argument("--inputs", type=Path, required=True)
    register.add_argument("--prepared-by", required=True)
    create = sub.add_parser("create")
    create.add_argument("--api-base-url", required=True)
    create.add_argument("--input-sha256", required=True)
    create.add_argument("--request-id", type=UUID, required=True)
    create.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "register":
        if args.inputs.stat().st_size > 1048576:
            raise ValueError("P5 inputs exceed 1 MiB")
        bundle = DiligenceInputs.model_validate_json(args.inputs.read_bytes())
        engine = create_async_engine(EnvSettings().database_url)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                digest = await register_inputs(session, bundle, prepared_by=args.prepared_by)
                await session.commit()
            print(json.dumps({"input_sha256": digest, "model_send_attempts": 0}))
        finally:
            await engine.dispose()
    else:
        limits = json.loads(args.budget.read_text(encoding="utf-8"))
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                args.api_base_url.rstrip("/") + "/api/v1/runs",
                json={
                    "kind": "due_diligence",
                    "diligence": {
                        "input_sha256": args.input_sha256,
                        "create_request_id": str(args.request_id),
                    },
                    "budget_limits": limits,
                },
            )
            response.raise_for_status()
            print(json.dumps(response.json(), ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
