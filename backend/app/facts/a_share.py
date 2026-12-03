"""A 股辅助来源适配；财经聚合接口不标为交易所官方。"""

from __future__ import annotations

import asyncio
import importlib
import re
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.facts.metric_dict import by_code
from app.facts.models import PeriodType, Scope
from app.facts.validation import OfficialObservation

SINA_FIELDS = {
    # 资产负债表：只登记与词典科目语义一致的明确行名。
    "资产总计": "total_assets",
    "负债合计": "total_liabilities",
    "所有者权益合计": "total_equity",
    "股东权益合计": "total_equity",
    "货币资金": "cash_and_equivalents",
    "固定资产净额": "property_plant_equipment",
    "无形资产": "intangible_assets",
    "商誉": "goodwill",
    "其他资产": "other_assets",
    "其他应收款": "other_receivables",
    "其他应付款": "other_payables",
    "应付账款": "accounts_payable",
    "存货": "inventories",
    "合同负债": "contract_liabilities",
    "其他流动资产": "other_current_assets",
    "流动资产合计": "total_current_assets",
    "非流动资产合计": "total_noncurrent_assets",
    "流动负债合计": "total_current_liabilities",
    "非流动负债合计": "total_noncurrent_liabilities",
    "递延所得税资产": "deferred_tax_assets",
    "递延所得税负债": "deferred_tax_liabilities",
    # 真实年报缓存仍使用旧称时，借项/贷项分别是递延所得税资产/负债。
    "递延税款借项": "deferred_tax_assets",
    "递延税款贷项": "deferred_tax_liabilities",
    # 新浪会把完整标准名中的说明括号保留在字段键里，语义仍是权益合计。
    "所有者权益(或股东权益)合计": "total_equity",
    "客户存款(吸收存款)": "deposits",
    "吸收存款": "deposits",
    "短期借款": "short_term_borrowings",
    "资本公积": "additional_paid_in_capital",
    "其他综合收益": "accumulated_other_comprehensive",
    "未分配利润": "retained_earnings",
    "少数股东权益": "minority_interest",
    # 利润表。
    "营业收入": "total_revenue",
    "营业总收入": "total_operating_revenue",
    "净利润": "net_income",
    "归属于母公司所有者的净利润": "net_income_attributable_parent",
    # 部分报表省略“所有者”一词；保留归属主体，不映射到净利润总额。
    "归属于母公司的净利润": "net_income_attributable_parent",
    "净利息收入": "net_interest_income",
    "手续费及佣金收入": "fee_commission_income",
    "手续费及佣金净收入": "net_fee_commission_income",
    "投资收益": "investment_income",
    "其他收益": "other_income",
    "营业利润": "operating_income",
    "利润总额": "income_before_tax",
    "营业成本": "cost_of_revenue",
    "销售费用": "marketing",
    "管理费用": "general_and_administrative",
    "业务及管理费用": "general_and_administrative",
    "研发费用": "research_and_development",
    "所得税费用": "income_tax_expense",
    "基本每股收益": "basic_eps",
    "稀释每股收益": "diluted_eps",
    # 现金流量表。
    "经营活动产生的现金流量净额": "cfo_operating",
    "投资活动产生的现金流量净额": "cfi_investing",
    "筹资活动产生的现金流量净额": "cff_financing",
    "购建固定资产、无形资产和其他长期资产支付的现金": "capital_expenditure",
    "分配股利、利润或偿付利息支付的现金": "cash_dividends_paid",
    "分配股利、利润或偿付利息所支付的现金": "cash_dividends_paid",
    "汇率变动对现金及现金等价物的影响": "fx_effect_on_cash",
    "现金及现金等价物净增加额": "net_change_in_cash",
    "现金及现金等价物净增加(减少)额": "net_change_in_cash",
    "期初现金及现金等价物余额": "cash_at_beginning_of_period",
    "期末现金及现金等价物余额": "cash_at_end_of_period",
}
SINA_STATEMENTS = {"资产负债表", "利润表", "现金流量表"}
SINA_DURATION_STATEMENTS = {"利润表", "现金流量表"}
_SINA_QUARTER_ENDS = {(3, 31), (6, 30), (9, 30), (12, 31)}


async def fetch_a_share_sina(ticker: str, statement: str) -> list[dict[str, Any]]:
    if re.fullmatch(r"(?:sh|sz)\d{6}", ticker) is None or statement not in {
        "资产负债表",
        "利润表",
        "现金流量表",
    }:
        raise ValueError("需要带 sh/sz 的股票代码与三大表名称")
    try:
        ak = importlib.import_module("akshare")
    except ImportError as exc:
        raise RuntimeError("A 股辅助接口需要安装项目 a-share 可选依赖") from exc
    frame = await asyncio.to_thread(ak.stock_financial_report_sina, stock=ticker, symbol=statement)
    # AKShare 将部分数据转换成 float；其结果只作辅助交叉校验，不能反写原文值。
    return [dict(row) for row in frame.to_dict(orient="records")]


def normalize_sina_report(
    rows: Sequence[dict[str, Any]], *, ticker: str, statement: str
) -> tuple[list[OfficialObservation], list[str]]:
    if statement not in SINA_STATEMENTS:
        raise ValueError("需要三大表名称")
    results = []
    diagnostics = []
    for row in rows:
        kind = str(row.get("类型", ""))
        scope = Scope.CONSOLIDATED if "合并" in kind else Scope.PARENT if "母公司" in kind else None
        currency = row.get("币种")
        if scope is None or currency not in {"CNY", "USD", "HKD"}:
            diagnostics.append("辅助来源缺少明确主体口径或币种")
            continue
        try:
            end = datetime.strptime(str(row["报告日"]), "%Y%m%d").date()
        except (KeyError, ValueError):
            diagnostics.append("辅助来源报告日无效")
            continue
        # 新浪接口的“类型”只标主体口径（如“合并期末”），不标发生额是否累计。
        # 利润表和现金流量表返回对应报告期的年初至今累计数；只接受法定季末，
        # 并将区间起点设为 1 月 1 日。其他日期不从报告日猜期间。
        duration = statement in SINA_DURATION_STATEMENTS
        if duration and (end.month, end.day) not in _SINA_QUARTER_ENDS:
            diagnostics.append(f"{end}: 报告日不是法定季度末，未推断发生额期间")
            continue
        start = date(end.year, 1, 1) if duration else None
        for label, code in SINA_FIELDS.items():
            metric = by_code(code)
            closing_cash = code == "cash_at_end_of_period" and statement == "现金流量表"
            if (
                metric is None
                or ((metric.period_type == PeriodType.DURATION) != duration and not closing_cash)
                or (code == "cash_at_end_of_period" and not closing_cash)
            ):
                continue
            raw = row.get(label)
            if raw is None:
                continue
            try:
                value = Decimal(str(raw))
            except ArithmeticError:
                diagnostics.append(f"{end}: {label} 不是数值")
                continue
            if not value.is_finite():
                continue
            results.append(
                OfficialObservation(
                    code,
                    value,
                    str(currency),
                    end,
                    None if closing_cash else start,
                    scope,
                    metric.period_type,
                    ticker,
                    f"https://vip.stock.finance.sina.com.cn/corp/go.php/vFD_FinanceSummary/stockid/{ticker[2:]}/displaytype/4.phtml",
                    label,
                )
            )
    return results, diagnostics
