# P3 Apple 许可题来源争议复核：确认替代原文未登记

负责人选择“暂不调用新型号，先复核来源争议”后，离线复核两道 Train 题全部四路输出。**8/8 窗口交付了第191段真实原文，其中6个冻结支持标签为0；Gold只登记第126段，独立来源目录也没有第191段。**第191段明确谈到无法按合理条件取得必要许可，工程判断它能够覆盖原问句“obtaining or renewing”中的获取分支。等价性增补仍待负责人独立批准，旧 Gold、来源目录、标签及历史指标保持。

## 发现与依据

| 编号 | 结论 / 影响 | 可复现依据 / 建议 |
| --- | --- | --- |
| F-01 | 确认参考来源遗漏；冻结来源覆盖负标签不能直接解释成语义不支持 | 同一原件的第191段明确披露获取许可的不确定性，但两题 disclosure 组仅有第126段，来源目录无191。建议保留126，给两题追加191为等价来源，并登记对应来源单元 |
| F-02 | 追加审查出现扩大问题要求，不能把拒绝当作语义修复 | 原问句使用“obtaining or renewing”；部分拒绝理由是缺少 renewing，要求两方面都证明。是否接受只覆盖获取分支的明确原文，应按原题语义独立复核，不能为了匹配旧标签改成 and |
| F-03 | 增补只改 Gold 仍不够；适配器先要求独立目录中存在真实来源单元 | 现有 `ActualAdapter.references` 先在来源目录回读，再匹配 Gold。复核包同时提供真实191来源单元与两题新增 alternative，保留原单位和既有分组 |
| F-04 | 其他语义缺陷未因此解决 | Intel 供需方向、平安银行项目归属以及原格误拒仍保持开放；不能用 Apple 来源问题洗掉其他错误或正常对照退化 |

这两道题是 `guide50-narrative-aapl-2025-3` 和 `guide50-diagnostic-aapl-2025-cfo_operating-2025-09-27`；第二题金额组已经命中，争议在披露组。两题均来自已冻结的 Train 白名单，只解析这2个 Gold 对象，没有解析新 Dev 标签或私有 Holdout。

完整原件 SHA256 为 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`。按原生 HTML 读取器回放，126、190、191三个锚点均唯一存在；190是相邻标题，仅作上下文，不提议单独当答案。原件的191段明确包含：

> The Company is not always able to obtain all necessary licenses to third-party intellectual property rights on commercially reasonable terms or at all.

本轮没有把当前引用做模糊匹配：在每个冻结 Bundle 已交付的 narrative 原文中，找到同一文件摘要、同一191锚点、有效引用摘要及可唯一匹配的完整原文。部分检索正文片段有额外排版空白，但同一 Bundle 另有精确原件上下文；核验使用后者，没有删除标点或放宽既有 quote-norm-v1。

## 验证范围与条件性影响

| 验证项 | 结果 |
| --- | --- |
| 原冻结问句 | 2条 Train；原问句、金额、期间、范围保持 |
| 原四路窗口 | 8条；全部回查原始样本摘要 |
| 可精确回放的191来源 | 8/8 |
| 当前冻结正 / 负标签 | 2 / 6，均保持原值 |
| 若负责人批准增补，拟议来源匹配器覆盖 | 8/8；新增匹配与原有命中组联合可完整覆盖 |
| 新模型调用 / 新数据库连接 | 0 / 0 |
| 正式重评分 / 新校准注册 | 0 / 0 |

条件性的8/8是**离线来源匹配回放**，不是模型准确率，不是已经修改的标签，更不是P3验收通过。6个旧负标签的潜在变化不能直接拼回旧成绩宣布达标。原 `gold.json` 摘要 `d9a00b7b6ed164736446b90015ef34202215c2f55093106c66225526329edf3d`、`sources.json` 摘要 `1e95df6a3d18f54ea5cbd74dad54714c4a239e8e1625eba021dc416a94c6ebfa` 前后保持。

Python3.13.12及工程Python3.11.16均完成离线核验：4个逻辑复核文件逐字相同，两份原件ZIP均还原为同一原件字节，各自复核包摘要全部通过；3个不在Train白名单的输入在JSON解码前被拒绝。Ruff和503文件格式检查通过。本轮没有改生产或测试实现，不为只读复核重新支付模型费用或重复全量业务验收。

## 复核包与复跑

[负责人独立复核册](../evaluation/p3/public-apple-license-source-review-v1/review.md)不展示候选系统响应、判定或分数，包含两条冻结问句、原登记依据、相邻标题和拟增补原文，并提供完整原件与拟议增补JSON。[8窗口逐项证据](../evaluation/p3/public-apple-license-source-review-v1/window-audit.json)、[绑定摘要的复核请求](../evaluation/p3/public-apple-license-source-review-v1/review-request.json)、[双环境独立验证收据](2026-10-14-p3-accuracy-preaccept-evidence/source-dispute-quality-v1.json)及两个原始输出保留。

复跑入口：`scripts/p3_source_dispute_audit.py --binding D:/fintrace-engineering/backend/var/p3-public-rebuild-v4/binding --train-run D:/fintrace-engineering/backend/var/p3-support-verification-train-v3 --baseline D:/fintrace-engineering/backend/var/p3-public-calibration-measurement-v2 --original backend/var/samples/html/aapl-10k.htm --output <新目录>`。工程输出包与负责人复核包的逻辑数据已逐字比对。

负责人批准前不应用增补。批准后应新建来源/真值版本，保留旧包，再离线重算受影响Train来源覆盖；不得覆盖旧绑定文件、隐去旧失败或借此调整新Dev标签。[另一型号试验](../adr/0051-p3-support-model-capability-trial.md)继续暂缓，无新型号调用。
