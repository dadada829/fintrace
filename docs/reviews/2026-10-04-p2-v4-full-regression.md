# P2 v4 完整固定集回归及退出门核对

**完整固定集业务门与两项运行硬门全部通过，P2正式退出仍未关闭。** 同一候选 `a372cf3` 一次处理20份年度报告（SEC/A股各10份）及已审批805条固定事实。未改标签、分母或审批，LLM关闭、OCR开启；本次为 `--mode regression`。

| 门 | 最终精确结果 | 结论 |
|---|---|---|
| 事实计数 | 805 match、0 mismatch、0 no_data、0 unscored | 全部匹配 |
| 返回精确率 | 805/805 =100% | ≥99%，通过 |
| 覆盖率 | 805/805 =100% | ≥96%，通过 |
| 全分母exact | 805/805 =100% | ≥95%，通过 |
| 双市场exact | SEC449/449、A股356/356，均100% | 各≥93%，通过 |
| 冻结子集exact | 开发644/644、原保留161/161 | 原保留已消费，仅作回归 |
| 官方容差内一致 | 445/449 =99.10913140311804% | ≥100条且≥99%，通过 |
| 零容忍及来源 | 严重错误0；全部返回事实来源错误0/2172 | 通过；2172条来源审计不等于全部都有gold |
| 重放、账目、回滚 | 20/20重放零新增；缺口账目差异0；回滚前后行数一致 | 通过 |
| PDF两通道 | 健康20、碎裂20；健康误拒0/20，规则与接地LLM碎裂泄漏各0/20 | 通过 |
| 运行时严格真库 | 39通过、0失败、0跳过；两项硬门均退出0 | 通过 |
| 消费防线回归 | 27通过、0失败、0错误、0跳过 | 通过 |
| 同候选工程质量门 | 1612单元、95真库集成通过；0失败、0跳过；覆盖率7876/8634 =91.22075515404215% | 复用相同指纹的已通过完整质量门 |
| 完整运行耗时 | 2250.1847849000005秒 | 本次单轮完整运行 |
| 尚缺的正式退出前置 | 实际未见保留报告0/20，要求至少4/20 | 仍未满足 |
| 统一入口整体状态 | `incomplete`，退出2 | 不宣称P2正式关闭 |

官方4条非匹配均保留为来源冲突：沃尔玛与可口可乐各2条权益；未删除、改分母或按gold挑选参考。34条PDF来源等价匹配逐一包含原文件SHA、物理页和唯一原始数值单词证明。

生产SHA256：`af61d836a72b2ca704e7cb272ed9370979eeac4d92bf053722cd5c7f60475b5e`。评测器SHA256：`fe28740525739f8f99078fe18f1dc4c0f793682c70d834b7275d0a4b2a37b8c4`。
manifest SHA256：`690723aa58f883209778fe16ed76273ea421e1d960de9ffc502f7bed69e84172`；审批SHA256：`be86607b341eddad020649dac84a01ef522edf0dfacb80babd7099d5087ef455`。输入与代码运行前后均一致，同候选工程门的字节绑定见[质量证据绑定](p2-core-v4-full-regression/quality-binding.json)，本次未重复执行该工程门。

消费事件：`56d0c43e6a324ad5983c020c4d873622`；账本累计4个事件。原v4的4份保留报告均已消费，不恢复未见资格。此次805/805来自完整同候选运行，未拼接[原v4首跑771/805](2026-10-04-p2-core-v4-first-run.md)与[单报告修复34/34](2026-10-04-p2-v4-extraction-repair.md)；原首跑失败、审批候审包和此前修复快照均保持原样。当前没有本轮已复现的未修复代码缺陷，正式关闭剩余新未见报告的独立冻结、整包审批及同候选完整验收。

[最终摘要](p2-core-v4-full-regression/summary.json)、[逐事实结果](p2-core-v4-full-regression/cases.csv)、[来源与硬门原始证据](p2-core-v4-full-regression/details.json.gz)、[消费快照](p2-core-v4-full-regression/consumption.json)、[完整性结论](p2-core-v4-full-regression/integrity.json)、[13份快照字节清单](p2-core-v4-full-regression/evidence.json)。既有第三方弃用提示未改变依赖。

复跑入口（已消费固定集，不能用于声明未见验收）：

```powershell
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v4/manifest.json --approval docs/reviews/p2-core-labels-v4/approval.json --mode regression
```
