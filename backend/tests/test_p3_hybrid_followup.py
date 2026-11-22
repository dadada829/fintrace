"""用真实公开 Dev 归档约束分项分母、同轮输入完整性及零模型准备。"""

from __future__ import annotations

import copy
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_hybrid_followup as followup  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256  # noqa: E402

EVIDENCE = followup.ROOT / "docs/evaluation/p3/hybrid-lexical-isolated-environment-v2"
GOLD = followup.ROOT / "docs/evaluation/p3/public-live-binding-v1/gold.json"


def public_cases():
    return [
        SimpleNamespace(
            gold_id=c["gold_id"],
            split=c["split"],
            query=c["query"],
            evidence_groups=[SimpleNamespace(**g) for g in c["evidence_groups"]],
        )
        for c in json.loads(GOLD.read_bytes())["cases"]
    ]


def saved_rows():
    return {p.stem: json.loads(p.read_bytes()) for p in (EVIDENCE / "queries").glob("*.json")}


def test_real_dev_stratification_separates_populations_and_keeps_cross_channel_hits():
    result = followup.stratify(public_cases(), saved_rows())
    assert result["narrative"]["cases"] == 27
    assert result["table"]["cases"] == 15
    body = result["narrative"]["channels"]["narrative"]
    table = result["table"]["channels"]["table"]
    assert body["baseline"]["complete_cases"] == body["candidate"]["complete_cases"] == 24
    assert body["paired"]["order_changed"] == 0
    assert table["baseline"]["complete_cases"] == table["candidate"]["complete_cases"] == 15
    assert table["candidate"]["macro_mrr"] == table["candidate"]["macro_ndcg"] == 1
    assert table["paired"]["mrr"]["regressed"] == 0
    assert result["narrative"]["channels"]["table"]["candidate"]["complete_cases"] == 3


@pytest.mark.parametrize("change", ["missing", "wrong_group_count", "wrong_gold_id"])
def test_real_query_evidence_cannot_silently_drop_or_rebind_a_case(change):
    rows = saved_rows()
    identifier = sorted(rows)[0]
    if change == "missing":
        rows.pop(identifier)
    elif change == "wrong_group_count":
        rows[identifier]["metrics"]["baseline"]["narrative"]["group_total"] += 1
    else:
        rows[identifier]["gold_id"] = "different_case"
    with pytest.raises(ValueError):
        followup.stratify(public_cases(), rows)


def test_future_mixed_space_case_requires_rescoring_instead_of_reusing_whole_case_metrics():
    cases = public_cases()
    narrative = next(
        c for c in cases if c.split == "dev" and c.evidence_groups[0].space == "narrative"
    )
    table = next(c for c in cases if c.split == "dev" and c.evidence_groups[0].space == "table")
    narrative.evidence_groups.append(copy.deepcopy(table.evidence_groups[0]))
    with pytest.raises(ValueError, match="requires_group_rescoring"):
        followup.stratify(cases, saved_rows())


def test_current_archive_index_passes_and_tampered_file_fails(tmp_path):
    assert "guard/after.json" in followup.verified_files(EVIDENCE)
    path = tmp_path / "sample.json"
    path.write_bytes((EVIDENCE / "report.json").read_bytes())
    index = {
        "files": [
            {"path": path.name, "sha256": followup.file_sha(path), "bytes": path.stat().st_size}
        ]
    }
    (tmp_path / "files.sha256.json").write_text(json.dumps(index))
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        followup.verified_files(tmp_path)


@pytest.mark.parametrize("name", ["../report.json", "C:/outside.json", "dir\\outside.json"])
def test_index_rejects_paths_outside_the_archive(tmp_path, name):
    (tmp_path / "files.sha256.json").write_text(json.dumps({"files": [{"path": name}]}))
    with pytest.raises(ValueError, match="path_invalid"):
        followup.verified_files(tmp_path)


def fake_environment():
    case = next(
        c for c in public_cases() if c.split == "dev" and c.evidence_groups[0].space == "narrative"
    )
    second = copy.deepcopy(case)
    second.gold_id += "-duplicate-query-for-cache-test"
    config = SimpleNamespace(
        embedding_model="BAAI/bge-m3",
        rerank_model="Qwen/Qwen3-Reranker-8B",
        embedding_base_url="https://example.invalid/v1",
        rerank_base_url="https://example.invalid/v1",
        file=SimpleNamespace(embedding=SimpleNamespace(dim=1024)),
    )
    return SimpleNamespace(
        gold=SimpleNamespace(cases=[case, second]),
        config=config,
        request=lambda c: RetrieveRequest(
            query=c.query,
            allowed_doc_ids=[UUID(int=1)],
            manifest=RetrieveManifest(parser_version="fixture-public-parser"),
        ),
    )


def test_preflight_deduplicates_exact_embedding_bodies_and_never_creates_clients():
    env = fake_environment()
    env.model_dependencies = lambda: pytest.fail("preflight must not create model clients")
    candidate = {"candidate_sha256": "a" * 64, "corpus_sha256": "b" * 64}
    plan = followup.prepare_requests(env, candidate)
    assert plan["dev_cases"] == plan["ranked_dev_cases"] == 2
    assert len(plan["embedding_requests"]) == plan["budget"]["embedding"]["max_logical_calls"] == 1
    frozen = plan["embedding_requests"][0]
    assert frozen["request_sha256"] == canonical_sha256(frozen["body"])
    assert len(frozen["case_ids"]) == 2
    assert plan["budget"]["normal_rerank"]["max_logical_calls"] == 4
    assert plan["budget"]["rerank_failed"]["rerank_calls"] == 0
    assert plan["model_calls_executed"] == 0
    assert plan["budget"]["authorized_to_execute"] is False
    assert plan["budget"]["total_fee_cap"] is None


def test_after_guard_failure_publishes_no_valid_request_or_budget_packet(tmp_path, monkeypatch):
    monkeypatch.setattr(followup, "registration", lambda *a: {"candidate_sha256": "a" * 64})

    @contextmanager
    def fail_after(*args, **kwargs):
        yield SimpleNamespace(receipt=None)
        raise ValueError("live_corpus_or_environment_changed")

    class Environment:
        async def close(self):
            pass

    monkeypatch.setattr(followup, "corpus_guard", fail_after)
    monkeypatch.setattr(followup, "PublicRankEnvironment", lambda *args: Environment())
    monkeypatch.setattr(
        followup, "prepare_requests", lambda *a: {"status": "prepared_pending_model_budget"}
    )
    output = tmp_path / "run"
    args = [
        "prepare-chains",
        "--manifest",
        "m",
        "--binding",
        "b",
        "--parameters",
        "p",
        "--output",
        str(output),
    ]
    assert followup.main(args) == 2
    report = json.loads((output / "report.json").read_bytes())
    assert report["status"] == "blocked"
    assert "budget" not in report
    assert "requests" not in report
    with pytest.raises(FileExistsError):
        followup.main(args)
