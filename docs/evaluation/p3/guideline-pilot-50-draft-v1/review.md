# 50 条公开指南试点：待独立复核

本包为四份已见 Train 报告的草案；数值继承已批准 P2 v5，并独立回读原文。新题目/正文需求待负责人复核；无真实 corpus binding，不代表检索成绩。

复核每题的自然语义、标准值/单位/口径、必需组是否完整、原文与坐标是否正确；存在歧义须裁决并保留修订，未复核不得签发 reviewed 收据。

## 01. guide50-structured-aapl-2025-cash_and_equivalents-2025-09-27

类型：`structured`；split：`train`

What is Apple's consolidated Cash and cash equivalents for 2025-09-27, in the report's original units?

标准数值：**35934**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 4, "col": 4}`。
- 行标签 `Cash and cash equivalents`；期间上下文 `September 27,2025`。

> 35,934

## 02. guide50-structured-aapl-2025-total_assets-2025-09-27

类型：`structured`；split：`train`

What is Apple's consolidated Total assets for 2025-09-27, in the report's original units?

标准数值：**359241**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- 行标签 `Total assets`；期间上下文 `September 27,2025`。

> 359,241

## 03. guide50-structured-aapl-2025-total_liabilities-2025-09-27

类型：`structured`；split：`train`

What is Apple's consolidated Total liabilities for 2025-09-27, in the report's original units?

标准数值：**285508**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 32, "col": 3}`。
- 行标签 `Total liabilities`；期间上下文 `September 27,2025`。

> 285,508

## 04. guide50-structured-tsla-2024-cash_and_equivalents-2024-12-31

类型：`structured`；split：`train`

What is Tesla's consolidated Cash and cash equivalents for 2024-12-31, in the report's original units?

标准数值：**16139**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 4, "col": 4}`。
- 行标签 `Cash and cash equivalents`；期间上下文 `December 31,2024`。

> 16,139

## 05. guide50-structured-tsla-2024-total_assets-2024-12-31

类型：`structured`；split：`train`

What is Tesla's consolidated Total assets for 2024-12-31, in the report's original units?

标准数值：**122070**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 4}`。
- 行标签 `Total assets`；期间上下文 `December 31,2024`。

> 122,070

## 06. guide50-structured-tsla-2024-total_liabilities-2024-12-31

类型：`structured`；split：`train`

What is Tesla's consolidated Total liabilities for 2024-12-31, in the report's original units?

标准数值：**48390**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 30, "col": 3}`。
- 行标签 `Total liabilities`；期间上下文 `December 31,2024`。

> 48,390

## 07. guide50-structured-ashare-000001-legacy-038

类型：`structured`；split：`train`

平安银行年度结束于2024-12-31的合并口径六、净利润是多少？请按报告原单位作答。

标准数值：**44508**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 126, "bbox": [386.3999938964844, 659.5452270507812, 484.20001220703125, 670.2090454101562], "table_ordinal": 268, "row": 41, "col": 2}`。
- 行标签 `六、净利润`；期间上下文 `2024年度`。

> 44,508

## 08. guide50-structured-ashare-000001-legacy-026

类型：`structured`；split：`train`

平安银行截至2024-12-31的合并口径资产总计是多少？请按报告原单位作答。

标准数值：**5769270**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 477.9800109863281, 482.2799987792969, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 2}`。
- 行标签 `资产总计`；期间上下文 `2024年12月31日`。

> 5,769,270

## 09. guide50-structured-ashare-000333-2024-cash_and_equivalents-2024

类型：`structured`；split：`train`

美的集团截至2024-12-31的合并口径四(1)货币资金是多少？请按报告原单位作答。

标准数值：**140410308**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 225.16010284423828, 338.4700012207031, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 2}`。
- 行标签 `四(1)货币资金`；期间上下文 `2024`。

> 140,410,308

## 10. guide50-structured-ashare-000333-2024-inventories-2024

类型：`structured`；split：`train`

美的集团截至2024-12-31的合并口径四(11)存货是多少？请按报告原单位作答。

