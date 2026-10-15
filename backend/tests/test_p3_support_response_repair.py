"""格式修复的否定上限、原文边界、预算与失败留痕。"""

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import p3_support_verification_probe as probe
from scripts.p3_adopted_protocol import ROOT, load_adopted
from scripts.p3_support_incremental_probe import select_unfinished
from scripts.p3_support_response_repair import (
    initial_response,
    repair_one,
    repair_request,
    validate_model_configuration,
    validate_repair,
)


def original_bundle():
    # 校验器边界用最小材料；真实冻结引文已由 test_p3_support_certificates 覆盖。
    return {
        "items": [
            {
                "source_type": "narrative",
                "source_fragments": [{"quote": "原始披露段落"}],
                "rerank_score": 0.8,
            }
        ]
    }


def supported():
    return {
        "decision": "supported",
        "conditions": [{"text": "所问关系", "decision": "supported"}],
        "certificates": [
            {
                "citations": [
                    {
                        "item_index": 0,
                        "fragment_index": 0,
                        "condition_indexes": [0],
                        "quote": "原始披露段落",
                    }
                ]
            }
        ],
    }


def provider(value, finish="stop"):
    return {
        "choices": [
            {"finish_reason": finish, "message": {"content": json.dumps(value, ensure_ascii=False)}}
        ],
        "usage": {"total_tokens": 15},
    }


def invalid_original():
    value = supported()
    value["certificates"][0]["citations"][0]["quote"] = "模型改写的错误引文"
    return {
        "support_label": 0,
        "http_attempts": [
            {"http_status": 200, "response_text": json.dumps(provider(value), ensure_ascii=False)}
        ],
    }


@pytest.mark.parametrize("ceiling", ["unsupported", "unknown"])
def test_repair_cannot_upgrade_original_negative_even_when_certificate_exists(ceiling):
    with pytest.raises(ValueError, match="cannot_upgrade"):
        validate_repair(original_bundle(), supported(), ceiling)


def test_original_decision_comes_from_model_output_and_never_gold_label():
    row = invalid_original()
    text, decision = initial_response(row)
    assert decision == "supported" and row["support_label"] == 0
    row["support_label"] = 1
    assert initial_response(row) == (text, decision)


@pytest.mark.parametrize("damage", ["missing", "truncated", "no_decision"])
def test_incomplete_original_cannot_be_replaced_by_fabricated_positive(damage):
    row = invalid_original()
    if damage == "missing":
        row["http_attempts"] = []
    elif damage == "truncated":
        row["http_attempts"][0]["response_text"] = json.dumps(provider(supported(), "length"))
    else:
        row["http_attempts"][0]["response_text"] = json.dumps(provider({}))
    with pytest.raises(ValueError, match="support_repair_"):
        initial_response(row)


def test_feedback_preserves_full_input_and_excludes_selection_labels_and_scores():
    data = {"query": "问题中的全部条件", "items": [{"quote": "完整原文" * 10000}]}
    request = repair_request(
        data, "原始模型响应", "supported", "support_quote_not_in_original", "deepseek-flash"
    )
    assert json.loads(request["messages"][1]["content"]) == data
    assert request["messages"][2]["content"] == "原始模型响应"
    assert "support_label" not in json.dumps(request)
    assert "0.943" not in json.dumps(request)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["recovered", "still_invalid", "transport", "negative_upgrade"])
async def test_bounded_repair_retains_failures_and_never_retries_transport(mode):
    original = invalid_original()
    if mode == "negative_upgrade":
        value = supported()
        value["decision"] = "unsupported"  # 矛盾证书原样保留，修复不能把它升级。
        original["http_attempts"][0]["response_text"] = json.dumps(provider(value))
    before = copy.deepcopy(original)
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        if mode == "transport":
            raise httpx.ReadTimeout("simulated", request=request)
        value = supported()
        if mode == "still_invalid":
            value["certificates"][0]["citations"][0]["quote"] = "仍然不在原文"
        return httpx.Response(200, json=provider(value))

    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://api.deepseek.com/v1",
        llm_api_key="test-placeholder",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result, attempts = await repair_one(
            client, config, {"query": "公开问题"}, original_bundle(), original
        )
    assert original == before
    assert len(calls) == len(attempts) == (1 if mode in {"recovered", "transport"} else 2)
    assert all("seconds" in a for a in attempts)
    assert (result is not None) == (mode == "recovered")
    if mode != "recovered":
        assert all("error_type" in a for a in attempts)
    assert "test-placeholder" not in json.dumps(attempts)


@pytest.mark.parametrize(
    "base",
    [
        "http://tokenflux.dev/v1",
        "https://tokenflux.dev",
        "https://tokenflux.dev/v1?target=elsewhere",
        "https://tokenflux.dev.example/v1",
    ],
)
def test_tokenflux_endpoint_must_match_exact_authorized_https_base(base):
    config = SimpleNamespace(
        llm_model="deepseek-flash", llm_base_url=base, llm_api_key="test-placeholder"
    )
    with pytest.raises(ValueError, match="adopted_model_changed"):
        validate_model_configuration(config)


