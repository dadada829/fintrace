"""逐格源上下文的报告范围门；日期、币种或发行人正确不能证明集团范围。"""

from collections.abc import Iterable
from typing import Any

from app.facts.models import Scope


def context_scope_reason(
    concept: str, dimensions: Iterable[tuple[str, str]], scope: Scope | None
) -> str | None:
    """已证明为子范围的普通科目不落集团事实；保留股份类别等非主体维度。"""
    if concept.startswith("BusinessCombinationRecognized"):
        return "业务合并取得资产／承担负债的交易分配，不是集团完整余额"
    for axis, member in dimensions:
        if concept.rsplit(":", 1)[-1] in {
            "FeeAndCommissionIncome",
            "FeeAndCommissionExpense",
            "FeeAndCommissionIncomeExpense",
        }:
            return "带维度的手续费组成不作为完整集团金额"
        if concept.rsplit(":", 1)[-1] in {
            "AccountsReceivableNetCurrent",
            "Goodwill",
            "IntangibleAssetsNetExcludingGoodwill",
            "FiniteLivedIntangibleAssetsNet",
            "ShortTermInvestments",
            "MarketableSecurities",
            "MarketableSecuritiesCurrent",
            "MarketableSecuritiesNoncurrent",
        }:
            entity_axes = {"LegalEntityAxis", "ConsolidatedEntitiesAxis"}
            allowed_members = (
                {
                    Scope.CONSOLIDATED: {
                        "us-gaap:ConsolidatedEntitiesMember",
                        "srt:ConsolidatedEntitiesMember",
                    },
                    Scope.PARENT: {"us-gaap:ParentCompanyMember", "srt:ParentCompanyMember"},
                }.get(scope, set())
                if scope is not None
                else set()
            )
            if axis.rsplit(":", 1)[-1] not in entity_axes or member not in allowed_members:
                return "余额的往来方／分部／组成维度未证明为完整集团或母公司口径"
        if axis.rsplit(":", 1)[-1] == "BusinessAcquisitionAxis":
            return "业务收购交易子范围，不是集团完整余额"
        if axis.rsplit(":", 1)[-1] == "EquityMethodInvestmentNonconsolidatedInvesteeAxis":
            return "非合并权益法投资企业范围，不是集团合并事实"
        if (
            member.rsplit(":", 1)[-1]
            == "EquityMethodInvestmentNonconsolidatedInvesteeOrGroupOfInvesteesMember"
        ):
            return "非合并权益法投资企业范围，不是集团合并事实"
        if axis.rsplit(":", 1)[-1] == "LegalEntityAxis":
            allowed = (
                {
                    Scope.CONSOLIDATED: "us-gaap:ConsolidatedEntitiesMember",
                    Scope.PARENT: "us-gaap:ParentCompanyMember",
                }.get(scope)
                if scope is not None
                else None
            )
            if member != allowed:
                return "明确法律实体子范围未证明为所选集团／母公司范围"
    return None


def stored_context_scope_reason(context: Any, scope: Scope | None) -> str | None:
    """唯一写入口复查L1源证据；旧来源无此证据时不补猜维度。"""
    if context is None:
        return None
    if not isinstance(context, dict) or not isinstance(context.get("concept"), str):
        return "来源报告范围元数据无效"
    dimensions = context.get("dimensions")
    if not isinstance(dimensions, (list, tuple)) or any(
        not isinstance(pair, (list, tuple))
        or len(pair) != 2
        or not all(isinstance(value, str) for value in pair)
        for pair in dimensions
    ):
        return "来源报告范围元数据无效"
    return context_scope_reason(context["concept"], dimensions, scope)
