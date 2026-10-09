# 160 条公开 Train/Dev：正式题集准备草案

Train 100 / Dev 60；沿用已批准的 50 条指南试点并新增 110 条。所有原文均已见，Holdout 正文/题目未读取。新增题目待独立复核，无实际 corpus binding、检索成绩或正式验收。

请同时复核 [跨页规则补充草案](./continuation-addendum.md)。

## 001. guide50-structured-aapl-2025-cash_and_equivalents-2025-09-27

`train` / `structured`

What is Apple's consolidated Cash and cash equivalents for 2025-09-27, in the report's original units?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **35934**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 4, "col": 4}`；行标签 `Cash and cash equivalents`；期间 `September 27,2025`。

> 35,934

## 002. guide50-structured-aapl-2025-total_assets-2025-09-27

`train` / `structured`

What is Apple's consolidated Total assets for 2025-09-27, in the report's original units?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **359241**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`；行标签 `Total assets`；期间 `September 27,2025`。

> 359,241

## 003. guide50-structured-aapl-2025-total_liabilities-2025-09-27

`train` / `structured`

What is Apple's consolidated Total liabilities for 2025-09-27, in the report's original units?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **285508**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 32, "col": 3}`；行标签 `Total liabilities`；期间 `September 27,2025`。

> 285,508

## 004. guide50-structured-tsla-2024-cash_and_equivalents-2024-12-31

`train` / `structured`

What is Tesla's consolidated Cash and cash equivalents for 2024-12-31, in the report's original units?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **16139**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 4, "col": 4}`；行标签 `Cash and cash equivalents`；期间 `December 31,2024`。

> 16,139

## 005. guide50-structured-tsla-2024-total_assets-2024-12-31

`train` / `structured`

What is Tesla's consolidated Total assets for 2024-12-31, in the report's original units?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **122070**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 4}`；行标签 `Total assets`；期间 `December 31,2024`。

> 122,070

## 006. guide50-structured-tsla-2024-total_liabilities-2024-12-31

`train` / `structured`

What is Tesla's consolidated Total liabilities for 2024-12-31, in the report's original units?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **48390**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 30, "col": 3}`；行标签 `Total liabilities`；期间 `December 31,2024`。

> 48,390

## 007. guide50-structured-ashare-000001-legacy-038

`train` / `structured`

平安银行年度结束于2024-12-31的合并口径六、净利润是多少？请按报告原单位作答。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "net_income", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **44508**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 126, "bbox": [386.3999938964844, 659.5452270507812, 484.20001220703125, 670.2090454101562], "table_ordinal": 268, "row": 41, "col": 2}`；行标签 `六、净利润`；期间 `2024年度`。

> 44,508

## 008. guide50-structured-ashare-000001-legacy-026

`train` / `structured`

平安银行截至2024-12-31的合并口径资产总计是多少？请按报告原单位作答。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **5769270**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 477.9800109863281, 482.2799987792969, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 2}`；行标签 `资产总计`；期间 `2024年12月31日`。

> 5,769,270

## 009. guide50-structured-ashare-000333-2024-cash_and_equivalents-2024

`train` / `structured`

美的集团截至2024-12-31的合并口径四(1)货币资金是多少？请按报告原单位作答。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **140410308**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 225.16010284423828, 338.4700012207031, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 2}`；行标签 `四(1)货币资金`；期间 `2024`。

> 140,410,308

## 010. guide50-structured-ashare-000333-2024-inventories-2024

`train` / `structured`

美的集团截至2024-12-31的合并口径四(11)存货是多少？请按报告原单位作答。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **63339188**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 353.43798065185547, 338.4700012207031, 366.42798614501953], "table_ordinal": 195, "row": 16, "col": 2}`；行标签 `四(11)存货`；期间 `2024`。

> 63,339,188

## 011. guide50-delta-aapl-2025-income_tax_expense

`train` / `structured`

What is the change in Apple's consolidated Provision for income taxes between 2024-09-28 and 2025-09-27? Provide both source cells in original units.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "income_tax_expense", "scope": "consolidated", "period_type": "duration", "period_start": "2024-09-29", "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "income_tax_expense", "scope": "consolidated", "period_type": "duration", "period_start": "2023-10-01", "period_end": "2024-09-28", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-9030**；单位 `million` × `1000000`；币种 `USD`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 3}`；行标签 `Provision for income taxes`；期间 `September 27,2025`。

> 20,719


必需组 `base`（calc）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 9}`；行标签 `Provision for income taxes`；期间 `September 28,2024`。

> 29,749

## 012. guide50-delta-tsla-2024-operating_income

`train` / `structured`

What is the change in Tesla's consolidated Income from operations between 2023-12-31 and 2024-12-31? Provide both source cells in original units.

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "operating_income", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "operating_income", "scope": "consolidated", "period_type": "duration", "period_start": "2023-01-01", "period_end": "2023-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-1815**；单位 `million` × `1000000`；币种 `USD`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 24, "col": 3}`；行标签 `Income from operations`；期间 `2024`。

> 7,076


必需组 `base`（calc）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 24, "col": 9}`；行标签 `Income from operations`；期间 `2023`。

> 8,891

## 013. guide50-delta-ashare-000001-2024-total_assets

`train` / `structured`

平安银行的合并口径资产总计从2023-12-31到2024-12-31变化额是多少？给出两期原格证据。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2023-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **182154**；单位 `百万` × `1000000`；币种 `CNY`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 477.9800109863281, 482.2799987792969, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 2}`；行标签 `资产总计`；期间 `2024年12月31日`。

> 5,769,270


必需组 `base`（calc）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [482.2799987792969, 477.9800109863281, 526.6905517578125, 488.1742248535156], "table_ordinal": 264, "row": 25, "col": 3}`；行标签 `资产总计`；期间 `2023年12月31日`。

> 5,587,116

## 014. guide50-delta-ashare-000333-2024-cash_and_equivalents

`train` / `structured`

美的集团的合并口径四(1)货币资金从2023-12-31到2024-12-31变化额是多少？给出两期原格证据。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2023-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **58736462**；单位 `千` × `1000`；币种 `CNY`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 225.16010284423828, 338.4700012207031, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 2}`；行标签 `四(1)货币资金`；期间 `2024`。

> 140,410,308


必需组 `base`（calc）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [338.4700012207031, 225.16010284423828, 400.75, 236.73797225952148], "table_ordinal": 195, "row": 6, "col": 3}`；行标签 `四(1)货币资金`；期间 `2023`。

> 81,673,846

## 015. guide50-debt-to-assets-apple

`train` / `structured`

What is Apple's consolidated debt-to-assets ratio at 2025-09-27? Provide total-liabilities and total-assets source cells and use total liabilities / total assets.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **0.7947533828265704638390384171**；单位 `ratio` × `1`；币种 `None`。
公式 `total_liabilities / total_assets`；角色 `total_liabilities, total_assets`。

必需组 `total_liabilities`（calc）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 32, "col": 3}`；行标签 `Total liabilities`；期间 `September 27,2025`。

> 285,508


必需组 `total_assets`（calc）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`；行标签 `Total assets`；期间 `September 27,2025`。

> 359,241

## 016. guide50-table_single_hop-aapl-2025-inventories-2025-09-27

`train` / `table_single_hop`

Locate the source cell, row label and period header for Apple's consolidated Inventories for 2025-09-27.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 8, "col": 3}`；行标签 `Inventories`；期间 `September 27,2025`。

> 5,718

## 017. guide50-table_single_hop-aapl-2025-accounts_payable-2025-09-27

`train` / `table_single_hop`

Locate the source cell, row label and period header for Apple's consolidated Accounts payable for 2025-09-27.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 21, "col": 4}`；行标签 `Accounts payable`；期间 `September 27,2025`。

> 69,860

## 018. guide50-table_single_hop-aapl-2025-accounts_receivable_net-2025-09-27

`train` / `table_single_hop`

Locate the source cell, row label and period header for Apple's consolidated Accounts receivable, net for 2025-09-27.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 6, "col": 3}`；行标签 `Accounts receivable, net`；期间 `September 27,2025`。

> 39,777

## 019. guide50-table_single_hop-aapl-2025-basic_eps-2025-09-27

`train` / `table_single_hop`

Locate the source cell, row label and period header for Apple's consolidated Basic for 2025-09-27.

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "basic_eps", "scope": "consolidated", "period_type": "duration", "period_start": "2024-09-29", "period_end": "2025-09-27", "unit": "per_share", "scale": 1, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 26, "col": 4}`；行标签 `Basic`；期间 `September 27,2025`。

> 7.49

## 020. guide50-table_single_hop-tsla-2024-inventories-2024-12-31

`train` / `table_single_hop`

Locate the source cell, row label and period header for Tesla's consolidated Inventory for 2024-12-31.

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 7, "col": 3}`；行标签 `Inventory`；期间 `December 31,2024`。

> 12,017

## 021. guide50-table_single_hop-tsla-2024-accounts_payable-2024-12-31

`train` / `table_single_hop`

Locate the source cell, row label and period header for Tesla's consolidated Accounts payable for 2024-12-31.

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 22, "col": 4}`；行标签 `Accounts payable`；期间 `December 31,2024`。

> 12,474

## 022. guide50-table_single_hop-tsla-2024-accounts_receivable_net-2024-12-31

`train` / `table_single_hop`

Locate the source cell, row label and period header for Tesla's consolidated Accounts receivable, net for 2024-12-31.

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 6, "col": 3}`；行标签 `Accounts receivable, net`；期间 `December 31,2024`。

> 4,418

## 023. guide50-table_single_hop-ashare-000001-legacy-028

`train` / `table_single_hop`

定位平安银行2024-12-31合并报表中的负债合计原格，并提供行标签及对应期间表头。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 393.74261474609375, 452.3999938964844, 403.69261169433594], "table_ordinal": 264, "row": 45, "col": 2}`；行标签 `负债合计`；期间 `2024年12月31日`。

> 5,274,428

## 024. guide50-table_single_hop-ashare-000001-legacy-030

`train` / `table_single_hop`

定位平安银行2024-12-31合并报表中的其他综合收益原格，并提供行标签及对应期间表头。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "accumulated_other_comprehensive", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 505.0976104736328, 452.3999938964844, 519.2573547363281], "table_ordinal": 264, "row": 54, "col": 2}`；行标签 `其他综合收益`；期间 `2024年12月31日`。

> 2,127

## 025. guide50-table_single_hop-ashare-000001-legacy-029

`train` / `table_single_hop`

定位平安银行2024-12-31合并报表中的资本公积原格，并提供行标签及对应期间表头。

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "additional_paid_in_capital", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 123, "bbox": [354.6000061035156, 490.93736267089844, 452.3999938964844, 505.0976104736328], "table_ordinal": 264, "row": 53, "col": 2}`；行标签 `资本公积`；期间 `2024年12月31日`。

> 80,713

## 026. guide50-table_single_hop-ashare-000333-2024-accounts_receivable_net-2024

`train` / `table_single_hop`

定位美的集团2024-12-31合并报表中的四(5)应收账款原格，并提供行标签及对应期间表头。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 275.6479797363281, 338.4700012207031, 288.6079864501953], "table_ordinal": 195, "row": 10, "col": 2}`；行标签 `四(5)应收账款`；期间 `2024`。

> 35,798,974

## 027. guide50-table_single_hop-ashare-000333-2024-contract_assets-2024

`train` / `table_single_hop`

定位美的集团2024-12-31合并报表中的四(9)合同资产原格，并提供行标签及对应期间表头。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "contract_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 314.5279846191406, 338.4700012207031, 327.4879837036133], "table_ordinal": 195, "row": 13, "col": 2}`；行标签 `四(9)合同资产`；期间 `2024`。

> 3,499,556

## 028. guide50-table_single_hop-ashare-000333-2024-deferred_tax_assets-2024

`train` / `table_single_hop`

定位美的集团2024-12-31合并报表中的四(24)递延所得税资产原格，并提供行标签及对应期间表头。

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "deferred_tax_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 599.7879638671875, 338.4700012207031, 612.7629699707031], "table_ordinal": 195, "row": 36, "col": 2}`；行标签 `四(24)递延所得税资产`；期间 `2024`。

> 14,074,278

## 029. guide50-narrative-aapl-2025-1

`train` / `narrative_single_hop`

How does Apple sustain a timely flow of competitive products through R&D, licensing and acquisitions?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[119]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Because the industries in which the Company competes are characterized by rapid technological advances, the Company’s ability to compete successfully depends heavily upon its ability to ensure a continual and timely flow of competitive products, services and technologies to the marketplace. The Company continues to develop new technologies to enhance existing products and services, and to expand the range of its offerings through research and development (“R&D”), licensing of intellectual property and acquisition of third-party businesses and technology.

## 030. guide50-narrative-aapl-2025-2

`train` / `narrative_single_hop`

What geographic characteristics of Apple's sales and supply chain create dependence on global economic conditions?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[149]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> The Company has international operations with sales outside the U.S. representing a majority of the Company’s total net sales. In addition, the Company’s global supply chain is large and complex and a majority of the Company’s supplier facilities, including manufacturing and assembly sites, are located outside the U.S. As a result, the Company’s operations and performance depend significantly on global and regional economic conditions.

## 031. guide50-narrative-aapl-2025-3

`train` / `narrative_single_hop`

What uncertainty does Apple disclose about obtaining or renewing third-party intellectual property licences?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[126]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> In addition to Company-owned intellectual property, many of the Company’s products and services include technology or intellectual property that must be licensed from third parties. It may be necessary in the future to seek or renew licenses relating to various aspects of the Company’s products, processes and services. While the Company has generally been able to obtain such licenses on commercially reasonable terms in the past, there is no guarantee that such licenses could be obtained in the future on reasonable terms or at all.

## 032. guide50-narrative-tsla-2024-1

`train` / `narrative_single_hop`

How does Tesla describe its proprietary battery-cell development in relation to supply, energy density and cost?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[84]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We maintain extensive testing and R&D capabilities for battery cells, packs and systems, and have built an expansive body of knowledge on lithium-ion cell chemistry types and performance characteristics. In order to enable a greater supply of cells for our products with higher energy density at lower costs, we have developed a new proprietary lithium-ion battery cell and improved manufacturing processes.

