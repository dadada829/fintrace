# R12 两条已复核披露的离线准入

日期：2026-10-19。Amazon FY2025、Oracle FY2023（披露于 FY2024 年报）的两条既有独立复核结论已接入运行。**两条 R12 均从 unassessed 变为 triggered；其余规则的结论、原因、输入、计算值和资格引用保持一致。** 新增五个段落金额、十八处数字分类，未绑定财务数字为零。

| 范围 | 表格事实 | 段落金额 | 规则评估 | clear | triggered | unassessed |
|---|---:|---:|---:|---:|---:|---:|
| 三份目标 AAPL/MSFT/AMZN | 290 | 4 | 96 | 26 | 1 | 69 |
| 六份开发报告合计 | 575 | 5 | 192 | 38 | 2 | 152 |

覆盖来自[六份报告实际回放](../r12-coverage-v1/coverage.json)，每份使用其完整现行输入，没有按规则拼接成绩。当前已准入披露共七条：R11 五条、R12 两条。段落金额分别为折旧及摊销费用增加、净利润减少、基本/稀释每股收益减少、运营费用减少；数值相同的两处每股收益仍分别绑定各自位置和口径。

## 实现与来源

原有 `SnapshotFact` 和表格快照保持不变。新增 `NarrativeAmount` 在完整冻结输入中单独登记，保留完整原文、真实 chunk/块身份、HTML anchor、数字字符区间、主体/期间、币种、单位/倍率、标注责任和冻结资格。空的新增账册不参与旧输入序列化，旧输入身份和历史报告可逐字回放。

先在两份公开只读副本中回查实际完整段落及真实 chunk，再禁止 TCP 构建离线后继。独立判断仍归属原复核人 user，金额定位标注人如实记录 codex；没有新增独立 gold。不能把段落金额选作表格收入/成本，错误单位、期间、位置、事实身份及超资源限额均拒绝。

- [公开副本来源回读](../r12-source-readback-v1/manifest.json)：两份原件、两个完整段落及真实 chunk；源库写入零。
- [后继与原始复核摘要](manifest.json)：包含两个后继输入、报告和资格的摘要。
- [Amazon 后继报告](amzn-2025/report.md)、[Oracle 后继报告](orcl-2024/report.md)。
- [当前覆盖入口](../r12-coverage-v1/README.md)：六份现行输入/报告路径和摘要。
- [增量验证汇总](verification.json)：本轮按影响范围运行的结果。

## 实际验证

| 范围 | 通过 | 失败 | 跳过 |
|---|---:|---:|---:|
| 新增真实 R12/单位/身份/资源/报告出口用例 | 25 | 0 | 0 |
| 受影响的业务、证据、评测出口、同业和计算边界回归 | 39 | 0 | 0 |
| 新增真实 PostgreSQL 八阶段及原子发布 | 1 | 0 | 0 |
| 合计 | 65 | 0 | 0 |

集成检查仅在随机自有 schema 中注册输入、执行八阶段并产生一次原子发布；模型预算账本和供应商 receipt 均为零，schema 随测试清理。真实段落金额经过服务端登记、JSONB 存储、worker、报告校验和最终发布；没有启用生产流程。禁止 TCP 的报告重放、Ruff 和差异检查通过。既有 Starlette/httpx 弃用提示保留。未跑全量，未受影响的 J/K/L/M 样本核对结果复用。

```powershell
backend/.venv/Scripts/python.exe scripts/p5_admit_reviewed_policies.py --verify-only
backend/.venv/Scripts/python.exe scripts/p5_verify_policy_admission.py --verify-only
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_reviewed_policies.py -q
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_policy_workflow_integration.py -m integration -q
```

独立 gold 仍为 52 条（14 正/38 负），各规则五正五负门槛、阈值校准、合格同业、供应商计费/来源资格、三份真实在线报告及十份未见验收仍开放。本轮只闭合这两条既有 R12 的离线输入缺口，没有扩大为一般文字金额自动抽取或多币种支持。
