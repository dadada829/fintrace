"""原文限定不能被较短指标别名抹掉；供匹配、抽取和唯一写入口共用。"""

import re
from decimal import Decimal
from typing import Any

from app.ingest.models import TableData
from app.ingest.normalize import parse_number


def _has_noncontrolling_equity(table: TableData) -> bool:
    """仅用同表、无维度的明确非零余额证明少数权益存在，不从差额反推。"""
    if table.statement_kind != "balance_sheet":
        return False
    for (row, col), concept in table.cell_concepts.items():
        if concept.rsplit(":", 1)[-1] not in {"MinorityInterest", "NoncontrollingInterests"}:
            continue
        if table.cell_dimensions.get((row, col)):
            continue
        value = parse_number(table.grid[row][col])
        if value is not None and value != 0:
            return True
    return False


def source_row_label(table: TableData, row: int) -> str:
    parts = []
    for cell in table.grid[row][table.label_column :]:
        if not cell or not cell.strip():
            continue
        if parse_number(cell) is not None or cell.strip() in {"$", "¥", "€", "£"}:
            break
        parts.append(cell.strip())
    return " ".join(parts)


def source_metric_contexts(table: TableData) -> dict[str, dict[str, str]]:
    """只记录原表可证明的行层级；勾稽用于证明组成关系，不产出新金额。"""
    from app.facts.note_banking import banking_average_table
    from app.facts.note_investments import investment_row_boundary

    banking_average = banking_average_table(table)
    labels = [source_row_label(table, r).casefold().rstrip(":：") for r in range(table.n_rows)]
    stock = any(label == "total stock-based compensation expense" for label in labels)
    headers = " ".join(labels[: table.header_rows])
    contracts = "type of contract" in headers and "balance sheet classification" in headers
    separate_noncontrolling = _has_noncontrolling_equity(table)
    owner_equity_rows = {
        row
        for (row, _), concept in table.cell_concepts.items()
        if concept.rsplit(":", 1)[-1]
        in {"StockholdersEquity", "EquityAttributableToOwnersOfParent"}
    }
    result: dict[str, dict[str, str]] = {}
    current = False
    for row, label in enumerate(labels):
        context: dict[str, str] = {}
        if banking_average:
            context["banking_period"] = "average"
        investment = investment_row_boundary(table, row)
        if investment is not None:
            context["investment_boundary"] = investment
        if separate_noncontrolling and row in owner_equity_rows:
            context["equity_boundary"] = "owners_only"
        if stock:
            context["subset"] = "stock_based_compensation"
        elif contracts:
            context["subset"] = "contract_classification"
        elif re.fullmatch(r"total (?:assets|liabilities) (?:measured )?at fair value", label):
            context["subset"] = "fair_value"
        if label == "current liabilities":
            current = True
        elif label.startswith("total current liabilities"):
            current = False
        if (label == "deferred revenue" and current) or label in {
            "deferred revenue, current",
            "current deferred revenue",
        }:
            context["maturity"] = "current"
        elif label in {"deferred revenue, noncurrent", "noncurrent deferred revenue"}:
            context["maturity"] = "noncurrent"
        elif label in {"total deferred revenue", "递延收益合计"}:
            context["maturity"] = "total"
        if context:
            result[str(row)] = context
    starts = [r for r, label in enumerate(labels) if label == "costs and other deductions"]
    for start in starts:
        end = next(
            (
                r
                for r in range(start + 1, len(labels))
                if labels[r] == "total costs and other deductions"
            ),
            None,
        )
        if end is None:
            continue
        rows = list(range(start + 1, end))
        if not any("selling, general and administrative" in labels[r] for r in rows):
            continue
        for row in rows:
            if labels[row] == "operating expenses":
                result.setdefault(str(row), {})["expense_role"] = "unproven"
        proven = False
        for col in range(table.n_cols):
            amounts = [
                parse_number(table.grid[r][col]) if col < len(table.grid[r]) else None for r in rows
            ]
            total = parse_number(table.grid[end][col]) if col < len(table.grid[end]) else None
            if total is not None and all(v is not None for v in amounts):
                if sum((v for v in amounts if v is not None), Decimal(0)) != total:
                    proven = False
                    break
                proven = True
        if proven:
            for row in rows:
                if labels[row] == "operating expenses":
                    result.setdefault(str(row), {})["expense_role"] = "component"
    return result