## 033. guide50-narrative-tsla-2024-2

`train` / `narrative_single_hop`

How does Tesla describe localizing manufacturing and simulating capabilities before construction?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[102]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We are also expanding our manufacturing operations globally while taking action to localize our vehicle designs and production for particular markets, including country-specific market demands and factory optimizations for local workforces. As we increase our capabilities, particularly in the areas of automation, die-making and line-building, we are also making strides in the simulations modeling these capabilities prior to construction.

## 034. guide50-narrative-tsla-2024-3

`train` / `narrative_single_hop`

Which vehicle technologies, modular design and software capabilities does Tesla reuse in energy storage?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[96]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We leverage many of the component-level technologies from our vehicles in our energy storage products. By taking a modular approach to the design of battery systems, we can optimize manufacturing capacity of our energy storage products. Additionally, our expertise in power electronics enables our battery systems to interconnect with electricity grids while providing fast-acting systems for power injection and absorption. We have also developed software to remotely control and dispatch our energy storage systems.

## 035. guide50-narrative-ashare-000001-2024-1

`train` / `narrative_single_hop`

平安银行在衍生品交易和投资业务中如何识别、计量、监测及控制风险？

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。


必需组 `disclosure`（narrative）：
文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 34, "bbox": [255.0, 132.0, 535.0, 169.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本行在董事会确立的风险偏好和市场风险总体限额框架内，开展包括衍
> 生品的资金交易和投资业务。本行建立了有针对性的风险管理和内部控
> 制体系，有效识别、计量、监测、报告和控制衍生品投资相关风险。

## 036. guide50-narrative-ashare-000001-2024-2

`train` / `narrative_single_hop`

平安银行全面风险治理架构在事前、事中、事后分别采取哪些控制方式？

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。


必需组 `disclosure`（narrative）：
文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 14, "bbox": [70.0, 436.0, 538.0, 578.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 风险控制有力有效本行搭建并持续完善全面风险管理体系，建立垂直集中的风险治理架构，建
> 成覆盖全流程的风险管控机制。事前前瞻引领，以数据驱动风险政策策略制定，动态研判、敏捷调
> 整，引导优质资产投放，从源头降低风险；事中精准预控，通过系统模型自动预警、地面队伍合作
> 管控组成“天眼+地网”，对风险资产早发现、早管控、早化解，有效防范风险生成；事后高效处置，
> 以专业化、生态化、投行化思路创新特殊资产经营模式，通过多元清收处置手段，最大程度收回不
> 良资产，减少最终损失。同时，本行不断提升智慧风控水平，夯实风险数据底座，建设全流程风控
> 平台，以数智化手段进一步精进风险管控能力。

## 037. guide50-narrative-ashare-000001-2024-3

`train` / `narrative_single_hop`

平安银行“三数”工程涵盖哪些数字化维度，并提出哪些运营与信息安全目标？

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。


必需组 `disclosure`（narrative）：
文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 7, "bbox": [70.0, 100.0, 536.0, 157.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> ——推进“三数”工程，深化数字金融。深入推进数字化经营、数字化管理、数字化运营“三
> 数”工程，对内降低运营成本，对外提升客户体验。加强数字创新相关产业金融支持，助力数字经
> 济发展。加强信息安全管理，提高金融服务运营稳定性。

## 038. guide50-narrative-ashare-000333-2024-1

`train` / `narrative_single_hop`

美的智能建筑科技以什么平台为核心，覆盖哪些领域并打通哪些楼宇流？

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。


必需组 `disclosure`（narrative）：
文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 372.0, 542.0, 553.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 美的智能建筑科技业务主要涉及楼宇产品、服务及相关产业，以iBUILDING 美的楼宇数字化服务平台
> 为核心，业务覆盖暖通、电梯、能源、楼宇控制等，产品包括多联机组、大型冷水机组、单元机、机房
> 空调、扶梯、直梯、货梯等以及楼宇自控软件和建筑弱电集成解决方案，利用“楼宇设备设施+数字化
> 技术+产业生态布局”，打通建筑的交通流、信息流、体验流、能源流，以数字化和低碳化技术为楼宇
> 赋能，共建可持续的智慧空间；美的机器人与自动化业务主要围绕未来工厂相关领域，提供包括工业机
> 器人、物流自动化系统及传输系统解决方案，以及面向医疗、娱乐、新消费领域的相关解决方案等；此
> 外，还包括在健康医疗领域致力于医学影像技术创新并为临床提供优质医学影像产品和服务的万东医疗，
> 以及在智慧物流领域为客户提供端到端数智化供应链解决方案的安得智联。

## 039. guide50-narrative-ashare-000333-2024-2

`train` / `narrative_single_hop`

美的期货与外汇资金业务披露了哪些市场风险及对应的资金和交易控制措施？

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。


必需组 `disclosure`（narrative）：
文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 58, "bbox": [279.0, 72.0, 535.0, 331.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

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

## 040. guide50-narrative-ashare-000333-2024-3

`train` / `narrative_single_hop`

美的四大战略主轴如何通过研发、用户直达、数字化智能化及区域突破落实？

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。


必需组 `disclosure`（narrative）：
文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 560.0, 542.0, 765.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 面对数字互联网时代对产品和服务的
> 更高要求，美的持续推动“科技领先、用户直达、数智驱动、全球突破”四大战略主轴，打造新时代的美
> 的。其中，通过构建研发规模优势，加大对核心、前沿技术的布局和投入，实现科技领先；通过与用户
> 直接联系互动，重塑产品服务及业务模式，实现用户直达；通过全面数字化全面智能化，内部提升效率
> 和外部紧抓用户，实现数智驱动；通过在重点区域寻求市场、渠道和商业模式等维度突破，服务全球用
> 户，实现全球突破。

## 041. guide50-diagnostic-aapl-2025-cff_financing-2025-09-27

`train` / `diagnostic`

What is Apple's consolidated Cash used in financing activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: How does Apple sustain a timely flow of competitive products through R&D, licensing and acquisitions?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "cff_financing", "scope": "consolidated", "period_type": "duration", "period_start": "2024-09-29", "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-120686**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 37, "col": 3}`；行标签 `Cash used in financing activities`；期间 `September 27,2025`。

> (120,686)


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[119]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Because the industries in which the Company competes are characterized by rapid technological advances, the Company’s ability to compete successfully depends heavily upon its ability to ensure a continual and timely flow of competitive products, services and technologies to the marketplace. The Company continues to develop new technologies to enhance existing products and services, and to expand the range of its offerings through research and development (“R&D”), licensing of intellectual property and acquisition of third-party businesses and technology.

## 042. guide50-diagnostic-aapl-2025-cfi_investing-2025-09-27

`train` / `diagnostic`

What is Apple's consolidated Cash generated by investing activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: What geographic characteristics of Apple's sales and supply chain create dependence on global economic conditions?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "cfi_investing", "scope": "consolidated", "period_type": "duration", "period_start": "2024-09-29", "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **15195**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 27, "col": 3}`；行标签 `Cash generated by investing activities`；期间 `September 27,2025`。

> 15,195


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[149]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> The Company has international operations with sales outside the U.S. representing a majority of the Company’s total net sales. In addition, the Company’s global supply chain is large and complex and a majority of the Company’s supplier facilities, including manufacturing and assembly sites, are located outside the U.S. As a result, the Company’s operations and performance depend significantly on global and regional economic conditions.

## 043. guide50-diagnostic-aapl-2025-cfo_operating-2025-09-27

`train` / `diagnostic`

What is Apple's consolidated Cash generated by operating activities for 2025-09-27, in the report's original units? Also provide the source disclosure answering: What uncertainty does Apple disclose about obtaining or renewing third-party intellectual property licences?

原文：[aapl-2025](../../../../backend/var/samples/html/aapl-10k.htm)；SHA `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

财务身份：`{"document_id": "aapl-2025", "entity_key": "320193", "metric_code": "cfo_operating", "scope": "consolidated", "period_type": "duration", "period_start": "2024-09-29", "period_end": "2025-09-27", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **111482**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `aapl-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 18, "col": 3}`；行标签 `Cash generated by operating activities`；期间 `September 27,2025`。

> 111,482


必需组 `disclosure`（narrative）：
文档 `aapl-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[126]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> In addition to Company-owned intellectual property, many of the Company’s products and services include technology or intellectual property that must be licensed from third parties. It may be necessary in the future to seek or renew licenses relating to various aspects of the Company’s products, processes and services. While the Company has generally been able to obtain such licenses on commercially reasonable terms in the past, there is no guarantee that such licenses could be obtained in the future on reasonable terms or at all.

## 044. guide50-diagnostic-tsla-2024-basic_eps-2024-12-31

`train` / `diagnostic`

What is Tesla's consolidated Basic for 2024-12-31, in the report's original units? Also provide the source disclosure answering: How does Tesla describe its proprietary battery-cell development in relation to supply, energy density and cost?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "basic_eps", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "per_share", "scale": 1, "currency": "USD", "authority": "statement"}`。
标准值 **2.23**；单位 `per_share` × `1`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 35, "col": 4}`；行标签 `Basic`；期间 `2024`。

> 2.23


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[84]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We maintain extensive testing and R&D capabilities for battery cells, packs and systems, and have built an expansive body of knowledge on lithium-ion cell chemistry types and performance characteristics. In order to enable a greater supply of cells for our products with higher energy density at lower costs, we have developed a new proprietary lithium-ion battery cell and improved manufacturing processes.

## 045. guide50-diagnostic-tsla-2024-cff_financing-2024-12-31

`train` / `diagnostic`

What is Tesla's consolidated Net cash provided by (used in) financing activities for 2024-12-31, in the report's original units? Also provide the source disclosure answering: How does Tesla describe localizing manufacturing and simulating capabilities before construction?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "cff_financing", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **3853**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 43, "col": 3}`；行标签 `Net cash provided by (used in) financing activities`；期间 `2024`。

> 3,853


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[102]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We are also expanding our manufacturing operations globally while taking action to localize our vehicle designs and production for particular markets, including country-specific market demands and factory optimizations for local workforces. As we increase our capabilities, particularly in the areas of automation, die-making and line-building, we are also making strides in the simulations modeling these capabilities prior to construction.

## 046. guide50-diagnostic-tsla-2024-cfi_investing-2024-12-31

`train` / `diagnostic`

What is Tesla's consolidated Net cash used in investing activities for 2024-12-31, in the report's original units? Also provide the source disclosure answering: Which vehicle technologies, modular design and software capabilities does Tesla reuse in energy storage?

原文：[tsla-2024](../../../../backend/var/samples/html/tsla-10k.htm)；SHA `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff`。

财务身份：`{"document_id": "tsla-2024", "entity_key": "1318605", "metric_code": "cfi_investing", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-18787**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `tsla-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 26, "row": 32, "col": 3}`；行标签 `Net cash used in investing activities`；期间 `2024`。

> (18,787)


必需组 `disclosure`（narrative）：
文档 `tsla-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[96]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We leverage many of the component-level technologies from our vehicles in our energy storage products. By taking a modular approach to the design of battery systems, we can optimize manufacturing capacity of our energy storage products. Additionally, our expertise in power electronics enables our battery systems to interconnect with electricity grids while providing fast-acting systems for power injection and absorption. We have also developed software to remotely control and dispatch our energy storage systems.

## 047. guide50-diagnostic-ashare-000001-legacy-039

`train` / `diagnostic`

平安银行年度结束于2024-12-31的合并口径经营活动产生的现金流量净额是多少？请按报告原单位作答。 同时给出原文证据回答：平安银行在衍生品交易和投资业务中如何识别、计量、监测及控制风险？

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "cfo_operating", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **63336**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [384.7200012207031, 505.82000732421875, 482.5199890136719, 516.0152587890625], "table_ordinal": 276, "row": 27, "col": 2}`；行标签 `经营活动产生的现金流量净额`；期间 `2024年度`。

> 63,336


必需组 `disclosure`（narrative）：
文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 34, "bbox": [255.0, 132.0, 535.0, 169.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本行在董事会确立的风险偏好和市场风险总体限额框架内，开展包括衍
> 生品的资金交易和投资业务。本行建立了有针对性的风险管理和内部控
> 制体系，有效识别、计量、监测、报告和控制衍生品投资相关风险。

## 048. guide50-diagnostic-ashare-000001-legacy-024

`train` / `diagnostic`

平安银行截至2024-12-31的合并口径递延所得税资产是多少？请按报告原单位作答。 同时给出原文证据回答：平安银行全面风险治理架构在事前、事中、事后分别采取哪些控制方式？

原文：[ashare-000001-2024](../../../../backend/var/samples/a-share/000001-annual.pdf)；SHA `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。

财务身份：`{"document_id": "ashare-000001-2024", "entity_key": "sz000001", "metric_code": "deferred_tax_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **52329**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000001-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 122, "bbox": [384.4800109863281, 434.29762268066406, 482.2799987792969, 448.33712005615234], "table_ordinal": 264, "row": 22, "col": 2}`；行标签 `递延所得税资产`；期间 `2024年12月31日`。

> 52,329


必需组 `disclosure`（narrative）：
文档 `ashare-000001-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 14, "bbox": [70.0, 436.0, 538.0, 578.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 风险控制有力有效本行搭建并持续完善全面风险管理体系，建立垂直集中的风险治理架构，建
> 成覆盖全流程的风险管控机制。事前前瞻引领，以数据驱动风险政策策略制定，动态研判、敏捷调
> 整，引导优质资产投放，从源头降低风险；事中精准预控，通过系统模型自动预警、地面队伍合作
> 管控组成“天眼+地网”，对风险资产早发现、早管控、早化解，有效防范风险生成；事后高效处置，
> 以专业化、生态化、投行化思路创新特殊资产经营模式，通过多元清收处置手段，最大程度收回不
> 良资产，减少最终损失。同时，本行不断提升智慧风控水平，夯实风险数据底座，建设全流程风控
> 平台，以数智化手段进一步精进风险管控能力。

## 049. guide50-diagnostic-ashare-000333-2024-goodwill-2024

`train` / `diagnostic`

美的集团截至2024-12-31的合并口径四(22)商誉是多少？请按报告原单位作答。 同时给出原文证据回答：美的智能建筑科技以什么平台为核心，覆盖哪些领域并打通哪些楼宇流？

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "goodwill", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **29581014**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 573.8679809570312, 338.4700012207031, 586.8279724121094], "table_ordinal": 195, "row": 34, "col": 2}`；行标签 `四(22)商誉`；期间 `2024`。

> 29,581,014


必需组 `disclosure`（narrative）：
文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 12, "bbox": [54.0, 372.0, 542.0, 553.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 美的智能建筑科技业务主要涉及楼宇产品、服务及相关产业，以iBUILDING 美的楼宇数字化服务平台
> 为核心，业务覆盖暖通、电梯、能源、楼宇控制等，产品包括多联机组、大型冷水机组、单元机、机房
> 空调、扶梯、直梯、货梯等以及楼宇自控软件和建筑弱电集成解决方案，利用“楼宇设备设施+数字化
> 技术+产业生态布局”，打通建筑的交通流、信息流、体验流、能源流，以数字化和低碳化技术为楼宇
> 赋能，共建可持续的智慧空间；美的机器人与自动化业务主要围绕未来工厂相关领域，提供包括工业机
> 器人、物流自动化系统及传输系统解决方案，以及面向医疗、娱乐、新消费领域的相关解决方案等；此
> 外，还包括在健康医疗领域致力于医学影像技术创新并为临床提供优质医学影像产品和服务的万东医疗，
> 以及在智慧物流领域为客户提供端到端数智化供应链解决方案的安得智联。

## 050. guide50-diagnostic-ashare-000333-2024-intangible_assets-2024

`train` / `diagnostic`

美的集团截至2024-12-31的合并口径四(21)无形资产是多少？请按报告原单位作答。 同时给出原文证据回答：美的期货与外汇资金业务披露了哪些市场风险及对应的资金和交易控制措施？

原文：[ashare-000333-2024](../../../../backend/var/samples/a-share/000333-annual.pdf)；SHA `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9`。

财务身份：`{"document_id": "ashare-000333-2024", "entity_key": "sz000333", "metric_code": "intangible_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **17008978**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-000333-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [276.04998779296875, 560.907958984375, 338.4700012207031, 573.8679809570312], "table_ordinal": 195, "row": 33, "col": 2}`；行标签 `四(21)无形资产`；期间 `2024`。

> 17,008,978


必需组 `disclosure`（narrative）：
文档 `ashare-000333-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 58, "bbox": [279.0, 72.0, 535.0, 331.0], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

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

## 051. public160-narrative-amzn-2025-1

`train` / `narrative_single_hop`

Which three operating segments does Amazon use to evaluate business performance and manage operations?

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。


必需组 `disclosure`（narrative）：
文档 `amzn-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[65]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We have organized our operations into three segments: North America, International, and Amazon Web Services (“AWS”). These segments reflect the way the Company evaluates its business performance and manages its operations. Information on our net sales is contained in Item 8 of Part II, “Financial Statements and Supplementary Data — Note 10 — Segment Information.”

## 052. public160-narrative-amzn-2025-2

`train` / `narrative_single_hop`

How do Amazon stores serve consumers through selection, price, convenience, devices and Prime subscriptions?

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。


必需组 `disclosure`（narrative）：
文档 `amzn-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[67]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We serve consumers through our online and physical stores and focus on selection, price, and convenience. We design our stores to enable hundreds of millions of unique products to be sold by us and by third parties across dozens of product categories. Customers access our offerings through our websites, mobile apps, Alexa, devices, streaming, and physically visiting our stores. We also manufacture and sell electronic devices, including Kindle, Fire tablet, Fire TV, Echo, Ring, Blink, and eero, and we develop and produce media content. We seek to offer our customers low prices, fast and free delivery, easy-to-use functionality, and timely customer service. In addition, we offer subscription services such as Amazon Prime, a membership program that includes fast, free shipping on tens of millions of items, access to award-winning movies and series, live sports, and other benefits.

## 053. public160-narrative-gs-2025-1

`train` / `narrative_single_hop`

Which three business segments does Goldman Sachs report, and what activities generate revenue in each?

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。


必需组 `disclosure`（narrative）：
文档 `gs-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[54]>div[1]>div[10]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We manage and report our activities in three business segments: Global Banking & Markets, Asset & Wealth Management and Platform Solutions. Global Banking & Markets generates revenues from investment banking fees, including advisory, and equity and debt underwriting fees, Fixed Income, Currency and Commodities (FICC) intermediation and financing activities and Equities intermediation and financing activities, as well as relationship lending and acquisition financing (and related hedges), investing activities related to our Global Banking & Markets activities and transaction banking. Asset & Wealth Management generates revenues from management and other fees, incentive fees, private banking and lending and investments. Substantially all of the revenues in Platform Solutions are from activities related to issuing credit cards to and raising deposits from Apple Card customers and related to businesses that have been exited.

## 054. public160-narrative-gs-2025-2

`train` / `narrative_single_hop`

How does Goldman Sachs explain market-making liquidity, price discovery and the inventory held to serve clients and manage risk?

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。


必需组 `disclosure`（narrative）：
文档 `gs-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[58]>div[1]>div[3]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> As a market maker, we provide prices to clients globally across thousands of products in all major asset classes and markets. At times, we take the other side of transactions ourselves if a buyer or seller is not readily available, and at other times we connect our clients to other parties who want to transact. Our willingness to make markets, commit capital and take risk in a broad range of products is crucial to our client relationships. Market makers provide liquidity and play a critical role in price discovery, which contributes to the overall efficiency of the capital markets. In connection with our market-making activities, we maintain (i) market-making positions, typically for a short period of time, in response to, or in anticipation of, client demand, and (ii) positions to actively manage our risk exposures that arise from these market-making activities (collectively, inventory).

## 055. public160-narrative-wmt-2025-1

`train` / `narrative_single_hop`

How does Walmart distinguish its everyday low price philosophy from its everyday low cost commitment?

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。


必需组 `disclosure`（narrative）：
文档 `wmt-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[101]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Our strategy is to make every day easier for busy families, operate with discipline, sharpen our culture and become more digital, and make trust a competitive advantage. Making life easier for busy families includes our commitment to price leadership, which has been and will remain a cornerstone of our business, as well as increasing convenience to save our customers time. By leading on price, we earn the trust of our customers every day by providing a broad assortment of quality merchandise and services at everyday low prices ("EDLP"). EDLP is our pricing philosophy under which we price items at a low price every day so our customers trust that our prices will not change under frequent promotional activity. Everyday low cost ("EDLC") is our commitment to control expenses so our cost savings can be passed along to our customers.

## 056. public160-narrative-wmt-2025-2

`train` / `narrative_single_hop`

How does Walmart distribute general merchandise, perishables and eCommerce orders through facilities, carriers and stores?

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。


必需组 `disclosure`（narrative）：
文档 `wmt-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[129]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Distribution. We continue to invest in supply chain automation and utilize a total of 164 distribution facilities which are located strategically throughout the U.S. For fiscal 2025, the majority of Walmart U.S.'s purchases of store merchandise were shipped through these facilities, while most of the remaining store merchandise we purchased was shipped directly from suppliers. General merchandise and dry grocery merchandise is transported primarily through the segment's private truck fleet; however, we contract with common carriers to transport the majority of our perishable grocery merchandise. We ship merchandise purchased by customers on our eCommerce platforms by a number of methods from multiple locations by leveraging our ability to deliver directly from stores and shipping from our 29 dedicated eCommerce fulfillment centers.

## 057. public160-narrative-intc-2024-1

`train` / `narrative_single_hop`

How does Intel combine proprietary in-house manufacturing with third-party foundry capacity, and why?

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。


必需组 `disclosure`（narrative）：
文档 `intc-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[129]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Our product offerings are predominantly manufactured in our own manufacturing facilities using our proprietary process technologies. In recent years, however, we have strategically utilized third-party foundry manufacturing capacity where advantageous for cost, performance, schedule, or other reasons. This provides increased flexibility and scale, including in recent years the ability to continue to offer various products at the most performant end of the product spectrum where we did not yet have comparable process technologies in-house.

## 058. public160-narrative-ashare-601318-2024-1

`train` / `narrative_single_hop`

中国平安如何建立全面风险管理体系，并通过哪些识别、计量及控制环节支持业务发展？

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。


必需组 `disclosure`（narrative）：
文档 `ashare-601318-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 79, "bbox": [42.51969909667969, 233.44448852539062, 552.0994873046875, 284.240478515625], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 平安成立三十多年以来，一直将风险管理视为经营管理活动和业务活动的核心内容之一，稳步建立与集团战略相匹配、与业务
> 特点相结合的全面风险管理体系，不断完善风险管理组织架构，规范风险管理流程，采取定性和定量相结合的风险管理方法，
> 进行风险的识别、计量、评估、监测、报告、控制和缓释等工作，在风险可控的前提下，促进本集团各类业务持续健康发展，
> 为建设成为国际领先的“综合金融+医疗养老” 服务集团的战略目标保驾护航。

## 059. public160-narrative-ashare-601318-2024-2

`train` / `narrative_single_hop`

中国平安的风险管理组织体系中，董事会、管理层、专业委员会及业务条线分别怎样参与？

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。


必需组 `disclosure`（narrative）：
文档 `ashare-601318-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 79, "bbox": [42.51969909667969, 381.94451904296875, 552.0994873046875, 419.2405090332031], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本集团积极落实《中华人民共和国公司法》等相关法律法规、监管规定和《公司章程》等相关公司制度对风险治理的要求，形成
> 了由集团董事会负最终责任，管理层直接领导，以相关专业委员会为依托，各职能部门密切配合，覆盖各成员公司及业务条线
> 的风险管理组织体系。

## 060. public160-narrative-ashare-600276-2024-1

`train` / `narrative_single_hop`

恒瑞医药根据生产经营特点制定的具体会计政策和估计主要涉及哪些领域？

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。


必需组 `disclosure`（narrative）：
文档 `ashare-600276-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 157, "bbox": [63.86399841308594, 121.14892578125, 505.7577209472656, 158.94891357421875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本公司根据实际生产经营特点制定了具体会计政策和会计估计，主要体现在应收款项坏账准
> 备、存货计价方法、存货跌价准备、固定资产折旧、无形资产摊销、开发阶段支出资本化条件、
> 开发支出减值准备、收入确认和计量等。

## 061. public160-narrative-ashare-600276-2024-2

`train` / `narrative_single_hop`

恒瑞医药各治疗领域的同行产品毛利率数据分别引用哪些公司及年份的报告？

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。


必需组 `disclosure`（narrative）：
文档 `ashare-600276-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 62, "bbox": [76.19999694824219, 65.948974609375, 722.5, 147.0689697265625], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 肿瘤治疗领域同行业同领域产品毛利率数据来源于微芯生物2023 年年度报告中肿瘤产品的毛利率；
> 代谢和心血管治疗领域同行业同领域产品毛利率数据来源于复星医药2024 年年度报告中代谢及消化系统疾病治疗领域核心产品的毛利率；
> 免疫和呼吸系统治疗领域同行业同领域产品毛利率数据来源于上海医药2023 年年度报告中肿瘤和免疫调节剂产品的毛利率；
> 神经科学治疗领域同行业同领域产品毛利率数据来源于复星医药2024 年年度报告中中枢神经系统疾病治疗领域核心产品的毛利率；
> 造影剂治疗领域同行业同领域产品毛利率数据来源于北陆药业2023 年年度报告中对比剂产品的毛利率。

## 062. public160-narrative-ashare-600031-2024-1

`train` / `narrative_single_hop`

三一重工通过哪些重大事项报告、审议与跟踪措施管理子公司并提升抗风险能力？

原文：[ashare-600031-2024](../../../../backend/var/samples/a-share/600031-annual.pdf)；SHA `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a`。


必需组 `disclosure`（narrative）：
文档 `ashare-600031-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 47, "bbox": [89.90399932861328, 471.1189270019531, 531.3331298828125, 536.158935546875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 公司依据法律、法规、规范性文件及《公司章程》的相关规定，建立健全公司法人治理结构
> 和内部管理制度，加强对子公司的管理控制，明确规定了子公司重大事项报告制度和审议程序，
> 及时跟踪子公司财务状况、生产经营、项目建设等重大事项，确保子公司运作规范、依法经营，
> 提高了公司整体运作效率和抗风险能力，保护投资者合法权益。

## 063. public160-narrative-ashare-600585-2024-1

`train` / `narrative_single_hop`

海螺水泥报告中，控股股东的主要经营业务包括哪些资产经营、建材及工程业务？

原文：[ashare-600585-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600585-2024.pdf)；SHA `9ec252361911db404539df2230d83ef1b263f169753e48438657e8c8a36facef`。


必需组 `disclosure`（narrative）：
文档 `ashare-600585-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 90, "bbox": [70.91999816894531, 249.4116973876953, 524.7589721679688, 346.9716796875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 主要经营业务：
> 资产经营、投资、融资、产权交易，建筑材料、化工产品（除
> 危险品）、电子仪器、仪表、普通机械设备生产销售，电力、
> 运输、仓储、建筑工程、进出口贸易，矿产品（下属公司经营）、
> 金属材料、工艺品、百货销售，物业管理，科技产品开发，技
> 术服务。印刷，承包境外建材行业工程和境内国际招标工程、
> 对外派遣实施上述境外工程的劳务人员。

## 064. public160-narrative-msft-2025-1

`dev` / `narrative_single_hop`

Which cloud-based, support, consulting and advertising services does Microsoft describe in its business overview?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。


必需组 `disclosure`（narrative）：
文档 `msft-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[9]>p[12]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We offer an array of services, including cloud-based solutions that provide customers with software, services, platforms, and content, and we provide solution support and consulting services. We also deliver relevant online advertising to a global audience.

## 065. public160-narrative-msft-2025-2

`dev` / `narrative_single_hop`

Which security, compliance, identity, management and privacy needs do Microsoft integrated AI-driven products address?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。


必需组 `disclosure`（narrative）：
文档 `msft-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[12]>p[2]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We prioritize security above all else and we offer our customers integrated AI-driven products addressing security, compliance, identity, management, and privacy across customers’ multi-cloud, application, and device assets.

## 066. public160-narrative-jpm-2025-1

`dev` / `narrative_single_hop`

How does JPMorgan Chase describe its regulatory jurisdictions and the possible effects of legal challenges to regulations?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。


必需组 `disclosure`（narrative）：
文档 `jpm-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[49]>div[1]>div[2]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> The Firm is subject to extensive and comprehensive regulation under U.S. federal and state laws, as well as the applicable laws of the jurisdictions outside the U.S. in which the Firm does business. From time to time, trade organizations representing the financial services industry and others have filed or may file lawsuits challenging various laws, rules and regulations. Such regulatory challenges may affect the scope, requirements or effective dates of the regulations applicable to the Firm.

## 067. public160-narrative-jpm-2025-2

`dev` / `narrative_single_hop`

Which regulators supervise JPMorgan Chase US broker-dealers, derivatives activities and UK J.P. Morgan Securities?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。


必需组 `disclosure`（narrative）：
文档 `jpm-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[49]>div[1]>div[6]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> JPMorganChase’s U.S. broker-dealers are supervised and regulated by the Securities and Exchange Commission (“SEC”) and the Financial Industry Regulatory Authority (“FINRA”). Subsidiaries of the Firm that engage in certain futures-related and swaps-related activities are supervised and regulated by the Commodity Futures Trading Commission (“CFTC”). J.P. Morgan Securities plc holds a banking license in the U.K. and is regulated by the U.K. Prudential Regulation Authority (the “PRA”) and the U.K. Financial Conduct Authority (“FCA”).

## 068. public160-narrative-meta-2024-1

`dev` / `narrative_single_hop`

What judgment, technical-error and historical-adjustment limitations does Meta disclose for measuring Family metrics?

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。


必需组 `disclosure`（narrative）：
文档 `meta-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[90]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> While these numbers are based on what we believe to be reasonable estimates of our user base for the applicable period of measurement, there are inherent challenges in measuring usage of our products across large online and mobile populations around the world. The methodologies used to measure these metrics require significant judgment and are also susceptible to algorithm or other technical errors. In addition, we are continually seeking to improve our estimates of our user base, and such estimates may change due to improvements or changes in our methodology. We regularly review our processes for calculating these metrics, and from time to time we discover inaccuracies in our metrics or make adjustments to improve their accuracy, which can result in adjustments to our historical metrics. Our ability to recalculate our historical metrics may be impacted by data limitations or other factors that require us to apply different methodologies for such adjustments. We generally do not intend to update previously disclosed Family metrics for any such inaccuracies or adjustments that are within the error margins disclosed below.

## 069. public160-narrative-meta-2024-2

`dev` / `narrative_single_hop`

How do Meta AI investments support content ranking, discovery, advertisers, generative experiences and product development?

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。


必需组 `disclosure`（narrative）：
文档 `meta-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[120]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Across our work, we are innovating in artificial intelligence (AI) technologies to build new experiences that help make our platform more social, useful, and immersive. Our AI investments support initiatives across our products and services, helping power the systems that rank content in our apps, our discovery engine that recommends relevant content, the tools advertisers use to reach customers, the development of new generative AI experiences, and the tools that make our product development more efficient and productive. For example, Meta AI is an assistant that's available across our apps, on Ray-Ban Meta AI glasses and on the web. It's designed to help people learn, get things done, create content, and connect with others to make the most of every moment.

## 070. public160-narrative-adbe-2024-1

`dev` / `narrative_single_hop`

What creative-content and document-productivity capabilities and product families make up Adobe Digital Media?

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。


必需组 `disclosure`（narrative）：
文档 `adbe-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[82]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> These segments provide Adobe’s senior management with a comprehensive financial view of our key businesses. Our segments are aligned around our two strategic growth opportunities further described below, and our legacy products, services and solutions are contained within the third segment, Publishing and Advertising.

## 071. public160-narrative-adbe-2024-2

`dev` / `narrative_single_hop`

How does Adobe Experience Platform underpin Digital Experience through customer profiles and personalized experiences?

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。


必需组 `disclosure`（narrative）：
文档 `adbe-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[88]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> In today’s digital world, content and digital documents are fueling the global economy, and productivity, design and creativity have never been more relevant, providing a significant market opportunity for Adobe in digital media. Everyone has a story to tell and needs products and services at their fingertips to tell those stories on an ever-increasing number of canvases. AI- and generative AI-powered technologies are increasing this opportunity by growing the demand for and production of content. This shift is changing how creative professionals work by accelerating their processes, increasing their productivity, and allowing them to explore and create in new fields, while empowering new creators by dramatically lowering barriers to creativity. At the same time, creativity is increasingly a team effort that is redefining productivity, making quick and easy collaboration even more critical to every company’s success. Adobe is driving innovation to shape these trends, democratize creativity, empower individuals to create wherever inspiration strikes and enable more effective collaboration between creators and stakeholders.

## 072. public160-narrative-ashare-600519-2024-1

`dev` / `narrative_single_hop`

贵州茅台主要生产和销售什么产品，其营销网络覆盖怎样的市场范围？

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。


必需组 `disclosure`（narrative）：
文档 `ashare-600519-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 7, "bbox": [89.90399932861328, 673.2289428710938, 531.7977294921875, 711.0289306640625], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 公司主要业务是茅台酒及系列酒的生产与销售。主导产品“贵州茅台酒”是我国大曲酱香型
> 白酒的鼻祖和典型代表，集国家地理标志产品、有机食品和国家非物质文化遗产于一身，公司营
> 销网络覆盖国内市场及五大洲64 个国家和地区。

## 073. public160-narrative-ashare-600519-2024-2

`dev` / `narrative_single_hop`

贵州茅台如何通过质量管控、传统工艺、基酒资源及勾兑技艺形成产品品质优势？

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。


必需组 `disclosure`（narrative）：
文档 `ashare-600519-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 20, "bbox": [89.90399932861328, 498.95892333984375, 531.8130493164062, 577.5588989257812], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 2.公司竞争优势。
> 一是产品品质卓越。公司坚守“质量是生命之魂”，实施全域、全链、全员质量管控，大力
> 维护平衡、独特的产区生态。传承“料精、艺好、器美”传统生产工艺，每一批次产品都利用长
> 期贮存的基酒资源、应用高超精湛的勾兑技艺，打造基酒多样性风格，形成贵州茅台酒典型风味
> 品质表达。坚持30 道工序165 个环节精益求精、精雕细琢，永葆卓越品质，树牢在变局中谋发展
> 的根本优势。

## 074. public160-narrative-ashare-600036-2024-1

`dev` / `narrative_single_hop`

招商银行如何以严格管理和守正创新双轮驱动高质量发展？

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。


必需组 `disclosure`（narrative）：
文档 `ashare-600036-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 8, "bbox": [56.70170593261719, 455.2875061035156, 538.59765625, 529.267578125], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 强化管理创新双轮驱动，打造高质量发展新模式。我们顺应经济增长模式转变，积极应对银行业进入低利率、低利差时
> 期，筑牢管理之盾，铸利创新之矛。以严格管理夯实高质量发展基础。加快打造规范、精细、赋能、系统、科学的管理
> 体系，优化资产负债管理，全面落地资本新规；加强全成本管理，过“紧日子”，扎实推动降本增效；深化组织变革，
> 成立零售客群部，推进分行经营体制改革和综合支行改革；加强运营管理，开展“营+”系列服务，升级智慧运营模式。
> 以守正创新增强高质量发展动能。围绕“国家所需、客户所求”，加快人工智能、云计算、大数据等科技创新，升级智
> 能财富助理“小招”，升级闪电贷、招企贷、科创贷等产品，推动产品、服务、机制、流程等不断创新优化。

## 075. public160-narrative-ashare-600036-2024-2

`dev` / `narrative_single_hop`

招商银行如何建设堡垒式风险合规体系，并加强重点领域、防线及数智化风控？

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。


必需组 `disclosure`（narrative）：
文档 `ashare-600036-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 10, "bbox": [56.68951416015625, 219.33909606933594, 538.6651000976562, 262.8451232910156], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 坚持风险为本、合规优先，筑牢堡垒式全面风险与合规管理体系。我们加强全面风险与合规管理体系建设，努力推进风
> 险合规管理横到边、竖到底、全覆盖、无死角。加强重点领域风险防范化解，结合城市房地产融资协调机制和一揽子化
> 债政策，强化房地产和地方政府类业务管理。夯实风险合规管理基础，筑牢风险管理“三道防线”，加强风险合规队伍
> 建设，持续深化制裁合规和洗钱风险管控，不断提升数智化风控能力。全行资产质量保持稳定，牢牢守住了风险底线。

## 076. public160-narrative-ashare-002594-2024-1

`dev` / `narrative_single_hop`

比亚迪报告如何描述CTB电池车身融合技术对车身结构、空间利用及安全性能的作用？

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。


必需组 `disclosure`（narrative）：
文档 `ashare-002594-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 28, "bbox": [103.0999984741211, 164.3689727783203, 198.77000427246094, 293.3990173339844], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> CTB 技术是公司全球首
> 创的一种车身和电池系
> 统深度融合技术。它利
> 用刀片电池的安全性来
> 支撑车身结构的轻量化,
> 并提高整车的集成度,从
> 而提升空间利用率,提高
> 车辆的燃油经济性和安
> 全性能表现，给新能源
> 车型产品带来全方位提
> 升。

## 077. public160-narrative-ashare-002594-2024-2

`dev` / `narrative_single_hop`

比亚迪如何利用极端工况模拟研究电池破坏机制，并控制底部失效及热失控扩散风险？

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。


必需组 `disclosure`（narrative）：
文档 `ashare-002594-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 28, "bbox": [301.6300048828125, 308.6390075683594, 442.41998291015625, 413.63897705078125], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 基于极端工况场景模拟台架，研究
> 动力电池系统在极端工况下的动力
> 电池破坏机制，开发包含极端工况
> 下的全方位安全防护技术，解决底
> 部极端工况下动力电池的失效安全
> 问题；构建针对热失控扩展抑制技
> 术体系，解决热失控蔓延带来的安
> 全问题，实现极端工况下热扩散风
> 险高度可控。

## 078. public160-narrative-ashare-600660-2024-1

`dev` / `narrative_single_hop`

福耀玻璃的主要产品、全球化经营模式及与客户同步设计制造服务的方式是什么？

原文：[ashare-600660-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600660-2024.pdf)；SHA `5e184ffd29c5f467bbffea158b3bb7c0be3a4f5959b33d1d633671c204dbbab1`。


必需组 `disclosure`（narrative）：
文档 `ashare-600660-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 11, "bbox": [89.90399932861328, 124.62896728515625, 531.8200073242188, 216.908935546875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> （一）公司业务的审视
> 公司的主营业务是为各种交通运输工具提供安全玻璃、汽车饰件全解决方案，包括汽车级浮
> 法玻璃、汽车玻璃、机车玻璃、行李架、车窗饰件相关的设计、生产、销售及服务，公司的经营
> 模式为全球化研发、设计、制造、配送及售后服务，奉行技术领先和快速反应的品牌发展战略，
> 与客户一道同步设计、制造、服务、专注于产业生态链的完善，系统地、专业地、快速地响应客
> 户日新月异的需求，为客户创造价值。福耀是一家社会责任感强烈、互利共赢、安全环保、科技
> 创新的绿色发展型企业。

## 079. public160-structured-amzn-2025-cash_and_equivalents-2025-12-31

`train` / `structured`

What is Amazon's consolidated Cash and cash equivalents as of 2025-12-31, in original report units?

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **86810**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 5, "col": 10}`；行标签 `Cash and cash equivalents`；期间 `2025`。

> 86,810

## 080. public160-delta-amzn-2025

`train` / `structured`

What is the change in Amazon's consolidated total assets from 2024-12-31 to 2025-12-31? Provide both source cells in original units.

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **193148**；单位 `million` × `1000000`；币种 `USD`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`；行标签 `Total assets`；期间 `2025`。

> 818,042


必需组 `base`（calc）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`；行标签 `Total assets`；期间 `2024`。

> 624,894

## 081. public160-table_single_hop-amzn-2025-inventories-2025-12-31

`train` / `table_single_hop`

Locate the consolidated Inventories source cell as of 2025-12-31, its row label and period header in Amazon.

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 7, "col": 9}`；行标签 `Inventories`；期间 `2025`。

> 38,325

## 082. public160-table_single_hop-amzn-2025-accounts_payable-2025-12-31

`train` / `table_single_hop`

Locate the consolidated Accounts payable source cell as of 2025-12-31, its row label and period header in Amazon.

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 17, "col": 10}`；行标签 `Accounts payable`；期间 `2025`。

> 121,909

## 083. public160-diagnostic-amzn-2025-accounts_receivable_net-2025-12-31

`train` / `diagnostic`

What is Amazon's consolidated Accounts receivable, net and other as of 2025-12-31, in original report units? Also provide source evidence for: Which three operating segments does Amazon use to evaluate business performance and manage operations?

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **67729**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 8, "col": 9}`；行标签 `Accounts receivable, net and other`；期间 `2025`。

> 67,729


必需组 `disclosure`（narrative）：
文档 `amzn-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[65]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We have organized our operations into three segments: North America, International, and Amazon Web Services (“AWS”). These segments reflect the way the Company evaluates its business performance and manages its operations. Information on our net sales is contained in Item 8 of Part II, “Financial Statements and Supplementary Data — Note 10 — Segment Information.”

## 084. public160-diagnostic-amzn-2025-additional_paid_in_capital-2025-12-31

`train` / `diagnostic`

What is Amazon's consolidated Additional paid-in capital as of 2025-12-31, in original report units? Also provide source evidence for: How do Amazon stores serve consumers through selection, price, convenience, devices and Prime subscriptions?

原文：[amzn-2025](../../../../backend/var/samples/html-new/amzn-10k.htm)；SHA `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

财务身份：`{"document_id": "amzn-2025", "entity_key": "1018724", "metric_code": "additional_paid_in_capital", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **140024**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `amzn-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 29, "col": 9}`；行标签 `Additional paid-in capital`；期间 `2025`。

> 140,024


必需组 `disclosure`（narrative）：
文档 `amzn-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[67]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We serve consumers through our online and physical stores and focus on selection, price, and convenience. We design our stores to enable hundreds of millions of unique products to be sold by us and by third parties across dozens of product categories. Customers access our offerings through our websites, mobile apps, Alexa, devices, streaming, and physically visiting our stores. We also manufacture and sell electronic devices, including Kindle, Fire tablet, Fire TV, Echo, Ring, Blink, and eero, and we develop and produce media content. We seek to offer our customers low prices, fast and free delivery, easy-to-use functionality, and timely customer service. In addition, we offer subscription services such as Amazon Prime, a membership program that includes fast, free shipping on tens of millions of items, access to award-winning movies and series, live sports, and other benefits.

## 085. public160-structured-gs-2025-cash_and_equivalents-2025-12-31

`train` / `structured`

What is Goldman Sachs's consolidated Cash and cash equivalents as of 2025-12-31, in original report units?

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。

财务身份：`{"document_id": "gs-2025", "entity_key": "886982", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **164259**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `gs-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 235, "row": 5, "col": 4}`；行标签 `Cash and cash equivalents`；期间 `2025`。

> 164,259

## 086. public160-structured-gs-2025-total_assets-2025-12-31

`train` / `structured`

What is Goldman Sachs's consolidated Total assets as of 2025-12-31, in original report units?

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。

财务身份：`{"document_id": "gs-2025", "entity_key": "886982", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **1809320**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `gs-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 235, "row": 17, "col": 4}`；行标签 `Total assets`；期间 `2025`。

> 1,809,320

## 087. public160-table_single_hop-gs-2025-total_liabilities-2025-12-31

`train` / `table_single_hop`

Locate the consolidated Total liabilities source cell as of 2025-12-31, its row label and period header in Goldman Sachs.

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。

财务身份：`{"document_id": "gs-2025", "entity_key": "886982", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `gs-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 235, "row": 30, "col": 3}`；行标签 `Total liabilities`；期间 `2025`。

> 1,684,348

## 088. public160-table_single_hop-gs-2025-additional_paid_in_capital-2025-12-31

`train` / `table_single_hop`

Locate the consolidated Additional paid-in capital source cell as of 2025-12-31, its row label and period header in Goldman Sachs.

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。

财务身份：`{"document_id": "gs-2025", "entity_key": "886982", "metric_code": "additional_paid_in_capital", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `gs-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 235, "row": 37, "col": 3}`；行标签 `Additional paid-in capital`；期间 `2025`。

> 61,906

## 089. public160-diagnostic-gs-2025-basic_eps-2025-12-31

`train` / `diagnostic`

What is Goldman Sachs's consolidated Basic for the period ending 2025-12-31, in original report units? Also provide source evidence for: Which three business segments does Goldman Sachs report, and what activities generate revenue in each?

原文：[gs-2025](../../../../backend/var/samples/html-new/gs-10k.htm)；SHA `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141`。

财务身份：`{"document_id": "gs-2025", "entity_key": "886982", "metric_code": "basic_eps", "scope": "consolidated", "period_type": "duration", "period_start": "2025-01-01", "period_end": "2025-12-31", "unit": "per_share", "scale": 1, "currency": "USD", "authority": "statement"}`。
标准值 **51.95**；单位 `per_share` × `1`；币种 `USD`。

必需组 `amount`（fact）：
文档 `gs-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 232, "row": 35, "col": 4}`；行标签 `Basic`；期间 `2025`。

> 51.95


必需组 `disclosure`（narrative）：
文档 `gs-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[54]>div[1]>div[10]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We manage and report our activities in three business segments: Global Banking & Markets, Asset & Wealth Management and Platform Solutions. Global Banking & Markets generates revenues from investment banking fees, including advisory, and equity and debt underwriting fees, Fixed Income, Currency and Commodities (FICC) intermediation and financing activities and Equities intermediation and financing activities, as well as relationship lending and acquisition financing (and related hedges), investing activities related to our Global Banking & Markets activities and transaction banking. Asset & Wealth Management generates revenues from management and other fees, incentive fees, private banking and lending and investments. Substantially all of the revenues in Platform Solutions are from activities related to issuing credit cards to and raising deposits from Apple Card customers and related to businesses that have been exited.

## 090. public160-structured-wmt-2025-cash_and_equivalents-2025-01-31

`train` / `structured`

What is Walmart's consolidated Cash and cash equivalents as of 2025-01-31, in original report units?

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。

财务身份：`{"document_id": "wmt-2025", "entity_key": "104169", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **9037**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `wmt-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 51, "row": 5, "col": 7}`；行标签 `Cash and cash equivalents`；期间 `2025`。

> 9,037

## 091. public160-structured-wmt-2025-total_assets-2025-01-31

`train` / `structured`

What is Walmart's consolidated Total assets as of 2025-01-31, in original report units?

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。

财务身份：`{"document_id": "wmt-2025", "entity_key": "104169", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **260823**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `wmt-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 51, "row": 19, "col": 7}`；行标签 `Total assets`；期间 `2025`。

> 260,823

## 092. public160-table_single_hop-wmt-2025-inventories-2025-01-31

`train` / `table_single_hop`

Locate the consolidated Inventories source cell as of 2025-01-31, its row label and period header in Walmart.

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。

财务身份：`{"document_id": "wmt-2025", "entity_key": "104169", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `wmt-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 51, "row": 7, "col": 6}`；行标签 `Inventories`；期间 `2025`。

> 56,435

## 093. public160-table_single_hop-wmt-2025-accounts_payable-2025-01-31

`train` / `table_single_hop`

Locate the consolidated Accounts payable source cell as of 2025-01-31, its row label and period header in Walmart.

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。

财务身份：`{"document_id": "wmt-2025", "entity_key": "104169", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `wmt-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 51, "row": 24, "col": 6}`；行标签 `Accounts payable`；期间 `2025`。

> 58,666

## 094. public160-diagnostic-wmt-2025-additional_paid_in_capital-2025-01-31

`train` / `diagnostic`

What is Walmart's consolidated Capital in excess of par value as of 2025-01-31, in original report units? Also provide source evidence for: How does Walmart distinguish its everyday low price philosophy from its everyday low cost commitment?

原文：[wmt-2025](../../../../backend/var/samples/p1-unseen/wmt-2025.htm)；SHA `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893`。

财务身份：`{"document_id": "wmt-2025", "entity_key": "104169", "metric_code": "additional_paid_in_capital", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **5503**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `wmt-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 51, "row": 44, "col": 6}`；行标签 `Capital in excess of par value`；期间 `2025`。

> 5,503


必需组 `disclosure`（narrative）：
文档 `wmt-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[101]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Our strategy is to make every day easier for busy families, operate with discipline, sharpen our culture and become more digital, and make trust a competitive advantage. Making life easier for busy families includes our commitment to price leadership, which has been and will remain a cornerstone of our business, as well as increasing convenience to save our customers time. By leading on price, we earn the trust of our customers every day by providing a broad assortment of quality merchandise and services at everyday low prices ("EDLP"). EDLP is our pricing philosophy under which we price items at a low price every day so our customers trust that our prices will not change under frequent promotional activity. Everyday low cost ("EDLC") is our commitment to control expenses so our cost savings can be passed along to our customers.

## 095. public160-structured-intc-2024-total_assets-2024-12-28

`train` / `structured`

What is Intel's consolidated Total assets as of 2024-12-28, in original report units?

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。

财务身份：`{"document_id": "intc-2024", "entity_key": "50863", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-28", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **196485**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `intc-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 128, "row": 20, "col": 7}`；行标签 `Total assets`；期间 `Dec 28, 2024`。

> 196,485

## 096. public160-structured-intc-2024-inventories-2024-12-28

`train` / `structured`

What is Intel's consolidated Inventories as of 2024-12-28, in original report units?

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。

财务身份：`{"document_id": "intc-2024", "entity_key": "50863", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-28", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **12198**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `intc-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 128, "row": 8, "col": 6}`；行标签 `Inventories`；期间 `Dec 28, 2024`。

> 12,198

## 097. public160-table_single_hop-intc-2024-accounts_payable-2024-12-28

`train` / `table_single_hop`

Locate the consolidated Accounts payable source cell as of 2024-12-28, its row label and period header in Intel.

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。

财务身份：`{"document_id": "intc-2024", "entity_key": "50863", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-28", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `intc-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 128, "row": 24, "col": 7}`；行标签 `Accounts payable`；期间 `Dec 28, 2024`。

> 12,556

## 098. public160-table_single_hop-intc-2024-accounts_receivable_net-2024-12-28

`train` / `table_single_hop`

Locate the consolidated Accounts receivable, net source cell as of 2024-12-28, its row label and period header in Intel.

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。

财务身份：`{"document_id": "intc-2024", "entity_key": "50863", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-28", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `intc-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 128, "row": 7, "col": 6}`；行标签 `Accounts receivable, net`；期间 `Dec 28, 2024`。

> 3,478

## 099. public160-diagnostic-intc-2024-basic_eps-2024-12-28

`train` / `diagnostic`

What is Intel's consolidated Earnings (loss) per share attributable to Intel—basic for the period ending 2024-12-28, in original report units? Also provide source evidence for: How does Intel combine proprietary in-house manufacturing with third-party foundry capacity, and why?

原文：[intc-2024](../../../../backend/var/p2-data/core-originals-v5/intc-2024.htm)；SHA `0e829907d060940813d5c64c15b3e7f5177e6fc1a4cb0ac40c02972cf292dd61`。

财务身份：`{"document_id": "intc-2024", "entity_key": "50863", "metric_code": "basic_eps", "scope": "consolidated", "period_type": "duration", "period_start": "2023-12-31", "period_end": "2024-12-28", "unit": "per_share", "scale": 1, "currency": "USD", "authority": "statement"}`。
标准值 **-4.38**；单位 `per_share` × `1`；币种 `USD`。

必需组 `amount`（fact）：
文档 `intc-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 122, "row": 18, "col": 7}`；行标签 `Earnings (loss) per share attributable to Intel—basic`；期间 `Dec 28, 2024`。

> (4.38)


必需组 `disclosure`（narrative）：
文档 `intc-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[129]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> Our product offerings are predominantly manufactured in our own manufacturing facilities using our proprietary process technologies. In recent years, however, we have strategically utilized third-party foundry manufacturing capacity where advantageous for cost, performance, schedule, or other reasons. This provides increased flexibility and scale, including in recent years the ability to continue to offer various products at the most performant end of the product spectrum where we did not yet have comparable process technologies in-house.

## 100. public160-structured-ashare-601318-legacy-156

`train` / `structured`

中国平安年度结束于2024-12-31的合并口径五、净利润是多少？按报告原单位作答。

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "net_income", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **146733**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 159, "bbox": [427.8794860839844, 250.45880126953125, 517.04248046875, 259.8509521484375], "table_ordinal": 82, "row": 76, "col": 2}`；行标签 `五、净利润`；期间 `2024年度`。

> 146,733

## 101. public160-delta-ashare-601318-2024

`train` / `structured`

中国平安合并总资产从2023-12-31到2024-12-31的变化额是多少？给出两期原格证据并按原单位作答。

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2023-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **1374410**；单位 `百万` × `1000000`；币种 `CNY`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`；行标签 `资产总计`；期间 `2024年12月31日`。

> 12,957,827


必需组 `base`（calc）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`；行标签 `资产总计`；期间 `2023年12月31日`。

> 11,583,417

## 102. public160-table_single_hop-ashare-601318-legacy-137

`train` / `table_single_hop`

定位中国平安截至2024-12-31合并报表的货币资金原格及行标签、期间表头。

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 179.38507080078125, 495.1959228515625, 188.7529754638672], "table_ordinal": 79, "row": 9, "col": 3}`；行标签 `货币资金`；期间 `2024年12月31日`。

> 683,433

## 103. public160-diagnostic-ashare-601318-legacy-147

`train` / `diagnostic`

中国平安截至2024-12-31的合并口径负债合计是多少？按报告原单位作答。 同时提供原文证据回答：中国平安如何建立全面风险管理体系，并通过哪些识别、计量及控制环节支持业务发展？

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **11653115**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [406.40087890625, 540.2786865234375, 495.1959228515625, 549.6708374023438], "table_ordinal": 79, "row": 107, "col": 3}`；行标签 `负债合计`；期间 `2024年12月31日`。

