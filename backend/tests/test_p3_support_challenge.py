"""对真实支持证书只追加独立检查，保留原文与未执行分母。"""

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_challenge import (
    CHALLENGE_SYSTEM,
    challenge_input,
    validate_challenge,
)
from scripts.p3_support_conditions import EVIDENCE_SYSTEM, QUESTION_SYSTEM, freeze_conditions

FIXTURE = Path(__file__).parent / "fixtures/p3/support-fixed-conditions-train-v1.zip"


def actual(pair):
    with zipfile.ZipFile(FIXTURE) as archive:
        plan = json.loads(archive.read("selected.json"))[pair]
        response = json.loads(archive.read("prior-new.json"))[pair]["response"]
    task = plan["question_input"]["text_task"]
    frozen = freeze_conditions(
        plan["question_input"],
        {"conditions": [{"text": task, "query_quote": task, "kind": "relation"}]},
    )
    return plan, frozen, response


@pytest.mark.parametrize("pair", [5, 6, 16, 22, 25, 27])
def test_real_false_acceptance_packet_keeps_original_quotes_but_not_original_decision(pair):
    plan, frozen, response = actual(pair)
    before = copy.deepcopy((plan, frozen, response))
    payload = challenge_input(plan["model_input"], frozen, response)
    assert (plan, frozen, response) == before
    assert set(payload) == {
        "text_task",
        "constraints",
        "task_scope",
        "conditions",
        "witnesses",
        "certificate_groups",
    }
    assert len(payload["conditions"]) == 1
    for witness in payload["witnesses"]:
        source = plan["bundle"]["items"][witness["item_index"]]["source_fragments"][
            witness["fragment_index"]
        ]
        assert witness["quote"] in source["quote"]
        assert witness["doc_id"] == source["doc_id"]


def test_original_negative_cannot_be_retried_or_upgraded_by_challenge():
    plan, frozen, response = actual(2)
    with pytest.raises(ValueError, match="negative_upgrade_forbidden"):
        challenge_input(plan["model_input"], frozen, response)


def test_direction_gap_in_actual_intel_certificate_blocks_support_without_changing_source():
    plan, frozen, response = actual(22)
    payload = challenge_input(plan["model_input"], frozen, response)
    check = {
        "certificate_index": 0,
        "condition_index": 0,
        "requested_relation": "Intel uses third-party foundry capacity",
        "observed_relation": "Intel provides foundry services to third-party customers",
        "verdict": "not_entailed",
        "missing_or_conflicting": "Supply and demand directions differ",
        "witness_indexes": [0],
    }
    result, decision, accepted = validate_challenge(payload, {"checks": [check]})
    assert decision == "unsupported" and result.checks[0].verdict == "not_entailed"
    assert accepted == []
    assert response["decision"] == "supported"


@pytest.mark.parametrize(
    "mutation", ["missing", "duplicate", "invalid_index", "no_witness", "contradictory", "no_gap"]
)
def test_incomplete_or_contradictory_challenge_never_passes(mutation):
    plan, frozen, response = actual(22)
    payload = challenge_input(plan["model_input"], frozen, response)
    check = {
        "certificate_index": 0,
        "condition_index": 0,
        "requested_relation": "requested relation",
        "observed_relation": "quoted relation",
        "verdict": "entailed",
        "missing_or_conflicting": "",
        "witness_indexes": [0],
    }
    checks = [check]
    if mutation == "missing":
        checks = []
    elif mutation == "duplicate":
        checks.append(copy.deepcopy(check))
    elif mutation == "invalid_index":
        check["witness_indexes"] = [-1]
    elif mutation == "no_witness":
        check["witness_indexes"] = []
    elif mutation == "contradictory":
        check["missing_or_conflicting"] = "missing relationship"
    else:
        check["verdict"] = "uncertain"
    with pytest.raises(ValueError):
        validate_challenge(payload, {"checks": checks})


def test_prompt_contracts_are_frozen():
    expected = [
        "e94fc4a1581e9d3d4a37cccbc87f400dd270199ee975d47e746c7d8652d414fa",
        "5d3702df6985f30679b8008c80c3e2966531da892f4bd6321f615cc3153a5f24",
        "280a9737fb9d916219d6ecac2a18644f8810c3737fec6c2cee9bc5d13cf82723",
    ]
    assert [
        hashlib.sha256(s.encode()).hexdigest()
        for s in (QUESTION_SYSTEM, EVIDENCE_SYSTEM, CHALLENGE_SYSTEM)
    ] == expected


def test_rejected_certificate_cannot_borrow_another_groups_witness():
    plan, frozen, response = actual(22)
    payload = challenge_input(plan["model_input"], frozen, response)
    payload["witnesses"].append(copy.deepcopy(payload["witnesses"][0]))
    payload["certificate_groups"] = [[0], [1]]
    checks = [
        {
            "certificate_index": 0,
            "condition_index": 0,
            "requested_relation": "inbound capacity",
            "observed_relation": "outbound service",
            "verdict": "not_entailed",
            "missing_or_conflicting": "direction differs",
            "witness_indexes": [0],
        },
        {
            "certificate_index": 1,
            "condition_index": 0,
            "requested_relation": "relation",
            "observed_relation": "relation",
            "verdict": "entailed",
            "missing_or_conflicting": "",
            "witness_indexes": [1],
        },
    ]
    _, decision, accepted = validate_challenge(payload, {"checks": checks})
    assert decision == "supported" and accepted == [1]
    checks[0]["witness_indexes"] = [1]
    with pytest.raises(ValueError, match="cross_certificate_witness"):
        validate_challenge(payload, {"checks": checks})
