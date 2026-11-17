"""准备交付契约的工程测试；合成规则输出不赋予材料或模式真实准入资格。"""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.config.models import ConfigFile, PreparationSection
from app.diligence.contracts import RuleOutcome
from app.errors import RunStateConflictError
from app.preparation import mode
from app.preparation.catalog import (
    Candidate,
    Catalog,
    FileRef,
    ProductionRef,
    SourceEnvironmentSpec,
    SourceRegistration,
    document_ids,
    validate_candidate_documents,
)
from app.preparation.contracts import ConfirmRequest, PreparationRequest, StartRequest
from app.preparation.repository import check_fence
from app.preparation.runtime import PreparationRuntime
from app.rules.engine import evaluate_rules
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import EnvironmentBinding
from tests.test_p5_business import inputs


def engineering_results(monkeypatch, *, missing=None, risk=None):
    bundle = inputs()
    original = evaluate_rules(bundle)[0]
    target = date(2025, 9, 27)
    results = []
    for code in mode.REQUIRED:
        kind = "duration" if code in ("R04", "R06") else "point_in_time"
        period = next(
            p for p in bundle.target.snapshot.analysis.periods if p.kind == kind and p.end == target
        )
        results.append(
            original.model_copy(
                update={
                    "code": code,
                    "period": period,
                    "outcome": RuleOutcome.UNASSESSED
                    if code == missing
                    else RuleOutcome.TRIGGERED
                    if code == risk
                    else RuleOutcome.CLEAR,
                    "reason": "missing_input" if code == missing else None,
                }
            )
        )
    # 比较期的规则未评估不能阻断目标期完整结果。
    results.append(
        original.model_copy(
            update={
                "period": original.period.model_copy(update={"end": date(2020, 9, 27)}),
                "outcome": RuleOutcome.UNASSESSED,
                "reason": "missing_input",
            }
        )
    )
    monkeypatch.setattr(mode, "evaluate_rules", lambda _: tuple(results))
    return bundle.model_copy(update={"schema_version": mode.SCHEMA}), target


def test_real_archived_input_remains_incomplete_without_inventing_policy():
    result = mode.coverage(inputs(), date(2025, 9, 27))
    assert not result["deliverable"]
    assert len(result["required"]) == 6
    assert any(item["code"] == "R06" and not item["deliverable"] for item in result["required"])
    assert any(item["code"] == "R09" and not item["deliverable"] for item in result["required"])


@pytest.mark.parametrize("missing", mode.REQUIRED)
def test_each_required_target_rule_blocks(monkeypatch, missing):
    bundle, end = engineering_results(monkeypatch, missing=missing)
    result = mode.coverage(bundle, end)
    assert not result["deliverable"]
    assert [i["code"] for i in result["required"] if not i["deliverable"]] == [missing]


@pytest.mark.parametrize("risk", mode.REQUIRED)
def test_risk_observation_is_deliverable_and_history_does_not_block(monkeypatch, risk):
    bundle, end = engineering_results(monkeypatch, risk=risk)
    result = mode.coverage(bundle, end)
    assert result["deliverable"]
    assert result["other_results"][0]["outcome"] == "unassessed"
    assert result["input_gaps"] == [g.model_dump(mode="json") for g in bundle.target.snapshot.gaps]


def test_v2_cannot_gain_mode_admission_from_complete_rule_outputs(monkeypatch):
    bundle, end = engineering_results(monkeypatch)
    assert not mode.coverage(
        bundle.model_copy(update={"schema_version": "p5-diligence-inputs-v2"}), end
    )["deliverable"]


def test_request_normalizes_equal_cutoff_offsets_and_freezes_omission():
    key = uuid4()
    a = PreparationRequest(
        request_id=key, issuer="sec-cik:320193", fiscal_year=2025, as_of="2026-11-16T08:00:00+08:00"
    )
    b = a.model_copy(update={"as_of": datetime(2026, 11, 16, tzinfo=UTC)})
    assert a.user_intent() == b.user_intent()
    omitted = PreparationRequest(request_id=key, issuer="sec-cik:320193", fiscal_year=2025)
    assert omitted.user_intent()["as_of"] is None


