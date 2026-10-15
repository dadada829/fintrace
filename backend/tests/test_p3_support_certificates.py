"""真实冻结引文、同组原生分值、失败分母及模型输入隔离。"""

import copy
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import p3_support_verification_probe as probe
from scripts.p3_adopted_protocol import ROOT, load_adopted
from scripts.p3_gold_contract import content_sha256
from scripts.p3_support_certificates import (
    certificate_score,
    combined_metrics,
    fit_combined_train,
    validate_certificate,
)
from scripts.p3_support_verification_probe import invoke, model_input

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest


def frozen(name):
    folder = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"
    index = json.loads((folder / "calibration-measurement-v2-results-index.json").read_bytes())
    record = next(r for r in index["members"] if r["path"] == name)
    with zipfile.ZipFile(folder / record["part"]) as archive:
        raw = archive.read(name)
    assert content_sha256(raw) == record["sha256"]
    return json.loads(raw)


@pytest.fixture
def bundle():
    return frozen("run/samples/064.json")["bundle"]


def response(bundle, index=0):
    return {
        "decision": "supported",
        "conditions": [{"text": "测试引用与原文逐字绑定，不断言语义为真", "decision": "supported"}],
        "certificates": [
            {
                "citations": [
                    {
                        "item_index": index,
                        "fragment_index": 0,
                        "condition_indexes": [0],
                        "quote": bundle["items"][index]["source_fragments"][0]["quote"],
                    }
                ]
            }
        ],
    }


def test_real_frozen_quote_is_preserved_exactly(bundle):
    result = validate_certificate(bundle, response(bundle))
    assert (
        result.certificates[0].citations[0].quote
        == bundle["items"][0]["source_fragments"][0]["quote"]
    )


@pytest.mark.parametrize(
    "damage",
    [
        "quote",
        "item",
        "fragment",
        "condition",
        "empty",
        "bool",
        "missing",
        "negative",
        "mixed",
        "extra",
    ],
)
def test_fabricated_or_incomplete_certificates_fail_closed(bundle, damage):
    value = response(bundle)
    citation = value["certificates"][0]["citations"][0]
    if damage == "quote":
        citation["quote"] += "不在原文中的伪造结论"
    elif damage == "item":
        citation["item_index"] = len(bundle["items"])
    elif damage == "fragment":
        citation["fragment_index"] = 99999
    elif damage == "condition":
        citation["condition_indexes"] = [-1]
    elif damage == "empty":
        citation["quote"] = " "
    elif damage == "bool":
        citation["item_index"] = True
    elif damage == "missing":
        value["conditions"].append({"text": "尚未被引用覆盖的条件", "decision": "supported"})
    elif damage == "negative":
        value["decision"] = "unsupported"
    elif damage == "mixed":
        value["conditions"][0]["decision"] = "unknown"
    else:
        value["confidence"] = 1
    with pytest.raises(ValueError):
        validate_certificate(bundle, value)


@pytest.mark.parametrize("path", ["rerank", "rrf", "lexical", "vector"])
def test_high_scoring_unrelated_item_cannot_lend_score_to_cited_item(bundle, path):
    field = "rrf_score" if path == "rrf" else "rerank_score"
    if path in {"rerank", "rrf"}:
        bundle["items"][0][field], bundle["items"][1][field] = 0.99, 0.2
    else:
        suffix = "_vector" if path == "vector" else "_lexical"
        bundle["items"][0]["channel_scores"] = {
            "narrative" + suffix: 0.01 if path == "vector" else 0.99
        }
        bundle["items"][1]["channel_scores"] = {
            "narrative" + suffix: 0.9 if path == "vector" else 0.2
        }
    result = validate_certificate(bundle, response(bundle, 1))
    score = certificate_score(bundle, path, result)
    assert score == (0.9 if path == "vector" else 0.2)
    row = {
        "support_label": 1,
        "status": "executed",
        "score": 0.01 if path == "vector" else 0.99,
        "certificate_score": score,
    }
    assert combined_metrics([row], 0.5, path)["true_positive"] == 0


def test_joint_support_uses_weakest_cited_item_and_preserves_alternatives(bundle):
    bundle["items"][0]["rerank_score"] = 0.9
    bundle["items"][1]["rerank_score"] = 0.2
    value = response(bundle)
    value["conditions"].append({"text": "需要第二段依据", "decision": "supported"})
    second = response(bundle, 1)["certificates"][0]["citations"][0]
    second["condition_indexes"] = [1]
    value["certificates"][0]["citations"].append(second)
    result = validate_certificate(bundle, value)
    assert certificate_score(bundle, "rerank", result) == 0.2