标准数值：**63339188**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 353.43798065185547, 338.4700012207031, 366.42798614501953], "table_ordinal": 195, "row": 16, "col": 2}`。
- 行标签 `四(11)存货`；期间上下文 `2024`。

> 63,339,188

## 11. guide50-delta-aapl-2025-income_tax_expense

类型：`structured`；split：`train`

What is the change in Apple's consolidated Provision for income taxes between 2024-09-28 and 2025-09-27? Provide both source cells in original units.

标准数值：**-9030**；单位 `million` × `1000000`；币种 `USD`。
公式：`current - base`；输入角色 `current, base`。

必需组 `current`（calc）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 3}`。
- 行标签 `Provision for income taxes`；期间上下文 `September 27,2025`。

> 20,719


必需组 `base`（calc）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 9}`。
- 行标签 `Provision for income taxes`；期间上下文 `September 28,2024`。

> 29,749

## 12. guide50-delta-tsla-2024-operating_income

类型：`structured`；split：`train`

What is the change in Tesla's consolidated Income from operations between 2023-12-31 and 2024-12-31? Provide both source cells in original units.

标准数值：**-1815**；单位 `million` × `1000000`；币种 `USD`。
公式：`current - base`；输入角色 `current, base`。

必需组 `current`（calc）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 24, "col": 3}`。
- 行标签 `Income from operations`；期间上下文 `2024`。

> 7,076


必需组 `base`（calc）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 24, "col": 9}`。
- 行标签 `Income from operations`；期间上下文 `2023`。

> 8,891

## 13. guide50-delta-ashare-000001-2024-total_assets

类型：`structured`；split：`train`

平安银行的合并口径资产总计从2023-12-31到2024-12-31变化额是多少？给出两期原格证据。

标准数值：**182154**；单位 `百万` × `1000000`；币种 `CNY`。
公式：`current - base`；输入角色 `current, base`。

必需组 `current`（calc）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 477.9800109863281, 482.2799987792969, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 2}`。
- 行标签 `资产总计`；期间上下文 `2024年12月31日`。

> 5,769,270


必需组 `base`（calc）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [482.2799987792969, 477.9800109863281, 526.6905517578125, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 3}`。
- 行标签 `资产总计`；期间上下文 `2023年12月31日`。

> 5,587,116

## 14. guide50-delta-ashare-000333-2024-cash_and_equivalents

类型：`structured`；split：`train`

美的集团的合并口径四(1)货币资金从2023-12-31到2024-12-31变化额是多少？给出两期原格证据。

标准数值：**58736462**；单位 `千` × `1000`；币种 `CNY`。
公式：`current - base`；输入角色 `current, base`。

必需组 `current`（calc）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 225.16010284423828, 338.4700012207031, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 2}`。
- 行标签 `四(1)货币资金`；期间上下文 `2024`。

> 140,410,308


必需组 `base`（calc）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [338.4700012207031, 225.16010284423828, 400.75, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 3}`。
- 行标签 `四(1)货币资金`；期间上下文 `2023`。

> 81,673,846

## 15. guide50-debt-to-assets-apple

类型：`structured`；split：`train`

What is Apple's consolidated debt-to-assets ratio at 2025-09-27? Provide total-liabilities and total-assets source cells and use total liabilities / total assets.

标准数值：**0.7947533828265704638390384171**；单位 `ratio` × `1`；币种 `None`。
公式：`total_liabilities / total_assets`；输入角色 `total_liabilities, total_assets`。

必需组 `total_liabilities`（calc）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 32, "col": 3}`。
- 行标签 `Total liabilities`；期间上下文 `September 27,2025`。

> 285,508


必需组 `total_assets`（calc）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- 行标签 `Total assets`；期间上下文 `September 27,2025`。

> 359,241

## 16. guide50-table_single_hop-aapl-2025-inventories-2025-09-27

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Apple's consolidated Inventories for 2025-09-27.


