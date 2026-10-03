# P2 核心原文独立标注与官方参考准备

本轮承接已冻结的核心报告成员，独立读取原文和官方归档；不调用生产抽取器生成真值，不创建人工审批。事实候审与正式阶段关闭分别记录。

## 本阶段结论

完整核心候审包已冻结：20 份原年报、781 个唯一事实，SEC 445 条、A 股 336 条。两市场各 10 份；每份至少 20 个可评分事实，4/20 为此前未见的报告。

独立回读 781 条事实的 863 个来源，数值不一致 0；官方原始行核对 445 条匹配。统一入口只执行契约检查，状态 `validated_only`、退出 2。这些数字均来自本文件命令和冻结证明，不是生产业务评测成绩。

完整 manifest SHA256：`fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b`。当前唯一数据准备缺项为真实人工事实审批，保留集尚未运行生产解析、摄取或事实评测。P2 整体未关闭。

[完整候审清单](./p2-core-labels-v1/human-review.md) · [原格核对证明](./p2-core-labels-v1/original-cell-audit.json) · [统一入口仅检查原文](./p2-core-labels-v1/check-only/report.md)。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03T05:07:03+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 独立浏览 SEC 原文主表和内联上下文 | 退出 1 |
| 2026-10-03T05:08:04+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 使用 stdlib 原文 DOM 独立定位 SEC 主表 v2 | 退出 0 |
| 2026-10-03T05:10:51+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | SEC 原格候审标签与完整官方缓存归档 v1 | 退出 0 |
| 2026-10-03T05:12:17+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 官方原始行独立核对及 A股原文主表页定位 | 退出 0 |
| 2026-10-03T05:13:00+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | A股合并资产负债表主页面精确定位 | 退出 0 |
| 2026-10-03T05:14:25+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | A股原页期间列与原生格形态独立核对 | 退出 0 |
| 2026-10-03T05:15:27+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | A股补充原页期间、合并利润与币种依据 | 退出 0 |
| 2026-10-03T05:17:12+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | A股首项金额原词与原生格几何 | 退出 0 |
| 2026-10-03T05:20:35+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 七份 A股新核心原页候审标注 v1 | 退出 0 |
| 2026-10-03T05:22:51+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | SEC 候审表来源与实际发生额期间审阅 | 退出 0 |
| 2026-10-03T05:24:35+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 三一重工补足原页事实与标注诊断核对 | 退出 0 |
| 2026-10-03T05:25:10+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 三一同页母公司续表与合并利润表边界核对 | 退出 0 |
| 2026-10-03T05:25:11+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 固定 SEC 年度主表并核对跨格括号 v2 | 退出 0 |
| 2026-10-03T05:26:39+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 新标注工具 Ruff 初验 | 退出 1 |
| 2026-10-03T05:27:47+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 独立 HTML 标注工具格式归一 | 退出 0 |
| 2026-10-03T05:27:48+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 独立 HTML 标注工具 import 整理 | 退出 1 |
| 2026-10-03T05:26:29+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 显式划定同页口径边界后 A股原页标注 v2 | 退出 0 |
| 2026-10-03T05:30:32+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | F-03 比亚迪原页附注编号误入金额列的真实复现 | 退出 0 |
| 2026-10-03T05:30:33+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | PDF 独立标注工具格式归一 | 退出 0 |
| 2026-10-03T05:32:17+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 最终标注脚本格式归一 | 退出 0 |
| 2026-10-03T05:34:00+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 捕获真实季度、PDF附注列、同页口径与跨格括号回归样本 | 退出 0 |
| 2026-10-03T05:32:18+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 以原词中心排除附注数字后 A股原页标注 v3 | 退出 0 |
| 2026-10-03T05:35:08+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 真实标注失败回归初验 | 退出 0 |
| 2026-10-03T05:35:08+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 最终 SEC 原文候审重建 v3 | 退出 0 |
| 2026-10-03T05:37:46+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 完整双市场核心事实候审包冻结 v1 | 退出 1 |
| 2026-10-03T05:38:17+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 统一仓库相对输入路径后完整候审包冻结 v2 | 退出 0 |
| 2026-10-03T05:38:25+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 候审工具与真实回归格式整理 | 退出 0 |
| 2026-10-03T05:40:17+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 严格统一入口检查核心 manifest 契约与原文参考摘要 | 退出 2 |
| 2026-10-03T05:40:20+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 关键原页直接渲染用于列口径和附注列目视复核 | 退出 0 |
| 2026-10-03T05:48:38+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 原格复核工具和完整核心包测试格式整理 | 退出 0 |
| 2026-10-03T05:48:50+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 完整核心候审包与真实标注失败回归 | 退出 0 |
| 2026-10-03T05:48:50+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 完整候审包逐个原格独立回读 | 退出 0 |
| 2026-10-03T05:49:16+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 核心候审阶段全量 Ruff 检查 | 退出 1 |
| 2026-10-03T05:49:16+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 核心候审阶段全量格式检查 | 退出 0 |
| 2026-10-03T05:49:17+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 核心候审阶段 mypy 类型检查 | 退出 0 |
| 2026-10-03T05:50:26+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 完整候审清单逐字契约新增回归 | 退出 0 |
| 2026-10-03T05:50:39+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 行长修正后全量 Ruff 检查 | 退出 1 |
| 2026-10-03T05:50:40+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 候审阶段项目既有 mypy app 与 tests 范围 | 退出 1 |
| 2026-10-03T05:51:11+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 行长最终修正全量 Ruff 检查 | 退出 0 |
| 2026-10-03T05:51:12+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 修正后的完整格式检查 | 退出 0 |
| 2026-10-03T05:51:12+00:00 | `1215c5b5f04d09e1ba4b5ad005872fac1f1ed719 + 候审工作树` | 集合类型注解修正后的项目 mypy | 退出 0 |
| 2026-10-03T05:03:31+00:00 | `dca31cb + 成员准备工作树` | 核心报告成员准备阶段提交及既有质量钩子 | 退出 0 |
| 2026-10-03T05:55:33+00:00 | `1215c5b + 候审工作树` | 封存候审证据与独立原格、官方参考、仅检查结果汇总 | 退出 0 |
| 2026-10-03T05:57:55+00:00 | `1215c5b + 候审工作树` | 提交前复核完整候审摘要、生产未变与独立索引暂存 | 退出 0 |
| 2026-10-03T05:58:31+00:00 | `1215c5b + 候审工作树 → 初次提交 8c4dcdf（补证据后会更新）` | 完整核心事实候审阶段提交及既有质量钩子 | 退出 0 |
| 2026-10-03T06:00:48+00:00 | `8c4dcdf + 证据工作树` | 候审阶段提交后封存钩子原文和最终字节边界 | 退出 0 |

## 方法与边界

SEC 标签须同时保留原表标签、原格文本、内联 XBRL 的概念/上下文/期间/单位/倍率；官方 companyfacts 字节作为独立参考缓存，不用返回成绩筛选 gold。A 股标签继续从原 PDF 页面及原格几何独立建立，金额倍率与每股单位分别核对。

人工批准必须绑定完整事实 manifest；已授权的执行、修复和提交不等于事实真值确认。

## 独立浏览 SEC 原文主表和内联上下文

- 开始时间（UTC）：`2026-10-03T05:07:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/sec-core-original-probe.py`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\sec-core-original-probe.py", line 4, in <module>
    from lxml import html
ModuleNotFoundError: No module named 'lxml'

```

## 使用 stdlib 原文 DOM 独立定位 SEC 主表 v2

- 开始时间（UTC）：`2026-10-03T05:08:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/sec-core-original-probe.py`
- 退出码：`0`

```text

原报告 aapl-2025
原表 24 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'MarketableSecuritiesCurrent': 2, 'AccountsReceivableNetCurrent': 2, 'NontradeReceivablesCurrent': 2, 'InventoryNet': 2, 'OtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'MarketableSecuritiesNoncurrent': 2, 'PropertyPlantAndEquipmentNet': 2, 'OtherAssetsNoncurrent': 2, 'AssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableCurrent': 2, 'OtherLiabilitiesCurrent': 2, 'ContractWithCustomerLiabilityCurrent': 2, 'CommercialPaper': 2, 'LongTermDebtCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtNoncurrent': 2, 'OtherLiabilitiesNoncurrent': 2, 'LiabilitiesNoncurrent': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesIssued': 2, 'CommonStockSharesOutstanding': 2, 'CommonStocksIncludingAdditionalPaidInCapital': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 September 27, 2025 September 28, 2024 ASSETS: Current assets: Cash and cash equivalents $ 35,934   $ 29,943   Marketable securities 18,763   35,228   Accounts receivable, net 39,777   33,410   Vendor non-trade receivables 33,180   32,833   Inventories 5,718   7,286   Other current assets 14,585   14,287   Total current assets 147,957   152,987   Non-current assets: Marketable securities 77,723   91,479   Property, plant and equipment, net 49,834   45,680   Other non-current assets 83,727   74,834   Total non-current assets 211,284   211,993   T
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-20', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-159'} 原格 35,934

原报告 msft-2025
原表 25 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'ShortTermInvestments': 2, 'CashCashEquivalentsAndShortTermInvestments': 2, 'AllowanceForDoubtfulAccountsReceivableCurrent': 2, 'AccountsReceivableNetCurrent': 2, 'InventoryNet': 2, 'OtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'AccumulatedDepreciationDepletionAndAmortizationPropertyPlantAndEquipment': 2, 'PropertyPlantAndEquipmentNet': 2, 'OperatingLeaseRightOfUseAsset': 2, 'LongTermInvestments': 2, 'Goodwill': 2, 'FiniteLivedIntangibleAssetsNet': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableCurrent': 2, 'CommercialPaper': 2, 'LongTermDebtCurrent': 2, 'EmployeeRelatedLiabilitiesCurrent': 2, 'AccruedIncomeTaxesCurrent': 2, 'ContractWithCustomerLiabilityCurrent': 2, 'OtherLiabilitiesCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtNoncurrent': 2, 'AccruedIncomeTaxesNoncurrent': 2, 'ContractWithCustomerLiabilityNoncurrent': 2, 'DeferredIncomeTaxLiabilitiesNet': 2, 'OperatingLeaseLiabilityNoncurrent': 2, 'OtherLiabilitiesNoncurrent': 2, 'Liabilities': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesOutstanding': 2, 'CommonStocksIncludingAdditionalPaidInCapital': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 
     
      
      
      
      
      
      
      
      
      
     
     
      (In millions) 
        
        
        
        
        
        
     
     
        
        
     
     
        
        
        
        
     
     
      June 30, 
        
      2025 
        
        
      2024 
        
     
     
        
        
        
     
     
      Assets 
        
        
        
        
        
        
        
        
     
     
      Current assets: 
        
        
        
        
        
        
 
首个原始内联格 {'id': 'F_155cc498-d0e5-4fb1-99d9-a4df6220508f', 'contextref': 'C_f6acec30-41ed-4918-bef7-c8a710bf3a7a', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'unitref': 'U_USD', 'scale': '6', 'decimals': '-6', 'format': 'ixt:num-dot-decimal'} 原格 30,242

原报告 jpm-2025
原表 332 概念 {'CashAndDueFromBanks': 2, 'InterestBearingDepositsInBanks': 2, 'FederalFundsSoldAndSecuritiesBorrowedOrPurchasedUnderAgreementsToResellFairValueDisclosure': 2, 'FederalFundsSoldAndSecuritiesPurchasedUnderAgreementsToResell': 2, 'SecuritiesBorrowedFairValueDisclosure': 2, 'SecuritiesBorrowed': 2, 'TradingAssets': 4, 'DebtSecuritiesAvailableForSaleAmortizedCostExcludingAccruedInterestAfterAllowanceForCreditLoss': 2, 'DebtSecuritiesAvailableForSaleExcludingAccruedInterest': 4, 'DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLoss': 2, 'DebtSecuritiesNetCarryingAmount': 2, 'LoansReceivableFairValueDisclosure': 2, 'FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLossesNetOfDeferredIncome': 2, 'FinancingReceivableAllowanceForCreditLossExcludingAccruedInterest': 2, 'FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss': 2, 'AccruedInterestAndAccountsReceivable': 2, 'PropertyPlantAndEquipmentAndOperatingLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization': 2, 'GoodwillServicingAssetsAtFairValueAndOtherIntangibleAssets': 2, 'OtherAssetsFairValueDisclosure': 2, 'OtherAssets': 4, 'Assets': 2, 'DepositsFairValueDisclosure': 2, 'Deposits': 2, 'FederalFundsPurchasedAndSecuritiesLoanedOrSoldUnderAgreementsToRepurchaseFairValueDisclosure': 2, 'FederalFundsPurchasedAndSecuritiesSoldUnderAgreementsToRepurchase': 2, 'ShorttermDebtFairValue': 2, 'ShortTermBorrowings': 2, 'TradingLiabilities': 2, 'AccountsPayableAndAccruedLiabilitiesFairValueDisclosure': 2, 'AccountsPayableAndAccruedLiabilitiesCurrentAndNoncurrent': 2, 'BeneficialInterestFairValueDisclosure': 2, 'BeneficialInterest': 2, 'LongTermDebtFairValue': 2, 'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'PreferredStockParOrStatedValuePerShare': 2, 'PreferredStockSharesAuthorized': 2, 'PreferredStockSharesIssued': 2, 'PreferredStockIncludingAdditionalPaidInCapitalNetOfDiscount': 2, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesIssued': 2, 'CommonStockValue': 2, 'AdditionalPaidInCapitalCommonStock': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'TreasuryStockCommonShares': 2, 'TreasuryStockCommonValue': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 December 31, (in millions, except share data) 2025 2024 Assets Cash and due from banks $ 21,742   $ 23,372   Deposits with banks 321,596   445,945   Federal funds sold and securities purchased under resale agreements (included  $ 327,018  and $ 286,771  at fair value) 336,426   295,001   Securities borrowed (included  $ 98,111  and $ 83,962  at fair value) 286,191   219,546   Trading assets (included assets pledged of  $ 165,927  and $ 136,070 ) 802,873   637,784   Available-for-sale securities (amortized cost of  $ 507,226  and $ 411,045 ; inc
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-30', 'decimals': '-6', 'name': 'us-gaap:CashAndDueFromBanks', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-269'} 原格 21,742
原表 648 概念 {'CashAndDueFromBanks': 2, 'DepositsWithBankingSubsidiaries': 2, 'TradingAssets': 2, 'AdvancesToSubsidiaries': 4, 'InvestmentsInSubsidiaries': 4, 'OtherAssets': 2, 'Assets': 2, 'BorrowingsFromSubsidiaries': 2, 'ShortTermBorrowings': 2, 'OtherLiabilities': 2, 'LongTermDebt': 2, 'Liabilities': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 Balance sheets December 31, (in millions) 2025 2024 Assets Cash and due from banks $ 39   $ 38   Deposits with banking subsidiaries (b) 9,751   9,762   Trading assets - intercompany 14,885   43,214   Advances to, and receivables from, subsidiaries: Bank and bank holding company 136   142   Non-bank 24   79   Investments (at equity) in subsidiaries and affiliates: Bank and bank holding company 669,449   603,044   Non-bank 1,223   1,238   Other assets 14,537   12,097   Total assets $ 710,044   $ 669,614   Liabilities and stockholders’ equity Borr
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-1787', 'decimals': '-6', 'name': 'us-gaap:CashAndDueFromBanks', 'scale': '6', 'id': 'f-8253'} 原格 39

原报告 tsla-2024
原表 22 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'ShortTermInvestments': 2, 'AccountsReceivableNetCurrent': 2, 'InventoryNet': 2, 'PrepaidExpenseAndOtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'DeferredCostsLeasingNetNoncurrent': 2, 'LeasedAssetsNet': 2, 'PropertyPlantAndEquipmentNet': 2, 'OperatingLeaseRightOfUseAsset': 2, 'DigitalAssetsNetNonCurrent': 2, 'IntangibleAssetsNetExcludingGoodwill': 2, 'Goodwill': 2, 'DeferredIncomeTaxAssetsNet': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableCurrent': 2, 'AccruedAndOtherCurrentLiabilities': 2, 'ContractWithCustomerLiabilityCurrent': 2, 'LongTermDebtAndFinanceLeasesCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtAndFinanceLeasesNoncurrent': 2, 'ContractWithCustomerLiabilityNoncurrent': 2, 'OtherLiabilitiesNoncurrent': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'RedeemableNoncontrollingInterestEquityCarryingAmount': 2, 'PreferredStockParOrStatedValuePerShare': 2, 'PreferredStockSharesAuthorized': 2, 'PreferredStockSharesIssued': 2, 'PreferredStockSharesOutstanding': 2, 'PreferredStockValue': 2, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesOutstanding': 2, 'CommonStockSharesIssued': 2, 'CommonStockValue': 2, 'AdditionalPaidInCapitalCommonStock': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'StockholdersEquity': 2, 'MinorityInterest': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 December 31, 2024 December 31, 2023 Assets Current assets Cash and cash equivalents $ 16,139   $ 16,398   Short-term investments 20,424   12,696   Accounts receivable, net 4,418   3,508   Inventory 12,017   13,626   Prepaid expenses and other current assets 5,362   3,388   Total current assets 58,360   49,616   Operating lease vehicles, net 5,581   5,989   Solar energy systems, net 4,924   5,229   Property, plant and equipment, net 35,836   29,725   Operating lease right-of-use assets 5,160   4,180   Digital assets, net 1,076   184   Intangible
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-4', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-54'} 原格 16,139

原报告 amzn-2025
原表 37 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'MarketableSecuritiesCurrent': 2, 'InventoryNet': 2, 'AccountsReceivableNetCurrent': 2, 'AssetsCurrent': 2, 'PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization': 2, 'OperatingLeaseRightOfUseAsset': 2, 'Goodwill': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableCurrent': 2, 'AccruedLiabilitiesCurrent': 2, 'ContractWithCustomerLiabilityCurrent': 2, 'LiabilitiesCurrent': 2, 'LeaseLiabilityNoncurrent': 2, 'LongTermDebtNoncurrent': 2, 'OtherLiabilitiesNoncurrent': 2, 'CommitmentsAndContingencies': 2, 'PreferredStockParOrStatedValuePerShare': 2, 'PreferredStockSharesAuthorized': 2, 'PreferredStockSharesIssued': 2, 'PreferredStockSharesOutstanding': 2, 'PreferredStockValue': 2, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesIssued': 2, 'CommonStockSharesOutstanding': 2, 'CommonStockValue': 2, 'TreasuryStockCommonValue': 2, 'AdditionalPaidInCapital': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 December 31,   2024 2025 ASSETS Current assets: Cash and cash equivalents $ 78,779   $ 86,810   Marketable securities 22,423   36,219   Inventories 34,214   38,325   Accounts receivable, net and other 55,451   67,729   Total current assets 190,867   229,083   Property and equipment, net 252,665   357,025   Operating leases 76,141   86,054   Goodwill 23,074   23,273   Other assets 82,147   122,607   Total assets $ 624,894   $ 818,042   LIABILITIES AND STOCKHOLDERS’ EQUITY Current liabilities: Accounts payable $ 94,363   $ 121,909   Accrued expen
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-7', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-249'} 原格 78,779

