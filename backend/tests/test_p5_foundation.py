"""真实公开样例验证契约；改值变体只测试拒绝行为，不充财务异常 gold。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import hashlib
import json
import socket
from decimal import Decimal, localcontext
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Table, TableCell
from app.diligence.contracts import (
    AnalysisPeriod,
    FactsSnapshot,
    GapReason,
    NumericClaim,
    SnapshotArtifact,
)
from app.diligence.datasets import DatasetManifest, LabelFeasibility
from app.diligence.inventory import initial_label_feasibility, inspect_rule, inspect_snapshot
from app.diligence.protocol import (
    ArtifactRef,
    ComputationGuard,
    PublishIntent,
    ResourceLimitError,
    ResourcePolicy,
    validate_evidence_repair,
)
from app.diligence.snapshot import _with_subject_name, qualify_fact, read_snapshot
from app.facts.issuer import source_registrant_name
from app.ingest.models import SourceKind
from app.rules.catalog import rule_catalog
from app.runs.isolation import EnvironmentBinding
from app.workflow.domain import ActionSpec, Plan, StateSpec

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures/p5/aapl-2025-snapshot-v1.json"
CONFIG = ROOT / "docs/evaluation/p5"


@pytest.fixture
def payload():
    return json.loads(FIXTURE.read_bytes())


@pytest.fixture
def artifact(payload):
    return SnapshotArtifact.model_validate(payload)


@pytest.fixture
def resources():
    return ResourcePolicy.model_validate_json((CONFIG / "aapl-2025-resources.json").read_bytes())


def test_real_snapshot_identity_and_decimal_roundtrip(artifact):
    assert len(artifact.snapshot.facts) == 88
    assert not artifact.snapshot.gaps
    assert (
        artifact.snapshot_sha256
        == "fe4fcbae7ba9e5212a2bbf0b1f34a88690b8781c0fafd578b8c9001e4a2af247"
    )
    dumped = artifact.model_dump(mode="json")
    assert all(isinstance(f["value"], str) for f in dumped["snapshot"]["facts"])
    assert SnapshotArtifact.model_validate_json(artifact.model_dump_json()) == artifact
    assert all(f.xbrl_agreement == "no_data" for f in artifact.snapshot.facts)
    assert all(
        hashlib.sha256(f.source.raw_text.encode()).hexdigest() == f.source.raw_sha256
        for f in artifact.snapshot.facts
    )


def test_subject_name_snapshot_is_bound_to_frozen_document(payload):
    scope = payload["snapshot"]["analysis"]
    document_sha256 = scope["documents"][0]["file_sha256"]
    scope["subject_name"] = {
        "name": "  Apple   Inc. ",
        "source": "sec-registrant-name",
        "document_sha256": document_sha256,
    }
    snapshot = FactsSnapshot.model_validate(payload["snapshot"])
    assert snapshot.analysis.subject_name is not None
    assert snapshot.analysis.subject_name.name == "Apple Inc."
    assert snapshot.analysis.subject_name.document_sha256 == document_sha256

    scope["subject_name"]["document_sha256"] = "0" * 64
    with pytest.raises(ValidationError, match="企业名称"):
        FactsSnapshot.model_validate(payload["snapshot"])


def test_sec_registrant_name_comes_from_the_document_not_a_company_profile():
    source = ROOT / (
        "docs/review/2026-10-18-p5-foundation/accepted/sources/"
        "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f.bin"
    )
    assert source_registrant_name(source.read_bytes(), SourceKind.HTML_FILING) == (
        "Apple Inc.",
        "sec-registrant-name",
    )
    assert source_registrant_name(b"not a filing", SourceKind.NATIVE_PDF) is None


def test_snapshot_attaches_only_document_bound_subject_name(artifact):
    source = ROOT / (
        "docs/review/2026-10-18-p5-foundation/accepted/sources/"
        "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f.bin"
    )
    document = artifact.snapshot.analysis.documents[0]
    analysis = _with_subject_name(
        artifact.snapshot.analysis, ((document.file_sha256, source.read_bytes()),)
    )
    assert analysis.subject_name is not None
    assert analysis.subject_name.name == "Apple Inc."
    assert analysis.subject_name.document_sha256 == document.file_sha256
    assert _with_subject_name(artifact.snapshot.analysis, ()).subject_name is None


def test_permutation_and_decimal_precision_are_not_new_semantic_inputs(payload, artifact):
    snapshot = payload["snapshot"]
    snapshot["facts"].reverse()
    snapshot["analysis"]["periods"].reverse()
    for fact in snapshot["facts"]:
        fact["value"] += ".000" if "." not in fact["value"] else "000"
    with localcontext() as context:
        context.prec = 3
        assert FactsSnapshot.model_validate(snapshot).sha256 == artifact.snapshot_sha256


@pytest.mark.parametrize("bad", [0, 1, True, 0.1, "NaN", "Infinity", "1e3", " 1", "+1"])
def test_financial_decimal_rejects_coercions(payload, bad):
    payload["snapshot"]["facts"][0]["value"] = bad
    with pytest.raises(ValidationError):
        SnapshotArtifact.model_validate(payload)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda p: p.update(unexpected="ignored?"),
        lambda p: p["snapshot"]["facts"][0]["source"].update(raw_text="changed"),
        lambda p: p["snapshot"]["facts"][0]["source"].update(file_sha256="0" * 64),
        lambda p: p["snapshot"]["facts"][0].update(entity_id=str(uuid4())),
        lambda p: p["snapshot"]["facts"][0].update(currency="CNY"),
        lambda p: p["snapshot"]["facts"][0].update(xbrl_agreement="mismatch"),
        lambda p: p["snapshot"]["facts"][0].update(period_precision="year"),
        lambda p: p["snapshot"]["facts"][0].update(scale=True),
        lambda p: p["snapshot"].update(unknown_time="capture metadata must stay outside"),
        lambda p: p.update(snapshot_sha256="0" * 64),
        lambda p: p["snapshot"]["facts"].append(copy.deepcopy(p["snapshot"]["facts"][0])),
    ],
)
def test_tampered_or_unqualified_inputs_rejected(payload, mutation):
    mutation(payload)
    with pytest.raises(ValidationError):
        SnapshotArtifact.model_validate(payload)


def test_duplicate_identity_even_with_distinct_fact_id_is_rejected(payload):
    extra = copy.deepcopy(payload["snapshot"]["facts"][0])
    extra["fact_id"] = str(uuid4())
    payload["snapshot"]["facts"].append(extra)
    with pytest.raises(ValidationError, match="歧义"):
        FactsSnapshot.model_validate(payload["snapshot"])


def test_frozen_members_cannot_be_modified(artifact):
    with pytest.raises(ValidationError):
        artifact.snapshot.facts[0].value = Decimal("0")
    assert isinstance(artifact.snapshot.facts, tuple)


def test_period_identity_is_complete():
    with pytest.raises(ValidationError):
        AnalysisPeriod.model_validate({"kind": "duration", "start": None, "end": "2025-12-31"})
    with pytest.raises(ValidationError):
        AnalysisPeriod.model_validate(
            {"kind": "point_in_time", "start": "2025-01-01", "end": "2025-12-31"}
        )


def test_rule_catalog_coverage_is_not_rule_quality(artifact):
    rows = inspect_snapshot(artifact.snapshot)
    assert len(rows) == 12
    assert {r.rule_code for r in rows if r.input_ready} == {"R01", "R02", "R03", "R04", "R06"}
    assert all(not r.evaluation_ready and r.implementation == "contract_only" for r in rows)
    assert all(r.label_gaps for r in rows)
    assert rows[4].evidence_gaps == ("cash_reconciliation_complete_components",)
    assert rows[9].evidence_gaps == ("qualified_peer_snapshot",)
    assert all(not label.ready for label in initial_label_feasibility())
    assert len(initial_label_feasibility()) == 24


def test_coverage_rejects_mixed_periods_and_competing_alias(payload):
    snapshot = payload["snapshot"]
    snapshot["facts"] = [
        f
        for f in snapshot["facts"]
        if not (
            (f["metric_code"] == "total_assets" and f["period"]["end"] == "2025-09-27")
            or (f["metric_code"] == "total_equity" and f["period"]["end"] == "2024-09-28")
        )
    ]
    row = inspect_rule(FactsSnapshot.model_validate(snapshot), rule_catalog()[0])
    assert not row.input_ready and row.comparison_gaps
    snapshot = json.loads(FIXTURE.read_bytes())["snapshot"]
    fact = copy.deepcopy(next(f for f in snapshot["facts"] if f["metric_code"] == "net_sales"))
    fact.update(fact_id=str(uuid4()), metric_code="total_revenue")
    snapshot["facts"].append(fact)
    row = inspect_rule(FactsSnapshot.model_validate(snapshot), rule_catalog()[3])
    assert row.inputs[0].reason == GapReason.AMBIGUOUS


@pytest.mark.parametrize("key", ["file_sha256", "family", "dependency_keys", "derived_from"])
def test_split_leakage_cannot_hide_in_peer_or_revision(key):
    manifest = json.loads((CONFIG / "development-dataset-v1.json").read_bytes())
    original = manifest["documents"][0]
    holdout = dict(
        original,
        doc_id=str(uuid4()),
        file_sha256="0" * 64,
        family="different-family",
        dependency_keys=["different-fact-period"],
        split="holdout",
        roles=["target", "report_holdout"],
        content_exposed=False,
    )
    holdout[key] = [original["doc_id"]] if key == "derived_from" else original[key]
    manifest["documents"].append(holdout)
    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(manifest)


@pytest.mark.parametrize("bad", [{"content_exposed": True}, {"roles": ["peer"]}])
def test_holdout_cannot_be_consumed_for_development(bad):
    manifest = json.loads((CONFIG / "development-dataset-v1.json").read_bytes())
    manifest["documents"][0].update(split="holdout", content_exposed=False)
    manifest["documents"][0].update(bad)
    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(manifest)


def test_unreviewed_labels_cannot_be_claimed_as_gold():
    data = initial_label_feasibility()[0].model_dump(mode="json")
    data.update(positive_count=5, negative_count=5, blockers=[])
    with pytest.raises(ValidationError):
        LabelFeasibility.model_validate(data)


def test_resource_limits_and_cancellation(resources):
    resources.check("facts", 88)
    with pytest.raises(ResourceLimitError):
        resources.check("facts", 89)
    with pytest.raises(ValueError):
        resources.check("facts", True)
    with pytest.raises(ValueError):
        resources.check("unknown", 0)
    with pytest.raises(asyncio.CancelledError):
        ComputationGuard(resources, lambda: True).checkpoint()


def _state(kind="analysis"):
    return StateSpec(
        state_id=uuid4(),
        kind=kind,
        progress_key=str(uuid4()),
        groups=((ActionSpec(action_id=uuid4(), operation="fake.noop@1", canonical_args={}),),),
    )


def test_repair_only_inserts_after_s6_before_s7():
    s6, s7, s8, repair = _state(), _state(), _state(), _state("repair")
    old = Plan(states=(s6, s7, s8))
    new = Plan(states=(s6, repair, s7, s8))
    kwargs = {"current": s6.state_id, "s7": s7.state_id, "protected": set()}
    validate_evidence_repair(old, new, **kwargs)
    for states in ((repair, s6, s7, s8), (s6, s7, repair, s8), (s6, repair, s7)):
        with pytest.raises(ValueError):
            validate_evidence_repair(old, Plan(states=states), **kwargs)


@pytest.mark.parametrize(
    "bad", [{"unsettled_calls": 1}, {"unfinished_actions": 1}, {"cancel_requested": True}]
)
def test_publication_requires_settled_completed_run(bad):
    data = {
        "run_id": uuid4(),
        "report": ArtifactRef(artifact_id=uuid4(), kind="report", sha256_value="1" * 64, bytes=100),
        "evidence_seal_sha256": "2" * 64,
        "final_verify_sha256": "3" * 64,
        "expected_workflow_version": 1,
        "unsettled_calls": 0,
        "unfinished_actions": 0,
        "cancel_requested": False,
    }
    assert PublishIntent.model_validate(data)
    data.update(bad)
    with pytest.raises(ValidationError):
        PublishIntent.model_validate(data)


def test_calculated_claim_cannot_masquerade_as_direct_source(artifact):
    fact = artifact.snapshot.facts[0]
    data = {
        "claim_id": uuid4(),
        "snapshot_sha256": artifact.snapshot_sha256,
        "value": "0",
        "unit": fact.unit,
        "scale": fact.scale,
        "currency": fact.currency,
        "entity_id": fact.entity_id,
        "scope": fact.scope,
        "period": fact.period,
        "source_kind": "calculation",
        "source_id": fact.fact_id,
        "formula_id": "residual",
        "formula_version": "1",
        "inputs": [],
    }
    with pytest.raises(ValidationError):
        NumericClaim.model_validate(data)


@pytest.mark.asyncio
async def test_protected_binding_rejected_before_connect(resources, artifact):
    binding = EnvironmentBinding.model_validate_json(
        (ROOT / "docs/review/2026-10-17-p4-reader-wiring/copy/reader-binding.json").read_bytes()
    )
    binding = binding.model_copy(update={"purpose": "p3-protected-audit"})
    with pytest.raises(ValueError, match="只读副本"):
        await read_snapshot(
            None,
            binding=binding,
            analysis=artifact.snapshot.analysis,
            parser_version=artifact.snapshot.analysis.documents[0].parser_version,
            decimal_policy=artifact.snapshot.decimal_policy,
            resources=resources,
        )


def test_offline_replay_does_not_open_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline replay attempted network")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    artifact = SnapshotArtifact.model_validate_json(FIXTURE.read_bytes())
    assert len(inspect_snapshot(artifact.snapshot)) == 12


def _source_rows(view):
    source = view.source
    fact = Fact(
        fact_id=view.fact_id,
        entity_id=view.entity_id,
        metric_code=view.metric_code,
        scope=view.scope,
        period_type=view.period.kind,
        period_start=view.period.start,
        period_end=view.period.end,
        unit=view.unit,
        scale=view.scale,
        currency=view.currency,
        value_num=view.value,
        label=view.label,
        extractor=view.extractor,
        confidence=view.confidence,
        unit_source=view.unit_source,
        period_precision=view.period_precision,
        xbrl_agreement=view.xbrl_agreement,
        source_authority=view.source_authority,
        source_format=view.source_format,
        source_cell_id=source.cell_id,
        source_chunk_id=source.chunk_id,
        source_row=source.row,
        source_col=source.col,
        source_table_ordinal=source.table_ordinal,
    )
    cell = TableCell(
        cell_id=source.cell_id,
        table_id=source.table_id,
        row_idx=source.row,
        col_idx=source.col,
        page_no=source.page,
        bbox=None,
        raw_text=source.raw_text,
        header_path=list(source.header_path),
        value_num=source.cell_value,
    )
    table = Table(
        table_id=source.table_id,
        doc_id=source.doc_id,
        ordinal=source.table_ordinal,
        page_no=source.page,
    )
    chunk = Chunk(
        chunk_id=source.chunk_id,
        doc_id=source.doc_id,
        table_id=source.table_id,
        row_idx=source.row,
        chunk_type="row",
    )
    return fact, cell, table, chunk


@pytest.mark.parametrize(
    "mismatch", ["chunk_doc", "chunk_row", "cell_value", "raw_text", "xbrl", "period", "table_unit"]
)
def test_qualification_rechecks_actual_join_and_cell_value(artifact, mismatch):
    view = artifact.snapshot.facts[0]
    fact, cell, table, chunk = _source_rows(view)
    assert qualify_fact(fact, cell, table, chunk, view.source.file_sha256) == view
    if mismatch == "chunk_doc":
        chunk.doc_id = uuid4()
    elif mismatch == "chunk_row":
        chunk.row_idx += 1
    elif mismatch == "cell_value":
        cell.value_num += Decimal("1")
    elif mismatch == "raw_text":
        cell.raw_text = None
    elif mismatch == "xbrl":
        fact.xbrl_agreement = "mismatch"
    elif mismatch == "table_unit":
        table.unit = "different_source_unit"
    else:
        fact.period_precision = "year"
    with pytest.raises(ValueError):
        qualify_fact(fact, cell, table, chunk, view.source.file_sha256)


def test_computation_timeout_is_technical_limit(resources, monkeypatch):
    clock = iter((0.0, 61.0))
    monkeypatch.setattr("app.diligence.protocol.time.monotonic", lambda: next(clock))
    with pytest.raises(ResourceLimitError, match="compute_timeout"):
        ComputationGuard(resources, lambda: False).checkpoint()


def test_p2_per_share_exception_is_not_overridden_by_table_scale(artifact):
    view = next(f for f in artifact.snapshot.facts if f.metric_code == "basic_eps")
    fact, cell, table, chunk = _source_rows(view)
    table.unit, table.scale, table.currency = "million", 1000000, "USD"
    assert qualify_fact(fact, cell, table, chunk, view.source.file_sha256) == view


@pytest.mark.asyncio
async def test_offline_cli_replays_real_golden_without_database(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from scripts import p5_prepare_foundation as preparation

    def forbidden(*args, **kwargs):
        raise AssertionError("offline CLI attempted database")

    monkeypatch.setattr(preparation, "create_async_engine", forbidden)
    args = argparse.Namespace(
        resources=CONFIG / "aapl-2025-resources.json",
        dataset_manifest=CONFIG / "development-dataset-v1.json",
        snapshot=FIXTURE,
        copy_dir=None,
        scope=None,
        decimal_policy=None,
        output=tmp_path,
    )
    result = await preparation.prepare(args)
    assert result == await preparation.prepare(args)
    accepted = ROOT / "docs/review/2026-10-18-p5-foundation/accepted"
    for filename in ("snapshot.json", "coverage.json", "rules.json", "schemas/NumericClaim.json"):
        assert (tmp_path / filename).read_bytes() == (accepted / filename).read_bytes()
    assert result["model_api_calls"] == 0
    schema = json.loads((tmp_path / "schemas/NumericClaim.json").read_bytes())
    assert schema["properties"]["value"]["type"] == "string"
