"""Pause, inspect, or resume synchronous conversation admissions before a writer change."""

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.conversations.admission import drain_status


async def run(url: str, command: str) -> int:
    engine = create_async_engine(url, isolation_level="READ COMMITTED")
    try:
        pause = {"status": None, "pause": True, "resume": False}[command]
        result = await drain_status(async_sessionmaker(engine), pause=pause)
        sys.stdout.write(json.dumps({**asdict(result), "drained": result.drained}) + "\n")
        return int(command == "status" and not result.drained)
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "pause", "resume"))
    command = parser.parse_args().command
    url = os.getenv("FINTRACE_ADR0079_DRAIN_DATABASE_URL")
    if not url:
        parser.error("set FINTRACE_ADR0079_DRAIN_DATABASE_URL for the target cluster")
    try:
        return asyncio.run(run(url, command))
    except (SQLAlchemyError, OSError) as exc:
        parser.exit(2, f"could not {command} conversation admissions ({type(exc).__name__})\n")


if __name__ == "__main__":
    sys.exit(main())
