"""P2 事实层：指标字典（`metric_dict`）。

## 词表怎么长出来的（项目的既定规矩）

ADR-0014 的教训：锚点词表"凭印象写"会在真实文件上**静默失效**
（`financing activities` 在 MSFT 全文档出现 0 次，而它明明在别的申报里到处都是）。
所以本字典的别名不是编的，是从 10 份真实 SEC 申报的三大表标签里**抓出来再归类**的
（`var/samples/{html,html-new}/`，1069 个不同标签，本文件覆盖其中出现频次最高的那些）。

抓取命令（可复现）：

```bash
backend/.venv/Scripts/python.exe -c "<见 docs/reviews/2026-09-22-facts-channel-a.md §2>"
```

## 匹配规则（`match_metric`）

1. 标签先过 `normalize_label`（小写 / 去尾标点 / 去括号备注 / 折叠空白）；
2. **整标签精确命中**优先（`Total assets` → `total_assets`），
   避免"assets"这种短别名把 `Total assets` 抢走；
3. 再按**别名长度降序**做前缀/包含匹配 —— 长的更具体，与 `app/ingest/header.py`
   的锚点词组思想一致（词组而不是单词，避免正文误命中）；
4. **排除短语**（`MetricDef.exclude`）：候选指标的排除短语命中标签时该候选作废，
   继续找下一长的；全部作废 → None。治"同名不同数"（负债合计 vs 负债+夹层+权益）；
5. 都不中 → 返回 None（**不猜**）。未匹配的标签进 `fact_gaps`，
   由人决定是加别名还是这个科目本就不抽。

## 中文别名的现状

A 股科目（`营业收入` / `归属于母公司股东的净利润` …）**尚未在真实样本上验证**
（TODO 5.1 的 A 股复测）。这里先按通用会计科目写入，复测后按同样流程校正。
"""

from __future__ import annotations

import re

from app.facts.models import MetricDef, PeriodType
from app.facts.source_semantics import metric_source_reason
from app.ingest.models import StatementKind
from app.ingest.pdf_labels import signed_income_label

# 期间类型缩写，让字典可读
_PIT = PeriodType.POINT_IN_TIME
_DUR = PeriodType.DURATION

