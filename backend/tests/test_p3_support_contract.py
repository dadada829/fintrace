"""真实失败样例验证新编码契约；构造响应仅测代码，不当作新模型准确性。"""

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_support_certificates import certificate_score
from scripts.p3_support_contract import (
    CONTRACT_SYSTEM,
    isolated_input,
    parse_contract,
    parse_with_layout,
    response_schema,
)
from scripts.p3_support_verification_probe import project_model_input

FIXTURES = Path(__file__).parent / "fixtures/p3"


def records():
    with zipfile.ZipFile(FIXTURES / "support-contract-train-v1.zip") as z:
        return json.loads(z.read("actual.json"))


def actual45():
    with zipfile.ZipFile(FIXTURES / "support-fixed-conditions-train-v1.zip") as z:
        return json.loads(z.read("selected.json")), json.loads(z.read("prior-new.json"))


def from_legacy(plan, value):
    """仅供结构测试：显式选一个真实完整组，不修补历史替代证书。"""
    view = isolated_input(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))
    proof = [
        {"source_id": f"i{c['item_index']}:f{c['fragment_index']}", "quote": c["quote"]}
        for c in value["certificates"][0]["citations"]
    ]
    proof = list({(c["source_id"], c["quote"]): c for c in proof}.values())
    return view, {
        "input_sha256": view["input_sha256"],
        "checks": [{"query_quote": view["query"], "decision": "supported", "evidence": proof}],
    }


@pytest.mark.parametrize("index", range(45))
def test_real_inputs_keep_item_context_all_aliases_full_quotes_and_locations(index):
    plan = actual45()[0][index]
    original = copy.deepcopy(plan["model_input"])
    view = isolated_input(original)
    assert original == plan["model_input"]
    restored = copy.deepcopy(view["items"])
    ids = []
    for item in restored:
        for fragment in item["fragments"]:
            source_id = fragment.pop("source_id")
            assert source_id == f"i{item['item_index']}:f{fragment['fragment_index']}"
            ids.append(source_id)
    assert restored == original["items"]
    assert len(ids) == len(set(ids))
    schema = response_schema(view)
    assert schema["$defs"]["ContractCitation"]["properties"]["source_id"]["enum"] == ids
    assert "decision" not in schema["properties"] and "certificates" not in schema["properties"]


@pytest.mark.parametrize("index", [5, 11, 19, 21, 22])
def test_real_amount_regressions_cannot_echo_amount_condition_as_query_anchor(index):
    plan = actual45()[0][index]
    view = isolated_input(plan["model_input"])
    assert view["query"] == plan["question_input"]["text_task"]
    assert view["query"] != plan["model_input"]["query"]
    assert set(view["constraints"]) <= {"allowed_doc_ids", "entity_id", "entity_name"}
    assert "deterministic_context" not in view and "task_scope" not in view
    bad = {
        "input_sha256": view["input_sha256"],
        "checks": [
            {"query_quote": plan["model_input"]["query"], "decision": "unknown", "evidence": []}
        ],
    }
    with pytest.raises(ValueError, match="full_question_missing"):
        parse_contract(plan["bundle"], view, bad)


def test_real_table_joint_checks_form_one_certificate_and_keep_native_score_attribution():
    plan, old = actual45()[0][3], actual45()[1][3]["response"]
    view, response = from_legacy(plan, old)
    anchor = "period header"
    assert view["query"].count(anchor) == 1
    header = next(
        (item, f) for item in view["items"] for f in item["fragments"] if f["quote"] == "2025"
    )
    response["checks"].append(
        {
            "query_quote": anchor,
            "decision": "supported",
            "evidence": [{"source_id": header[1]["source_id"], "quote": header[1]["quote"]}],
        }
    )
    result = parse_contract(plan["bundle"], view, response)
    assert result.decision == "supported" and len(result.certificates) == 1
    assert result.conditions[0].text == view["query"]
    assert {i for c in result.certificates[0].citations for i in c.condition_indexes} == {0, 1}
    assert certificate_score(plan["bundle"], plan["path"], result) is not None
    response["checks"][1]["evidence"] = []
    with pytest.raises(ValueError, match="check_evidence_inconsistent"):
        parse_contract(plan["bundle"], view, response)


