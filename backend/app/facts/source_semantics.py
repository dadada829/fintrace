"""原文限定不能被较短指标别名抹掉；供匹配、抽取和唯一写入口共用。"""

import re
from typing import Any


def metric_source_reason(code: str, label: str, concept: str = "") -> str | None:
    concept = concept.rsplit(":", 1)[-1]
    if code == "deposits" and (
        concept == "TimeDepositsAtCarryingValue" or re.search(r"\btime deposits?\b", label, re.I)
    ):
        return "资产定期存款不能作为吸收客户存款负债"
    if code == "general_and_administrative" and (
        concept == "SellingGeneralAndAdministrativeExpense"
        or re.search(r"\b(?:selling|sales)\b|销售", label, re.I)
    ):
        return "销售及管理合并费用不能作为独立管理费用"
    return None


def stored_metric_source_reason(code: str, label: Any, context: Any) -> str | None:
    """使用L1原标签／概念复查，不能由候选自己改名绕过。"""
    if label is not None and not isinstance(label, str):
        return "来源指标标签元数据无效"
    if context is not None and (
        not isinstance(context, dict) or not isinstance(context.get("concept"), str)
    ):
        return "来源指标概念元数据无效"
    concept = context["concept"] if context is not None else ""
    return metric_source_reason(code, label or "", concept)
