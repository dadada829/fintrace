"""实际就绪失败验证只选来源、不抄写原文；旧响应投影不充当新生成。"""

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_contract_probe import select_cases
from scripts.p3_support_selection import (
    SYSTEM,
    native_input,
    native_schema,
    parse_selection,
    project_v1_selection,
)
from scripts.p3_support_selection_probe import measure

FIXTURES = Path(__file__).parent / "fixtures/p3"


def actual():
    with zipfile.ZipFile(FIXTURES / "support-native-selection-readiness-v1.zip") as z:
        return json.loads(z.read("actual.json"))


def remaining():
    with zipfile.ZipFile(FIXTURES / "support-contract-train-v1.zip") as z:
        material = json.loads(z.read("actual.json"))
    with zipfile.ZipFile(FIXTURES / "support-project-positive-train-v1.zip") as z:
        project = json.loads(z.read("actual.json"))["plan"]
    records = material["pro_cases_all"]
    return select_cases(
        [r["plan"] for r in records],
        [r["row"] for r in records],
        [(r["index"], r["plan"]) for r in material["incoming_positive_cases"]],
        (66, project),
    )[2:]


@pytest.mark.parametrize("index", [0, 1])
def test_actual_saved_response_projection_does_not_rewrite_quote_or_claim_fresh_generation(index):
    record = actual()[index]
    raw = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    before = copy.deepcopy(raw)
    payload, value, result, receipt = project_v1_selection(
        record["plan"]["bundle"], record["input"], raw
    )
    assert raw == before and result.decision == "supported"
    assert receipt["new_model_calls"] == 0 and receipt["fresh_model_response"] is False
    assert receipt["model_generated_quote_characters"] == 0
    for check in value["checks"]:
        assert all(set(e) == {"source_id"} for e in check["evidence"])
    for certificate in result.certificates:
        for citation in certificate.citations:
            assert (
                citation.quote
                == record["plan"]["bundle"]["items"][citation.item_index]["source_fragments"][
                    citation.fragment_index
                ]["quote"]
            )
    schema = native_schema(payload)
    assert "quote" not in schema["$defs"]["NativeCitation"]["properties"]


def test_new_model_must_not_send_freeform_quote_or_unshown_source_id():
    record = actual()[0]
    raw = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    payload, value, _, _ = project_v1_selection(record["plan"]["bundle"], record["input"], raw)
    value["checks"][0]["evidence"][0]["quote"] = "model-written text"
    with pytest.raises(ValidationError):
        parse_selection(record["plan"]["bundle"], payload, value)
    value["checks"][0]["evidence"][0].pop("quote")
    value["checks"][0]["evidence"][0]["source_id"] = "i999:f999"
    with pytest.raises(ValueError, match="unexposed_source_id"):
        parse_selection(record["plan"]["bundle"], payload, value)


def test_native_input_keeps_every_item_and_source_with_only_version_and_hash_changed():
    record = actual()[0]
    view = native_input(record["plan"]["model_input"])
    assert {k: v for k, v in view.items() if k not in {"schema_version", "input_sha256"}} == {
        k: v for k, v in record["input"].items() if k not in {"schema_version", "input_sha256"}
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", [True, False])
async def test_only_unexecuted_30_windows_are_called_once_and_failures_remain_in_denominator(
    tmp_path, invalid
):
    cases = remaining()
    assert len(cases) == 30
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        payload = json.loads(body["messages"][1]["content"])
        value = {
            "input_sha256": payload["input_sha256"],
            "checks": [{"query_quote": payload["query"], "decision": "unknown", "evidence": []}],
        }
        if invalid:
            value["decision"] = "supported"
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
    assert len(calls) == result["http_requests"] == (1 if invalid else 30)
    assert sum(g["registered"] for g in result["outcomes"].values()) == 30
    assert sum(g.get("failed_or_not_executed", 0) for g in result["outcomes"].values()) == (
        30 if invalid else 0
    )


def test_native_prompt_is_frozen():
    assert (
        hashlib.sha256(SYSTEM.encode()).hexdigest()
        == "cff9843e32e6c7f56f8fcc2d9f14ea2f593ffd2f5db52c0fe436f44f746ebb06"
    )
