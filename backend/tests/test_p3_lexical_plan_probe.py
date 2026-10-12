"""只读计划探针的输入与身份防线；真实公开请求来自已封存归档。"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_lexical_plan_probe as probe  # noqa: E402
from scripts.p3_gold_contract import content_sha256  # noqa: E402

EVIDENCE = probe.ROOT / "docs/review/2026-10-12-p3-public-rank-evidence"


@pytest.fixture
def actual_inputs(tmp_path):
    # 按索引逐字恢复实际公开请求和 Gold，不用合成问题代替真实历史输入。
    for index_name, prefix in (
        ("public-inputs-index.json", "binding/"),
        ("raw-index.json", "ts_rank/queries/"),
    ):
        index = json.loads((EVIDENCE / index_name).read_bytes())
        for row in index["source_files"]:
            if not row["path"].startswith(prefix):
                continue
            body = bytearray()
            for part in sorted(row["segments"], key=lambda p: p["offset"]):
                assert len(body) == part["offset"]
                with zipfile.ZipFile(EVIDENCE / part["archive"]) as archive:
                    data = archive.read(part["member"])
                assert len(data) == part["length"]
                body.extend(data)
            assert len(body) == row["size"]
            assert content_sha256(bytes(body)) == row["sha256"]
            target = tmp_path / row["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
    return tmp_path / "ts_rank/queries", tmp_path / "binding"


def test_actual_60_dev_requests_produce_84_scoped_lexical_inputs(actual_inputs):
    queries = probe.load_queries(*actual_inputs)
    assert len(queries) == 84
    assert len({q["gold_id"] for q in queries}) == 42
    assert {q["space"] for q in queries} == {"narrative", "table"}
    worst = max((q for q in queries if q["space"] == "narrative"), key=lambda q: q["historical_ms"])
    assert worst["gold_id"] == "public160-diagnostic-jpm-2025-cfo_operating-2025-12-31"
    assert all(q["docs"] and q["query"] for q in queries)


def test_missing_historical_request_is_rejected(actual_inputs):
    queries, binding = actual_inputs
    next(queries.glob("*.json")).unlink()
    with pytest.raises(ValueError, match="requires_exact_public_dev_request_set"):
        probe.load_queries(queries, binding)


def test_duplicate_request_does_not_replace_a_missing_dev_case(actual_inputs):
    queries, binding = actual_inputs
    paths = sorted(queries.glob("*.json"))
    paths[1].write_bytes(paths[0].read_bytes())
    with pytest.raises(ValueError, match="requires_exact_public_dev_request_set"):
        probe.load_queries(queries, binding)


@pytest.mark.parametrize(
    "identity", ["wyh\\wyh30", "wyh\\Administrator", "fintrace-engineering-fake"]
)
def test_owner_or_similar_account_name_cannot_run_real_probe(monkeypatch, identity):
    monkeypatch.setattr(probe, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(probe.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=identity))
    with pytest.raises(PermissionError, match="requires_fintrace_engineering_identity"):
        probe.engineering_identity()


def test_engineering_account_is_read_from_system_token(monkeypatch):
    monkeypatch.setattr(probe, "os", SimpleNamespace(name="nt"))

    def run(command, **kwargs):
        assert command == ["C:/Windows/System32/whoami.exe"]
        assert kwargs["check"] and kwargs["timeout"] == 10
        return SimpleNamespace(stdout="WYH\\fintrace-engineering\r\n")

    monkeypatch.setattr(probe.subprocess, "run", run)
    assert probe.engineering_identity() == "WYH\\fintrace-engineering"
