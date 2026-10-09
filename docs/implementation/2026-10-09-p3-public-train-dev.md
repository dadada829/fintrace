# P3 公开 Train/Dev 160 题草案

本阶段完成公开题集的工程准备：Train 100 / Dev 60，沿用已独立复核的原 50 题并新增 110 题。来源仅为已有 P2 v5 验收消费记录的 20 份已见报告；新增问题及跨页规则仍待独立复核，正式 Task 4 未关闭。

| 最终核验 | 结果 |
|---|---:|
| Train：Structured / Table / Narrative / Diagnostic | 30 / 25 / 25 / 20 |
| Dev：Structured / Table / Narrative / Diagnostic | 18 / 15 / 15 / 12 |
| 必需证据组来源核验 | 203 / 203，通过；失败 0 |
| 批准财务身份及数值输入追溯 | 131 / 131 |
| 已见原文件字节摘要 | 20 / 20 |
| 独立原文来源单元 | 347 |
| 原 50 题逐字保持 | 50 / 50 |
| 重用原公开七题的等义问题 | 0 |
| Train/Dev 家族及问题家族交集 | 0 / 0 |

数值真值沿用批准 P2 v5 并从原 DOM / PDF 原生字层回读；生产解析器只提供可重放 HTML 锚点。旧清单中 Intel、Adobe、海螺水泥、福耀玻璃当时标为未消费，但其后 P2 v5 正式消费链已记录这四份，现均为已见来源，不计入当前六份 Holdout。

茅台合并资产负债表有跨页表头：原表 101 行、240 个非空格完整回读，物理页 58 的真实期间格与页 59 的总资产格分别保留页码和 bbox，不在续页补写年份。[跨页规则补充草案](../evaluation/p3/public-train-dev-160-draft-v1/continuation-addendum.md)须随新增题目独立复核；原冻结指南和旧审批保持不变。

Meta 的一段完整原文在两个生产块中出现，按内容查找不能唯一定位；实际 DOM 链绑定 `html[1]>body[1]>div[90]#1`。所选块与独立原文内容相同，全部新 HTML 引文差异为 0；没有修改原引文或 `quote-norm-v1`。

工程来源核验给予全部独立来源，未执行排名系统，不是检索成绩。题目虽满足 `acceptance_ready` 字段要求，仍为 `binding=unbound`，`independent_review_complete=false`、`formal_acceptance=false`。该 160 题包不含负例或私有 Gold；40 条 Holdout、七类负例、实际 corpus binding、协议采纳及隔离收据继续开放。

最终证据见 [来源核验](./2026-10-09-p3-public-train-dev-evidence/final/source-audit.json)、[质量门](./2026-10-09-p3-public-train-dev-evidence/final/quality.json)、[逐字重建与实际 DOM 证明](./2026-10-09-p3-public-train-dev-evidence/replay.json)、[原始 PDF 页面](./2026-10-09-p3-public-train-dev-evidence/pages/ashare-600519-2024-p58.png)。完整单元测试通过 2,397，失败/错误/跳过均为 0，105 条集成测试由既有配置排除；22 条新旧定向回归通过。Ruff、362 文件格式检查、229 源文件 mypy 和依赖锁检查通过；保留既有 Starlette/httpx 弃用警告。

新增回归覆盖真实跨页期间格或行标签缺失拒绝、Meta 稳定位置、文件漂移在原文读取前拒绝、已见声明不能替代消费链、重写复核状态拒绝及禁止覆盖历史包。未运行 VM 私有候选、未读取 Holdout 正文/Gold/凭据；root SSH 保持用户要求的状态。

复跑入口（根目录使用项目 Python）：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_validate_public_train_dev.py --packet-dir docs/evaluation/p3/public-train-dev-160-draft-v1 --output backend/var/public160-source-audit-new.json
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-public-train-dev-evidence/replay.py backend/var/public160-replay-new
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-public-train-dev-evidence/verify.py backend/var/public160-quality-new
```

下一步由负责人按 [复核入口](../evaluation/p3/public-train-dev-160-draft-v1/guide.md)和[复核册](../evaluation/p3/public-train-dev-160-draft-v1/review.md)实际检查新增 110 题及跨页补充，绑定 [复核请求](../evaluation/p3/public-train-dev-160-draft-v1/review-request.json)摘要记录结论；旧 50 题审批不能扩大适用范围。
