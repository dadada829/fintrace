"""P6 外部结果投影的负例、字节边界及受管身份校验。"""

from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.db.models.governance import ToolCall
from app.errors import RunStateConflictError
from app.gating.receipt_query import verified_original
from app.gating.results import (
    INLINE_BYTES,
    MAX_RESULT_BYTES,
    load_result,
    minimal_receipt,
    prepare_result,
    result_digest,
    safe_value,
    save_prepared,
)
from app.runs.canonical import CanonicalizationError, canonical_json
from app.runs.usage import UsageError, receipt_json
from tests.p6_record_fixtures import ROUTES, SHAPES, record_fixture


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("index", range(len(SHAPES)), ids=SHAPES)
def test_secret_shapes_keep_non_secret_business_values(index, route):
    _name, secret, value = record_fixture(index, route)
    before = json.dumps(value)
    safe = safe_value(value)
    assert secret not in receipt_json(safe)
    assert safe["amount"] == "123.45" and safe["confidence"] == 0.875
    assert safe["tokens_in"] == 7 and safe["business_nested"] == value["business_nested"]
    assert safe_value(safe) == safe
    assert json.dumps(value) == before


@pytest.mark.parametrize(
    "size", [INLINE_BYTES - 1, INLINE_BYTES, INLINE_BYTES + 1, MAX_RESULT_BYTES]
)
def test_exact_utf8_storage_boundary(size):
    run, step = uuid.uuid4(), uuid.uuid4()
    value = {"body": "x" * (size - len(receipt_json({"body": ""}).encode()))}
    result = prepare_result(run, step, value)
    assert (result.artifact is None) == (size <= INLINE_BYTES)
    if result.artifact:
        assert result.artifact.byte_size == size
        assert result.artifact.sha256 == result_digest(value)


def test_oversized_or_invalid_result_is_not_truncated_into_success():
    run, step = uuid.uuid4(), uuid.uuid4()
    with pytest.raises(RunStateConflictError):
        prepare_result(run, step, {"body": "大" * MAX_RESULT_BYTES})
    for invalid in (float("nan"), float("inf"), "nul\x00", "\ud800"):
        with pytest.raises(UsageError):
            prepare_result(run, step, {"value": invalid})
    with pytest.raises(CanonicalizationError):
        canonical_json({"value": 0.875})  # 动作参数身份协议仍拒绝 float。


def test_sensitive_key_collisions_keep_distinct_entries():
    safe = safe_value({"sk-fixture-first-keydata": 1, "sk-fixture-second-keydata": 2})
    assert len(safe) == 2 and sorted(safe.values()) == [1, 2]


def test_depth_guard_rejects_instead_of_discarding_business_content():
    deep = {"value": "keep-business-value"}
    for _ in range(30):
        deep = {"nested": deep}
    assert safe_value(deep) == deep
    with pytest.raises(RunStateConflictError):
        safe_value({"nested": deep})


def test_receipt_whitelist_rejects_supplier_extension_and_invalid_timestamp():
    receipt = {
        "call_id": str(uuid.uuid4()),
        "request_fingerprint": "a" * 64,
        "credentials": {"value": "fixture-receipt-secret"},
        "padding": "r" * 9000,
    }
    assert minimal_receipt({**receipt, "sent_at": "fixture-bad-date"}) == {
        "call_id": receipt["call_id"],
        "request_fingerprint": "a" * 64,
    }
    assert "sent_at" in minimal_receipt({**receipt, "sent_at": "2026-10-20T00:00:00+0000"})


@pytest.mark.parametrize("fault", ["run", "step", "id", "digest", "bytes", "payload", "missing"])
async def test_managed_reference_cannot_cross_scope_or_hide_corruption(fault):
    run, step = uuid.uuid4(), uuid.uuid4()
    prepared = prepare_result(run, step, {"body": "x" * 10000})
    projection = prepared.projection
    ref = projection["p6_result_artifact"]
    session = AsyncMock()
    session.get.return_value = prepared.artifact
    if fault in ("run", "step", "id"):
        ref[{"run": "run_id", "step": "step_id", "id": "artifact_id"}[fault]] = str(uuid.uuid4())
    elif fault == "digest":
        prepared.artifact.sha256 = "b" * 64
    elif fault == "bytes":
        ref["bytes"] += 1
    elif fault == "payload":
        prepared.artifact.payload = {"body": "tampered"}
    else:
        session.get.return_value = None
    with pytest.raises(RunStateConflictError):
        await load_result(session, run, step, projection)


async def test_existing_artifact_must_match_before_reuse():
    run, step = uuid.uuid4(), uuid.uuid4()
    prepared = prepare_result(run, step, {"body": "x" * 10000})
    session = AsyncMock()
    session.get.return_value = prepared.artifact
    await save_prepared(session, prepared)
    assert await load_result(session, run, step, prepared.projection) == prepared.artifact.payload
    other = prepare_result(run, step, {"body": "x" * 10000})
    other.artifact.step_id = uuid.uuid4()
    with pytest.raises(RunStateConflictError):
        await save_prepared(session, other)


@pytest.mark.parametrize(
    "fault", ["none", "found", "error", "usage", "extra-usage", "call", "fingerprint"]
)
def test_original_receipt_protocol_is_validated_before_cache(fault):
    call = ToolCall(call_id=uuid.uuid4(), action_fingerprint="a" * 64, tool="export_report")
    body = {
        "found": True,
        "is_error": False,
        "request_fingerprint": call.action_fingerprint,
        "receipt": {"call_id": str(call.call_id), "request_fingerprint": call.action_fingerprint},
        "usage": {"tokens": 0, "tool_calls": 1},
        "original_result": {"confidence": 0.875},
    }
    if fault == "found":
        body["found"] = "fixture-invalid-found"
    elif fault == "error":
        body["is_error"] = "fixture-invalid-error"
    elif fault == "usage":
        body["usage"]["tokens"] = "fixture-invalid-usage"
    elif fault == "extra-usage":
        body["usage"]["extra"] = "fixture-invalid-extension"
    elif fault == "call":
        body["receipt"]["call_id"] = "fixture-invalid-call"
    elif fault == "fingerprint":
        body["request_fingerprint"] = "fixture-invalid-fingerprint"
    original = verified_original(body, call)
    assert (original is not None) == (fault == "none")
