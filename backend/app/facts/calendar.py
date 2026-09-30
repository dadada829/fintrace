"""兼容入口；期间解析的实现归属 ingest.periods（ADR-0025）。"""

from app.ingest.periods import (
    PRECISION_EXACT,
    PRECISION_YEAR,
    ColumnPeriod,
    detect_period_columns,
)

__all__ = ["PRECISION_EXACT", "PRECISION_YEAR", "ColumnPeriod", "detect_period_columns"]
