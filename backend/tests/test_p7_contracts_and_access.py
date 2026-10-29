"""P7 契约、授权矩阵、游标与事件重建的单元测试（不需要数据库）。"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from sqlalchemy.dialects import postgresql

from app.api.schemas.read_models import RUN_READ_SCHEMA, decimal_text, isoformat
from app.db.models.runs import RunEvent
from app.errors import ForbiddenError
from app.gating.identity import Permission, Principal
from app.gating.run_access import (
    load_run_for_operate,
    operate_scope,
    run_visibility_clause,
    view_scope,
)
from app.runs.cursor import (
    CursorError,
    decode_run_cursor,
    encode_run_cursor,
    filter_sha256,
)
from app.runs.event_projection import build_attempts


def principal(*permissions: Permission) -> Principal:
    return Principal(
        principal_id="principal-a",
        display_name="A",
        enabled=True,
        permissions=frozenset(str(item) for item in permissions),
        credential_version=1,
        authorization_version=1,
        token_sha256="0" * 64,
    )


# ---------------------------------------------------------------------------
# 授权矩阵
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("permissions", "owner_id", "expected"),
    [
        ((Permission.VIEW_RUN,), "principal-a", "owner"),
        ((Permission.VIEW_RUN,), "principal-b", "denied"),
        ((Permission.VIEW_RUN,), None, "denied"),
        ((Permission.VIEW_ALL_RUNS,), "principal-b", "denied"),
        ((Permission.VIEW_RUN, Permission.VIEW_ALL_RUNS), "principal-b", "all"),
        ((Permission.VIEW_RUN, Permission.VIEW_ALL_RUNS), None, "all"),
        ((), "principal-a", "denied"),
    ],
)
def test_view_scope_matrix(permissions, owner_id, expected) -> None:
    assert view_scope(principal(*permissions), run_principal_id=owner_id) == expected


@pytest.mark.parametrize(
    ("permissions", "owner_id", "expected"),
    [
        ((Permission.OPERATE_RUN,), "principal-a", "owner"),
        ((Permission.OPERATE_RUN,), "principal-b", "denied"),
        ((Permission.OPERATE_RUN,), None, "denied"),
        ((Permission.OPERATE_ALL_RUNS,), "principal-a", "denied"),
        ((Permission.OPERATE_RUN, Permission.OPERATE_ALL_RUNS), "principal-b", "all"),
        # 查看全量不推导操作全量：取消/恢复必须有独立权限。
        ((Permission.VIEW_RUN, Permission.VIEW_ALL_RUNS), "principal-a", "denied"),
    ],
)
def test_operate_scope_matrix(permissions, owner_id, expected) -> None:
    assert operate_scope(principal(*permissions), run_principal_id=owner_id) == expected


def _compiled(principal_: Principal) -> str:
    clause = run_visibility_clause(principal_)
    return str(
        clause.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )


def test_visibility_sql_matches_scope_matrix() -> None:
    assert _compiled(principal()) == "false"
    assert _compiled(principal(Permission.VIEW_ALL_RUNS)) == "false"
    assert _compiled(principal(Permission.VIEW_RUN, Permission.VIEW_ALL_RUNS)) == "true"
    compiled = _compiled(principal(Permission.VIEW_RUN))
    assert "runs.principal_id" in compiled
    assert "principal-a" in compiled


async def test_load_run_requires_global_permission_before_query() -> None:
    class MissingSession:
        async def get(self, *args, **kwargs):  # pragma: no cover - 不应被调用
            raise AssertionError("缺少全局权限时不应查询资源")

    with pytest.raises(ForbiddenError) as raised:
        await load_run_for_operate(cast(Any, MissingSession()), principal(), uuid.uuid4())
    assert raised.value.details["missing_permissions"] == ["operate_run"]


# ---------------------------------------------------------------------------
# 游标
# ---------------------------------------------------------------------------


def test_cursor_roundtrip_preserves_position_and_filters() -> None:
    created_at = datetime(2026, 10, 26, 12, 30, 45, 123456, tzinfo=UTC)
    run_id = uuid.uuid4()
    digest = filter_sha256(kind="due_diligence", status=None, report_available=True)
    cursor = encode_run_cursor(created_at=created_at, run_id=run_id, filters_sha256=digest)
    position = decode_run_cursor(cursor, expected_filters_sha256=digest)
    assert position.created_at == created_at
    assert position.run_id == run_id


def test_cursor_rejects_filter_change_and_naive_time() -> None:
    created_at = datetime(2026, 10, 26, 12, 30, 45, tzinfo=UTC)
    cursor = encode_run_cursor(
        created_at=created_at,
        run_id=uuid.uuid4(),
        filters_sha256=filter_sha256(kind=None, status=None, report_available=None),
    )
    with pytest.raises(CursorError, match="过滤条件"):
        decode_run_cursor(cursor, expected_filters_sha256="f" * 64)
    with pytest.raises(CursorError, match="时区"):
        encode_run_cursor(
            created_at=datetime(2026, 10, 26, 12, 30, 45),
            run_id=uuid.uuid4(),
            filters_sha256="a" * 64,
        )


def _replace(payload: dict, **values: object) -> str:
    raw = json.dumps({**payload, **values}, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def test_cursor_rejects_tampered_or_oversized_input() -> None:
    digest = hashlib.sha256(b"x").hexdigest()
    base_payload = {
        "v": "p7-runs-cursor-v1",
        "created_at": "2026-10-26T12:30:45+00:00",
        "run_id": str(uuid.uuid4()),
        "filters_sha256": digest,
    }
    with pytest.raises(CursorError, match="版本"):
        decode_run_cursor(
            _replace(base_payload, v="p7-runs-cursor-v2"), expected_filters_sha256=digest
        )
    with pytest.raises(CursorError, match="字段"):
        decode_run_cursor(_replace({**base_payload, "extra": 1}), expected_filters_sha256=digest)
    with pytest.raises(CursorError, match="格式"):
        decode_run_cursor("x" * 1000, expected_filters_sha256=digest)
    with pytest.raises(CursorError, match="格式"):
        decode_run_cursor("not-base64!!", expected_filters_sha256=digest)


# ---------------------------------------------------------------------------
# 事件与历史尝试
# ---------------------------------------------------------------------------


def _event(event_id: int, type_: str, payload: dict, *, seconds: int = 0) -> RunEvent:
    return RunEvent(
        run_id=uuid.uuid4(),
        event_id=event_id,
        type=type_,
        payload=payload,
        created_at=datetime(2026, 10, 26, 12, 0, seconds, tzinfo=UTC),
    )


def test_attempts_split_retry_history_and_keep_failed_attempt() -> None:
    step_id = str(uuid.uuid4())
    events = [
        _event(1, "run_created", {"kind": "linear_audit"}),
        _event(
            2,
            "step_started",
            {"step_id": step_id, "step_seq": 0, "logical_step_id": "s0", "attempt": 1},
            seconds=1,
        ),
        _event(3, "dispatch_intent", {"step_id": step_id, "attempt": 1, "ref": "ref-a"}, seconds=2),
        _event(
            4,
            "step_failed",
            {"step_id": step_id, "step_seq": 0, "attempt": 1, "error": "boom"},
            seconds=3,
        ),
        _event(
            5,
            "step_retry_scheduled",
            {"step_id": step_id, "step_seq": 0, "attempt": 2, "error": "boom"},
            seconds=4,
        ),
        _event(
            6,
            "step_started",
            {"step_id": step_id, "step_seq": 0, "logical_step_id": "s0", "attempt": 2},
            seconds=5,
        ),
        _event(7, "step_succeeded", {"step_id": step_id, "step_seq": 0, "attempt": 2}, seconds=6),
    ]
    attempts, reasons, incomplete_events = build_attempts(events)
    assert reasons == []
    assert incomplete_events == []
    assert [(item.attempt, item.status) for item in attempts] == [
        (1, "failed"),
        (2, "succeeded"),
    ]
    assert attempts[0].refs == ["ref-a"]
    assert attempts[0].errors == ["boom"]
    assert attempts[0].complete is True
    # 重试事件的 error 属于上一次尝试，不能记到后来成功的尝试上。
    assert attempts[1].errors == []
    assert attempts[0].started_at is not None
    assert attempts[0].finished_at is not None


def test_attempt_without_attempt_field_is_incomplete_not_guessed() -> None:
    step_id = str(uuid.uuid4())
    events = [
        _event(1, "step_denied", {"step_id": step_id, "step_seq": 0, "reason": "bad args"}),
        _event(2, "step_started", {"step_id": step_id, "step_seq": 0, "attempt": 1}),
    ]
    attempts, reasons, incomplete_events = build_attempts(events)
    assert incomplete_events == [1]
    assert any("缺少合法 attempt" in reason for reason in reasons)
    assert [(item.attempt, item.status) for item in attempts] == [(1, "running")]
    assert attempts[0].complete is True


def test_events_without_step_identity_are_ignored_for_attempts() -> None:
    attempts, reasons, incomplete = build_attempts(
        [_event(1, "run_created", {"kind": "linear_audit"})]
    )
    assert attempts == []
    assert reasons == []
    assert incomplete == []


# ---------------------------------------------------------------------------
# 契约基本纪律
# ---------------------------------------------------------------------------


def test_contract_rejects_naive_time_and_float_money() -> None:
    with pytest.raises(ValueError, match="带时区"):
        isoformat(datetime(2026, 10, 26, 12, 0, 0))
    with pytest.raises(TypeError, match="float"):
        decimal_text(1.25)
    assert isoformat(datetime(2026, 10, 26, 12, 0, 0, tzinfo=UTC)) == ("2026-10-26T12:00:00+00:00")
    assert RUN_READ_SCHEMA == "p7-run-read-v1"


def test_cursor_filter_digest_changes_with_each_filter() -> None:
    base = filter_sha256(kind=None, status=None, report_available=None)
    assert base != filter_sha256(kind="linear_audit", status=None, report_available=None)
    assert base != filter_sha256(kind=None, status="running", report_available=None)
    assert base != filter_sha256(kind=None, status=None, report_available=False)
    assert filter_sha256(kind=None, status=None, report_available=None) == base