必需组 `amount`（table）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 8, "col": 3}`。
- 行标签 `Inventories`；期间上下文 `September 27,2025`。

> 5,718

## 17. guide50-table_single_hop-aapl-2025-accounts_payable-2025-09-27

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Apple's consolidated Accounts payable for 2025-09-27.


必需组 `amount`（table）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 21, "col": 4}`。
- 行标签 `Accounts payable`；期间上下文 `September 27,2025`。

> 69,860

## 18. guide50-table_single_hop-aapl-2025-accounts_receivable_net-2025-09-27

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Apple's consolidated Accounts receivable, net for 2025-09-27.


必需组 `amount`（table）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 6, "col": 3}`。
- 行标签 `Accounts receivable, net`；期间上下文 `September 27,2025`。

> 39,777

## 19. guide50-table_single_hop-aapl-2025-basic_eps-2025-09-27

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Apple's consolidated Basic for 2025-09-27.


必需组 `amount`（table）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 26, "col": 4}`。
- 行标签 `Basic`；期间上下文 `September 27,2025`。

> 7.49

## 20. guide50-table_single_hop-tsla-2024-inventories-2024-12-31

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Tesla's consolidated Inventory for 2024-12-31.


必需组 `amount`（table）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 7, "col": 3}`。
- 行标签 `Inventory`；期间上下文 `December 31,2024`。

> 12,017

## 21. guide50-table_single_hop-tsla-2024-accounts_payable-2024-12-31

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Tesla's consolidated Accounts payable for 2024-12-31.


必需组 `amount`（table）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 4}`。
- 行标签 `Accounts payable`；期间上下文 `December 31,2024`。

> 12,474

## 22. guide50-table_single_hop-tsla-2024-accounts_receivable_net-2024-12-31

类型：`table_single_hop`；split：`train`

Locate the source cell, row label and period header for Tesla's consolidated Accounts receivable, net for 2024-12-31.


必需组 `amount`（table）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 6, "col": 3}`。
- 行标签 `Accounts receivable, net`；期间上下文 `December 31,2024`。

> 4,418

## 23. guide50-table_single_hop-ashare-000001-legacy-028

类型：`table_single_hop`；split：`train`

定位平安银行2024-12-31合并报表中的负债合计原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 393.74261474609375, 452.3999938964844, 403.69261169433594], "table_ordinal": 264, "row": 45, "col": 2}`。
- 行标签 `负债合计`；期间上下文 `2024年12月31日`。

> 5,274,428

## 24. guide50-table_single_hop-ashare-000001-legacy-030

类型：`table_single_hop`；split：`train`

定位平安银行2024-12-31合并报表中的其他综合收益原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 505.0976104736328, 452.3999938964844, 519.2573547363281], "table_ordinal": 264, "row": 54, "col": 2}`。
- 行标签 `其他综合收益`；期间上下文 `2024年12月31日`。

> 2,127

## 25. guide50-table_single_hop-ashare-000001-legacy-029

类型：`table_single_hop`；split：`train`

定位平安银行2024-12-31合并报表中的资本公积原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 490.93736267089844, 452.3999938964844, 505.0976104736328], "table_ordinal": 264, "row": 53, "col": 2}`。
- 行标签 `资本公积`；期间上下文 `2024年12月31日`。

> 80,713

## 26. guide50-table_single_hop-ashare-000333-2024-accounts_receivable_net-2024

类型：`table_single_hop`；split：`train`

定位美的集团2024-12-31合并报表中的四(5)应收账款原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 275.6479797363281, 338.4700012207031, 288.6079864501953], "table_ordinal": 195, "row": 10, "col": 2}`。
- 行标签 `四(5)应收账款`；期间上下文 `2024`。

> 35,798,974

## 27. guide50-table_single_hop-ashare-000333-2024-contract_assets-2024

类型：`table_single_hop`；split：`train`

定位美的集团2024-12-31合并报表中的四(9)合同资产原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 314.5279846191406, 338.4700012207031, 327.4879837036133], "table_ordinal": 195, "row": 13, "col": 2}`。
- 行标签 `四(9)合同资产`；期间上下文 `2024`。

> 3,499,556

## 28. guide50-table_single_hop-ashare-000333-2024-deferred_tax_assets-2024

类型：`table_single_hop`；split：`train`