_METRICS: tuple[MetricDef, ...] = (
    # ---------------- 资产负债表（point_in_time） ----------------
    MetricDef(
        "total_assets",
        "资产总计",
        "Total assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total assets", "资产总计", "资产合计", "总资产"),
        # 实测 2026-09-22：jpm 企业合并附注的 `Total assets acquired`（收购日账面数）
        # 与公允价值层级附注的 `Total assets measured at fair value ...`（公允价值
        # 计量的子集）都被 `total assets` 前缀命中，与合并总资产撞唯一索引。
        exclude=("acquired", "measured at fair value"),
    ),
    MetricDef(
        "total_current_assets",
        "流动资产合计",
        "Total current assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total current assets", "流动资产合计", "current assets total"),
    ),
    MetricDef(
        "cash_and_equivalents",
        "货币资金",
        "Cash and cash equivalents",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("cash and cash equivalents", "cash and cash equivalent", "货币资金", "现金及现金等价物"),
        # 实测 2026-09-22：`Cash and cash equivalents and short-term investments`
        # 系列（合并行）不是纯现金 —— 逗号形态（msft/ko 实测）与不带逗号
        # 形态（baba 实测）都要挡住；纯现金行 `Cash and cash equivalents`
        # 不含这些短语，不受影响。
        # 实测 2026-10-03：现金流量表结尾的 `beginning of period/year` 行装的是
        # **上期期末**余额，期间列却写着本期（强生 FY2024 续表实测）——按本期
        # 期间归属就是错值，还会和资产负债表真值撞同一身份。期初行不进事实。
        exclude=("cash, cash equivalents", "equivalents and", "beginning of"),
    ),
    MetricDef(
        "short_term_investments",
        "短期投资",
        "Short-term investments",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("short-term investments", "short term investments", "短期投资"),
        # 实测 2026-09-22：`Cash and cash equivalents and short-term investments`
        # 系列合并行不是纯短期投资（msft 的 94,565 含现金，纯行是 64,323），
        # 在 cash_and_equivalents 被排除后会落到这里 —— 同样要挡。
        # 逗号与不带逗号两种形态（ko / msft vs baba 实测）。
        exclude=("cash and cash equivalents and", "cash, cash equivalents"),
    ),
    MetricDef(
        "marketable_securities",
        "可交易证券（历史未分层）",
        "Marketable securities (legacy unspecified maturity)",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (),
    ),
    MetricDef(
        "marketable_securities_total",
        "可交易证券合计",
        "Total marketable securities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total marketable securities", "可交易证券合计"),
    ),
    MetricDef(
        "marketable_securities_current",
        "流动可交易证券",
        "Current marketable securities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "current marketable securities",
            "short-term marketable securities",
            "marketable securities, current",
            "流动可交易证券",
        ),
    ),
    MetricDef(
        "marketable_securities_noncurrent",
        "非流动可交易证券",
        "Noncurrent marketable securities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "noncurrent marketable securities",
            "non-current marketable securities",
            "long-term marketable securities",
            "marketable securities, noncurrent",
            "非流动可交易证券",
        ),
    ),
    MetricDef(
        "accounts_receivable_net",
        "应收账款净额",
        "Accounts receivable, net",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("accounts receivable, net", "accounts receivable net", "应收账款净额", "应收账款"),
    ),
    MetricDef(
        "inventories",
        "存货",
        "Inventories",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("inventories", "inventory", "存货"),
    ),
    MetricDef(
        "prepaid_and_other_current_assets",
        "预付款项及其他流动资产",
        "Prepayments and other current assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "prepayments and other current assets",
            "prepaid expenses and other current assets",
            "预付款项及其他流动资产",
        ),
    ),
    MetricDef(
        "other_current_assets",
        "其他流动资产",
        "Other current assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("other current assets", "其他流动资产"),
    ),
    MetricDef(
        "total_loans",
        "持有投资贷款（未扣信用损失准备）",
        "Loans held for investment, before allowance for credit losses",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total loans", "loans", "贷款及垫款", "贷款和垫款"),
        # B5 的共享原始语义门区分 before allowance 的完整贷款、准备及比率行；
        # 不能用 allowance 短语一刀切，否则会误伤明确的未扣准备余额。
    ),
    MetricDef(
        "goodwill",
        "商誉",
        "Goodwill",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("goodwill", "商誉"),
        exclude=("and other intangible", "msrs", "商誉及"),
    ),
    MetricDef(
        "other_assets",
        "其他资产",
        "Other assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("other assets", "其他资产"),
    ),
    MetricDef(
        "total_liabilities",
        "负债合计",
        "Total liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total liabilities", "负债合计"),
        # 实测 2026-09-22：baba 的 `Total liabilities, mezzanine equity and equity`
        # （负债+夹层权益+权益三者合计，值等于资产总计）被 `total liabilities` 前缀
        # 命中，与真值 652,230 撞唯一索引。JD 同句式同病。
        # jpm 表653 收购附注的 `Total liabilities assumed`（收购日账面）同类。
        exclude=("mezzanine equity", "measured at fair value", "assumed"),
    ),
    MetricDef(
        "total_current_liabilities",
        "流动负债合计",
        "Total current liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total current liabilities", "流动负债合计"),
    ),
    MetricDef(
        "accounts_payable",
        "应付账款",
        "Accounts payable",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("accounts payable", "应付账款"),
    ),
    MetricDef(
        "deferred_revenue",
        "递延收入（历史未分层）",
        "Deferred revenue (legacy unspecified maturity)",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (),
    ),
    MetricDef(
        "deferred_revenue_total",
        "递延收入合计",
        "Total deferred revenue",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total deferred revenue", "递延收益合计"),
    ),
    MetricDef(
        "deferred_revenue_current",
        "流动递延收入",
        "Current deferred revenue",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("current deferred revenue", "deferred revenue, current"),
    ),
    MetricDef(
        "deferred_revenue_noncurrent",
        "非流动递延收入",
        "Noncurrent deferred revenue",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("noncurrent deferred revenue", "deferred revenue, noncurrent"),
    ),
    MetricDef(
        "deposits",
        "吸收存款",
        "Deposits",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("deposits", "吸收存款", "客户存款"),
    ),
    MetricDef(
        "short_term_borrowings",
        "短期借款",
        "Short-term borrowings",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("short-term borrowings", "short term borrowings", "短期借款"),
    ),
    MetricDef(
        "long_term_debt_total",
        "长期债务总额（含流动部分）",
        "Total long-term debt",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total long-term debt", "total long term debt", "long-term debt, total"),
        exclude=("lease", "principal", "face value", "fair value"),
    ),
    MetricDef(
        "long_term_debt_current",
        "长期债务流动部分",
        "Current portion of long-term debt",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("current portion of long-term debt", "current maturities of long-term debt"),
        exclude=("lease", "principal", "face value", "fair value"),
    ),
    MetricDef(
        "long_term_debt",
        "长期借款/应付债券",
        "Long-term debt",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("long-term debt", "long term debt", "长期借款", "应付债券"),
        exclude=("current portion", "current maturities", "due within one year", "一年内到期"),
    ),
    MetricDef(
        "other_long_term_liabilities",
        "其他非流动负债",
        "Other long-term liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("other long-term liabilities", "其他非流动负债"),
    ),
    MetricDef(
        "total_equity",
        "所有者权益合计",
        "Total shareholders' equity",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "total shareholders' equity",
            "total stockholders's equity",
            # 撇号单位变体（jpm 表648 实测）：没有这一条时，`Total stockholders'
            # equity` 裸标签匹配落空，被小节前缀兜底抢成别的指标
            # （"Short-term borrowings" 节下的该行曾以 short_term_borrowings
            # 落库，值还是母公司权益合计 362,438）。与 P2-1 给
            # total_liabilities_and_equity 补撇号变体是同一次坑。
            "total stockholders' equity",
            "total stockholders equity",
            "total stockholders' deficit",
            "total equity",
            "所有者权益合计",
            "所有者权益合计（含少数股东权益）",
            "所有者权益（或股东权益） 合计",
            "股东权益合计",
            "所有者权益（或股东权益）合计",
        ),
    ),
    MetricDef(
        "retained_earnings",
        "留存收益/未分配利润",
        "Retained earnings",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("retained earnings", "未分配利润", "留存收益"),
    ),
    MetricDef(
        "additional_paid_in_capital",
        "资本公积/实收资本",
        "Additional paid-in capital",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("additional paid-in capital", "paid-in capital", "资本公积"),
    ),
    MetricDef(
        "accumulated_other_comprehensive",
        "其他综合收益",
        "Accumulated other comprehensive loss",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "accumulated other comprehensive loss",
            "accumulated other comprehensive income",
            "accumulated other comprehensive",
            "其他综合收益",
        ),
    ),
    MetricDef(
        "minority_interest",
        "少数股东权益",
        "Noncontrolling interests",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("noncontrolling interests", "minority interest", "少数股东权益"),
        exclude=("redeemable noncontrolling interests", "redeemable noncontrolling interest"),
    ),
    MetricDef(
        "total_liabilities_and_equity",
        "负债和所有者权益总计",
        "Total liabilities and shareholders' equity",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (
            "total liabilities and shareholders' equity",
            # 撇号变体：`normalize_label` 不去撇号，msft / amzn / jpm 的
            # "Total liabilities and stockholders' equity" 归一化后带撇号，
            # 没有这一条就会被 total_liabilities 前缀抢中（2026-09-22 实测）。
            "total liabilities and stockholders' equity",
            "total liabilities and stockholders equity",
            "total liabilities and equity",
            "负债和所有者权益总计",
            "负债和股东权益总计",
            "负债及股东权益总计",
        ),
    ),
    # ---------------- 利润表（duration） ----------------
    MetricDef(
        "total_revenue",
        "营业收入",
        "Total net revenue",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        # 刻意**不放裸 "revenue" / "sales"**：BABA 的 VIE 明细表里有
        # "Revenue from third parties" / "Revenue from group companies" 两个分部行，
        # 裸词会把它们误判成营业总收入（实测踩到）。与 `app/ingest/quality.py` 的
        # 锚点词组规则同源：词组而不是单词，避免在非目标行上误命中。
        (
            "total net revenue",
            "total revenues",
            "total revenue",
            "net revenues",
            "营业收入",
            "营业收入合计",
        ),
    ),
    MetricDef(
        "total_operating_revenue",
        "营业总收入",
        "Total operating revenue",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("营业总收入", "total operating revenue"),
    ),
    MetricDef(
        "net_sales",
        "销售收入",
        "Net sales",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("net sales", "销售收入"),
    ),
    MetricDef(
        "cost_of_revenue",
        "营业成本",
        "Cost of revenues",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("cost of revenues", "cost of revenue", "cost of sales", "营业成本", "减：营业成本"),
    ),
    MetricDef(
        "gross_profit",
        "毛利",
        "Gross profit",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("gross profit", "毛利"),
    ),
    MetricDef(
        "research_and_development",
        "研发费用",
        "Research and development",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("research and development", "研发费用"),
    ),
    MetricDef(
        "marketing",
        "销售费用",
        "Marketing",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("marketing", "selling expenses", "销售费用"),
    ),
    MetricDef(
        "general_and_administrative",
        "管理费用",
        "General and administrative",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("general and administrative", "管理费用"),
    ),
    MetricDef(
        "fulfillment",
        "履约成本",
        "Fulfillment",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("fulfillment", "履约成本"),
    ),
    MetricDef(
        "total_operating_expenses",
        "营业费用合计",
        "Total operating expenses",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("total operating expenses", "operating expenses", "营业费用合计"),
    ),
    MetricDef(
        "operating_income",
        "营业利润",
        "Operating income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "operating income",
            "income from operations",
            "operating profit",
            "loss from operations",
            "营业利润",
        ),
    ),
    MetricDef(
        "interest_income",
        "利息收入",
        "Interest income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("interest income", "利息收入"),
    ),
    MetricDef(
        "interest_expense",
        "利息费用",
        "Interest expense",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("interest expense", "利息支出", "利息费用"),
    ),
    MetricDef(
        "net_interest_income",
        "净利息收入",
        "Net interest income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("net interest income", "净利息收入"),
    ),
    MetricDef(
        "noninterest_revenue",
        "非利息收入",
        "Noninterest revenue",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("noninterest revenue", "非利息收入"),
    ),
    MetricDef(
        "total_noninterest_expense",
        "非利息支出合计",
        "Total noninterest expense",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("total noninterest expense", "非利息支出合计"),
    ),
    MetricDef(
        "provision_for_credit_losses",
        "信用减值损失",
        "Provision for credit losses",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("provision for credit losses", "credit loss provision", "信用减值损失"),
    ),
    MetricDef(
        "income_before_tax",
        "利润总额",
        "Income before income tax expense",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "income before income tax expense",
            "income (loss) before income tax expense",
            "income before income tax",
            "income before tax",
            "loss before income taxes",
            "利润总额",
        ),
    ),
    MetricDef(
        "income_tax_expense",
        "所得税费用",
        "Income tax expense",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "income tax expense",
            "income tax expenses",
            "provision for income taxes",
            # 强生 FY2024 实测措辞（行标签 "Provision for taxes on income (Note 8)"）。
            "provision for taxes on income",
            "所得税费用",
        ),
        # 实测 2026-09-22：`Income before provision for income taxes`（税前利润）
        # 以 "provision for income taxes" 别名抢中所得税费用，两值相差 6 倍。
        exclude=("before",),
    ),
    MetricDef(
        "net_income",
        "净利润",
        "Net income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("net income", "net income for the period", "net profit", "net loss", "净利润"),
        # 实测 2026-09-22：
        # ① `Net income attributable to ordinary shareholders`（归属普通股股东）
        #    以 "net income" 前缀抢中净利润。attributable 族的行由
        #    net_income_attributable_parent 的长别名优先接（更长先试）；
        # ② `Net income per share Basic` / `Diluted`（每股收益，竖着拆行，
        #    TODO 5.7 形态 (b)）也以 "net income" 前缀抢中 —— 值是每股金额，
        #    与净利润相差两个数量级。
        # ③ 2026-09-23 F-04（A 股）：`扣除非经常性损益后的净利润` / `扣非净利润`
        #    含"净利润"子串，中文没有词边界，被整条收编成净利润。扣非值与净利润
        #    不同（经常性损益口径），first-writer-wins 会让扣非值留下、真值被当
        #    冲突拒收 —— 与"同名不同数"同族但更隐蔽。A 股期间列修复后即激活。
        # ④ 2026-09-28 真实茅台年报：`持续经营净利润` 是总净利润的子项，不能替代
        #    `净利润`。样本当年两个数字恰好相同，必须按科目层级排除而非靠数值去重。
        #    同理排除终止经营和英文同类措辞。
        exclude=(
            "attributable",
            "group share",
            "per share",
            "continuing operations",
            "discontinued operations",
            "扣除非经常性损益",
            "扣非",
            "持续经营",
            "终止经营",
        ),
    ),
    MetricDef(
        "net_income_attributable_parent",
        "归母净利润",
        "Net income attributable to parent",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "net income attributable to parent",
            "net income attributable to shareholders",
            "归属于母公司股东的净利润",
            "归属于母公司所有者的净利润",
            "归母净利润",
        ),
    ),
    MetricDef(
        "basic_eps",
        "基本每股收益",
        "Basic earnings per share",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "basic earnings per share",
            "basic eps",
            # 强生 FY2024 实测措辞（行标签 "Total net earnings per share - basic"，
            # 持续/终止经营段另有两行不带 per share 的同缀行，不命中）。
            "net earnings per share - basic",
            "基本每股收益",
        ),
    ),
    MetricDef(
        "diluted_eps",
        "稀释每股收益",
        "Diluted earnings per share",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        (
            "diluted earnings per share",
            "diluted eps",
            # 强生 FY2024 实测措辞（同 basic：Total net earnings per share - diluted）。
            "net earnings per share - diluted",
            "稀释每股收益",
        ),
    ),
    # ---------------- 现金流量表（duration） ----------------
    MetricDef(
        "cfo_operating",
        "经营活动现金流量净额",
        "Net cash provided by operating activities",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "net cash provided by operating activities",
            "net cash flows provided by operating activities",
            "net cash provided by (used in) operating activities",
            "net cash from operating activities",
            "net cash - operating activities",
            # 耐克 FY2024 实测措辞："Cash provided (used) by operations"。
            "cash provided (used) by operations",
            "经营活动产生的现金流量净额",
            "经营活动现金流量净额",
        ),
    ),
    MetricDef(
        "cfi_investing",
        "投资活动现金流量净额",
        "Net cash used in investing activities",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "net cash used in investing activities",
            "net cash provided by (used in) investing activities",
            "net cash from investing activities",
            # 耐克 FY2024 实测措辞："Cash provided (used) by investing activities"。
            "cash provided (used) by investing activities",
            "投资活动现金流量净额",
            "投资活动产生的现金流量净额",
            "投资活动使用的现金流量净额",
        ),
    ),
    MetricDef(
        "cff_financing",
        "筹资活动现金流量净额",
        "Net cash used in financing activities",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "net cash used in financing activities",
            "net cash provided by (used in) financing activities",
            "net cash from financing activities",
            # 强生 FY2024 实测措辞："Net cash used by financing activities"（by 不是 in）。
            # 耐克 FY2024 实测措辞："Cash provided (used) by financing activities"。
            "net cash used by financing activities",
            "cash provided (used) by financing activities",
            "筹资活动现金流量净额",
            "筹资活动产生的现金流量净额",
            "筹资活动使用的现金流量净额",
            "筹资活动(使用)/产生的现金流量净额",
        ),
    ),
    MetricDef(
        "depreciation_amortization",
        "折旧与摊销",
        "Depreciation and amortization",
        StatementKind.CASH_FLOW,
        _DUR,
        ("depreciation and amortization", "折旧与摊销", "折旧及摊销"),
    ),
    MetricDef(
        "net_change_in_cash",
        "现金及现金等价物净增加额",
        "Net increase (decrease) in cash",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "net increase (decrease) in cash",
            "net increase in cash",
            "net decrease in cash",
            "现金及现金等价物净增加额",
        ),
    ),
    MetricDef(
        "cash_at_end_of_period",
        "期末现金及现金等价物余额",
        "Cash at end of period",
        StatementKind.CASH_FLOW,
        _PIT,
        (
            "cash at end of period",
            "cash and cash equivalents at end of period",
            "期末现金及现金等价物余额",
            "年末现金及现金等价物余额",
        ),
    ),
    # ---------------- 可计算比例（不直接抽取，由 committer 生成） ----------------
    MetricDef(
        "property_plant_equipment",
        "固定资产净额",
        "Property, plant and equipment, net",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("property, plant and equipment, net", "property and equipment, net", "固定资产"),
    ),
    MetricDef(
        "intangible_assets",
        "无形资产",
        "Intangible assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("intangible assets", "无形资产"),
        exclude=("goodwill", "and other", "商誉"),
    ),
    MetricDef(
        "total_noncurrent_assets",
        "非流动资产合计",
        "Total noncurrent assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total noncurrent assets", "total non-current assets", "非流动资产合计"),
    ),
    MetricDef(
        "total_noncurrent_liabilities",
        "非流动负债合计",
        "Total noncurrent liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("total noncurrent liabilities", "total non-current liabilities", "非流动负债合计"),
    ),
    MetricDef(
        "contract_assets",
        "合同资产",
        "Contract assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("contract assets", "合同资产"),
    ),
    MetricDef(
        "contract_liabilities",
        "合同负债",
        "Contract liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("contract liabilities", "合同负债"),
    ),
    MetricDef(
        "other_receivables",
        "其他应收款",
        "Other receivables",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("other receivables", "其他应收款"),
    ),
    MetricDef(
        "other_payables",
        "其他应付款",
        "Other payables",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("other payables", "其他应付款"),
    ),
    MetricDef(
        "deferred_tax_assets",
        "递延所得税资产",
        "Deferred tax assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("deferred tax assets", "递延所得税资产"),
    ),
    MetricDef(
        "deferred_tax_liabilities",
        "递延所得税负债",
        "Deferred tax liabilities",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("deferred tax liabilities", "递延所得税负债"),
    ),
    MetricDef(
        "investment_income",
        "投资收益",
        "Investment income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("investment income", "投资收益"),
    ),
    MetricDef(
        "other_income",
        "其他收益",
        "Other income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("other income", "其他收益"),
        exclude=("expense",),
    ),
    MetricDef(
        "fee_commission_income",
        "手续费及佣金收入",
        "Fee and commission income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("fee and commission income", "手续费及佣金收入"),
    ),
    MetricDef(
        "fee_commission_expense",
        "手续费及佣金支出",
        "Fee and commission expense",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("fee and commission expense", "手续费及佣金支出"),
    ),
    MetricDef(
        "net_fee_commission_income",
        "手续费及佣金净收入",
        "Net fee and commission income",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("net fee and commission income", "手续费及佣金净收入", "净手续费及佣金收入"),
    ),
    MetricDef(
        "cash_at_beginning_of_period",
        "期初现金及现金等价物余额",
        "Cash at beginning of period",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "cash and cash equivalents at beginning of period",
            "cash at beginning of period",
            "期初现金及现金等价物余额",
        ),
    ),
    MetricDef(
        "fx_effect_on_cash",
        "汇率变动对现金影响",
        "Effect of exchange rates on cash",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "effect of exchange rate changes on cash",
            "effect of exchange rates on cash",
            "汇率变动对现金及现金等价物的影响",
        ),
    ),
    MetricDef(
        "capital_expenditure",
        "购建长期资产支付现金",
        "Capital expenditure",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "capital expenditure",
            "purchases of property and equipment",
            "payments to acquire property, plant, and equipment",
            "购建固定资产、无形资产和其他长期资产支付的现金",
        ),
    ),
    MetricDef(
        "cash_dividends_paid",
        "支付股利现金",
        "Cash dividends paid",
        StatementKind.CASH_FLOW,
        _DUR,
        ("dividends paid", "payments of dividends", "分配股利、利润或偿付利息支付的现金"),
    ),
    MetricDef(
        "share_repurchases",
        "回购股票支付现金",
        "Share repurchases",
        StatementKind.CASH_FLOW,
        _DUR,
        (
            "repurchases of common stock",
            "share repurchases",
            "payments for repurchase of common stock",
            "回购股票支付的现金",
        ),
    ),
    MetricDef(
        "debt_to_assets",
        "资产负债率",
        "Debt to assets",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("debt to assets", "资产负债率"),
        is_computed=True,
        calc_formula="total_liabilities / total_assets",
    ),
    MetricDef(
        "gross_margin",
        "毛利率",
        "Gross margin",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("gross margin", "毛利率"),
        is_computed=True,
        calc_formula="gross_profit / total_revenue",
    ),
    MetricDef(
        "operating_margin",
        "营业利润率",
        "Operating margin",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("operating margin", "营业利润率"),
        is_computed=True,
        calc_formula="operating_income / total_revenue",
    ),
    MetricDef(
        "net_margin",
        "净利率",
        "Net margin",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("net margin", "净利率"),
        is_computed=True,
        calc_formula="net_income / total_revenue",
    ),
    MetricDef(
        "opening_total_assets",
        "期初资产总计",
        "Assets at beginning of period",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (),
    ),
    MetricDef(
        "opening_total_equity",
        "期初所有者权益合计",
        "Equity at beginning of period",
        StatementKind.BALANCE_SHEET,
        _PIT,
        (),
    ),
    MetricDef(
        "roe",
        "净资产收益率",
        "Return on equity",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("return on equity", "roe", "净资产收益率"),
        is_computed=True,
        calc_formula="net_income / average_equity",
    ),
    MetricDef(
        "roa",
        "总资产收益率",
        "Return on assets",
        StatementKind.INCOME_STATEMENT,
        _DUR,
        ("return on assets", "roa", "总资产收益率"),
        is_computed=True,
        calc_formula="net_income / average_assets",
    ),
    MetricDef(
        "current_ratio",
        "流动比率",
        "Current ratio",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("current ratio", "流动比率"),
        is_computed=True,
        calc_formula="total_current_assets / total_current_liabilities",
    ),
    MetricDef(
        "debt_to_equity",
        "产权比率",
        "Debt to equity",
        StatementKind.BALANCE_SHEET,
        _PIT,
        ("debt to equity", "debt-to-equity", "产权比率"),
        is_computed=True,
        calc_formula="total_liabilities / total_equity",
    ),
)

