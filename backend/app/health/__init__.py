"""健康检查子系统。"""

from __future__ import annotations

from app.health.checks import build_default_registry
from app.health.registry import (
    CheckOutcome,
    CheckRegistry,
    CheckResult,
    CheckStatus,
    HealthReport,
    OverallStatus,
    aggregate_status,
)
from app.health.service import HealthService

__all__ = [
    "CheckOutcome",
    "CheckRegistry",
    "CheckResult",
    "CheckStatus",
    "HealthReport",
    "HealthService",
    "OverallStatus",
    "aggregate_status",
    "build_default_registry",
]