定位美的集团2024-12-31合并报表中的四(24)递延所得税资产原格，并提供行标签及对应期间表头。


必需组 `amount`（table）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 599.7879638671875, 338.4700012207031, 612.7629699707031], "table_ordinal": 195, "row": 36, "col": 2}`。
- 行标签 `四(24)递延所得税资产`；期间上下文 `2024`。

> 14,074,278

## 29. guide50-narrative-aapl-2025-1

类型：`narrative_single_hop`；split：`train`

How does Apple sustain a timely flow of competitive products through R&D, licensing and acquisitions?


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[119]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> Because the industries in which the Company competes are characterized by rapid technological advances, the Company’s ability to compete successfully depends heavily upon its ability to ensure a continual and timely flow of competitive products, services and technologies to the marketplace. The Company continues to develop new technologies to enhance existing products and services, and to expand the range of its offerings through research and development (“R&D”), licensing of intellectual property and acquisition of third-party businesses and technology.

## 30. guide50-narrative-aapl-2025-2

类型：`narrative_single_hop`；split：`train`

What geographic characteristics of Apple's sales and supply chain create dependence on global economic conditions?


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[149]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> The Company has international operations with sales outside the U.S. representing a majority of the Company’s total net sales. In addition, the Company’s global supply chain is large and complex and a majority of the Company’s supplier facilities, including manufacturing and assembly sites, are located outside the U.S. As a result, the Company’s operations and performance depend significantly on global and regional economic conditions.

## 31. guide50-narrative-aapl-2025-3

类型：`narrative_single_hop`；split：`train`

What uncertainty does Apple disclose about obtaining or renewing third-party intellectual property licences?


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[126]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> In addition to Company-owned intellectual property, many of the Company’s products and services include technology or intellectual property that must be licensed from third parties. It may be necessary in the future to seek or renew licenses relating to various aspects of the Company’s products, processes and services. While the Company has generally been able to obtain such licenses on commercially reasonable terms in the past, there is no guarantee that such licenses could be obtained in the future on reasonable terms or at all.

## 32. guide50-narrative-tsla-2024-1

类型：`narrative_single_hop`；split：`train`

How does Tesla describe its proprietary battery-cell development in relation to supply, energy density and cost?


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[84]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We maintain extensive testing and R&D capabilities for battery cells, packs and systems, and have built an expansive body of knowledge on lithium-ion cell chemistry types and performance characteristics. In order to enable a greater supply of cells for our products with higher energy density at lower costs, we have developed a new proprietary lithium-ion battery cell and improved manufacturing processes.

## 33. guide50-narrative-tsla-2024-2

类型：`narrative_single_hop`；split：`train`

How does Tesla describe localizing manufacturing and simulating capabilities before construction?


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[102]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We are also expanding our manufacturing operations globally while taking action to localize our vehicle designs and production for particular markets, including country-specific market demands and factory optimizations for local workforces. As we increase our capabilities, particularly in the areas of automation, die-making and line-building, we are also making strides in the simulations modeling these capabilities prior to construction.

## 34. guide50-narrative-tsla-2024-3

类型：`narrative_single_hop`；split：`train`

Which vehicle technologies, modular design and software capabilities does Tesla reuse in energy storage?


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[96]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We leverage many of the component-level technologies from our vehicles in our energy storage products. By taking a modular approach to the design of battery systems, we can optimize manufacturing capacity of our energy storage products. Additionally, our expertise in power electronics enables our battery systems to interconnect with electricity grids while providing fast-acting systems for power injection and absorption. We have also developed software to remotely control and dispatch our energy storage systems.

## 35. guide50-narrative-ashare-000001-2024-1

类型：`narrative_single_hop`；split：`train`

平安银行在衍生品交易和投资业务中如何识别、计量、监测及控制风险？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 34, "bbox": [255.0, 132.0, 535.0, 169.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 本行在董事会确立的风险偏好和市场风险总体限额框架内，开展包括衍
> 生品的资金交易和投资业务。本行建立了有针对性的风险管理和内部控
> 制体系，有效识别、计量、监测、报告和控制衍生品投资相关风险。

## 36. guide50-narrative-ashare-000001-2024-2

类型：`narrative_single_hop`；split：`train`

平安银行全面风险治理架构在事前、事中、事后分别采取哪些控制方式？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 14, "bbox": [70.0, 436.0, 538.0, 578.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 风险控制有力有效本行搭建并持续完善全面风险管理体系，建立垂直集中的风险治理架构，建
> 成覆盖全流程的风险管控机制。事前前瞻引领，以数据驱动风险政策策略制定，动态研判、敏捷调
> 整，引导优质资产投放，从源头降低风险；事中精准预控，通过系统模型自动预警、地面队伍合作
> 管控组成“天眼+地网”，对风险资产早发现、早管控、早化解，有效防范风险生成；事后高效处置，
> 以专业化、生态化、投行化思路创新特殊资产经营模式，通过多元清收处置手段，最大程度收回不
> 良资产，减少最终损失。同时，本行不断提升智慧风控水平，夯实风险数据底座，建设全流程风控
> 平台，以数智化手段进一步精进风险管控能力。

## 37. guide50-narrative-ashare-000001-2024-3

类型：`narrative_single_hop`；split：`train`

平安银行“三数”工程涵盖哪些数字化维度，并提出哪些运营与信息安全目标？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 7, "bbox": [70.0, 100.0, 536.0, 157.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> ——推进“三数”工程，深化数字金融。深入推进数字化经营、数字化管理、数字化运营“三
> 数”工程，对内降低运营成本，对外提升客户体验。加强数字创新相关产业金融支持，助力数字经
> 济发展。加强信息安全管理，提高金融服务运营稳定性。

## 38. guide50-narrative-ashare-000333-2024-1

类型：`narrative_single_hop`；split：`train`

美的智能建筑科技以什么平台为核心，覆盖哪些领域并打通哪些楼宇流？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 372.0, 542.0, 553.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 美的智能建筑科技业务主要涉及楼宇产品、服务及相关产业，以iBUILDING 美的楼宇数字化服务平台
> 为核心，业务覆盖暖通、电梯、能源、楼宇控制等，产品包括多联机组、大型冷水机组、单元机、机房
> 空调、扶梯、直梯、货梯等以及楼宇自控软件和建筑弱电集成解决方案，利用“楼宇设备设施+数字化
> 技术+产业生态布局”，打通建筑的交通流、信息流、体验流、能源流，以数字化和低碳化技术为楼宇
> 赋能，共建可持续的智慧空间；美的机器人与自动化业务主要围绕未来工厂相关领域，提供包括工业机
> 器人、物流自动化系统及传输系统解决方案，以及面向医疗、娱乐、新消费领域的相关解决方案等；此
> 外，还包括在健康医疗领域致力于医学影像技术创新并为临床提供优质医学影像产品和服务的万东医疗，
> 以及在智慧物流领域为客户提供端到端数智化供应链解决方案的安得智联。

## 39. guide50-narrative-ashare-000333-2024-2

类型：`narrative_single_hop`；split：`train`

美的期货与外汇资金业务披露了哪些市场风险及对应的资金和交易控制措施？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 58, "bbox": [279.0, 72.0, 535.0, 331.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 3、市场风险：大宗商品价格变动和外汇市场汇率波动的不确定
> 性导致期货业务与外汇资金业务存在较大的市场风险，同时在期
> 货操作中因无法及时筹措资金满足建立和维持保值头寸，或在外
> 汇资金业务中用于履约的外汇资金不能按时到账，均可能导致期
> 货操作损失与违约风险。
> 控制措施：公司期货业务及外汇资金业务，坚持谨慎与稳健操作
> 原则。对于期货业务，严格根据生产经营所需来确定业务量并提
> 出期货交易申请，并实施止损机制；建立期货风险测算系统，测
> 算已占用的保证金数量、浮动盈亏、可用保证金数量及拟建头寸
> 需要的保证金数量，确定可能需要追加的保证金准备金额。对于
> 外汇资金业务，实行分层管理机制，经营单位提出资金业务申
> 请，需要对影响业务损益的条件或环境进行风险分析，对可能产
> 生的最大收益和损失进行估算，同时报送可承受的保证金比例或
> 总额，公司及时更新资金业务操作情况，确保到期日前的资金安
> 排。

## 40. guide50-narrative-ashare-000333-2024-3

类型：`narrative_single_hop`；split：`train`

美的四大战略主轴如何通过研发、用户直达、数字化智能化及区域突破落实？


必需组 `disclosure`（narrative）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 560.0, 542.0, 765.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 面对数字互联网时代对产品和服务的
> 更高要求，美的持续推动“科技领先、用户直达、数智驱动、全球突破”四大战略主轴，打造新时代的美
> 的。其中，通过构建研发规模优势，加大对核心、前沿技术的布局和投入，实现科技领先；通过与用户
> 直接联系互动，重塑产品服务及业务模式，实现用户直达；通过全面数字化全面智能化，内部提升效率
> 和外部紧抓用户，实现数智驱动；通过在重点区域寻求市场、渠道和商业模式等维度突破，服务全球用
> 户，实现全球突破。

## 41. guide50-diagnostic-aapl-2025-cff_financing-2025-09-27

类型：`diagnostic`；split：`train`

What is Apple's consolidated Cash used in financing activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: How does Apple sustain a timely flow of competitive products through R&D, licensing and acquisitions?

标准数值：**-120686**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 37, "col": 3}`。
- 行标签 `Cash used in financing activities`；期间上下文 `September 27,2025`。

