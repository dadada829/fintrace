"""公开真实 P2 源样例的 P3 契约回归，不读取任何新 Holdout。"""

from __future__ import annotations

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import (  # noqa: E402
    AccessManifest,
    AnswerSlot,
    GoldManifest,
    Locator,
    load_gold,
    read_json,
)
from scripts.p3_protocol_contract import ProtocolGates  # noqa: E402

FIXTURE = ROOT / "backend/tests/fixtures/p3/public-gold-v1.json"
ACCESS = FIXTURE.with_suffix(".access.json")


def payload() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(FIXTURE.read_bytes()))


def test_generated_schemas_are_byte_frozen():
    for model, name in (
        (GoldManifest, "gold-v1"),
        (AccessManifest, "gold-access-v1"),
        (ProtocolGates, "lexical-ab-gates-v1"),
    ):
        data = (json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n").encode()
        assert data == (ROOT / f"docs/evaluation/p3/{name}.schema.json").read_bytes()


def test_real_public_fixture_and_decimal_calculation():
    gold, digest = load_gold(FIXTURE, ACCESS, operator="engineer")
    assert digest == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert len(gold.cases) == 5
    assert {c.kind for c in gold.cases} == {
        "structured",
        "table_single_hop",
        "narrative_single_hop",
        "diagnostic",
    }
    slots = gold.cases[1].answer_slots
    assert slots is not None
    assert slots[0].value == "9834"
    assert gold.cases[0].sources()[0].quote == "133,050"
    assert gold.cases[0].sources()[0].row_label == "Operating income"
    assert "2025" in gold.cases[0].sources()[0].period_header
    assert all(d.exposure == "seen" and d.split == "train" for d in gold.documents)


@pytest.mark.parametrize(
    "field,value", [("value", 133050.0), ("scale", True), ("scale", 0), ("unit", " ")]
)
def test_reject_numeric_coercion_and_missing_units(field, value):
    data = payload()
    data["cases"][0]["answer_slots"][0][field] = value
    with pytest.raises(ValidationError):
        GoldManifest.model_validate(data)


@pytest.mark.parametrize("field", ["authority", "currency", "period_start", "scope", "entity_key"])
def test_complete_identity_fields_are_required(field):
    data = payload()
    del data["cases"][0]["financial_identities"][0][field]
    with pytest.raises(ValidationError):
        GoldManifest.model_validate(data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_sha256", "b" * 64),
        ("quote_sha256", "b" * 64),
        ("quote", "other quote"),
        ("document_id", "other-document"),
    ],
)
def test_source_hash_quote_and_scope_cannot_drift(field, value):
    data = payload()
    data["cases"][0]["evidence_groups"][0]["alternatives"][0][field] = value
    with pytest.raises(ValidationError):
        GoldManifest.model_validate(data)


def test_missing_cell_period_context_is_rejected():
    data = payload()
    data["cases"][0]["evidence_groups"][0]["alternatives"][0]["period_header"] = None
    with pytest.raises(ValidationError, match="期间上下文"):
        GoldManifest.model_validate(data)


@pytest.mark.parametrize(
    "kind,bbox,page,anchor",
    [
        ("pdf_region", [2.0, 1.0, 1.0, 3.0], 1, None),
        ("pdf_region", [1.0, 1.0, float("nan"), 3.0], 1, None),
        ("pdf_region", None, 1, None),
        ("html_anchor", [1.0, 1.0, 2.0, 3.0], 1, "html/x"),
    ],
)
def test_pdf_geometry_and_html_coordinates(kind, bbox, page, anchor):
    with pytest.raises(ValidationError):
        Locator.model_validate(
            {
                "kind": kind,
                "bbox": bbox,
                "page": page,
                "source_anchor": anchor,
                "table_ordinal": None,
                "row": None,
                "col": None,
            }
        )


def test_calc_inputs_order_identity_and_output_are_verified():
    for mutation in ("role", "missing", "duplicate", "currency", "answer"):
        data = payload()
        slot = data["cases"][1]["answer_slots"][0]
        calc = slot["calculation"]
        if mutation == "role":
            calc["input_roles"].reverse()
        elif mutation == "missing":
            calc["inputs"].pop()
        elif mutation == "duplicate":
            calc["inputs"][1] = deepcopy(calc["inputs"][0])
        elif mutation == "currency":
            calc["inputs"][1]["identity"]["currency"] = "CNY"
        else:
            slot["value"] = "9999"
        with pytest.raises(ValidationError):
            GoldManifest.model_validate(data)


def test_numeric_fact_cannot_be_relabeled_as_table_or_fake_calculation():
    for carrier in ("table_cell", "deterministic_calc"):
        data = payload()
        data["cases"][0]["answer_slots"][0]["carrier"] = carrier
        with pytest.raises(ValidationError):
            GoldManifest.model_validate(data)


def test_answer_identity_must_be_declared_by_query():
    data = payload()
    data["cases"][0]["financial_identities"][0]["metric_code"] = "other-metric"
    with pytest.raises(ValidationError, match="声明的金融身份"):
        GoldManifest.model_validate(data)