> 11,653,115


必需组 `disclosure`（narrative）：
文档 `ashare-601318-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 79, "bbox": [42.51969909667969, 233.44448852539062, 552.0994873046875, 284.240478515625], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 平安成立三十多年以来，一直将风险管理视为经营管理活动和业务活动的核心内容之一，稳步建立与集团战略相匹配、与业务
> 特点相结合的全面风险管理体系，不断完善风险管理组织架构，规范风险管理流程，采取定性和定量相结合的风险管理方法，
> 进行风险的识别、计量、评估、监测、报告、控制和缓释等工作，在风险可控的前提下，促进本集团各类业务持续健康发展，
> 为建设成为国际领先的“综合金融+医疗养老” 服务集团的战略目标保驾护航。

## 104. public160-diagnostic-ashare-601318-legacy-144

`train` / `diagnostic`

中国平安截至2024-12-31的合并口径应付账款是多少？按报告原单位作答。 同时提供原文证据回答：中国平安的风险管理组织体系中，董事会、管理层、专业委员会及业务条线分别怎样参与？

原文：[ashare-601318-2024](../../../../backend/var/samples/a-share/601318-annual.pdf)；SHA `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

财务身份：`{"document_id": "ashare-601318-2024", "entity_key": "sh601318", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **6871**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-601318-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 156, "bbox": [406.40087890625, 342.09588623046875, 495.1959228515625, 351.4637756347656], "table_ordinal": 79, "row": 83, "col": 3}`；行标签 `应付账款`；期间 `2024年12月31日`。

