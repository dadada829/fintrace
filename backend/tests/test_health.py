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
from tests.conftest import (
    build_app,
    make_config_file,
    make_env,
    make_health_checks,
    make_registry,
    reset_config,
)


class TestRegistry:
    @pytest.mark.asyncio
    async def test_runs_all_registered_checks(self):
        registry = make_registry()
        results = await registry.run_all()
        # 项数与 make_health_checks() 一致（含 embedding）：夹具少一项时，
        # 端点测试全程跑在一个比生产小的注册表上（O-25）
        assert {r.name for r in results} == {"database", "redis", "llm", "embedding", "disk"}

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
        assert registry.names() == ["database", "disk", "embedding", "llm", "redis"]

    def test_fixture_covers_every_declared_check(self, tmp_path: Path) -> None:
        """夹具清单必须覆盖**配置里声明且已接线**的每一项检查（O-25）。

        此前夹具只有 4 项（缺 embedding），而生产 `config.yaml` 与 `scripts/smoke.py`
        都是 5 项：端点测试全程跑在"少一项"的注册表上，`test_health` 里那条
        `names() == [...]` 断言的其实是夹具自己 —— 把 embedding 从 `checks.py` 的
        factories 删掉，单测全绿，只有 smoke 才会红。

        断言方向很关键：**不能**拿"生产注册表的 names()"来对照 ——
        接线被删掉时生产集合也会同步变小，两边一起缩，测试照样绿
        （这个错版用变异验证过：删 embedding 接线它不红）。所以这里以
        **随仓库发布的 config.yaml 声明**为准，减去一份显式的"未接线"清单。

        `rerank` 之所以在豁免清单里：它在 config.yaml 里声明了，但 ADR-0020 决定
        lifespan/health 接线随 app/rag/ 一起做（TODO 5.9），注册表当前静默忽略它。
        豁免必须是**列出来**的，而不是"少哪项都行"。
        """
        from app.config.loader import load_config_file
        from app.config.settings import BACKEND_DIR

        shipped = load_config_file(Path(BACKEND_DIR) / "config.yaml")
        declared = set(shipped.health.checks)
        documented_not_wired = {"rerank"}  # 见 TODO 5.9；接线后请从这份清单删掉
        fixture_names = set(make_config_file(tmp_path).health.checks)
        production_names = set(
            build_default_registry(ConfigManager(make_env(), file_config=shipped)).names()
        )

        expected = declared - documented_not_wired
        missing_in_fixture = expected - fixture_names
        missing_in_registry = expected - production_names
        assert not missing_in_fixture, f"夹具缺少已声明的检查项：{sorted(missing_in_fixture)}"
        # 第二向：声明了但**没人接线**也必须被看见（这正是 rerank 的现状，
        # 而"少哪项都算绿"的写法会把它藏起来）
        assert not missing_in_registry, (
            f"配置声明了但注册表里没有（未接线）：{sorted(missing_in_registry)}"
        )
        assert documented_not_wired - declared == set(), "豁免清单里有未声明的项"

    @pytest.mark.asyncio
    async def test_disabled_llm_check_reports_skipped_through_the_real_registry(
        self, tmp_path: Path
    ) -> None:
        """`enabled=false` 必须由**默认注册表**落实为 SKIPPED、且原因是"被禁用"。

        原用例构造了一个"永远返回 skipped"的桩，再断言这个桩是 skipped ——
        断言自己的桩；真正的生产路径（`build_default_registry` 把
        `health.checks.llm.enabled` 传给 `registry.register`）从未被约束：
        把 enabled 传参改坏它照样绿（2026-09-21 优化审查 O-25，已用变异验证）。

        只断言"SKIPPED"还不够：这条链路上还有别的路径也会得到 SKIPPED，
        所以同时钉住**原因文案**来自注册表的禁用分支。
        """
        config = make_config_file(
            tmp_path, health={"timeout_s": 1.0, "checks": make_health_checks(llm=False)}
        )
        manager = ConfigManager(make_env(), file_config=config)

        registry = build_default_registry(manager)
        results = await registry.run_all()

        llm = next(r for r in results if r.name == "llm")
        assert llm.status is CheckStatus.SKIPPED, "enabled=false 必须变成 SKIPPED，而不是照常执行"
        assert "禁用" in llm.message, f"跳过原因应当来自禁用分支，实际是：{llm.message!r}"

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


def test_app_starts_without_any_external_dependency(tmp_path: Path) -> None:
    """P0 的关键性质：没有任何外部依赖时进程也能起来。

    "配置错"（起不来）与"依赖挂"（起来但 /readyz 503）必须是两种不同的
    表现，否则排障时无法区分。
    """
    app = build_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
    reset_config()