def test_explicitly_requested_tokenflux_model_route_is_allowed():
    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://tokenflux.dev/v1",
        llm_api_key="test-placeholder",
    )
    validate_model_configuration(config)


@pytest.mark.asyncio
async def test_fresh_trial_keeps_valid_initial_result_and_repairs_only_invalid_response(
    tmp_path, monkeypatch
):
    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://tokenflux.dev/v1",
        llm_api_key="test-placeholder",
        file=SimpleNamespace(llm=SimpleNamespace(timeout_s=60)),
    )
    monkeypatch.setattr(probe, "ConfigManager", lambda: config)
    called = []

    async def recover(client, config, payload, bundle, original):
        called.append(payload["query"])
        return validate_repair(bundle, supported(), "supported"), [
            {"http_status": 200, "seconds": 0}
        ]

    monkeypatch.setattr(probe, "repair_one", recover)

    async def invoke(client, config, payload, attempts):
        value = supported()
        if payload["query"] == "问题1":
            value["certificates"][0]["citations"][0]["quote"] = "错误改写"
        attempts.append(
            {"http_status": 200, "seconds": 0, "response_text": json.dumps(provider(value))}
        )
        return value, {"total_tokens": 15}

    monkeypatch.setattr(probe, "invoke", invoke)
    plans = [
        {
            "query_id": str(i),
            "split": "train",
            "path": "rerank",
            "actual_path": "rerank",
            "support_label": 1,
            "score": 0.8,
            "native_item_scores": [0.8],
            "bundle": original_bundle(),
            "model_input": {"query": "问题" + str(i), "requirements": ["text_support"]},
        }
        for i in range(2)
    ]
    before = copy.deepcopy(plans)
    calibration = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
    result = await probe.measure(plans, tmp_path, calibration)
    assert plans == before and called == ["问题1"]
    assert result["model_calls"] == 2 and result["failed_or_not_executed"] == 0
    assert (
        result["initial_protocol_errors"]
        == result["recovered_protocol_errors"]
        == result["format_repair_http_attempts"]
        == 1
    )
    row = json.loads((tmp_path / "samples/000.json").read_bytes())
    assert row["response"] == supported() and row["repair_attempts"] == []
    repaired = json.loads((tmp_path / "samples/001.json").read_bytes())
    assert repaired["initial_response"] != repaired["response"]
    assert repaired["response"] == supported() and repaired["certificate_score"] == 0.8


def test_incremental_selection_preserves_all_valid_states_unknown_and_numeric_bypass():
    states = ["supported", "unsupported", "unknown", "not_applicable", "failed", "readiness_failed"]
    rows = [
        {
            "query_id": str(i),
            "path": "rerank",
            "split": "train",
            "verification": v,
            "status": "measurement_error" if i == 4 else "not_executed" if i == 5 else "executed",
        }
        for i, v in enumerate(states)
    ]
    plans = [
        {**r, "model_input": {"requirements": [] if i == 3 else ["text_support"]}}
        for i, r in enumerate(rows)
    ]
    selected = select_unfinished(plans, rows)
    assert [p["original_window_index"] for p in selected] == [4, 5]
    selected[0]["model_input"]["requirements"].clear()
    assert plans[4]["model_input"]["requirements"] == ["text_support"]
    with pytest.raises(ValueError, match="denominator_mismatch"):
        select_unfinished(plans, rows[:-1])
    rows[4]["split"] = "dev"
    plans[4]["split"] = "dev"
    with pytest.raises(ValueError, match="non_train"):
        select_unfinished(plans, rows)


@pytest.mark.asyncio
async def test_incremental_measurement_uses_actual_subset_size_and_never_fits_mixed_thresholds(
    tmp_path, monkeypatch
):
    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://tokenflux.dev/v1",
        llm_api_key="test-placeholder",
        file=SimpleNamespace(llm=SimpleNamespace(timeout_s=60)),
    )
    monkeypatch.setattr(probe, "ConfigManager", lambda: config)

    async def invoke(client, config, payload, attempts):
        attempts.append({"http_status": 200})
        return supported(), {}

    monkeypatch.setattr(probe, "invoke", invoke)

    def forbidden_fit(*args):
        raise AssertionError("incremental endpoint samples must not be fitted together")

    monkeypatch.setattr(probe, "fit_combined_train", forbidden_fit)
    plan = {
        "query_id": "unfinished",
        "split": "train",
        "path": "rerank",
        "actual_path": "rerank",
        "support_label": 1,
        "score": 0.8,
        "native_item_scores": [0.8],
        "bundle": original_bundle(),
        "model_input": {"requirements": ["text_support"]},
    }
    result = await probe.measure([plan], tmp_path, None, fit_diagnostic=False)
    contract = json.loads((tmp_path / "model-contract.json").read_bytes())
    assert result["registered"] == result["model_calls"] == contract["logical_calls_planned"] == 1
    assert result["train_fit"] == {
        "not_fitted": "incremental_cross_endpoint_protocol_measurement_only"
    }
