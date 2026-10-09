# P3 Task 4：50 题公开标注指南试点草案

本阶段已完成 50 条真实已见报告题目、指南草案、逐题复核册、可重建工具与来源核验。
**工程准备通过，独立人工复核待完成；指南尚未冻结，Task 4 正式密封保持开放。**

| 最终有效指标 | 结果 |
|---|---|
| 试点问题 | 50，四份已见报告 |
| split | Train 50、Dev 0、Holdout 0；使用出题前登记的 Train，不改 document plan |
| 类型 | Structured 15（直接事实 10、两输入计算 5）、Table 13、Narrative 12、Diagnostic 10 |
| 必需证据组来源检查 | 65/65 通过，0 失败 |
| 批准财务输入追溯 | 43/43，与冻结 P2 v5 身份及原格一致 |
| 原文件字节摘要 | 4/4 一致 |
| 原子来源 | 108，保留真实上下文定位 |
| 与原公开七题等义重复 | 0 |
| 固定来源重建 | 7/7 文件逐字一致 |
| A 股物理原页视觉核对 | 平安银行 7 页、美的 3 页，共 10 页 |
| 新增回归测试 | 8 通过 |
| 全量单元测试 | 2383 通过，0 失败、0 错误、0 跳过；105 个 integration 用例未选择；139.17 秒 |
| 项目质量门 | Ruff、格式（359 文件）、mypy（228 文件）、离线依赖锁检查均通过 |

单元测试出现 1 条已有 Starlette/httpx 弃用告警。本阶段没有连接正式评测库、执行排名或计算检索成绩。
来源检查将全部核对原文给予匹配函数，只证明 Gold 要求可从原文重放；不作为召回率。

## 复核入口

先阅读 [标注指南草案](../evaluation/p3/guideline-pilot-50-draft-v1/guide.md)，
然后逐题检查 [50 题复核册](../evaluation/p3/guideline-pilot-50-draft-v1/review.md)。
[Gold JSON](../evaluation/p3/guideline-pilot-50-draft-v1/gold.json)保存全部财务身份、输入、单位、倍率、币种及定位，
[来源目录](../evaluation/p3/guideline-pilot-50-draft-v1/sources.json)保存原格和期间/行标签的真实上下文。

| 已见报告 | 冻结原文缓存 |
|---|---|
| Apple 2025 | [原 HTML](../../backend/var/samples/html/aapl-10k.htm) |
| Tesla 2024 | [原 HTML](../../backend/var/samples/html/tsla-10k.htm) |
| 平安银行 2024 | [原 PDF](../../backend/var/samples/a-share/000001-annual.pdf) |
| 美的集团 2024 | [原 PDF](../../backend/var/samples/a-share/000333-annual.pdf) |

缓存属于本地已有数据，不新增报告下载。源 URL/字节摘要来自已批准的
[P2 v5 manifest](../reviews/p2-core-labels-v5/manifest.json)，旧数值审批不冒充此次新题目或指南审批。
Dev 留待冻结后的验证；本次未改变既有家族切分和引用规范。

[复核请求](../evaluation/p3/guideline-pilot-50-draft-v1/review-request.json)绑定包摘要：
`08e7b62b0925fa8b25da2f8cd06513c1f7d049183925a405038cab13ea9f0f25`。
负责人应逐题确认问法、期间/口径/单位、必需证据及定位完整性；发现问题以 gold_id 记录并修订成新版本，
未实际复核不得声明 reviewed。项目 [GuidelineReceipt](../../scripts/p3_seal_holdout.py)要求
`status=reviewed`、至少 50 条 Train/Dev 题以及 `independently_reviewed_artifact_sha256`。
此次全部字段完整（acceptance_ready）与 reviewed 分别记录，仍是 unbound。

## 证据与复跑

[来源核验结果](./2026-10-09-p3-guideline-pilot-50-evidence/verified/source-audit.json)、
[质量门结果](./2026-10-09-p3-guideline-pilot-50-evidence/verified/quality.json)、
[单元测试 XML](./2026-10-09-p3-guideline-pilot-50-evidence/verified/unit.xml)、
[重建及原页核对](./2026-10-09-p3-guideline-pilot-50-evidence/replay.json)独立归档。
冻结历史文件与用户原有改动通过
[1379 项基线](./2026-10-09-p3-guideline-pilot-50-evidence/protected-baseline.json)及
[审计脚本](./2026-10-09-p3-guideline-pilot-50-evidence/audit.py)检查，源码摘要另绑最终质量门。

在项目根目录执行，输出目录/文件必须不存在：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_build_guideline_pilot.py --output-dir backend/var/guideline-new-replay
backend/.venv/Scripts/python.exe scripts/p3_validate_guideline_pilot.py --packet-dir docs/evaluation/p3/guideline-pilot-50-draft-v1 --output backend/var/guideline-new-audit.json
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-guideline-pilot-50-evidence/verify.py backend/var/guideline-new-quality
```

生成器先验证冻结 P2/审批摘要与预登记 Train 已见资格，再独立回读原始数值、标签和期间；不覆盖已交付包。
回归测试验证真实全部 65 组、缺少 PDF 期间拒绝、等义题不增加分母、摘要漂移、旧真值拒绝、覆盖拒绝及未复核收据拒绝。

下一步由负责人独立复核并冻结指南，随后准备 200 条正式题集、负例及 0/6 未见资格。
保留用户要求的 root SSH；工程管理员隔离与宿主机隔离仍未成立。
`independent_review_complete=false`、`corpus_binding_verified=false`、`formal_acceptance=false`、
`task4_formal_ready=false`。本次不消费正式 Holdout，不推进依赖这些门槛的正式 Task 5/6/7 验收。
