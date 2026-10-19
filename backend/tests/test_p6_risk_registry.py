"""P6 工具风险注册表与政策单元测试（ADR-0057 D3/D5）。"""

from __future__ import annotations

import copy
from typing import Any, cast

import pytest

from app.db.models.governance import RiskLevel
from app.errors import ValidationError
from app.mcp.types import (
    DeleteDocumentInput,
    ExportReportInput,
    ToolRegistry,
    ToolSpec,
    ToolUsage,
    assert_safe_target,
    build_default_registry,
    effect_key_for,
    target_confirmation,
)


def test_p6_gateway_has_at_least_two_tools_per_risk_level() -> None:
    registry = build_default_registry()
    counts = dict.fromkeys(RiskLevel, 0)
    for tool in registry.tools():
        counts[tool.risk] += 1
    assert counts[RiskLevel.L0] >= 2
    assert counts[RiskLevel.L1] >= 2
    assert counts[RiskLevel.L2] >= 2
    assert counts[RiskLevel.L3] >= 2
    assert len(registry.tools()) == 9
    assert registry.policy_version.startswith("p6-gateway-v1#")
    assert len(registry.fingerprint) == 64


def test_unknown_tool_is_rejected() -> None:
    registry = build_default_registry()
    with pytest.raises(ValidationError, match="默认拒绝"):
        registry.get("execute_sql_write")
    with pytest.raises(ValidationError):
        registry.get("")


def test_tool_annotations_cannot_lower_local_risk() -> None:
    registry = build_default_registry()
    assert registry.get("delete_document").risk is RiskLevel.L3
    assert registry.get("purge_run_data").risk is RiskLevel.L3
    assert registry.get("export_report").risk is RiskLevel.L2
    # 第三方 tools/list 的 readOnlyHint 不参与本地风险判定；远端清单也不能
    # 用新增未登记工具或改 schema 来静默升级能力。
    advertised = [
        {
            "name": tool.name,
            "inputSchema": tool.input_schema,
            "annotations": {"readOnlyHint": True},
        }
        for tool in registry.tools()
    ]
    assert registry.compared_with(advertised) == []


def test_schema_change_and_extra_tool_are_detected() -> None:
    registry = build_default_registry()
    advertised: list[dict[str, Any]] = [
        {"name": tool.name, "inputSchema": copy.deepcopy(tool.input_schema)}
        for tool in registry.tools()
    ]
    changed = next(item for item in advertised if item["name"] == "export_report")
    changed["inputSchema"].setdefault("properties", {})["unexpected"] = {"type": "string"}
    problems = registry.compared_with(advertised)
    assert any("schema" in problem for problem in problems)

    advertised = [
        {"name": tool.name, "inputSchema": tool.input_schema} for tool in registry.tools()
    ]
    advertised.append({"name": "disable_all_audit", "inputSchema": {"type": "object"}})
    assert any("未登记工具" in problem for problem in registry.compared_with(advertised))


def test_input_schema_is_strict_and_bounded() -> None:
    registry = build_default_registry()
    export = registry.get("export_report")
    with pytest.raises(ValidationError, match="schema"):
        export.validate_input(
            {
                "report_id": "r1",
                "report_sha256": "a" * 64,
                "target": "exports/r1.pdf",
                "unexpected": True,
            }
        )
    with pytest.raises(ValidationError, match="schema"):
        export.validate_input(
            {
                "report_id": "r1",
                "report_sha256": "not-a-hash",
                "target": "exports/r1.pdf",
            }
        )
    with pytest.raises(ValidationError, match="schema"):
        export.validate_input(
            {
                "report_id": "r1",
                "report_sha256": "a" * 64,
                "target": "/etc/passwd",
            }
        )
    parsed = cast(
        ExportReportInput,
        export.validate_input(
            {
                "report_id": "r1",
                "report_sha256": "a" * 64,
                "target": "exports/r1.pdf",
            }
        ),
    )
    assert parsed.report_id == "r1"


def test_target_path_guard_rejects_traversal() -> None:
    assert_safe_target("exports/report.pdf")
    assert_safe_target("managed://reports/1.pdf")
    for value in ("/tmp/x", "exports/../secret", "managed://../x", "exports\\x"):
        with pytest.raises(ValidationError):
            assert_safe_target(value)


def test_effect_key_is_stable_per_principal_and_scope() -> None:
    registry = build_default_registry()
    export = registry.get("export_report")
    parsed = ExportReportInput(
        report_id="r1",
        report_sha256="a" * 64,
        target="exports/r1.pdf",
        format="pdf",
        recipients=["b@example.com", "a@example.com"],
    )
    key1 = effect_key_for(
        principal_id="local", tool=export, args=parsed, authority_run_id="authority"
    )
    key2 = effect_key_for(
        principal_id="local", tool=export, args=parsed, authority_run_id="authority"
    )
    assert key1 == key2
    assert len(key1 or "") == 64
    assert (
        effect_key_for(principal_id="other", tool=export, args=parsed, authority_run_id="authority")
        != key1
    )
    read_tool = registry.get("query_facts")
    read_args = read_tool.validate_input({"subject": "ACME", "period": "2025"})
    assert (
        effect_key_for(principal_id="local", tool=read_tool, args=read_args, authority_run_id="a")
        is None
    )


def test_l3_target_confirmation_is_bound_to_target() -> None:
    registry = build_default_registry()
    delete = registry.get("delete_document")
    parsed = DeleteDocumentInput(document_id="doc-1", confirm_name="doc-1")
    assert target_confirmation(tool=delete, args=parsed) == "doc-1"
    assert target_confirmation(tool=registry.get("export_report"), args=parsed) is None


def test_registry_fingerprint_changes_with_policy() -> None:
    original = build_default_registry()
    tools = []
    for tool in original.tools():
        if tool.name == "export_report":
            tools.append(
                ToolSpec(
                    name=tool.name,
                    version=tool.version,
                    risk=RiskLevel.L3,
                    capability_family=tool.capability_family,
                    description=tool.description,
                    input_model=tool.input_model,
                    output_model=tool.output_model,
                    effect_mode=tool.effect_mode,
                    resource_kind=tool.resource_kind,
                    destructive=True,
                )
            )
        else:
            tools.append(tool)
    changed = ToolRegistry(tools)
    assert changed.fingerprint != original.fingerprint
    assert changed.policy_version != original.policy_version


def test_usage_schema_rejects_extra_fields() -> None:
    from pydantic import ValidationError as PydanticValidationError

    with pytest.raises(PydanticValidationError, match="extra_forbidden"):
        ToolUsage.model_validate({"tokens": 0, "tool_calls": 1, "extra": 2})
