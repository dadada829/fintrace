"""11个真实字符串数组响应只修容器编码，语义字段、顺序、引用和原结果保持。"""

import copy
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_selection import parse_selection
from scripts.p3_support_selection_encoding import (
    compatible_schema,
    decode_selection,
    normalize_source_id_encoding,
)
from scripts.p3_support_selection_probe import measure


def actual(index=0):
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-native-source-id-encoding-v2.zip"
    ) as z:
        record = [r for r in json.loads(z.read("actual.json")) if r["row"]["status"] != "executed"][
            index
        ]
    value = json.loads(
        json.loads(record["row"]["http_attempts"][0]["response_text"])["choices"][0]["message"][
            "content"
        ]
    )
    return record, value


@pytest.mark.parametrize("index", range(11))
def test_all_actual_string_arrays_decode_without_changing_a_semantic_value(index):
    record, value = actual(index)
    before = copy.deepcopy(value)
    with pytest.raises(ValidationError):
        parse_selection(record["plan"]["bundle"], record["input"], value)
    normalized, receipt = normalize_source_id_encoding(value)
    assert value == before and receipt["wrapped_string_entries"] and receipt["model_calls"] == 0
    assert normalized["input_sha256"] == value["input_sha256"]
    for old, new in zip(value["checks"], normalized["checks"], strict=True):
        assert old["query_quote"] == new["query_quote"] and old["decision"] == new["decision"]
        assert [e if isinstance(e, str) else e["source_id"] for e in old["evidence"]] == [
            e["source_id"] for e in new["evidence"]
        ]
    result, decoding = decode_selection(record["plan"]["bundle"], record["input"], value)
    assert result.decision == "supported"
    assert decoding["native_extraction"]["model_generated_quote_characters"] == 0


def test_unknown_ids_and_extra_object_fields_are_still_rejected():
    record, value = actual()
    value["checks"][0]["evidence"][0] = "i999:f999"
    with pytest.raises(ValueError, match="unexposed_source_id"):
        decode_selection(record["plan"]["bundle"], record["input"], value)
    value["checks"][0]["evidence"][0] = {"source_id": "i2:f4", "quote": "invented"}
    with pytest.raises(ValidationError):
        decode_selection(record["plan"]["bundle"], record["input"], value)


def test_normalizer_does_not_repair_hash_or_deduplicate_evidence():
    record, value = actual()
    original = copy.deepcopy(value)
    value["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="response_for_other_input"):
        decode_selection(record["plan"]["bundle"], record["input"], value)
    value = original
    value["checks"][0]["evidence"].append(value["checks"][0]["evidence"][0])
    with pytest.raises(ValueError, match="duplicate_check_citation"):
        decode_selection(record["plan"]["bundle"], record["input"], value)


def test_canonical_objects_are_idempotent_and_compatible_schema_names_both_forms():
    record, value = actual()
    normalized, _ = normalize_source_id_encoding(value)
    again, receipt = normalize_source_id_encoding(normalized)
    assert again == normalized and not receipt["wrapped_string_entries"]
    schema = compatible_schema(record["input"])
    forms = schema["$defs"]["NativeCheck"]["properties"]["evidence"]["items"]["oneOf"]
    assert forms[1]["type"] == "string" and "i2:f4" in forms[1]["enum"]


@pytest.mark.asyncio
async def test_real_30_http_bodies_pass_the_integrated_decoder_without_a_new_external_call(
    tmp_path,
):
    with zipfile.ZipFile(
        Path(__file__).parent / "fixtures/p3/support-native-source-id-encoding-v2.zip"
    ) as z:
        records = json.loads(z.read("actual.json"))
    calls = []

    def respond(request):
        record = records[len(calls)]
        body = json.loads(request.content)
        assert json.loads(body["messages"][1]["content"]) == record["input"]
        calls.append(body)
        attempt = record["row"]["http_attempts"][0]
        return httpx.Response(attempt["http_status"], text=attempt["response_text"])

    config = SimpleNamespace(
        llm_api_key="test-placeholder", file=SimpleNamespace(llm=SimpleNamespace(timeout_s=1))
    )
    result = await measure(
        [r["plan"] for r in records], tmp_path, config, transport=httpx.MockTransport(respond)
    )
    assert len(calls) == 30 and not result["readiness_failed"]
    assert sum(g["valid"] for g in result["outcomes"].values()) == 30
    assert result["outcomes"]["repair"]["tp"] == 5 and result["outcomes"]["repair"]["tn"] == 4
    for index, record in enumerate(records):
        row = json.loads((tmp_path / "samples" / f"{index:03d}.json").read_bytes())
        assert row["native_item_scores"] == record["plan"]["native_item_scores"]
        assert (row["verification"] == "supported") == bool(record["plan"]["support_label"])
