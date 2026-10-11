"""真实公开 Calc 交付回归；候选版本/角色不由 Gold 答案倒推。"""

from __future__ import annotations

import ast
import hashlib
import inspect
import json
import sys
import textwrap
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_calc_adapter import FORMULAS, adapt_calculation  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import Calculation, FactTruth  # noqa: E402
from scripts.p3_public_preaccept import ActualAdapter  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures/p3/public-returned-calculations-v1.json"


@pytest.fixture(scope="module")
def actual():
    raw = FIXTURE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "77b056d9c83f9cfe104c567cd5bdac769afc738fcd90c6adaf4d16dbe8c91bd7"
    )
    data = json.loads(raw)
    assert data["schema_version"] == "p3-returned-calc-fixture-v1"
    assert len(data["cases"]) == 9
    return data["cases"]


def truths(case):
    return {k: FactTruth.model_validate(v) for k, v in case["facts"].items()}


def adapter_for(case):
    catalog = SourceCatalog.model_validate_json(
        (ROOT / "docs/evaluation/p3/public-live-binding-v1/sources.json").read_bytes()
    )
    corpus = json.loads(
        (
            ROOT / "docs/implementation/2026-10-10-p3-source-context-fix-evidence/corpus-after.json"
        ).read_bytes()
    )
    adapter = object.__new__(ActualAdapter)
    adapter.catalog, adapter.relocated = catalog, {}
    adapter.parser_version = case["calc"]["source_fragments"][0]["parser_version"]
    adapter.document_ids = {d.source_sha256: d.document_id for d in catalog.documents}
    adapter.documents = {
        d["source_sha256"]: {
            "doc_id": d["doc_id"],
            "file_hash": d["source_sha256"],
            "version": d["source_version"],
        }
        for d in corpus["documents"]
    }
    adapter.rows = deepcopy(case["rows"])
    for row in adapter.rows.values():
        row["value_num"] = Decimal(row["value_num"])
    return adapter


def test_formula_mapping_is_exactly_bound_to_the_frozen_contract():
    source = ast.parse(textwrap.dedent(inspect.getsource(Calculation.complete_inputs)))
    declaration = next(
        n.value
        for n in ast.walk(source)
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "expected" for t in n.targets)
    )
    expected = ast.literal_eval(declaration)
    assert {version for version, _ in FORMULAS.values()} == set(expected) - {"share-v1"}
    for expression, (version, roles) in FORMULAS.items():
        assert (expression, list(roles)) == expected[version]


@pytest.mark.parametrize("index", range(9))
def test_all_actual_delivered_calculations_recompute_with_named_inputs(actual, index):
    case = actual[index]
    slot = adapt_calculation(case["calc"], truths(case))
    assert Decimal(slot.value) == Decimal(case["calc"]["value"])
    assert slot.calculation is not None
    assert slot.calculation.expected_value() == Decimal(slot.value)
    candidate = adapter_for(case).candidate(case["calc"], delivered_items=case["input_items"])
    assert candidate.calculation == slot


def test_real_asset_liability_ratio_uses_metric_roles_instead_of_array_order(actual):
    case = next(c for c in actual if c["case_id"] == "guide50-debt-to-assets-apple")
    inputs = truths(case)
    assert inputs[case["calc"]["input_fact_ids"][0]].identity.metric_code == "total_assets"
    slot = adapt_calculation(case["calc"], inputs)
    assert slot.calculation.input_roles == ["total_liabilities", "total_assets"]
    assert slot.calculation.inputs[0].identity.metric_code == "total_liabilities"
    reversed_ids = {
        **case["calc"],
        "input_fact_ids": list(reversed(case["calc"]["input_fact_ids"])),
    }
    assert adapt_calculation(reversed_ids, inputs) == slot


