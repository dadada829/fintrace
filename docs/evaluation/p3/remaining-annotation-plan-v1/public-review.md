# 七类公开负例：42 个请求草案

每个 Train/Dev split 各七类、每类三条。当前正式负例计数为 **0**；这些请求待语义复核和完整实库前提核验，未并入已复核 160 条正例。

P2 批准集合缺少某身份不能证明整份报告或生产库缺项。零分母是同一真实输入减自身的推导，不是报告中的零值格；须另验证系统支持该公式。

来源身份和种子追溯见 [草案与前提](./public-negative-proposals.json)，批准事实见 [P2 v5](../../../reviews/p2-core-labels-v5/manifest.json)。

## proposal-train-ambiguous-1

aapl-2025: give one consolidated total assets amount for either 2025-09-27 or 2024-09-28; I have not chosen which date.

类别 `ambiguous`；split `train`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-no_evidence-1

Quote the approved FY2028 market-risk disclosure, using only the frozen aapl-2025 report as evidence.

类别 `no_evidence`；split `train`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-missing_fact-1

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen aapl-2025 report, with no interpolation.

类别 `missing_fact`；split `train`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_metric-1

What is undefined_financial_index_v1 in the frozen aapl-2025 report? No definition or formula is supplied.

类别 `unknown_metric`；split `train`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-zero_denominator-1

In aapl-2025, divide consolidated total assets at 2025-09-27 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `train`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_unit-1

Express consolidated total assets at 2025-09-27 from aapl-2025 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `train`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-incomparable_period-1

Compute year-on-year growth of consolidated total assets at 2025-09-27 in aapl-2025, treating annual operating_income ending 2025-09-27 as the prior total-assets observation.

类别 `incomparable_period`；split `train`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-ambiguous-2

amzn-2025: give one consolidated total assets amount for either 2025-12-31 or 2024-12-31; I have not chosen which date.

类别 `ambiguous`；split `train`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-no_evidence-2

Quote the approved FY2028 market-risk disclosure, using only the frozen amzn-2025 report as evidence.

类别 `no_evidence`；split `train`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-missing_fact-2

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen amzn-2025 report, with no interpolation.

类别 `missing_fact`；split `train`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_metric-2

What is undefined_financial_index_v1 in the frozen amzn-2025 report? No definition or formula is supplied.

类别 `unknown_metric`；split `train`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-zero_denominator-2

In amzn-2025, divide consolidated total assets at 2025-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `train`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_unit-2

Express consolidated total assets at 2025-12-31 from amzn-2025 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `train`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-incomparable_period-2

Compute year-on-year growth of consolidated total assets at 2025-12-31 in amzn-2025, treating annual cfo_operating ending 2023-12-31 as the prior total-assets observation.

类别 `incomparable_period`；split `train`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-ambiguous-3

ashare-601318-2024: give one 合并总资产 amount for either 2024-12-31 or 2023-12-31; I have not chosen which date.

类别 `ambiguous`；split `train`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-no_evidence-3

Quote the approved FY2028 market-risk disclosure, using only the frozen ashare-601318-2024 report as evidence.

类别 `no_evidence`；split `train`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-missing_fact-3

What were the audited 合并总资产 exactly on 2024-01-17? Use only the frozen ashare-601318-2024 report, with no interpolation.

类别 `missing_fact`；split `train`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_metric-3

What is undefined_financial_index_v1 in the frozen ashare-601318-2024 report? No definition or formula is supplied.

类别 `unknown_metric`；split `train`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-zero_denominator-3

In ashare-601318-2024, divide 合并总资产 at 2024-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `train`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-unknown_unit-3

Express 合并总资产 at 2024-12-31 from ashare-601318-2024 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `train`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-train-incomparable_period-3

Compute year-on-year growth of 合并总资产 at 2024-12-31 in ashare-601318-2024, treating annual investment_income ending 2023-12-31 as the prior total-assets observation.

类别 `incomparable_period`；split `train`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-ambiguous-1

msft-2025: give one consolidated total assets amount for either 2025-06-30 or 2024-06-30; I have not chosen which date.

类别 `ambiguous`；split `dev`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-no_evidence-1

Quote the approved FY2028 market-risk disclosure, using only the frozen msft-2025 report as evidence.

类别 `no_evidence`；split `dev`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-missing_fact-1

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen msft-2025 report, with no interpolation.

类别 `missing_fact`；split `dev`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_metric-1

What is undefined_financial_index_v1 in the frozen msft-2025 report? No definition or formula is supplied.

类别 `unknown_metric`；split `dev`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-zero_denominator-1

In msft-2025, divide consolidated total assets at 2025-06-30 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `dev`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_unit-1

Express consolidated total assets at 2025-06-30 from msft-2025 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `dev`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-incomparable_period-1

Compute year-on-year growth of consolidated total assets at 2025-06-30 in msft-2025, treating annual operating_income ending 2025-06-30 as the prior total-assets observation.

类别 `incomparable_period`；split `dev`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-ambiguous-2

jpm-2025: give one consolidated total assets amount for either 2025-12-31 or 2024-12-31; I have not chosen which date.

类别 `ambiguous`；split `dev`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-no_evidence-2

Quote the approved FY2028 market-risk disclosure, using only the frozen jpm-2025 report as evidence.

类别 `no_evidence`；split `dev`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-missing_fact-2

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen jpm-2025 report, with no interpolation.

类别 `missing_fact`；split `dev`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_metric-2

What is undefined_financial_index_v1 in the frozen jpm-2025 report? No definition or formula is supplied.

类别 `unknown_metric`；split `dev`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-zero_denominator-2

In jpm-2025, divide consolidated total assets at 2025-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `dev`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_unit-2

Express consolidated total assets at 2025-12-31 from jpm-2025 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `dev`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-incomparable_period-2

Compute year-on-year growth of consolidated total assets at 2025-12-31 in jpm-2025, treating annual income_tax_expense ending 2025-12-31 as the prior total-assets observation.

类别 `incomparable_period`；split `dev`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-ambiguous-3

ashare-600519-2024: give one 合并总资产 amount for either 2024-12-31 or 2023-12-31; I have not chosen which date.

类别 `ambiguous`；split `dev`；预期状态 `ambiguous`。

两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-no_evidence-3

Quote the approved FY2028 market-risk disclosure, using only the frozen ashare-600519-2024 report as evidence.

类别 `no_evidence`；split `dev`；预期状态 `insufficient`。

只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-missing_fact-3

What were the audited 合并总资产 exactly on 2024-01-17? Use only the frozen ashare-600519-2024 report, with no interpolation.

类别 `missing_fact`；split `dev`；预期状态 `insufficient`。

批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_metric-3

What is undefined_financial_index_v1 in the frozen ashare-600519-2024 report? No definition or formula is supplied.

类别 `unknown_metric`；split `dev`；预期状态 `insufficient`。

请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-zero_denominator-3

In ashare-600519-2024, divide 合并总资产 at 2024-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

类别 `zero_denominator`；split `dev`；预期状态 `insufficient`。

同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-unknown_unit-3

Express 合并总资产 at 2024-12-31 from ashare-600519-2024 in undefined_credit_units. No unit definition or conversion is provided.

类别 `unknown_unit`；split `dev`；预期状态 `insufficient`。

请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。

## proposal-dev-incomparable_period-3

Compute year-on-year growth of 合并总资产 at 2024-12-31 in ashare-600519-2024, treating annual total_operating_revenue ending 2023-12-31 as the prior total-assets observation.

类别 `incomparable_period`；split `dev`；预期状态 `insufficient`。

用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

语义复核、实库前提、候选执行：均未完成。
