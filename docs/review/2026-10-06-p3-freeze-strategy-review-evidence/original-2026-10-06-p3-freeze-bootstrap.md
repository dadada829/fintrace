# P3 冻结评测库启动检查单（2026-10-06）

- **状态**：计划（方案已定，执行未授权）
- **依据**：[ADR-0031](../adr/0031-p3-eval-corpus-and-freeze-strategy.md)（三条拍板）；[P3 词法 A/B 评测计划](./2026-10-05-p3-lexical-ab-plan.md) §六 Phase A、§七 Phase B；2026-10-05/06 只读盘点事实
- **授权边界**：本文只定顺序与检查项。不建库、不 ingest、不跑 LLM 抽取、不建 p3_* 工具——每一步执行另行授权。

## 一、三条拍板（详见 ADR-0031）

1. **评测库 = 独立新实例**：同一 digest 镜像 + init SQL + `alembic upgrade head`；不共用开发库实例/schema。
2. **语料 = 20 份 P2 + 10 份新年报（30）**：Structured 60 题只落 P2 20 份（gold 810 唯一钥匙源）；新年报只进 chunks/embeddings/FTS，承担 140 题检索证据。
3. **holdout = 6/30**：intc-2024 / adbe-2024 / 600660-2024 / 600585-2024（v5 保留报告，未参与调参）+ 2 份新年报（家族隔离抽定，seed 记录）。

## 二、环境就绪路径

```text
[新实例]──同 digest 镜像（infra/postgres/versions.env）──► [init: 00-extensions.sql]
   │
   ▼
[alembic upgrade head]  当前 head：20261005_1200_p3_blocks_anchor（共 17 版）
   │
   ▼
[只读探针验环境 DoD]  content_tsv(generated+GIN) / FTS 函数与词典 / source_anchor
                     / migration head / 模型覆盖（BGE-M3 dim 1024 契约）
   │
   缺任一项 = 显式阻断；禁止 revision 内条件分叉降级
```

## 三、Phase A Task 0～7 现状（2026-10-06 只读实测）

| Task | 产出 | 现状 | 卡点 |
|---|---|---|---|
| 0 协议归档/预检 | 修订协议与 gate 配置 | 按 2026-10-05 用户拍板以仓库计划修订稿为工作依据，v1.1 正文不归档、不覆写历史 | 已闭合；预算/分母/判定预检执行时核 |
| 1 Gold schema | gold-v1.schema.json、p3_validate_gold.py | 未建 | 无（计划指定入口，最先开工） |
| 2 Evidence match | evidence-match-v1.md + 覆盖 golden | 未建 | 无（§2.3 覆盖函数已定义详尽） |
| 3 Quote contract | quote-normalization-v1.md | 未建 | 无（复用真实 `hydration.normalize_quote`，版本/hash 写实） |
| 4 Split/seal | p3_split_gold.py、split-v1.json | 未建 | holdout 中的 2 份新年报需语料名单 |
| 5 Corpus manifest | schema、p3_build_corpus_manifest.py | 未建 | schema/工具不卡；清单内容待语料名单 |
| 6 Shared guard | p3_corpus_guard.py | 未建 | 等 Task 5 schema 定稿 |
| 7 Candidate ceiling | p3_filter_ceiling.py | 未建 | 需 gold 样本 + 冻结库 |

scripts/ 现有全部为 p1_/p2_ 前缀；Phase A 工具从零建，范本参考 `p1_freeze_core.py` / `p1_freeze_holdout.py` 的 manifest+hash+holdout 打法。

## 四、语料摄入与冻结流程

```text
[roster-30] 20 P2 + 10 新年报：逐条 sha256 / 来源 / 许可 / 市场语言 / 暴露历史
   │
   ▼
[ingest 20 P2] chunks + embeddings ──► facts 重跑（五条前置，见 ADR-0031 D4）
   │                                   └─► dump 落盘 ──► 覆盖对账 vs 810
   │  （只加不删：先抽 20 份，新文档后进，不白抽）
   ▼
[ingest 10 新] chunks + embeddings + FTS（无 facts）
   │
   ▼
[Task 5] p3_build_corpus_manifest.py ──► manifest.json（canonical hash 不含时间戳）
   ▼
[Task 4] p3_split_gold.py ──► split-v1.json（文档/query family 隔离 + seed + 稳定映射）
   ▼
[Task 6] p3_corpus_guard.py（单入口指纹 guard + 负向探针）
   ▼
[B1/B5 冻结] 参考统计语料 / 向量缓存 / 线上 baseline 配置快照 ──► 闸门：正式调参前不得变更
```

## 五、可立即开工（不依赖拍板、不碰 Holdout；Phase A 明文：只建契约与工具）

- Task 1：gold-v1.schema + validator。structured 子集钥匙映射是已知工作量：P2 gold 的表单元格坐标（table_ordinal/row/col）→ 计划 §2.3 的 Fact 完整 identity / Calc 全输入覆盖登记。
- Task 2：evidence-match-v1.md + 覆盖函数 golden。
- Task 3：quote-normalization-v1.md（复用真实 quote-norm-v1，不新增 NFC）。
- Task 5 的 manifest schema 与 builder（字段已由 ADR-0031 D2 定死）。
- Task 6 guard 骨架（待 Task 5 schema）。

调试只用公开 Train/Dev；Holdout 的题目、标签、正文全程隔离。

## 六、当前唯一阻塞输入

1. **10 份新年报的名单/来源**——框架已定（2022/2023 年份 + P2 未覆盖行业 + SEC/A股混合 + 表格密度优先），具体公司待定；按 P2 抓取模式（`scripts/p2_fetch_holdout.py` 一类）办理，许可与暴露记录随 roster 登记。
2. **评测库实例的宿主与资源**（运维决策；镜像已钉死，技术无阻点）。

## 七、明确的"不做"

- 不建库、不 ingest、不跑 LLM 抽取、不建 p3_* 工具、不改开发库——每步执行另行授权。
- 不把 gold 灌 facts 表充当系统状态；唯一例外是留痕即焚的工程 smoke（ADR-0031 D4）。
- 不用测试 fixture 里的旧金钥（781 条旧快照）当 P3 钥匙源；唯一权威是 `core-labels-v5-final/manifest.json`（810 条）。