@pytest.mark.parametrize(
    "extra",
    [
        {"owner": "other"},
        {"input_sha256": "0" * 64},
        {"allowed_doc_ids": []},
        {"policy": {}},
        {"grant": True},
    ],
)
def test_client_cannot_supply_identity_or_qualification(extra):
    with pytest.raises(ValidationError):
        PreparationRequest.model_validate(
            {"request_id": str(uuid4()), "issuer": "sec-cik:320193", "fiscal_year": 2025, **extra}
        )


def test_confirmation_cannot_ignore_conflict_or_omit_bound_digest():
    with pytest.raises(ValidationError):
        ConfirmRequest(revision=1, item_id="ignore_conflict", evidence_sha256="0" * 64)
    with pytest.raises(ValidationError):
        ConfirmRequest(revision=1, item_id="document_selection")


def test_confirmation_requires_evidence_revision_index_only_for_supplemental_evidence():
    with pytest.raises(ValidationError):
        ConfirmRequest(revision=1, item_id="evidence_revision", evidence_sha256="0" * 64)
    with pytest.raises(ValidationError):
        ConfirmRequest(
            revision=1,
            item_id="authorization",
            evidence_sha256="0" * 64,
            evidence_revision=1,
        )


def test_supplemental_revision_requires_sequential_index_and_registered_review_receipt():
    template = inputs()
    revision = template.evidence_revisions[0]
    from app.diligence.inputs import EvidenceRevision

    template = template.model_copy(
        update={"evidence_revisions": (revision, EvidenceRevision(revision=1))}
    )
    material = SimpleNamespace(template=template)
    with pytest.raises(RunStateConflictError, match="顺序"):
        PreparationRuntime.supplemental_inputs(
            material, next_index=1, expected_sha256="0" * 64, active_count=0
        )
    with pytest.raises(ValueError, match="审核回执"):
        PreparationRuntime.supplemental_inputs(
            material,
            next_index=1,
            expected_sha256=canonical_args_sha256(
                template.evidence_revisions[1].model_dump(mode="json")
            ),
            active_count=1,
        )


def test_acquisition_subtask_key_is_stable_and_candidate_confirmation_is_explicit():
    preparation_id = uuid4()
    first = PreparationRuntime.acquisition_request_id(preparation_id)
    assert first == PreparationRuntime.acquisition_request_id(preparation_id)
    request = PreparationRequest(request_id=first, issuer="cn-sse:600000", fiscal_year=2025)
    assert request.user_intent()["issuer"] == "cn-sse:600000"
    confirmation = ConfirmRequest(
        revision=2,
        item_id="acquisition_candidate",
        candidate_id="report-revision-a",
        evidence_sha256="a" * 64,
    )
    assert confirmation.item_id == "acquisition_candidate"


def test_start_budget_uses_existing_parser_and_forbids_input_replacement():
    body = StartRequest(revision=2, budget_limits={"tokens": 0, "tool_calls": "0", "replans": 1})
    assert body.budget_limits == {"tokens": "0", "tool_calls": "0", "replans": "1"}
    with pytest.raises(ValidationError):
        StartRequest(revision=2, budget_limits=body.budget_limits, input_sha256="0" * 64)


@pytest.mark.parametrize(
    "change",
    [
        {"generation": 2},
        {"revision": 2},
        {"status": "ready"},
        {"lease_until": None},
        {"lease_until": datetime.now(UTC) - timedelta(seconds=1)},
    ],
)
def test_expired_or_replaced_worker_cannot_commit(change):
    now = datetime.now(UTC)
    claimed = SimpleNamespace(generation=1, revision=1)
    task = SimpleNamespace(
        generation=1, revision=1, status="running", lease_until=now + timedelta(seconds=60)
    )
    task.__dict__.update(change)
    with pytest.raises(RunStateConflictError):
        check_fence(task, claimed, now)


def test_unexpired_matching_worker_can_commit():
    now = datetime.now(UTC)
    task = SimpleNamespace(
        generation=1, revision=1, status="running", lease_until=now + timedelta(seconds=60)
    )
    check_fence(task, task, now)


