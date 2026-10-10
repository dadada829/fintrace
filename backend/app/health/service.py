"""健康检查服务。

liveness 与 readiness 的差异在这里落地：
- liveness 只回答"进程还活着吗"，永远 200。它不该检查依赖，否则依赖抖动会
  触发重启风暴，而重启修不好依赖。
- readiness 汇总所有注册检查，critical 失败 → 不可接流量。
"""

from __future__ import annotations

from app import __version__
from app.config.manager import ConfigManager
from app.health.registry import (
    CheckRegistry,
    CheckResult,
    CheckStatus,
    HealthReport,
    OverallStatus,
    aggregate_status,
)
from app.observability.logging import get_logger

_logger = get_logger("fintrace.health")


class HealthService:
    def __init__(self, registry: CheckRegistry, config: ConfigManager) -> None:
        self._registry = registry
        self._config = config

    def liveness(self, *, uptime_s: float = 0.0) -> HealthReport:
        """进程级存活：不做任何依赖检查。

        `uptime_s` 由调用方（路由层）从 `app.state.started_at_monotonic` 算好传进来。
        以前这里写死 0.0，而 `routers/health.py::_uptime()` 就有正确的 monotonic
        实现——于是 `/healthz` 的 `data.uptime_s` 恒为 0，`Field(ge=0)` 的约束
        反而让监控以为读到的是真值（画出来是一条平线），比字段缺失更难发现。
        默认值保留 0.0 只是为了不破坏"不传也能构造"的旧调用方。
        """
        return HealthReport(
            status=OverallStatus.OK,
            service=self._config.file.app.name,
            version=__version__,
            env=self._config.env.env,
            uptime_s=round(uptime_s, 3),
            checks=[],
        )

    async def readiness(self, *, uptime_s: float) -> HealthReport:
        results = await self._registry.run_all()
        status = aggregate_status(results)

        if status is not OverallStatus.OK:
            # 只在非健康时记日志，避免探针高频调用把日志刷满
            _logger.warning(
                "readiness_not_ok",
                extra={
                    "status": str(status),
                    "failed_checks": [
                        r.name
                        for r in results
                        if r.status in (CheckStatus.FAILED, CheckStatus.DEGRADED)
                    ],
                },
            )

        return HealthReport(
            status=status,
            service=self._config.file.app.name,
            version=__version__,
            env=self._config.env.env,
            uptime_s=round(uptime_s, 3),
            checks=results,
        )


__all__ = ["CheckRegistry", "CheckResult", "CheckStatus", "HealthService", "OverallStatus"]
