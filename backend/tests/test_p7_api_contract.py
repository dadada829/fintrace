"""P7 路由装配与 fail-closed 测试（不需要数据库）。"""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.config.loader import load_config_file
from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.main import create_app
from tests.conftest import make_config_file, make_env


def _app(tmp_path: Path):
    env = make_env()
    return create_app(
        env,
        config=ConfigManager(env, file_config=make_config_file(tmp_path)),
        configure_logging=False,
        load_db_overrides=False,
    )


def test_p7_read_routes_fail_closed_without_governance(tmp_path: Path) -> None:
    app = _app(tmp_path)
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/p7/runs",
            headers={"Authorization": "Bearer " + "a" * 40},
        )
    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "SYS_1007"
    # 依赖在端点前就要求 P6 治理运行时；未启用 P7 时同样 fail-closed。
    assert "P6" in body["message"]
    assert body["data"] is None


def test_p7_enabled_without_governance_runtime_fails_closed(tmp_path: Path) -> None:
    app = _app(tmp_path)
    app.state.p7_enabled = True
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/p7/runs",
            headers={"Authorization": "Bearer " + "a" * 40},
        )
    assert response.status_code == 500
    assert response.json()["code"] == "SYS_1007"
    assert "P6" in response.json()["message"]


def test_p7_section_requires_governance() -> None:
    with pytest.raises(ValidationError, match=r"p7\.enabled 需要 governance\.enabled"):
        ConfigFile(p7={"enabled": True})


async def test_legacy_guard_is_noop_when_p7_disabled() -> None:
    from app.gating.run_guards import protect_legacy_run_view

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(p7_enabled=False)))
    await protect_legacy_run_view(cast(Any, request), uuid.uuid4())


def test_p7_routes_are_mounted_with_versioned_schemas(tmp_path: Path) -> None:
    app = _app(tmp_path)
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]
    expected = {
        "/api/v1/p7/preparation-options",
        "/api/v1/p7/preparations",
        "/api/v1/p7/preparations/{preparation_id}",
        "/api/v1/p7/preparations/{preparation_id}/confirm",
        "/api/v1/p7/preparations/{preparation_id}/start",
        "/api/v1/p7/runs",
        "/api/v1/p7/runs/{run_id}",
        "/api/v1/p7/runs/{run_id}/events",
        "/api/v1/p7/runs/{run_id}/replay",
        "/api/v1/p7/runs/{run_id}/cost",
        "/api/v1/p7/runs/{run_id}/contexts/{step_id}",
        "/api/v1/p7/runs/{run_id}/sources/{doc_id}/file",
        "/api/v1/p7/runs/{run_id}/sources/{doc_id}/text",
        "/api/v1/p7/runs/{run_id}/report",
        "/api/v1/p7/runs/{run_id}/citations/{citation_id}",
        "/api/v1/p7/runs/{run_id}/claims/{claim_id}",
        "/api/v1/p7/runs/{run_id}/cancel",
        "/api/v1/p7/runs/{run_id}/resume",
        "/api/v1/p7/runs/{run_id}/stream",
    }
    assert expected <= set(paths)
    assert paths["/api/v1/p7/preparation-options"].keys() == {"get"}
    assert paths["/api/v1/p7/preparations"].keys() == {"post"}
    assert "202" in paths["/api/v1/p7/preparations"]["post"]["responses"]
    assert paths["/api/v1/p7/preparations/{preparation_id}"].keys() == {"get"}
    assert paths["/api/v1/p7/preparations/{preparation_id}/confirm"].keys() == {"post"}
    assert paths["/api/v1/p7/preparations/{preparation_id}/start"].keys() == {"post"}


def test_p7_stream_is_timeout_exempt() -> None:
    """SSE 长流不能被请求超时掐断：config.yaml 必须豁免 /api/v1/p7 前缀。"""
    config = load_config_file(Path(__file__).resolve().parents[1] / "config.yaml")
    assert "/api/v1/p7" in config.http.request_timeout_skip_paths


def test_p7_permissions_are_registered() -> None:
    from app.gating.identity import Permission, validate_permissions

    assert validate_permissions(
        [
            "view_run",
            "view_all_runs",
            "operate_run",
            "operate_all_runs",
            "create_run",
            "read_source",
        ]
    ) == [
        "create_run",
        "operate_all_runs",
        "operate_run",
        "read_source",
        "view_all_runs",
        "view_run",
    ]
    assert Permission.VIEW_RUN.value == "view_run"
    assert Permission.CREATE_RUN.value == "create_run"
    assert Permission.READ_SOURCE.value == "read_source"


@pytest.mark.parametrize(
    ("state", "method", "path", "status"),
    [
        ("p7", "GET", "/api/v1/p7/preparation-options", 204),
        ("preparation", "GET", "/api/v1/p7/preparation-options", 204),
        ("preparation", "POST", "/api/v1/p7/preparations", 204),
        (
            "preparation",
            "GET",
            "/api/v1/p7/preparations/00000000-0000-0000-0000-000000000001",
            204,
        ),
        (
            "preparation",
            "POST",
            "/api/v1/p7/preparations/00000000-0000-0000-0000-000000000001/confirm",
            204,
        ),
        (
            "preparation",
            "POST",
            "/api/v1/p7/preparations/00000000-0000-0000-0000-000000000001/start",
            204,
        ),
        ("p7", "GET", "/api/v1/p7/runs", 401),
        ("preparation", "POST", "/api/v1/p7/runs/00000000-0000-0000-0000-000000000001/cancel", 401),
        ("preparation", "GET", "/api/v1/runs", 401),
    ],
)
def test_product_access_opens_only_explicit_preparation_routes(state, method, path, status):
    app = FastAPI()
    app.state.p7_enabled = state == "p7"
    app.state.preparation_enabled = state == "preparation"

    @app.api_route("/{path:path}", methods=["GET", "POST"])
    async def reached_route(path: str):
        return Response(status_code=204)

    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {
                    "principal": "fixture",
                    "token_sha256": hashlib.sha256(b"fixture").hexdigest(),
                }
            ]
        ),
    )
    with TestClient(app) as client:
        response = client.request(method, path)
    assert response.status_code == status
