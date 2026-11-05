"""十二条规则的输入角色；代码直接使用 P2 metric_dict，不引入另一套指标名。"""

from app.diligence.contracts import RuleDefinition, RuleInput
from app.facts.metric_dict import by_code
from app.facts.models import PeriodType

P = PeriodType.POINT_IN_TIME
D = PeriodType.DURATION
REVENUE = ("total_revenue", "net_sales", "total_operating_revenue")


def _input(role: str, *codes: str, periods: int = 1, kind: PeriodType = P) -> RuleInput:
    for code in codes:
        if by_code(code) is None:
            raise ValueError(f"未知 P2 指标：{code}")
    return RuleInput(role=role, metric_codes=codes, periods_required=periods, period_kind=kind)


RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition(
        code="R01",
        title="资产负债权益勾稽",
        inputs=(
            _input("assets", "total_assets"),
            _input("liabilities", "total_liabilities"),
            _input("equity", "total_equity"),
        ),
        policies_required=("equation_tolerance",),
    ),
    RuleDefinition(
        code="R02",
        title="资产组成勾稽",
        inputs=(
            _input("assets", "total_assets"),
            _input("current", "total_current_assets"),
            _input("noncurrent", "total_noncurrent_assets"),
        ),
        policies_required=("equation_tolerance",),
    ),
    RuleDefinition(
        code="R03",
        title="负债组成勾稽",
        inputs=(
            _input("liabilities", "total_liabilities"),
            _input("current", "total_current_liabilities"),
            _input("noncurrent", "total_noncurrent_liabilities"),
        ),
        policies_required=("equation_tolerance",),
    ),
    RuleDefinition(
        code="R04",
        title="收入成本毛利勾稽",
        inputs=(
            _input("revenue", *REVENUE, kind=D),
            _input("cost", "cost_of_revenue", kind=D),
            _input("gross_profit", "gross_profit", kind=D),
        ),
        policies_required=("equation_tolerance", "revenue_basis"),
    ),
    RuleDefinition(
        code="R05",
        title="现金变动及完整组成项勾稽",
        inputs=(
            _input("opening", "cash_at_beginning_of_period", kind=D),
            _input("closing", "cash_at_end_of_period", kind=D),
            _input("operating", "cfo_operating", kind=D),
            _input("investing", "cfi_investing", kind=D),
            _input("financing", "cff_financing", kind=D),
            _input("fx", "fx_effect_on_cash", kind=D),
        ),
        evidence_requirements=("cash_reconciliation_complete_components",),
        policies_required=("equation_tolerance", "cash_components"),
    ),
    RuleDefinition(
        code="R06",
        title="营收与经营现金流跨期背离",
        inputs=(
            _input("revenue", *REVENUE, periods=2, kind=D),
            _input("operating", "cfo_operating", periods=2, kind=D),
        ),
        policies_required=("revenue_basis", "period_comparison", "divergence_threshold"),
    ),
    RuleDefinition(
        code="R07",
        title="应收周转异动",
        inputs=(
            _input("receivables", "accounts_receivable_net", periods=3),
            _input("revenue", *REVENUE, periods=2, kind=D),
        ),
        policies_required=("revenue_basis", "period_comparison", "turnover_threshold"),
    ),
    RuleDefinition(
        code="R08",
        title="存货周转异动",
        inputs=(
            _input("inventory", "inventories", periods=3),
            _input("cost", "cost_of_revenue", periods=2, kind=D),
        ),
        policies_required=("period_comparison", "turnover_threshold"),
    ),
    RuleDefinition(
        code="R09",
        title="商誉相对净资产集中度",
        inputs=(
            _input("goodwill", "goodwill"),
            _input("equity", "total_equity"),
        ),
        policies_required=("goodwill_threshold", "nonpositive_equity"),
    ),
    RuleDefinition(
        code="R10",
        title="同业毛利率偏离",
        inputs=(
            _input("revenue", *REVENUE, kind=D),
            _input("gross_profit", "gross_profit", kind=D),
        ),
        evidence_requirements=("qualified_peer_snapshot",),
        policies_required=("revenue_basis", "peer_comparability", "peer_outlier_threshold"),
    ),
    RuleDefinition(
        code="R11",
        title="审计意见与持续经营披露",
        inputs=(),
        evidence_requirements=("verified_audit_opinion_text",),
        policies_required=("audit_opinion_classification",),
    ),
    RuleDefinition(
        code="R12",
        title="重大会计政策变更披露",
        inputs=(),
        evidence_requirements=("verified_accounting_policy_change_text",),
        policies_required=("policy_change_materiality",),
    ),
)


INTEREST_EXPENSE_REVIEW = RuleDefinition(
    code="R13",
    title="利息费用年度变化（描述性分析）",
    inputs=(_input("interest_expense", "interest_expense", periods=2, kind=D),),
    policies_required=("annual-interest-expense-v1",),
)


def rule_catalog(*, include_interest_expense: bool = False) -> tuple[RuleDefinition, ...]:
    return (*RULES, INTEREST_EXPENSE_REVIEW) if include_interest_expense else RULES
