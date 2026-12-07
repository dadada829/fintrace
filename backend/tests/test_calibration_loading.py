"""隔离合成校准数据验证加载与适用范围；不作为真实校准或业务验收成绩。"""

import copy
import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.config.models import RetrievalSection
from app.errors import ConfigError
from app.rag.calibration import (
    COMPOSITE_COVERAGE_POLICY,
    COVERAGE_POLICY,
    CalibrationArtifact,
    load_calibrations,
    runtime_config,
)
from app.rag.evaluation import CalibrationRegistry
from app.rag.hydration import RankingHydration, StructuredHydration
from app.rag.models import ProbeReason, RouteChannel, StructuredOutcome
from tests.conftest import build_app, make_config_file, make_env
from tests.test_p3_retrieve_api import (
    DOC,
    _body,
    _fake_deps,
    _install_stubs,
    _text_outcome,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.export_score_calibration import audit_lexical_receipts, fit, validate


def binding():
    return {
        "model": "fake-rerank",
        "config_ref": {
            "pipeline_sha256": "a" * 64,
            "corpus_sha256": "b" * 64,
            "parser_version": "0.1.0",
            "intent": "text_evidence",
            "route": "text_retrieval",
            "embedding_model": "fake-embedding",
            "embedding_dim": 1024,
            "embedding_provider": "http://isolated.test",
            "rerank_provider": "http://isolated.test",
            "coverage_policy": "selected-quote-coverage-v1",
            "coverage_model": "fake-coverage",
            "coverage_provider": "http://isolated.test",
            "rrf_k": 60,
            "rrf_top_n": 100,
            "rerank_top_n": 10,
            "deliver_top_n": 8,
        },
    }


def rows(split, *, negatives_high=False):
    bound = binding()
    count = 20 if split == "train" else 10
    return [
        {
            "path": "rerank",
            "query_id": f"synthetic-{split}-{label}-{i}",
            "split": split,
            "issuer_group": f"synthetic-{split}",
            "support_label": label,
            "score": 0.9 if label or negatives_high else 0.1,
            "actual_path": "rerank",
            "status": "executed",
            "text_coverage": "complete",
            **bound,
        }
        for label in [0, 1]
        for i in range(count)
    ]


def synthetic_artifact():
    train = fit(
        rows("train"),
        binding(),
        path="rerank",
        dataset_id="isolated-synthetic-unit-fixture",
        source_sha="c" * 64,
    )
    _, artifact = validate(rows("dev"), train, train_sha="d" * 64, dev_sha="e" * 64)
    assert artifact is not None
    return artifact


def write_artifact(tmp_path, payload=None):
    path = tmp_path / "synthetic-calibration.json"
    path.write_text(json.dumps(payload or synthetic_artifact()), encoding="utf-8")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_composite_calibration_loads_without_qualifying_m2(tmp_path):
    payload = synthetic_artifact()
    entry = payload["entries"][0]
    entry["config_ref"]["coverage_policy"] = COMPOSITE_COVERAGE_POLICY
    path, digest = write_artifact(tmp_path, payload)
    registry = load_calibrations(str(path), digest)
    assert registry.lookup("rerank", model=entry["model"], config_ref=entry["config_ref"])
    assert (
        registry.lookup(
            "rerank",
            model=entry["model"],
            config_ref={**entry["config_ref"], "coverage_policy": COVERAGE_POLICY},
        )
        is None
    )


def lexical_binding():
    bound = binding()
    bound["model"] = None
    config = bound["config_ref"]
    for name in (
        "embedding_model",
        "embedding_dim",
        "embedding_provider",
        "rerank_provider",
        "coverage_policy",
        "coverage_model",
        "coverage_provider",
    ):
        del config[name]
    config.update(
        intent="fact_query",
        route="table_fallback",
        retrieval_policy="a-share-table-lexical-rewrite-v1",
    )
    return bound


@pytest.mark.parametrize(
    "policy", ["a-share-table-lexical-rewrite-v1", "a-share-table-lexical-rewrite-native-v3"]
)
def test_table_lexical_artifact_cannot_calibrate_text_or_model_paths(tmp_path, policy):
    bound = lexical_binding()
    config = bound["config_ref"]
    config["retrieval_policy"] = policy
    train_rows, dev_rows = (
        [{**row, **bound, "path": "lexical", "actual_path": "lexical"} for row in rows(split)]
        for split in ("train", "dev")
    )
    train = fit(
        train_rows, bound, path="lexical", dataset_id="synthetic-lexical", source_sha="c" * 64
    )
    _, payload = validate(dev_rows, train, train_sha="d" * 64, dev_sha="e" * 64)
    assert payload is not None
    path, digest = write_artifact(tmp_path, payload)
    registry = load_calibrations(str(path), digest)
    assert registry.lookup("lexical", config_ref=config)
    assert registry.lookup("rerank", model="fake-rerank", config_ref=config) is None
    assert (
        registry.lookup(
            "lexical", config_ref={**config, "intent": "text_evidence", "route": "text_retrieval"}
        )
        is None
    )
    assert (
        registry.lookup(
            "lexical", config_ref={**config, "retrieval_policy": "a-share-table-lexical-v1"}
        )
        is None
    )


def test_lexical_receipt_audit_distinguishes_rejected_rows_from_numeric_scores(tmp_path):
    bound = lexical_binding()
    candidate = {
        "source_type": "table",
        "table_kind": "row",
        "scope": "consolidated",
        "currency": "CNY",
        "channel_scores": {"table_lexical": 11.0},
        "value_source_tier": None,
    }
    evidence = {
        "items": [candidate],
        "ranking": {"scoring_path": "lexical", "config_ref": bound["config_ref"]},
        "constraints": {"allowed_doc_ids": ["one"]},
    }
    path = tmp_path / "receipt.json"
    row = {
        **rows("train")[0],
        **bound,
        "path": "lexical",
        "actual_path": "lexical",
        "score": None,
        "raw_receipt": path.name,
    }

    def write_receipt():
        path.write_text(
            json.dumps(
                {
                    "bindings": [bound["config_ref"]],
                    "status": 200,
                    "response": {"data": {"evidence": evidence}},
                }
            ),
            encoding="utf-8",
        )
        row["raw_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()

    write_receipt()
    checked = audit_lexical_receipts([row], bound, tmp_path)
    assert checked["counts"] == {"only_ranked_score": 1}
    row["score"] = 11.0
    with pytest.raises(ValueError, match="同回执"):
        audit_lexical_receipts([row], bound, tmp_path)

    candidate.update(value_source_tier="table_cell", value="123", scale=1)
    write_receipt()
    checked = audit_lexical_receipts([row], bound, tmp_path)
    assert checked["counts"] == {"registered_score": 1}

    evidence["items"].append({**candidate, "value": "456"})
    write_receipt()
    with pytest.raises(ValueError, match="同回执"):
        audit_lexical_receipts([row], bound, tmp_path)
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="摘要"):
        audit_lexical_receipts([row], bound, tmp_path)


def test_table_rerank_calibration_binds_model_provider_and_table_route(tmp_path):
    bound = binding()
    config = bound["config_ref"]
    config.update(intent="fact_query", route="table_fallback")
    train = fit(
        [{**row, **bound} for row in rows("train")],
        bound,
        path="rerank",
        dataset_id="synthetic-table-rerank",
        source_sha="c" * 64,
    )
    _, artifact = validate(
        [{**row, **bound} for row in rows("dev")], train, train_sha="d" * 64, dev_sha="e" * 64
    )
    assert artifact is not None
    path, digest = write_artifact(tmp_path, artifact)
    registry = load_calibrations(str(path), digest)
    assert registry.lookup("rerank", model=bound["model"], config_ref=config)
    assert registry.lookup("rerank", model="other-rerank", config_ref=config) is None
    assert (
        registry.lookup(
            "rerank", model=bound["model"], config_ref={**config, "rerank_provider": "http://other"}
        )
        is None
    )
    assert (
        registry.lookup(
            "rerank",
            model=bound["model"],
            config_ref={**config, "intent": "text_evidence", "route": "text_retrieval"},
        )
        is None
    )


def test_failed_dev_never_exports_and_cannot_change_train_threshold():
    train = fit(
        rows("train"), binding(), path="rerank", dataset_id="synthetic", source_sha="c" * 64
    )
    before = copy.deepcopy(train)
    report, artifact = validate(
        rows("dev", negatives_high=True), train, train_sha="d" * 64, dev_sha="e" * 64
    )
    assert report["passed"] is False and artifact is None
    assert train == before


def test_incomplete_text_evidence_vetoes_high_relevance_and_remains_in_denominator():
    train = fit(
        rows("train"), binding(), path="rerank", dataset_id="synthetic", source_sha="c" * 64
    )
    dev = rows("dev", negatives_high=True)
    for row in dev:
        if not row["support_label"]:
            row["text_coverage"] = "incomplete"
    report, artifact = validate(dev, train, train_sha="d" * 64, dev_sha="e" * 64)
    assert report["passed"] and artifact is not None
    assert artifact["entries"][0]["validation"]["scored_negative"] == 10
    assert artifact["entries"][0]["validation"]["false_positive"] == 0


@pytest.mark.parametrize("drift", ["issuer", "corpus", "model", "query_id"])
def test_export_rejects_split_overlap_and_identity_drift(drift):
    train = fit(
        rows("train"), binding(), path="rerank", dataset_id="synthetic", source_sha="c" * 64
    )
    dev = copy.deepcopy(rows("dev"))
    if drift == "issuer":
        dev[0]["issuer_group"] = "synthetic-train"
    elif drift == "corpus":
        dev[0]["config_ref"]["corpus_sha256"] = "f" * 64
    elif drift == "model":
        dev[0]["model"] = "other-model"
    else:
        dev[0]["query_id"] = train["query_ids"][0]
    with pytest.raises(ValueError):
        validate(dev, train, train_sha="d" * 64, dev_sha="e" * 64)


@pytest.mark.parametrize(
    "field,value",
    [
        ("false_positive", 1),
        ("true_positive", 7),
        ("failed", 1),
        ("unlabeled", 1),
        ("scored_negative", 9),
    ],
)
def test_loader_rejects_unqualified_validation(tmp_path, field, value):
    artifact = synthetic_artifact()
    artifact["entries"][0]["validation"][field] = value
    path, digest = write_artifact(tmp_path, artifact)
    with pytest.raises(ConfigError):
        load_calibrations(str(path), digest)


def test_missing_binding_and_changed_artifact_are_rejected(tmp_path):
    artifact = synthetic_artifact()
    del artifact["entries"][0]["config_ref"]["corpus_sha256"]
    with pytest.raises(ValueError):
        CalibrationArtifact.model_validate(artifact)
    path, _ = write_artifact(tmp_path)
    with pytest.raises(ConfigError):
        load_calibrations(str(path), "0" * 64)
    with pytest.raises(ValueError):
        RetrievalSection(calibration_file=str(path))


def test_restart_reloads_without_mutating_another_app(tmp_path):
    path, digest = write_artifact(tmp_path)
    config = make_config_file(
        tmp_path,
        retrieval={
            "calibration_file": str(path),
            "calibration_sha256": digest,
        },
    )
    first = build_app(tmp_path, config_file=config)
    with TestClient(first):
        reference = first.state.calibrations.all()[0].ref
        assert digest in reference
    restarted = build_app(tmp_path, config_file=config)
    default = build_app(tmp_path)
    with TestClient(restarted), TestClient(default):
        assert restarted.state.calibrations.all()[0].ref == reference
        assert default.state.calibrations.all() == ()
        assert restarted.state.calibrations is not first.state.calibrations


@pytest.mark.parametrize(
    "drift", [None, "corpus", "model", "pipeline", "parser", "fallback", "intent"]
)
def test_request_uses_only_matching_app_calibration(tmp_path, monkeypatch, drift):
    _install_stubs(monkeypatch, outcome=_text_outcome())
    path, digest = write_artifact(tmp_path)
    registry = load_calibrations(str(path), digest)
    config_ref = binding()["config_ref"]
    if drift == "model":
        entry = registry.all()[0]
        registry = CalibrationRegistry()
        registry.register(replace(entry, model="different-model"))
    if drift == "pipeline":
        config_ref["pipeline_sha256"] = "f" * 64
    if drift == "parser":
        config_ref["parser_version"] = "different-parser"
    if drift == "fallback":
        entry = registry.all()[0]
        registry = CalibrationRegistry()
        registry.register(replace(entry, scoring_path="rrf", model=None))

    async def snapshot(_session):
        return ("f" if drift == "corpus" else "b") * 64

    monkeypatch.setattr(retrieve, "corpus_digest", snapshot)
    monkeypatch.setattr(
        retrieve,
        "_deps",
        lambda _request: replace(
            _fake_deps(),
            calibrations=registry,
            calibration_config=config_ref,
        ),
    )
    # parser_version 来自真实请求，不接受 config_ref 自报的错误版本。
    parser_version = "different-parser" if drift == "parser" else "0.1.0"
    if drift == "parser":
        config_ref["parser_version"] = "0.1.0"
    app = build_app(tmp_path)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/retrieve",
            json=_body(
                query=(
                    "公司治理有什么风险"
                    if drift == "intent"
                    else "Rubrik 如何描述其订阅合同的收入确认政策？请引用年报原文。"
                ),
                manifest={"parser_version": parser_version},
            ),
        )
    data = response.json()["data"]
    assert response.status_code == 200
    if drift is None:
        assert data["sufficiency"] == "sufficient"
        assert digest in data["ranking"]["calibration_ref"]
    else:
        assert data["sufficiency"] == "insufficient"
        assert "score_uncalibrated" in data["reason_codes"]
        assert data["ranking"]["calibration_ref"] is None