> (120,686)


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[119]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> Because the industries in which the Company competes are characterized by rapid technological advances, the Company’s ability to compete successfully depends heavily upon its ability to ensure a continual and timely flow of competitive products, services and technologies to the marketplace. The Company continues to develop new technologies to enhance existing products and services, and to expand the range of its offerings through research and development (“R&D”), licensing of intellectual property and acquisition of third-party businesses and technology.

## 42. guide50-diagnostic-aapl-2025-cfi_investing-2025-09-27

类型：`diagnostic`；split：`train`

What is Apple's consolidated Cash generated by investing activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: What geographic characteristics of Apple's sales and supply chain create dependence on global economic conditions?

标准数值：**15195**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 27, "col": 3}`。
- 行标签 `Cash generated by investing activities`；期间上下文 `September 27,2025`。

> 15,195


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[149]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> The Company has international operations with sales outside the U.S. representing a majority of the Company’s total net sales. In addition, the Company’s global supply chain is large and complex and a majority of the Company’s supplier facilities, including manufacturing and assembly sites, are located outside the U.S. As a result, the Company’s operations and performance depend significantly on global and regional economic conditions.

## 43. guide50-diagnostic-aapl-2025-cfo_operating-2025-09-27

类型：`diagnostic`；split：`train`

What is Apple's consolidated Cash generated by operating activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: What uncertainty does Apple disclose about obtaining or renewing third-party intellectual property licences?

标准数值：**111482**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 18, "col": 3}`。
- 行标签 `Cash generated by operating activities`；期间上下文 `September 27,2025`。

