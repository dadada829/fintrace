# P2 v4 青岛啤酒抽取及PDF来源修复

**修复回归有效，P2尚未关闭。** 已消费的青岛啤酒报告整份225页、484张表完成生产解析、真实入库、查询、重放和回滚。范围为原审批v4包中的34条事实，原包805条及首跑失败快照均未改写；不能把本次单报告成绩与旧候选771/805拼接成805/805。

修复按原页显式主体表头的几何位置对齐金额列，支持原文复合附注编号，并由局部“人民币元”声明覆盖旧的“千”继承。PDF_LINES与PDF_TEXT表格坐标不同，仅以冻结原文SHA、同页、两个框各自唯一命中的同一个原始数值单词证明来源等价；同金额、异年度、母公司格、歧义框和八维身份错绑均不能替代原格。逐事实证明保存在评测JSON的 `source_equivalence`。

| 最终指标 | 精确结果 | 结论 |
|---|---|---|
| 单报告事实计数 | 34 match、0 mismatch、0 no_data、0 unscored | 固定分母34 |
| 返回精确率、覆盖率、全分母exact | 各34/34 =100% | 本报告全部匹配 |
| 严重错误及全部返回事实来源审计 | 严重错误0；来源错误0/159 | 来源审计通过；不代表159条均有gold标签 |
| 独立原词核验 | 34/34；原页词元379/379与夹具一致 | 原文hash不变 |
| 重放、账目、回滚 | 1/1重放零新增；缺口账目差异0；回滚前后行数一致 | 通过 |
| PDF两通道 | 健康20、碎裂20；健康误拒0/20，规则与LLM碎裂泄漏各0/20 | 通过 |
| 运行时严格真库 | 39通过、0失败、0跳过；两项硬门均退出0 | 通过 |
| 定向双向及抽取回归 | 654通过、0失败、0错误、0跳过 | 通过 |
| 完整工程质量门 | 1612单元、95真实数据库集成通过；0失败、0跳过 | 退出0 |
| 合并行与分支覆盖率 | 7876/8634 =91.22075515404215% | ≥90%，通过 |
| 静态门 | 离线依赖锁、Ruff通过；格式276文件、mypy 185文件通过 | 通过 |
| 单报告统一入口整体状态 | `failed`，退出1；官方双来源0条 | 单报告缺SEC切片，且不满足完整核心前置；不能关闭P2 |
| 生产回归与完整质量门耗时 | 268.95177110000077秒；491.70173429999886秒 | 分别对应各自完整运行 |

生产候选SHA256：`af61d836a72b2ca704e7cb272ed9370979eeac4d92bf053722cd5c7f60475b5e`；评测器SHA256：`fe28740525739f8f99078fe18f1dc4c0f793682c70d834b7275d0a4b2a37b8c4`。
原审批v4 manifest SHA256：`690723aa58f883209778fe16ed76273ea421e1d960de9ffc502f7bed69e84172`。本次固定集输入、审批、原报告与消费绑定见[最终机器摘要](p2-v4-extraction-repair-v1/final-results.json)。

[原v4首次未见正式验收](2026-10-04-p2-core-v4-first-run.md)仍为771/805，覆盖率及A股切片未通过。4份原保留报告已经消费；本轮两次生产回归消费记录均保留，账本累计3个事件，不能退款或恢复未见资格。本轮尚未重跑完整805条固定集；正式关闭仍须另冻独立标注的新未见报告、获得绑定整包的真实审批，并由同一候选一次跑完完整退出门。既有第三方弃用提示未升级依赖，不影响通过结果。

[生产回归摘要](p2-v4-extraction-repair-v1/regression-summary.json)、[逐事实结果](p2-v4-extraction-repair-v1/regression-cases.csv)、[来源/重放/回滚/硬门证据](p2-v4-extraction-repair-v1/regression-details.json.gz)、[同候选来源判定对照](p2-v4-extraction-repair-v1/source-classification-comparison.json)、[质量门原始输出](p2-v4-extraction-repair-v1/quality.log.gz)、[消费快照](p2-v4-extraction-repair-v1/consumption.json)、[20份快照字节清单](p2-v4-extraction-repair-v1/evidence.json)。原来源误拒输出封存于独立gzip，不覆盖历史成绩。

复跑入口（已消费单报告回归，不得用于关闭P2）：

```powershell
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-v4-extraction-repair-v1/pilot-manifest.json --mode regression
backend/.venv/Scripts/python.exe scripts/dev.py check
```
