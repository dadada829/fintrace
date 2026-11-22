"""独立混合候选的通道、语料绑定及失败不发布成绩边界。"""

from __future__ import annotations

import copy
import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.api.routers.retrieve import RetrievalDeps
from app.rag.lexical import LEXICAL_RULE_VERSION, LexicalChannelResult
from app.rag.rrf import NARRATIVE_LEXICAL, RankedCandidate, fuse_channels
from app.rag.vector import EvidenceSpace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_hybrid_rank_candidate as hybrid  # noqa: E402
from scripts.p3_bm25_rank import FORMULA_VERSION, PublicBm25Ranker  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256  # noqa: E402


def frozen_inputs():
    state = SimpleNamespace(active=True)

    def require_active():
        if not state.active:
            raise ValueError("expired_test_context")

    ctx = SimpleNamespace(
        manifest=SimpleNamespace(corpus_sha256="a" * 64), require_active=require_active
    )
    reference = {
        "schema_version": "p3-public-bm25-reference-v1",
        "formula_version": FORMULA_VERSION,
        "corpus_sha256": ctx.manifest.corpus_sha256,
        "rule_version": LEXICAL_RULE_VERSION,
        "private_holdout_read": False,
        "spaces": {s.value: {"n": 1, "stripped": 0, "avgdl": 1.0, "df": {}} for s in EvidenceSpace},
    }
    reference["reference_sha256"] = canonical_sha256(reference)
    frozen = {
        "reference_sha256": reference["reference_sha256"],
        "fit_split": "train",
        "dev_used_for_parameter_selection": False,
        "parameters": {"table": {"k1": 0.6, "b": 0.25}},
    }
    frozen["parameters_sha256"] = canonical_sha256(frozen)
    return ctx, reference, frozen, state


@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_hybrid_dispatch_preserves_scope_limit_and_result(monkeypatch, space):
    ctx, reference, frozen, _ = frozen_inputs()
    candidate = hybrid.HybridLexicalRanker(ctx, reference, frozen)
    calls = []
    expected = LexicalChannelResult(
        "table_lexical" if space is EvidenceSpace.TABLE else "narrative_lexical",
        space,
        (),
        7,
        0,
        LEXICAL_RULE_VERSION,
        "lexical_bm25" if space is EvidenceSpace.TABLE else "lexical_ts_rank",
        True,
        False,
        None,
    )

    async def narrative(session, query, **kwargs):
        calls.append(("narrative", session, query, kwargs))
        return expected

    async def table(self, session, query, **kwargs):
        calls.append(("table", session, query, kwargs))
        return expected

    monkeypatch.setattr(hybrid, "retrieve_lexical_channel", narrative)
    monkeypatch.setattr(PublicBm25Ranker, "__call__", table)
    session = object()
    scope = frozenset({UUID(int=1)})
    result = await candidate(session, "营业收入 2024", allowed_doc_ids=scope, space=space, limit=7)
    assert result is expected
    assert calls == [
        (
            "table" if space is EvidenceSpace.TABLE else "narrative",
            session,
            "营业收入 2024",
            {"allowed_doc_ids": scope, "space": space, "limit": 7},
        )
    ]


async def test_expired_context_rejects_even_narrative():
    ctx, reference, frozen, state = frozen_inputs()
    candidate = hybrid.HybridLexicalRanker(ctx, reference, frozen)
    state.active = False
    with pytest.raises(ValueError, match="expired_test_context"):
        await candidate(None, "x", allowed_doc_ids=[UUID(int=1)], space=EvidenceSpace.NARRATIVE)


@pytest.mark.parametrize(
    "field,value",
    [
        ("corpus_sha256", "b" * 64),
        ("rule_version", "other"),
        ("formula_version", "other"),
        ("private_holdout_read", True),
    ],
)
def test_candidate_rejects_changed_reference_even_if_rehashed(field, value):
    ctx, reference, frozen, _ = frozen_inputs()
    reference[field] = value
    reference["reference_sha256"] = canonical_sha256(
        {k: v for k, v in reference.items() if k != "reference_sha256"}
    )
    frozen["reference_sha256"] = reference["reference_sha256"]
    frozen["parameters_sha256"] = canonical_sha256(
        {k: v for k, v in frozen.items() if k != "parameters_sha256"}
    )
    with pytest.raises(ValueError):
        hybrid.HybridLexicalRanker(ctx, reference, frozen)