原报告 gs-2025
原表 235 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'FederalFundsSoldAndSecuritiesBorrowedOrPurchasedUnderAgreementsToResellFairValueDisclosure': 2, 'FederalFundsSoldAndSecuritiesPurchasedUnderAgreementsToResell': 2, 'SecuritiesBorrowedFairValueDisclosure': 2, 'SecuritiesBorrowed': 2, 'ReceivablesFairValueDisclosure': 2, 'OtherReceivables': 2, 'TradingAssetsIncludingPledge': 2, 'TradingSecurities': 2, 'AvailableForSaleDebtSecuritiesAmortizedCostBasis': 2, 'AvailableForSaleSecuritiesDebtSecurities': 2, 'DebtSecuritiesHeldToMaturityAmortizedCostAfterAllowanceForCreditLoss': 2, 'OtherInvestmentsFairValueDisclosure': 2, 'OtherInvestments': 2, 'FinancingReceivableAllowanceForCreditLosses': 2, 'LoansReceivableFairValueDisclosure': 2, 'NotesReceivableNet': 2, 'OtherAssetsFairValueDisclosure': 2, 'OtherAssets': 2, 'Assets': 2, 'DepositsFairValueDisclosure': 2, 'Deposits': 2, 'SecuritiesSoldUnderAgreementsToRepurchase': 2, 'SecuritiesLoanedOrSoldUnderAgreementsToRepurchaseFairValueDisclosure': 2, 'SecuritiesLoaned': 2, 'OtherSecuredFinancingsFairValueDisclosure': 2, 'OtherSecuredFinancings': 2, 'CustomerAndOtherPayables': 2, 'TradingLiabilities': 2, 'ShorttermDebtFairValue': 2, 'UnsecuredShortTermBorrowingsIncludingCurrentPortionOfUnsecuredLongTermBorrowings': 2, 'LongTermDebtFairValue': 2, 'UnsecuredLongTermDebt': 2, 'OtherLiabilitiesFairValueDisclosure': 2, 'OtherLiabilities': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'PreferredStockLiquidationPreferenceValue': 2, 'PreferredStockValue': 2, 'CommonStockSharesIssued': 2, 'CommonStockSharesOutstanding': 2, 'CommonStockValue': 2, 'ShareBasedAwards': 2, 'NonvotingCommonStock': 2, 'AdditionalPaidInCapital': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'TreasuryStockCommonAndPreferredShares': 2, 'TreasuryStockValue': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 As of December $ in millions 2025 2024 Assets Cash and cash equivalents $ 164,259   $ 182,092   Collateralized agreements: Securities purchased under agreements to resell (includes  $ 126,007   and $ 179,793  at fair value) 126,007   180,062   Securities borrowed (includes  $ 51,581  and $ 46,902  at fair value) 208,208   194,645   Customer and other receivables (includes  $ 315  and $ 23  at fair value) 185,842   133,717   Trading assets (at fair value and includes  $ 158,641  and $ 148,417  pledged as collateral) 656,796   570,555   Investmen
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-14', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-186'} 原格 164,259
原表 460 概念 {'CashAndCashEquivalentsWithThirdPartyBanks': 2, 'CashAndCashEquivalentsWithSubsidiaryBanks': 2, 'LoansToAndReceivablesFromBankSubsidiary': 2, 'LoansToAndReceivablesFromNonBankSubsidiariesAtFairValue': 2, 'LoansToAndReceivablesFromNonBankSubsidiaries': 2, 'InvestmentInBankSubsidiary': 2, 'InvestmentInNonBankSubsidiariesAndAssociates': 2, 'TradingSecurities': 2, 'InvestmentsFairValueDisclosure': 2, 'Investments': 2, 'OtherAssets': 2, 'Assets': 2, 'SecuritiesSoldUnderAgreementsToRepurchaseWithSubsidiary': 2, 'SecuredBorrowingsWithSubsidiary': 2, 'PayablesToSubsidiaries': 2, 'TradingLiabilities': 2, 'UnsecuredShortTermBorrowingsIncludingCurrentPortionOfUnsecuredLongTermBorrowingsAtFairValue': 2, 'ShortTermBorrowings': 2, 'UnsecuredShortTermBorrowingsSubsidiaries': 2, 'UnsecuredLongTermBorrowingsAtFairValue': 2, 'UnsecuredLongTermBorrowingsThirdParties': 2, 'UnsecuredLongTermBorrowingsSubsidiaries': 2, 'OtherLiabilities': 2, 'Liabilities': 2, 'CommitmentsContingenciesAndGuarantees': 2, 'PreferredStockValue': 2, 'CommonStockValue': 2, 'ShareBasedAwards': 2, 'AdditionalPaidInCapital': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'TreasuryStockValue': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 As of December $ in millions 2025 2024 Assets Cash and cash equivalents: With third-party banks $ 28   $ 19   With subsidiary bank 4   2   Loans to and receivables from subsidiaries: Bank 4,504   5,738   Nonbank ( $ 17,782  and $ 15,494  at fair value) 319,511   282,580   Investments in subsidiaries and other affiliates: Bank 65,856   63,427   Nonbank 77,257   77,362   Trading assets (at fair value) 246   438   Investments ( $ 41,036  and $ 35,205  at fair value) 73,270   80,697   Other assets 9,983   8,300   Total assets $ 550,659   $ 518,563 
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-1489', 'decimals': '-6', 'name': 'gs:CashAndCashEquivalentsWithThirdPartyBanks', 'scale': '6', 'id': 'f-5811'} 原格 28

原报告 meta-2024
原表 24 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'MarketableSecuritiesCurrent': 2, 'AccountsReceivableNetCurrent': 2, 'PrepaidExpenseAndOtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'NonmarketableEquitySecuritiesCarryingValue': 2, 'PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization': 2, 'OperatingLeaseRightOfUseAsset': 2, 'Goodwill': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableTradeCurrent': 2, 'OperatingLeaseLiabilityCurrent': 2, 'AccruedLiabilitiesCurrent': 2, 'LiabilitiesCurrent': 2, 'OperatingLeaseLiabilityNoncurrent': 2, 'LongTermDebtNoncurrent': 2, 'AccruedIncomeTaxesNoncurrent': 2, 'OtherLiabilitiesNoncurrent': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 4, 'CommonStockSharesIssued': 4, 'CommonStockSharesOutstanding': 4, 'CommonStockValue': 2, 'AdditionalPaidInCapital': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'StockholdersEquity': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 December 31,   2024 2023 Assets     Current assets:     Cash and cash equivalents $ 43,889   $ 41,862   Marketable securities 33,926   23,541   Accounts receivable, net 16,994   16,169   Prepaid expenses and other current assets 5,236   3,793   Total current assets 100,045   85,365   Non-marketable equity securities 6,070   6,141   Property and equipment, net 121,346   96,587   Operating lease right-of-use assets 14,922   13,294   Goodwill 20,654   20,654   Other assets 13,017   7,582   Total assets $ 276,054   $ 229,623   Liabilities and stock
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-5', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-57'} 原格 43,889

原报告 wmt-2025
原表 51 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'ReceivablesNetCurrent': 2, 'InventoryNet': 2, 'PrepaidExpenseAndOtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'PropertyPlantAndEquipmentNet': 2, 'OperatingLeaseRightOfUseAsset': 2, 'FinanceLeaseRightOfUseAsset': 2, 'Goodwill': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'ShortTermBorrowings': 2, 'AccountsPayableCurrent': 2, 'AccruedLiabilitiesCurrent': 2, 'AccruedIncomeTaxesCurrent': 2, 'LongTermDebtCurrent': 2, 'OperatingLeaseLiabilityCurrent': 2, 'FinanceLeaseLiabilityCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtNoncurrent': 2, 'OperatingLeaseLiabilityNoncurrent': 2, 'FinanceLeaseLiabilityNoncurrent': 2, 'DeferredIncomeTaxesAndOtherLiabilitiesNoncurrent': 2, 'CommitmentsAndContingencies': 2, 'RedeemableNoncontrollingInterestEquityCarryingAmount': 2, 'CommonStockValue': 2, 'AdditionalPaidInCapital': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'StockholdersEquity': 2, 'MinorityInterest': 2, 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 As of January 31, (Amounts in millions) 2025 2024 ASSETS Current assets: Cash and cash equivalents $ 9,037   $ 9,867   Receivables, net 9,975   8,796   Inventories 56,435   54,892   Prepaid expenses and other 4,011   3,322   Total current assets 79,458   76,877   Property and equipment, net 119,993   110,810   Operating lease right-of-use assets 13,599   13,673   Finance lease right-of-use assets, net 6,112   5,855   Goodwill 28,792   28,113   Other long-term assets 12,869   17,071   Total assets $ 260,823   $ 252,399   LIABILITIES, REDEEMABLE 
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-16', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-177'} 原格 9,037

