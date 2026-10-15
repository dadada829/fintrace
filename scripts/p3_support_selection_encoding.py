"""兼容来源ID的字符串/单字段对象编码；不修改条件、ID或判定。"""

from __future__ import annotations

import copy

from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_support_certificates import SupportResponse
from scripts.p3_support_selection import native_schema, parse_selection


def normalize_source_id_encoding(value: dict) -> tuple[dict, dict]:
    normalized, wrapped = copy.deepcopy(value), []
    if isinstance(normalized, dict) and isinstance(normalized.get("checks"), list):
        for check_index, check in enumerate(normalized["checks"]):
            if not isinstance(check, dict) or not isinstance(check.get("evidence"), list):
                continue
            for evidence_index, entry in enumerate(check["evidence"]):
                if isinstance(entry, str):
                    check["evidence"][evidence_index] = {"source_id": entry}
                    wrapped.append(
                        {
                            "check_index": check_index,
                            "evidence_index": evidence_index,
                            "source_id": entry,
                        }
                    )
    return normalized, {
        "method": "lossless_single_field_source_id_encoding_v1",
        "wrapped_string_entries": wrapped,
        "raw_response_sha256": canonical_sha256(value),
        "normalized_response_sha256": canonical_sha256(normalized),
        "model_calls": 0,
        "conditions_verdicts_source_ids_and_order_unchanged": True,
    }


def compatible_schema(payload: dict) -> dict:
    schema = native_schema(payload)
    source_ids = schema["$defs"]["NativeCitation"]["properties"]["source_id"]["enum"]
    items = schema["$defs"]["NativeCheck"]["properties"]["evidence"]["items"]
    schema["$defs"]["NativeCheck"]["properties"]["evidence"]["items"] = {
        "oneOf": [items, {"type": "string", "enum": source_ids}]
    }
    return schema


def decode_selection(bundle: dict, payload: dict, value: dict) -> tuple[SupportResponse, dict]:
    normalized, encoding = normalize_source_id_encoding(value)
    result, native = parse_selection(bundle, payload, normalized)
    return result, {"encoding": encoding, "native_extraction": native}
