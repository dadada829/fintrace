"""健康检查的注册表与结果模型。

两套语义要分清，这是 k8s 里最容易被做错的地方：
  /healthz（liveness）  进程是否还活着。只有进程级问题才失败，
                        绝不能在依赖不可用时失败 —— 否则会被反复重启，
                        而重启根本修不好数据库。
  /readyz（readiness）  是否可以接流量。依赖不可用就该失败（摘流量），
                        但不重启进程。

critical 的含义：critical=True 的检查失败 → readiness 判为 failed（503）；
critical=False 的检查失败 → readiness 变 degraded（仍返回 200，但显式暴露）。

超时由每个检查自己声明，注册表负责兜底：任何检查都不能无限期挂住探针，
否则探针自身超时会导致误判 —— 探针误判本身就是一种故障。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.observability.logging import get_logger

_logger = get_logger("fintrace.health")


class CheckStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    FAILED = "failed"
    SKIPPED = "skipped"


class OverallStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    FAILED = "failed"


class CheckOutcome(BaseModel):
    """单个检查的结论。

    用显式对象而不是 (bool, str, dict) 元组：SKIPPED 与 OK 的区别很关键
    （"没检查"不等于"检查通过"），元组形式迟早会被写成 `return True` 糊过去。
    """

    status: CheckStatus
    message: str = ""
    details: dict[str, Any] | None = None

    # details 刻意用显式关键字参数而不是 **kwargs：如果用 **kwargs，调用方
    # 传入的 detail 键名一旦与 message 撞名就会静默改写说明文字，
    # 而且 mypy 无法在 **dict 展开处做检查。
    @classmethod
    def ok(cls, message: str = "ok", details: dict[str, Any] | None = None) -> CheckOutcome:
        return cls(status=CheckStatus.OK, message=message, details=details)

    @classmethod
    def degraded(cls, message: str, details: dict[str, Any] | None = None) -> CheckOutcome:
        return cls(status=CheckStatus.DEGRADED, message=message, details=details)

    @classmethod
    def failed(cls, message: str, details: dict[str, Any] | None = None) -> CheckOutcome:
        return cls(status=CheckStatus.FAILED, message=message, details=details)

    @classmethod
    def skipped(cls, message: str, details: dict[str, Any] | None = None) -> CheckOutcome:
        return cls(status=CheckStatus.SKIPPED, message=message, details=details)


CheckFn = Callable[[], Awaitable[CheckOutcome]]


class CheckResult(BaseModel):
    name: str
    status: CheckStatus
    critical: bool
    latency_ms: float = 0.0
    message: str = ""
    details: dict[str, Any] | None = None


class HealthReport(BaseModel):
    status: OverallStatus
    service: str
    version: str
    env: str
    uptime_s: float = Field(ge=0)
    checks: list[CheckResult] = Field(default_factory=list)

    @property
    def ready(self) -> bool:
        return self.status is not OverallStatus.FAILED


class RegisteredCheck(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    fn: CheckFn
    critical: bool = True
    timeout_s: float = 3.0
    enabled: bool = True


class CheckRegistry:
    """健康检查注册表。"""

    def __init__(self) -> None:
        self._checks: dict[str, RegisteredCheck] = {}

    def register(
        self,
        name: str,
        fn: CheckFn,
        *,
        critical: bool = True,
        timeout_s: float = 3.0,
        enabled: bool = True,
    ) -> None:
        if name in self._checks:
            raise ValueError(f"健康检查重复注册: {name}")
        self._checks[name] = RegisteredCheck(
            name=name, fn=fn, critical=critical, timeout_s=timeout_s, enabled=enabled
        )

    def names(self) -> list[str]:
        return sorted(self._checks)

    async def run_all(self) -> list[CheckResult]:
        """并发执行全部检查。单个检查失败不影响其他检查的执行。"""
        active = list(self._checks.values())
        if not active:
            return []
        return list(await asyncio.gather(*(self._run_one(check) for check in active)))

    async def _run_one(self, check: RegisteredCheck) -> CheckResult:
        started = time.perf_counter()

        def elapsed() -> float:
            return round((time.perf_counter() - started) * 1000, 2)

        if not check.enabled:
            return CheckResult(
                name=check.name,
                status=CheckStatus.SKIPPED,
                critical=check.critical,
                message="检查已被配置禁用",
            )

        try:
            outcome = await asyncio.wait_for(check.fn(), timeout=check.timeout_s)
        except TimeoutError:
            return CheckResult(
                name=check.name,
                status=CheckStatus.FAILED,
                critical=check.critical,
                latency_ms=elapsed(),
                message=f"检查超时（>{check.timeout_s}s）",
            )
        except Exception as exc:  # noqa: BLE001 -- 注册表隔离每个插件式检查，保证其余检查继续执行
            # 检查函数自身抛异常也是一种失败信号，但必须记录类型，
            # 否则会把"代码 bug"和"依赖真的挂了"混为一谈。
            _logger.warning(
                "health_check_error",
                extra={"check": check.name, "error_type": type(exc).__name__},
            )
            return CheckResult(
                name=check.name,
                status=CheckStatus.FAILED,
                critical=check.critical,
                latency_ms=elapsed(),
                message=f"检查异常：{type(exc).__name__}",
            )

        return CheckResult(
            name=check.name,
            status=outcome.status,
            critical=check.critical,
            latency_ms=elapsed(),
            message=outcome.message,
            details=outcome.details,
        )


def aggregate_status(checks: list[CheckResult]) -> OverallStatus:
    """把多个检查结果汇总成整体状态。SKIPPED 不参与判定。"""
    if any(c.status is CheckStatus.FAILED and c.critical for c in checks):
        return OverallStatus.FAILED
    if any(c.status in (CheckStatus.FAILED, CheckStatus.DEGRADED) for c in checks):
        return OverallStatus.DEGRADED
    return OverallStatus.OK
