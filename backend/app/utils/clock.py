"""时间工具。

统一用 UTC 且带时区（aware datetime）。财报场景里期间、时点、时区都极其敏感
（"期末"是哪一天的 24:00？跨时区标的怎么对齐？），所以从 P0 就禁止 naive
datetime 出现在系统里 —— 一旦混入，后面要靠猜来修。

注意：这里不做"本地时区"转换。对外展示用哪个时区由前端/报告层决定，
存储层始终是 UTC。
"""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """当前 UTC 时间（aware）。"""
    return datetime.now(UTC)


def iso_now() -> str:
    """ISO-8601 字符串，毫秒精度，Z 结尾。"""
    return utc_now().isoformat(timespec="milliseconds").replace("+00:00", "Z")


def to_iso(value: datetime) -> str:
    """把 datetime 规范化为 ISO-8601 字符串。naive 值按 UTC 解释。"""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