OPENING_BALANCE_CODES = {
    "total_assets": "opening_total_assets",
    "total_equity": "opening_total_equity",
}

A_SHARE_BASE_METRICS = frozenset(
    {
        "total_assets",
        "total_current_assets",
        "cash_and_equivalents",
        "accounts_receivable_net",
        "inventories",
        "total_liabilities",
        "total_current_liabilities",
        "accounts_payable",
        "total_equity",
        "total_liabilities_and_equity",
        "total_revenue",
        "cost_of_revenue",
        "operating_income",
        "income_before_tax",
        "net_income",
        "net_income_attributable_parent",
        "cfo_operating",
        "cfi_investing",
        "cff_financing",
        "cash_at_end_of_period",
    }
)
ANNUAL_COMPARISON_CODES = {
    code: (f"annual_current_{code}", f"annual_comparative_{code}")
    for code in sorted(A_SHARE_BASE_METRICS)
}
ANNUAL_COMPARISON_BASE = {
    support_code: code for code, pair in ANNUAL_COMPARISON_CODES.items() for support_code in pair
}
_ANNUAL_COMPARISON_METRICS = tuple(
    MetricDef(
        support_code,
        f"本报告{label}{metric.name_cn}",
        f"{name} {metric.name_en}",
        metric.statement,
        metric.period_type,
        (),
    )
    for metric in _METRICS
    if metric.code in ANNUAL_COMPARISON_CODES
    for support_code, label, name in zip(
        ANNUAL_COMPARISON_CODES[metric.code],
        ("本期", "比较期"),
        ("Reported", "Comparative"),
        strict=True,
    )
)
_BY_CODE: dict[str, MetricDef] = {
    metric.code: metric for metric in (*_METRICS, *_ANNUAL_COMPARISON_METRICS)
}
# 别名 → code。**构建期就去重并让冲突显式失败**：静默取一个会让词表悄悄失效
# （ADR-0014 的教训），而"两个指标抢同一个别名"必须由人裁决。
_BY_ALIAS: dict[str, str] = {}
for _metric in _METRICS:
    for _alias in _metric.aliases:
        if _alias in _BY_ALIAS and _BY_ALIAS[_alias] != _metric.code:
            raise ValueError(
                f"别名 {_alias!r} 同时指向 {_BY_ALIAS[_alias]!r} 与 {_metric.code!r}；"
                "请让其中一个更具体（别名冲突会让匹配结果不确定）"
            )
        _BY_ALIAS[_alias] = _metric.code

