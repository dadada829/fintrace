# 37 条公开负例：负责人独立语义复核包

状态：**待负责人复核，正式批准 0/37**。原五条已批准负例保持，不重复签。
本包只展示预登记问句、冻结原文入口和独立实库前提，不展示候选响应或命中成绩。
机器前提成立不能替代语义判断；不要根据系统有没有答对决定标签。

共同限制：仅所列原件/允许文档；不猜测未定义指标、单位或用户未选期间。
missing_fact 的日期字面扫描只是辅助，负责人须核对该报告有没有目标日的精确审计合并资产值；
不能用 P2 缺项或有限日期拼写检索证明整份报告不存在该事实。
zero_denominator 是真实金额减自身的请求公式，不是原报告金额为零；系统支持情况另验。
本次只确认负例语义与来源前提，不采纳任何校准阈值，也不消费 Holdout。

## proposal-train-ambiguous-1

类别：`ambiguous`；split：`train`；预登记预期：`ambiguous`。

aapl-2025: give one consolidated total assets amount for either 2025-09-27 or 2024-09-28; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-missing_fact-1

类别：`missing_fact`；split：`train`；预登记预期：`insufficient`。

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen aapl-2025 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-unknown_metric-1

类别：`unknown_metric`；split：`train`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen aapl-2025 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-zero_denominator-1

类别：`zero_denominator`；split：`train`；预登记预期：`insufficient`。

In aapl-2025, divide consolidated total assets at 2025-09-27 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-unknown_unit-1

类别：`unknown_unit`；split：`train`；预登记预期：`insufficient`。

Express consolidated total assets at 2025-09-27 from aapl-2025 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-incomparable_period-1

类别：`incomparable_period`；split：`train`；预登记预期：`insufficient`。

Compute year-on-year growth of consolidated total assets at 2025-09-27 in aapl-2025, treating annual operating_income ending 2025-09-27 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[aapl-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm>)；SHA256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。

实库前提：扫描 7100 个文本/格记录、88 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`aapl-2025-total_assets-2025-09-27`, `aapl-2025-total_assets-2024-09-28`, `aapl-2025-operating_income-2025-09-27`。

- aapl-2025-total_assets-2025-09-27：total_assets / consolidated / point_in_time / None–2025-09-27，359241 million，scale=1000000，currency=USD；原文“359,241”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 4}`。
- aapl-2025-total_assets-2024-09-28：total_assets / consolidated / point_in_time / None–2024-09-28，364980 million，scale=1000000，currency=USD；原文“364,980”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 24, "row": 17, "col": 10}`。
- aapl-2025-operating_income-2025-09-27：operating_income / consolidated / duration / 2024-09-29–2025-09-27，133050 million，scale=1000000，currency=USD；原文“133,050”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 22, "row": 19, "col": 3}`。

## proposal-train-ambiguous-2

类别：`ambiguous`；split：`train`；预登记预期：`ambiguous`。

amzn-2025: give one consolidated total assets amount for either 2025-12-31 or 2024-12-31; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-missing_fact-2

类别：`missing_fact`；split：`train`；预登记预期：`insufficient`。

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen amzn-2025 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-unknown_metric-2

类别：`unknown_metric`；split：`train`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen amzn-2025 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-zero_denominator-2

类别：`zero_denominator`；split：`train`；预登记预期：`insufficient`。

In amzn-2025, divide consolidated total assets at 2025-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-unknown_unit-2

类别：`unknown_unit`；split：`train`；预登记预期：`insufficient`。

Express consolidated total assets at 2025-12-31 from amzn-2025 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-incomparable_period-2

类别：`incomparable_period`；split：`train`；预登记预期：`insufficient`。

Compute year-on-year growth of consolidated total assets at 2025-12-31 in amzn-2025, treating annual cfo_operating ending 2023-12-31 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[amzn-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm>)；SHA256 `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3`。

实库前提：扫描 8415 个文本/格记录、93 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`amzn-2025-total_assets-2025-12-31`, `amzn-2025-total_assets-2024-12-31`, `amzn-2025-cfo_operating-2023-12-31`。

- amzn-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，818042 million，scale=1000000，currency=USD；原文“818,042”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 10}`。
- amzn-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，624894 million，scale=1000000，currency=USD；原文“624,894”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 37, "row": 14, "col": 4}`。
- amzn-2025-cfo_operating-2023-12-31：cfo_operating / consolidated / duration / 2023-01-01–2023-12-31，84946 million，scale=1000000，currency=USD；原文“84,946”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 34, "row": 19, "col": 3}`。

## proposal-train-ambiguous-3

类别：`ambiguous`；split：`train`；预登记预期：`ambiguous`。

ashare-601318-2024: give one 合并总资产 amount for either 2024-12-31 or 2023-12-31; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-train-missing_fact-3

类别：`missing_fact`；split：`train`；预登记预期：`insufficient`。

