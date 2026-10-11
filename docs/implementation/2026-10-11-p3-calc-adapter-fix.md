# P3 Calc 来源版本与具名输入适配

已完成 Calc 适配实现。对[上一轮真实交付](./2026-10-10-p3-source-context-fix.md)的固定 160+42 请求独立重计分：9/9 已交付计算载体通过版本、具名输入、资格及 Decimal 重算检查；计算来源组 8/22，公开总来源组 **85/203**、完整来源题 **63/160**。增加 8 个来源组、4 条完整来源题，退步 0。**本次未重新检索、未测新版延迟，P3 正式验收仍开放。**

| 原缺口 | 实际改动 | 验证 |
|---|---|---|
| 所有 Calc 无法声明冻结公式版本 | 从实际交付的规范公式字面建立版本；绝不按 Gold 答案倒推，旧 delta/rate 与无具名 numerator/denominator 拒绝 | 版本/表达式/角色与冻结 Calculation 契约逐字核验；真实 9 个 Calc 全部回放 |
| 实际 input_fact_ids 排列不是公式角色顺序 | 按完整指标身份分配负债/资产等角色；current/base 从真实日期确定 | Apple 实际数组为资产在前、负债在后，仍正确建立 total_liabilities / total_assets；反序数组结果保持 |
| 计算输入可能缺来源或失去资格 | 必须在本次交付中唯一存在 committed_fact 输入；实库核验身份/数值、exact 精度、未 superseded、无权威 mismatch，并包含全部已交付输入来源 | 缺输入、重复输入、缺来源、错误实际值、year、被替代与权威不符拒绝 |
| 数字正确就被当作计算完成 | 检查期间可比性，并按实际输入 Decimal 重算，核对输出值、单位、倍率、币种 | 错值/错口径、异指标/币种/范围/期间、缩短发生额区间拒绝；实际输入夹具有固定字节摘要 |

适配器仅接收实际 Calc item 与实际输入；Calc 的来源引用仍由统一 evidence-match-v1 严格判定。9 个载体通过不代表 9 条来源齐备：Tesla 经营利润及 Amazon、JPM、Microsoft 总资产变化额四题来源全部通过，另外五题仍缺严格匹配的来源上下文。另两条计算请求没有产出 Calc，实际 year 精度拒答保留，总分母仍为 11。

| 最终重计分指标 | 结果 |
|---|---|
| 固定公开请求 | 160 正例 + 42 负例，全部原真实请求文本保持 |
| Calc 载体资格、版本/角色及重算 | 9/9 已交付；计算请求总分母 11 |
| Calc 来源组 / 完整计算来源题 | 8/22；4/11 |
| 全部来源组 / 完整来源正例 | 85/203；63/160 |
| 新增完整来源题 / 退步 | 4；0 |
| 负例状态匹配 / 无数值 | 36/42；42/42，沿用原真实交付，未重判语义 |
| 新检索 / 新延迟 / 模型调用 | 均未执行；模型 API 调用 0 |
| 定向 / 当前工作树单元 | 107/107；2828/2828；失败、错误、跳过均 0 |

质量门覆盖当前工作树的既有新版修复及本次改动。新增真实 Calc 回归 37 条；106 项 integration 按单元命令排除，公开只读库的完整语料指纹另行核验。Ruff、389 文件格式及 245 源文件 mypy 通过，第三方 Starlette 弃用告警 1 条。保留 13 个既有改动/未跟踪路径，本次不将它们归入自己的提交。

本轮只从已运行 CentOS 的 `192.168.100.128:15432/fintrace_eval` 注册只读角色读取实际输入，并验证数据库/角色/事务只读状态。完整 corpus 在重计分前后均为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`，批准 Gold 摘要 `c7e84a5c22e776e1cdb27921e6e5df1caaa011905c1114492ea52c76b8001b0f`。未读私有 Holdout、未写库、未修改迁移或 SSH 权限。

原检索候选 app 摘要 `70786eb42050da323ebf1961724469831376ebb293a572c8bf5a403d563cdbd2`，原 runner 摘要 `d9b0b160f128165353d1db671ab24f3c5ef573d35b4fb6eb53c43a0574051a8a`；新适配脚本与契约源码单独记录于 summary.json 的 rescore_code_files。原 202 条 bundle 的字节摘要逐条绑定到 results.json，不把旧请求输出贴上当前新版检索标签。

新增摄入、事实及数据库代码与原生产收据有差异，当前 pipeline 守卫仍返回 `ingestion_dependency_changed_since_production`。本轮静态/单元未发现新修复引出的失败；这不代替新摄入实库生产验证。守卫保持，当前新版代码的 202 请求、延迟与业务成绩未测。接下来需完成新版生产语料与收据对齐，再对当前完整候选重跑；共享库既有迁移状态未回滚。

首次重计分被严格契约拒绝，原因是角色被传成 tuple，契约要求 list；已修复并增加真实回归。首次完整输出与选用状态保存在 initial-rejected，最终仅采用 rescore-v2，未拼接成绩或改写历史。

期间文字/PDF 字形、组合题严格双需求、两条 year 精度、六条不可比期间状态、剩余绑定/负例前提及正式私有复核/隔离/密封仍开放；没有正式 Recall@10、校准、ceiling 或 Holdout 成绩。

证据：[最终摘要](./2026-10-11-p3-calc-adapter-fix-evidence/summary.json)、[全部重计分](./2026-10-11-p3-calc-adapter-fix-evidence/results.json)、[实际 Calc 输入](./2026-10-11-p3-calc-adapter-fix-evidence/actual-calc-inputs.json)、[质量门](./2026-10-11-p3-calc-adapter-fix-evidence/validation.json)、[实际静态检查输出](./2026-10-11-p3-calc-adapter-fix-evidence/static-checks.json)、[原始质量门文件](./2026-10-11-p3-calc-adapter-fix-evidence/quality-results.zip)、[归档核验探针](./2026-10-11-p3-calc-adapter-fix-evidence/archive-probe.snapshot.txt)、[文件摘要](./2026-10-11-p3-calc-adapter-fix-evidence/files.sha256.json)。

复跑使用新目录：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_public_rescore.py --output backend/var/p3-calc-rescore-new
cd backend
.venv/Scripts/python.exe -m pytest tests/test_p3_calc_adapter.py tests/test_p3_public_live.py tests/test_p3_evidence_match.py
.venv/Scripts/python.exe -m pytest -m 'not integration'
```