def test_unknown_rejects_without_imputing_a_score(bundle):
    result = validate_certificate(
        bundle,
        {
            "decision": "unknown",
            "conditions": [{"text": "无法确定", "decision": "unknown"}],
            "certificates": [],
        },
    )
    assert certificate_score(bundle, "rerank", result) is None


def test_actual_model_input_excludes_labels_scores_and_gold_and_keeps_requested_period(bundle):
    request = next(
        r["request"]
        for r in frozen("run/inputs.json")["cases"]
        if r["query_id"] == "calibration-train-no_evidence-ashare-600276-2024"
    )
    payload = model_input(bundle, _parse(RetrieveRequest.model_validate(request)))
    assert payload["query"] == bundle["query"]
    assert payload["constraints"]["period_end"] == "2028-12-31"
    assert sum(len(f["quote"]) for i in payload["items"] for f in i["fragments"]) == sum(
        len(f["quote"])
        for i in bundle["items"]
        if i["source_type"] in {"table", "narrative"}
        for f in i["source_fragments"]
    )

    def keys(value):
        if isinstance(value, dict):
            return set(value).union(*(keys(v) for v in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(v) for v in value))
        return set()

    assert not keys(payload) & {
        "score",
        "support_label",
        "query_id",
        "gold",
        "satisfied",
        "rerank_score",
        "channel_scores",
    }


def test_actual_composite_question_retains_core_context_and_only_checks_text_requirement():
    row = frozen("run/samples/007.json")
    request = next(
        r["request"] for r in frozen("run/inputs.json")["cases"] if r["query_id"] == row["query_id"]
    )
    payload = model_input(row["bundle"], _parse(RetrieveRequest.model_validate(request)))
    assert payload["requirements"] == ["text_support"]
    assert "负债合计是多少" in payload["query"]
    assert len(payload["deterministic_context"]) == 1
    fact = payload["deterministic_context"][0]
    assert (
        fact["metric_code"] == "total_liabilities" and fact["value_source_tier"] == "committed_fact"
    )
    assert "value" not in fact and "score" not in fact
    assert "不要再次列入本次 conditions" in probe.SUPPORT_SYSTEM
    assert all(i["source_type"] in {"table", "narrative"} for i in payload["items"])


def test_actual_source_positions_are_kept_without_scores_or_inferred_table_relationships(bundle):
    before = copy.deepcopy(bundle)
    request = next(
        r["request"]
        for r in frozen("run/inputs.json")["cases"]
        if r["query_id"] == "calibration-train-no_evidence-ashare-600276-2024"
    )
    payload = model_input(bundle, _parse(RetrieveRequest.model_validate(request)))
    assert bundle == before
    assert payload["task_scope"] == {
        "intent": bundle["intent"],
        "route": bundle["route"],
        "kind": "text_support",
        "numeric_answers_handled_by_existing_kernel": True,
    }
    for item in payload["items"]:
        original = bundle["items"][item["item_index"]]
        assert item["table_kind"] == original["table_kind"]
        for fragment in item["fragments"]:
            expected = original["source_fragments"][fragment["fragment_index"]]
            assert fragment["quote"] == expected["quote"]
            assert fragment["locators"] == [
                {k: v for k, v in loc.items() if v is not None} for loc in expected["locators"]
            ]
            assert len(fragment["locators"]) == len(expected["locators"])
    payload["items"][0]["fragments"][0]["locators"].clear()
    assert bundle == before


@pytest.mark.parametrize("damage", ["missing_key", "different_model", "different_host"])
def test_dependency_configuration_rejected_before_corpus_or_model_calls(damage):
    config = SimpleNamespace(
        llm_api_key="test-placeholder",
        llm_model="deepseek-flash",
        llm_base_url="https://api.deepseek.com/v1",
    )
    if damage == "missing_key":
        config.llm_api_key = None
    elif damage == "different_model":
        config.llm_model = "different-model"
    else:
        config.llm_base_url = "https://example.invalid/v1"
    with pytest.raises(ValueError, match="support_probe_"):
        probe.validate_model_configuration(config)