@pytest.mark.parametrize(
    "formula",
    [
        "delta/rate",
        "current-base",
        "current + base",
        "numerator / denominator",
        None,
        [],
        "__import__('os').system('not-executed')",
    ],
)
def test_unresolved_or_noncanonical_formula_is_rejected(actual, formula):
    case = actual[0]
    with pytest.raises(ValueError, match="formula_not_unambiguously_versioned"):
        adapt_calculation({**case["calc"], "calc_formula": formula}, truths(case))


@pytest.mark.parametrize(
    "field,value", [("unit", "invented_unit"), ("scale", 17), ("currency", "EUR"), ("value", "0")]
)
def test_wrong_returned_amount_or_dimension_is_rejected(actual, field, value):
    case = actual[0]
    assert Decimal(case["calc"]["value"]) != 0
    with pytest.raises(ValueError, match="Calc 答案值/单位"):
        adapt_calculation({**case["calc"], field: value}, truths(case))


@pytest.mark.parametrize("kind", ["duplicate", "missing", "extra"])
def test_input_id_set_must_be_complete_and_unique(actual, kind):
    case = actual[0]
    inputs = truths(case)
    item = deepcopy(case["calc"])
    if kind == "duplicate":
        item["input_fact_ids"][1] = item["input_fact_ids"][0]
    elif kind == "missing":
        inputs.pop(item["input_fact_ids"][1])
    else:
        inputs["not_an_actual_input"] = next(iter(inputs.values()))
    with pytest.raises(ValueError, match="input_ids_incomplete_or_duplicated"):
        adapt_calculation(item, inputs)


@pytest.mark.parametrize(
    "field,value",
    [
        ("scope", "parent_only"),
        ("currency", "EUR"),
        ("metric_code", "invented_metric"),
        ("period_type", "duration"),
    ],
)
def test_real_inputs_cannot_be_rebound_to_incompatible_identities(actual, field, value):
    case = actual[0]
    inputs = truths(case)
    key = case["calc"]["input_fact_ids"][1]
    original = inputs[key]
    inputs[key] = original.model_copy(
        update={"identity": original.identity.model_copy(update={field: value})}
    )
    with pytest.raises(ValueError):
        adapt_calculation(case["calc"], inputs)


def test_annual_delta_rejects_a_shortened_duration(actual):
    case = next(c for c in actual if c["case_id"] == "guide50-delta-tsla-2024-operating_income")
    inputs = truths(case)
    key = case["calc"]["input_fact_ids"][0]
    original = inputs[key]
    inputs[key] = original.model_copy(
        update={"identity": original.identity.model_copy(update={"period_start": "2024-07-01"})}
    )
    with pytest.raises(ValueError, match="duration_incomparable"):
        adapt_calculation(case["calc"], inputs)


@pytest.mark.parametrize(
    "kind",
    [
        "year_precision",
        "superseded",
        "xbrl_mismatch",
        "missing_source",
        "missing_fact",
        "duplicated_fact",
        "wrong_fact_value",
    ],
)
def test_live_input_eligibility_and_actual_delivery_are_required(actual, kind):
    case = deepcopy(actual[0])
    adapter = adapter_for(case)
    item = case["calc"]
    facts = case["input_items"]
    key = item["input_fact_ids"][0]
    if kind == "year_precision":
        adapter.rows[key]["period_precision"] = "year"
    elif kind == "superseded":
        adapter.rows[key]["superseded_by"] = "a_newer_fact"
    elif kind == "xbrl_mismatch":
        adapter.rows[key]["xbrl_agreement"] = "mismatch"
    elif kind == "missing_source":
        primary = facts[0]["source_fragments"][0]
        item["source_fragments"] = [f for f in item["source_fragments"] if f != primary]
    elif kind == "missing_fact":
        facts.pop()
    elif kind == "duplicated_fact":
        facts.append(deepcopy(facts[0]))
    else:
        facts[0]["value"] = str(Decimal(facts[0]["value"]) + 1)
    with pytest.raises(ValueError):
        adapter.candidate(item, delivered_items=facts)