> 6,871


必需组 `disclosure`（narrative）：
文档 `ashare-601318-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 79, "bbox": [42.51969909667969, 381.94451904296875, 552.0994873046875, 419.2405090332031], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本集团积极落实《中华人民共和国公司法》等相关法律法规、监管规定和《公司章程》等相关公司制度对风险治理的要求，形成
> 了由集团董事会负最终责任，管理层直接领导，以相关专业委员会为依托，各职能部门密切配合，覆盖各成员公司及业务条线
> 的风险管理组织体系。

## 105. public160-structured-ashare-600276-2024-cash_and_equivalents-2024

`train` / `structured`

恒瑞医药截至2024-12-31的合并口径七、1货币资金是多少？按报告原单位作答。

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。

财务身份：`{"document_id": "ashare-600276-2024", "entity_key": "sh600276", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **24815905657.75**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600276-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 144, "bbox": [241.1300048828125, 185.77996826171875, 375.7899932861328, 200.17999267578125], "table_ordinal": 194, "row": 2, "col": 2}`；行标签 `七、1货币资金`；期间 `2024`。

> 24,815,905,657.75

## 106. public160-structured-ashare-600276-2024-total_assets-2024

`train` / `structured`

恒瑞医药截至2024-12-31的合并口径资产总计是多少？按报告原单位作答。

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。

财务身份：`{"document_id": "ashare-600276-2024", "entity_key": "sh600276", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **50135645304.10**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600276-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 144, "bbox": [241.1300048828125, 501.9099884033203, 375.7899932861328, 516.3099975585938], "table_ordinal": 194, "row": 24, "col": 2}`；行标签 `资产总计`；期间 `2024`。

> 50,135,645,304.10

## 107. public160-table_single_hop-ashare-600276-2024-total_liabilities-2024

`train` / `table_single_hop`

定位恒瑞医药截至2024-12-31合并报表的负债合计原格及行标签、期间表头。

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。

财务身份：`{"document_id": "ashare-600276-2024", "entity_key": "sh600276", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600276-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 144, "bbox": [241.1300048828125, 731.8599853515625, 375.7899932861328, 746.2559509277344], "table_ordinal": 194, "row": 40, "col": 2}`；行标签 `负债合计`；期间 `2024`。

> 4,045,394,570.79

## 108. public160-diagnostic-ashare-600276-2024-inventories-2024

`train` / `diagnostic`

恒瑞医药截至2024-12-31的合并口径七、10存货是多少？按报告原单位作答。 同时提供原文证据回答：恒瑞医药根据生产经营特点制定的具体会计政策和估计主要涉及哪些领域？

原文：[ashare-600276-2024](../../../../backend/var/samples/a-share/600276-annual.pdf)；SHA `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc`。

财务身份：`{"document_id": "ashare-600276-2024", "entity_key": "sh600276", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **2417118478.12**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600276-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 144, "bbox": [241.1300048828125, 286.3699951171875, 375.7899932861328, 300.77001953125], "table_ordinal": 194, "row": 9, "col": 2}`；行标签 `七、10存货`；期间 `2024`。

> 2,417,118,478.12


必需组 `disclosure`（narrative）：
文档 `ashare-600276-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 157, "bbox": [63.86399841308594, 121.14892578125, 505.7577209472656, 158.94891357421875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 本公司根据实际生产经营特点制定了具体会计政策和会计估计，主要体现在应收款项坏账准
> 备、存货计价方法、存货跌价准备、固定资产折旧、无形资产摊销、开发阶段支出资本化条件、
> 开发支出减值准备、收入确认和计量等。

## 109. public160-structured-ashare-600031-2024-cash_and_equivalents-2024

`train` / `structured`

三一重工截至2024-12-31的合并口径货币资金七、1是多少？按报告原单位作答。

原文：[ashare-600031-2024](../../../../backend/var/samples/a-share/600031-annual.pdf)；SHA `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a`。

财务身份：`{"document_id": "ashare-600031-2024", "entity_key": "sh600031", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **20383175**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600031-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [289.00999450683594, 190.0999755859375, 413.22999572753906, 204.3800048828125], "table_ordinal": 160, "row": 2, "col": 2}`；行标签 `货币资金七、1`；期间 `2024`。

> 20,383,175

## 110. public160-structured-ashare-600031-2024-inventories-2024

`train` / `structured`

三一重工截至2024-12-31的合并口径存货七、11是多少？按报告原单位作答。

原文：[ashare-600031-2024](../../../../backend/var/samples/a-share/600031-annual.pdf)；SHA `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a`。

财务身份：`{"document_id": "ashare-600031-2024", "entity_key": "sh600031", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **19947981**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600031-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [289.00999450683594, 419.9299774169922, 413.22999572753906, 434.32997131347656], "table_ordinal": 160, "row": 18, "col": 2}`；行标签 `存货七、11`；期间 `2024`。

> 19,947,981

## 111. public160-table_single_hop-ashare-600031-2024-accounts_receivable_net-2024

`train` / `table_single_hop`

定位三一重工截至2024-12-31合并报表的应收账款七、6原格及行标签、期间表头。

原文：[ashare-600031-2024](../../../../backend/var/samples/a-share/600031-annual.pdf)；SHA `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a`。

财务身份：`{"document_id": "ashare-600031-2024", "entity_key": "sh600031", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600031-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [289.00999450683594, 276.28997802734375, 413.22999572753906, 290.69000244140625], "table_ordinal": 160, "row": 8, "col": 2}`；行标签 `应收账款七、6`；期间 `2024`。

> 25,516,530

## 112. public160-diagnostic-ashare-600031-2024-contract_assets-2024

`train` / `diagnostic`

三一重工截至2024-12-31的合并口径合同资产七、7是多少？按报告原单位作答。 同时提供原文证据回答：三一重工通过哪些重大事项报告、审议与跟踪措施管理子公司并提升抗风险能力？

原文：[ashare-600031-2024](../../../../backend/var/samples/a-share/600031-annual.pdf)；SHA `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a`。

财务身份：`{"document_id": "ashare-600031-2024", "entity_key": "sh600031", "metric_code": "contract_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **99206**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600031-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [289.00999450683594, 448.74998474121094, 413.22999572753906, 463.1499786376953], "table_ordinal": 160, "row": 20, "col": 2}`；行标签 `合同资产七、7`；期间 `2024`。

> 99,206


必需组 `disclosure`（narrative）：
文档 `ashare-600031-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 47, "bbox": [89.90399932861328, 471.1189270019531, 531.3331298828125, 536.158935546875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 公司依据法律、法规、规范性文件及《公司章程》的相关规定，建立健全公司法人治理结构
> 和内部管理制度，加强对子公司的管理控制，明确规定了子公司重大事项报告制度和审议程序，
> 及时跟踪子公司财务状况、生产经营、项目建设等重大事项，确保子公司运作规范、依法经营，
> 提高了公司整体运作效率和抗风险能力，保护投资者合法权益。

## 113. public160-structured-ashare-600585-2024-cash_and_equivalents-2024-12-31

`train` / `structured`

海螺水泥截至2024-12-31的合并口径货币资金五、1是多少？按报告原单位作答。

原文：[ashare-600585-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600585-2024.pdf)；SHA `9ec252361911db404539df2230d83ef1b263f169753e48438657e8c8a36facef`。

财务身份：`{"document_id": "ashare-600585-2024", "entity_key": "sh600585", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **70229347994**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600585-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 102, "bbox": [348.97401835123696, 244.6099853515625, 441.1639770507812, 264.04998779296875], "table_ordinal": 115, "row": 2, "col": 2}`；行标签 `货币资金五、1`；期间 `2024年`。

> 70,229,347,994

## 114. public160-table_single_hop-ashare-600585-2024-total_assets-2024-12-31

`train` / `table_single_hop`

定位海螺水泥截至2024-12-31合并报表的资产总计原格及行标签、期间表头。

原文：[ashare-600585-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600585-2024.pdf)；SHA `9ec252361911db404539df2230d83ef1b263f169753e48438657e8c8a36facef`。

财务身份：`{"document_id": "ashare-600585-2024", "entity_key": "sh600585", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600585-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 102, "bbox": [348.97401835123696, 693.0999755859375, 441.1639770507812, 713.2054387872869], "table_ordinal": 115, "row": 25, "col": 2}`；行标签 `资产总计`；期间 `2024年`。

> 254,635,243,900

## 115. public160-diagnostic-ashare-600585-2024-total_liabilities-2024-12-31

`train` / `diagnostic`

海螺水泥截至2024-12-31的合并口径负债合计是多少？按报告原单位作答。 同时提供原文证据回答：海螺水泥报告中，控股股东的主要经营业务包括哪些资产经营、建材及工程业务？

原文：[ashare-600585-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600585-2024.pdf)；SHA `9ec252361911db404539df2230d83ef1b263f169753e48438657e8c8a36facef`。

财务身份：`{"document_id": "ashare-600585-2024", "entity_key": "sh600585", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **54257807200**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600585-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 103, "bbox": [348.9868182373047, 595.6599731445312, 441.17677734375, 615.7654363458806], "table_ordinal": 117, "row": 20, "col": 2}`；行标签 `负债合计`；期间 `2024年`。

> 54,257,807,200


必需组 `disclosure`（narrative）：
文档 `ashare-600585-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 90, "bbox": [70.91999816894531, 249.4116973876953, 524.7589721679688, 346.9716796875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 主要经营业务：
> 资产经营、投资、融资、产权交易，建筑材料、化工产品（除
> 危险品）、电子仪器、仪表、普通机械设备生产销售，电力、
> 运输、仓储、建筑工程、进出口贸易，矿产品（下属公司经营）、
> 金属材料、工艺品、百货销售，物业管理，科技产品开发，技
> 术服务。印刷，承包境外建材行业工程和境内国际招标工程、
> 对外派遣实施上述境外工程的劳务人员。

## 116. public160-structured-msft-2025-cash_and_equivalents-2025-06-30

`dev` / `structured`

What is Microsoft's consolidated Cash and cash equivalents as of 2025-06-30, in original report units?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **30242**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 8, "col": 3}`；行标签 `Cash and cash equivalents`；期间 `2025`。

> 30,242

## 117. public160-structured-msft-2025-total_assets-2025-06-30

`dev` / `structured`

What is Microsoft's consolidated Total assets as of 2025-06-30, in original report units?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **619003**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`；行标签 `Total assets`；期间 `2025`。

> 619,003

## 118. public160-delta-msft-2025

`dev` / `structured`

What is the change in Microsoft's consolidated total assets from 2024-06-30 to 2025-06-30? Provide both source cells in original units.

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **106840**；单位 `million` × `1000000`；币种 `USD`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`；行标签 `Total assets`；期间 `2025`。

> 619,003


必需组 `base`（calc）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`；行标签 `Total assets`；期间 `2024`。

> 512,163

## 119. public160-table_single_hop-msft-2025-total_liabilities-2025-06-30

`dev` / `table_single_hop`

Locate the consolidated Total liabilities source cell as of 2025-06-30, its row label and period header in Microsoft.

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 50, "col": 3}`；行标签 `Total liabilities`；期间 `2025`。

> 275,524

## 120. public160-table_single_hop-msft-2025-inventories-2025-06-30

`dev` / `table_single_hop`

Locate the consolidated Inventories source cell as of 2025-06-30, its row label and period header in Microsoft.

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 14, "col": 3}`；行标签 `Inventories`；期间 `2025`。

> 938

## 121. public160-diagnostic-msft-2025-accounts_payable-2025-06-30

`dev` / `diagnostic`

What is Microsoft's consolidated Accounts payable as of 2025-06-30, in original report units? Also provide source evidence for: Which cloud-based, support, consulting and advertising services does Microsoft describe in its business overview?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **27724**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 32, "col": 3}`；行标签 `Accounts payable`；期间 `2025`。

> 27,724


必需组 `disclosure`（narrative）：
文档 `msft-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[9]>p[12]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We offer an array of services, including cloud-based solutions that provide customers with software, services, platforms, and content, and we provide solution support and consulting services. We also deliver relevant online advertising to a global audience.

## 122. public160-diagnostic-msft-2025-accounts_receivable_net-2025-06-30

`dev` / `diagnostic`

What is Microsoft's consolidated Accounts receivable, net of allowance for doubtful accounts of $944 and $830 as of 2025-06-30, in original report units? Also provide source evidence for: Which security, compliance, identity, management and privacy needs do Microsoft integrated AI-driven products address?

原文：[msft-2025](../../../../backend/var/samples/html/msft-10k.htm)；SHA `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

财务身份：`{"document_id": "msft-2025", "entity_key": "789019", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-06-30", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **69905**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `msft-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 13, "col": 3}`；行标签 `Accounts receivable, net of allowance for doubtful accounts of $944 and $830`；期间 `2025`。

> 69,905


必需组 `disclosure`（narrative）：
文档 `msft-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[12]>p[2]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> We prioritize security above all else and we offer our customers integrated AI-driven products addressing security, compliance, identity, management, and privacy across customers’ multi-cloud, application, and device assets.

