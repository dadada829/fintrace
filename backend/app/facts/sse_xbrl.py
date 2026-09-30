"""上交所上市公司 XBRL 摘要接口适配器，用于独立交叉验证 A 股事实。"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.facts.metric_dict import by_code
from app.facts.models import PeriodType, Scope
from app.facts.validation import OfficialObservation

SSE_XBRL_ENDPOINT = "https://query.sse.com.cn/commonQuery.do"
SSE_XBRL_PAGE = "https://english.sse.com.cn/markets/dataservice/xbrl/companyinfo/"

# SQL id and field id are read from the SSE XBRL page's own query configuration.
# Keep this initial cross-check catalog intentionally narrow and explicit.
SSE_FIELDS: dict[str, tuple[str, str]] = {
    "total_revenue": ("COMMON_MAP_INCOMESTATEMENT_C", "S2020_0020"),
    "total_operating_revenue": ("COMMON_MAP_INCOMESTATEMENT_C", "S2020_0010"),
    "net_income": ("COMMON_MAP_INCOMESTATEMENT_C", "S2020_0300"),
    "basic_eps": ("COMMON_MAP_INCOMESTATEMENT_C", "S2020_0330"),
    "diluted_eps": ("COMMON_MAP_INCOMESTATEMENT_C", "S2020_0340"),
    "total_assets": ("COMMON_MAP_BALANCESHEET_C", "S2010_0380"),
    "total_liabilities": ("COMMON_MAP_BALANCESHEET_C", "S2010_0690"),
    "cfo_operating": ("COMMON_MAP_CASHFLOW_C", "S2030_0250"),
}

REPORT_PERIODS: dict[int, tuple[int, int]] = {
    1000: (6, 30),  # semi-annual report
    4000: (3, 31),  # first-quarter report
    4400: (9, 30),  # third-quarter report
    5000: (12, 31),  # annual report
}
SQL_IDS = tuple(dict.fromkeys(sql_id for sql_id, _field in SSE_FIELDS.values()))


class SSEReportUnavailableError(RuntimeError):
    """The SSE XBRL page has no annual/period data for the requested report year."""


def _expected_end(year: int, report_period_id: int) -> date:
    if not 1990 <= year <= 2100 or report_period_id not in REPORT_PERIODS:
        raise ValueError("上交所报告年度或报告期类型无效")
    month, day = REPORT_PERIODS[report_period_id]
    return date(year, month, day)


async def fetch_sse_xbrl_latest_year(
    stock_code: str,
    report_period_id: int,
    *,
    client: httpx.AsyncClient,
) -> int | None:
    """Return the latest report year advertised by the SSE XBRL page for a report type."""
    if re.fullmatch(r"\d{6}", stock_code) is None:
        raise ValueError("上交所股票代码必须是 6 位数字")
    if report_period_id not in REPORT_PERIODS:
        raise ValueError("上交所报告期类型无效")
    response = await client.get(
        SSE_XBRL_ENDPOINT,
        params={
            "isPagination": "false",
            "sqlId": "COMMON_MAP_MAXYEAR_L",
            "STOCK_ID": stock_code,
            "REPORT_PERIOD_ID": str(report_period_id),
        },
        headers={
            "Referer": f"{SSE_XBRL_PAGE}?stock_id={stock_code}",
            "Accept": "application/json",
            "User-Agent": "FinTrace P2 validation probe/0.1",
        },
    )
    response.raise_for_status()
    payload = response.json()
    if (
        not isinstance(payload, dict)
        or payload.get("sqlId") != "COMMON_MAP_MAXYEAR_L"
        or not isinstance(payload.get("result"), list)
    ):
        raise ValueError("上交所 XBRL 年份查询返回结构无效")
    rows = payload["result"]
    if not rows:
        return None
    if len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("上交所 XBRL 年份查询不是唯一结果")
    raw_year = rows[0].get("REPORT_YEAR")
    if raw_year in (None, "", "-"):
        return None
    try:
        year = int(raw_year)
    except (TypeError, ValueError) as exc:
        raise ValueError("上交所 XBRL 最新年份不是整数") from exc
    if not 1990 <= year <= 2100:
        raise ValueError("上交所 XBRL 最新年份超出允许范围")
    return year


async def _fetch_statement(
    *,
    stock_code: str,
    year: int,
    report_period_id: int,
    sql_id: str,
    client: httpx.AsyncClient,
) -> tuple[dict[str, Any], str]:
    params = {
        "isPagination": "false",
        "sqlId": sql_id,
        "type": "inParams",
        "REPORT_YEAR": str(year),
        "STOCK_ID": stock_code,
        "REPORT_PERIOD_ID": str(report_period_id),
    }
    response = await client.get(
        SSE_XBRL_ENDPOINT,
        params=params,
        headers={
            "Referer": f"{SSE_XBRL_PAGE}?stock_id={stock_code}",
            "Accept": "application/json",
            "User-Agent": "FinTrace P2 validation probe/0.1",
        },
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or payload.get("sqlId") != sql_id:
        raise ValueError(f"上交所返回的 SQL 标识与请求不符：{sql_id}")
    rows = payload.get("result")
    if not isinstance(rows, list):
        raise ValueError(f"上交所返回缺少 result 数组：{sql_id}")
    expected_stock_id = f"{stock_code}.SS"
    matching_rows = [
        row
        for row in rows
        if isinstance(row, dict)
        and row.get("STOCK_ID") == expected_stock_id
        and str(row.get("REPORT_YEAR")) == str(year)
    ]
    if len(matching_rows) != 1:
        raise ValueError(
            f"上交所 {stock_code} {year}/{report_period_id} {sql_id} 返回"
            f"{len(matching_rows)} 条匹配记录，要求恰好 1 条"
        )
    source_url = f"{response.url}"
    return matching_rows[0], source_url


async def fetch_sse_xbrl_observations(
    stock_code: str,
    year: int,
    report_period_id: int,
    *,
    client: httpx.AsyncClient,
) -> list[OfficialObservation]:
    """获取上交所公司 XBRL 三大表数据并转成可复用的独立观察值。

    上交所接口返回基本单位数值。只有明确映射字段会进入观察值；接口缺字段、
    空值或“-”不会补零。发生额按报告年初至报告期末，时点指标不设置起点。
    """
    if re.fullmatch(r"\d{6}", stock_code) is None:
        raise ValueError("上交所股票代码必须是 6 位数字")
    period_end = _expected_end(year, report_period_id)
    latest_year = await fetch_sse_xbrl_latest_year(stock_code, report_period_id, client=client)
    if latest_year is None or year > latest_year:
        raise SSEReportUnavailableError(
            f"上交所 XBRL 当前无 {stock_code} {year} 年报告数据；"
            f"该类报告接口最新年份为 {latest_year}"
        )
    statements: dict[str, tuple[dict[str, Any], str]] = {}
    for sql_id in SQL_IDS:
        statements[sql_id] = await _fetch_statement(
            stock_code=stock_code,
            year=year,
            report_period_id=report_period_id,
            sql_id=sql_id,
            client=client,
        )

    observations: list[OfficialObservation] = []
    for metric_code, (sql_id, field_id) in SSE_FIELDS.items():
        metric = by_code(metric_code)
        if metric is None:
            raise RuntimeError(f"上交所字段映射引用了未知指标：{metric_code}")
        raw_value = statements[sql_id][0].get(field_id)
        if raw_value is None or raw_value == "-":
            continue
        try:
            value = Decimal(str(raw_value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"上交所字段 {field_id} 不是有效数值") from exc
        if not value.is_finite():
            raise ValueError(f"上交所字段 {field_id} 不是有限数值")
        is_duration = metric.period_type == PeriodType.DURATION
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
                source_url=statements[sql_id][1],
                concept=field_id,
            )
        )
    return observations
