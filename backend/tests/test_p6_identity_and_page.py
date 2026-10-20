"""P6 身份、最小审批页与唯一网关静态边界单元测试。"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.errors import ForbiddenError, UnauthorizedError, ValidationError
from app.gating.identity import Permission, Principal, token_digest, validate_permissions
from app.gating.page import new_nonce, render_approval_page


def _principal(permissions: list[str]) -> Principal:
    return Principal(
        principal_id="local",
        display_name="Local",
        enabled=True,
        permissions=frozenset(permissions),
        credential_version=1,
        authorization_version=1,
        token_sha256="a" * 64,
    )


def test_token_digest_requires_long_opaque_token() -> None:
    with pytest.raises(UnauthorizedError):
        token_digest("short")
    with pytest.raises(UnauthorizedError):
        token_digest("x" * 47 + " bad space")
    digest = token_digest("x" * 48)
    assert len(digest) == 64
    assert digest == token_digest("x" * 48)
    assert digest != token_digest("y" * 48)


def test_permission_validation_and_require() -> None:
    assert validate_permissions(["view", "view", "decide_approval"]) == [
        "decide_approval",
        "view",
    ]
    with pytest.raises(ValidationError, match="未知权限"):
        validate_permissions(["root_everything"])
    principal = _principal(["view", "submit_intent"])
    principal.require(Permission.VIEW, Permission.SUBMIT_INTENT)
    with pytest.raises(ForbiddenError) as raised:
        principal.require(Permission.DECIDE_APPROVAL)
    assert raised.value.details["missing_permissions"] == ["decide_approval"]


def test_approval_page_has_no_unsafe_rendering_or_persistent_token() -> None:
    nonce = new_nonce()
    page = render_approval_page(nonce=nonce)
    assert nonce in page
    assert "innerHTML" not in page
    assert "localStorage" not in page
    assert "sessionStorage" not in page
    assert "document.cookie" not in page
    assert "Authorization" in page
    assert "textContent" in page
    assert "crypto.randomUUID" in page
    assert "confirm_target" in page
    assert "http://" not in page
    assert "https://" not in page
    assert "<script src=" not in page


def test_page_nonce_is_escaped() -> None:
    page = render_approval_page(nonce='"><script>alert(1)</script>')
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_gateway_is_only_module_that_calls_mcp_tool() -> None:
    """业务发送只经 Gateway；其计量恢复模块只能查询原动作回执。"""
    root = Path(__file__).resolve().parents[1] / "app"
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        relative = path.relative_to(root).as_posix()
        if relative.startswith(("mcp/", "gating/gateway.py", "gating/runtime.py")):
            continue
        text = path.read_text(encoding="utf-8")
        if relative == "gating/receipt_query.py":
            calls = [
                node
                for node in ast.walk(ast.parse(text))
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "call_tool"
            ]
            assert len(calls) == 1
            assert calls[0].args and isinstance(calls[0].args[0], ast.Constant)
            assert calls[0].args[0].value == "get_tool_receipt"
            assert "StdioMcpClient(" not in text
            continue
        if "call_tool(" in text or "StdioMcpClient(" in text:
            offenders.append(relative)
    assert offenders == []


def test_all_tool_operations_are_registered_in_one_place() -> None:
    """不允许在注册表之外新增未登记的工具名/风险等级。"""
    from app.mcp.types import build_default_registry

    registry = build_default_registry()
    assert set(registry.descriptors()) == {
        "query_facts",
        "get_table_cells",
        "fetch_sec_xbrl",
        "fetch_peer_filing",
        "export_report",
        "import_document",
        "delete_document",
        "purge_run_data",
        "get_tool_receipt",
    }
    tree = ast.parse(
        (Path(__file__).resolve().parents[1] / "app/mcp/types.py").read_text(encoding="utf-8")
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "build_default_registry"
        for node in ast.walk(tree)
    )