def test_default_off_and_enabled_configuration_requires_dependencies():
    assert not ConfigFile().preparation.enabled
    assert not ConfigFile().preparation.automatic_acquisition_enabled
    assert not ConfigFile().preparation.automatic_fact_production_enabled
    assert Catalog().candidates == ()
    with pytest.raises(ValidationError):
        PreparationSection(enabled=True)
    with pytest.raises(ValidationError):
        ConfigFile(
            preparation={"enabled": True, "catalog_file": "closed.json", "catalog_sha256": "0" * 64}
        )
    with pytest.raises(ValidationError, match="获取运行时"):
        ConfigFile(preparation={"automatic_acquisition_enabled": True})
    with pytest.raises(ValidationError, match="清单与签名公钥须同时登记"):
        PreparationSection(handoff_manifest_file="handoffs.jsonl")
    with pytest.raises(ValidationError, match="必须为 32 字节"):
        PreparationSection(
            handoff_manifest_file="handoffs.jsonl",
            handoff_public_key_b64="AA==",
        )


def test_all_target_peer_profile_and_retrieval_documents_need_visibility():
    docs = [uuid4() for _ in range(4)]
    value = {
        "target": {"doc_id": str(docs[0])},
        "peers": [{"source": {"doc_id": str(docs[1])}}],
        "profile": {"doc_id": str(docs[2])},
        "query": {"allowed_doc_ids": [str(docs[3])]},
    }
    assert document_ids(value) == frozenset(docs)


def _source_binding():
    return EnvironmentBinding(
        purpose="p4-retrieval-readonly",
        host="readonly.example",
        port=5432,
        database="fintrace_readonly",
        role="fintrace_reader",
        schema_name="public",
        search_path=["public"],
        forbidden_databases=["fintrace"],
        schema_sha256="a" * 64,
        tables={"documents": "b" * 64},
        migration_revisions=["20261116_1200"],
    )


def test_source_registration_requires_all_bindings_to_resolve():
    with pytest.raises(ValidationError, match="快照绑定"):
        SourceRegistration(environments=(), snapshot_binding="a" * 64)


def test_candidate_binds_each_snapshot_document_to_job_and_parser_version():
    bundle = inputs().model_copy(update={"schema_version": mode.SCHEMA})
    docs = {doc.doc_id: doc for doc in bundle.target.snapshot.analysis.documents}
    binding = _source_binding()
    sources = SourceRegistration(
        environments=(
            SourceEnvironmentSpec(
                binding=binding,
                dsn_env="ADR0074_READONLY_DSN",
                parser_versions={doc_id: doc.parser_version for doc_id, doc in docs.items()},
            ),
        ),
        snapshot_binding=binding.fingerprint,
    )
    candidate = Candidate(
        candidate_id="engineering-candidate",
        issuer="sec-cik:320193",
        subject_name="Apple Inc.",
        fiscal_year=2025,
        target_end=date(2025, 9, 27),
        available_at=datetime(2026, 1, 1, tzinfo=UTC),
        inputs=FileRef(path="inputs.json", sha256="c" * 64),
        sources=sources,
        production_jobs={
            doc_id: ProductionRef(
                job_id=uuid4(), producer_version="facts-v1", producer_sha256="d" * 64
            )
            for doc_id in docs
        },
    )
    validate_candidate_documents(candidate, bundle)
    with pytest.raises(ValueError, match="一一对应"):
        validate_candidate_documents(candidate.model_copy(update={"production_jobs": {}}), bundle)
    with pytest.raises(ValueError, match="解析版本"):
        validate_candidate_documents(
            candidate.model_copy(
                update={
                    "sources": sources.model_copy(
                        update={
                            "environments": (
                                SourceEnvironmentSpec(
                                    binding=binding,
                                    dsn_env="ADR0074_READONLY_DSN",
                                    parser_versions=dict.fromkeys(docs, "stale"),
                                ),
                            )
                        }
                    )
                }
            ),
            bundle,
        )


def test_source_file_change_never_uses_stale_cached_evidence(tmp_path):
    import hashlib

    path = tmp_path / "source.json"
    path.write_bytes(b"original")
    ref = FileRef(path=path.name, sha256=hashlib.sha256(b"original").hexdigest())
    assert ref.read(tmp_path) == b"original"
    path.write_bytes(b"replacement")
    with pytest.raises(ValueError, match="摘要"):
        ref.read(tmp_path)
