# P2 后续实现进度

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-09-28 | `3674df4` + 工作树 | A 股年度期间、扩展来源字段、三家公司独立金标准 | 150 条两年度金标准匹配；P2 总验收仍未关闭 |

## 本轮实现

| 领域 | 改动 | 回归保护 |
|---|---|---|
| A 股期间 | 新浪适配器按报表类型处理时点数与年初至今发生额；只接受法定季末，期间起点不从普通日期猜测 | 三家公司真实来源快照覆盖 2023–2024 的 8 个季末；期间、口径、币种和年报值逐项断言 |
| 中文年报表头 | 明确写出 `YYYY年度` 且年末为 12 月 31 日时，将流量区间标为精确年度；裸年份仍保留 `year` 精度 | 平安银行真实 PDF 的资产负债表与两张利润表坐标快照 |
| A 股金标准 | 平安银行、茅台、中国平安主报表可比指标建立两年度 PDF 格值 × 新浪独立来源回归 | 150 条 source-cell 金标准匹配；164 条候选没有同口径参考值，详见[真实验证记录](../reviews/2026-09-28-p2-validation-results.md) |
| 科目匹配 | `net_income` 排除“持续经营净利润”和“终止经营净利润”等子项 | 茅台利润表真实金标准捕获了总额与持续经营子项同值、但科目层级不同的形态 |
| 质量门 | 单测与真实数据库集成测试共用一份分支覆盖率数据，最后统一应用 89% 阈值 | 完整 `dev.py check` 通过；数字与复跑命令见[真实验证记录](../reviews/2026-09-28-p2-validation-results.md) |

## 当前交付边界

- 平安银行、茅台、中国平安的 150 条主报表金标准覆盖 2023 与 2024 两个年度，并与新浪辅助来源逐项比对。
- 三份 PDF 均已走全量生产解析并保留缺口；指标字典全部科目、附注和港股金标准仍未完成。
- 新浪是独立的辅助来源，不代表交易所官方数据。164 条候选没有同口径参考，未计作通过。
- 续表、来源裁决、历史回填、SEC 数据校验、LLM 补充抽取和计算代码已有实现；各自完整验收仍按验证记录和 TODO 中的未关闭范围推进。

## 复跑

```powershell
backend/.venv/Scripts/python.exe scripts/p2_priority_probe.py --full
backend/.venv/Scripts/python.exe scripts/p2_a_share_validation_probe.py
backend/.venv/Scripts/python.exe scripts/p2_a_share_fixture_capture.py
backend/.venv/Scripts/python.exe scripts/dev.py check
backend/.venv/Scripts/python.exe -m alembic check
```

原始解析明细由探针写入被 Git 忽略的 `backend/var/p2-a-share-priority.json`；本记录保留结论、精确数据和复跑方法，不内嵌整份机器输出。