@pytest.mark.parametrize(
    "update",
    [
        {"fit_split": "dev"},
        {"dev_used_for_parameter_selection": True},
        {"parameters": {"table": {"k1": 0, "b": 0.25}}},
        {"parameters": {"table": {"k1": 0.6, "b": 1.1}}},
        {"parameters": {"table": {"k1": True, "b": 0.25}}},
    ],
)
def test_candidate_rejects_invalid_or_dev_parameters(update):
    ctx, reference, frozen, _ = frozen_inputs()
    frozen.update(copy.deepcopy(update))
    frozen["parameters_sha256"] = canonical_sha256(
        {k: v for k, v in frozen.items() if k != "parameters_sha256"}
    )
    with pytest.raises(ValueError):
        hybrid.HybridLexicalRanker(ctx, reference, frozen)


def test_tampered_parameter_file_is_rejected():
    _, _, frozen, _ = frozen_inputs()
    frozen["parameters"]["table"]["b"] = 0.5
    with pytest.raises(ValueError, match="hash_changed"):
        hybrid.validate_parameters(frozen)


def test_historical_train_parameters_remain_usable_as_a_frozen_input():
    path = (
        hybrid.ROOT
        / "docs/review/2026-10-12-p3-public-rank-evidence/train-selected-parameters.json"
    )
    hybrid.validate_parameters(json.loads(path.read_bytes()))


def test_after_guard_failure_cannot_publish_intermediate_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(hybrid, "registration", lambda *args: {"candidate_sha256": "a" * 64})

    @contextmanager
    def failing_guard(*args, **kwargs):
        yield SimpleNamespace(receipt=None)
        raise ValueError("live_corpus_or_environment_changed")

    async def intermediate(*args):
        return {"table": {"status": "measured", "candidate": {"macro_recall": 1.0}}}

    monkeypatch.setattr(hybrid, "corpus_guard", failing_guard)
    monkeypatch.setattr(hybrid, "run_lexical", intermediate)
    output = tmp_path / "result"
    args = ["--manifest", "m", "--binding", "b", "--parameters", "p", "--output", str(output)]
    assert hybrid.main([*args, "--lexical-only"]) == 2
    report = json.loads((output / "report.json").read_bytes())
    assert report["status"] == "blocked"
    assert report["channels"]["table"]["status"] == "not_run"
    assert report["chains"]["normal"]["status"] == "not_run"
    assert report["model_calls"] == 0 and report["formal_promotion"] is False
    assert report["baseline_default_unchanged"] is True
    with pytest.raises(FileExistsError):
        hybrid.main(args)