@pytest.mark.parametrize("decision", ["unsupported", "unknown"])
def test_final_decision_is_derived_without_a_second_contradictory_field(decision):
    record = records()["pro_cases"][1]
    assert record["index"] == 17
    old = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    assert old["decision"] == "unsupported" and all(
        c["decision"] == "supported" for c in old["conditions"]
    )
    view = isolated_input(record["plan"]["model_input"])
    value = {
        "input_sha256": view["input_sha256"],
        "checks": [{"query_quote": view["query"], "decision": decision, "evidence": []}],
    }
    parsed = parse_contract(record["plan"]["bundle"], view, value)
    assert parsed.decision == decision and parsed.certificates == []
    value["decision"] = "supported"
    with pytest.raises(ValidationError):
        parse_contract(record["plan"]["bundle"], view, value)


def test_actual_wrong_fragment_is_rejected_even_in_a_partial_positive_check():
    record = records()["pro_cases"][0]
    assert record["index"] == 12
    plan = record["plan"]
    view = isolated_input(plan["model_input"])
    old = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    citation = old["certificates"][0]["citations"][-1]
    value = {
        "input_sha256": view["input_sha256"],
        "checks": [
            {"query_quote": view["query"], "decision": "unknown", "evidence": []},
            {
                "query_quote": "Additional paid-in capital",
                "decision": "supported",
                "evidence": [
                    {
                        "source_id": f"i{citation['item_index']}:f{citation['fragment_index']}",
                        "quote": citation["quote"],
                    }
                ],
            },
        ],
    }
    with pytest.raises(ValueError, match="quote_not_in_named_source") as failure:
        parse_contract(plan["bundle"], view, value)
    assert failure.value.details == {
        "code": "support_contract_quote_not_in_named_source",
        "check_index": 1,
        "evidence_index": 0,
        "source_id": "i0:f3",
    }


def test_complete_question_cannot_be_replaced_by_an_easy_subset_or_unasked_condition():
    plan = records()["incoming_positive_cases"][0]["plan"]
    view = isolated_input(project_model_input(plan["bundle"], plan["model_input"]["constraints"]))
    value = {
        "input_sha256": view["input_sha256"],
        "checks": [{"query_quote": "Intel", "decision": "unknown", "evidence": []}],
    }
    with pytest.raises(ValueError, match="full_question_missing"):
        parse_contract(plan["bundle"], view, value)
    value["checks"][0]["query_quote"] = view["query"]
    value["checks"].append(
        {"query_quote": "Earnings per share", "decision": "unknown", "evidence": []}
    )
    with pytest.raises(ValueError, match="question_anchor_invalid"):
        parse_contract(plan["bundle"], view, value)


def test_response_input_hash_and_unshown_source_cannot_drift():
    record = records()["incoming_positive_cases"][0]
    plan = record["plan"]
    view, value = from_legacy(plan, record["row"]["response"])
    value["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="response_for_other_input"):
        parse_contract(plan["bundle"], view, value)
    value["input_sha256"] = view["input_sha256"]
    value["checks"][0]["evidence"][0]["source_id"] = "i999:f999"
    with pytest.raises(ValueError, match="unexposed_source_id"):
        parse_contract(plan["bundle"], view, value)
    view["items"][0]["fragments"][0]["quote"] += " altered"
    with pytest.raises(ValueError, match="input_changed"):
        response_schema(view)


def test_payload_cannot_rebind_source_id_even_after_rehashing():
    plan = actual45()[0][0]
    view = isolated_input(plan["model_input"])
    view["items"][0]["fragments"][0]["source_id"] = "i999:f999"
    view["input_sha256"] = canonical_sha256({k: v for k, v in view.items() if k != "input_sha256"})
    with pytest.raises(ValueError, match="source_id_changed"):
        response_schema(view)


@pytest.mark.parametrize("index", [30, 42])
def test_actual_layout_failures_restore_only_same_source_without_new_model_call(index):
    record = next(r for r in records()["pro_cases"] if r["index"] == index)
    raw = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    view, value = from_legacy(record["plan"], raw)
    before = copy.deepcopy(value)
    result, receipt = parse_with_layout(record["plan"]["bundle"], view, value)
    assert result.decision == "supported" and value == before
    assert receipt["source_quote_spans"] and receipt["model_calls"] == 0
    assert receipt["conditions_verdicts_and_source_ids_unchanged"]


def test_prompt_is_frozen():
    assert (
        hashlib.sha256(CONTRACT_SYSTEM.encode()).hexdigest()
        == "be6a4636fa8270f22effd00d4fbde321f7b60c033778ad3352518e20942016f5"
    )
