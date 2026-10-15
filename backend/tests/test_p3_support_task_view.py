"""真实任务混入与命名工程错配样例；输入整理不等于模型语义已通过。"""

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_certificates import validate_certificate
from scripts.p3_support_task_view import (
    TASK_SYSTEM,
    qualify_project,
    task_view,
    validate_task_answer,
)
from scripts.p3_support_task_view_probe import bind_reviewed_labels
from scripts.p3_support_verification_probe import project_model_input

FIXTURES = Path(__file__).parent / "fixtures/p3"


def test_actual_approved_source_labels_bind_only_after_original_identity_check(monkeypatch):
    import scripts.p3_support_task_view_probe as probe

    plans = actual()[0]
    before = copy.deepcopy(plans)
    seen = []
    monkeypatch.setattr(probe, "original_train_row", lambda p, b: seen.append(p["support_label"]))
    directory = Path(__file__).resolve().parents[2] / "docs/evaluation/p3"
    labels = json.loads(
        (
            directory / "public-apple-license-source-overlay-v1/reviewed-train-labels.json"
        ).read_bytes()
    )["rows"]
    bound = bind_reviewed_labels(plans, labels, Path("unused"))
    assert seen == [p["support_label"] for p in plans]
    assert plans == before
    assert sum(p["base_support_label"] != p["support_label"] for p in bound) == 5
    assert bound[29:] == [{**p, "base_support_label": p["support_label"]} for p in plans[29:]]
    labels[1]["sample_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="reviewed_label_mismatch"):
        bind_reviewed_labels(plans, labels, Path("unused"))


def actual():
    with zipfile.ZipFile(FIXTURES / "support-fixed-conditions-train-v1.zip") as z:
        return json.loads(z.read("selected.json")), json.loads(z.read("prior-new.json"))


def remap(plan, response, view):
    result = copy.deepcopy(response)
    for certificate in result["certificates"]:
        for citation in certificate["citations"]:
            item = plan["bundle"]["items"][citation["item_index"]]
            fragment = item["source_fragments"][citation["fragment_index"]]
            found = next(
                u
                for u in view["units"]
                if u["doc_id"] == fragment["doc_id"]
                and u["quote"] == fragment["quote"]
                and u["source_type"] == item["source_type"]
                and u["table_kind"] == item["table_kind"]
                and u["locators"]
                == [{k: v for k, v in loc.items() if v is not None} for loc in fragment["locators"]]
            )
            citation.update(found["citation_ref"])
    return result


@pytest.mark.parametrize("index", range(45))
def test_all_actual_windows_keep_complete_quotes_and_positions_without_labels_or_scores(index):
    plan = actual()[0][index]
    source = plan["model_input"]
    before = copy.deepcopy(source)
    view = task_view(source)
    assert source == before
    assert set(view) == {"query", "scope_constraints", "units", "table_groups"}
    for item in source["items"]:
        for fragment in item["fragments"]:
            assert any(
                u["quote"] == fragment["quote"]
                and u["doc_id"] == fragment["doc_id"]
                and u["document_hash"] == fragment["document_hash"]
                and u["locators"] == fragment["locators"]
                and u["source_type"] == item["source_type"]
                and u["table_kind"] == item["table_kind"]
                for u in view["units"]
            )
    for unit in view["units"]:
        ref = unit["citation_ref"]
        assert (
            unit["quote"]
            == plan["bundle"]["items"][ref["item_index"]]["source_fragments"][
                ref["fragment_index"]
            ]["quote"]
        )


@pytest.mark.parametrize("pair", [5, 21, 22])
def test_actual_composite_errors_cannot_see_original_amount_question_or_numeric_constraints(pair):
    plan = actual()[0][pair]
    view = task_view(plan["model_input"])
    assert view["query"] == plan["question_input"]["text_task"]
    assert view["query"] != plan["model_input"]["query"]
    assert set(view["scope_constraints"]) <= {"allowed_doc_ids", "entity_id", "entity_name"}
    assert "deterministic_context" not in view


def test_actual_amazon_headers_and_source_cell_are_in_one_original_table_group():
    plan = actual()[0][2]
    view = task_view(plan["model_input"])
    assert len(view["units"]) < sum(len(i["fragments"]) for i in plan["model_input"]["items"])
    group = next(g for g in view["table_groups"] if g["table_ordinal"] == 37)
    quotes = [view["units"][i]["quote"] for i in group["unit_ids"]]
    assert "2025" in quotes and "Accounts payable" in quotes and "121,909" in quotes


def test_actual_cross_project_certificate_is_qualified_as_unknown_without_mutating_model_response():
    plans, rows = actual()
    plan = plans[27]
    raw = copy.deepcopy(rows[27]["response"])
    view = task_view(plan["model_input"])
    response = remap(plan, raw, view)
    result = validate_task_answer(plan["bundle"], view, response)
    qualified, receipt = qualify_project(view, result)
    assert result.decision == "supported" and raw == rows[27]["response"]
    assert qualified.decision == "unknown" and qualified.certificates == []
    assert receipt["missing"][0]["condition_indexes"] == [3]
    validate_certificate(plan["bundle"], qualified.model_dump())


def test_actual_supported_project_keeps_its_connected_native_pdf_lines():
    with zipfile.ZipFile(FIXTURES / "support-project-positive-train-v1.zip") as z:
        record = json.loads(z.read("actual.json"))
    plan = record["plan"]
    view = task_view(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))
    response = remap(plan, record["row"]["response"], view)
    result = validate_task_answer(plan["bundle"], view, response)
    qualified, receipt = qualify_project(view, result)
    assert qualified.decision == "supported" and receipt["accepted_certificate_indexes"] == [0]


def test_unshown_reference_is_rejected_even_if_it_exists_in_original_bundle():
    plans, rows = actual()
    plan = plans[27]
    view = task_view(plan["model_input"])
    response = remap(plan, rows[27]["response"], view)
    first = response["certificates"][0]["citations"][0]
    view["units"] = [
        u
        for u in view["units"]
        if u["citation_ref"]
        != {"item_index": first["item_index"], "fragment_index": first["fragment_index"]}
    ]
    with pytest.raises(ValueError, match="unexposed_reference"):
        validate_task_answer(plan["bundle"], view, response)


def test_prompt_contract_is_frozen():
    assert (
        hashlib.sha256(TASK_SYSTEM.encode()).hexdigest()
        == "b2411275d4edecbec37c745a6683f0ab0067977451a75f86a762779e5ae540cd"
    )
