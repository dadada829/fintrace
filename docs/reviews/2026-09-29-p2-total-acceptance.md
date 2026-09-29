# 2026-09-29 P2 总体验收复核

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-09-29 | `a9d562a` | 完整质量门：`scripts/dev.py check`，随后 `alembic check` | 714 单测 + 67 PostgreSQL 集成测试通过；合并分支覆盖率 90.2282%；迁移无漂移 |
| 2026-09-29 | `a9d562a` | 三份 A 股完整年报 PDF、Sina 独立来源及事务内数据库回读 | 162 条源格金标准通过；162 match、152 no_data、0 mismatch；160 个唯一事实查询通过 |
| 2026-09-29 | `a9d562a` | 对照 ROADMAP P2 退出标准审阅现有证据 | 工程质量门通过；20 份年报 ≥97% 主科目准确率等整体退出项仍未验收 |

## 判定范围

本轮按 [ROADMAP Phase 2 退出标准](../../ROADMAP.md)核对生产代码、真实报告抽取、独立来源比对、数据库读回、迁移和项目质量门。具体年报源格验收见 [A 股 PDF 数据库端到端记录](./2026-09-29-p2-a-share-pdf-database-e2e.md)；SEC PDF 闸门、权威度评测和事实数据库记录见下方链接。

**结果：工程质量门和已覆盖的端到端路径通过；P2 整体退出标准仍未关闭。** 当前没有满足“20 份年报主要科目 exact match ≥97%”的评测集与计算结果。未取得同口径参考值的候选继续记为 `no_data`，没有计作匹配。

## 完整质量门

仓库根目录执行 `backend\.venv\Scripts\python.exe -u scripts\dev.py check`，退出码 **0**，最终输出“全部检查通过”。

| 检查 | 实际结果 |
|---|---|
| Ruff lint | 通过：`All checks passed!` |
| 格式 | 通过：180 files already formatted |
| mypy | 通过：140 source files，0 错误 |
| 单元测试 | **714 passed、67 deselected**，109.84 秒；1 条既有 Starlette/httpx deprecation warning |
| PostgreSQL 集成测试 | **67 passed、714 deselected**，141.14 秒；1 条既有 Starlette/httpx deprecation warning |
| 合并分支覆盖率 | **90.2282%**，5,250 statements / 406 missed / 1,586 branches / 156 partial；高于 89% 阈值 |
| Alembic | `No new upgrade operations detected.` |

覆盖率由 `backend/.coverage` 的 Coverage API 读取到四位小数；文本报告中的总行按整数显示为 90%。

## 已验证的真实报告路径

### A 股 PDF、来源与数据库

平安银行（000001）、贵州茅台（600519）、中国平安（601318）三份 2023–2024 年报的完整 PDF 进入生产解析与落库回读：

| 验收项 | 实际结果 |
|---|---|
| 解析规模 | 785 页、968 张逻辑表、158,948 个格、9,691 个 chunk；15 张跨页表 |
| PDF 硬金标准 | **162/162** 精确源格、期间、主体范围和人民币值通过；按公司为 42、70、50 条 |
| 新浪独立来源 | **162 match、152 no_data、0 mismatch**；10,641 个规范化观察值 |
| `no_data` 分类 | 108 条只找到相反主体范围的观察值；44 条没有该指标同期间观察值；两类都不是通过 |
| 全表数据库回读 | **158,948/158,948** 单元格一致；22,503 个数值格；表格矩阵和源坐标差异 0 |
| Facts 查询 | **160/160** 唯一金标准身份通过；162 条源格里有 2 组同身份同值重复 |
| 回滚 | 事务回滚后开发库计数与基线完全一致 |

本轮把五个已由真实值验证的新浪字段别名接入映射，新增 12 条主报表金标准；具体字段和逐公司结果见 [A 股数据库验收记录 §新浪字段映射扩展](./2026-09-29-p2-a-share-pdf-database-e2e.md)。`metric_dict` 有 83 项，满足 ROADMAP 的数量门槛；这不代表所有 A 股科目已有来源映射。

### SEC 与 PDF 回退

- [SEC 事实数据库端到端验收](./2026-09-28-p2-facts-database-e2e.md)：10 份 SEC 申报进入事务内生产流水线，8/8 精确值、期间、源格、来源权威度和 row chunk 查询通过；910 facts 与 3,219 fact gaps 随事务回滚，数据库基线不变。
- [SEC 权威度与期间评测](./2026-09-28-p2-authority-period-evaluation.md)：18 份年报的 631 组表内判据与 354 个事实身份评测，0 失败。该评测验证来源排序，不是主要科目抽取准确率评测。
- [PDF 孪生样本闸门复核](./2026-09-28-p2-pdf-guard-real-twins.md)：五份 SEC 年报指定审计主报表页有 9 张低质量表、23 个质量拒绝缺口；MSFT 健康表 6 项与 HTML 值和精确期间匹配。BABA 另有 2 项仅具 YEAR 精度，精确期间校验均拒绝为 `NO_DATA`。样本范围不覆盖整份 PDF 与附注。

## ROADMAP 退出项核对

| 退出项 | 状态 | 依据与未关闭范围 |
|---|---|---|
| `metric_dict` 至少 80 项 | 通过数量门槛 | 当前 83 项；A 股所有科目和附注尚未全覆盖 |
| 事实口径、来源裁决、事实查询与来源坐标 | 已接入并通过所列真实样本 | A 股 160 个唯一身份、SEC 8 个查询完成源格/chunk 回读；未由此证明所有候选均正确 |
| PDF 回退的事实层结构校验 | 指定样本通过 | 真实孪生样本中验证了拒绝与接纳路径；未测扫描件、OCR 和整份附注覆盖 |
| 主要科目 exact match ≥97% | **未验收** | 20 份（美股 10 + A 股 10）报告的统一主科目金标准集尚未建立；当前 162 条 A 股金标准覆盖三家公司、两个年度 |
| A 股第二来源 | 部分覆盖 | 当前使用新浪辅助数据；交易所/巨潮官方来源校验仍未完成，152 条 `no_data` 需逐项补齐或审阅 |
| 港股、真实季度报告、EPS 拆行和附注事实 | **未验收** | 尚无相应完整真实样本回归及覆盖结论 |
| LLM 通道与确定性计算的广泛真实样本评测 | 部分覆盖 | 生产接入和既有单元测试已存在；缺少与 20 份文档退出标准相符的独立金标准结果 |

## 可复现命令

仓库根目录 PowerShell：

```powershell
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
backend\.venv\Scripts\python.exe -u scripts\dev.py check
backend\.venv\Scripts\python.exe scripts\p2_a_share_validation_probe.py
backend\.venv\Scripts\python.exe -u scripts\p2_a_share_pdf_e2e.py
backend\.venv\Scripts\python.exe scripts\p2_facts_e2e.py
```

在 `backend/` 执行迁移漂移检查：

```powershell
.\.venv\Scripts\python.exe -m alembic check
```

## 后续关闭顺序

1. 固定 20 份年报及主科目清单，按美股/A 股各 10 份收集独立来源和逐格金标准，再计算 exact match 与口径归一结果。
2. 审阅 152 条 A 股 `no_data`：优先补齐 108 条主体范围参考；对其余 44 条确认新浪字段缺失、指标不适用或需要另一独立来源。
3. 用真实港股和季度报告补充期间、EPS 拆行与附注事实样本，再对 LLM 补充抽取和确定性计算做对应评测。

完成这些数据验收之前，P2 保持进行中。