# 排除短语 → 编译后的词边界模式（与别名同一套边界规则：两侧都不许紧跟
# 字母或连字符，否则 non-current / pre-tax 会让排除从中间误伤）。
_BY_CODE_EXCLUDES: dict[str, tuple[re.Pattern[str], ...]] = {
    metric.code: tuple(
        re.compile(rf"(?<![a-z\-]){re.escape(phrase)}(?![a-z\-])")
        for phrase in metric.exclude
        if phrase
    )
    for metric in _METRICS
}


def all_metrics(*, include_annual_comparison: bool = False) -> tuple[MetricDef, ...]:
    """可查询指标。入库播种另包含与报告列绑定的内部计算输入。"""
    return (*_METRICS, *_ANNUAL_COMPARISON_METRICS) if include_annual_comparison else _METRICS


def by_code(code: str) -> MetricDef | None:
    return _BY_CODE.get(code)


def _normalize_label(label: str) -> str:
    """标签归一化：小写、去尾标点、折叠空白。

    刻意**不做**去括号备注：`net income attributable to parent` 与
    `net income (attributable to parent)` 都该命中同一个指标，
    所以别名侧与标签侧都要走同一种归一化。
    """
    text = label.strip().lower()
    text = " ".join(text.split())
    text = text.strip(" .:;，。")
    # PDF cells may wrap within the Chinese synonym in this standard balance-sheet row.
    if re.fullmatch(
        r"负债[和及]所有者权益(?:（或股东权益）|\(或股东权益\))总计", text.replace(" ", "")
    ):
        return "负债和所有者权益总计"
    # This parenthetical explains the sign convention without changing ownership.
    return signed_income_label(text) or text