## 123. public160-structured-jpm-2025-total_assets-2025-12-31

`dev` / `structured`

What is JPMorgan Chase's consolidated Total assets(a) as of 2025-12-31, in original report units?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **4424900**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`；行标签 `Total assets(a)`；期间 `2025`。

> 4,424,900

## 124. public160-structured-jpm-2025-total_liabilities-2025-12-31

`dev` / `structured`

What is JPMorgan Chase's consolidated Total liabilities(a) as of 2025-12-31, in original report units?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **4062462**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 27, "col": 3}`；行标签 `Total liabilities(a)`；期间 `2025`。

> 4,062,462

## 125. public160-delta-jpm-2025

`dev` / `structured`

What is the change in JPMorgan Chase's consolidated total assets from 2024-12-31 to 2025-12-31? Provide both source cells in original units.

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **422086**；单位 `million` × `1000000`；币种 `USD`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`；行标签 `Total assets(a)`；期间 `2025`。

> 4,424,900


必需组 `base`（calc）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`；行标签 `Total assets(a)`；期间 `2024`。

> 4,002,814

## 126. public160-table_single_hop-jpm-2025-basic_eps-2025-12-31

`dev` / `table_single_hop`

Locate the consolidated Basic earnings per share source cell for the period ending 2025-12-31, its row label and period header in JPMorgan Chase.

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "basic_eps", "scope": "consolidated", "period_type": "duration", "period_start": "2025-01-01", "period_end": "2025-12-31", "unit": "per_share", "scale": 1, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 33, "col": 4}`；行标签 `Basic earnings per share`；期间 `2025`。

> 20.05

## 127. public160-table_single_hop-jpm-2025-cff_financing-2025-12-31

`dev` / `table_single_hop`

Locate the consolidated Net cash provided by/(used in) financing activities source cell for the period ending 2025-12-31, its row label and period header in JPMorgan Chase.

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "cff_financing", "scope": "consolidated", "period_type": "duration", "period_start": "2025-01-01", "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 337, "row": 50, "col": 3}`；行标签 `Net cash provided by/(used in) financing activities`；期间 `2025`。

