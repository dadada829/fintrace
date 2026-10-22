"""真实报告开关及内容签核的可信字段边界。"""

import uuid

import pytest
from pydantic import ValidationError

from app.config.models import GovernanceSection, ReportExportSection
from app.gating.report_api import SignoffRequest


def deployment():
    return {
        "deployment_id": "a" * 32,
        "storage_id": "b" * 32,
        "database_file": "owned/report.sqlite3",
        "max_storage_bytes": 1048576,
        "max_receipt_rows": 100,
        "call_timeout_s": 15.0,
    }


def decision():
    return {
        "request_id": str(uuid.uuid4()),
        "expected_version": 0,
        "published_sha256": "a" * 64,
        "bytes_sha256": "b" * 64,
        "decision": "approve",
        "reason": "已检查完整内容及限制",
    }


def test_real_report_export_remains_explicitly_disabled_by_default():
    assert GovernanceSection().report_export is None
    assert GovernanceSection().enabled is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("deployment_id", "../wrong"),
        ("storage_id", ""),
        ("max_storage_bytes", 0),
        ("max_storage_bytes", True),
        ("max_receipt_rows", -1),
        ("max_receipt_rows", True),
        ("call_timeout_s", float("inf")),
        ("call_timeout_s", True),
        ("database_file", ""),
    ],
)
def test_deployment_refuses_unbounded_or_ambiguous_limits(field, value):
    with pytest.raises(ValidationError):
        ReportExportSection.model_validate({**deployment(), field: value})


@pytest.mark.parametrize(
    "field,value",
    [
        ("actor_id", "administrator"),
        ("operator_withdraw", True),
        ("report_payload", {"report": "replacement"}),
        ("rights", ["signoff"]),
        ("expected_version", True),
        ("expected_version", -1),
        ("decision", "execute"),
        ("bytes_sha256", "A" * 64),
    ],
)
def test_signoff_rejects_self_reported_trust_and_ambiguous_binding(field, value):
    with pytest.raises(ValidationError):
        SignoffRequest.model_validate({**decision(), field: value})


@pytest.mark.parametrize(
    "overrides",
    [
        {"enabled": False},
        {"mcp_enabled": False},
        {"mcp_command": ["python", "-m", "app.mcp.report_server"]},
    ],
)
def test_real_profile_requires_enabled_governance_and_managed_command(overrides):
    with pytest.raises(ValidationError):
        GovernanceSection.model_validate(
            {"enabled": True, "report_export": deployment(), **overrides}
        )