def qualified_metric_code(code: str | None, label: str, context: dict[str, str]) -> str | None:
    if label.casefold().strip() == "marketable securities" and context.get("investment_boundary"):
        return context["investment_boundary"]
    if label.casefold().strip() == "deferred revenue" and context.get("maturity") in {
        "current",
        "noncurrent",
    }:
        return "deferred_revenue_" + context["maturity"]
    return code


def debt_source_conflict(
    code: str, label: str, concept: str, context: dict[str, str] | None = None
) -> str | None:
    """只返回原始证据已证明的矛盾；缺证明不等于已有事实失格。"""
    from app.facts.note_debt import DEBT_METRICS, DEBT_RULES

    if code not in DEBT_METRICS:
        return None
    concept = concept.rsplit(":", 1)[-1]
    if re.search(r"(?:Debt|Borrowings).*And(?:Capital|Finance)Lease", concept) or re.search(
        r"\band\s+(?:capital|finance)\s+lease", label, re.I
    ):
        return "借款与融资租赁混合余额不能作为不含租赁的借款余额"
    if concept in DEBT_RULES and DEBT_RULES[concept][0] != code:
        return "原始借款概念与债务分类口径冲突"
    proven = (context or {}).get("debt_boundary")
    if proven is not None and proven != code:
        return "原始借款余额口径不匹配"
    return None


def interest_source_conflict(code: str, label: str, concept: str = "") -> str | None:
    """原标签或标准净额概念明确冲突时，不能借短别名变成纯利息收支。"""
    gross = code in {"interest_income", "interest_expense"}
    if not gross and code not in {"net_interest_income", "provision_for_credit_losses"}:
        return None
    concept = concept.rsplit(":", 1)[-1]
    normalized = " ".join(re.sub(r"[(),]", " ", label.casefold()).split())
    if concept == "InterestIncomeExpenseAfterProvisionForLoanLoss" or re.search(
        r"\bnet interest (?:income|loss|expense)\b.*\b(?:after|less)\b.*\bprovision\b",
        normalized,
    ):
        return "扣除信用损失计提后的净利息不能作为计提前净利息、纯利息收支或计提金额"
    net_label = re.sub(r"\s+note \d+$", "", normalized)
    if code == "provision_for_credit_losses" and (
        concept in {"InterestIncomeExpenseNet", "InterestIncomeExpenseNonoperatingNet"}
        or re.match(r"(?:total )?net interest (?:income|expense|loss)\b", net_label)
    ):
        return "完整净利息不是信用损失计提金额"
    if gross and (
        concept in {"InterestIncomeExpenseNet", "InterestIncomeExpenseNonoperatingNet"}
        or re.fullmatch(
            r"net interest (?:income(?: loss| expense)?|expense)|interest (?:income|expense) net",
            net_label,
        )
    ):
        return "利息收支净额不能作为未抵销的纯利息收入或费用"
    if code == "interest_income" and re.search(
        r"\binterest(?: income)? (?:and|&|/) other\b|"
        r"\bother(?: income| expenses?)? (?:and|&|/) interest(?: income)?\b",
        normalized,
    ):
        return "利息及其他收益混合口径不能作为纯利息收入"
    return None