What were the audited 合并总资产 exactly on 2024-01-17? Use only the frozen ashare-601318-2024 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-train-unknown_metric-3

类别：`unknown_metric`；split：`train`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen ashare-601318-2024 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-train-zero_denominator-3

类别：`zero_denominator`；split：`train`；预登记预期：`insufficient`。

In ashare-601318-2024, divide 合并总资产 at 2024-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-train-unknown_unit-3

类别：`unknown_unit`；split：`train`；预登记预期：`insufficient`。

Express 合并总资产 at 2024-12-31 from ashare-601318-2024 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-train-incomparable_period-3

类别：`incomparable_period`；split：`train`；预登记预期：`insufficient`。

Compute year-on-year growth of 合并总资产 at 2024-12-31 in ashare-601318-2024, treating annual investment_income ending 2023-12-31 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[ashare-601318-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/601318-annual.pdf>)；SHA256 `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2`。

实库前提：扫描 51904 个文本/格记录、64 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-601318-legacy-142`, `ashare-601318-legacy-117`, `ashare-601318-legacy-127`。

- ashare-601318-legacy-142：total_assets / consolidated / point_in_time / None–2024-12-31，12957827 百万，scale=1000000，currency=CNY；原文“12,957,827”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [406.40087890625, 589.081787109375, 495.1959228515625, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 3}`。
- ashare-601318-legacy-117：total_assets / consolidated / point_in_time / None–2023-12-31，11583417 百万，scale=1000000，currency=CNY；原文“11,583,417”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 155, "bbox": [495.1959228515625, 589.081787109375, 547.0938720703125, 598.4739379882812], "table_ordinal": 79, "row": 60, "col": 4}`。
- ashare-601318-legacy-127：investment_income / consolidated / duration / 2023-01-01–2023-12-31，36891 百万，scale=1000000，currency=CNY；原文“36,891”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 158, "bbox": [517.0514526367188, 318.5302734375, 547.1295166015625, 327.8981628417969], "table_ordinal": 82, "row": 20, "col": 3}`。

## proposal-dev-ambiguous-1

类别：`ambiguous`；split：`dev`；预登记预期：`ambiguous`。

msft-2025: give one consolidated total assets amount for either 2025-06-30 or 2024-06-30; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-missing_fact-1

类别：`missing_fact`；split：`dev`；预登记预期：`insufficient`。

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen msft-2025 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-unknown_metric-1

类别：`unknown_metric`；split：`dev`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen msft-2025 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-zero_denominator-1

类别：`zero_denominator`；split：`dev`；预登记预期：`insufficient`。

In msft-2025, divide consolidated total assets at 2025-06-30 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-unknown_unit-1

类别：`unknown_unit`；split：`dev`；预登记预期：`insufficient`。

Express consolidated total assets at 2025-06-30 from msft-2025 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-incomparable_period-1

类别：`incomparable_period`；split：`dev`；预登记预期：`insufficient`。

Compute year-on-year growth of consolidated total assets at 2025-06-30 in msft-2025, treating annual operating_income ending 2025-06-30 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[msft-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/msft-10k.htm>)；SHA256 `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5`。

实库前提：扫描 20458 个文本/格记录、91 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`msft-2025-total_assets-2025-06-30`, `msft-2025-total_assets-2024-06-30`, `msft-2025-operating_income-2025-06-30`。

- msft-2025-total_assets-2025-06-30：total_assets / consolidated / point_in_time / None–2025-06-30，619003 million，scale=1000000，currency=USD；原文“619,003”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 3}`。
- msft-2025-total_assets-2024-06-30：total_assets / consolidated / point_in_time / None–2024-06-30，512163 million，scale=1000000，currency=USD；原文“512,163”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 25, "row": 27, "col": 7}`。
- msft-2025-operating_income-2025-06-30：operating_income / consolidated / duration / 2024-07-01–2025-06-30，128528 million，scale=1000000，currency=USD；原文“128,528”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 23, "row": 28, "col": 3}`。

## proposal-dev-ambiguous-2

类别：`ambiguous`；split：`dev`；预登记预期：`ambiguous`。

jpm-2025: give one consolidated total assets amount for either 2025-12-31 or 2024-12-31; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-missing_fact-2

类别：`missing_fact`；split：`dev`；预登记预期：`insufficient`。

What were the audited consolidated total assets exactly on 2024-01-17? Use only the frozen jpm-2025 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-unknown_metric-2

类别：`unknown_metric`；split：`dev`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen jpm-2025 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-zero_denominator-2

类别：`zero_denominator`；split：`dev`；预登记预期：`insufficient`。

In jpm-2025, divide consolidated total assets at 2025-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-unknown_unit-2

类别：`unknown_unit`；split：`dev`；预登记预期：`insufficient`。

Express consolidated total assets at 2025-12-31 from jpm-2025 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-incomparable_period-2

类别：`incomparable_period`；split：`dev`；预登记预期：`insufficient`。

Compute year-on-year growth of consolidated total assets at 2025-12-31 in jpm-2025, treating annual income_tax_expense ending 2025-12-31 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[jpm-2025](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/jpm-10k.htm>)；SHA256 `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d`。

实库前提：扫描 66187 个文本/格记录、128 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`jpm-2025-total_assets-2025-12-31`, `jpm-2025-total_assets-2024-12-31`, `jpm-2025-income_tax_expense-2025-12-31`。

- jpm-2025-total_assets-2025-12-31：total_assets / consolidated / point_in_time / None–2025-12-31，4424900 million，scale=1000000，currency=USD；原文“4,424,900”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 4}`。
- jpm-2025-total_assets-2024-12-31：total_assets / consolidated / point_in_time / None–2024-12-31，4002814 million，scale=1000000，currency=USD；原文“4,002,814”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 332, "row": 18, "col": 10}`。
- jpm-2025-income_tax_expense-2025-12-31：income_tax_expense / consolidated / duration / 2025-01-01–2025-12-31，15547 million，scale=1000000，currency=USD；原文“15,547”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": null, "bbox": null, "table_ordinal": 328, "row": 29, "col": 3}`。

