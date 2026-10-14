"""原件补齐遇到错库语料/原件漂移，必须在提交任务前停止。"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_public_original_replay as probe


@pytest.mark.parametrize("fault", ["population", "source_hash"])
async def test_replay_refuses_before_first_write_and_closes_resources(tmp_path, monkeypatch, fault):
    sources = [SimpleNamespace(document=SimpleNamespace(source_sha256=str(i))) for i in range(3)]
    monkeypatch.setattr(probe, "inventory", lambda: (sources, None))
    docs = [SimpleNamespace(file_hash=str(i), doc_id=UUID(int=i + 1)) for i in range(3)]
    if fault == "population":
        docs.pop()

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def execute(self, stmt):
            return SimpleNamespace(all=lambda: docs)

    engine = SimpleNamespace(dispose=AsyncMock())
    embedding = SimpleNamespace(close=AsyncMock())
    runtime = SimpleNamespace(close=AsyncMock())
    submit = AsyncMock()
    monkeypatch.setattr(probe, "runtime_dsn", lambda role: "registered_writer")
    monkeypatch.setattr(probe, "create_async_engine", lambda *a, **kw: engine)
    monkeypatch.setattr(probe, "async_sessionmaker", lambda *a, **kw: Session)
    monkeypatch.setattr(probe, "EmbeddingClient", lambda **kw: embedding)
    monkeypatch.setattr(probe, "IngestRuntime", lambda *a, **kw: runtime)
    monkeypatch.setattr(probe, "submit_job", submit)

    def verify(source):
        if source is sources[-1]:
            raise ValueError("source_bytes_drift")
        return b"verified"

    monkeypatch.setattr(probe, "verified_bytes", verify)
    with pytest.raises(
        ValueError, match="population_changed" if fault == "population" else "source_bytes_drift"
    ):
        await probe.replay(tmp_path)
    submit.assert_not_awaited()
    runtime.close.assert_awaited_once()
    embedding.close.assert_awaited_once()
    engine.dispose.assert_awaited_once()


def test_parser_cannot_reparse_or_mutate_registered_documents():
    with pytest.raises(ValueError, match="must_reuse_existing_document"):
        probe.refuse_parse(b"source", filename="source.pdf")
