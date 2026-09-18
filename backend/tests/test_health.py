"""健康检查测试。

这一组测试守的是 liveness / readiness 的语义边界 —— 这是运维正确性的核心，
也是最容易被"顺手加个检查"改坏的地方：

- liveness 永远 200：一旦让它依赖外部服务，依赖抖动会触发重启风暴，
  而重启修不好依赖，结果是服务永久不可用。
- critical=False 的失败不能摘流量：Redis/LLM 挂了不该让整个服务下线。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config.manager import ConfigManager
from app.health.checks import build_default_registry, make_disk_check
from app.health.registry import (
    CheckOutcome,
    CheckRegistry,
    CheckResult,
    CheckStatus,
    OverallStatus,
    aggregate_status,
)
from app.health.service import HealthService
from tests.conftest import build_app, make_config_file, make_env, make_registry, reset_config


class TestRegistry:
    @pytest.mark.asyncio
    async def test_runs_all_registered_checks(self):
        registry = make_registry()
        results = await registry.run_all()
        assert {r.name for r in results} == {"database", "redis", "llm", "disk"}

    @pytest.mark.asyncio
    async def test_timeout_is_reported_as_failure(self):
        """挂住的检查必须被超时切断。

        否则探针自身超时，运维会看到"探针无响应"，无法判断是进程死了
        还是某个依赖卡住了。
        """
        registry = CheckRegistry()

        async def _hang() -> CheckOutcome:
            await asyncio.sleep(5)
            return CheckOutcome.ok()

        registry.register("hang", _hang, timeout_s=0.05)
        results = await registry.run_all()

        assert results[0].status is CheckStatus.FAILED
        assert "超时" in results[0].message

    @pytest.mark.asyncio
    async def test_raising_check_is_contained(self):
        """一个检查抛异常不能影响其他检查的执行。"""
        registry = CheckRegistry()

        async def _boom() -> CheckOutcome:
            raise RuntimeError("internal detail")

        async def _fine() -> CheckOutcome:
            return CheckOutcome.ok()

        registry.register("boom", _boom, timeout_s=1.0)
        registry.register("fine", _fine, timeout_s=1.0)
        results = {r.name: r for r in await registry.run_all()}

        assert results["boom"].status is CheckStatus.FAILED
        assert results["boom"].message == "检查异常：RuntimeError"
        assert results["fine"].status is CheckStatus.OK

    @pytest.mark.asyncio
    async def test_disabled_check_is_skipped_not_ok(self):
        """禁用 ≠ 通过。这两者混淆会给出虚假的安全感。"""
        registry = CheckRegistry()

        async def _ok() -> CheckOutcome:
            return CheckOutcome.ok()

        registry.register("off", _ok, enabled=False, critical=True)
        results = await registry.run_all()

        assert results[0].status is CheckStatus.SKIPPED

    def test_duplicate_registration_is_rejected(self):
        registry = CheckRegistry()

        async def _ok() -> CheckOutcome:
            return CheckOutcome.ok()

        registry.register("dup", _ok)
        with pytest.raises(ValueError, match="重复注册"):
            registry.register("dup", _ok)


class TestAggregate:
    def _result(self, name: str, status: CheckStatus, critical: bool) -> CheckResult:
        return CheckResult(name=name, status=status, critical=critical)

    def test_all_ok(self):
        checks = [self._result("a", CheckStatus.OK, True)]
        assert aggregate_status(checks) is OverallStatus.OK

    def test_critical_failure_yields_failed(self):
        checks = [self._result("db", CheckStatus.FAILED, True)]
        assert aggregate_status(checks) is OverallStatus.FAILED

    def test_non_critical_failure_yields_degraded(self):
        """非关键依赖失败 → degraded，仍可接流量。"""
        checks = [
            self._result("db", CheckStatus.OK, True),
            self._result("redis", CheckStatus.FAILED, False),
        ]
        assert aggregate_status(checks) is OverallStatus.DEGRADED

    def test_skipped_does_not_affect_status(self):
        """ "没检查"不能把整体拖成 degraded，否则禁用检查就等于制造告警。"""
        checks = [
            self._result("db", CheckStatus.OK, True),
            self._result("redis", CheckStatus.SKIPPED, False),
        ]
        assert aggregate_status(checks) is OverallStatus.OK

    def test_empty_is_ok(self):
        assert aggregate_status([]) is OverallStatus.OK


class TestHealthService:
    @pytest.mark.asyncio
    async def test_liveness_never_checks_dependencies(self, tmp_path: Path) -> None:
        """liveness 即使所有依赖都挂了也必须 OK，且不产生任何检查项。"""
        registry = make_registry(
            database=CheckOutcome.failed("down"),
            redis=CheckOutcome.failed("down"),
            disk=CheckOutcome.failed("full"),
        )
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        service = HealthService(registry, manager)

        report = service.liveness()
        assert report.status is OverallStatus.OK
        assert report.checks == []

    @pytest.mark.asyncio
    async def test_readiness_reflects_critical_failure(self, tmp_path: Path) -> None:
        registry = make_registry(database=CheckOutcome.failed("连接失败"))
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        service = HealthService(registry, manager)

        report = await service.readiness(uptime_s=1.5)
        assert report.status is OverallStatus.FAILED
        assert report.ready is False
        assert report.uptime_s == 1.5


class TestEndpoints:
    def test_healthz_always_200_even_when_deps_down(self, unready_client: TestClient) -> None:
        """liveness 在依赖全挂时仍返回 200 —— 防止重启风暴。"""
        response = unready_client.get("/healthz")
        assert response.status_code == 200
        body = response.json()
        assert body["code"] == "OK"
        assert body["data"]["status"] == "ok"

    def test_readyz_503_when_critical_dependency_fails(self, unready_client: TestClient) -> None:
        response = unready_client.get("/readyz")
        assert response.status_code == 503

        body = response.json()
        # 503 的时候最需要知道是哪个依赖挂了，所以 checks 明细必须保留
        assert body["data"]["status"] == "failed"
        failed = [c for c in body["data"]["checks"] if c["status"] == "failed"]
        assert [c["name"] for c in failed] == ["database"]
        assert failed[0]["critical"] is True

    def test_readyz_200_but_degraded_when_only_non_critical_fails(
        self, degraded_client: TestClient
    ) -> None:
        """Redis/LLM 这类非关键依赖挂了不该摘流量。"""
        response = degraded_client.get("/readyz")
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "degraded"

    def test_readyz_ok(self, client: TestClient) -> None:
        response = client.get("/readyz")
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["status"] == "ok"
        assert body["trace_id"]

    def test_readyz_reports_latency_and_critical_flag(self, client: TestClient) -> None:
        checks = client.get("/readyz").json()["data"]["checks"]
        for check in checks:
            assert "latency_ms" in check
            assert isinstance(check["critical"], bool)
            assert check["status"] in {"ok", "degraded", "failed", "skipped"}

    def test_health_routes_are_not_under_api_prefix(self, client: TestClient) -> None:
        """探针挂根路径：基础设施关注点不该随业务 API 版本变化。"""
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/v1/healthz").status_code == 404


class TestDefaultRegistry:
    def test_registers_all_configured_checks(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        registry = build_default_registry(manager)
        assert registry.names() == ["database", "disk", "llm", "redis"]

    def test_unknown_check_in_config_is_ignored(self, tmp_path: Path) -> None:
        """配置里写了尚未实现的检查不能导致启动失败。

        这样配置文件可以先于代码演进（例如预留 custom_check），
        而不是必须两边同时改。
        """
        config = make_config_file(tmp_path)
        config.health.checks["not_yet_implemented"] = config.health.checks["database"].model_copy()
        manager = ConfigManager(make_env(), file_config=config)

        registry = build_default_registry(manager)
        assert "not_yet_implemented" not in registry.names()


class TestDiskCheck:
    @pytest.mark.asyncio
    async def test_passes_when_enough_space(self, tmp_path: Path) -> None:
        outcome = await make_disk_check(str(tmp_path), min_free_mb=0)()
        assert outcome.status is CheckStatus.OK
        assert outcome.details is not None
        assert "free_mb" in outcome.details

    @pytest.mark.asyncio
    async def test_fails_when_below_threshold(self, tmp_path: Path) -> None:
        outcome = await make_disk_check(str(tmp_path), min_free_mb=10**9)()
        assert outcome.status is CheckStatus.FAILED
        assert "可用空间不足" in outcome.message

    @pytest.mark.asyncio
    async def test_missing_directory_is_degraded_and_not_created(self, tmp_path: Path) -> None:
        """R-03：探针必须只读 —— 目录缺失时不得代为创建。

        旧实现会在探针里 mkdir，后果有两个：
        1. 一次 GET /readyz 就在磁盘上建目录（写副作用，与 ADR-0005 冲突）；
        2. 生产环境 data_dir 通常是挂载点，目录缺失说明**卷没挂上**，
           自动建一个本地目录会让服务"看起来正常"并往错误的磁盘写数据。
        所以这里同时断言两件事：状态是 degraded，且目录**没有被创建**。
        """
        target = tmp_path / "nested" / "var"
        outcome = await make_disk_check(str(target), min_free_mb=0)()

        assert outcome.status is CheckStatus.DEGRADED
        assert "不存在" in outcome.message
        assert not target.exists(), "探针产生了写副作用：它把数据目录建出来了"


class TestLlmCheck:
    @pytest.mark.asyncio
    async def test_unconfigured_is_degraded_not_failed(self):
        """未配置模型属于 degraded：本地开发常态，不该阻止接流量。"""
        from app.llm.client import LLMClient

        client = LLMClient(base_url="https://api.example.com/v1", api_key=None, model="m")
        ok, message = await client.health(probe=False)
        assert ok is False
        assert "未配置" in message

    @pytest.mark.asyncio
    async def test_configured_without_probe_is_ok(self):
        from app.llm.client import LLMClient

        client = LLMClient(base_url="https://api.example.com/v1", api_key="k", model="m")
        ok, message = await client.health(probe=False)
        assert ok is True
        assert "未开启探活" in message

    @pytest.mark.asyncio
    async def test_probe_failure_does_not_leak_key(self):
        """探活失败的说明里不能带出 API Key。"""
        from app.llm.client import LLMClient

        client = LLMClient(
            base_url="http://127.0.0.1:1/v1", api_key="sk-fixtureA1b2C3d4E5f6", model="m"
        )
        ok, message = await client.health(probe=True)
        assert ok is False
        assert "sk-fixtureA1b2C3d4E5f6" not in message

    @pytest.mark.asyncio
    async def test_disabled_llm_check_reports(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        registry = make_registry(llm=CheckOutcome.skipped("已禁用"))
        manager_ok = manager  # 保持引用，避免误删
        assert manager_ok is not None
        results = await registry.run_all()
        llm = next(r for r in results if r.name == "llm")
        assert llm.status is CheckStatus.SKIPPED


def test_app_starts_without_any_external_dependency(tmp_path: Path) -> None:
    """P0 的关键性质：没有任何外部依赖时进程也能起来。

    "配置错"（起不来）与"依赖挂"（起来但 /readyz 503）必须是两种不同的
    表现，否则排障时无法区分。
    """
    app = build_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
    reset_config()
