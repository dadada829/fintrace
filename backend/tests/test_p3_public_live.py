"""真实公开财报来源的绑定/负例/计分拒绝回归；不访问任何在线库。"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import FactTruth, NegativeControl, content_sha256  # noqa: E402
from scripts.p3_public_binding import PACKET, contains_box, required_units  # noqa: E402
from scripts.p3_public_corpus import PublicSource, runtime_dsn, verified_bytes  # noqa: E402
from scripts.p3_public_negatives import PROPOSALS, predicate  # noqa: E402
from scripts.p3_public_preaccept import locator_covers, percentile95  # noqa: E402

SEEDS = ROOT / "backend/tests/fixtures/p3/public-live-seed-truths-v1.json"


@pytest.fixture(scope="module")
def data():
    raw = SEEDS.read_bytes()
    assert content_sha256(raw) == "b086377099ececf1a0e2ba0f4ede20f3762f35ef0e9c3500b3194f9b53cf91c1"
    truths = {k: FactTruth.model_validate(v) for k, v in json.loads(raw).items()}
    proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
    assert len(truths) == 18 and len(proposals) == 42
    return truths, proposals


@pytest.mark.parametrize("category", ["ambiguous", "zero_denominator", "incomparable_period"])
def test_every_real_report_seed_satisfies_its_algebraic_predicate(data, category):
    truths, proposals = data
    checked = 0
    for p in proposals:
        control = NegativeControl.model_validate(p["control"])
        if control.category != category:
            continue
        seeds = [truths[k] for k in p["precondition"]["seed_case_ids"]]
        passed, proof = predicate(control, seeds, [], texts=[], metrics=set())
        assert passed, (control.control_id, proof)
        if category == "zero_denominator":
            assert Decimal(seeds[0].value) != 0
            assert Decimal(proof["derived_denominator"]) == 0
        checked += 1
    assert checked == 6


def test_future_year_mention_requires_review_instead_of_claiming_absence(data):
    truths, proposals = data
    p = next(p for p in proposals if p["control"]["category"] == "no_evidence")
    seeds = [truths[k] for k in p["precondition"]["seed_case_ids"]]
    # Apple 原申报的真实附录行：2028 是票据到期年，不能以未召回直接证明缺披露。
    passed, proof = predicate(
        NegativeControl.model_validate(p["control"]),
        seeds,
        [],
        texts=["1.200% Notes due 2028"],
        metrics=set(),
    )
    assert not passed and proof["all_source_year_mentions"] == 1


def test_missing_fact_predicate_fails_if_exact_corpus_date_is_present(data):
    truths, proposals = data
    p = next(p for p in proposals if p["control"]["category"] == "missing_fact")
    seeds = [truths[k] for k in p["precondition"]["seed_case_ids"]]
    row = {
        "metric_code": seeds[0].identity.metric_code,
        "scope": seeds[0].identity.scope,
        "period_end": "2024-01-17",
    }
    passed, proof = predicate(
        NegativeControl.model_validate(p["control"]), seeds, [row], texts=[], metrics=set()
    )
    assert not passed and proof["exact_fact_matches"] == 1


def test_unknown_metric_is_not_verified_if_registered(data):
    truths, proposals = data
    p = next(p for p in proposals if p["control"]["category"] == "unknown_metric")
    seeds = [truths[k] for k in p["precondition"]["seed_case_ids"]]
    passed, proof = predicate(
        NegativeControl.model_validate(p["control"]),
        seeds,
        [],
        texts=[],
        metrics={"undefined_financial_index_v1"},
    )
    assert not passed and proof["dictionary_matches"] == 1


def test_unknown_output_unit_is_not_a_missing_native_unit(data):
    truths, proposals = data
    p = next(p for p in proposals if p["control"]["category"] == "unknown_unit")
    seeds = [truths[k] for k in p["precondition"]["seed_case_ids"]]
    passed, proof = predicate(
        NegativeControl.model_validate(p["control"]),
        seeds,
        [{"unit": seeds[0].identity.unit}],
        texts=[],
        metrics=set(),
    )
    assert passed and proof["actual_corpus_units"] == ["million"]


def test_public_reader_dsn_cannot_target_private_or_development_database(tmp_path):
    directory = tmp_path / "backend/var/p3-eval"
    directory.mkdir(parents=True)
    env = directory / "runtime.env"
    for port, database in [(5432, "postgres"), (15432, "fintrace_holdout")]:
        env.write_text(
            "FINTRACE_P3_READ_DATABASE_URL=postgresql+asyncpg://"
            f"fintrace_eval_readonly:test@192.168.100.128:{port}/{database}\n"
        )
        with pytest.raises(ValueError, match="target_or_role_forbidden"):
            runtime_dsn("reader", tmp_path)


def test_public_reader_dsn_rejects_admin_credentials_even_on_public_target(tmp_path):
    directory = tmp_path / "backend/var/p3-eval"
    directory.mkdir(parents=True)
    (directory / "runtime.env").write_text(
        "FINTRACE_P3_READ_DATABASE_URL=postgresql+asyncpg://"
        "postgres:test@192.168.100.128:15432/fintrace_eval\n"
    )
    with pytest.raises(ValueError, match="target_or_role_forbidden"):
        runtime_dsn("reader", tmp_path)


def test_private_source_is_rejected_before_opening_body():
    cat = SourceCatalog.model_validate_json((PACKET / "sources.json").read_bytes())
    doc = cat.documents[0].model_copy(
        update={"split": "holdout", "exposure": "owner_certified_unseen"}
    )
    source = PublicSource(doc, Path("never-open-private-body.pdf"), 2025)
    with pytest.raises(PermissionError, match="holdout_source_read_forbidden"):
        verified_bytes(source)


def test_real_cell_location_cannot_be_replaced_by_neighbouring_same_value(data):
    truths, _ = data
    truth = truths["ashare-600519-legacy-051"]
    loc = truth.sources[0].locator
    actual = {
        "source_anchor": loc.source_anchor,
        "page_no": loc.page,
        "bbox": loc.bbox,
        "table_ordinal": loc.table_ordinal,
        "row_idx": loc.row,
        "col_idx": loc.col,
    }
    assert locator_covers(actual, loc)
    wrong = {**actual, "col_idx": loc.col + 1}
    assert not locator_covers(wrong, loc)
    assert not contains_box([loc.bbox[0] + 1, *loc.bbox[1:]], loc.bbox)


def test_binding_must_include_independent_row_label_and_period_context():
    from scripts.p3_gold_contract import GoldManifest

    gold = GoldManifest.model_validate_json((PACKET / "gold.json").read_bytes())
    catalog = SourceCatalog.model_validate_json((PACKET / "sources.json").read_bytes())
    case = next(c for c in gold.cases if c.gold_id == "guide50-structured-ashare-000001-legacy-038")
    needed = required_units(case, catalog)
    cell_keys = {u.key for u in catalog.units if u.locator.kind == "table_cell"}
    assert len(needed & cell_keys) == 1
    assert len(needed - cell_keys) == 2


def test_latency_uses_all_observed_requests_and_rejects_nonfinite_samples():
    assert percentile95(list(range(1, 203))) == 192
    with pytest.raises(ValueError, match="invalid_actual_latencies"):
        percentile95([float("nan")])


@pytest.mark.parametrize(
    "kind",
    [
        "retrieval_change",
        "retrieval_add",
        "ingest_change",
        "ingest_add",
        "ingest_delete",
        "lock_change",
    ],
)
def test_preaccept_candidate_keeps_actual_ingestion_version_and_rejects_producer_drift(
    tmp_path, monkeypatch, kind
):
    from scripts import p3_public_preaccept as runner
    from scripts.p3_gold_contract import canonical_sha256

    paths = ["backend/app/rag/models.py", "backend/app/ingest/layout.py", "backend/uv.lock"]
    for name in paths:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"original\n")
    hashes = {n: content_sha256((tmp_path / n).read_bytes()) for n in paths[:2]}
    recipe = {
        "code_files": hashes,
        "code_sha256": canonical_sha256(hashes),
        "dependency_lock_sha256": content_sha256(b"original\n"),
        "parser_version": "actual-original-parser",
    }
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    target = {
        "retrieval_change": paths[0],
        "retrieval_add": "backend/app/rag/new_guard.py",
        "ingest_change": paths[1],
        "ingest_add": "backend/app/ingest/new_parser.py",
        "ingest_delete": paths[1],
        "lock_change": paths[2],
    }[kind]
    if kind == "ingest_delete":
        (tmp_path / target).unlink()
    else:
        (tmp_path / target).write_bytes(b"changed\n")
    if kind.startswith("retrieval"):
        actual = runner.candidate_code(recipe)
        assert actual["changed_from_producer"] == [target]
        assert actual["code_sha256"] != recipe["code_sha256"]
        assert recipe["parser_version"] == "actual-original-parser"
    else:
        with pytest.raises(
            ValueError, match=r"ingestion_dependency_changed|production_dependency_lock_changed"
        ):
            runner.candidate_code(recipe)