def test_combined_fit_keeps_native_negative_scores_and_failure_denominator():
    rows = []
    for path in ("rerank", "rrf", "lexical", "vector"):
        for label in (0, 1):
            for index in range(20):
                rows.append(
                    {
                        "query_id": f"{label}-{index}",
                        "path": path,
                        "actual_path": path,
                        "split": "train",
                        "support_label": label,
                        "status": "executed",
                        "native_status": "executed",
                        "score": 0.5,
                        "certificate_score": 0.5 if label else None,
                        "native_item_scores": [0.5],
                    }
                )
    calibration = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
    result = fit_combined_train(rows, calibration)
    for path in ("rerank", "rrf", "lexical", "vector"):
        r = result["combined"][path]
        assert r["scored_counts"] == {"positive": 20, "negative": 20}
        assert r["metrics"]["true_positive"] == 20 and r["metrics"]["false_positive"] == 0
        assert result["native_only"]["paths"][path]["train_metrics"]["true_positive"] == 0
    failed = copy.deepcopy(rows)
    failed[0]["status"] = "measurement_error"
    result = fit_combined_train(failed, calibration)
    assert not result["combined"]["rerank"]["fitted"]
    assert result["native_only"]["paths"]["rerank"]["fitted"]
    assert combined_metrics(failed[:40], 0.5, "rerank")["registered"] == 40
    with pytest.raises(ValueError):
        fit_combined_train([{**rows[0], "split": "dev"}], calibration)


@pytest.mark.asyncio
@pytest.mark.parametrize("finish", ["stop", "length"])
async def test_http_schema_fallback_is_observable_and_truncated_response_is_rejected(finish):
    requests = []

    def handle(request):
        body = json.loads(request.content)
        requests.append(body)
        if len(requests) == 1:
            return httpx.Response(400, json={"error": {"message": "json_schema unsupported"}})
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": finish,
                        "message": {
                            "content": json.dumps(
                                {
                                    "decision": "unknown",
                                    "conditions": [{"text": "缺少依据", "decision": "unknown"}],
                                    "certificates": [],
                                }
                            )
                        },
                    }
                ],
                "usage": {"total_tokens": 10},
            },
        )

    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://api.deepseek.com/v1",
        llm_api_key="test-placeholder",
    )
    attempts = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        if finish == "length":
            with pytest.raises(ValueError, match="not_complete"):
                await invoke(client, config, {"query": "问题是数据"}, attempts)
        else:
            value, usage = await invoke(client, config, {"query": "问题是数据"}, attempts)
            assert value["decision"] == "unknown" and usage["total_tokens"] == 10
    assert [a["mode"] for a in attempts] == ["json_schema", "json_object"]
    assert all(r["model"] == "deepseek-flash" for r in requests)
    assert requests[1]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_transport_failure_preserves_attempt_without_exposing_credentials():
    def handle(request):
        raise httpx.ReadTimeout("simulated", request=request)

    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://api.deepseek.com/v1",
        llm_api_key="test-placeholder",
    )
    attempts = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(httpx.ReadTimeout):
            await invoke(client, config, {"query": "公开问题"}, attempts)
    assert len(attempts) == 1 and attempts[0]["error_type"] == "ReadTimeout"
    assert "test-placeholder" not in json.dumps(attempts)


@pytest.mark.asyncio
async def test_readiness_error_stops_new_calls_but_retains_every_registered_row(
    tmp_path, monkeypatch
):
    config = SimpleNamespace(
        llm_model="deepseek-flash",
        llm_base_url="https://api.deepseek.com/v1",
        llm_api_key="test-placeholder",
        file=SimpleNamespace(llm=SimpleNamespace(timeout_s=60)),
    )
    monkeypatch.setattr(probe, "ConfigManager", lambda: config)
    calls = []

    async def fail(*args):
        calls.append(True)
        raise ValueError("invalid_response")

    monkeypatch.setattr(probe, "invoke", fail)
    plans = [
        {
            "query_id": str(i),
            "split": "train",
            "path": "rerank",
            "actual_path": "rerank",
            "support_label": i % 2,
            "score": 0.5,
            "native_item_scores": [0.5],
            "model_input": {"requirements": ["text_support"]},
        }
        for i in range(4)
    ]
    calibration = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
    result = await probe.measure(plans, tmp_path, calibration)
    assert len(calls) == result["model_calls"] == 1
    assert result["registered"] == result["failed_or_not_executed"] == 4
    rows = [json.loads(p.read_bytes()) for p in sorted((tmp_path / "samples").glob("*.json"))]
    assert [r["status"] for r in rows] == [
        "measurement_error",
        "not_executed",
        "not_executed",
        "not_executed",
    ]
    assert all(r["score"] == 0.5 and r["certificate_score"] is None for r in rows)
