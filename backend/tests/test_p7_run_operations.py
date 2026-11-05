"""P7 F2：快照建议操作的表驱动单元测试。

只验证 `allowed_run_operations` 的决策表；命令端点自身的 403/409 仍由
`test_p7_read_model_integration.py` 与前端真实集成覆盖。
"""

from __future__ import annotations

import datetime as dt
import uuid

import pytest

from app.db.models.runs import Run, RunStatus
from app.gating.identity import Permission, Principal
from app.gating.run_access import allowed_run_operations

NOW = dt.datetime(2026, 11, 4, 12, 0, tzinfo=dt.UTC)


def principal(*permissions: Permission, name: str = "p-owner") -> Principal:
    return Principal(
        principal_id=name,
        display_name=name,
        enabled=True,
        permissions=frozenset(str(value) for value in permissions),
        credential_version=1,
        authorization_version=1,
        token_sha256="0" * 64,
    )


def run(
    *,
    status: RunStatus = RunStatus.RUNNING,
    kind: str = "due_diligence",
    creator: str = "p-owner",
    consumption_stopped: bool = False,
    lease_owner: str | None = None,
) -> Run:
    return Run(
        run_id=uuid.uuid4(),
        kind=kind,
        status=status,
        created_at=NOW,
        updated_at=NOW,
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
        budget_snapshot={},
        execution_config={"run_creator_id": creator},
        consumption_stopped=consumption_stopped,
        lease_owner=lease_owner,
        event_seq=1,
    )


def test_view_only_has_no_operations() -> None:
    assert (
        allowed_run_operations(principal(Permission.VIEW_RUN), run(), workflow_resumable=True) == []
    )


def test_owner_can_cancel_running_run() -> None:
    assert allowed_run_operations(
        principal(Permission.OPERATE_RUN), run(), workflow_resumable=False
    ) == ["cancel"]


def test_terminal_run_has_no_operations() -> None:
    owner = principal(Permission.OPERATE_RUN)
    for status in (RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELED):
        assert allowed_run_operations(owner, run(status=status), workflow_resumable=True) == []


def test_resumable_suspended_run_offers_resume() -> None:
    assert allowed_run_operations(
        principal(Permission.OPERATE_RUN),
        run(status=RunStatus.RUNNING),
        workflow_resumable=True,
    ) == ["cancel", "resume"]


@pytest.mark.parametrize(
    ("kwargs", "resumable"),
    [
        ({"consumption_stopped": True}, True),
        ({"lease_owner": "host:1:abcd1234"}, True),
        ({}, False),
    ],
)
def test_resume_requires_server_guarantees(kwargs: dict[str, object], resumable: bool) -> None:
    assert allowed_run_operations(
        principal(Permission.OPERATE_RUN), run(**kwargs), workflow_resumable=resumable
    ) == ["cancel"]


def test_other_principal_run_denied_without_operate_all() -> None:
    assert (
        allowed_run_operations(
            principal(Permission.OPERATE_RUN),
            run(creator="p-peer"),
            workflow_resumable=True,
        )
        == []
    )


def test_operate_all_can_operate_other_principal_run() -> None:
    assert allowed_run_operations(
        principal(Permission.OPERATE_RUN, Permission.OPERATE_ALL_RUNS),
        run(creator="p-peer"),
        workflow_resumable=False,
    ) == ["cancel"]


def test_resume_not_offered_outside_due_diligence() -> None:
    assert allowed_run_operations(
        principal(Permission.OPERATE_RUN),
        run(kind="linear_audit"),
        workflow_resumable=True,
    ) == ["cancel"]
