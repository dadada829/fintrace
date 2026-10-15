"""有界新型号试验复用真实45窗口；批准、输入漂移和失败分母必须被执行检查。"""

import copy
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_support_model_trial import (  # noqa: E402
    ADOPTION,
    MODEL,
    adopted,
    check_plan,
    measure,
)


def actual():
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-fixed-conditions-train-v1.zip"
    ) as z:
        plans = json.loads(z.read("selected.json"))
        rows = json.loads(z.read("prior-new.json"))
    for plan in plans:
        plan["base_support_label"] = plan["support_label"]
    return plans, rows


def configuration():
    return SimpleNamespace(
        llm_api_key="test-placeholder",
        llm_base_url="https://tokenflux.dev/v1",
        llm_model="deepseek-flash",
        file=SimpleNamespace(llm=SimpleNamespace(timeout_s=1)),
    )


def test_real_owner_approval_is_bound_without_changing_production_model():
    config = configuration()
    assert adopted(ROOT, config)["candidate_model"] == MODEL
    assert config.llm_model == "deepseek-flash"


@pytest.mark.parametrize(
    "field,value",
    [
        ("candidate_model", "deepseek-flash"),
        ("max_http_calls", 46),
        ("format_repairs", 1),
        ("production_model_changed", True),
        ("owner_response_verbatim", "暂不调用新型号，先复核来源争议"),
    ],
)
def test_approval_cannot_expand_budget_or_ignore_deferral(tmp_path, field, value):
    receipt = json.loads((ROOT / ADOPTION).read_bytes())
    receipt[field] = value
    target = tmp_path / ADOPTION
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(ValueError, match="adoption_scope_changed"):
        adopted(tmp_path, configuration())


@pytest.mark.parametrize("index", range(45))
def test_actual_input_and_source_identity_cannot_change(index):
    plans, _ = actual()
    proposal = json.loads(
        (ROOT / "docs/evaluation/p3/support-model-capability-proposal-v1/plan.json").read_bytes()
    )
    check_plan(plans, proposal)
    plans[index]["model_input"]["query"] += " altered"
    with pytest.raises(ValueError, match="frozen_input_changed"):
        check_plan(plans, proposal)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["http", "model", "certificate"])
async def test_first_failure_stops_paid_calls_and_keeps_all_45_rows(tmp_path, failure):
    plans, rows = actual()
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body["model"] == MODEL
        assert json.loads(body["messages"][1]["content"]) == plans[0]["model_input"]
        if failure == "http":
            return httpx.Response(503, text="test unavailable")
        value = copy.deepcopy(rows[0]["response"])
        if failure == "certificate":
            value["certificates"] = []
        return httpx.Response(
            200,
            json={
                "model": "wrong-model" if failure == "model" else MODEL,
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}],
            },
        )

    result = await measure(plans, tmp_path, configuration(), transport=httpx.MockTransport(respond))
    assert len(calls) == result["http_requests"] == 1
    assert result["readiness_failed"]
    assert sum(g["registered"] for g in result["outcomes"].values()) == 45
    assert sum(g["failed_or_not_executed"] for g in result["outcomes"].values()) == 45
    assert len(list((tmp_path / "samples").glob("*.json"))) == 45


@pytest.mark.asyncio
async def test_ready_run_preserves_all_calls_failures_and_native_scores(tmp_path):
    plans, _ = actual()
    seen = []

    def respond(request):
        seen.append(json.loads(request.content))
        if len(seen) == 4:
            return httpx.Response(503, text="test unavailable")
        value = {
            "decision": "unknown",
            "conditions": [{"text": "test query", "decision": "unknown"}],
            "certificates": [],
        }
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}],
            },
        )

    result = await measure(plans, tmp_path, configuration(), transport=httpx.MockTransport(respond))
    assert len(seen) == result["http_requests"] == 45
    assert not result["readiness_failed"]
    assert (
        sum(
            g["failed_or_not_executed"]
            for g in result["outcomes"].values()
            if "failed_or_not_executed" in g
        )
        == 1
    )
    for i, plan in enumerate(plans):
        row = json.loads((tmp_path / "samples" / f"{i:03d}.json").read_bytes())
        assert (
            row["score"] == plan["score"]
            and row["native_item_scores"] == plan["native_item_scores"]
        )