def test_preparation_never_opens_guard_or_models(tmp_path, monkeypatch):
    monkeypatch.setattr(hybrid, "registration", lambda *args: {"candidate_sha256": "a" * 64})

    def forbidden(*args, **kwargs):
        pytest.fail("prepare must not open guard or model dependencies")

    monkeypatch.setattr(hybrid, "corpus_guard", forbidden)
    monkeypatch.setattr(hybrid, "PublicRankEnvironment", forbidden)
    output = tmp_path / "prepared"
    assert (
        hybrid.main(
            [
                "--manifest",
                "m",
                "--binding",
                "b",
                "--parameters",
                "p",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    report = json.loads((output / "report.json").read_bytes())
    assert report["status"] == "prepared"
    assert report["chains"]["rerank_failed"]["status"] == "not_run"
    assert report["calibration"]["probabilistic_sufficiency_without_calibration"] == "insufficient"


async def test_failure_scenario_uses_real_rrf_fallback_without_calling_original_client():
    class MustNotBeCalled:
        async def rerank(self, *args, **kwargs):
            pytest.fail("failure injection must not send a real rerank request")

    original = hybrid.router._run_rerank
    rrf = fuse_channels(
        {
            NARRATIVE_LEXICAL: [
                RankedCandidate(UUID(int=i), f"text{i}", 1.0 / i, NARRATIVE_LEXICAL)
                for i in range(1, 21)
            ]
        }
    )
    deps = RetrievalDeps(None, MustNotBeCalled(), None)
    with hybrid.observe_candidate(None, scenario="rerank_failed"):
        result = await hybrid.router._run_rerank(deps, rrf, "q", deadline=time.monotonic() + 2)
    assert result.chain.degraded is True
    assert result.chain.reason_code == "rerank_timeout"
    assert result.chain.scoring_source == "rrf"
    assert [r.chunk_id for r in result.chain.effective_top] == [
        r.chunk_id for r in rrf.candidates[:10]
    ]
    assert list(result.chain.delivered_ids) == [r.chunk_id for r in rrf.candidates[:8]]
    assert hybrid.router._run_rerank is original


@pytest.mark.parametrize("scenario", ["normal", "rerank_failed"])
def test_candidate_observer_restores_functions_on_error(scenario):
    from app.rag import fanout

    lexical = fanout.retrieve_lexical_channel
    rerank = hybrid.router._run_rerank
    override = object()
    with pytest.raises(RuntimeError), hybrid.observe_candidate(override, scenario=scenario):
        assert fanout.retrieve_lexical_channel is override
        raise RuntimeError("stop candidate")
    assert fanout.retrieve_lexical_channel is lexical
    assert hybrid.router._run_rerank is rerank


def test_candidate_rejects_old_calibrations_without_modifying_registry(monkeypatch):
    registry = SimpleNamespace(all=lambda: (object(),))
    monkeypatch.setattr(hybrid, "DEFAULT_CALIBRATIONS", registry)
    with pytest.raises(ValueError, match="separate_calibration"), hybrid.observe_candidate(None):
        pytest.fail("old calibration must not be reused")
    assert hybrid.DEFAULT_CALIBRATIONS is registry


async def test_chain_reports_keep_failure_denominator_and_separate_scenarios(tmp_path, monkeypatch):
    cases = [
        SimpleNamespace(gold_id="ranked", split="dev"),
        SimpleNamespace(gold_id="structured", split="dev"),
    ]
    env = SimpleNamespace(
        gold=SimpleNamespace(cases=cases),
        config=SimpleNamespace(file=SimpleNamespace(http=SimpleNamespace(request_timeout_s=1))),
    )

    async def failed(env, deps, case, deadline):
        return {
            "gold_id": case.gold_id,
            "status": "execution_error",
            "elapsed_ms": 1.0,
            "durations_ms": {},
        }, None

    async def scored(env, case, row, outcome):
        if case.gold_id == "structured":
            return {"applicable": False}
        metric = {
            "complete": False,
            "recall": 0.0,
            "mrr": 0.0,
            "ndcg": 0.0,
            "annotation_or_coverage_failure": False,
        }
        return {
            "applicable": True,
            **dict.fromkeys(
                ("L1_narrative40", "L1_table30", "L2_rrf100", "L3_rerank10", "L4_delivered8"),
                metric,
            ),
        }

    monkeypatch.setattr(hybrid, "execute", failed)
    monkeypatch.setattr(hybrid, "score_layers", scored)
    report = await hybrid.compare_chains(env, object(), object(), tmp_path)
    assert set(report) == {"normal", "rerank_failed"}
    for scenario in report.values():
        assert scenario["status"] == "measured_pending_after_guard"
        for arm in scenario["arms"].values():
            assert arm["timing"]["requests"] == 2 and arm["timing"]["failed"] == 2
            assert arm["layers"]["L4_delivered8"]["cases"] == 1
            assert arm["layers"]["L4_delivered8"]["complete"] == 0
