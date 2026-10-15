"""固定条件修复使用实际 29 项 Train 和独立控制，不把结构检查当语义证明。"""

import copy
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_certificates import SupportResponse
from scripts.p3_support_conditions import (
    ask_json,
    freeze_conditions,
    question_payload,
    validate_frozen_answer,
)
from scripts.p3_support_conditions_probe import measure, outcomes

FIXTURE = Path(__file__).parent / "fixtures/p3/support-fixed-conditions-train-v1.zip"


def material(name="selected.json"):
    with zipfile.ZipFile(FIXTURE) as archive:
        return json.loads(archive.read(name))


def frozen(question):
    task = question["text_task"]
    return freeze_conditions(
        question, {"conditions": [{"text": task, "query_quote": task, "kind": "relation"}]}
    )


@pytest.mark.parametrize("index", range(45))
def test_actual_question_stage_excludes_all_evidence_labels_and_scores(index):
    plan = material()[index]
    before = copy.deepcopy(plan["model_input"])
    question = question_payload(plan["model_input"])
    assert question == plan["question_input"]
    assert set(question) == {"original_query", "text_task", "constraints", "task_scope"}
    assert plan["model_input"] == before
    assert question["text_task"] in question["original_query"]


@pytest.mark.parametrize("pair", [5, 21, 22])
def test_actual_composite_regressions_keep_amount_out_of_text_task(pair):
    plan = material()[pair]
    task = plan["question_input"]["text_task"]
    assert task != plan["model_input"]["query"]
    assert (
        "Cash generated" not in task and "Cash used" not in task and "Earnings (loss)" not in task
    )
    assert frozen(plan["question_input"])["conditions"][0]["text"] == task


def test_actual_diagnostic_control_does_not_need_a_numeric_subquestion_marker():
    plan = next(
        p
        for p in material()
        if p["cohort"] == "negative_control"
        and "2028" in p["question_input"]["text_task"]
        and p["model_input"]["task_scope"]["route"] == "composite"
    )
    assert plan["question_input"]["text_task"] == plan["model_input"]["query"]


def test_unrecognized_non_diagnostic_composite_fails_without_guessing():
    payload = copy.deepcopy(material()[5]["model_input"])
    payload["query"] = payload["query"].split(" Also")[0]
    payload["task_scope"]["intent"] = "numeric"
    with pytest.raises(ValueError, match="composite_task_unresolved"):
        question_payload(payload)


def test_generated_conditions_cannot_silently_drop_full_original_task_or_add_unanchored_text():
    question = material()[22]["question_input"]
    task = question["text_task"]
    generated = {
        "conditions": [
            {"text": "manufacturing", "query_quote": "manufacturing", "kind": "relation"}
        ]
    }
    result = freeze_conditions(question, generated)
    assert result["conditions"][0]["text"] == task
    generated["conditions"][0]["query_quote"] = "not in original question"
    with pytest.raises(ValueError, match="question_anchor_invalid"):
        freeze_conditions(question, generated)


@pytest.mark.parametrize("pair", [5, 6, 16, 22, 25, 27])
def test_actual_false_acceptances_cannot_supply_their_own_reduced_conditions(pair):
    plan, response = material()[pair], material("prior-new.json")[pair]["response"]
    contract = frozen(plan["question_input"])
    assert response["decision"] == "supported" and plan["support_label"] == 0
    with pytest.raises(ValueError, match="frozen_requirements_changed"):
        validate_frozen_answer(plan["bundle"], contract, response)


def test_contract_mutation_is_rejected_even_when_response_matches_mutation():
    plan, response = material()[5], material("prior-new.json")[5]["response"]
    contract = frozen(plan["question_input"])
    contract["conditions"][0]["text"] = response["conditions"][0]["text"]
    with pytest.raises(ValueError, match="frozen_digest_changed"):
        validate_frozen_answer(plan["bundle"], contract, response)


@pytest.mark.asyncio
async def test_failed_question_contract_preserves_all_windows_and_reuses_only_identical_questions(
    tmp_path, monkeypatch
):
    calls = []

    async def failed(*args):
        calls.append(args[3])
        return None, []

    monkeypatch.setattr("scripts.p3_support_conditions_probe.ask_json", failed)
    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://tokenflux.dev/v1",
        file=SimpleNamespace(llm=SimpleNamespace(timeout_s=1)),
    )
    plans = material()
    result = await measure(plans, tmp_path, config)
    assert len(calls) == len({p["question_key"] for p in plans}) == 24
    assert sum(g["registered"] for g in result["outcomes"].values()) == 45
    assert sum(g["failed_or_not_executed"] for g in result["outcomes"].values()) == 45
    assert not list((tmp_path / "inputs").glob("*"))


def test_failure_is_not_counted_as_valid_negative_and_native_score_cannot_change():
    plans = material()[:1]
    row = {**copy.deepcopy(plans[0]), "status": "measurement_error", "verification": "failed"}
    result = outcomes(plans, [row])["repair"]
    assert result == {"registered": 1, "failed_or_not_executed": 1}
    row["score"] = 0
    with pytest.raises(ValueError, match="identity_changed"):
        outcomes(plans, [row])


@pytest.mark.asyncio
async def test_format_repair_cannot_upgrade_initial_negative_and_never_reuses_old_text():
    negative = copy.deepcopy(material("prior-new.json")[2]["response"])
    assert negative["decision"] == "unsupported"
    positive = {**negative, "decision": "supported"}
    bodies = [negative, positive]
    count = 0

    def response(request):
        nonlocal count
        count += 1
        if count == 3:
            return httpx.Response(200, json={"choices": [{"finish_reason": "length"}]})
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps(bodies[count - 1])}}
                ]
            },
        )

    def validator(value):
        if value["decision"] == "unsupported":
            raise ValueError("frozen_conditions_changed")
        return SupportResponse.model_validate(value)

    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://tokenflux.dev/v1",
        llm_api_key="test-placeholder",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
        result, trace = await ask_json(client, config, "test", {}, SupportResponse, validator)
    assert result is None and len(trace) == 3
    assert trace[1]["reason_code"] == "support_conditions_negative_upgrade_forbidden"
    assert trace[2]["reason_code"] == "support_conditions_response_incomplete"