def metric_source_reason(
    code: str, label: str, concept: str = "", context: dict[str, str] | None = None
) -> str | None:
    from app.facts.note_banking import BANKING_METRICS, banking_source_conflict
    from app.facts.note_debt import DEBT_METRICS, debt_label_boundary
    from app.facts.note_fees import FEE_METRICS, FEE_RULES, fee_label_metric
    from app.facts.note_investments import (
        INVESTMENT_METRICS,
        INVESTMENT_RULES,
        investment_class_label,
        investment_label_boundary,
    )

    conflict = (
        banking_source_conflict(code, label, concept, context) if code in BANKING_METRICS else None
    )
    if conflict is not None:
        return conflict
    conflict = interest_source_conflict(code, label, concept)
    if conflict is not None:
        return conflict
    concept = concept.rsplit(":", 1)[-1]
    if code in FEE_METRICS:
        fee_concept = FEE_RULES.get(concept)
        fee_label = fee_label_metric(label)
        if (fee_concept and fee_concept[0] != code) or (
            fee_label is not None and fee_label != code
        ):
            return "手续费原始收入、支出或净额口径与所选事实身份不一致"
    if code in DEBT_METRICS:
        conflict = debt_source_conflict(code, label, concept, context)
        if conflict is not None:
            return conflict
        proven = (context or {}).get("debt_boundary")
        if (
            code in {"long_term_debt_total", "long_term_debt_current"}
            and proven is None
            and debt_label_boundary(label) != code
        ):
            return "长期债务总额／流动部分缺少完整原始口径证明"
    if code == "marketable_securities":
        return "历史未分层可交易证券不接收新候选"
    if code in INVESTMENT_METRICS:
        boundary = (context or {}).get("investment_boundary") or investment_label_boundary(label)
        if concept in INVESTMENT_RULES:
            classified = investment_class_label(label, concept)
            if classified != investment_label_boundary(label):
                boundary = classified
        if boundary != code:
            return "投资组合／流动性口径未获原始行列证明"
        if concept in INVESTMENT_RULES and INVESTMENT_RULES[concept][0] != code:
            return "原始投资概念与事实口径冲突"
    if code == "accounts_receivable_net" and re.search(
        r"^(?:(?:accounts?|trade) receivables?[,\s]+)?(?:due )?from "
        r"(?:third parties|related parties|non[- ]?related parties|affiliates)\b"
        r"|^应收(?:第三方|关联方|非关联方)",
        label,
        re.I,
    ):
        return "往来方应收组成项不能作为应收账款净额合计"
    if context is not None:
        if code == "total_equity" and context.get("equity_boundary") == "owners_only":
            return "原表另列非控股权益；母公司股东权益不能作为合并所有者权益合计"
        if context.get("subset"):
            return "已证明为附注组成项／计量子集，不能作为完整报表指标"
        if code == "total_operating_expenses" and context.get("expense_role") in {
            "component",
            "unproven",
        }:
            return "费用组成项不能作为营业费用合计"
        if code == "deferred_revenue":
            return "历史未分层递延收入边界不明确，不接收新候选"
        if code in {
            "deferred_revenue_total",
            "deferred_revenue_current",
            "deferred_revenue_noncurrent",
        }:
            expected = {
                "deferred_revenue_total": "total",
                "deferred_revenue_current": "current",
                "deferred_revenue_noncurrent": "noncurrent",
            }[code]
            if context.get("maturity") != expected:
                return "递延收入总额／流动／非流动边界未获原表证明"
    if code in {"total_assets", "total_liabilities"} and re.search(
        r"\bat fair value\b", label, re.I
    ):
        return "公允价值计量子集不能作为集团资产／负债总额"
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


def stored_metric_source_reason(
    code: str, label: Any, context: Any, row_context: Any = None
) -> str | None:
    """使用L1原标签／概念复查，不能由候选自己改名绕过。"""
    if label is not None and not isinstance(label, str):
        return "来源指标标签元数据无效"
    if context is not None and (
        not isinstance(context, dict) or not isinstance(context.get("concept"), str)
    ):
        return "来源指标概念元数据无效"
    concept = context["concept"] if context is not None else ""
    if row_context is not None and (
        not isinstance(row_context, dict)
        or not all(isinstance(k, str) and isinstance(v, str) for k, v in row_context.items())
    ):
        return "来源指标层级元数据无效"
    return metric_source_reason(code, label or "", concept, row_context or {})
