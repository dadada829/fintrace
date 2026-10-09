"""Task 2：真实已见 HTML/PDF 重放 golden 及其失败变体，不读 Holdout。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_match_evidence as cli  # noqa: E402
from scripts.p3_evidence_match import (  # noqa: E402
    MatchCandidate,
    SourceCatalog,
    covers,
    evaluate_groups,
)
from scripts.p3_gold_contract import (  # noqa: E402
    Case,
    content_sha256,
    load_gold,
    normalize_quote,
)

FIXTURES = ROOT / "backend/tests/fixtures/p3"


@pytest.fixture
def data():
    gold, _ = load_gold(
        FIXTURES / "public-gold-v2.json",
        FIXTURES / "public-gold-v2.access.json",
        operator="engineer",
    )
    catalog = SourceCatalog.model_validate(
        json.loads((FIXTURES / "match-source-v1.json").read_bytes())
    )
    candidates = {
        key: [MatchCandidate.model_validate(c) for c in values]
        for key, values in json.loads((FIXTURES / "match-candidates-v1.json").read_bytes()).items()
    }
    return gold, catalog, candidates


def case_and_candidate(data, suffix):
    gold, catalog, candidates = data
    case = next(c for c in gold.cases if c.gold_id == suffix)
    return case, catalog, candidates[suffix][0]


def test_real_source_golden_is_exact_and_all_required_groups_hit(data):
    gold, catalog, candidates = data
    expected = json.loads((FIXTURES / "match-golden-v1.json").read_bytes())
    actual = [evaluate_groups(candidates[c.gold_id], case=c, catalog=catalog) for c in gold.cases]
    assert actual == expected["cases"]
    assert len(actual) == 7
    assert sum(c["numerator"] for c in actual) == sum(c["denominator"] for c in actual) == 11
    assert all(
        c["complete"] and not c["formal_acceptance"] and not c["corpus_binding_verified"]
        for c in actual
    )
    assert expected["source_replay"]["gold_injected_as_candidate_values"] is False


def test_narrative_subquote_covered_by_larger_original_block(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-narrative")
    unit = next(u for u in catalog.units if u.key == candidate.references[0].unit_key)
    raw = case.model_dump(mode="json")
    source = raw["evidence_groups"][0]["alternatives"][0]
    source["quote"] = source["quote"].split(".", 1)[0] + "."
    source["quote_sha256"] = content_sha256(normalize_quote(source["quote"]).encode())
    case = Case.model_validate(raw)
    assert len(unit.quote) > len(case.evidence_groups[0].alternatives[0].quote)
    assert unit.quote_sha256 != case.evidence_groups[0].alternatives[0].quote_sha256
    assert covers(candidate, case.evidence_groups[0], case=case, catalog=catalog).hit


@pytest.mark.parametrize("change", ("anchor", "quote", "hash", "page", "geometry"))
def test_wrong_narrative_source_is_not_hit(data, change):
    suffix = (
        "public-pingan-narrative" if change in ("page", "geometry") else "public-aapl-narrative"
    )
    case, catalog, candidate = case_and_candidate(data, suffix)
    raw = case.model_dump(mode="json")
    source = raw["evidence_groups"][0]["alternatives"][0]
    if change == "anchor":
        source["locator"]["source_anchor"] += "-other"
    elif change == "quote":
        source["quote"] = "This text is not in the original source"
        source["quote_sha256"] = content_sha256(normalize_quote(source["quote"]).encode())
    elif change == "hash":
        source["source_sha256"] = "e" * 64
    elif change == "page":
        source["locator"]["page"] += 1
    else:
        source["locator"]["bbox"][0] -= 1
    modified = Case.model_validate(raw)
    assert not covers(candidate, modified.evidence_groups[0], case=modified, catalog=catalog).hit


@pytest.mark.parametrize("part", ("label", "header", "cell"))
def test_table_requires_numeric_cell_and_both_real_contexts(data, part):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-table")
    kept = []
    index = {u.key: u for u in catalog.units}
    for ref in candidate.references:
        unit = index[ref.unit_key]
        if part == "label" and unit.locator.row == 19 and unit.locator.col == 0:
            continue
        if part == "header" and unit.is_header:
            continue
        if part == "cell" and unit.locator.row == 19 and unit.locator.col == 3:
            continue
        kept.append(ref.model_dump())
    raw = candidate.model_dump()
    raw["references"] = kept
    actual = MatchCandidate.model_validate(raw)
    assert not covers(actual, case.evidence_groups[0], case=case, catalog=catalog).hit


def test_intro_cannot_replace_row_cell_even_with_same_references(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-table")
    raw = candidate.model_dump()
    raw["table_kind"] = "intro"
    assert not covers(
        MatchCandidate.model_validate(raw), case.evidence_groups[0], case=case, catalog=catalog
    ).hit


@pytest.mark.parametrize("offset", (-1, 1))
def test_no_automatic_row_tolerance(data, offset):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-table")
    raw = case.model_dump(mode="json")
    raw["evidence_groups"][0]["alternatives"][0]["locator"]["row"] += offset
    changed = Case.model_validate(raw)
    assert not covers(candidate, changed.evidence_groups[0], case=changed, catalog=catalog).hit


@pytest.mark.parametrize(
    "field,value",
    (
        ("entity_key", "other-entity"),
        ("metric_code", "net_income"),
        ("scope", "parent"),
        ("period_start", "2024-01-01"),
        ("currency", "CNY"),
        ("unit", "thousand"),
        ("scale", 1000),
        ("authority", "note"),
    ),
)
def test_fact_requires_complete_identity(data, field, value):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-operating-income")
    raw = candidate.model_dump(mode="json")
    raw["fact"]["identity"][field] = value
    assert not covers(
        MatchCandidate.model_validate(raw), case.evidence_groups[0], case=case, catalog=catalog
    ).hit


def test_equal_source_cell_does_not_replace_fact_value_check(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-operating-income")
    raw = candidate.model_dump(mode="json")
    raw["fact"]["value"] = "133051"
    assert not covers(
        MatchCandidate.model_validate(raw), case.evidence_groups[0], case=case, catalog=catalog
    ).hit


def test_native_pdf_calc_requires_all_three_source_proofs(data):
    case, catalog, candidate = case_and_candidate(data, "public-pingan-roa")
    assert len(candidate.calculation.calculation.inputs) == 3
    mapping = catalog.contexts[1]
    raw = candidate.model_dump()
    raw["references"] = [
        r.model_dump() for r in candidate.references if r.unit_key != mapping.cell_key
    ]
    result = evaluate_groups([MatchCandidate.model_validate(raw)], case=case, catalog=catalog)
    assert result["numerator"] == 0 and result["denominator"] == 3 and not result["complete"]


@pytest.mark.parametrize("mutation", ("missing_input", "roles", "formula", "value", "currency"))
def test_calc_malformed_payload_cannot_be_used(data, mutation):
    _, _, candidate = case_and_candidate(data, "public-pingan-roa")
    raw = candidate.model_dump(mode="json")
    slot = raw["calculation"]
    calc = slot["calculation"]
    if mutation == "missing_input":
        calc["inputs"].pop()
    elif mutation == "roles":
        calc["input_roles"].reverse()
    elif mutation == "formula":
        calc["formula"] = "net_income / ending_total_assets"
    elif mutation == "value":
        slot["value"] = "0.007"
    else:
        calc["inputs"][1]["identity"]["currency"] = "USD"
    with pytest.raises(ValidationError):
        MatchCandidate.model_validate(raw)


def test_pdf_context_fragments_must_be_present_and_from_right_page(data):
    case, catalog, candidate = case_and_candidate(data, "public-pingan-roa")
    raw = candidate.model_dump()
    removed = catalog.contexts[0].row_label_keys[0]
    raw["references"] = [r.model_dump() for r in candidate.references if r.unit_key != removed]
    assert not evaluate_groups([MatchCandidate.model_validate(raw)], case=case, catalog=catalog)[
        "complete"
    ]
    payload = catalog.model_dump(mode="json")
    unit = next(u for u in payload["units"] if u["quote"] == "六、净利润")
    unit["locator"]["page"] -= 1
    with pytest.raises(ValidationError):
        SourceCatalog.model_validate(payload)


def test_group_or_and_fixed_denominator_and_original_ranks(data):
    gold, catalog, candidates = data
    case = next(c for c in gold.cases if c.gold_id == "public-aapl-diagnostic")
    first, second = candidates[case.gold_id]
    result = evaluate_groups([first, first, second], case=case, catalog=catalog)
    assert result["numerator"] == result["denominator"] == 2
    assert result["completion_rank"] == 3
    assert result["candidates"][1]["duplicate_coverage"] is True
    empty = evaluate_groups([], case=case, catalog=catalog)
    assert empty["numerator"] == 0 and empty["denominator"] == 2 and not empty["complete"]


def test_explicit_equivalent_alternative_is_or_not_two_required_groups(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-narrative")
    raw = case.model_dump(mode="json")
    original = raw["evidence_groups"][0]["alternatives"][0]
    alternative = deepcopy(original)
    alternative["locator"]["source_anchor"] += "-unmatched-alternative"
    raw["evidence_groups"][0]["alternatives"].insert(0, alternative)
    revised = Case.model_validate(raw)
    result = evaluate_groups([candidate], case=revised, catalog=catalog)
    assert result["complete"] and result["numerator"] == result["denominator"] == 1


@pytest.mark.parametrize(
    "kind", ("version", "binding", "missing_source", "rewritten_quote", "foreign_doc")
)
def test_source_binding_and_scope_fail_closed(data, kind):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-table")
    raw = candidate.model_dump(mode="json")
    if kind == "version":
        raw["parser_version"] = "other-parser"
    elif kind == "binding":
        raw["catalog_sha256"] = "f" * 64
    elif kind == "missing_source":
        raw["references"][0]["unit_key"] = "f" * 64
    elif kind == "rewritten_quote":
        raw["references"][0]["quote"] = "row_qi generated template"
    else:
        unit = next(u for u in catalog.units if u.document_id == "ashare-000001-2024")
        raw["references"].append({"unit_key": unit.key, "quote": unit.quote})
    assert not covers(
        MatchCandidate.model_validate(raw), case.evidence_groups[0], case=case, catalog=catalog
    ).hit


def test_original_public_gold_mislabel_rejected_and_revision_kept(data):
    _, catalog, candidates = data
    legacy, _ = load_gold(
        FIXTURES / "public-gold-v1.json",
        FIXTURES / "public-gold-v1.access.json",
        operator="engineer",
    )
    case = legacy.cases[0]
    assert not evaluate_groups(candidates[case.gold_id], case=case, catalog=catalog)["complete"]
    assert legacy.dataset_id == "p3-public-contract-pilot-v1"


def test_source_catalog_order_does_not_change_fingerprint(data):
    _, catalog, _ = data
    raw = catalog.model_dump(mode="json")
    raw["units"].reverse()
    raw["documents"].reverse()
    raw["contexts"].reverse()
    assert SourceCatalog.model_validate(raw).fingerprint == catalog.fingerprint


def test_fact_matches_gold_but_not_original_numeric_cell_is_rejected(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-operating-income")
    gold_raw = case.model_dump(mode="json")
    gold_raw["answer_slots"][0]["fact"]["value"] = "133051"
    gold_raw["answer_slots"][0]["value"] = "133051"
    candidate_raw = candidate.model_dump(mode="json")
    candidate_raw["fact"]["value"] = "133051"
    revised = Case.model_validate(gold_raw)
    assert not covers(
        MatchCandidate.model_validate(candidate_raw),
        revised.evidence_groups[0],
        case=revised,
        catalog=catalog,
    ).hit


def test_one_fact_with_extra_references_cannot_cover_other_fact_group(data):
    case, catalog, candidate = case_and_candidate(data, "public-aapl-operating-income")
    _, _, delta = case_and_candidate(data, "public-aapl-operating-income-delta")
    other = delta.calculation.calculation.inputs[1].model_dump(mode="json")
    raw = case.model_dump(mode="json")
    other_slot = deepcopy(raw["answer_slots"][0])
    other_slot.update(slot_id="previous", value=other["value"], fact=other)
    raw["answer_slots"].append(other_slot)
    raw["financial_identities"].append(other["identity"])
    other_group = deepcopy(raw["evidence_groups"][0])
    other_group.update(group_id="previous", alternatives=other["sources"])
    raw["evidence_groups"].append(other_group)
    revised = Case.model_validate(raw)
    result = evaluate_groups([candidate], case=revised, catalog=catalog)
    assert result["numerator"] == 1 and result["denominator"] == 2
    assert not result["complete"]


@pytest.mark.parametrize(
    "model,name",
    (
        (SourceCatalog, "evidence-match-source-v1.schema.json"),
        (MatchCandidate, "evidence-match-candidate-v1.schema.json"),
    ),
)
def test_match_schemas_are_frozen(model, name):
    actual = json.loads((ROOT / "docs/evaluation/p3" / name).read_bytes())
    assert actual == model.model_json_schema()


@pytest.mark.parametrize("invalid", (False, True))
def test_cli_preserves_exact_question_denominator(data, tmp_path, monkeypatch, capsys, invalid):
    _, _, candidates = data
    payload = {key: [] for key in candidates}
    if invalid:
        payload.pop(next(iter(payload)))
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p3_match_evidence.py",
            str(FIXTURES / "public-gold-v2.json"),
            "--access-manifest",
            str(FIXTURES / "public-gold-v2.access.json"),
            "--catalog",
            str(FIXTURES / "match-source-v1.json"),
            "--candidates",
            str(path),
        ],
    )
    assert cli.main() == int(invalid)
    result = json.loads(capsys.readouterr().out)
    if invalid:
        assert result["status"] == "invalid_input"
    else:
        assert result["cases"] == 7 and result["required_groups"] == 11
        assert result["matched_groups"] == result["complete_cases"] == 0


def test_cli_sealed_access_denied_before_other_inputs_read(tmp_path, monkeypatch, capsys):
    access = tmp_path / "access.json"
    access.write_text(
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
    missing = tmp_path / "never-read.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p3_match_evidence.py",
            str(missing),
            "--access-manifest",
            str(access),
            "--catalog",
            str(missing),
            "--candidates",
            str(missing),
        ],
    )
    assert cli.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["error_type"] == "PermissionError" and not result["formal_acceptance"]
