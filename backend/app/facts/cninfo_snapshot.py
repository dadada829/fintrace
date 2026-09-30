"""CNINFO public company snapshot adapter for limited A-share cross-checking."""

from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.facts.metric_dict import by_code
from app.facts.models import PeriodType, Scope
from app.facts.validation import OfficialObservation

CNINFO_API = "https://www.cninfo.com.cn/data/yellowpages/singleStockData"
CNINFO_PAGE = "https://www.cninfo.com.cn/new/snapshot/companyDetailCn"
JSONP_CALLBACK = "fintraceCallback"
CNINFO_SCALE = 1_000_000  # 页面单位为百万元。

# The public snapshot exposes only a narrow, stable subset of the statements.
CNINFO_FIELDS: dict[str, tuple[str, str]] = {
    "total_assets": ("assetsData", "总资产"),
    "total_liabilities": ("assetsData", "总负债"),
    "total_revenue": ("profitsData", "营业收入"),
    "cost_of_revenue": ("profitsData", "营业成本"),
    "operating_income": ("profitsData", "营业利润"),
    "income_before_tax": ("profitsData", "利润总额"),
    "net_income": ("profitsData", "净利润"),
    "cfo_operating": ("cashFlowData", "经营活动产生的现金流量净额"),
}


class CNINFOReportUnavailableError(RuntimeError):
    """The public snapshot does not contain the requested annual report year."""


def _parse_jsonp(text: str) -> dict[str, Any]:
    match = re.fullmatch(rf"\s*{re.escape(JSONP_CALLBACK)}\((.*)\)\s*;?\s*", text, re.DOTALL)
    if match is None:
        raise ValueError("CNINFO JSONP 响应缺少预期 callback 包装")
    payload = json.loads(match.group(1), parse_float=Decimal)
    if not isinstance(payload, dict):
        raise ValueError("CNINFO JSONP 响应不是对象")
    return payload


async def fetch_cninfo_snapshot_observations(
    stock_code: str,
    year: int,
    *,
    client: httpx.AsyncClient,
) -> list[OfficialObservation]:
    """Fetch public statement rows and expose only explicitly mapped observations.

    CNINFO's snapshot is a rounded secondary presentation sourced from issuer reports,
    with integer-million values and consolidated scope. It is useful for coarse checking;
    absent metrics/years remain absent and candidate currency is never backfilled.
    """
    if re.fullmatch(r"\d{6}", stock_code) is None or not 1990 <= year <= 2100:
        raise ValueError("CNINFO 查询需要 6 位证券代码和有效报告年度")
    response = await client.get(
        CNINFO_API,
        params={
            "scode": stock_code,
            "sign": "",
            "type": "1",
            "mergerMark": "financeData",
            "jsonpCallback": JSONP_CALLBACK,
        },
        headers={
            "Referer": f"{CNINFO_PAGE}?code={stock_code}",
            "Accept": "application/javascript, application/json, */*",
            "User-Agent": "FinTrace P2 validation probe/0.1",
        },
    )
    response.raise_for_status()
    payload = _parse_jsonp(response.text)

    groups: dict[str, list[Any]] = {}
    for group_name in {group for group, _label in CNINFO_FIELDS.values()}:
        rows = payload.get(group_name)
        if not isinstance(rows, list):
            raise ValueError(f"CNINFO 财务响应缺少 {group_name} 数组")
        groups[group_name] = rows

    requested_year = str(year)
    available_years = {
        str(key)
        for rows in groups.values()
        for row in rows
        if isinstance(row, dict)
        for key in row
        if re.fullmatch(r"20\d{2}", str(key))
    }
    if requested_year not in available_years:
        latest_year = max(available_years, default="none")
        raise CNINFOReportUnavailableError(
            f"CNINFO 公司要览没有 {stock_code} {year} 年财务数据；"
            f"当前返回年份为 {', '.join(sorted(available_years)) or latest_year}"
        )

    period_end = date(year, 12, 31)
    observations: list[OfficialObservation] = []
    for metric_code, (group_name, label) in CNINFO_FIELDS.items():
        metric = by_code(metric_code)
        if metric is None:
            raise RuntimeError(f"CNINFO 字段映射引用了未知指标：{metric_code}")
        rows = [
            row
            for row in groups[group_name]
            if isinstance(row, dict)
            and row.get("index") == label
            and row.get(requested_year) is not None
        ]
        if len(rows) > 1:
            raise ValueError(f"CNINFO {group_name} 中指标 {label} 有重复年度行")
        if not rows:
            continue
        raw_value = rows[0][requested_year]
        try:
            value = Decimal(str(raw_value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"CNINFO 指标 {label} 不是有效数值") from exc
        if not value.is_finite():
            raise ValueError(f"CNINFO 指标 {label} 不是有限数值")
        is_duration = metric.period_type == PeriodType.DURATION
        source_url = f"{response.url}"
        observations.append(
            OfficialObservation(
                metric_code=metric_code,
                value=value,
                currency="CNY",
                period_end=period_end,
                period_start=date(year, 1, 1) if is_duration else None,
                scope=Scope.CONSOLIDATED,
                period_type=metric.period_type,
                entity_key=stock_code,
                source_url=source_url,
                concept=label,
                scale=CNINFO_SCALE,
                rounding_quantum=Decimal(1),
            )
        )
    return observations
