"""真实候选的金额/期间/口径拒绝及来源级收入不可冒充 P2 候选。"""

# ruff: noqa: S101

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE
from record_review import payloads, project
from verify import validate_cases


def cases():
    return json.loads((BASE / "candidates.json").read_bytes())


def test_real_ixbrl_and_narrative_denominators():
    result = validate_cases(cases())
    assert result["ixbrl_amounts_verified"] == 12
    assert result["native_candidates"] == 10
    assert result["source_only_cells"] == 2
    assert result["r12_passages_verified"] == 1


@pytest.mark.parametrize(
    "field", ["amount", "currency", "period", "source", "scope", "authority", "prelabel", "math"]
)
def test_financial_or_review_boundary_tampering_is_rejected(field):
    values = cases()
    first = values[0]
    cell = first["cells"][0]
    if field == "amount":
        cell["measurement"]["value"] = "350019"
    elif field == "currency":
        cell["candidate"]["currency"] = "HKD"
    elif field == "period":
        first["periods"][1]["start"] = "2025-01-02"
    elif field == "source":
        first["source"]["sha256"] = "0" * 64
    elif field == "scope":
        cell["candidate"]["scope"] = "parent"
    elif field == "authority":
        cell["candidate"]["source_authority"] = "mda"
    elif field == "prelabel":
        first["proposed_label"] = True
    else:
        first["calculation"]["growth_difference"]["fraction"] = "0"
    with pytest.raises(ValueError):
        validate_cases(values)


def test_meta_real_source_amount_cannot_be_promoted_by_constructing_candidate():
    values = cases()
    cell = values[2]["cells"][0]
    forged = copy.deepcopy(values[0]["cells"][0]["candidate"])
    forged.update(
        value=cell["measurement"]["value"],
        scale=cell["measurement"]["scale"],
        period_start=cell["measurement"]["period_start"],
        period_end=cell["measurement"]["period_end"],
        source_concept=cell["source_concept"],
        source_cell=cell["source_cell"],
        source_table_ordinal=cell["source_table_ordinal"],
    )
    cell.update(candidate=forged, evidence_kind="native_p2_candidate")
    with pytest.raises(ValueError, match="分母不符"):
        validate_cases(values)


def test_unknown_materiality_cannot_be_filled_from_notice_judgment():
    values = cases()
    values[3]["material"] = True
    with pytest.raises(ValueError, match="未决影响"):
        validate_cases(values)


def test_r12_future_guidance_cannot_replace_actual_adoption_passage():
    values = cases()
    values[3]["source_block"]["text"] = values[3]["nearby_blocks"][-1]["text"]
    with pytest.raises(ValueError, match="原文或锚点"):
        validate_cases(values)


def response():
    return json.loads((BASE / "review-response.json").read_bytes())


def test_actual_common_reply_keeps_four_notices_but_only_two_rule_gold():
    values = cases()
    notices, gold = project(values, response())
    assert len(notices) == 4
    assert [g["rule_code"] for g in gold] == ["R06", "R12"]
    assert all(g["triggered"] for g in gold)
    assert [
        n["display_id"]
        for n in notices
        if n["rule_gold_projection"] == "deferred_direction_mismatch"
    ] == ["C1", "C3"]


@pytest.mark.parametrize("change", ["scope", "source_check", "verbatim"])
def test_review_receipt_cannot_be_replaced_by_inference(change):
    altered = response()
    if change == "scope":
        altered["case_ids_in_question"] = altered["case_ids_in_question"][:1]
    elif change == "source_check":
        altered["user_source_checked"] = False
    else:
        altered["response_exact"] = "值得提醒"
    with pytest.raises(ValueError, match="共同答复"):
        project(cases(), altered)


def test_notice_opinion_does_not_issue_r12_runtime_materiality_receipt():
    values = cases()
    notices, _ = project(values, response())
    assert values[3]["material"] is None
    assert values[3]["classification"] is None
    assert not notices[3]["material_proposition_approved"]
    assert not notices[3]["disclosure_receipt_issued"]
    assert notices[3]["runtime_qualification_open"]


def test_generated_gold_and_receipts_match_actual_response_and_frozen_files():
    expected = payloads()
    assert all((BASE / name).read_bytes() == raw for name, raw in expected.items())
    combined = json.loads(expected["combined-development-gold.json"])
    assert len(combined) == 71
    assert sum(g["triggered"] for g in combined) == 33