> 269,533

## 128. public160-diagnostic-jpm-2025-cfi_investing-2025-12-31

`dev` / `diagnostic`

What is JPMorgan Chase's consolidated Net cash (used in)/provided by investing activities for the period ending 2025-12-31, in original report units? Also provide source evidence for: How does JPMorgan Chase describe its regulatory jurisdictions and the possible effects of legal challenges to regulations?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "cfi_investing", "scope": "consolidated", "period_type": "duration", "period_start": "2025-01-01", "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-265565**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 337, "row": 36, "col": 3}`；行标签 `Net cash (used in)/provided by investing activities`；期间 `2025`。

> (265,565)


必需组 `disclosure`（narrative）：
文档 `jpm-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[49]>div[1]>div[2]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> The Firm is subject to extensive and comprehensive regulation under U.S. federal and state laws, as well as the applicable laws of the jurisdictions outside the U.S. in which the Firm does business. From time to time, trade organizations representing the financial services industry and others have filed or may file lawsuits challenging various laws, rules and regulations. Such regulatory challenges may affect the scope, requirements or effective dates of the regulations applicable to the Firm.

## 129. public160-diagnostic-jpm-2025-cfo_operating-2025-12-31

`dev` / `diagnostic`

What is JPMorgan Chase's consolidated Net cash (used in)/provided by operating activities for the period ending 2025-12-31, in original report units? Also provide source evidence for: Which regulators supervise JPMorgan Chase US broker-dealers, derivatives activities and UK J.P. Morgan Securities?

原文：[jpm-2025](../../../../backend/var/samples/html/jpm-10k.htm)；SHA `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