> 111,482


必需组 `disclosure`（narrative）：
- 文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[126]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> In addition to Company-owned intellectual property, many of the Company’s products and services include technology or intellectual property that must be licensed from third parties. It may be necessary in the future to seek or renew licenses relating to various aspects of the Company’s products, processes and services. While the Company has generally been able to obtain such licenses on commercially reasonable terms in the past, there is no guarantee that such licenses could be obtained in the future on reasonable terms or at all.

## 44. guide50-diagnostic-tsla-2024-basic_eps-2024-12-31

类型：`diagnostic`；split：`train`

What is Tesla's consolidated Basic for 2024-12-31, in the report's original units? Also provide the source disclosure answering: How does Tesla describe its proprietary battery-cell development in relation to supply, energy density and cost?

标准数值：**2.23**；单位 `per_share` × `1`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 35, "col": 4}`。
- 行标签 `Basic`；期间上下文 `2024`。

> 2.23


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[84]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We maintain extensive testing and R&D capabilities for battery cells, packs and systems, and have built an expansive body of knowledge on lithium-ion cell chemistry types and performance characteristics. In order to enable a greater supply of cells for our products with higher energy density at lower costs, we have developed a new proprietary lithium-ion battery cell and improved manufacturing processes.

## 45. guide50-diagnostic-tsla-2024-cff_financing-2024-12-31

类型：`diagnostic`；split：`train`

What is Tesla's consolidated Net cash provided by (used in) financing activities for 2024-12-31, in the report's original units? Also provide the source disclosure answering: How does Tesla describe localizing manufacturing and simulating capabilities before construction?

标准数值：**3853**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 43, "col": 3}`。
- 行标签 `Net cash provided by (used in) financing activities`；期间上下文 `2024`。