def normalize_label(label: str) -> str:
    """公开的归一化入口（抽取与测试共用，保证两侧口径一致）。"""
    return _normalize_label(label)


def _is_excluded(code: str, normalized: str) -> bool:
    """这个指标对该标签是否被排除短语否决（P2-1 的"同名不同数"防线）。"""
    return metric_source_reason(code, normalized) is not None or any(
        pattern.search(normalized) for pattern in _BY_CODE_EXCLUDES.get(code, ())
    )


def match_metric(label: str) -> MetricDef | None:
    """把表格行标签匹配到指标。匹配不到返回 None —— **不猜**。

    顺序：整标签精确 → 别名按长度降序的**包含**匹配。
    后者让 `net cash provided by (used in) operating activities` 这类变体也能命中，
    同时因为按长度降序，`total assets` 会先于 `assets` 被尝试。

    **排除（P2-1）**：候选指标的 `exclude` 短语命中标签时跳过该候选，
    继续找更长的其他别名；全部被否决 → None（进 `fact_gaps`，由人裁决）。
    """
    normalized = _normalize_label(label)
    if not normalized:
        return None
    code = _BY_ALIAS.get(normalized)
    if code is not None and not _is_excluded(code, normalized):
        return _BY_CODE[code]
    # 包含匹配必须**按词边界**：否则 `current assets` 会在 `non-current assets` 里命中，
    # `total assets` 也会被更长的跨词别名抢走 —— 实测 AAPL 的 "Total assets" 就是这么
    # 被判成 "Total current assets" 的。两侧都不允许紧跟字母或连字符：连字符必须算
    # 边界字符，否则 non-current / pre-tax 这类前缀会让短别名从中间命中。
    candidates: list[tuple[int, str]] = []
    for alias in _BY_ALIAS:
        if not alias:
            continue
        pattern = re.compile(rf"(?<![a-z\-]){re.escape(alias)}(?![a-z\-])")
        if pattern.search(normalized):
            candidates.append((len(alias), alias))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    for _length, alias in candidates:
        code = _BY_ALIAS[alias]
        if not _is_excluded(code, normalized):
            return _BY_CODE[code]
    return None


__all__ = ["all_metrics", "by_code", "match_metric", "normalize_label"]