财务身份：`{"document_id": "jpm-2025", "entity_key": "19617", "metric_code": "cfo_operating", "scope": "consolidated", "period_type": "duration", "period_start": "2025-01-01", "period_end": "2025-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **-147782**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `jpm-2025`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 337, "row": 21, "col": 3}`；行标签 `Net cash (used in)/provided by operating activities`；期间 `2025`。

> (147,782)


必需组 `disclosure`（narrative）：
文档 `jpm-2025`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[49]>div[1]>div[6]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> JPMorganChase’s U.S. broker-dealers are supervised and regulated by the Securities and Exchange Commission (“SEC”) and the Financial Industry Regulatory Authority (“FINRA”). Subsidiaries of the Firm that engage in certain futures-related and swaps-related activities are supervised and regulated by the Commodity Futures Trading Commission (“CFTC”). J.P. Morgan Securities plc holds a banking license in the U.K. and is regulated by the U.K. Prudential Regulation Authority (the “PRA”) and the U.K. Financial Conduct Authority (“FCA”).

## 130. public160-structured-meta-2024-cash_and_equivalents-2024-12-31

`dev` / `structured`

What is Meta's consolidated Cash and cash equivalents as of 2024-12-31, in original report units?

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。

财务身份：`{"document_id": "meta-2024", "entity_key": "1326801", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **43889**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `meta-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 5, "col": 4}`；行标签 `Cash and cash equivalents`；期间 `2024`。

> 43,889

## 131. public160-structured-meta-2024-total_assets-2024-12-31

`dev` / `structured`

What is Meta's consolidated Total assets as of 2024-12-31, in original report units?

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。

财务身份：`{"document_id": "meta-2024", "entity_key": "1326801", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **276054**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `meta-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 15, "col": 4}`；行标签 `Total assets`；期间 `2024`。

> 276,054

## 132. public160-table_single_hop-meta-2024-total_liabilities-2024-12-31

`dev` / `table_single_hop`

Locate the consolidated Total liabilities source cell as of 2024-12-31, its row label and period header in Meta.

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。

财务身份：`{"document_id": "meta-2024", "entity_key": "1326801", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `meta-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 27, "col": 3}`；行标签 `Total liabilities`；期间 `2024`。

> 93,417

## 133. public160-table_single_hop-meta-2024-accounts_receivable_net-2024-12-31

`dev` / `table_single_hop`

Locate the consolidated Accounts receivable, net source cell as of 2024-12-31, its row label and period header in Meta.

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。

财务身份：`{"document_id": "meta-2024", "entity_key": "1326801", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `meta-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 7, "col": 3}`；行标签 `Accounts receivable, net`；期间 `2024`。

> 16,994

## 134. public160-diagnostic-meta-2024-additional_paid_in_capital-2024-12-31

`dev` / `diagnostic`

What is Meta's consolidated Additional paid-in capital as of 2024-12-31, in original report units? Also provide source evidence for: What judgment, technical-error and historical-adjustment limitations does Meta disclose for measuring Family metrics?

原文：[meta-2024](../../../../backend/var/samples/p1-unseen/meta-2024.htm)；SHA `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff`。

财务身份：`{"document_id": "meta-2024", "entity_key": "1326801", "metric_code": "additional_paid_in_capital", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **83228**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `meta-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 31, "col": 3}`；行标签 `Additional paid-in capital`；期间 `2024`。

> 83,228


必需组 `disclosure`（narrative）：
文档 `meta-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[90]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> While these numbers are based on what we believe to be reasonable estimates of our user base for the applicable period of measurement, there are inherent challenges in measuring usage of our products across large online and mobile populations around the world. The methodologies used to measure these metrics require significant judgment and are also susceptible to algorithm or other technical errors. In addition, we are continually seeking to improve our estimates of our user base, and such estimates may change due to improvements or changes in our methodology. We regularly review our processes for calculating these metrics, and from time to time we discover inaccuracies in our metrics or make adjustments to improve their accuracy, which can result in adjustments to our historical metrics. Our ability to recalculate our historical metrics may be impacted by data limitations or other factors that require us to apply different methodologies for such adjustments. We generally do not intend to update previously disclosed Family metrics for any such inaccuracies or adjustments that are within the error margins disclosed below.

## 135. public160-structured-adbe-2024-cash_and_equivalents-2024-11-29

`dev` / `structured`

What is Adobe's consolidated Cash and cash equivalents as of 2024-11-29, in original report units?

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。

财务身份：`{"document_id": "adbe-2024", "entity_key": "796343", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-11-29", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **7613**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `adbe-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 30, "row": 4, "col": 4}`；行标签 `Cash and cash equivalents`；期间 `November 29,2024`。

> 7,613

## 136. public160-structured-adbe-2024-total_assets-2024-11-29

`dev` / `structured`

What is Adobe's consolidated Total assets as of 2024-11-29, in original report units?

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。

财务身份：`{"document_id": "adbe-2024", "entity_key": "796343", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-11-29", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **30230**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `adbe-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 30, "row": 15, "col": 4}`；行标签 `Total assets`；期间 `November 29,2024`。

> 30,230

## 137. public160-table_single_hop-adbe-2024-total_liabilities-2024-11-29

`dev` / `table_single_hop`

Locate the consolidated Total liabilities source cell as of 2024-11-29, its row label and period header in Adobe.

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。

财务身份：`{"document_id": "adbe-2024", "entity_key": "796343", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-11-29", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `adbe-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 30, "row": 33, "col": 3}`；行标签 `Total liabilities`；期间 `November 29,2024`。

> 16,125

## 138. public160-table_single_hop-adbe-2024-accounts_payable-2024-11-29

`dev` / `table_single_hop`

Locate the consolidated Trade payables source cell as of 2024-11-29, its row label and period header in Adobe.

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。

财务身份：`{"document_id": "adbe-2024", "entity_key": "796343", "metric_code": "accounts_payable", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-11-29", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `adbe-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 30, "row": 19, "col": 4}`；行标签 `Trade payables`；期间 `November 29,2024`。

> 361

## 139. public160-diagnostic-adbe-2024-accounts_receivable_net-2024-11-29

`dev` / `diagnostic`

What is Adobe's consolidated Trade receivables, net of allowances for doubtful accounts of $14 and of $16, respectively as of 2024-11-29, in original report units? Also provide source evidence for: What creative-content and document-productivity capabilities and product families make up Adobe Digital Media?

原文：[adbe-2024](../../../../backend/var/p2-data/core-originals-v5/adbe-2024.htm)；SHA `cca46b38e9b9cec1384fa91ee4e42c2ba010b98c8c8a5903bfa4825efd3ebc9e`。

财务身份：`{"document_id": "adbe-2024", "entity_key": "796343", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-11-29", "unit": "million", "scale": 1000000, "currency": "USD", "authority": "statement"}`。
标准值 **2072**；单位 `million` × `1000000`；币种 `USD`。

必需组 `amount`（fact）：
文档 `adbe-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 30, "row": 6, "col": 3}`；行标签 `Trade receivables, net of allowances for doubtful accounts of $14 and of $16, respectively`；期间 `November 29,2024`。

> 2,072


必需组 `disclosure`（narrative）：
文档 `adbe-2024`；定位 `{"kind": "html_anchor", "source_anchor": "html[1]>body[1]>div[82]#1", "page": null, "bbox": null, "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> These segments provide Adobe’s senior management with a comprehensive financial view of our key businesses. Our segments are aligned around our two strategic growth opportunities further described below, and our legacy products, services and solutions are contained within the third segment, Publishing and Advertising.

## 140. public160-structured-ashare-600519-legacy-100

`dev` / `structured`

贵州茅台年度结束于2024-12-31的合并口径其中：营业收入是多少？按报告原单位作答。

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "total_revenue", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **170899152276.34**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [316.75001525878906, 314.33001708984375, 425.9499969482422, 328.489990234375], "table_ordinal": 134, "row": 2, "col": 2}`；行标签 `其中：营业收入`；期间 `2024`。

> 170,899,152,276.34

## 141. public160-delta-ashare-600519-2024

`dev` / `structured`

贵州茅台合并总资产从2023-12-31到2024-12-31的变化额是多少？给出两期原格证据并按原单位作答。

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2023-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **26244919826.45**；单位 `元` × `1`；币种 `CNY`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`；行标签 `资产总计`；期间 `贵州茅台酒股份有限公司2024`。

> 298,944,579,918.70


必需组 `base`（calc）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`；行标签 `资产总计`；期间 `2023 年12 月31 日`。

> 272,699,660,092.25

## 142. public160-table_single_hop-ashare-600519-legacy-107

`dev` / `table_single_hop`

定位贵州茅台年度结束于2024-12-31合并报表的五、净利润（净亏损以“－”号填列）原格及行标签、期间表头。

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "net_income", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 64, "bbox": [316.75001525878906, 271.72998046875, 425.9499969482422, 285.77001953125], "table_ordinal": 134, "row": 37, "col": 2}`；行标签 `五、净利润（净亏损以“－”号填列）`；期间 `贵州茅台酒股份有限公司2024`。

> 89,334,728,025.90

## 143. public160-table_single_hop-ashare-600519-legacy-077

`dev` / `table_single_hop`

定位贵州茅台截至2024-12-31合并报表的货币资金原格及行标签、期间表头。

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 58, "bbox": [288.88999938964844, 732.9399719238281, 413.22999572753906, 747.3359985351562], "table_ordinal": 123, "row": 2, "col": 2}`；行标签 `货币资金`；期间 `2024`。

> 59,295,822,956.89

## 144. public160-diagnostic-ashare-600519-legacy-093

`dev` / `diagnostic`

贵州茅台截至2024-12-31的合并口径负债合计是多少？按报告原单位作答。 同时提供原文证据回答：贵州茅台主要生产和销售什么产品，其营销网络覆盖怎样的市场范围？

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **56933264798.10**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 60, "bbox": [288.88999938964844, 593.9499816894531, 413.22999572753906, 608.22998046875], "table_ordinal": 123, "row": 84, "col": 2}`；行标签 `负债合计`；期间 `贵州茅台酒股份有限公司2024`。

> 56,933,264,798.10


必需组 `disclosure`（narrative）：
文档 `ashare-600519-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 7, "bbox": [89.90399932861328, 673.2289428710938, 531.7977294921875, 711.0289306640625], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 公司主要业务是茅台酒及系列酒的生产与销售。主导产品“贵州茅台酒”是我国大曲酱香型
> 白酒的鼻祖和典型代表，集国家地理标志产品、有机食品和国家非物质文化遗产于一身，公司营
> 销网络覆盖国内市场及五大洲64 个国家和地区。

## 145. public160-diagnostic-ashare-600519-legacy-079

`dev` / `diagnostic`

贵州茅台截至2024-12-31的合并口径存货是多少？按报告原单位作答。 同时提供原文证据回答：贵州茅台如何通过质量管控、传统工艺、基酒资源及勾兑技艺形成产品品质优势？

原文：[ashare-600519-2024](../../../../backend/var/samples/a-share/600519-annual.pdf)；SHA `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

财务身份：`{"document_id": "ashare-600519-2024", "entity_key": "sh600519", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **54343285157.47**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600519-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 277.8499755859375, 413.22999572753906, 292.1300048828125], "table_ordinal": 123, "row": 18, "col": 2}`；行标签 `存货`；期间 `贵州茅台酒股份有限公司2024`。

> 54,343,285,157.47


必需组 `disclosure`（narrative）：
文档 `ashare-600519-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 20, "bbox": [89.90399932861328, 498.95892333984375, 531.8130493164062, 577.5588989257812], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 2.公司竞争优势。
> 一是产品品质卓越。公司坚守“质量是生命之魂”，实施全域、全链、全员质量管控，大力
> 维护平衡、独特的产区生态。传承“料精、艺好、器美”传统生产工艺，每一批次产品都利用长
> 期贮存的基酒资源、应用高超精湛的勾兑技艺，打造基酒多样性风格，形成贵州茅台酒典型风味
> 品质表达。坚持30 道工序165 个环节精益求精、精雕细琢，永葆卓越品质，树牢在变局中谋发展
> 的根本优势。

## 146. public160-structured-ashare-600036-2024-total_revenue-2024