def test_family_and_query_family_cannot_cross_split():
    for same_doc_family in (True, False):
        data = payload()
        second = deepcopy(data["documents"][0])
        second.update(
            {"document_id": "other-seen-report", "source_sha256": "b" * 64, "split": "dev"}
        )
        if not same_doc_family:
            second["family_id"] = "other-document-family"
        data["documents"].append(second)
        data["negative_controls"].append(
            {
                "control_id": "scope-control",
                "category": "no_evidence",
                "query": "control",
                "query_family": "other" if same_doc_family else data["cases"][0]["query_family"],
                "split": "dev",
                "document_ids": [second["document_id"]],
                "expected_sufficiency": "insufficient",
                "reason": "contract mutation",
                "annotation_origin": "negative regression",
            }
        )
        with pytest.raises(ValidationError, match=r"family|家族"):
            GoldManifest.model_validate(data)


def test_seen_holdout_rejected_even_if_caller_labels_it_unconsumed():
    data = payload()
    data["documents"][0]["split"] = "holdout"
    with pytest.raises(ValidationError, match="已见文档"):
        GoldManifest.model_validate(data)


def test_stage_and_empty_scope_are_rejected():
    for key, value in (
        ("allowed_document_ids", []),
        ("expected_sufficiency", None),
        ("answer_slots", None),
    ):
        data = payload()
        data["cases"][0][key] = value
        with pytest.raises(ValidationError):
            GoldManifest.model_validate(data)


def test_real_pilot_cannot_be_misreported_as_formal_or_bound():
    gold = GoldManifest.model_validate(payload())
    incomplete = gold.readiness(require_bindings=True)
    assert any("200" in x for x in incomplete)
    assert any("20%" in x for x in incomplete)
    assert any("binding" in x for x in incomplete)
    assert any("负例" in x for x in incomplete)


def test_duplicate_json_keys_and_nonfinite_numbers_fail_before_validation():
    for data in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
        with pytest.raises(ValueError):
            read_json(data)


def test_sealed_access_is_denied_before_reading_gold(tmp_path):
    sidecar = tmp_path / "access.json"
    sidecar.write_text(
        json.dumps(
            {
                "schema_version": "p3-gold-access-v1",
                "artifact_sha256": "a" * 64,
                "visibility": "sealed_holdout",
                "prepared_by": "project_owner",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(PermissionError):
        load_gold(tmp_path / "must-not-be-read.json", sidecar, operator="engineer")


def test_access_sidecar_is_bound_to_exact_gold_bytes(tmp_path):
    sidecar = json.loads(ACCESS.read_bytes())
    sidecar["artifact_sha256"] = "b" * 64
    path = tmp_path / "access.json"
    path.write_text(json.dumps(sidecar), encoding="utf-8")
    with pytest.raises(ValueError, match="内容 hash"):
        load_gold(FIXTURE, path, operator="engineer")


def test_protocol_draft_never_authorizes_formal_run():
    gates = ProtocolGates.model_validate(
        json.loads((ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json").read_bytes())
    )
    assert gates.status == "draft-pending-adoption"
    assert any("采纳" in reason for reason in gates.readiness())
    assert any("bindings" in reason for reason in gates.readiness(require_bindings=True))


def test_runtime_calibration_paths_reject_draft_aliases():
    data = json.loads((ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json").read_bytes())
    data["calibration"]["paths"] = ["rerank", "rrf", "lexical_only", "vector_only"]
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


def test_real_pdf_roa_requires_all_three_independent_inputs():
    data = json.loads((FIXTURE.parent / "real-roa-v1.json").read_bytes())
    slot = AnswerSlot.model_validate(data)
    assert slot.calculation is not None
    assert len(slot.calculation.inputs) == 3
    assert slot.calculation.inputs[1].sources[0].quote == "5,587,116"
    assert slot.calculation.inputs[2].sources[0].quote == "5,769,270"
    assert str(slot.calculation.expected_value()) == slot.value


@pytest.mark.parametrize("mutation", ["missing_opening", "wrong_opening_date", "wrong_role"])
def test_reject_incomplete_or_incomparable_roa_inputs(mutation):
    data = json.loads((FIXTURE.parent / "real-roa-v1.json").read_bytes())
    calc = data["calculation"]
    if mutation == "missing_opening":
        calc["inputs"].pop(1)
        calc["input_roles"].pop(1)
    elif mutation == "wrong_opening_date":
        calc["inputs"][1]["identity"]["period_end"] = "2022-12-31"
    else:
        calc["input_roles"][1] = "ending_total_assets"
    with pytest.raises(ValidationError):
        AnswerSlot.model_validate(data)


@pytest.mark.parametrize("mutation", ["omit", "merge_as_alternatives"])
def test_calc_cannot_omit_a_required_input_evidence_group(mutation):
    data = payload()
    groups = data["cases"][1]["evidence_groups"]
    removed = groups.pop()
    if mutation == "merge_as_alternatives":
        groups[0]["alternatives"].extend(removed["alternatives"])
    with pytest.raises(ValidationError, match="每个输入"):
        GoldManifest.model_validate(data)