> 3,853


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[102]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We are also expanding our manufacturing operations globally while taking action to localize our vehicle designs and production for particular markets, including country-specific market demands and factory optimizations for local workforces. As we increase our capabilities, particularly in the areas of automation, die-making and line-building, we are also making strides in the simulations modeling these capabilities prior to construction.

## 46. guide50-diagnostic-tsla-2024-cfi_investing-2024-12-31

类型：`diagnostic`；split：`train`

What is Tesla's consolidated Net cash used in investing activities for 2024-12-31, in the report's original units? Also provide the source disclosure answering: Which vehicle technologies, modular design and software capabilities does Tesla reuse in energy storage?

标准数值：**-18787**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
- 文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 32, "col": 3}`。
- 行标签 `Net cash used in investing activities`；期间上下文 `2024`。

> (18,787)


必需组 `disclosure`（narrative）：
- 文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[96]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> We leverage many of the component-level technologies from our vehicles in our energy storage products. By taking a modular approach to the design of battery systems, we can optimize manufacturing capacity of our energy storage products. Additionally, our expertise in power electronics enables our battery systems to interconnect with electricity grids while providing fast-acting systems for power injection and absorption. We have also developed software to remotely control and dispatch our energy storage systems.

## 47. guide50-diagnostic-ashare-000001-legacy-039

类型：`diagnostic`；split：`train`

平安银行年度结束于2024-12-31的合并口径经营活动产生的现金流量净额是多少？请按报告原单位作答。 同时给出原文证据回答：平安银行在衍生品交易和投资业务中如何识别、计量、监测及控制风险？

标准数值：**63336**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [384.7200012207031, 505.82000732421875, 482.5199890136719, 516.0152587890625], "table_ordinal": 276, "row": 27, "col": 2}`。
- 行标签 `经营活动产生的现金流量净额`；期间上下文 `2024年度`。

> 63,336


必需组 `disclosure`（narrative）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 34, "bbox": [255.0, 132.0, 535.0, 169.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 本行在董事会确立的风险偏好和市场风险总体限额框架内，开展包括衍
> 生品的资金交易和投资业务。本行建立了有针对性的风险管理和内部控
> 制体系，有效识别、计量、监测、报告和控制衍生品投资相关风险。

## 48. guide50-diagnostic-ashare-000001-legacy-024

类型：`diagnostic`；split：`train`

平安银行截至2024-12-31的合并口径递延所得税资产是多少？请按报告原单位作答。 同时给出原文证据回答：平安银行全面风险治理架构在事前、事中、事后分别采取哪些控制方式？

标准数值：**52329**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 434.29762268066406, 482.2799987792969, 448.33712005615234], "table_ordinal": 264, "row": 22, "col": 2}`。
- 行标签 `递延所得税资产`；期间上下文 `2024年12月31日`。

> 52,329


必需组 `disclosure`（narrative）：
- 文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 14, "bbox": [70.0, 436.0, 538.0, 578.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 风险控制有力有效本行搭建并持续完善全面风险管理体系，建立垂直集中的风险治理架构，建
> 成覆盖全流程的风险管控机制。事前前瞻引领，以数据驱动风险政策策略制定，动态研判、敏捷调
> 整，引导优质资产投放，从源头降低风险；事中精准预控，通过系统模型自动预警、地面队伍合作
> 管控组成“天眼+地网”，对风险资产早发现、早管控、早化解，有效防范风险生成；事后高效处置，
> 以专业化、生态化、投行化思路创新特殊资产经营模式，通过多元清收处置手段，最大程度收回不
> 良资产，减少最终损失。同时，本行不断提升智慧风控水平，夯实风险数据底座，建设全流程风控
> 平台，以数智化手段进一步精进风险管控能力。

## 49. guide50-diagnostic-ashare-000333-2024-goodwill-2024

类型：`diagnostic`；split：`train`

美的集团截至2024-12-31的合并口径四(22)商誉是多少？请按报告原单位作答。 同时给出原文证据回答：美的智能建筑科技以什么平台为核心，覆盖哪些领域并打通哪些楼宇流？

标准数值：**29581014**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 573.8679809570312, 338.4700012207031, 586.8279724121094], "table_ordinal": 195, "row": 34, "col": 2}`。
- 行标签 `四(22)商誉`；期间上下文 `2024`。

