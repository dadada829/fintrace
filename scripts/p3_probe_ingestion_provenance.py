"""用已归档公开实库记录复现摄入误签；驱动替身，不连接或写数据库。"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import io
import json
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts import p3_public_corpus as current
from scripts.p3_gold_contract import content_sha256
from scripts.p3_split_gold import write_new

STATE = ROOT / "docs/implementation/2026-10-11-p3-calc-adapter-fix-evidence/corpus-before.json"
BEFORE = (
    ROOT
    / "docs/implementation/2026-10-11-p3-ingestion-provenance-fix-evidence"
    / "before-runner.snapshot.txt"
)
ORIGINAL = ROOT / "docs/implementation/2026-10-10-p3-public-corpus-evidence/producer.json"


class Result:
    def __init__(self, value: Any) -> None:
        self.value = value

    def fetchone(self) -> Any:
        return self.value

    def fetchall(self) -> Any:
        return self.value


class Reader:
    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def __enter__(self) -> Reader:
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def execute(self, statement: Any) -> Result:
        text = statement if isinstance(statement, str) else statement.as_string()
        if text.startswith("SELECT current_database"):
            return Result(("fintrace_eval", "fintrace_eval_readonly", "on"))
        if "alembic_version" in text:
            return Result([(self.state["revision"],)])
        if text.startswith("SELECT count(*)"):
            return Result((self.state["tables"][text.split('"')[1]]["rows"],))
        return Result(None)


class Session:
    def __init__(self, sources: list[current.PublicSource], state: dict[str, Any]) -> None:
        docs = {d["source_sha256"]: d["doc_id"] for d in state["documents"]}
        self.values = iter(UUID(docs[s.document.source_sha256]) for s in sources)

    async def __aenter__(self) -> Session:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def scalar(self, *args: Any) -> UUID:
        return next(self.values)


def probe(mode: str, output: Path) -> dict[str, Any]:
    state_bytes = STATE.read_bytes()
    if content_sha256(state_bytes) != (
        "440ede4d91eafed59ea8f4f1d80b9fdd67d4cc64d7934d74fd6984d9f7772a7f"
    ):
        raise ValueError("probe_actual_state_changed")
    state = json.loads(state_bytes)
    sources, _ = current.inventory()
    engine = Mock(return_value=types.SimpleNamespace(dispose=AsyncMock()))
    parse = Mock(side_effect=AssertionError("existing_source_must_not_be_reparsed"))
    module = current
    if mode == "before":
        raw = BEFORE.read_bytes()
        if (
            content_sha256(raw)
            != "555ee84b065262f2170cbb6b6a3e6dcd9febd312d340aafaa40e5db9835ed567"
        ):
            raise ValueError("probe_before_code_changed")
        module = types.ModuleType("p3_probe_before")
        module.__file__ = str(ROOT / "scripts/p3_public_corpus.py")
        sys.modules[module.__name__] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)  # noqa: S102 — 摘要固定的本库旧源码。
    output.mkdir(parents=True, exist_ok=False)
    session = Session(sources, state)
    transcript = io.StringIO()
    with (
        patch.object(module, "create_async_engine", engine),
        patch.object(module, "async_sessionmaker", return_value=lambda: session),
        patch.object(module, "snapshot", return_value=state),
        patch.object(module, "parse_document", parse),
        patch.object(module.psycopg, "connect", return_value=Reader(state)),
        contextlib.redirect_stdout(transcript),
    ):
        try:
            result = asyncio.run(module.ingest(output / "attempt"))
            status, reason = result["status"], None
        except current.PublicProductionError as exc:
            status, reason = "rejected_before_writer", exc.code
    recipe_path = output / "attempt/producer.json"
    recipe = json.loads(recipe_path.read_bytes()) if recipe_path.exists() else None
    original = json.loads(ORIGINAL.read_bytes())
    records = [json.loads(p.read_bytes()) for p in (output / "attempt").glob("*-ingest.json")]
    summary = {
        "probe": "actual_public_receipts_with_stubbed_database_adapter",
        "mode": mode,
        "database_connections": 0,
        "database_writes": 0,
        "actual_registered_documents": len(sources),
        "actual_state_sha256": content_sha256(state_bytes),
        "actual_corpus_sha256": state["corpus_sha256"],
        "original_producer": original["code_sha256"],
        "claimed_producer": recipe["code_sha256"] if recipe else None,
        "producer_changed": recipe["code_sha256"] != original["code_sha256"] if recipe else None,
        "writer_open_calls": engine.call_count,
        "parse_calls": parse.call_count,
        "retained": sum(r["status"] == "existing_document_retained" for r in records),
        "returned_status": status,
        "error_code": reason,
        "current_runner_sha256": content_sha256(
            (ROOT / "scripts/p3_public_corpus.py").read_bytes()
        ),
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    (output / "transcript.txt").write_text(transcript.getvalue(), encoding="utf-8", newline="\n")
    write_new(output / "summary.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("before", "after"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(probe(args.mode, args.output), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
