# R12：已宣布未来变更口径与 O 批后继

日期：2026-10-19。用户选择的方案 A 已写入 [ADR-0058](../../../adr/0058-p5-policy-change-timing.md)并实现：当期及已宣布未来重大变更均提示，报告分别标注报告期、生效期间和预测/已实现性质。[原答复回执](decision.json)仅确认业务口径，不代表用户已独立复核新个案。

输入新增有原文位置和核验摘要约束的事件上下文；预测金额须绑定同段原文及 forecast 性质，不能借用碰巧同值的表格实际数。报告出口通过完整重放防止删除提示或把预测改为实际。同一事件的冲突判断仍拒绝；不同事件的非重大判断不遮蔽已有重大事件。

可查看[预测提示的工程示例](engineering/forecast-report.md)及[实际影响的工程示例](engineering/realized-report.md)。两者使用同一事件身份、不同年度原文与金额性质；示例仅验证接线，不是新取得业务资格的报告。

本轮 **80 项唯一增量检查通过、失败 0、跳过 0**：29 项新增单元检查、50 项受影响回归及 1 项真实 PostgreSQL 八阶段发布。新增检查使用真实公开段落，工程回执明确标注 codex，不作为独立业务标签。旧输入/政策/报告的新增空字段不序列化，现行六份开发报告均逐字重放成功，财务数字未绑定数为 0。没有跑全量测试；未受影响的 J/K/L/M/N 样本检查复用历史结果。

| 材料 | 当前处置 |
|---|---|
| O1 Adobe FY2022、O2 Kohl’s FY2021 | 两个负例草案，仍待独立复核完整业务含义及其他附注 |
| O3 Adobe FY2023 | 寿命文字差异不等于已证实实际变更或重大影响，继续暂缓 |
| O4 Adobe FY2024 | 三项未来准则影响仍在评估，继续暂缓；不当作负例 |
| O5 Microsoft FY2022 | 未来重大变更正例候选：FY2023 生效、预计运营利润增加 37 亿美元；不是 FY2022 已实现利润 |
| O6 Oracle FY2023 | 否决负例：概述范围不能覆盖 Note 1 的实际变更，原文与已有独立正例一致 |

[O 批决策前快照](../../../evaluation/p5/development-expansion-v3/batches/r12-negative-scope-v1/README.md)保存 780 个政策范围原文块及 8,035 个全文块的变更词扫描；扫描不是独立通读全部附注。本后继用[逐项状态](dispositions.json)明确 O5 的变化，不改原快照的 pending。

O5 的预测与 N1 的实际影响共用[同一事件依赖](event-dependencies.json)，不另增加独立事件。L/M/N/O 补充事件/期间候选仍为九个，另加一个同事件的预测来源视图。公开消费清单仍为 33 文件/32 家族；原 192 项仍为 78 项有核对记录、114 项尚无核对，独立 gold 仍为 52 条（14 正/38 负）。

[独立标签重算](threshold-readiness.json)仍为 0/12 规则满足五正五负最低计数，配额合计缺 51 正/34 负，R12 缺 3 正/5 负；五项业务阈值未选。当前六份运行输入未迁移到新口径、O5 未获业务准入；仍为 575 条表格事实另加 5 条段落金额，38 clear/2 triggered/152 unassessed。真实在线开发报告 0/3、未见年报 0/10，本轮模型发送为 0。

精确结果、测试收据及代码摘要见 [verification.json](verification.json)，冻结材料见 [manifest.json](manifest.json)。历史 R12 准入记录继续对应原候选代码，本次后继另记当前验证，不改旧证明摘要。已有 Starlette/httpx 弃用提醒仍存在。

复跑入口（仓库根）：

```powershell
backend/.venv/Scripts/python.exe scripts/p5_prepare_policy_negatives.py --verify-only
backend/.venv/Scripts/python.exe scripts/p5_apply_policy_timing.py --verify-only
backend/.venv/Scripts/python.exe scripts/p5_verify_policy_admission.py --verify-only
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_policy_timing.py backend/tests/test_p5_policy_negative_scope.py backend/tests/test_p5_policy_timing_decision.py -q
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_policy_workflow_integration.py -m integration -k announced_future -q
```

下一步继续按真实 gold 的规则缺口补证和独立复核，再定阈值；来源及供应商正式条件、具体预算齐备后，才能进入三份在线开发报告和十份未见年报验收。