> 29,581,014


必需组 `disclosure`（narrative）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 372.0, 542.0, 553.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 美的智能建筑科技业务主要涉及楼宇产品、服务及相关产业，以iBUILDING 美的楼宇数字化服务平台
> 为核心，业务覆盖暖通、电梯、能源、楼宇控制等，产品包括多联机组、大型冷水机组、单元机、机房
> 空调、扶梯、直梯、货梯等以及楼宇自控软件和建筑弱电集成解决方案，利用“楼宇设备设施+数字化
> 技术+产业生态布局”，打通建筑的交通流、信息流、体验流、能源流，以数字化和低碳化技术为楼宇
> 赋能，共建可持续的智慧空间；美的机器人与自动化业务主要围绕未来工厂相关领域，提供包括工业机
> 器人、物流自动化系统及传输系统解决方案，以及面向医疗、娱乐、新消费领域的相关解决方案等；此
> 外，还包括在健康医疗领域致力于医学影像技术创新并为临床提供优质医学影像产品和服务的万东医疗，
> 以及在智慧物流领域为客户提供端到端数智化供应链解决方案的安得智联。

## 50. guide50-diagnostic-ashare-000333-2024-intangible_assets-2024

类型：`diagnostic`；split：`train`

美的集团截至2024-12-31的合并口径四(21)无形资产是多少？请按报告原单位作答。 同时给出原文证据回答：美的期货与外汇资金业务披露了哪些市场风险及对应的资金和交易控制措施？

标准数值：**17008978**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 560.907958984375, 338.4700012207031, 573.8679809570312], "table_ordinal": 195, "row": 33, "col": 2}`。
- 行标签 `四(21)无形资产`；期间上下文 `2024`。

> 17,008,978


必需组 `disclosure`（narrative）：
- 文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 58, "bbox": [279.0, 72.0, 535.0, 331.0], "table_ordinal": null, "row": null, "col": null}`。
- 行标签 `None`；期间上下文 `None`。

> 3、市场风险：大宗商品价格变动和外汇市场汇率波动的不确定
> 性导致期货业务与外汇资金业务存在较大的市场风险，同时在期
> 货操作中因无法及时筹措资金满足建立和维持保值头寸，或在外
> 汇资金业务中用于履约的外汇资金不能按时到账，均可能导致期
> 货操作损失与违约风险。
> 控制措施：公司期货业务及外汇资金业务，坚持谨慎与稳健操作
> 原则。对于期货业务，严格根据生产经营所需来确定业务量并提
> 出期货交易申请，并实施止损机制；建立期货风险测算系统，测
> 算已占用的保证金数量、浮动盈亏、可用保证金数量及拟建头寸
> 需要的保证金数量，确定可能需要追加的保证金准备金额。对于
> 外汇资金业务，实行分层管理机制，经营单位提出资金业务申
> 请，需要对影响业务损益的条件或环境进行风险分析，对可能产
> 生的最大收益和损失进行估算，同时报送可承受的保证金比例或
> 总额，公司及时更新资金业务操作情况，确保到期日前的资金安
> 排。
