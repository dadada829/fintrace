"""真实流入/流出证据验证限定方向资格；不作为跨家族泛化成绩。"""

import copy
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_certificates import certificate_score, validate_certificate
from scripts.p3_support_contract import isolated_input
from scripts.p3_support_relations import (
    incoming_capacity,
    qualify_foundry_direction,
    qualify_project_scope,
)
from scripts.p3_support_verification_probe import project_model_input

FIXTURE = Path(__file__).parent / "fixtures/p3/support-contract-train-v1.zip"


def records():
    with zipfile.ZipFile(FIXTURE) as z:
        return json.loads(z.read("actual.json"))


@pytest.mark.parametrize("index", range(6))
def test_all_actual_positive_capacity_certificates_still_have_a_supported_group(index):
    record = records()["incoming_positive_cases"][index]
    plan, raw = record["plan"], record["row"]["response"]
    result = validate_certificate(plan["bundle"], raw)
    query = isolated_input(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))[
        "query"
    ]
    qualified, receipt = qualify_foundry_direction(query, plan["bundle"], result)
    assert qualified.decision == "supported" and receipt["accepted_certificate_indexes"]
    assert raw == record["row"]["response"]
    assert certificate_score(plan["bundle"], plan["path"], qualified) is not None


def test_actual_pro_direction_false_acceptance_keeps_model_decision_and_qualifies_unknown():
    record = next(r for r in records()["pro_cases"] if r["index"] == 22)
    plan = record["plan"]
    original = copy.deepcopy(record["row"]["response"])
    raw = validate_certificate(plan["bundle"], original)
    query = isolated_input(plan["model_input"])["query"]
    result, receipt = qualify_foundry_direction(query, plan["bundle"], raw)
    assert raw.decision == "supported" and original == record["row"]["response"]
    assert result.decision == "unknown" and result.certificates == []
    assert receipt["rejected_certificate_indexes"] == [0]
    assert certificate_score(plan["bundle"], plan["path"], result) is None


def test_incoming_source_elsewhere_in_bundle_cannot_rescue_an_outgoing_only_certificate():
    record = records()["incoming_positive_cases"][0]
    plan = record["plan"]
    quote = next(
        c["quote"]
        for r in records()["pro_cases"]
        if r["index"] == 22
        for c in r["row"]["response"]["certificates"][0]["citations"]
    )
    target = next(
        (i, j)
        for i, item in enumerate(plan["bundle"]["items"])
        for j, f in enumerate(item["source_fragments"])
        if quote in f["quote"]
    )
    value = copy.deepcopy(record["row"]["response"])
    value["certificates"] = [
        {
            "citations": [
                {
                    "item_index": target[0],
                    "fragment_index": target[1],
                    "condition_indexes": list(range(len(value["conditions"]))),
                    "quote": quote,
                }
            ]
        }
    ]
    assert any(
        incoming_capacity(c["quote"])
        for group in record["row"]["response"]["certificates"]
        for c in group["citations"]
    )
    result, _ = qualify_foundry_direction(
        plan["model_input"]["query"], plan["bundle"], validate_certificate(plan["bundle"], value)
    )
    assert result.decision == "unknown"


def test_actual_cross_project_quotes_cannot_hide_under_one_whole_question_check():
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-fixed-conditions-train-v1.zip"
    ) as z:
        plan = json.loads(z.read("selected.json"))[27]
        value = json.loads(z.read("prior-new.json"))[27]["response"]
    assert value["decision"] == "supported"
    view = isolated_input(plan["model_input"])
    value["conditions"] = [{"text": view["query"], "decision": "supported"}]
    for certificate in value["certificates"]:
        for citation in certificate["citations"]:
            citation["condition_indexes"] = [0]
    before = validate_certificate(plan["bundle"], value)
    result, receipt = qualify_project_scope(plan["bundle"], view, before)
    assert result.decision == "unknown" and before.decision == "supported"
    assert receipt["rejected"][0]["unlinked_citation_indexes"]


def test_actual_legacy_project_overcitation_is_explicitly_a_conservative_rejection():
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-project-positive-train-v1.zip"
    ) as z:
        record = json.loads(z.read("actual.json"))
    plan = record["plan"]
    view = isolated_input(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))
    result, receipt = qualify_project_scope(
        plan["bundle"], view, validate_certificate(plan["bundle"], record["row"]["response"])
    )
    assert result.decision == "unknown" and receipt["rejected"][0]["unlinked_citation_indexes"] == [
        4
    ]


def test_actual_complete_connected_project_subgroup_stays_supported():
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-project-positive-train-v1.zip"
    ) as z:
        record = json.loads(z.read("actual.json"))
    plan = record["plan"]
    value = copy.deepcopy(record["row"]["response"])
    value["certificates"][0]["citations"] = value["certificates"][0]["citations"][:3]
    validated = validate_certificate(plan["bundle"], value)
    view = isolated_input(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))
    result, _ = qualify_project_scope(plan["bundle"], view, validated)
    assert result.decision == "supported"


@pytest.mark.parametrize(
    "replacement", ["we have not utilized", "we may utilize", "if we utilized"]
)
def test_actual_positive_clause_mutations_do_not_turn_negation_or_hypothesis_into_actual_use(
    replacement,
):
    quote = next(
        c["quote"]
        for group in records()["incoming_positive_cases"][0]["row"]["response"]["certificates"]
        for c in group["citations"]
        if incoming_capacity(c["quote"])
    )
    assert "we have strategically utilized" in quote
    assert not incoming_capacity(quote.replace("we have strategically utilized", replacement))