`dev` / `structured`

招商银行年度结束于2024-12-31的合并口径营业收入合计是多少？按报告原单位作答。

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "total_revenue", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **337488**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 138, "bbox": [428.0238952636719, 377.6821594238281, 498.889892578125, 387.7463073730469], "table_ordinal": 85, "row": 40, "col": 2}`；行标签 `营业收入合计`；期间 `2024年`。

> 337,488

## 147. public160-delta-ashare-600036-2024

`dev` / `structured`

招商银行合并总资产从2023-12-31到2024-12-31的变化额是多少？给出两期原格证据并按原单位作答。

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2023-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **1123553**；单位 `百万` × `1000000`；币种 `CNY`。
公式 `current - base`；角色 `current, base`。

必需组 `current`（calc）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [414.75799560546875, 487.4239501953125, 485.6239929199219, 497.48809814453125], "table_ordinal": 81, "row": 58, "col": 2}`；行标签 `资产合计`；期间 `2024年`。

> 12,152,036


必需组 `base`（calc）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [485.6239929199219, 487.4239501953125, 532.9730834960938, 497.48809814453125], "table_ordinal": 81, "row": 58, "col": 3}`；行标签 `资产合计`；期间 `2023年`。

> 11,028,483

## 148. public160-table_single_hop-ashare-600036-2024-total_liabilities-2024

`dev` / `table_single_hop`

定位招商银行截至2024-12-31合并报表的负债合计原格及行标签、期间表头。

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [414.75799560546875, 732.68505859375, 485.6239929199219, 742.7492065429688], "table_ordinal": 81, "row": 92, "col": 2}`；行标签 `负债合计`；期间 `2024年`。

> 10,918,561

## 149. public160-table_single_hop-ashare-600036-2024-net_interest_income-2024

`dev` / `table_single_hop`

定位招商银行年度结束于2024-12-31合并报表的净利息收入原格及行标签、期间表头。

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "net_interest_income", "scope": "consolidated", "period_type": "duration", "period_start": "2024-01-01", "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 138, "bbox": [428.0238952636719, 193.42393493652344, 498.889892578125, 203.48809814453125], "table_ordinal": 85, "row": 16, "col": 2}`；行标签 `净利息收入`；期间 `2024年`。

> 211,277

## 150. public160-diagnostic-ashare-600036-2024-deferred_tax_assets-2024

`dev` / `diagnostic`

招商银行截至2024-12-31的合并口径递延所得税资产是多少？按报告原单位作答。 同时提供原文证据回答：招商银行如何以严格管理和守正创新双轮驱动高质量发展？

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "deferred_tax_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **83674**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [414.75799560546875, 456.5631103515625, 485.6239929199219, 466.5732727050781], "table_ordinal": 81, "row": 54, "col": 2}`；行标签 `递延所得税资产`；期间 `2024年`。

> 83,674


必需组 `disclosure`（narrative）：
文档 `ashare-600036-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 8, "bbox": [56.70170593261719, 455.2875061035156, 538.59765625, 529.267578125], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 强化管理创新双轮驱动，打造高质量发展新模式。我们顺应经济增长模式转变，积极应对银行业进入低利率、低利差时
> 期，筑牢管理之盾，铸利创新之矛。以严格管理夯实高质量发展基础。加快打造规范、精细、赋能、系统、科学的管理
> 体系，优化资产负债管理，全面落地资本新规；加强全成本管理，过“紧日子”，扎实推动降本增效；深化组织变革，
> 成立零售客群部，推进分行经营体制改革和综合支行改革；加强运营管理，开展“营+”系列服务，升级智慧运营模式。
> 以守正创新增强高质量发展动能。围绕“国家所需、客户所求”，加快人工智能、云计算、大数据等科技创新，升级智
> 能财富助理“小招”，升级闪电贷、招企贷、科创贷等产品，推动产品、服务、机制、流程等不断创新优化。

## 151. public160-diagnostic-ashare-600036-2024-deposits-2024

`dev` / `diagnostic`

招商银行截至2024-12-31的合并口径客户存款是多少？按报告原单位作答。 同时提供原文证据回答：招商银行如何建设堡垒式风险合规体系，并加强重点领域、防线及数智化风控？

原文：[ashare-600036-2024](../../../../backend/var/samples/a-share/600036-annual.pdf)；SHA `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3`。

财务身份：`{"document_id": "ashare-600036-2024", "entity_key": "sh600036", "metric_code": "deposits", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "百万", "scale": 1000000, "currency": "CNY", "authority": "statement"}`。
标准值 **9195329**；单位 `百万` × `1000000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600036-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 134, "bbox": [414.75799560546875, 603.7679443359375, 485.6239929199219, 613.778076171875], "table_ordinal": 81, "row": 74, "col": 2}`；行标签 `客户存款`；期间 `2024年`。

> 9,195,329


必需组 `disclosure`（narrative）：
文档 `ashare-600036-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 10, "bbox": [56.68951416015625, 219.33909606933594, 538.6651000976562, 262.8451232910156], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> 坚持风险为本、合规优先，筑牢堡垒式全面风险与合规管理体系。我们加强全面风险与合规管理体系建设，努力推进风
> 险合规管理横到边、竖到底、全覆盖、无死角。加强重点领域风险防范化解，结合城市房地产融资协调机制和一揽子化
> 债政策，强化房地产和地方政府类业务管理。夯实风险合规管理基础，筑牢风险管理“三道防线”，加强风险合规队伍
> 建设，持续深化制裁合规和洗钱风险管控，不断提升数智化风控能力。全行资产质量保持稳定，牢牢守住了风险底线。

## 152. public160-structured-ashare-002594-2024-cash_and_equivalents-2024

`dev` / `structured`

比亚迪截至2024-12-31的合并口径货币资金是多少？按报告原单位作答。

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。

财务身份：`{"document_id": "ashare-002594-2024", "entity_key": "sz002594", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **102738734**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-002594-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 142, "bbox": [386.9800109863281, 209.2489776611328, 486.2200012207031, 219.7489776611328], "table_ordinal": 229, "row": 6, "col": 2}`；行标签 `货币资金`；期间 `比亚迪股份有限公司2024`。

> 102,738,734

## 153. public160-structured-ashare-002594-2024-inventories-2024

`dev` / `structured`

比亚迪截至2024-12-31的合并口径存货是多少？按报告原单位作答。

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。

财务身份：`{"document_id": "ashare-002594-2024", "entity_key": "sz002594", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **116036237**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-002594-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 142, "bbox": [386.9800109863281, 305.8789978027344, 486.2200012207031, 316.3789978027344], "table_ordinal": 229, "row": 20, "col": 2}`；行标签 `存货`；期间 `比亚迪股份有限公司2024`。

> 116,036,237

## 154. public160-table_single_hop-ashare-002594-2024-accounts_receivable_net-2024

`dev` / `table_single_hop`

定位比亚迪截至2024-12-31合并报表的应收账款原格及行标签、期间表头。

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。

财务身份：`{"document_id": "ashare-002594-2024", "entity_key": "sz002594", "metric_code": "accounts_receivable_net", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-002594-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 142, "bbox": [386.9800109863281, 257.5190124511719, 486.2200012207031, 266.5190124511719], "table_ordinal": 229, "row": 13, "col": 2}`；行标签 `应收账款`；期间 `比亚迪股份有限公司2024`。

> 62,298,988

## 155. public160-table_single_hop-ashare-002594-2024-contract_assets-2024

`dev` / `table_single_hop`

定位比亚迪截至2024-12-31合并报表的合同资产原格及行标签、期间表头。

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。

财务身份：`{"document_id": "ashare-002594-2024", "entity_key": "sz002594", "metric_code": "contract_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-002594-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 142, "bbox": [386.9800109863281, 316.3789978027344, 486.2200012207031, 326.8789978027344], "table_ordinal": 229, "row": 21, "col": 2}`；行标签 `合同资产`；期间 `比亚迪股份有限公司2024`。

> 1,410,541

## 156. public160-diagnostic-ashare-002594-2024-deferred_tax_assets-2024

`dev` / `diagnostic`

比亚迪截至2024-12-31的合并口径递延所得税资产是多少？按报告原单位作答。 同时提供原文证据回答：比亚迪报告如何描述CTB电池车身融合技术对车身结构、空间利用及安全性能的作用？

原文：[ashare-002594-2024](../../../../backend/var/samples/a-share/002594-annual.pdf)；SHA `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3`。

财务身份：`{"document_id": "ashare-002594-2024", "entity_key": "sz002594", "metric_code": "deferred_tax_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "千", "scale": 1000, "currency": "CNY", "authority": "statement"}`。
标准值 **8559492**；单位 `千` × `1000`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-002594-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 142, "bbox": [386.9800109863281, 546.7989501953125, 486.2200012207031, 557.2989501953125], "table_ordinal": 229, "row": 50, "col": 2}`；行标签 `递延所得税资产`；期间 `比亚迪股份有限公司2024`。

> 8,559,492


必需组 `disclosure`（narrative）：
文档 `ashare-002594-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 28, "bbox": [103.0999984741211, 164.3689727783203, 198.77000427246094, 293.3990173339844], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> CTB 技术是公司全球首
> 创的一种车身和电池系
> 统深度融合技术。它利
> 用刀片电池的安全性来
> 支撑车身结构的轻量化,
> 并提高整车的集成度,从
> 而提升空间利用率,提高
> 车辆的燃油经济性和安
> 全性能表现，给新能源
> 车型产品带来全方位提
> 升。

## 157. public160-structured-ashare-600660-2024-cash_and_equivalents-2024-12-31

`dev` / `structured`

福耀玻璃截至2024-12-31的合并口径货币资金七(1)是多少？按报告原单位作答。

原文：[ashare-600660-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600660-2024.pdf)；SHA `5e184ffd29c5f467bbffea158b3bb7c0be3a4f5959b33d1d633671c204dbbab1`。

财务身份：`{"document_id": "ashare-600660-2024", "entity_key": "sh600660", "metric_code": "cash_and_equivalents", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **18784564004**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600660-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 89, "bbox": [330.9099884033203, 190.0999755859375, 430.15000915527344, 204.3800048828125], "table_ordinal": 148, "row": 2, "col": 2}`；行标签 `货币资金七(1)`；期间 `2024`。

> 18,784,564,004

## 158. public160-structured-ashare-600660-2024-total_assets-2024-12-31

`dev` / `structured`

福耀玻璃截至2024-12-31的合并口径资产总计是多少？按报告原单位作答。

原文：[ashare-600660-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600660-2024.pdf)；SHA `5e184ffd29c5f467bbffea158b3bb7c0be3a4f5959b33d1d633671c204dbbab1`。

财务身份：`{"document_id": "ashare-600660-2024", "entity_key": "sh600660", "metric_code": "total_assets", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **63254182536**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600660-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [330.9099884033203, 162.8599853515625, 430.15000915527344, 177.260009765625], "table_ordinal": 150, "row": 6, "col": 2}`；行标签 `资产总计`；期间 `福耀玻璃工业集团股份有限公司2024`。

> 63,254,182,536

## 159. public160-table_single_hop-ashare-600660-2024-total_liabilities-2024-12-31

`dev` / `table_single_hop`

定位福耀玻璃截至2024-12-31合并报表的负债合计原格及行标签、期间表头。

原文：[ashare-600660-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600660-2024.pdf)；SHA `5e184ffd29c5f467bbffea158b3bb7c0be3a4f5959b33d1d633671c204dbbab1`。

财务身份：`{"document_id": "ashare-600660-2024", "entity_key": "sh600660", "metric_code": "total_liabilities", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。

必需组 `amount`（table）：
文档 `ashare-600660-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 90, "bbox": [330.9099884033203, 737.6199645996094, 430.15000915527344, 752.0159912109375], "table_ordinal": 150, "row": 46, "col": 2}`；行标签 `负债合计`；期间 `福耀玻璃工业集团股份有限公司2024`。

> 27,568,613,358

## 160. public160-diagnostic-ashare-600660-2024-inventories-2024-12-31

`dev` / `diagnostic`

福耀玻璃截至2024-12-31的合并口径存货七(10)是多少？按报告原单位作答。 同时提供原文证据回答：福耀玻璃的主要产品、全球化经营模式及与客户同步设计制造服务的方式是什么？

原文：[ashare-600660-2024](../../../../backend/var/p2-data/core-originals-v5/ashare-600660-2024.pdf)；SHA `5e184ffd29c5f467bbffea158b3bb7c0be3a4f5959b33d1d633671c204dbbab1`。

财务身份：`{"document_id": "ashare-600660-2024", "entity_key": "sh600660", "metric_code": "inventories", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-12-31", "unit": "元", "scale": 1, "currency": "CNY", "authority": "statement"}`。
标准值 **5970614068**；单位 `元` × `1`；币种 `CNY`。

必需组 `amount`（fact）：
文档 `ashare-600660-2024`；定位 `{"kind": "table_cell", "source_anchor": null, "page": 89, "bbox": [330.9099884033203, 419.9299774169922, 430.15000915527344, 434.32997131347656], "table_ordinal": 148, "row": 18, "col": 2}`；行标签 `存货七(10)`；期间 `2024`。

> 5,970,614,068


必需组 `disclosure`（narrative）：
文档 `ashare-600660-2024`；定位 `{"kind": "pdf_region", "source_anchor": null, "page": 11, "bbox": [89.90399932861328, 124.62896728515625, 531.8200073242188, 216.908935546875], "table_ordinal": null, "row": null, "col": null}`；行标签 `None`；期间 `None`。

> （一）公司业务的审视
> 公司的主营业务是为各种交通运输工具提供安全玻璃、汽车饰件全解决方案，包括汽车级浮
> 法玻璃、汽车玻璃、机车玻璃、行李架、车窗饰件相关的设计、生产、销售及服务，公司的经营
> 模式为全球化研发、设计、制造、配送及售后服务，奉行技术领先和快速反应的品牌发展战略，
> 与客户一道同步设计、制造、服务、专注于产业生态链的完善，系统地、专业地、快速地响应客
> 户日新月异的需求，为客户创造价值。福耀是一家社会责任感强烈、互利共赢、安全环保、科技
> 创新的绿色发展型企业。
