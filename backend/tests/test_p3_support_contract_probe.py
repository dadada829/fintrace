"""新契约只补真实剩余问题及固定控制，零重试，失败仍留在32分母。"""

import copy
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_contract_probe import measure, select_cases


def selected():
    with zipfile.ZipFile(Path(__file__).parent / "fixtures/p3/support-contract-train-v1.zip") as z:
        material = json.loads(z.read("actual.json"))
    records = material["pro_cases_all"]
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-project-positive-train-v1.zip"
    ) as z:
        project = json.loads(z.read("actual.json"))["plan"]
    return select_cases(
        [r["plan"] for r in records],
        [r["row"] for r in records],
        [(r["index"], r["plan"]) for r in material["incoming_positive_cases"]],
        (66, project),
    )


def test_remaining_cases_and_original_controls_are_selected_once_without_full_train_expansion():
    cases = selected()
    assert len(cases) == 32
    assert [p["source_index"] for p in cases if p["cohort"] == "repair"] == [
        11,
        12,
        17,
        18,
        19,
        22,
        24,
        27,
        28,
    ]
    assert [p["source_index"] for p in cases[:16]] == list(range(29, 45))
    assert [p["source_index"] for p in cases if p["cohort"] == "incoming_control"] == [
        1,
        42,
        94,
        135,
        187,
        228,
    ]
    assert len({(p["query_id"], p["path"]) for p in cases}) == 32


@pytest.mark.asyncio
@pytest.mark.parametrize("early_error", [True, False])
async def test_new_contract_calls_are_bounded_and_do_not_repeat_failed_requests(
    tmp_path, early_error
):
    cases = selected()
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        payload = json.loads(body["messages"][1]["content"])
        assert body["model"] == "deepseek-v4-pro"
        assert "deterministic_context" not in payload and "task_scope" not in payload
        if (len(calls) == 1 and early_error) or len(calls) == 17:
            return httpx.Response(503, text="test-unavailable")
        value = {
            "input_sha256": payload["input_sha256"],
            "checks": [{"query_quote": payload["query"], "decision": "unknown", "evidence": []}],
        }
        return httpx.Response(
            200,
            json={
                "model": "deepseek-v4-pro",
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}],
            },
        )

    config = SimpleNamespace(
        llm_api_key="test-placeholder", file=SimpleNamespace(llm=SimpleNamespace(timeout_s=1))
    )
    result = await measure(cases, tmp_path, config, transport=httpx.MockTransport(respond))
    assert len(calls) == result["http_requests"] == (1 if early_error else 32)
    assert sum(g["registered"] for g in result["outcomes"].values()) == 32
    assert sum(g.get("failed_or_not_executed", 0) for g in result["outcomes"].values()) == (
        32 if early_error else 1
    )
    for index, p in enumerate(cases):
        row = json.loads((tmp_path / "samples" / f"{index:03d}.json").read_bytes())
        assert row["native_item_scores"] == p["native_item_scores"] and row["score"] == p["score"]


def test_selector_rejects_changed_scores_or_a_dropped_failure():
    with zipfile.ZipFile(Path(__file__).parent / "fixtures/p3/support-contract-train-v1.zip") as z:
        material = json.loads(z.read("actual.json"))
    records = material["pro_cases_all"]
    rows = [copy.deepcopy(r["row"]) for r in records]
    rows[0]["score"] = -1
    with pytest.raises(ValueError, match="source_identity_changed"):
        select_cases([r["plan"] for r in records], rows, [], (66, records[0]["plan"]))