原报告 pg-2024
原表 31 概念 {'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents': 2, 'AccountsReceivableNetCurrent': 2, 'InventoryRawMaterialsAndSuppliesNetOfReserves': 2, 'InventoryWorkInProcessNetOfReserves': 2, 'InventoryFinishedGoodsNetOfReserves': 2, 'InventoryNet': 2, 'PrepaidExpenseAndOtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'PropertyPlantAndEquipmentNet': 2, 'Goodwill': 2, 'IntangibleAssetsNetExcludingGoodwill': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'AccountsPayableCurrent': 2, 'AccruedLiabilitiesCurrent': 2, 'DebtCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtNoncurrent': 2, 'DeferredIncomeTaxLiabilitiesNet': 2, 'OtherLiabilitiesNoncurrent': 2, 'Liabilities': 2, 'PreferredStockParOrStatedValuePerShare': 4, 'PreferredStockSharesAuthorized': 4, 'PreferredStockValue': 4, 'CommonStockParOrStatedValuePerShare': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesIssued': 2, 'CommonStockValue': 2, 'AdditionalPaidInCapital': 2, 'ReserveForEsopDebtRetirement': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'TreasuryStockCommonShares': 2, 'TreasuryStockCommonValue': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'MinorityInterest': 2, 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 Amounts in millions except stated values; as of June 30 2024 2023 Assets CURRENT ASSETS Cash and cash equivalents $ 9,482   $ 8,246   Accounts receivable 6,118   5,471   INVENTORIES Materials and supplies 1,617   1,863   Work in process 929   956   Finished goods 4,470   4,254   Total inventories 7,016   7,073   Prepaid expenses and other current assets 2,095   1,858   TOTAL CURRENT ASSETS 24,709   22,648   PROPERTY, PLANT AND EQUIPMENT, NET 22,152   21,909   GOODWILL 40,303   40,659   TRADEMARKS AND OTHER INTANGIBLE ASSETS, NET 22,047   23,783
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-25', 'decimals': '-6', 'name': 'us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-170'} 原格 9,482

原报告 pep-2024
原表 35 概念 {'CashAndCashEquivalentsAtCarryingValue': 2, 'ShortTermInvestments': 2, 'AccountsNotesAndLoansReceivableNetCurrent': 2, 'InventoryRawMaterials': 2, 'InventoryWorkInProcess': 2, 'InventoryFinishedGoods': 2, 'InventoryNet': 2, 'PrepaidExpenseAndOtherAssetsCurrent': 2, 'AssetsCurrent': 2, 'PropertyPlantAndEquipmentNet': 2, 'FiniteLivedIntangibleAssetsNet': 2, 'Goodwill': 2, 'IndefiniteLivedIntangibleAssetsExcludingGoodwill': 2, 'EquityMethodInvestments': 2, 'DeferredIncomeTaxAssetsNet': 2, 'OtherAssetsNoncurrent': 2, 'Assets': 2, 'DebtCurrent': 2, 'AccountsPayableAndAccruedLiabilitiesCurrent': 2, 'LiabilitiesCurrent': 2, 'LongTermDebtNoncurrent': 2, 'DeferredIncomeTaxLiabilitiesNet': 2, 'OtherLiabilitiesNoncurrent': 2, 'Liabilities': 2, 'CommitmentsAndContingencies': 2, 'CommonStockSharesAuthorized': 2, 'CommonStockSharesIssued': 2, 'CommonStockValue': 2, 'AdditionalPaidInCapitalCommonStock': 2, 'RetainedEarningsAccumulatedDeficit': 2, 'AccumulatedOtherComprehensiveIncomeLossNetOfTax': 2, 'TreasuryStockCommonShares': 2, 'TreasuryStockValue': 2, 'StockholdersEquity': 2, 'MinorityInterest': 2, 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest': 2, 'LiabilitiesAndStockholdersEquity': 2}
原表首部 2024 2023 ASSETS Current Assets Cash and cash equivalents  $ 8,505   $ 9,711   Short-term investments 761   292   Accounts and notes receivable, net 10,333   10,815   Inventories Raw materials and packaging 2,440   2,388   Work-in-process 104   104   Finished goods 2,762   2,842   5,306   5,334   Prepaid expenses and other current assets 921   798   Total Current Assets 25,826   26,950   Property, Plant and Equipment, net 28,008   27,039   Amortizable Intangible Assets, net 1,102   1,199   Goodwill 17,534   17,728   Other Indefinite-Lived Intan
首个原始内联格 {'unitref': 'usd', 'contextref': 'c-21', 'decimals': '-6', 'name': 'us-gaap:CashAndCashEquivalentsAtCarryingValue', 'format': 'ixt:num-dot-decimal', 'scale': '6', 'id': 'f-316'} 原格 8,505

```

## SEC 原格候审标签与完整官方缓存归档 v1

- 开始时间（UTC）：`2026-10-03T05:10:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_sec_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --out-dir backend/var/p2-data/core-sec-labels-v1`
- 退出码：`0`

```text
aapl-2025 独立原文事实 47 诊断 0 官方缓存 3789099
msft-2025 独立原文事实 47 诊断 6 官方缓存 4881196
jpm-2025 独立原文事实 30 诊断 0 官方缓存 7973442
tsla-2024 独立原文事实 58 诊断 0 官方缓存 3641344
amzn-2025 独立原文事实 44 诊断 3 官方缓存 4478611
gs-2025 独立原文事实 32 诊断 0 官方缓存 5999749
meta-2024 独立原文事实 46 诊断 0 官方缓存 2746680
wmt-2025 独立原文事实 51 诊断 0 官方缓存 3770257
pg-2024 独立原文事实 51 诊断 0 官方缓存 3911151
pep-2024 独立原文事实 42 诊断 0 官方缓存 4932092
{"documents": 10, "facts": 448, "per_document": {"aapl-2025": 47, "msft-2025": 47, "jpm-2025": 30, "tsla-2024": 58, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42}, "diagnostics": 9}
SEC候审包： C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\core-sec-labels-v1\sec-labels.json

```

## 官方原始行独立核对及 A股原文主表页定位

- 开始时间（UTC）：`2026-10-03T05:12:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/core-gold-independent-probes.py`
- 退出码：`0`

```text
SEC独立官方原始行比对 {'match': 448}
原文诊断 [{"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInFinancingActivities", "cell": "(51,699", "reason": "原格括号不配对"}, {"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInFinancingActivities", "cell": "(37,757", "reason": "原格括号不配对"}, {"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInFinancingActivities", "cell": "(43,935", "reason": "原格括号不配对"}, {"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInInvestingActivities", "cell": "(72,599", "reason": "原格括号不配对"}, {"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInInvestingActivities", "cell": "(96,970", "reason": "原格括号不配对"}, {"document_id": "msft-2025", "table_ordinal": 26, "concept": "NetCashProvidedByUsedInInvestingActivities", "cell": "(22,680", "reason": "原格括号不配对"}, {"document_id": "amzn-2025", "table_ordinal": 35, "concept": "IncomeTaxExpenseBenefit", "cell": "(7,120)", "reason": "完整原格与内联原值/符号不同"}, {"document_id": "amzn-2025", "table_ordinal": 35, "concept": "IncomeTaxExpenseBenefit", "cell": "(9,265)", "reason": "完整原格与内联原值/符号不同"}, {"document_id": "amzn-2025", "table_ordinal": 35, "concept": "IncomeTaxExpenseBenefit", "cell": "(19,087)", "reason": "完整原格与内联原值/符号不同"}]

PDF主表原页候选 ashare-600036-2024
页 134 原文 招商银行股份有限公司 | 2024年度报告（A股） | 133 | 第八章 财务报告 | 合并资产负债表 | 2024年12月31日 | 单位：人民币百万元 | 项目 | 附注 | 2024年 | 12月31日 | 2023年 | 12月31日 |   |   |   |   | 资产 | 现金 | 16,622 | 14,931 | 贵金属 | 9,415 | 2,321 | 存放中央银行款项 | 5 | 557,443 | 667,871 | 存放同业和其他金融机构款项 | 6 | 220,231 | 100,769 | 拆出资金 | 7 | 408,955 | 287,694 | 买入返售金融资产 | 8 | 271,329 | 172,246 | 贷款和垫款 | 9 | 6,632,548 | 6,252,755 | 衍生金融资产 | 58(f) | 32,533 | 18,733 | 金融投资： | 3,673,040 | 3,193,920 | 以公允价值计量且其变动计入当期损益的金融投资 | 10 | 617,018 | 526,145 | 以摊余成本计量的债务工具投资 | 11 | 1,941,580 | 1,749,024 | 以公允价值计量且其变动计入其他综合收益的债务工具投资 | 12 | 1,092,127 | 899,102 | 指定为以公允价值计量且其变动计入其他综合收益的权益工具投资 | 13 | 22,315 | 19,649 | 长期股权投资 | 14 | 31,015 | 26,590 | 投资性房地产 | 15 | 1,117 | 1,160 | 固定资产 | 16 | 123,991 | 110,277 | 在建工程 | 17 | 3,825 | 3,980 | 使用权资产 | 18(a) | 12,680 | 12,655 | 无形资产 | 19 | 6,406 | 7,095 | 商誉 | 20 | 9,954 | 9,954 | 递延所得税资产 | 21 | 83,674 | 90,557 | 其他资产 | 22 | 57,258 | 54,975 |   |   |   |   | 资产合计 | 12,152,036 | 11,028,483 |   |   |   |   | 负债 | 向中央银行借款 | 189,934 | 378,621 | 同业和其他金融机构存放款项 | 24 | 699,975 | 508,378 | 拆入资金 | 25 | 235,376 | 247,299 | 以公允价值计量且其变动计入当期损益的金融负债 | 26 | 67,461 | 43,958 | 衍生金融负债 | 58(f) | 31,583 | 17,443 | 卖出回购金融资产款 | 27 | 84,042 | 135,078 | 客户存款 | 28 | 9,195,329 | 8,240,498 | 应付职工薪酬 | 29(a) | 34,512 | 28,679 | 应交税费 | 30 | 11,713
页 238 原文 招商银行股份有限公司 | 2024年度报告（A股） | 237 | 第八章 财务报告 | 29. 员工福利计划（续） | (b) 离职后福利－设定受益计划 | 本集团子公司招商永隆银行为其员工设有设定受益计划，包括设定受益计划和设定受益退休计划部分。设定受益 | 计划的供款是由精算师定期评估该计划的资产负债而确定。设定受益计划根据成员的最后薪金作为计算福利的基 | 准，由招商永隆银行承担所有成本。 | 设定受益计划最近一次精算估值由专业精算师Towers Watson Hong Kong Limited根据企业会计准则的相关要求 | 于2024年12月31日评估。设定受益计划的设定受益义务现值及服务成本均以预期累计福利单位法计算。于估值 | 日，该等计划之注资水平达133%（2023年：123%)。 | 于2024年12月31日止之年度合并资产负债表内确认之金额分析如下： | 单位：人民币百万元 | 本集团 |   | 2024年12月31日 | 2023年12月31日 |   |   |   | 设定受益计划资产公允价值 | 283 | 267 | 已累积设定受益义务现值 | (212) | (217) |   |   |   | 于合并资产负债表内确认的资产净额 | 71 | 50 |   |   |   | 以上部分之资产预期在一年后才收回。此项金额不能与未来十二个月内应收款项金额分隔开，原因是未来的供款 | 涉及未来提供的服务以及未来的精算估计和市场变化。预计于2025年不会为设定受益计划作出供款。 | 截至2024年及2023年12月31日止之年度，退休计划并无受调整、削减或结算之影响。 | 于合并利润表内确认的金额如下： | 单位：人民币百万元 | 本集团 |   | 2024年 | 2023年 |   |   |   | 服务成本 | (7) | (8) | 净利息收入 | 1 | 1 |   |   |   | 包括在退休福利成本的支出净额 | (6) | (7) |   |   |   | 截至2024年12月31日止，设定受益计划资产的实际收益为人民币24百万元（2023年：实际收益为人民币9百万 | 元）。 | 
页 271 原文 招商银行股份有限公司 | 2024年度报告（A股） | 270 | 第八章 财务报告 | 58. 风险管理（续） | (a) 信用风险（续） | (iv)  | 考虑前瞻性信息 | 本集团根据资产不同的风险特征，将资产划分为不同的资产组，并根据资产组的风险特征，在合理的成本和时间 | 范围内，收集外部权威数据、内部风险相关数据进行建模，除国内生产总值、消费者物价指数、生产者物价指 | 数、广义货币供应量等常见经济指标外，同时也纳入了行业类、利率汇率类、调查指数类等多类别指标。经量化 | 统计建模并结合专家判断，本集团设置多种前瞻场景，对宏观经济指标、风险参数进行预测。基准情景下，本集 | 团综合外部权威机构发布的预测值、行内专业团队及相关模型预测结果进行设置，其余情景参考历史实际数据进 | 行分析预测。以国内生产总值（年度同比）和消费者物价指数（当月同比）为例，2024年12月31日基准情景下， | 本集团对未来一年的预测值分别为5%左右和1%左右。 | 本集团多场景权重采取基准场景为主、其余场景为辅的原则，结合量化计量和专家判断进行设置，2024年12月 | 31日基准情景权重占比最高。经敏感性测算，当乐观场景权重上升10%，基准场景权重下降10%时，本集团于 | 2024年12月31日的预期信用损失金额较当前结果减少约2.6%。当悲观场景权重上升10%，基准场景权重下降 | 10%时，预期信用损失金额较当前结果增加约4.6%。 | 本集团定期对宏观经济指标池的各项指标进行预测，以加权的12个月预期信用损失（阶段一）或加权的整个存续 | 期预期信用损失（阶段二及阶段三）计量相关的损失准备。 | (v)  | 按照相同的风险特征进行分类 | 本集团将主要业务分为批发业务、零售业务和信用卡业务。根据相似风险特征对模型进行分组，目前主要分组参 | 考指标包括债项五级分类、业务类型、抵质押方式等。 | (vi)  | 最大风险敞口 | 在不考虑抵质押品或其他信用增级的情况下，本集团所承受的信用风险最大敞口金额即为合并资产负债表中相 | 关金融工具的账面金额以及附注56(a)中信贷承诺的合同金额合计。截至2024年12月31日，本集团所承受的最大 | 信用风险敞口金额为人民币14,922,470百万元（2023年12月31日：人民币13,530,603百万元），本行为人民币 | 14,199,153百万元（2023年12月31日：人民币12,862,979百万元）。 | (vii)  | 重组贷款和
页 318 原文 招商银行股份有限公司 | 2024年度报告（A股） | 317 | 第八章 财务报告 | 60. 金融资产转移（续） | 信贷资产证券化（续） | 本集团根据附注3(7)(c)中列示的标准进行了评估，对于符合终止确认条件的信贷资产证券化，本集团全部终止 | 确认已转移的信贷资产。2024年度本集团通过该等信贷资产证券化交易转让的贷款价值为人民币22,569百万元 | （2023年：人民币22,589百万元），从而转移了贷款所有权的绝大部分风险及回报，本集团已终止确认该等证券 | 化贷款的全部金额。 | 对于既没有转移也没有保留与所转让信贷资产所有权有关的几乎所有风险和报酬，且保留了对该信贷资产的控 | 制，本集团合并资产负债表上会按照本集团的继续涉入程度确认该项资产，其余部分终止确认。继续涉入所转 | 让金融资产的程度，是指本集团承担的被转移金融资产价值变动风险或报酬的程度。2024年度本集团新增继续 | 涉入的证券化信贷资产为零（2023年：零）。截至2024年12月31日，本集团继续涉入的资产和负债均为人民币 | 5,274百万元（2023年12月31日：人民币5,274百万元），分别列示于本集团的其他资产和其他负债中。 | 信贷资产的转让 | 2024年，本集团直接向第三方转让信贷资产（不含资产证券化）为8百万元（2023年：人民币1,107百万元）。本 | 集团根据附注3(7)(c)中列示的标准进行了评估，认为已转让该等贷款所有权的绝大部分风险及报酬，本集团已终 | 止确认该等贷款的全部金额。 | 卖出回购交易及证券借出交易 | 全部未终止确认的已转让金融资产主要为卖出回购交易中作为抵质押物交付给交易对手的证券或票据及证券借出 | 交易中借出的证券，此种交易下交易对手在本集团无任何违约的情况下，可以将上述证券出售或再次用于担保， | 但同时需承担在协议规定的到期日将上述证券归还于本集团的义务。对于上述交易，本集团认为本集团保留了相 | 关证券的几乎所有的风险和报酬，故未对相关证券进行终止确认。同时，本集团将收到的作为抵押品的现金确认 | 为一项金融负债。 | 

PDF主表原页候选 ashare-000333-2024
页 152 原文 - 151 -  | 普华永道中天审字(2025)第10014 号 | (第三页，共六页) | 三、 关键审计事项(续)  |   | 关键审计事项  | 我们在审计中如何应对关键审计事项  | (二) KUKA 集团及TLSC 集团的商誉减值 | 测试  | 参见财务报表附注二(19)长期资产减值会计 | 政策、附注二(31)(i)重要会计估计和判断之 | 商誉减值准备及附注四(22)商誉。  | 于2024 年12 月31 日，美的集团合并资产 | 负债表中的商誉的账面价值约为人民币 | 29,581,014 千元，其中包括收购KUKA  | Aktiengesellschaft 及其子公司(以下简称 | “KUKA 集团”)业务产生的商誉约为人民 | 币21,415,464 千元以及收购Toshiba  | Lifestyle Products & Services Corporation  | (以下简称“TLSC 集团”)业务产生的商誉 | 约为人民币2,152,719 千元。  | 管理层至少每年对商誉进行减值测试，或当 | 存在迹象表明商誉可能发生减值时进行减值 | 测试。管理层以公允价值减去处置费用后的 | 净额与预计未来现金流量的现值孰高者确定 | 包含商誉的资产组和资产组组合的可收回金 | 额。在确定KUKA 集团及TLSC 集团的资 | 产组和资产组组合预计未来现金流现值时采 | 用的关键假设包括预计收入年增长率、毛利 | 率、永续年增长率及税前折现率等。测试结 | 果表明，KUKA 集团及TLSC 集团包含商誉 | 的资产组和资产组组合的可收回金额均高于 | 其账面价值，因此于2024 年12 月31 日无 | 需对上述商誉计提减值准备。  | 由于上述收购KUKA 集团及TLSC 集团产 | 生的商誉金额重大，并且商誉减值测试中涉 | 及重大的会计估计与判断。因此我们将该事 | 项作为关键审计事项。  |   | 我们主要执行了以下程序以应对该关键审计事项：  |   | 1.了解与商誉减值测试相关的内部控制和评估流程， | 并通过考虑估计不确定性的程度和其他固有风险因素 | 的水平如复杂性、主观性、变化和对管理层偏向或舞 | 弊的敏感性，评估重大错报的固有风险；  |   | 2.评估并测试与商誉减值测试相关的控制执行的有效 | 性，包括与确定减值测试模型相关的控制及模型所采 | 用关键假设的复核及审批的控制；  |   | 3.评估KUKA 集团及TLSC 集团的资产组和资产组组 | 合认定的合理性；  |   | 4.通过将KUKA 集团及T

PDF主表原页候选 ashare-002594-2024
页 142 原文 比亚迪股份有限公司2024 年年度报告全文  | 142  |   | 二、财务报表  | 财务附注中报表的单位为：千元  | 1、合并资产负债表  | 资产  | 附注七 | 2024 年12 月31 日   | 2023 年12 月31 日  |   |    | （经重述）  |   |    |   | 流动资产  |   |   |   | 货币资金  | 1  |  102,738,734   | 109,094,408  | 交易性金融资产  | 2  |   40,511,496   |   9,542,789  | 衍生金融资产  |   |  35,093   | 19,761  | 买入返售金融资产  |   |  392,472   | -  | 应收账款  | 3  |  62,298,988   | 61,866,019  | 应收款项融资  | 4  |  10,449,966   | 5,564,924  | 预付款项  | 6  |  3,974,023   | 2,215,413  | 其他应收款  | 5  | 3,616,030   | 2,757,912  | 存货  | 7  |  116,036,237   | 87,676,748  | 合同资产  | 8  |  1,410,541   | 2,660,319  | 一年内到期的长期应收款  | 10  |  11,379,480   | 7,508,351  | 其他流动资产  | 9  | 17,729,184   | 13,214,802  |   |    |   | 流动资产合计  |   | 370,572,244   | 302,121,446  |   |    |   | 非流动资产  |   |    |   | 长期应收款  | 10  |  10,206,134   | 8,238,190  | 长期股权投资  | 11  |  19,082,496   | 17,647,212  | 其他权益工具投资   | 12  |  8,501,093   | 5,327,283  | 其他非流动金融资产  | 13  |  2,655,245   |   2,696,374  | 投资性房地产  |   |  60,228   |  82,510  | 固定资产  | 14  |  262,287,302   | 230,903,820  | 在建工程  | 15  |  19,954,343   | 34,726,196  | 使用权资产  | 16  |  10,575,072   | 9,678,956  | 无形资产  | 17  | 38,423,925   | 37,236,261  | 开发支出  |   |  508,038   | 541,000  | 商誉  | 18  |  4,427,571   | 4,427,57

PDF主表原页候选 ashare-600276-2024
页 144 原文 江苏恒瑞医药股份有限公司2024 年年度报告  | 144 / 249  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：江苏恒瑞医药股份有限公司  | 单位：元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 24,815,905,657.75  | 20,746,104,943.19  | 交易性金融资产  | 七、2  | 273,344,684.37  | 99,049,588.89  | 应收票据  | 七、4  | 149,872,397.37  | 325,831,647.59  | 应收账款  | 七、5  | 4,914,872,611.28  | 5,194,493,562.58  | 应收款项融资  | 七、7  | 1,094,724,979.82  | 614,581,544.25  | 预付款项  | 七、8  | 1,147,239,443.44  | 1,221,081,000.79  | 其他应收款  | 七、9  | 66,413,247.50  | 438,253,339.88  | 存货  | 七、10  | 2,417,118,478.12  | 2,314,026,002.52  | 其他流动资产  | 七、13  | 435,435,740.94  | 334,049,541.52  | 流动资产合计  |   | 35,314,927,240.59  | 31,287,471,171.21  | 非流动资产：  | 长期股权投资  | 七、17  | 666,353,806.05  | 694,990,655.18  | 其他非流动金融资产  | 七、19  | 1,065,410,856.58  | 756,391,279.06  | 固定资产  | 七、21  | 5,131,973,616.64  | 5,451,452,844.80  | 在建工程  | 七、22  | 1,687,525,956.97  | 1,100,994,714.83  | 使用权资产  | 七、25  | 108,663,501.72  | 77,019,290.13  | 无形资产  | 七、26  | 1,192,307,211.50  | 883,766,937.39  | 开发支出  | 八、2  | 3,837,558,941.33  | 2,492,549,260.85  | 长期待摊费用  | 七、28  | 274,642,793.52  | 336,016,444.61  | 递延所得

PDF主表原页候选 ashare-600031-2024
页 90 原文 三一重工股份有限公司2024 年年度报告  | 90 / 255  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：三一重工股份有限公司  | 单位：千元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 20,383,175  | 18,071,827  | 结算备付金  |   |   |   | 拆出资金  | 七、2  | 449,311  | 303,286  | 交易性金融资产  | 七、3  | 11,062,402  | 10,848,936  | 衍生金融资产  | 七、4  | 375,720  | 334,063  | 应收票据  | 七、5  | 397,632  | 306,049  | 应收账款  | 七、6  | 25,516,530  | 24,164,729  | 应收款项融资  | 七、8  | 456,501  | 365,819  | 预付款项  | 七、9  | 970,721  | 751,872  | 应收保费  |   |   |   | 应收分保账款  |   |   |   | 应收分保合同准备金  |   |   |   | 其他应收款  | 七、10  | 2,942,754  | 3,010,898  | 其中：应收利息  |   |   |   | 应收股利  |   | 1,048  | 270  | 买入返售金融资产  |   |   |   | 存货  | 七、11  | 19,947,981  | 19,767,762  |   其中：数据资源  |   |   |   | 合同资产  | 七、7  | 99,206  | 67,102  | 持有待售资产  |   |   |   | 一年内到期的非流动资产  | 七、12  | 10,843,597  | 12,004,314  | 其他流动资产  | 七、13  | 8,059,789  | 7,637,688  | 流动资产合计  |   | 101,505,319  | 97,634,345  | 非流动资产：  | 发放贷款和垫款  | 七、14  | 1,285,536  | 3,038,115  | 债权投资  |   |   |   | 其他债权投资  |   |   |   | 长期应收款  | 七、15  | 12,811,407  | 12,535,520  | 长期股权投资  | 七、16  | 2,424,518  | 2,400,912  | 其他权益工具投资  | 七、17  | 608,455  | 970,897  | 其他非流动金融资产  | 七、18  | 285,051  | 310,913  | 投资性房地产  | 七、19  | 218,063  | 139,416  | 固定资

PDF主表原页候选 ashare-600887-2024
页 87 原文 内蒙古伊利实业集团股份有限公司2024 年年度报告 | 83 / 266 | 二、财务报表 | 合并资产负债表 | 2024 年12 月31 日 | 编制单位：内蒙古伊利实业集团股份有限公司 | 单位：元 | 币种：人民币 | 项目 | 附注 | 2024 年12 月31 日 | 2023 年12 月31 日 | 流动资产： | 货币资金 | 七（1） | 25,404,255,558.60 | 43,371,541,992.39 | 结算备付金 | 拆出资金 | 交易性金融资产 | 七（2） | 6,121,518.30 | 11,457,348.28 | 衍生金融资产 | 七（3） | 528,685.31 | 91,460,984.86 | 应收票据 | 七（4） | 250,855,040.06 | 220,440,098.54 | 应收账款 | 七（5） | 2,878,402,047.44 | 3,084,668,398.14 | 应收款项融资 | 预付款项 | 七（8） | 1,176,127,164.72 | 1,480,054,252.66 | 应收保费 | 应收分保账款 | 应收分保合同准备金 | 其他应收款 | 七（9） | 125,650,067.32 | 194,691,604.87 | 其中：应收利息 | 应收股利 | 6,588,276.76 | 买入返售金融资产 | 存货 | 七（10） | 10,744,674,420.37 | 12,511,775,911.77 | 其中：数据资源 | 合同资产 | 持有待售资产 | 一年内到期的非流动资产 | 七（12） | 8,907,290,807.83 | 1,951,769,741.78 | 其他流动资产 | 七（13） | 17,125,476,116.43 | 6,437,519,616.82 | 流动资产合计 | 66,619,381,426.38 | 69,355,379,950.11 | 非流动资产： | 发放贷款和垫款 | 债权投资 | 其他债权投资 | 长期应收款 | 长期股权投资 | 七（17） | 3,992,032,262.04 | 4,408,374,246.64 | 其他权益工具投资 | 七（18） | 2,094,514,752.71 | 2,074,350,649.68 | 其他非流动金融资产 | 七（19） | 2,149,945,988.42 | 1,959,665,165.59 | 投资性房地产 | 七（20） | 653,523,151.54 | 614,532,791.93 | 固定资产 | 七（21） | 34,618,503,875.86 | 35,242,168,110.11 | 在建工程 | 七（22） | 2,955

PDF主表原页候选 ashare-601088-2024
页 136 原文   | 中国神华能源股份有限公司2024 年度报告  |   |   | 136   |   | 中国神华能源股份有限公司  | 合并资产负债表  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 流动资产  |   |   |   |   | 货币资金  | 五、1  | 142,415  |   | 149,986  | 其中：存放财务公司款项  |   | 74,919  |   | 74,466  | 交易性金融资产  | 五、2  | 17,302  |   | -*  | 应收票据  | 五、3  | 3,036  |   | 7,983  | 应收账款  | 五、4  | 12,466  |   | 11,875  | 应收款项融资  |   | 1,174  |   | 254  | 预付款项  | 五、5  | 6,232  |   | 5,999  | 其他应收款  | 五、6  | 2,378  |   | 2,731  | 存货  | 五、7  | 12,482  |   | 12,846  | 其他流动资产  | 五、8  | 7,640  |   | 7,277  |   |   |   |   |   | 流动资产合计  |   | 205,125  |   | 198,951  |   |   |   |   |   | 非流动资产  |   |   |   |   | 长期股权投资  | 五、9  | 59,840  |   | 55,571  | 其他权益工具投资  | 五、10  | 2,787  |   | 2,486  | 其他非流动金融资产  |   | 60  |   | -  | 固定资产  | 五、11  | 257,149  |   | 256,933  | 在建工程  | 五、12  | 27,575  |   | 20,474  | 使用权资产  | 五、13  | 1,566  |   | 1,583  | 无形资产  | 五、14  | 64,776  |   | 61,630  | 长期待摊费用  |   | 4,175  |   | 3,633  | 递延所得税资产  | 五、15  | 6,165  |   | 5,433  | 其他非流动资产  | 五、16  | 28,850  |   | 23,437  |   |   |   |   |   | 非流动资产合计  |   | 452,943  |   | 431,180  |   |   |   |   |   | 资产总计  |   | 658,068  |   | 630,131  |       |   *金额少于人民币50 万元  |   |   |   |   |   |   |   |   |   |   |   | 后附的财务报表附注为本财务报表的组成部分。  | 
页 137 原文   | 中国神华能源股份有限公司2024 年度报告  |   |   | 137   |   | 中国神华能源股份有限公司  | 合并资产负债表 (续)  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 负债和股东权益  |   |   |   |   |   |   |   |   |   | 流动负债  |   |   |   |   | 短期借款  | 五、17  | 1,037  |   | 2,927  | 应付票据  | 五、18  | 146  |   | 581  | 应付账款  | 五、19  | 38,059  |   | 38,320  | 预收款项  |   | 73  |   | -  | 合同负债  | 五、20  | 4,045  |   | 7,208  | 应付职工薪酬  | 五、21  | 7,831  |   | 7,424  | 应交税费  | 五、22  | 8,966  |   | 9,916  | 其他应付款  | 五、23  | 16,490  |   | 16,979  | 一年内到期的非流动负债  | 五、24  | 12,373  |   | 7,179  | 其他流动负债  | 五、20  | 3,600  |   | 1,051  |   |   |   |   |   | 流动负债合计  |   | 92,620  |   | 91,585  |   |   |   |   |   | 非流动负债  |   |   |   |   | 长期借款  | 五、25  | 28,932  |   | 29,636  | 应付债券  | 五、26  | -  |   | 2,972  | 租赁负债  | 五、13  | 1,026  |   | 1,332  | 长期应付款  | 五、27  | 18,769  |   | 14,656  | 预计负债  | 五、28  | 10,066  |   | 9,249  | 递延所得税负债  | 五、15  | 1,348  |   | 1,137  | 其他非流动负债  | 五、20  | 1,355  |   | 1,194  |   |   |   |   |   | 非流动负债合计  |   | 61,496  |   | 60,176  |   |   |   |   |   | 负债合计  |   | 154,116  |   | 151,761  |       |   |   |   |   |   |   |   |   |   | 后附的财务报表附注为本财务报表的组成部分。  | 
页 138 原文   | 中国神华能源股份有限公司2024 年度报告  |   |   | 138   |   | 中国神华能源股份有限公司  | 合并资产负债表 (续)  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 负债和股东权益 (续)  |   |   |   |   |   |   |   |   |   | 股东权益  |   |   |   |   | 股本  | 五、29  | 19,869  |   | 19,869  | 资本公积  | 五、30  | 68,296  |   | 68,182  | 其他综合收益  | 五、31  | 1,697  |   | 1,140  | 专项储备  | 五、32  | 23,319  |   | 19,577  | 盈余公积  | 五、33  | 11,433  |   | 11,433  | 未分配利润  | 五、34  | 302,252  |   | 288,491  |   |   |   |   |   | 归属于母公司股东权益合计  |   | 426,866  |   | 408,692  |   |   |   |   |   | 少数股东权益  |   | 77,086  |   | 69,678  |   |   |   |   |   | 股东权益合计  |   | 503,952  |   | 478,370  |   |   |   |   |   | 负债和股东权益总计  |   | 658,068  |   | 630,131  |       |   |   | 此财务报表已于2025 年3 月21 日获董事会批准。  |   |   |   |   |   |   |   |   |   |   | 吕志韧  | 法定代表人  |   | 宋静刚  | 主管会计工作的  | 公司负责人  |   | 余燕玲  | 会计机构负责人  |   |   |   |   |   |   |   |   |   |   |   |   |   |   |   |   |   | 后附的财务报表附注为本财务报表的组成部分。  | 
页 192 原文 中国神华能源股份有限公司2024 年度报告  |   |   | 192   |   | (4)  | 递延所得税资产的确认  |   | 于2024 年12 月31 日，本集团已确认递延所得税资产为人民币6,165 百万元 (2023 年12 | 月31 日：人民币5,433 百万元)，并列于合并资产负债表中。递延所得税资产的实现主要 | 取决于未来的实际盈利及暂时性差异在未来使用年度的实际税率。如未来实际产生的盈 | 利少于预期，或实际税率低于预期，确认的递延所得税资产将被转回，确认在转回发生 | 期间的合并利润表中。此外于2024 年12 月31 日，由于无法确定相关可抵扣税务亏损和 | 可抵扣时间性差异的回收期，故本集团对于可抵扣税务亏损人民币6,576 百万元 (2023 年 | 12 月31 日：人民币8,481 百万元)，以及可抵扣暂时性差异人民币7,809 百万元 (2023 年 | 12 月31 日：人民币9,331 百万元)，未确认递延所得税资产。如未来实际产生的盈利多于 | 预期，或实际税率高于预期，将调整相应的递延所得税资产，确认在该情况发生期间的 | 合并利润表中。  |   | (5)  | 土地复垦义务  |   | 如附注三、23 所述，本集团根据未来现金支出款额及时间作出的详尽计算，估计最终复 | 垦和闭井方面的负债。估计支出按通胀率调整后，并按可以反映当时市场对货币时间价 | 值及负债特定风险的折现率折现，以使准备的数额反映预计需要支付的债务的现值。本 | 集团考虑未来生产量及发展计划、煤矿地区的地质结构及煤矿储量等因素来厘定复垦和 | 闭井工作的范围、支出金额和时段。由于这些因素的考虑牵涉到本集团的判断和预测， | 实际发生的支出可能与预计负债出现分歧。本集团使用的折现率可能会因市场对货币时 | 间值及负债特定风险的评估改变，例如市场借贷利率和通胀率的变动，而作出相应变 | 动。当估计作出变更 (例如采矿计划、预计复垦支出、复垦工作的时段变更)，复垦费用 | 将会按适当的折现率作出相应调节。  |   | 34、  | 主要会计政策的变更  |   | (1)  | 会计政策变更的内容及原因  |   | 本集团于2024 年度执行了财政部于近年颁布的企业会计准则相关规定及指引，主要包括：  |   | 《企业会计准则解释第17 号》(财会 [2023] 21 号) (以下简称“解释第17 号”) 中“关于流动负债与 | 非流动负债的划分”的规定；  |   | 本集团采用上述规定及指引的主要影响
页 246 原文 中国神华能源股份有限公司2024 年度报告  |   |   | 246   |   | (2)  | 信用风险  |   | 于2024 年12 月31 日，可能引起本集团财务损失的最大信用风险敞口主要来自于合同另一方未 | 能履行义务而导致本集团金融资产产生的损失以及本集团承担的财务担保，具体包括：  |   | - 合并资产负债表中已确认的金融资产的账面金额；对于以公允价值计量的金融工具而言， | 账面价值反映了其风险敞口，但并非最大风险敞口，其最大风险敞口将随着未来公允价值 | 的变化而改变。  |   | - 附注十二、1 中披露的财务担保合同金额。  |   | 本集团及本公司的主要客户为发电厂、冶金公司和电网公司，占本年本集团及本公司的营业收 | 入的主要部分。由于本集团及本公司与煤炭及电力行业的大客户维持着长期稳定的业务关系， | 为降低信用风险，本集团成立了一个小组负责确定信用额度、进行信用审批，并执行其他监控 | 程序以确保采取必要的措施回收逾期债务。此外，本集团于每个资产负债表日审核金融资产的 | 回收情况，针对金额重大的金融资产，以单项金融资产为基础确定其信用损失；针对其他金融 | 资产，综合考虑相关账龄、发生损失情况存在显著差异的不同客户群体类别，将金融工具分为 | 不同组别，在组合基础上采用减值矩阵确定相关金融工具的信用损失，以确保对相关金融资产 | 计提了充分的预期信用损失准备。针对本集团承担的财务担保，本集团管理层评估了担保项下 | 相关借款的逾期情况、相关借款人的财务状况以及债务人所处行业的经济形势，认为自该部分 | 财务担保合同初始确认后，相关信用风险无显著增加。另外，本集团及本公司绝大部分的现金 | 及现金等价物都存放在信用评级较高的金融机构里，管理层相信这些是高质量的信贷机构。因 | 此，本集团管理层认为本集团所承担的信用风险已经大为降低。  |   | (3)  | 流动性风险  |   | 流动性风险是指本集团将不能偿还已到期的财务责任。本集团管理流动性的方法是确保经常持 | 有充足的流动性，在正常和紧迫的情况下，亦可以偿还已到期的负债，不会发生不可接受的亏 | 损或风险损害本集团的形象。  |   | 本集团严密监控现金流量要求使现金收益最优化。本集团编制了现金流量预测和确保持有足够 | 的现金以应付经营、财务及资本义务，但并不包括不能合理地预计的极端情况的潜在影响，例 | 如自然灾害。  |   |   |   | 

```

## A股合并资产负债表主页面精确定位

- 开始时间（UTC）：`2026-10-03T05:13:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/pdf-primary-pages.py`
- 退出码：`0`

```text

 ashare-600036-2024
原页 134 字节头部 招商银行股份有限公司 | 2024年度报告（A股） | 133 | 第八章 财务报告 | 合并资产负债表 | 2024年12月31日 | 单位：人民币百万元 | 项目 | 附注 | 2024年 | 12月31日 | 2023年 | 12月31日 |   |   |   |   | 资产 | 现金 | 16,622 | 14,931 | 贵金属 | 9,415 | 2,321 | 存放中央银行款项 | 5 | 557,443 | 667,871 | 存放同业和其他金融机构款项 | 6 | 220,231 | 100,769 | 拆出资金 | 7 | 408,955 | 287 行候选 486,252,755衍生金融资产58(f)32,53318,733金融投资：3,673,0403,193,920以公允价值计量且其变动计入当期损益的金融投资10617,018526,145以摊余成本计量的债务工具投资111,941,5801,749,024以公允价值计量且其变动计入其他综合收益的债务工具投资121,092,127899,102指定为以公允价值计量且其变动计入其他综合收益的权益工具投资1322,31519,649长期股权投资1431,01526,590投资性房地产151,1171,160固定资产16123,991110,277在建工程17

 ashare-000333-2024
原页 152 字节头部 - 151 -  | 普华永道中天审字(2025)第10014 号 | (第三页，共六页) | 三、 关键审计事项(续)  |   | 关键审计事项  | 我们在审计中如何应对关键审计事项  | (二) KUKA 集团及TLSC 集团的商誉减值 | 测试  | 参见财务报表附注二(19)长期资产减值会计 | 政策、附注二(31)(i)重要会计估计和判断之 | 商誉减值准备及附注四(22)商誉。  | 于2024 年12 月31 日，美的集团合并资产 | 负债表中的商誉的账面价值约为人民币 行候选 esellschaft及其子公司(以下简称“KUKA集团”)业务产生的商誉约为人民币21,415,464千元以及收购ToshibaLifestyleProducts&ServicesCorporation(以下简称“TLSC集团”)业务产生的商誉约为人民币2,152,719千元。管理层至少每年对商誉进行减值测试，或当存在迹象表明商誉可能发生减值时进行减值测试。管理层以公允价值减去处置费用后的净额与预计未来现金流量的现值孰高者确定包含商誉的资产组和资产组组合的可收回金额。在确定KUKA集团及TLSC集团的资产组和资产组组合预计未来现金流现值时采用的关键假设

 ashare-002594-2024
原页 142 字节头部 比亚迪股份有限公司2024 年年度报告全文  | 142  |   | 二、财务报表  | 财务附注中报表的单位为：千元  | 1、合并资产负债表  | 资产  | 附注七 | 2024 年12 月31 日   | 2023 年12 月31 日  |   |    | （经重述）  |   |    |   | 流动资产  |   |   |   | 货币资金  | 1  |  102,738,734   | 109,094,408  | 交易性金融资产  | 2  |   40,511,496   |   9,542,789  | 衍生金融资产 行候选 564,924预付款项63,974,0232,215,413其他应收款53,616,0302,757,912存货7116,036,23787,676,748合同资产81,410,5412,660,319一年内到期的长期应收款1011,379,4807,508,351其他流动资产917,729,18413,214,802流动资产合计370,572,244302,121,446非流动资产长期应收款1010,206,1348,238,190长期股权投资1119,082,49617,647,212其他权益工具投资128,501,0935,327,283其他非流动

 ashare-600276-2024
原页 144 字节头部 江苏恒瑞医药股份有限公司2024 年年度报告  | 144 / 249  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：江苏恒瑞医药股份有限公司  | 单位：元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 24,815,905,657.75  | 20,746,104,943.19  | 交易性金融资产  | 七、2  | 273,34 行候选 .59应收账款七、54,914,872,611.285,194,493,562.58应收款项融资七、71,094,724,979.82614,581,544.25预付款项七、81,147,239,443.441,221,081,000.79其他应收款七、966,413,247.50438,253,339.88存货七、102,417,118,478.122,314,026,002.52其他流动资产七、13435,435,740.94334,049,541.52流动资产合计35,314,927,240.5931,287,471,171.21非流动资产：长期股

 ashare-600031-2024
原页 90 字节头部 三一重工股份有限公司2024 年年度报告  | 90 / 255  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：三一重工股份有限公司  | 单位：千元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 20,383,175  | 18,071,827  | 结算备付金  |   |   |   | 拆出资金  | 七、2  | 449,311  | 303,2 行候选 97,632306,049应收账款七、625,516,53024,164,729应收款项融资七、8456,501365,819预付款项七、9970,721751,872应收保费应收分保账款应收分保合同准备金其他应收款七、102,942,7543,010,898其中：应收利息应收股利1,048270买入返售金融资产存货七、1119,947,98119,767,762其中：数据资源合同资产七、799,20667,102持有待售资产一年内到期的非流动资产七、1210,843,59712,004,314其他流动资产七、138,059,7897,637,688流动

 ashare-600887-2024
原页 87 字节头部 内蒙古伊利实业集团股份有限公司2024 年年度报告 | 83 / 266 | 二、财务报表 | 合并资产负债表 | 2024 年12 月31 日 | 编制单位：内蒙古伊利实业集团股份有限公司 | 单位：元 | 币种：人民币 | 项目 | 附注 | 2024 年12 月31 日 | 2023 年12 月31 日 | 流动资产： | 货币资金 | 七（1） | 25,404,255,558.60 | 43,371,541,992.39 | 结算备付金 | 拆出资金 | 交易性金融资产 | 七（2） | 6,121,518. 行候选 3191,460,984.86应收票据七（4）250,855,040.06220,440,098.54应收账款七（5）2,878,402,047.443,084,668,398.14应收款项融资预付款项七（8）1,176,127,164.721,480,054,252.66应收保费应收分保账款应收分保合同准备金其他应收款七（9）125,650,067.32194,691,604.87其中：应收利息应收股利6,588,276.76买入返售金融资产存货七（10）10,744,674,420.3712,511,775,911.77其中：数据资源合同资产持有待售

 ashare-601088-2024
原页 136 字节头部   | 中国神华能源股份有限公司2024 年度报告  |   |   | 136   |   | 中国神华能源股份有限公司  | 合并资产负债表  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 流动资产  |   |   |   |   | 货币资金  | 五、1  | 142,415  |   | 149,986  | 其中：存放财务公司款项  |   | 74,919  |   | 7 行候选 999其他应收款五、62,3782,731存货五、712,48212,846其他流动资产五、87,6407,277流动资产合计205,125198,951非流动资产长期股权投资五、959,84055,571其他权益工具投资五、102,7872,486其他非流动金融资产60-固定资产五、11257,149256,933在建工程五、1227,57520,474使用权资产五、131,5661,583无形资产五、1464,77661,630长期待摊费用4,1753,633递延所得税资产五、156,1655,433其他非流动资产五、1628,85023,437非流
原页 137 字节头部   | 中国神华能源股份有限公司2024 年度报告  |   |   | 137   |   | 中国神华能源股份有限公司  | 合并资产负债表 (续)  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 负债和股东权益  |   |   |   |   |   |   |   |   |   | 流动负债  |   |   |   |   | 短期借款  | 五、17  | 1,037  |   | 2,927  |  行候选 他应付款五、2316,49016,979一年内到期的非流动负债五、2412,3737,179其他流动负债五、203,6001,051流动负债合计92,62091,585非流动负债长期借款五、2528,93229,636应付债券五、26-2,972租赁负债五、131,0261,332长期应付款五、2718,76914,656预计负债五、2810,0669,249递延所得税负债五、151,3481,137其他非流动负债五、201,3551,194非流动负债合计61,49660,176负债合计154,116151,761后附的财务报表附注为本财务报表的组成部分
原页 138 字节头部   | 中国神华能源股份有限公司2024 年度报告  |   |   | 138   |   | 中国神华能源股份有限公司  | 合并资产负债表 (续)  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 负债和股东权益 (续)  |   |   |   |   |   |   |   |   |   | 股东权益  |   |   |   |   | 股本  | 五、29  | 19,869  |   | 19,8 行候选 2288,491归属于母公司股东权益合计426,866408,692少数股东权益77,08669,678股东权益合计503,952478,370负债和股东权益总计658,068630,131此财务报表已于2025年3月21日获董事会批准。吕志韧法定代表人宋静刚主管会计工作的公司负责人余燕玲会计机构负责人后附的财务报表附注为本财务报表的组成部分。
原页 192 字节头部 中国神华能源股份有限公司2024 年度报告  |   |   | 192   |   | (4)  | 递延所得税资产的确认  |   | 于2024 年12 月31 日，本集团已确认递延所得税资产为人民币6,165 百万元 (2023 年12 | 月31 日：人民币5,433 百万元)，并列于合并资产负债表中。递延所得税资产的实现主要 | 取决于未来的实际盈利及暂时性差异在未来使用年度的实际税率。如未来实际产生的盈 | 利少于预期，或实际税率低于预期，确认的递延所得税资产将被转 行候选 月31日，由于无法确定相关可抵扣税务亏损和可抵扣时间性差异的回收期，故本集团对于可抵扣税务亏损人民币6,576百万元(2023年12月31日：人民币8,481百万元)，以及可抵扣暂时性差异人民币7,809百万元(2023年12月31日：人民币9,331百万元)，未确认递延所得税资产。如未来实际产生的盈利多于预期，或实际税率高于预期，将调整相应的递延所得税资产，确认在该情况发生期间的合并利润表中。(5)土地复垦义务如附注三、23所述，本集团根据未来现金支出款额及时间作出的详尽计算，估计最终复垦和闭井方面的负债。估计支出按通胀率调整后，并按可以反映当时市场对
原页 246 字节头部 中国神华能源股份有限公司2024 年度报告  |   |   | 246   |   | (2)  | 信用风险  |   | 于2024 年12 月31 日，可能引起本集团财务损失的最大信用风险敞口主要来自于合同另一方未 | 能履行义务而导致本集团金融资产产生的损失以及本集团承担的财务担保，具体包括：  |   | - 合并资产负债表中已确认的金融资产的账面金额；对于以公允价值计量的金融工具而言， | 账面价值反映了其风险敞口，但并非最大风险敞口，其最大风险敞口将随着未来公允价值 |  行候选 团及本公司的主要客户为发电厂、冶金公司和电网公司，占本年本集团及本公司的营业收入的主要部分。由于本集团及本公司与煤炭及电力行业的大客户维持着长期稳定的业务关系，为降低信用风险，本集团成立了一个小组负责确定信用额度、进行信用审批，并执行其他监控程序以确保采取必要的措施回收逾期债务。此外，本集团于每个资产负债表日审核金融资产的回收情况，针对金额重大的金融资产，以单项金融资产为基础确定其信用损失；针对其他金融资产，综合考虑相关账龄、发生损失情况存在显著差异的不同客户群体类别，将金融工具分为不同组别，在组合基础上采用减值矩阵确定相关金融工具的信用损失，以确保对相

```

## A股原页期间列与原生格形态独立核对

- 开始时间（UTC）：`2026-10-03T05:14:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/pdf-annotation-layout-probe.py`
- 退出码：`0`

```text

 ashare-600036-2024 页 26 宽度 595.2760009765625 头部 招商银行股份有限公司 | 2024年度报告（A股） | 25 | 第三章 管理层讨论与分析 | 3.3 资产负债表分析 | 3.3.1 资产 | 截至报告期末，本集团资产总额121,520.36亿元，较上年末增长10.19%，主要是由于本集团贷款和垫款、债券 | 投资等增长。 | 下表列出截至所示日期本集团资产总额的构成情况。 | 2024年12月31日 | 2023年12月31日 |   |   | （人民币百万元，百分比除外） | 金额 | 占总额 | 百分比% | 金额 | 占总额 | 百分比% |   |   |   |   |   | 贷款和垫款总额 | 6,888,315 | 56.68 | 6,508,865 | 59.02 | 贷款损失准备(1) | (265,365) | (2.18) | (266,805) | (2.42) |   |   |   |   |   | 贷款和垫款净额 | 6,622,950 | 54.50 | 6,242,060 | 56.60 | 投资证券及其他金融资产 | 3,705,919 | 30.50 | 3,209,473 | 29.10 | 现金、贵金属及存放中央银行款项 | 583,202 | 4.80 | 684,821 | 6.21 | 同业往来 | 896,707 | 7.38 | 558,381 | 5.06 | 商誉 | 9,954 | 0.08 | 9,954 | 0.09 | 其他(2) | 333,304 | 2.74 | 323,794 | 2.94 |   |   |   |   |   | 资产总额 | 1
期间原词 [('2024年度报告（A股）', [56.692901611328125, 43.26255416870117, 133.90090942382812, 52.7425537109375]), ('2024年12月31日', [290.2721862792969, 171.3040008544922, 361.7052001953125, 181.968994140625]), ('2023年12月31日', [432.01318359375, 171.57400512695312, 503.4461975097656, 182.02301025390625])]
Consider using the pymupdf_layout package for a greatly improved page layout analysis.

 ashare-000333-2024 页 156 宽度 595.3200073242188 头部 - 155 -  | 美的集团股份有限公司  |   | 合并及公司资产负债表  | 2024 年12 月31 日  | (除特别注明外，金额单位为人民币千元)  |   | 资产  | 附注  | 2024 年  | 2023 年  | 2024 年  | 2023 年  |   | 12 月31 日  | 12 月31 日  | 12 月31 日  | 12 月31 日  |   | 合并  | 合并  | 公司  | 公司  |   |   |   |   |   | 流动资产  |   |   |   |   |   | 货币资金  | 四(1)  | 140,410,308  | 81,673,846  | 18,441,820  | 30,260,602  | 交易性金融资产  | 四(2)  | 6,936,113  | 1,790,588  | 4,524,109  | 299,001  | 衍生金融资产  | 四(3)  | 2,449,535  | 1,278,161  | 208,243  | -  | 应收票据  | 四(4)  | 6,718,575  | 5,521,960  | -  | -  | 应收账款  | 四(5)  | 35,798,974  | 32,884,739  | -  | -  | 应收款项融资  | 四(7)  | 17,646,449  | 13,330,008  | -  | -  | 预付款项  | 四(8)  | 3,686,494  | 3,316,194  | 44,791  | 81,244  | 合同资产  | 四(
期间原词 [('2024', [86.42400360107422, 118.03996276855469, 113.25601196289062, 131.4199676513672]), ('2024', [297.2900085449219, 160.326171875, 319.4908142089844, 171.4315643310547]), ('2023', [359.7099914550781, 160.326171875, 381.9107971191406, 171.4315643310547]), ('2024', [421.989990234375, 160.326171875, 444.1907958984375, 171.4315643310547]), ('2023', [484.4200134277344, 160.326171875, 506.6208190917969, 171.4315643310547])]
原生表 41 6 头行 [['资产', '附注', '2024 年', '2023 年', '2024 年', '2023 年'], ['', '', '12 月31 日', '12 月31 日', '12 月31 日', '12 月31 日'], ['', '', '合并', '合并', '公司', '公司'], ['', '', '', '', '', '']]

 ashare-002594-2024 页 142 宽度 595.2000122070312 头部 比亚迪股份有限公司2024 年年度报告全文  | 142  |   | 二、财务报表  | 财务附注中报表的单位为：千元  | 1、合并资产负债表  | 资产  | 附注七 | 2024 年12 月31 日   | 2023 年12 月31 日  |   |    | （经重述）  |   |    |   | 流动资产  |   |   |   | 货币资金  | 1  |  102,738,734   | 109,094,408  | 交易性金融资产  | 2  |   40,511,496   |   9,542,789  | 衍生金融资产  |   |  35,093   | 19,761  | 买入返售金融资产  |   |  392,472   | -  | 应收账款  | 3  |  62,298,988   | 61,866,019  | 应收款项融资  | 4  |  10,449,966   | 5,564,924  | 预付款项  | 6  |  3,974,023   | 2,215,413  | 其他应收款  | 5  | 3,616,030   | 2,757,912  | 存货  | 7  |  116,036,237   | 87,676,748  | 合同资产  | 8  |  1,410,541   | 2,660,319  | 一年内到期的长期应收款  | 10  |  11,379,480   | 7,508,351  | 其他流动资产  | 9  | 17,729,184   | 13,214,802  | 
期间原词 [('比亚迪股份有限公司2024', [371.7099914550781, 57.90895462036133, 473.20001220703125, 66.90895080566406]), ('2024', [361.8699951171875, 160.40895080566406, 380.04998779296875, 169.40895080566406]), ('2023', [461.1400146484375, 160.40895080566406, 479.32000732421875, 169.40895080566406])]
原生表 57 4 头行 [['产 附', '注七 2024 年', '12 月31 日 2023 年', '12 月31 日'], ['', '', '', ''], ['', '', '', '（经重述）'], ['', '', '', '']]

 ashare-600276-2024 页 144 宽度 595.3200073242188 头部 江苏恒瑞医药股份有限公司2024 年年度报告  | 144 / 249  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：江苏恒瑞医药股份有限公司  | 单位：元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 24,815,905,657.75  | 20,746,104,943.19  | 交易性金融资产  | 七、2  | 273,344,684.37  | 99,049,588.89  | 应收票据  | 七、4  | 149,872,397.37  | 325,831,647.59  | 应收账款  | 七、5  | 4,914,872,611.28  | 5,194,493,562.58  | 应收款项融资  | 七、7  | 1,094,724,979.82  | 614,581,544.25  | 预付款项  | 七、8  | 1,147,239,443.44  | 1,221,081,000.79  | 其他应收款  | 七、9  | 66,413,247.50  | 438,253,339.88  | 存货  | 七、10  | 2,417,118,478.12  | 2,314,026,002.52  | 其他流动资产  | 七、13  | 435,435,740.94  | 33
期间原词 [('江苏恒瑞医药股份有限公司2024', [196.25, 44.22896194458008, 324.7729797363281, 54.2099609375]), ('2024', [241.3699951171875, 117.3089599609375, 262.489990234375, 127.86896514892578]), ('2024', [264.8900146484375, 158.61099243164062, 286.010009765625, 170.30091857910156]), ('2023', [396.6700134277344, 158.61099243164062, 417.7900085449219, 170.30091857910156])]
原生表 90 5 头行 [['', '2024', '年12', '月31 日', ''], ['', '', '', '', ''], ['单位：江苏恒瑞医药股份', '有限公司', '', '', ''], ['', '', '', '单位：', '元 币种：人民']]

 ashare-600031-2024 页 90 宽度 595.3200073242188 头部 三一重工股份有限公司2024 年年度报告  | 90 / 255  |   | 二、 财务报表  | 合并资产负债表  | 2024 年12 月31 日  | 编制单位：三一重工股份有限公司  | 单位：千元  币种：人民币  | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 流动资产：  | 货币资金  | 七、1  | 20,383,175  | 18,071,827  | 结算备付金  |   |   |   | 拆出资金  | 七、2  | 449,311  | 303,286  | 交易性金融资产  | 七、3  | 11,062,402  | 10,848,936  | 衍生金融资产  | 七、4  | 375,720  | 334,063  | 应收票据  | 七、5  | 397,632  | 306,049  | 应收账款  | 七、6  | 25,516,530  | 24,164,729  | 应收款项融资  | 七、8  | 456,501  | 365,819  | 预付款项  | 七、9  | 970,721  | 751,872  | 应收保费  |   |   |   | 应收分保账款  |   |   |   | 应收分保合同准备金  |   |   |   | 其他应收款  | 七、10  | 2,942,754  | 3,010,898  | 其中：应收利息  |   |   |   | 应收股利  |   | 1,048  | 270  | 买入返售金融资产  |   |   |   | 存货  | 
期间原词 [('三一重工股份有限公司2024', [231.2899932861328, 44.10896682739258, 341.8329772949219, 54.0899658203125]), ('2024', [267.4100036621094, 121.62896728515625, 288.5299987792969, 132.18896484375]), ('2024', [307.489990234375, 163.2689208984375, 328.6099853515625, 173.82891845703125]), ('2023', [428.3500061035156, 163.2689208984375, 449.4700012207031, 173.82891845703125])]
原生表 79 4 头行 [['货币资金', '七、1', '20,383,175', '18,071,827'], ['', '', '', ''], ['结算备付金', '', '', ''], ['', '', '', '']]

 ashare-600887-2024 页 87 宽度 595.2999877929688 头部 内蒙古伊利实业集团股份有限公司2024 年年度报告 | 83 / 266 | 二、财务报表 | 合并资产负债表 | 2024 年12 月31 日 | 编制单位：内蒙古伊利实业集团股份有限公司 | 单位：元 | 币种：人民币 | 项目 | 附注 | 2024 年12 月31 日 | 2023 年12 月31 日 | 流动资产： | 货币资金 | 七（1） | 25,404,255,558.60 | 43,371,541,992.39 | 结算备付金 | 拆出资金 | 交易性金融资产 | 七（2） | 6,121,518.30 | 11,457,348.28 | 衍生金融资产 | 七（3） | 528,685.31 | 91,460,984.86 | 应收票据 | 七（4） | 250,855,040.06 | 220,440,098.54 | 应收账款 | 七（5） | 2,878,402,047.44 | 3,084,668,398.14 | 应收款项融资 | 预付款项 | 七（8） | 1,176,127,164.72 | 1,480,054,252.66 | 应收保费 | 应收分保账款 | 应收分保合同准备金 | 其他应收款 | 七（9） | 125,650,067.32 | 194,691,604.87 | 其中：应收利息 | 应收股利 | 6,588,276.76 | 买入返售金融资产 | 存货 | 七（10） | 10,744,674,420.37 | 12,511,775,911.7
期间原词 [('内蒙古伊利实业集团股份有限公司2024', [196.9199981689453, 44.15633010864258, 349.8591003417969, 53.15633010864258]), ('2024', [254.27999877929688, 108.07035827636719, 275.2237854003906, 118.52035522460938]), ('2024', [334.20001220703125, 147.59632873535156, 352.2586364746094, 156.59632873535156]), ('2023', [471.239990234375, 147.59632873535156, 489.2986145019531, 156.59632873535156])]
原生表 93 4 头行 [['货币资金', '七（1）', '25,404,255,558.60', '43,371,541,992.39'], ['', '', '', ''], ['结算备付金', '', '', ''], ['', '', '', '']]

 ashare-601088-2024 页 136 宽度 595.219970703125 头部   | 中国神华能源股份有限公司2024 年度报告  |   |   | 136   |   | 中国神华能源股份有限公司  | 合并资产负债表  | 2024 年12 月31 日  | (金额单位：人民币百万元)  |   |   |   | 附注  | 2024 年  | 12 月31 日  |   | 2023 年  | 12 月31 日  |   |   |   |   |   | 流动资产  |   |   |   |   | 货币资金  | 五、1  | 142,415  |   | 149,986  | 其中：存放财务公司款项  |   | 74,919  |   | 74,466  | 交易性金融资产  | 五、2  | 17,302  |   | -*  | 应收票据  | 五、3  | 3,036  |   | 7,983  | 应收账款  | 五、4  | 12,466  |   | 11,875  | 应收款项融资  |   | 1,174  |   | 254  | 预付款项  | 五、5  | 6,232  |   | 5,999  | 其他应收款  | 五、6  | 2,378  |   | 2,731  | 存货  | 五、7  | 12,482  |   | 12,846  | 其他流动资产  | 五、8  | 7,640  |   | 7,277  |   |   |   |   |   | 流动资产合计  |   | 205,125  |   | 198,951  |   |   |   |   |   | 非流动资产  |   |   |   |   | 长期股权投资  | 五、9  | 59,840  |   | 55,571  | 其他权益工具投资
期间原词 [('中国神华能源股份有限公司2024', [223.19998168945312, 50.48069381713867, 351.4202880859375, 60.443695068359375]), ('2024', [261.539794921875, 112.4955062866211, 283.5294494628906, 124.6503677368164]), ('2024', [390.05999755859375, 166.31649780273438, 412.0496520996094, 178.47134399414062]), ('2023', [496.3799133300781, 166.31649780273438, 518.3695678710938, 178.47134399414062])]
原生表 34 4 头行 [['', '', '2024 年', '2023 年'], ['', '附注 12', '月31 日 12', '月31 日'], ['', '', '', ''], ['资产', '', '', '']]

```

## A股补充原页期间、合并利润与币种依据

- 开始时间（UTC）：`2026-10-03T05:15:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/pdf-extra-proof-probe.py`
- 退出码：`0`

```text

 ashare-600036-2024
合并利润原页 138 头部 招商银行股份有限公司 | 2024年度报告（A股） | 137 | 第八章 财务报告 | 合并利润表 | 2024年12月31日止年度 | 单位：人民币百万元 | 项目 | 附注 | 2024年 | 2023年 |   |   |   |   | 营业收入 | 利息收入 | 42 | 374,271 | 375,610 | 利息支出 | 43 | (162,994) | (160,941) |   |   |   |   | 净利息收入 | 211,277 | 214,669 | 手续费及佣金收入 | 44 | 81,040 | 92,834 | 手续费及佣金支出 | (8,946) | (8,726) |   |   |   |   | 净手续费及佣金收入 | 72,094 | 84,108 | 投资收益 | 45 | 29,880 | 22,176 | 其中：对合营企业的投资收益 | 14 | 1,713 | 1,860 |    对联营企业的投资收益 | 14 | 919 | 616 |    以摊余成本计量的金融资产终止确认产生的损益 | 4,045 | 967 | 公允价值变动收益 | 46 | 6,085 | 1,846 | 汇兑净收益 | 4,026 | 4,132 | 其他业务收入 | 47 | 14,126 | 12,192 |   |   |   |   | 其他净收入小计 | 54,117 | 40,346 |   |   |   |   | 营业收入合计 | 337,488 | 339,123 | 营业支出 | 税金及附加 | 48 | (2,950) | (2,963) | 业务及管理费 | 49 | (107,616

 ashare-000333-2024

 ashare-002594-2024
合并利润原页 145 头部 比亚迪股份有限公司2024 年年度报告全文  | 145  |   | 2、合并利润表  | 附注七  | 2024 年  | 2023 年  |   |   | （经重述）  |   |   |   | 一、  | 营业收入  | 44  | 777,102,455  | 602,315,354  | 减：营业成本  | 44  | 626,046,616  |  490,398,945  | 税金及附加  | 45  |  14,752,402   |  10,349,628  | 销售费用  | 46  |  24,085,317   |  15,370,800  | 管理费用  | 47  |  18,644,661   | 13,461,708  | 研发费用  | 48  |  53,194,745   |  39,574,945  | 财务费用  | 49  |  1,216,206  | (1,474,894 ) | 其中：利息费用  | 49  | 2,093,781 | 1,827,605  | 利息收入  | 49  |  2,483,756  | 2,796,195  | 加：其他收益  | 50  |  14,051,650  |  5,253,459  | 投资收益  | 51  |  2,291,475  |  1,635,141  | 其中：对联营企业和合营企业的投资收益  |   |  1,468,954  |  1,277,455  | 以摊余成本计量的金融资产终止确认损 | 失  |   |  (7,
原文币种依据 158 计年度采用公历年度，即每年自1月1日起至12月31日止。3、记账本位币本公司记账本位币和编制本财务报表所采用的货币均为人民币，除有特别说明外，均以人民币千元为单位表示。本集团下属子公司、合营企业及联营企业，根据其经营所处的主要经济环境自行决定其记账本位币，编制本财务报表时折算为人民币。4、重要性标准确定方法和选择依据重要性标准应收款项坏账准备收回或转回金额重要的单项收回或转回金额占各类应收款项坏账准备总额的10%以上且金额大于3亿重要的应收款项实际核销单项核销金额占应收款项坏账准备总额的10%以上且金额大于3亿账龄超过1年且金额重要的预付款项单项账龄超过1年的预付款项占预付款项总额的10%以上且金额大于3亿合同资产账面价值发生重大变动合同资产账面价值变动金额占合同资产总额的30%以上合同资产减值准备收回或转回金额重要的单项收回或转回金额占合同资产减值

 ashare-600276-2024

 ashare-600031-2024

 ashare-600887-2024
合并利润原页 91 头部 内蒙古伊利实业集团股份有限公司2024 年年度报告 | 87 / 266 | 合并利润表 | 2024 年1—12 月 | 单位：元 | 币种：人民币 | 项目 | 附注 | 2024 年度 | 2023 年度 | 一、营业总收入 | 115,779,554,649.30 | 126,179,458,590.36 | 其中：营业收入 | 七（61） | 115,393,310,976.69 | 125,758,168,916.51 | 利息收入 | 七（62） | 386,243,672.61 | 421,289,673.85 | 已赚保费 | 手续费及佣金收入 | 二、营业总成本 | 103,757,353,568.84 | 113,944,277,809.29 | 其中：营业成本 | 七（61） | 76,298,833,033.93 | 84,788,592,077.34 | 利息支出 | 手续费及佣金支出 | 退保金 | 赔付支出净额 | 提取保险责任准备金净额 | 保单红利支出 | 分保费用 | 税金及附加 | 七（63） | 732,777,483.69 | 732,659,573.36 | 销售费用 | 七（64） | 21,982,305,923.27 | 22,571,509,868.48 | 管理费用 | 七（65） | 4,465,110,012.57 | 5,154,218,306.42 | 研发费用 | 七（66） | 869,976,531.80 | 850,

 ashare-601088-2024
合并利润原页 142 头部   | 中国神华能源股份有限公司2024 年度报告  |   |   | 142   |   | 中国神华能源股份有限公司  | 合并利润表  | 2024 年度  | (金额单位：人民币百万元)  |   |   | 附注  | 2024 年度  |   | 2023 年度  |   |   |   |   |   | 一、营业收入  | 五、35  | 338,375  |   | 343,074  | 减：营业成本  | 五、35  | 223,192  |   | 219,922  | 税金及附加  | 五、36  | 17,784  |   | 18,385  | 销售费用  | 五、37  | 491  |   | 425  | 管理费用  | 五、38  | 10,340  |   | 9,812  | 研发费用  |  六、1  | 2,727  |   | 3,007  | 财务费用  | 五、39  | 129  |   | 501  | 其中：利息费用  |   | 2,700  |   | 2,858  | 利息收入  |   | 2,750  |   | 2,616  | 加：其他收益  | 五、40  | 333  |   | 423  | 投资收益 (损失以“-”号填列)  | 五、41  | 4,871  |   | 3,815  | 其中：对联营企业的投资收益  |   | 4,344  |   | 3,565  | 公允价值变动损益  | (损失以“-”号填列)  |   | 2  |   | -*  | 信用减值损失 (损失以“-”号填列)  | 五、42  | (128)  |   | (285)  | 

```

## A股首项金额原词与原生格几何

- 开始时间（UTC）：`2026-10-03T05:17:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/pdf-native-geometry-probe.py`
- 退出码：`0`

```text

 600036 134
原始年度词 [('2024年', [431.57891845703125, 131.0790252685547, 462.0439147949219, 141.7440185546875]), ('2023年', [502.45391845703125, 131.34902954101562, 532.9189453125, 141.79803466796875])]
首项原文词 [('固定资产', [56.67510986328125, 386.5431213378906, 93.43110656738281, 395.5431213378906]), ('无形资产', [56.68414306640625, 428.55511474609375, 93.44013977050781, 437.55511474609375])]
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
lines 原生表数 0
text 原生表数 1

 000333 156
原始年度词 [('2024', [297.2900085449219, 160.326171875, 319.4908142089844, 171.4315643310547]), ('2023', [359.7099914550781, 160.326171875, 381.9107971191406, 171.4315643310547]), ('2024', [421.989990234375, 160.326171875, 444.1907958984375, 171.4315643310547]), ('2023', [484.4200134277344, 160.326171875, 506.6208190917969, 171.4315643310547])]
首项原文词 [('货币资金', [96.38400268554688, 224.62435913085938, 136.2239990234375, 234.5843505859375]), ('存货', [96.38400268554688, 354.2543640136719, 116.30400085449219, 364.21435546875]), ('固定资产', [96.38400268554688, 522.8743286132812, 136.2239990234375, 532.8343505859375]), ('无形资产', [96.38400268554688, 561.7543334960938, 136.2239990234375, 571.71435546875])]
lines 原生表数 0
text 原生表数 1
原格 6 ['货币资金', '四(1)', '140,410,308', '81,673,846', '18,441,820', '30,260,602'] 框 [(96.38400268554688, 225.16010284423828, 211.00999450683594, 236.73797225952148), (211.00999450683594, 225.16010284423828, 276.04998779296875, 236.73797225952148), (276.04998779296875, 225.16010284423828, 338.4700012207031, 236.73797225952148), (338.4700012207031, 225.16010284423828, 400.75, 236.73797225952148), (400.75, 225.16010284423828, 463.17999267578125, 236.73797225952148), (463.17999267578125, 225.16010284423828, 518.816650390625, 236.73797225952148)]

 002594 142
原始年度词 [('比亚迪股份有限公司2024', [371.7099914550781, 57.90895462036133, 473.20001220703125, 66.90895080566406]), ('2024', [361.8699951171875, 160.40895080566406, 380.04998779296875, 169.40895080566406]), ('2023', [461.1400146484375, 160.40895080566406, 479.32000732421875, 169.40895080566406])]
首项原文词 [('货币资金', [65.90399932861328, 209.2489776611328, 101.90399932861328, 218.2489776611328]), ('存货', [65.90399932861328, 305.8789978027344, 83.90399932861328, 314.8789978027344]), ('固定资产', [65.90399932861328, 463.8190002441406, 101.90399932861328, 472.8190002441406]), ('无形资产', [65.90399932861328, 500.0589904785156, 101.90399932861328, 509.0589904785156])]
lines 原生表数 0
text 原生表数 1
原格 6 ['货币资金', '1', '102,738,734', '109,094,408'] 框 [(65.90399932861328, 209.2489776611328, 321.7900085449219, 219.7489776611328), (321.7900085449219, 209.2489776611328, 386.9800109863281, 219.7489776611328), (386.9800109863281, 209.2489776611328, 486.2200012207031, 219.7489776611328), (486.2200012207031, 209.2489776611328, 535.9199829101562, 219.7489776611328)]

 600276 144
原始年度词 [('2023', [396.6700134277344, 158.61099243164062, 417.7900085449219, 170.30091857910156])]
首项原文词 [('货币资金', [80.18399810791016, 187.74896240234375, 122.30783081054688, 198.3089599609375]), ('存货', [80.18399810791016, 288.33892822265625, 101.30399322509766, 298.89892578125]), ('固定资产', [80.18399810791016, 374.4989318847656, 122.30783081054688, 385.0589294433594]), ('无形资产', [80.18399810791016, 417.5789489746094, 122.30783081054688, 428.1389465332031])]
lines 原生表数 1
原格 2 ['货币资金', '七、1', '24,815,905,657.75', '20,746,104,943.19'] 框 [(64.21562691622002, 185.77996826171875, 192.97998809814453, 200.17999267578125), (192.97998809814453, 185.77996826171875, 241.1300048828125, 200.17999267578125), (241.1300048828125, 185.77996826171875, 375.7899932861328, 200.17999267578125), (375.7899932861328, 185.77996826171875, 504.7083690554597, 200.17999267578125)]
text 原生表数 1
原格 9 ['货币资金', '七、1', '', '24,815,905,657.75', '20,746,104,943.19'] 框 [(80.18399810791016, 187.74896240234375, 198.41000366210938, 198.8804931640625), (198.41000366210938, 187.74896240234375, 264.7699890136719, 198.8804931640625), (264.7699890136719, 187.74896240234375, 291.5299987792969, 198.8804931640625), (291.5299987792969, 187.74896240234375, 420.42999267578125, 198.8804931640625), (420.42999267578125, 187.74896240234375, 499.2815856933594, 198.8804931640625)]

 600031 90
原始年度词 [('2024', [307.489990234375, 163.2689208984375, 328.6099853515625, 173.82891845703125]), ('2023', [428.3500061035156, 163.2689208984375, 449.4700012207031, 173.82891845703125])]
首项原文词 [('货币资金', [106.22000122070312, 191.94891357421875, 148.3438262939453, 202.5089111328125]), ('存货', [106.22000122070312, 421.89892578125, 127.33999633789062, 432.45892333984375]), ('固定资产', [106.22000122070312, 651.7489013671875, 148.3438262939453, 662.3088989257812]), ('无形资产', [106.22000122070312, 723.62890625, 148.3438262939453, 734.1889038085938])]
lines 原生表数 1
原格 2 ['货币资金', '七、1', '20,383,175', '18,071,827'] 框 [(90.25562783174736, 190.0999755859375, 233.80999755859375, 204.3800048828125), (233.80999755859375, 190.0999755859375, 289.00999450683594, 204.3800048828125), (289.00999450683594, 190.0999755859375, 413.22999572753906, 204.3800048828125), (413.22999572753906, 190.0999755859375, 530.7483932140261, 204.3800048828125)]
text 原生表数 1
原格 0 ['货币资金', '七、1', '20,383,175', '18,071,827'] 框 [(106.22000122070312, 191.94891357421875, 239.2100067138672, 202.5089111328125), (239.2100067138672, 191.94891357421875, 350.1099853515625, 202.5089111328125), (350.1099853515625, 191.94891357421875, 472.6600036621094, 202.5089111328125), (472.6600036621094, 191.94891357421875, 525.3439331054688, 202.5089111328125)]

 600887 87
原始年度词 [('2024', [334.20001220703125, 147.59632873535156, 352.2586364746094, 156.59632873535156]), ('2023', [471.239990234375, 147.59632873535156, 489.2986145019531, 156.59632873535156])]
首项原文词 [('货币资金', [53.880001068115234, 172.91632080078125, 89.8800048828125, 181.91632080078125]), ('存货', [53.880001068115234, 375.3563232421875, 71.8800048828125, 384.3563232421875]), ('固定资产', [53.880001068115234, 577.6753540039062, 89.8800048828125, 586.6753540039062]), ('无形资产', [53.880001068115234, 640.9163818359375, 89.8800048828125, 649.9163818359375])]
lines 原生表数 1
原格 2 ['货币资金', '七（1）', '25,404,255,558.60', '43,371,541,992.39'] 框 [(39.31999969482422, 171.05999755859375, 247.75, 183.7100067138672), (247.75, 171.05999755859375, 303.70001220703125, 183.7100067138672), (303.70001220703125, 171.05999755859375, 439.3500061035156, 183.7100067138672), (439.3500061035156, 171.05999755859375, 555.9299926757812, 183.7100067138672)]
text 原生表数 1
原格 0 ['货币资金', '七（1）', '25,404,255,558.60', '43,371,541,992.39'] 框 [(53.880001068115234, 172.91632080078125, 253.1999969482422, 181.91632080078125), (253.1999969482422, 172.91632080078125, 352.9200134277344, 181.91632080078125), (352.9200134277344, 172.91632080078125, 469.3190002441406, 181.91632080078125), (469.3190002441406, 172.91632080078125, 550.2559814453125, 181.91632080078125)]

 601088 136
原始年度词 [('2024', [390.05999755859375, 166.31649780273438, 412.0496520996094, 178.47134399414062]), ('2023', [496.3799133300781, 166.31649780273438, 518.3695678710938, 178.47134399414062])]
首项原文词 [('货币资金', [101.45999908447266, 214.05844116210938, 145.37998962402344, 225.03843688964844]), ('存货', [101.45999908447266, 328.1784362792969, 123.41999816894531, 339.1584167480469]), ('固定资产', [101.45999908447266, 439.35845947265625, 145.37998962402344, 450.33843994140625]), ('无形资产', [101.45999908447266, 482.1983337402344, 145.37998962402344, 493.1783142089844])]
lines 原生表数 0
text 原生表数 1
原格 5 ['货币资金', '五、1', '142,415', '149,986'] 框 [(101.45999908447266, 214.75030517578125, 296.0400085449219, 227.5312271118164), (296.0400085449219, 214.75030517578125, 389.5199890136719, 227.5312271118164), (389.5199890136719, 214.75030517578125, 495.8399963378906, 227.5312271118164), (495.8399963378906, 214.75030517578125, 531.6343383789062, 227.5312271118164)]

```

## 七份 A股新核心原页候审标注 v1

- 开始时间（UTC）：`2026-10-03T05:20:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_pdf_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --out-dir backend/var/p2-data/core-pdf-labels-v1`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
ashare-600036-2024 原页 134 累计独立身份 18
ashare-600036-2024 原页 138 累计独立身份 32
ashare-000333-2024 原页 156 累计独立身份 22
ashare-002594-2024 原页 142 累计独立身份 22
ashare-600276-2024 原页 144 累计独立身份 30
ashare-600031-2024 原页 90 累计独立身份 18
ashare-600887-2024 原页 87 累计独立身份 24
ashare-601088-2024 原页 136 累计独立身份 20
{"facts": 168, "per_document": {"ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 18, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "diagnostics": 2}

```

## SEC 候审表来源与实际发生额期间审阅

- 开始时间（UTC）：`2026-10-03T05:22:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json; from pathlib import Path; d=json.loads(Path('"'"'backend/var/p2-data/core-sec-labels-v1/sec-labels.json'"'"').read_bytes()); print([(p['"'"'case_id'"'"'],p['"'"'source'"'"']['"'"'table_ordinal'"'"'],p['"'"'period'"'"'],p['"'"'row_text'"'"'][:180]) for p in d['"'"'original_proofs'"'"'] if p['"'"'case_id'"'"'].startswith('"'"'tsla'"'"') and p['"'"'source'"'"']['"'"'table_ordinal'"'"']==39])'`
- 退出码：`0`

```text
[('tsla-2024-income_tax_expense-2024-03-31', 39, {'period_type': 'duration', 'period_start': '2024-01-01', 'period_end': '2024-03-31'}, 'Before adoption$409\xa0$393\xa0$601'), ('tsla-2024-income_tax_expense-2024-06-30', 39, {'period_type': 'duration', 'period_start': '2024-04-01', 'period_end': '2024-06-30'}, 'Before adoption$409\xa0$393\xa0$601'), ('tsla-2024-income_tax_expense-2024-09-30', 39, {'period_type': 'duration', 'period_start': '2024-07-01', 'period_end': '2024-09-30'}, 'Before adoption$409\xa0$393\xa0$601'), ('tsla-2024-basic_eps-2024-03-31', 39, {'period_type': 'duration', 'period_start': '2024-01-01', 'period_end': '2024-03-31'}, 'Before adoption$0.37\xa0$0.46\xa0$0.68'), ('tsla-2024-basic_eps-2024-06-30', 39, {'period_type': 'duration', 'period_start': '2024-04-01', 'period_end': '2024-06-30'}, 'Before adoption$0.37\xa0$0.46\xa0$0.68'), ('tsla-2024-basic_eps-2024-09-30', 39, {'period_type': 'duration', 'period_start': '2024-07-01', 'period_end': '2024-09-30'}, 'Before adoption$0.37\xa0$0.46\xa0$0.68'), ('tsla-2024-diluted_eps-2024-03-31', 39, {'period_type': 'duration', 'period_start': '2024-01-01', 'period_end': '2024-03-31'}, 'Before adoption$0.34\xa0$0.42\xa0$0.62'), ('tsla-2024-diluted_eps-2024-06-30', 39, {'period_type': 'duration', 'period_start': '2024-04-01', 'period_end': '2024-06-30'}, 'Before adoption$0.34\xa0$0.42\xa0$0.62'), ('tsla-2024-diluted_eps-2024-09-30', 39, {'period_type': 'duration', 'period_start': '2024-07-01', 'period_end': '2024-09-30'}, 'Before adoption$0.34\xa0$0.42\xa0$0.62')]

```

## 三一重工补足原页事实与标注诊断核对

- 开始时间（UTC）：`2026-10-03T05:24:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json; from pathlib import Path; import pymupdf; r=json.loads(Path('"'"'backend/tests/fixtures/p2/p2-core-roster-v1.json'"'"').read_bytes()); d=next(d for d in r['"'"'documents'"'"'] if d['"'"'entity_key'"'"']=='"'"'sh600031'"'"'); p=pymupdf.open(d['"'"'artifact'"'"']['"'"'path'"'"']); print([(i+1,p[i].get_text()[:600].replace(chr(10),'"'"' | '"'"')) for i in range(90,110) if '"'"'合并利润表'"'"' in p[i].get_text().replace('"'"' '"'"','"'"''"'"')]); print(json.loads(Path('"'"'backend/var/p2-data/core-pdf-labels-v1/pdf-labels.json'"'"').read_bytes())['"'"'diagnostics'"'"'])'`
- 退出码：`0`

```text
[(94, '三一重工股份有限公司2024 年年度报告  | 94 / 255  |   | 项目  | 附注  | 2024 年12 月31 日  | 2023 年12 月31 日  | 预计负债  |   | 273,414  | 336,143  | 递延收益  |   | 4,505  | 5,855  | 递延所得税负债  |   |   |   | 其他非流动负债  |   |   |   | 非流动负债合计  |   | 5,359,541  | 10,025,404  | 负债合计  |   | 24,654,527  | 27,619,436  | 所有者权益（或股东权益）：  | 实收资本（或股本）  |   | 8,474,978  | 8,485,740  | 其他权益工具  |   |   |   | 其中：优先股  |   |   |   | 永续债  |   |   |   | 资本公积  |   | 6,151,372  | 6,227,277  | 减：库存股  |   | 142,628  | 215,654  | 其他综合收益  |   | 54,251  | 298,781  | 专项储备  |   |   |   | 盈余公积  |   | 3,908,775  | 3,463,885  | 未分配利润  |   | 4,261,608  | 1,882,714  | 所有者权益（或股东权 | 益）合计  |   | 22,708,356  | 20,142,743  | 负债和所有者权益 | （或股东权益）总计  |   | 47,362,883  | 47,762,179  | 公司负责人：向文波主管会计工作负责人：刘华会计机构负责人：蔡盛林  |   |   | 合并利润表  | 20')]
[{'document_id': 'ashare-600887-2024', 'page': 87, 'table_ordinal': 149, 'strategy': 'lines', 'row': 20, 'label': '合同资产', 'reason': '两个独立金额原词/格框不足'}, {'document_id': 'ashare-600887-2024', 'page': 87, 'table_ordinal': 150, 'strategy': 'text', 'row': 36, 'label': '合同资产', 'reason': '两个独立金额原词/格框不足'}]

```

## 三一同页母公司续表与合并利润表边界核对

- 开始时间（UTC）：`2026-10-03T05:25:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json; from pathlib import Path; import pymupdf; r=json.loads(Path('"'"'backend/tests/fixtures/p2/p2-core-roster-v1.json'"'"').read_bytes()); d=next(d for d in r['"'"'documents'"'"'] if d['"'"'entity_key'"'"']=='"'"'sh600031'"'"'); p=pymupdf.open(d['"'"'artifact'"'"']['"'"'path'"'"']); page=p[93]; print(page.get_text()[-1050:]); print([(w[4],list(w[:4])) for w in page.get_text('"'"'words'"'"') if w[1]>590]); print([(list(t.bbox),t.extract()[-6:]) for t in page.find_tables(strategy='"'"'lines'"'"').tables])'`
- 退出码：`0`

```text
36,143 
递延收益 
 
4,505 
5,855 
递延所得税负债 
 
 
 
其他非流动负债 
 
 
 
非流动负债合计 
 
5,359,541 
10,025,404 
负债合计 
 
24,654,527 
27,619,436 
所有者权益（或股东权益）： 
实收资本（或股本） 
 
8,474,978 
8,485,740 
其他权益工具 
 
 
 
其中：优先股 
 
 
 
永续债 
 
 
 
资本公积 
 
6,151,372 
6,227,277 
减：库存股 
 
142,628 
215,654 
其他综合收益 
 
54,251 
298,781 
专项储备 
 
 
 
盈余公积 
 
3,908,775 
3,463,885 
未分配利润 
 
4,261,608 
1,882,714 
所有者权益（或股东权
益）合计 
 
22,708,356 
20,142,743 
负债和所有者权益
（或股东权益）总计 
 
47,362,883 
47,762,179 
公司负责人：向文波主管会计工作负责人：刘华会计机构负责人：蔡盛林 
 
 
合并利润表 
2024 年1—12 月 
单位：千元  币种：人民币 
项目 
附注 
2024 年度 
2023 年度 
一、营业总收入 
 
78,383,379 
74,018,936 
其中：营业收入 
七、54 
77,773,391 
73,221,725 
利息收入 
 
609,988 
797,211 
已赚保费 
 
 
 
手续费及佣金收入 
 
 
 
二、营业总成本 
 
71,954,609 
68,020,998 
其中：营业成本 
七、54 
57,216,959 
54,051,053 
利息支出 
 
256,435 
377,252 
手续费及佣金支出 
 
6,996 
14,421 
退保金 
 
 
 
赔付支出净额 
 
 
 
提取保险责任准备金净额 
 
 
 
保单红利支出 
 
 
 
分保费用 
 
 
 
税金及附加 
七、55 
431,159 
423,706 
销售费用 
七、56 
5,464,214 
5,101,926 
管理费用 
七、57 
2,996,449 
2,650,981 
研发费用 
七、58 
5,380,621 
5,864,595 
财务费用 
七、59 
201,776 
-462,936 

[('94', [295.489990234375, 772.14599609375, 304.61297607421875, 781.14599609375]), ('/', [306.6499938964844, 772.14599609375, 310.1239929199219, 781.14599609375]), ('255', [312.1700134277344, 772.14599609375, 325.8529968261719, 781.14599609375]), ('利息支出', [127.0999984741211, 598.0789184570312, 169.2238311767578, 608.638916015625]), ('256,435', [402.07000732421875, 598.0789184570312, 438.9138488769531, 608.638916015625]), ('377,252', [489.2200012207031, 598.0789184570312, 526.0639038085938, 608.638916015625]), ('手续费及佣金支出', [127.0999984741211, 612.2389526367188, 211.2314910888672, 622.7989501953125]), ('6,996', [412.510009765625, 612.2389526367188, 438.9100036621094, 622.7989501953125]), ('14,421', [494.3800048828125, 612.2389526367188, 526.06005859375, 622.7989501953125]), ('退保金', [127.0999984741211, 626.3089599609375, 158.77999877929688, 636.8689575195312]), ('赔付支出净额', [127.0999984741211, 640.4689331054688, 190.2276611328125, 651.0289306640625]), ('提取保险责任准备金净额', [127.0999984741211, 654.62890625, 242.79531860351562, 665.1889038085938]), ('保单红利支出', [127.0999984741211, 668.6689453125, 190.2276611328125, 679.2289428710938]), ('分保费用', [127.0999984741211, 682.8289184570312, 169.2238311767578, 693.388916015625]), ('税金及附加', [127.0999984741211, 696.9889526367188, 179.78382873535156, 707.5489501953125]), ('七、55', [315.07000732421875, 696.9889526367188, 346.75, 707.5489501953125]), ('431,159', [402.07000732421875, 696.9889526367188, 438.9138488769531, 707.5489501953125]), ('423,706', [489.2200012207031, 696.9889526367188, 526.0639038085938, 707.5489501953125]), ('销售费用', [127.0999984741211, 711.0289306640625, 169.2238311767578, 721.5889282226562]), ('七、56', [315.07000732421875, 711.0289306640625, 346.75, 721.5889282226562]), ('5,464,214', [391.510009765625, 711.0289306640625, 438.9138488769531, 721.5889282226562]), ('5,101,926', [478.6600036621094, 711.0289306640625, 526.0639038085938, 721.5889282226562]), ('管理费用', [127.0999984741211, 725.18896484375, 169.2238311767578, 735.7489624023438]), ('七、57', [315.07000732421875, 725.18896484375, 346.75, 735.7489624023438]), ('2,996,449', [391.510009765625, 725.18896484375, 438.9138488769531, 735.7489624023438]), ('2,650,981', [478.6600036621094, 725.18896484375, 526.0639038085938, 735.7489624023438]), ('研发费用', [127.0999984741211, 739.2249145507812, 169.2238311767578, 749.784912109375]), ('七、58', [315.07000732421875, 739.2249145507812, 346.75, 749.784912109375]), ('5,380,621', [391.510009765625, 739.2249145507812, 438.9138488769531, 749.784912109375]), ('5,864,595', [478.6600036621094, 739.2249145507812, 526.0639038085938, 749.784912109375]), ('财务费用', [127.0999984741211, 753.3849487304688, 169.2238311767578, 763.9449462890625]), ('七、59', [315.07000732421875, 753.3849487304688, 346.75, 763.9449462890625]), ('201,776', [402.07000732421875, 753.3849487304688, 438.9138488769531, 763.9449462890625]), ('-462,936', [483.94000244140625, 753.3849487304688, 526.0639038085938, 763.9449462890625])]
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
[([90.18971470424107, 76.48800048828124, 531.0542791457403, 391.3219848632813], [['其他综合收益', '', '54,251', '298,781'], ['专项储备', '', '', ''], ['盈余公积', '', '3,908,775', '3,463,885'], ['未分配利润', '', '4,261,608', '1,882,714'], ['所有者权益（或股东权\n益）合计', '', '22,708,356', '20,142,743'], ['负债和所有者权益\n（或股东权益）总计', '', '47,362,883', '47,762,179']]), ([90.18971470424107, 483.3819946289062, 531.0542791457403, 765.8639526367188], [['分保费用', '', '', ''], ['税金及附加', '七、55', '431,159', '423,706'], ['销售费用', '七、56', '5,464,214', '5,101,926'], ['管理费用', '七、57', '2,996,449', '2,650,981'], ['研发费用', '七、58', '5,380,621', '5,864,595'], ['财务费用', '七、59', '201,776', '-462,936']])]

```

## 固定 SEC 年度主表并核对跨格括号 v2

- 开始时间（UTC）：`2026-10-03T05:25:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_sec_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --references-from backend/var/p2-data/core-sec-labels-v1/sec-labels.json --out-dir backend/var/p2-data/core-sec-labels-v2`
- 退出码：`0`

```text
aapl-2025 独立原文事实 47 诊断 0 官方缓存 3789099
msft-2025 独立原文事实 53 诊断 0 官方缓存 4881196
jpm-2025 独立原文事实 30 诊断 0 官方缓存 7973442
tsla-2024 独立原文事实 49 诊断 0 官方缓存 3641344
amzn-2025 独立原文事实 44 诊断 3 官方缓存 4478611
gs-2025 独立原文事实 32 诊断 0 官方缓存 5999749
meta-2024 独立原文事实 46 诊断 0 官方缓存 2746680
wmt-2025 独立原文事实 51 诊断 0 官方缓存 3770257
pg-2024 独立原文事实 51 诊断 0 官方缓存 3911151
pep-2024 独立原文事实 42 诊断 0 官方缓存 4932092
{"documents": 10, "facts": 445, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42}, "diagnostics": 3}
SEC候审包： C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\core-sec-labels-v2\sec-labels.json

```

## 新标注工具 Ruff 初验

- 开始时间（UTC）：`2026-10-03T05:26:39+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check ../scripts/p2_original_html.py ../scripts/p2_annotate_sec_core.py ../scripts/p2_annotate_pdf_core.py`
- 退出码：`1`

```text
E501 Line too long (101 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:35:86
   |
33 |     "流动资产合计":"total_current_assets", "固定资产":"property_plant_equipment",
34 |     "无形资产":"intangible_assets", "商誉":"goodwill", "递延所得税资产":"deferred_tax_assets",
35 |     "非流动资产合计":"total_noncurrent_assets", "资产总计":"total_assets", "资产合计":"total_assets",
   |                                                                                                     ^
36 |     "合同资产":"contract_assets", "其他资产":"other_assets", "贷款和垫款":"total_loans",
37 |     "客户存款":"deposits", "短期借款":"short_term_borrowings", "应付账款":"accounts_payable",
   |

E701 Multiple statements on one line (colon)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:70:40
   |
68 |                 if stock == "600031" and page_no == 94:
69 |                     titles = [w for w in words if w[4] == "合并利润表"]
70 |                     if len(titles) != 1:raise ValueError("同页合并利润表标题不唯一")
   |                                        ^
71 |                     scope_y = titles[0][1]
72 |                 if "合并" not in text or "2024" not in text or "2023" not in text:
   |

E501 Line too long (109 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:74:83
   |
72 |                 if "合并" not in text or "2024" not in text or "2023" not in text:
73 |                     raise ValueError("声明原页缺少合并报表/双年度依据")
74 |                 if stock == "000333" and not ("合并及公司资产负债表" in text and "合并合并公司公司" in text):
   |                                                                                                     ^^^^^^^^^
75 |                     raise ValueError("美的并列主体列不能确认为前两列合并、后两列公司")
76 |                 if stock != "002594" and "人民币" not in text:
   |

E701 Multiple statements on one line (colon)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:85:29
   |
83 |                 pairs = [(a,b) for a in years if "2024" in a[4] for b in years if "2023" in b[4]
84 |                          and a[0] < b[0] and abs(a[1]-b[1]) < 4]
85 |                 if not pairs:raise ValueError("原页双年度列不唯一或无法确认")
   |                             ^
86 |                 current, previous = min(pairs,key=lambda pair:pair[0][0])
87 |                 numeric_left = current[0] - 20
   |

E701 Multiple statements on one line (colon)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:94:44
   |
92 |                     table_ordinal = ordinal
93 |                     ordinal += 1
94 |                     if page_no not in pages:continue
   |                                            ^
95 |                     grid = table.extract()
96 |                     for row_index, row in enumerate(grid):
   |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:99:47
    |
 97 |                         label = compact(row[0] or "") if row else ""
 98 |                         metric_code = LABELS.get(label)
 99 |                         if metric_code is None:continue
    |                                               ^
100 |                         metric = by_code(metric_code)
101 |                         if metric is None:raise ValueError("人工行名映射引用未知指标")
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:101:42
    |
 99 | …     if metric_code is None:continue
100 | …     metric = by_code(metric_code)
101 | …     if metric is None:raise ValueError("人工行名映射引用未知指标")
    |                        ^
102 | …     if scope_y and metric.statement.value != "income_statement":continue
103 | …     if scope_y and table.rows[row_index].cells[0] is not None and table.rows[row_index].cells[0][1] < scope_y:continue
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:102:84
    |
100 | …     metric = by_code(metric_code)
101 | …     if metric is None:raise ValueError("人工行名映射引用未知指标")
102 | …     if scope_y and metric.statement.value != "income_statement":continue
    |                                                                  ^
103 | …     if scope_y and table.rows[row_index].cells[0] is not None and table.rows[row_index].cells[0][1] < scope_y:continue
104 | …     native_cells = []
    |

E501 Line too long (138 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:103:101
    |
101 | …     if metric is None:raise ValueError("人工行名映射引用未知指标")
102 | …     if scope_y and metric.statement.value != "income_statement":continue
103 | …     if scope_y and table.rows[row_index].cells[0] is not None and table.rows[row_index].cells[0][1] < scope_y:continue
    |                                                                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
104 | …     native_cells = []
105 | …     for col, bbox in enumerate(table.rows[row_index].cells):
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:103:130
    |
101 | …     if metric is None:raise ValueError("人工行名映射引用未知指标")
102 | …     if scope_y and metric.statement.value != "income_statement":continue
103 | …     if scope_y and table.rows[row_index].cells[0] is not None and table.rows[row_index].cells[0][1] < scope_y:continue
    |                                                                                                                ^
104 | …     native_cells = []
105 | …     for col, bbox in enumerate(table.rows[row_index].cells):
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:106:56
    |
104 |                         native_cells = []
105 |                         for col, bbox in enumerate(table.rows[row_index].cells):
106 |                             if bbox is None or col == 0:continue
    |                                                        ^
107 |                             try:
108 |                                 raw_number = cell_text(words, list(bbox))
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:110:57
    |
108 | …                         raw_number = cell_text(words, list(bbox))
109 | …                         center = (bbox[0]+bbox[2])/2
110 | …                         if center < numeric_left:continue
    |                                                   ^
111 | …                         native_cells.append((center,col,list(bbox),raw_number))
112 | …                     except ValueError:
    |

E501 Line too long (110 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:121:101
    |
119 |                             continue
120 |                         # 金额列的顺序由原页年度头和美的合并/公司头独立确认；不按期望数值寻找格。
121 |                         for year, (_, col, box, raw_number) in zip((2024,2023), native_cells[:2],strict=True):
    |                                                                                                     ^^^^^^^^^^
122 |                             period_type = metric.period_type.value
123 |                             fact = GoldFact.model_validate({
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:138:33
    |
136 | …                             raise ValueError("原页同身份出现不同金额，不能按策略优先级猜测")
137 | …                         existing["sources"].extend(fact.model_dump()["sources"])
138 | …                     else:result[fact.identity]=fact.model_dump()
    |                           ^
139 | …                     proofs.append({"case_id":fact.case_id,"label":label,"source":fact.sources[0].model_dump(),
140 | …                                    "original_word":raw_number,"native_cell_text":grid[row_index][col],
    |

E501 Line too long (110 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:144:94
    |
142 |                                            "scope_region_y_min":scope_y,
143 |                                            "statement_opening":raw_text[:650],"unit":unit,"scale":scale,
144 |                                            "currency_evidence":currency_evidence or "原页明确人民币单位声明"})
    |                                                                                                      ^^^^^^^^^
145 |             if page_no in pages:print(document["document_id"],"原页",page_no,"累计独立身份",len(result))
146 |     return list(result.values()), proofs, diagnostics
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:145:32
    |
143 |                                            "statement_opening":raw_text[:650],"unit":unit,"scale":scale,
144 |                                            "currency_evidence":currency_evidence or "原页明确人民币单位声明"})
145 |             if page_no in pages:print(document["document_id"],"原页",page_no,"累计独立身份",len(result))
    |                                ^
146 |     return list(result.values()), proofs, diagnostics
    |

E501 Line too long (104 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:145:93
    |
143 |                                            "statement_opening":raw_text[:650],"unit":unit,"scale":scale,
144 |                                            "currency_evidence":currency_evidence or "原页明确人民币单位声明"})
145 |             if page_no in pages:print(document["document_id"],"原页",page_no,"累计独立身份",len(result))
    |                                                                                                     ^^^^
146 |     return list(result.values()), proofs, diagnostics
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:156:50
    |
154 |     roster=verify_roster(args.roster)
155 |     out=args.out_dir.resolve()
156 |     if not out.is_relative_to(ROOT/"backend/var"):parser.error("输出须位于 backend/var 下")
    |                                                  ^
157 |     out.mkdir(parents=True,exist_ok=False)
158 |     code=fingerprint()
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:161:85
    |
159 |     facts,proofs,diagnostics=[],[],[]
160 |     for document in roster["documents"]:
161 |         if document["entity_key"][-6:] not in PAGES or document["market"]!="A_SHARE":continue
    |                                                                                     ^
162 |         chosen,evidence,warnings=annotate(document)
163 |         facts.extend(chosen);proofs.extend(evidence);diagnostics.extend(warnings)
    |

E702 Multiple statements on one line (semicolon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:163:29
    |
161 |         if document["entity_key"][-6:] not in PAGES or document["market"]!="A_SHARE":continue
162 |         chosen,evidence,warnings=annotate(document)
163 |         facts.extend(chosen);proofs.extend(evidence);diagnostics.extend(warnings)
    |                             ^
164 |     if fingerprint()!=code:raise ValueError("标注过程中生产代码指纹变化")
165 |     result={"schema_version":"p2-pdf-original-labels-v1","status":"pending_human_review",
    |

E702 Multiple statements on one line (semicolon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:163:53
    |
161 |         if document["entity_key"][-6:] not in PAGES or document["market"]!="A_SHARE":continue
162 |         chosen,evidence,warnings=annotate(document)
163 |         facts.extend(chosen);proofs.extend(evidence);diagnostics.extend(warnings)
    |                                                     ^
164 |     if fingerprint()!=code:raise ValueError("标注过程中生产代码指纹变化")
165 |     result={"schema_version":"p2-pdf-original-labels-v1","status":"pending_human_review",
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:164:27
    |
162 |         chosen,evidence,warnings=annotate(document)
163 |         facts.extend(chosen);proofs.extend(evidence);diagnostics.extend(warnings)
164 |     if fingerprint()!=code:raise ValueError("标注过程中生产代码指纹变化")
    |                           ^
165 |     result={"schema_version":"p2-pdf-original-labels-v1","status":"pending_human_review",
166 |             "created_at":datetime.now(UTC).isoformat(),"roster_sha256":digest(args.roster),
    |

E501 Line too long (103 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:169:101
    |
167 |             "annotator_sha256":digest(Path(__file__)),"production_sha256":code,
168 |             "facts":facts,"original_proofs":proofs,"diagnostics":diagnostics,
169 |             "counts":{"facts":len(facts),"per_document":dict(Counter(f["document_id"] for f in facts)),
    |                                                                                                     ^^^
170 |                       "diagnostics":len(diagnostics)}}
171 |     write_json(out/"pdf-labels.json",result)
    |

I001 [*] Import block is un-sorted or un-formatted
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:3:1
   |
 1 |   """从冻结 SEC 原表、内联身份与原格独立建立候审标签，并归档官方参考。"""
 2 |
 3 | / from __future__ import annotations
 4 | |
 5 | | import argparse
 6 | | import json
 7 | | import re
 8 | | import sys
 9 | | from collections import Counter
10 | | from datetime import UTC, datetime
11 | | from decimal import Decimal
12 | | from datetime import date
13 | | from io import TextIOWrapper
14 | | from pathlib import Path
15 | | from typing import cast
16 | |
17 | | import httpx
   | |____________^
18 |
19 |   ROOT = Path(__file__).resolve().parents[1]
   |
help: Organize imports
   |
9  | from collections import Counter
   - from datetime import UTC, datetime
10 + from datetime import UTC, date, datetime
11 | from decimal import Decimal
   - from datetime import date
12 | from io import TextIOWrapper
   |

E501 Line too long (101 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:39:101
   |
37 |     "ShortTermBorrowings": "short_term_borrowings", "LongTermDebtNoncurrent": "long_term_debt",
38 |     "RetainedEarningsAccumulatedDeficit": "retained_earnings",
39 |     "AdditionalPaidInCapital": "additional_paid_in_capital", "MinorityInterest": "minority_interest",
   |                                                                                                     ^
40 |     "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": "total_equity",
41 |     "StockholdersEquity": "total_equity", "LiabilitiesAndStockholdersEquity": "total_liabilities_and_equity",
   |

E501 Line too long (109 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:41:101
   |
39 |     "AdditionalPaidInCapital": "additional_paid_in_capital", "MinorityInterest": "minority_interest",
40 |     "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": "total_equity",
41 |     "StockholdersEquity": "total_equity", "LiabilitiesAndStockholdersEquity": "total_liabilities_and_equity",
   |                                                                                                     ^^^^^^^^^
42 |     "IncomeTaxExpenseBenefit": "income_tax_expense", "OperatingIncomeLoss": "operating_income",
43 |     "EarningsPerShareBasic": "basic_eps", "EarningsPerShareDiluted": "diluted_eps",
   |

E501 Line too long (103 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:59:101
   |
57 |     if period["period_type"] == "point_in_time":
58 |         return True
59 |     days = (date.fromisoformat(period["period_end"]) - date.fromisoformat(period["period_start"])).days
   |                                                                                                     ^^^
60 |     return 300 <= days <= 380
   |

E501 Line too long (104 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:85:101
   |
83 |                                           "period_end":fields["instant"]}
84 |         elif "startdate" in fields and "enddate" in fields:
85 |             contexts[context.get("id")] = {"period_type":"duration", "period_start":fields["startdate"],
   |                                                                                                     ^^^^
86 |                                           "period_end":fields["enddate"]}
87 |     for unit in dom.root.iter("xbrli:unit"):
   |

E501 Line too long (111 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:106:101
    |
104 |         balance = {"Assets", "LiabilitiesAndStockholdersEquity"} <= concepts
105 |         income = {"IncomeTaxExpenseBenefit", "EarningsPerShareDiluted"} <= concepts
106 |         cashflow = {"NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInInvestingActivities",
    |                                                                                                     ^^^^^^^^^^^
107 |                     "NetCashProvidedByUsedInFinancingActivities"} <= concepts
108 |         if not (balance or income or cashflow):
    |

E501 Line too long (102 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:117:101
    |
115 |             if concept == "StockholdersEquity" and (
116 |                 "MinorityInterest" in concepts or
117 |                 "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest" in concepts):
    |                                                                                                     ^^
118 |                 continue
119 |             period = contexts.get(node.get("contextref"))
    |

E501 Line too long (120 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:120:101
    |
118 |                 continue
119 |             period = contexts.get(node.get("contextref"))
120 |             if period is None or not annual_period(period) or period["period_end"] > f"{document['report_year']}-12-31":
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^
121 |                 continue
122 |             cell = dom.ancestor(node, {"td", "th"})
    |

E501 Line too long (130 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:127:101
    |
125 |             try:
126 |                 metric = CONCEPTS[concept]
127 |                 expected_measures = ["iso4217:USD", "xbrli:shares"] if metric in {"basic_eps", "diluted_eps"} else ["iso4217:USD"]
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
128 |                 if units.get(node.get("unitref")) != expected_measures:
129 |                     raise ValueError("原文单位不是明确 USD / USD每股")
    |

E501 Line too long (136 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:134:101
    |
132 | …     if original.startswith("(") and not original.endswith(")"):
133 | …         tr = dom.ancestor(cell,{"tr"})
134 | …         siblings = [c for c in tr.iter() if c.tag in {"td","th"} and dom.ancestor(c,{"tr"}) is tr] if tr is not None else []
    |                                                                                           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
135 | …         index = siblings.index(cell)
136 | …         if index + 1 >= len(siblings) or text_of(siblings[index+1]) != ")":
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:143:43
    |
141 |                     value = number(original)
142 |                 inline_value = number(text_of(node))
143 |                 if node.get("sign") == "-": inline_value = -abs(inline_value)
    |                                           ^
144 |                 if value != inline_value:
145 |                     raise ValueError("完整原格与内联原值/符号不同")
    |

E501 Line too long (141 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:147:100
    |
145 | … /符号不同")
146 | …
147 | …_eps", "diluted_eps"} else {0:"元", 3:"thousand", 6:"million", 9:"billion"}.get(power)
    |                                               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
148 | …= "per_share" and power != 0):
149 | … 人工核对")
    |

E501 Line too long (105 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:156:101
    |
154 |                     "scope":"consolidated", **period, "unit":unit, "scale":10**power,
155 |                     "currency":"USD", "value":format(value, "f"), "availability":"available",
156 |                     "unavailable_reason":None, "sources":[{"table_ordinal":ordinal, "row":row, "col":col,
    |                                                                                                     ^^^^^
157 |                                                             "page":None, "bbox":None}],
158 |                     "annotation_origin":"独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认"})
    |

E501 Line too long (101 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:158:76
    |
156 |                     "unavailable_reason":None, "sources":[{"table_ordinal":ordinal, "row":row, "col":col,
157 |                                                             "page":None, "bbox":None}],
158 |                     "annotation_origin":"独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认"})
    |                                                                                                     ^
159 |                 identity = fact.identity
160 |                 if identity in candidates:
    |

E501 Line too long (103 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:170:101
    |
168 |                 proofs.append({"case_id":fact.case_id, "source":fact.sources[0].model_dump(),
169 |                                "concept":node.get("name"), "contextref":node.get("contextref"),
170 |                                "period":period, "unit_measures":expected_measures, "scale_power":power,
    |                                                                                                     ^^^
171 |                                "original_cell":original, "inline_text":text_of(node),
172 |                                "inline_sign":node.get("sign"), "row_text":text_of(tr) if tr is not None else "",
    |

E501 Line too long (112 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:172:101
    |
170 | …                     "period":period, "unit_measures":expected_measures, "scale_power":power,
171 | …                     "original_cell":original, "inline_text":text_of(node),
172 | …                     "inline_sign":node.get("sign"), "row_text":text_of(tr) if tr is not None else "",
    |                                                                                            ^^^^^^^^^^^^
173 | …                     "presentation_proof":presentation,
174 | …                     "statement_context":"balance" if balance else "income" if income else "cashflow"})
    |

E501 Line too long (113 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:174:101
    |
172 |                                "inline_sign":node.get("sign"), "row_text":text_of(tr) if tr is not None else "",
173 |                                "presentation_proof":presentation,
174 |                                "statement_context":"balance" if balance else "income" if income else "cashflow"})
    |                                                                                                     ^^^^^^^^^^^^^
175 |             except ValueError as exc:
176 |                 diagnostics.append({"document_id":document["document_id"], "table_ordinal":ordinal,
    |

E501 Line too long (104 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:194:101
    |
192 |     code = fingerprint()
193 |     facts, proofs, diagnostics, docs = [], [], [], []
194 |     reference_snapshot = json.loads(args.references_from.read_bytes()) if args.references_from else None
    |                                                                                                     ^^^^
195 |     cached = {d["document_id"]:d for d in reference_snapshot["documents"]} if reference_snapshot else {}
196 |     with httpx.Client(timeout=120, headers={"User-Agent":UA}) as client:
    |

E501 Line too long (104 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:195:101
    |
193 |     facts, proofs, diagnostics, docs = [], [], [], []
194 |     reference_snapshot = json.loads(args.references_from.read_bytes()) if args.references_from else None
195 |     cached = {d["document_id"]:d for d in reference_snapshot["documents"]} if reference_snapshot else {}
    |                                                                                                     ^^^^
196 |     with httpx.Client(timeout=120, headers={"User-Agent":UA}) as client:
197 |         for doc in roster["documents"]:
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:198:38
    |
196 |     with httpx.Client(timeout=120, headers={"User-Agent":UA}) as client:
197 |         for doc in roster["documents"]:
198 |             if doc["market"] != "SEC":continue
    |                                      ^
199 |             selected, evidence, warnings = annotate(doc)
200 |             facts.extend(selected); proofs.extend(evidence); diagnostics.extend(warnings)
    |

E702 Multiple statements on one line (semicolon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:200:35
    |
198 |             if doc["market"] != "SEC":continue
199 |             selected, evidence, warnings = annotate(doc)
200 |             facts.extend(selected); proofs.extend(evidence); diagnostics.extend(warnings)
    |                                   ^
201 |             source = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(doc['entity_key']):010d}.json"
202 |             if cached:
    |

E702 Multiple statements on one line (semicolon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:200:60
    |
198 |             if doc["market"] != "SEC":continue
199 |             selected, evidence, warnings = annotate(doc)
200 |             facts.extend(selected); proofs.extend(evidence); diagnostics.extend(warnings)
    |                                                            ^
201 |             source = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(doc['entity_key']):010d}.json"
202 |             if cached:
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:211:47
    |
209 |                 response.raise_for_status()
210 |                 path = out / (doc["entity_key"] + "-companyfacts.json")
211 |                 with path.open("xb") as output:output.write(response.content)
    |                                               ^
212 |             payload = json.loads(path.read_bytes())
213 |             if str(int(payload["cik"])) != doc["entity_key"]:
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:216:37
    |
214 |                 raise ValueError("官方参考主体与原报告不同")
215 |             raw_accession = re.search(r"/data/\d+/(\d{18})/",doc["artifact"]["source_url"])
216 |             if raw_accession is None:raise ValueError("原报告缺 accession")
    |                                     ^
217 |             accession = raw_accession[1][:10]+"-"+raw_accession[1][10:12]+"-"+raw_accession[1][12:]
218 |             doc = {**doc,"references":[{"path":path.relative_to(ROOT).as_posix(), "sha256":digest(path),
    |

E501 Line too long (104 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:218:101
    |
216 |             if raw_accession is None:raise ValueError("原报告缺 accession")
217 |             accession = raw_accession[1][:10]+"-"+raw_accession[1][10:12]+"-"+raw_accession[1][12:]
218 |             doc = {**doc,"references":[{"path":path.relative_to(ROOT).as_posix(), "sha256":digest(path),
    |                                                                                                     ^^^^
219 |                                       "source_url":source, "kind":"sec_companyfacts", "accession":accession,
220 |                                       "statement":None}]}
    |

E501 Line too long (108 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:219:101
    |
217 |             accession = raw_accession[1][:10]+"-"+raw_accession[1][10:12]+"-"+raw_accession[1][12:]
218 |             doc = {**doc,"references":[{"path":path.relative_to(ROOT).as_posix(), "sha256":digest(path),
219 |                                       "source_url":source, "kind":"sec_companyfacts", "accession":accession,
    |                                                                                                     ^^^^^^^^
220 |                                       "statement":None}]}
221 |             docs.append(doc)
    |

E501 Line too long (121 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:222:89
    |
220 |                                       "statement":None}]}
221 |             docs.append(doc)
222 |             print(doc["document_id"], "独立原文事实",len(selected), "诊断",len(warnings), "官方缓存",path.stat().st_size)
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^
223 |     if fingerprint()!=code:raise ValueError("标注过程中生产代码发生变化")
224 |     result = {"schema_version":"p2-sec-original-labels-v1", "status":"pending_human_review",
    |

E701 Multiple statements on one line (colon)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:223:27
    |
221 |             docs.append(doc)
222 |             print(doc["document_id"], "独立原文事实",len(selected), "诊断",len(warnings), "官方缓存",path.stat().st_size)
223 |     if fingerprint()!=code:raise ValueError("标注过程中生产代码发生变化")
    |                           ^
224 |     result = {"schema_version":"p2-sec-original-labels-v1", "status":"pending_human_review",
225 |               "created_at":datetime.now(UTC).isoformat(), "roster_sha256":digest(args.roster),
    |

E501 Line too long (120 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:226:101
    |
224 |     result = {"schema_version":"p2-sec-original-labels-v1", "status":"pending_human_review",
225 |               "created_at":datetime.now(UTC).isoformat(), "roster_sha256":digest(args.roster),
226 |               "annotator_sha256":digest(Path(__file__)), "dom_reader_sha256":digest(ROOT/"scripts/p2_original_html.py"),
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^
227 |               "production_sha256":code, "documents":docs, "facts":facts,
228 |               "original_proofs":proofs, "diagnostics":diagnostics,
    |

E501 Line too long (118 > 100)
 --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_original_html.py:8:101
  |
6 | from xml.etree.ElementTree import Element, SubElement
7 |
8 | VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
  |                                                                                                     ^^^^^^^^^^^^^^^^^^

Found 53 errors.
[*] 1 fixable with the `--fix` option.

```

## 独立 HTML 标注工具格式归一

- 开始时间（UTC）：`2026-10-03T05:27:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_original_html.py ../scripts/p2_annotate_sec_core.py`
- 退出码：`0`

```text
2 files reformatted

```

## 独立 HTML 标注工具 import 整理

- 开始时间（UTC）：`2026-10-03T05:27:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix ../scripts/p2_original_html.py ../scripts/p2_annotate_sec_core.py`
- 退出码：`1`

```text
E501 Line too long (105 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:224:78
    |
222 |                             }
223 |                         ],
224 |                         "annotation_origin": "独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认",
    |                                                                                                      ^^^^
225 |                     }
226 |                 )
    |

Found 2 errors (1 fixed, 1 remaining).

```

## 显式划定同页口径边界后 A股原页标注 v2

- 开始时间（UTC）：`2026-10-03T05:26:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_pdf_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --out-dir backend/var/p2-data/core-pdf-labels-v2`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
ashare-600036-2024 原页 134 累计独立身份 18
ashare-600036-2024 原页 138 累计独立身份 32
ashare-000333-2024 原页 156 累计独立身份 22
ashare-002594-2024 原页 142 累计独立身份 22
ashare-600276-2024 原页 144 累计独立身份 30
ashare-600031-2024 原页 90 累计独立身份 18
ashare-600031-2024 原页 94 累计独立身份 26
ashare-600887-2024 原页 87 累计独立身份 24
ashare-601088-2024 原页 136 累计独立身份 20
{"facts": 176, "per_document": {"ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "diagnostics": 4}

```

## F-03 比亚迪原页附注编号误入金额列的真实复现

- 开始时间（UTC）：`2026-10-03T05:30:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json; from pathlib import Path; p=json.loads(Path('"'"'backend/var/p2-data/core-pdf-labels-v2/pdf-labels.json'"'"').read_bytes()); print([(f['"'"'case_id'"'"'],f['"'"'value'"'"'],f['"'"'sources'"'"']) for f in p['"'"'facts'"'"'] if f['"'"'case_id'"'"'].startswith('"'"'ashare-002594-2024-cash_and_equivalents'"'"')]); print([(f['"'"'case_id'"'"'],f['"'"'value'"'"']) for f in p['"'"'facts'"'"'] if f['"'"'case_id'"'"'].startswith('"'"'ashare-600036-2024-total_loans'"'"')])'`
- 退出码：`0`

```text
[('ashare-002594-2024-cash_and_equivalents-2024', '1', [{'table_ordinal': 229, 'row': 6, 'col': 1, 'page': 142, 'bbox': [321.7900085449219, 209.2489776611328, 386.9800109863281, 219.7489776611328]}]), ('ashare-002594-2024-cash_and_equivalents-2023', '102738734', [{'table_ordinal': 229, 'row': 6, 'col': 2, 'page': 142, 'bbox': [386.9800109863281, 209.2489776611328, 486.2200012207031, 219.7489776611328]}])]
[('ashare-600036-2024-total_loans-2024', '6632548'), ('ashare-600036-2024-total_loans-2023', '6252755')]

```

## PDF 独立标注工具格式归一

- 开始时间（UTC）：`2026-10-03T05:30:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_annotate_pdf_core.py`
- 退出码：`0`

```text
1 file reformatted

```

## 最终标注脚本格式归一

- 开始时间（UTC）：`2026-10-03T05:32:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_original_html.py ../scripts/p2_annotate_sec_core.py ../scripts/p2_annotate_pdf_core.py`
- 退出码：`0`

```text
2 files reformatted, 1 file left unchanged

```

## 捕获真实季度、PDF附注列、同页口径与跨格括号回归样本

- 开始时间（UTC）：`2026-10-03T05:34:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/capture-core-annotation-regressions.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
真实回归原文捕获 2 2 9 2 fixture SHA256 60bdbd9d8eb8958240d76022d6a6ebbae6013697f959546f21aabe2dfc7ef247

```

## 以原词中心排除附注数字后 A股原页标注 v3

- 开始时间（UTC）：`2026-10-03T05:32:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_pdf_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --out-dir backend/var/p2-data/core-pdf-labels-v3`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
ashare-600036-2024 原页 134 累计独立身份 18
ashare-600036-2024 原页 138 累计独立身份 32
ashare-000333-2024 原页 156 累计独立身份 22
ashare-002594-2024 原页 142 累计独立身份 22
ashare-600276-2024 原页 144 累计独立身份 30
ashare-600031-2024 原页 90 累计独立身份 18
ashare-600031-2024 原页 94 累计独立身份 26
ashare-600887-2024 原页 87 累计独立身份 24
ashare-601088-2024 原页 136 累计独立身份 20
{"facts": 176, "per_document": {"ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "diagnostics": 4}

```

## 真实标注失败回归初验

- 开始时间（UTC）：`2026-10-03T05:35:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_core_annotation.py`
- 退出码：`0`

```text
................                                                         [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
16 passed, 1 warning in 0.30s

```

## 最终 SEC 原文候审重建 v3

- 开始时间（UTC）：`2026-10-03T05:35:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_annotate_sec_core.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --references-from backend/var/p2-data/core-sec-labels-v1/sec-labels.json --out-dir backend/var/p2-data/core-sec-labels-v3`
- 退出码：`0`

```text
aapl-2025 独立原文事实 47 诊断 0 官方缓存 3789099
msft-2025 独立原文事实 53 诊断 0 官方缓存 4881196
jpm-2025 独立原文事实 30 诊断 0 官方缓存 7973442
tsla-2024 独立原文事实 49 诊断 0 官方缓存 3641344
amzn-2025 独立原文事实 44 诊断 3 官方缓存 4478611
gs-2025 独立原文事实 32 诊断 0 官方缓存 5999749
meta-2024 独立原文事实 46 诊断 0 官方缓存 2746680
wmt-2025 独立原文事实 51 诊断 0 官方缓存 3770257
pg-2024 独立原文事实 51 诊断 0 官方缓存 3911151
pep-2024 独立原文事实 42 诊断 0 官方缓存 4932092
{"documents": 10, "facts": 445, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42}, "diagnostics": 3}
SEC候审包： C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\core-sec-labels-v3\sec-labels.json

```

## 完整双市场核心事实候审包冻结 v1

- 开始时间（UTC）：`2026-10-03T05:37:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_build_core_gold.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --sec-labels backend/var/p2-data/core-sec-labels-v3/sec-labels.json --pdf-labels backend/var/p2-data/core-pdf-labels-v3/pdf-labels.json --out-dir backend/var/p2-data/core-gold-review-v1`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py", line 139, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py", line 115, in main
    inputs={p.relative_to(ROOT).as_posix():digest(p) for p in paths}
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py", line 115, in <dictcomp>
    inputs={p.relative_to(ROOT).as_posix():digest(p) for p in paths}
            ^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\pathlib.py", line 730, in relative_to
    raise ValueError("{!r} is not in the subpath of {!r}"
ValueError: 'backend\\tests\\fixtures\\p2\\p2-core-roster-v1.json' is not in the subpath of 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace' OR one path is relative and the other is absolute.

```

## 统一仓库相对输入路径后完整候审包冻结 v2

- 开始时间（UTC）：`2026-10-03T05:38:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_build_core_gold.py --roster backend/tests/fixtures/p2/p2-core-roster-v1.json --sec-labels backend/var/p2-data/core-sec-labels-v3/sec-labels.json --pdf-labels backend/var/p2-data/core-pdf-labels-v3/pdf-labels.json --out-dir backend/var/p2-data/core-gold-review-v1`
- 退出码：`0`

```text
{"status": "pending_human_review", "manifest_sha256": "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b", "counts": {"documents": 20, "facts": 781, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42, "ashare-000001-2024": 40, "ashare-600519-2024": 70, "ashare-601318-2024": 50, "ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "per_market": {"SEC": 445, "A_SHARE": 336}, "official_original_audit": {"match": 445}}, "readiness": ["缺少绑定 manifest SHA256 的人工审批"]}

```

## 候审工具与真实回归格式整理

- 开始时间（UTC）：`2026-10-03T05:38:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_build_core_gold.py ../scripts/p2_annotate_sec_core.py tests/test_p2_core_annotation.py`
- 退出码：`0`

```text
3 files reformatted

```

## 严格统一入口检查核心 manifest 契约与原文参考摘要

- 开始时间（UTC）：`2026-10-03T05:40:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --check-only --out-dir backend/var/p2-data/core-gold-contract-check-v1`
- 退出码：`2`

```text
{"status": "validated_only", "readiness": ["缺少绑定 manifest SHA256 的人工审批"], "documents": 20, "facts": 781}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\core-gold-contract-check-v1\report.md

```

## 关键原页直接渲染用于列口径和附注列目视复核

- 开始时间（UTC）：`2026-10-03T05:40:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/render-core-original-review.py`
- 退出码：`0`

```text
原页直接渲染 002594 142
原页直接渲染 000333 156
原页直接渲染 600031 94
原页直接渲染 601088 136

```

## 原格复核工具和完整核心包测试格式整理

- 开始时间（UTC）：`2026-10-03T05:48:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_audit_core_labels.py tests/test_p2_core_gold.py`
- 退出码：`0`

```text
2 files reformatted

```

## 完整核心候审包与真实标注失败回归

- 开始时间（UTC）：`2026-10-03T05:48:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_core_annotation.py tests/test_p2_core_gold.py -q -o addopts=`
- 退出码：`0`

```text
....................                                                     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
20 passed, 1 warning in 0.55s

```

## 完整候审包逐个原格独立回读

- 开始时间（UTC）：`2026-10-03T05:48:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_audit_core_labels.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --out docs/reviews/p2-core-labels-v1/original-cell-audit.json`
- 退出码：`0`

```text
{"schema_version": "p2-original-cell-audit-v1", "status": "original_cells_verified", "manifest_sha256": "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b", "auditor_sha256": "e2d94b6895276a0ab04097de5260a0b79a1b41274a2b76175143b982614b741e", "counts": {"facts": 781, "sources": 863, "per_market": {"SEC": 445, "A_SHARE": 336}, "mismatch": 0}, "boundary": "仅独立回读原格数值和 HTML 格坐标/PDF 原词几何；PDF 逻辑续表坐标须首次生产评测验证；不替代人工口径确认或业务评分"}

```

## 核心候审阶段全量 Ruff 检查

- 开始时间（UTC）：`2026-10-03T05:49:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`1`

```text
E501 Line too long (179 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:153:101
    |
151 | …
152 | …
153 | …_key} | {doc.industry}/{doc.report_year} | `{doc.artifact.sha256}` | [原文]({doc.artifact.source_url}) |"
    |                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
154 | …
155 | …
    |

E501 Line too long (140 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:167:72
    |
165 | … 不乘金额倍率。",
166 | …
167 | …起点/终点 | 原格值 | 单位/倍率/币种 | 所有来源表/行/列/页/框 | 独立官方原始行核对 |",
    |                                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
168 | …
169 | …
    |

E501 Line too long (327 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:177:101
    |
175 | …
176 | …
177 | ….metric_code} | {fact.scope} | {fact.period_type}/{fact.period_start or '-'}/{fact.period_end} | {fact.value} | {fact.unit}/{fact.scale}/{fact.currency} | {sources} | {official.get(fact.case_id, {}).get('status', '不计官方分母')} |"
    |       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
178 | …
179 | …
    |

E501 Line too long (128 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:183:63
    |
181 |         "## 核对范围与待办",
182 |         "",
183 |         "- SEC 官方列为按原始内联概念、accession、精确起止日期、币种及原格倍率独立核对；生产官方适配器和统一业务评测尚未运行。",
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
184 |         "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框和单位声明。新浪数据不计官方分母。",
185 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行另列候审诊断，未伪造数值。",
    |

E501 Line too long (124 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:184:57
    |
182 |         "",
183 |         "- SEC 官方列为按原始内联概念、accession、精确起止日期、币种及原格倍率独立核对；生产官方适配器和统一业务评测尚未运行。",
184 |         "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框和单位声明。新浪数据不计官方分母。",
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^
185 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行另列候审诊断，未伪造数值。",
186 |         "- 新保留集仍未运行生产解析或事实抽取。人工事实确认完成后，才能进行首次正式核心验收并记录消费。",
    |

E501 Line too long (122 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:185:60
    |
183 |         "- SEC 官方列为按原始内联概念、accession、精确起止日期、币种及原格倍率独立核对；生产官方适配器和统一业务评测尚未运行。",
184 |         "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框和单位声明。新浪数据不计官方分母。",
185 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行另列候审诊断，未伪造数值。",
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^
186 |         "- 新保留集仍未运行生产解析或事实抽取。人工事实确认完成后，才能进行首次正式核心验收并记录消费。",
187 |         "- 复跑时必须逐字核对 manifest、原文与参考缓存 hash；改变任何事实、可用性或来源都会使人工审批失效。",
    |

E501 Line too long (105 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:186:57
    |
184 |         "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框和单位声明。新浪数据不计官方分母。",
185 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行另列候审诊断，未伪造数值。",
186 |         "- 新保留集仍未运行生产解析或事实抽取。人工事实确认完成后，才能进行首次正式核心验收并记录消费。",
    |                                                                                                      ^^^^
187 |         "- 复跑时必须逐字核对 manifest、原文与参考缓存 hash；改变任何事实、可用性或来源都会使人工审批失效。",
188 |     ]
    |

E501 Line too long (109 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:187:64
    |
185 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行另列候审诊断，未伪造数值。",
186 |         "- 新保留集仍未运行生产解析或事实抽取。人工事实确认完成后，才能进行首次正式核心验收并记录消费。",
187 |         "- 复跑时必须逐字核对 manifest、原文与参考缓存 hash；改变任何事实、可用性或来源都会使人工审批失效。",
    |                                                                                                      ^^^^^^^^
188 |     ]
189 |     with path.open("x", encoding="utf-8", newline="\n") as output:
    |

Found 8 errors.

```

## 核心候审阶段全量格式检查

- 开始时间（UTC）：`2026-10-03T05:49:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests migrations ../scripts`
- 退出码：`0`

```text
247 files already formatted

```

## 核心候审阶段 mypy 类型检查

- 开始时间（UTC）：`2026-10-03T05:49:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app`
- 退出码：`0`

```text
pyproject.toml: note: unused section(s): module = ['tests', 'tests.*']
Success: no issues found in 99 source files

```

## 完整候审清单逐字契约新增回归

- 开始时间（UTC）：`2026-10-03T05:50:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_core_annotation.py tests/test_p2_core_gold.py -q -o addopts=`
- 退出码：`0`

```text
.....................                                                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
21 passed, 1 warning in 0.68s

```

## 行长修正后全量 Ruff 检查

- 开始时间（UTC）：`2026-10-03T05:50:39+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`1`

```text
E501 Line too long (101 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:192:57
    |
190 |         "- SEC 官方列为按原始内联概念、accession、精确起止日期、币种及原格倍率独立核对；"
191 |         "生产官方适配器和统一业务评测尚未运行。",
192 |         "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框和单位声明。"
    |                                                                                                     ^
193 |         "新浪数据不计官方分母。",
194 |         "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行"
    |

Found 1 error.

```

## 候审阶段项目既有 mypy app 与 tests 范围

- 开始时间（UTC）：`2026-10-03T05:50:40+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_build_core_gold.py:28: error: Need type annotation for "proofs" (hint: "proofs: dict[<type>, <type>] = ...")  [var-annotated]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_pdf_core.py:100: error: Need type annotation for "result" (hint: "result: dict[<type>, <type>] = ...")  [var-annotated]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_annotate_sec_core.py:138: error: Need type annotation for "candidates" (hint: "candidates: dict[<type>, <type>] = ...")  [var-annotated]
Found 3 errors in 1 file (checked 168 source files)

```

## 行长最终修正全量 Ruff 检查

- 开始时间（UTC）：`2026-10-03T05:51:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 修正后的完整格式检查

- 开始时间（UTC）：`2026-10-03T05:51:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests migrations ../scripts`
- 退出码：`0`

```text
247 files already formatted

```

## 集合类型注解修正后的项目 mypy

- 开始时间（UTC）：`2026-10-03T05:51:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`0`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 168 source files

```


## 核心报告成员准备阶段提交及既有质量钩子

- 开始时间（UTC）：`2026-10-03T05:03:31+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data/core-commit-message.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791003812-33036.
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791003812-33036.
[main 1215c5b] 冻结 P2 核心报告成员与双市场未见保留集
 10 files changed, 1960 insertions(+), 3 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/p2-core-roster-v1.json
 create mode 100644 backend/tests/fixtures/p2/p2-core-selection-v1.json
 create mode 100644 backend/tests/test_p2_core_data_preparation.py
 create mode 100644 docs/reviews/2026-10-03-p2-core-data-preparation.md
 create mode 100644 scripts/p2_prepare_core_data.py

```

## 真实标注发现、修复与回归

以下为独立候审工具的缺陷或数据口径边界；未通过新报告的生产输出来筛选标签。所有失败原文保留在上方。

| 编号 | 真实原文与影响 | 修正 | 回归 |
|---|---|---|---|
| F-01 | TSLA 2024 表39为季度采用前比较；初版混入9项季度事实，即使原始 companyfacts 同值也不代表年度主表真值 | 固定独立审阅的主表 ordinal，年度发生额拒绝季度期间 | 9个真实季度上下文直接固化 |
| F-02 | MSFT 表26的现金流负数把右括号放在下一格，单格严格解析缺少符号闭合 | 只在下一同排原格确为右括号时确认负数，保留符号证明 | 原表片段负数 -51,699，删去原右括号即拒绝 |
| F-03 | 比亚迪物理页142的附注编号1位于宽格框；按格框中心判断导致现金当前值标为1、前期值错移 | 按唯一原数字词中心确定金额列，禁止用期望数值寻找格 | 实际现金 102,738,734 / 109,094,408；美的4列合并/公司实页交叉回归 |
| F-04 | 三一物理页94上半为母公司资产负债续表，下半才是合并利润表；同页混用口径会污染事实 | 显式合并利润表标题 y 边界和报表类型，补足真实合并利润项目 | 同页未分配利润拒绝，合并营业总收入接受 |

独立 HTML 浏览器格定位另与前轮已经真实生产回读通过的 MSFT 总资产 619,003 格位置核对。完整人工候审表和 manifest 均有逐字格式测试，整包与真实失败目标测试最终为 21 passed；既有第三方 Starlette/httpx 弃用告警保留。

静态检查初验的长行、类型推断和格式问题已修正，原始失败保留。最终全量 Ruff 通过、247 文件格式通过；项目既有 mypy 范围为 app + tests，168 源文件通过。另一次仅 app 的 99 源文件检查不是完整质量门，已补跑项目既有范围。

## 原页渲染与目视复核

- 比亚迪142：现金双年值 102,738,734 / 109,094,408；附注1与金额列分离；2023列明确“经重述”；人民币千元由物理页158的本财务报表货币声明确认。
- 美的156：前两列为合并2024/2023，后两列为公司2024/2023；现金合并原值 140,410,308 / 81,673,846，不能移用公司列 18,441,820 / 30,260,602。
- 三一94：母公司资产负债表续表和合并利润表在同一物理页；合并营业总收入原值 78,383,379 / 74,018,936。
- 神华136：合并资产负债表明示人民币百万元、双年列；现金 142,415 / 149,986，资产合计 658,068 / 630,131。
- 渲染图保存于忽略的 `backend/var/p2-data/core-original-pages-v1/`；由助手查看原页进行数据质量复核，不视为用户对全部标签的人工批准。

## 冻结候审包与复跑边界

| 报告 | 市场 | 集合 | 可评分事实 |
|---|---|---|---|
| aapl-2025 | SEC | development | 47 |
| msft-2025 | SEC | development | 53 |
| jpm-2025 | SEC | development | 30 |
| tsla-2024 | SEC | development | 49 |
| amzn-2025 | SEC | development | 44 |
| gs-2025 | SEC | development | 32 |
| meta-2024 | SEC | development | 46 |
| wmt-2025 | SEC | development | 51 |
| ashare-000001-2024 | A_SHARE | development | 40 |
| ashare-600519-2024 | A_SHARE | development | 70 |
| ashare-601318-2024 | A_SHARE | development | 50 |
| ashare-600036-2024 | A_SHARE | development | 32 |
| ashare-000333-2024 | A_SHARE | development | 22 |
| ashare-002594-2024 | A_SHARE | development | 22 |
| ashare-600276-2024 | A_SHARE | development | 30 |
| ashare-600031-2024 | A_SHARE | development | 26 |
| pg-2024 | SEC | holdout | 51 |
| pep-2024 | SEC | holdout | 42 |
| ashare-600887-2024 | A_SHARE | holdout | 24 |
| ashare-601088-2024 | A_SHARE | holdout | 20 |

- 事实冻结时间：`2026-10-03T05:38:23.326570+00:00`；完整字节摘要：`fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b`。
- 同源生产代码摘要：`f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4`；本阶段修改独立工具、数据、回归与文档，未修改生产业务代码。
- SEC 原始 companyfacts 为完整官方快照，不从适配器评分截取 gold；10份官方缓存保存在原注释批次 v1 中，v3读取后逐字复验旧缓存。Git保存源URL/hash与逐项证明，原始报告和大缓存位于忽略的 backend/var，不能仅靠克隆 Git 重跑。
- 初版标注代码 byte hash 仍保留原记录；后续类型与字符串格式修正未改标签，不改写旧运行的工具版本证据。原格回读脚本自身 byte hash 另保存在 original-cell-audit.json。
- Amazon 主表3个所得税费用原格使用展示括号，与内联会计概念正值符号不同，独立记录并在冻结前未选为核心真值；须按会计语义另建口径说明。此处没有生产成绩，未用其剔除失败的评测分母。
- 三一手续费及佣金收入、伊利合同资产的原文金额为空，两个原生策略分别记录诊断；没有当作0，没有伪造 source_unavailable 或生产 no_data。
- 全部入选781条事实 availability=available，固定分母无预排除；首次生产评测必须保持每条 no_data/mismatch，不能因失败删标签。
- 原格回读证明数值及 HTML 锚点/PDF 原词几何；PDF 跨页合并后的逻辑 ordinal/row/col 是否与业务返回来源完全一致，仍须在人工审批后首次统一验收中验证。
- 本阶段满足核心数据的报告数、每份条数、行业、报告期、保留比例与官方参考准备要求；不表示生产抽取、官方适配器、来源完整性/PDF、真库并发/重放等同次退出门已通过。季度、附注、港股与线上 LLM 扩展继续开放。
- 单独审批须来自真实审阅人并绑定整个 manifest。按 ADR-0027 与金标准格式“必须在冻结后、运行前确认”；已授权执行、修复与本地提交不等于事实真值确认。

```powershell
# 在已归档且 hash 一致的原报告/官方缓存上，只回读原格
backend/var/p1-full/Scripts/python.exe scripts/p2_audit_core_labels.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --out backend/var/p2-data/original-cell-audit-rerun.json
# 不消费生产保留集的格式检查；预期退出2 / validated_only
backend/var/p1-full/Scripts/python.exe scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --check-only --out-dir backend/var/p2-data/core-contract-rerun
# 仅在真实人工确认该字节候选之后运行首次生产验收，审批文件仍未创建
backend/var/p1-full/Scripts/python.exe scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --approval path/to/approval.json --out-dir backend/var/p2-data/core-evaluation-first
```

## 封存候审证据与独立原格、官方参考、仅检查结果汇总

- 开始时间（UTC）：`2026-10-03T05:55:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/seal-core-gold-stage.py`
- 退出码：`0`

```text
{"manifest_sha256": "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b", "gold_counts": {"documents": 20, "facts": 781, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42, "ashare-000001-2024": 40, "ashare-600519-2024": 70, "ashare-601318-2024": 50, "ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "per_market": {"SEC": 445, "A_SHARE": 336}, "official_original_audit": {"match": 445}}, "source_counts": {"facts": 781, "sources": 863, "per_market": {"SEC": 445, "A_SHARE": 336}, "mismatch": 0}, "check_only_status": "validated_only", "ledger_entries": 42, "sealed_check_files": {"cases.csv": "fd42b1a8915ff1f7b8a2db0bf5b473da5b588fc0dccfd2aa9ce813bc3811f575", "details.json": "a74393f9fde06101da7798ee70175bbaa659421a6f16c706865e7c28c351b487", "report.md": "6c6e8cfadc8020448510a818fc428cc148f945201e7c46fc903918e3a4d10c68", "summary.json": "d40d2c413bd110ccb07d57fcdc55ab615623880fcce34fd1ec973fa9d890836a"}}

```

## 提交前复核完整候审摘要、生产未变与独立索引暂存

- 开始时间（UTC）：`2026-10-03T05:57:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/finalize-core-gold-stage.py`
- 退出码：`0`

```text
{"manifest_sha256": "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b", "production_sha256": "f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4", "holdout_documents": ["pg-2024", "pep-2024", "ashare-600887-2024", "ashare-601088-2024"], "ledger_added": 1}

```


## 完整核心事实候审阶段提交及既有质量钩子

- 开始时间（UTC）：`2026-10-03T05:58:31+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data/core-gold-commit-message.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791007112-6640.
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791007112-6640.
[main 8c4dcdf] 建立 P2 完整核心事实候审包与官方原始参考
 24 files changed, 97364 insertions(+), 6 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/core-annotation-regressions-v1.json
 create mode 100644 backend/tests/fixtures/p2/p2-gold-v1.json
 create mode 100644 backend/tests/test_p2_core_annotation.py
 create mode 100644 backend/tests/test_p2_core_gold.py
 create mode 100644 docs/reviews/2026-10-03-p2-core-gold-annotation.md
 create mode 100644 docs/reviews/p2-core-labels-v1/audit.json
 create mode 100644 docs/reviews/p2-core-labels-v1/check-only/cases.csv
 create mode 100644 docs/reviews/p2-core-labels-v1/check-only/details.json
 create mode 100644 docs/reviews/p2-core-labels-v1/check-only/report.md
 create mode 100644 docs/reviews/p2-core-labels-v1/check-only/summary.json
 create mode 100644 docs/reviews/p2-core-labels-v1/human-review.md
 create mode 100644 docs/reviews/p2-core-labels-v1/original-cell-audit.json
 create mode 100644 docs/reviews/p2-core-labels-v1/pdf-labels.json
 create mode 100644 docs/reviews/p2-core-labels-v1/sec-labels.json
 create mode 100644 scripts/p2_annotate_pdf_core.py
 create mode 100644 scripts/p2_annotate_sec_core.py
 create mode 100644 scripts/p2_audit_core_labels.py
 create mode 100644 scripts/p2_build_core_gold.py
 create mode 100644 scripts/p2_original_html.py

```

## 候审阶段提交后封存钩子原文和最终字节边界

- 开始时间（UTC）：`2026-10-03T06:00:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/finalize-core-gold-stage.py backend/var/p2-data/core-gold-commit.md`
- 退出码：`0`

```text
{"manifest_sha256": "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b", "production_sha256": "f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4", "holdout_documents": ["pg-2024", "pep-2024", "ashare-600887-2024", "ashare-601088-2024"], "ledger_added": 2}

```

提交钩子的完整快速单元门、依赖锁、Ruff 和格式检查均通过；钩子原始输出已追加上方。最终本地提交将仅补入本段与钩子证据，不修改候审包字节、不重复业务评测。其他会话的进度复核索引与文档保持原工作树状态，未纳入提交。