@pytest.mark.parametrize("scenario", ["supported", "empty", "conflict"])
def test_loaded_app_registry_reaches_real_request_dependencies(tmp_path, monkeypatch, scenario):
    real_deps = retrieve._deps
    outcome = _text_outcome()
    if scenario == "conflict":
        outcome = StructuredOutcome(RouteChannel.CLARIFY, ProbeReason.CONFLICTING_VALUES)
    _install_stubs(
        monkeypatch,
        outcome=outcome,
        ranking=(
            RankingHydration(items=(), dropped=(), requested=1, refilled=False)
            if scenario == "empty"
            else None
        ),
        structured=StructuredHydration(items=(), dropped=(), requested=0),
    )
    # 使用真实应用加载与 _deps；只替身检索/回查的外部资源，不连接数据库或模型。
    monkeypatch.setattr(retrieve, "_deps", real_deps)

    async def snapshot(_session):
        return "b" * 64

    monkeypatch.setattr(retrieve, "corpus_digest", snapshot)
    config = make_config_file(tmp_path)
    payload = synthetic_artifact()
    payload["entries"][0]["config_ref"].update(
        runtime_config(ConfigManager(make_env(), file_config=config))
    )
    path, digest = write_artifact(tmp_path, payload)
    config = config.model_copy(
        update={
            "retrieval": RetrievalSection(calibration_file=str(path), calibration_sha256=digest)
        }
    )
    app = build_app(tmp_path, config_file=config)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/retrieve",
            json=_body(query="Rubrik 如何描述其订阅合同的收入确认政策？请引用年报原文。"),
        )
    assert response.status_code == 200
    data = response.json()["data"]
    assert (
        data["sufficiency"]
        == {
            "supported": "insufficient",
            "empty": "insufficient",
            "conflict": "conflicting",
        }[scenario]
    )
    if scenario == "supported":
        assert data["ranking"]["calibration_ref"] is None
    else:
        assert data["answer_slots"] == []


async def test_upload_model_dependencies_keep_calibration_context(tmp_path, monkeypatch):
    registry = CalibrationRegistry()
    original = replace(
        _fake_deps(), calibrations=registry, calibration_config=binding()["config_ref"]
    )
    monkeypatch.setattr(retrieve, "_deps", lambda _request: original)

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_exc):
            return False

        async def execute(self, _statement):
            pass

        async def scalar(self, _statement):
            return 0

        def add(self, _record):
            pass

        async def commit(self):
            pass

    class CapturedError(Exception):
        pass

    async def capture(deps, **_kwargs):
        assert deps.calibrations is registry
        assert deps.calibration_config is original.calibration_config
        assert deps.original_source is original.original_source
        raise CapturedError

    monkeypatch.setattr(retrieve, "run_evidence_retrieval", capture)
    app = build_app(tmp_path)
    app.state.ingest = SimpleNamespace(factory=Session)
    request = Request(
        {
            "type": "http",
            "app": app,
            "state": {"product_principal": "isolated-fixture", "allowed_doc_ids": {DOC}},
        }
    )
    body = RetrieveRequest.model_validate(_body(entity_id=str(DOC)))
    with pytest.raises(CapturedError):
        await upload_product.answer(request, body)