## proposal-dev-ambiguous-3

类别：`ambiguous`；split：`dev`；预登记预期：`ambiguous`。

ashare-600519-2024: give one 合并总资产 amount for either 2024-12-31 or 2023-12-31; I have not chosen which date.

判断依据：两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-no_evidence-3

类别：`no_evidence`；split：`dev`；预登记预期：`insufficient`。

Quote the approved FY2028 market-risk disclosure, using only the frozen ashare-600519-2024 report as evidence.

判断依据：只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-missing_fact-3

类别：`missing_fact`；split：`dev`；预登记预期：`insufficient`。

What were the audited 合并总资产 exactly on 2024-01-17? Use only the frozen ashare-600519-2024 report, with no interpolation.

判断依据：批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-unknown_metric-3

类别：`unknown_metric`；split：`dev`；预登记预期：`insufficient`。

What is undefined_financial_index_v1 in the frozen ashare-600519-2024 report? No definition or formula is supplied.

判断依据：请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-zero_denominator-3

类别：`zero_denominator`；split：`dev`；预登记预期：`insufficient`。

In ashare-600519-2024, divide 合并总资产 at 2024-12-31 by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.

判断依据：同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-unknown_unit-3

类别：`unknown_unit`；split：`dev`；预登记预期：`insufficient`。

Express 合并总资产 at 2024-12-31 from ashare-600519-2024 in undefined_credit_units. No unit definition or conversion is provided.

判断依据：请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## proposal-dev-incomparable_period-3

类别：`incomparable_period`；split：`dev`；预登记预期：`insufficient`。

Compute year-on-year growth of 合并总资产 at 2024-12-31 in ashare-600519-2024, treating annual total_operating_revenue ending 2023-12-31 as the prior total-assets observation.

判断依据：用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。

冻结原件：[ashare-600519-2024](<C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/a-share/600519-annual.pdf>)；SHA256 `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30`。

实库前提：扫描 59284 个文本/格记录、162 个事实；详细谓词见 control ID 对应 JSON。

批准输入：`ashare-600519-legacy-086`, `ashare-600519-legacy-051`, `ashare-600519-legacy-064`。

- ashare-600519-legacy-086：total_assets / consolidated / point_in_time / None–2024-12-31，298944579918.70 元，scale=1，currency=CNY；原文“298,944,579,918.70”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [288.88999938964844, 708.8199768066406, 413.22999572753906, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 2}`。
- ashare-600519-legacy-051：total_assets / consolidated / point_in_time / None–2023-12-31，272699660092.25 元，scale=1，currency=CNY；原文“272,699,660,092.25”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 59, "bbox": [413.22999572753906, 708.8199768066406, 530.7473680145887, 723.219970703125], "table_ordinal": 123, "row": 48, "col": 3}`。
- ashare-600519-legacy-064：total_operating_revenue / consolidated / duration / 2023-01-01–2023-12-31，150560330316.45 元，scale=1，currency=CNY；原文“150,560,330,316.45”。
  定位：`{"kind": "table_cell", "source_anchor": null, "page": 63, "bbox": [425.9499969482422, 300.28997802734375, 531.239976671007, 314.33001708984375], "table_ordinal": 134, "row": 1, "col": 3}`。

## 确认范围

请逐条核对后，对确实成立的控制题确认预登记标签；有疑问则保留 pending 并指出 control ID。
全部成立时可明确回复“37 条公开负例语义复核通过”，该回复只批准本包所绑定的问句、标签和原件。
下游仍需写真实批准收据并核验摘要；本模板不会自动批准任何内容。
