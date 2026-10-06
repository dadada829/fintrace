# ADR-0031：P3 评测语料选型与冻结策略

- **状态**：已采纳（2026-10-06 用户授权代拍板）
- **日期**：2026-10-06
- **关联阶段**：P3 业务验收（Phase A～B）
- **依据**：[P3 词法 A/B 评测计划](../implementation/2026-10-05-p3-lexical-ab-plan.md) §二、§六、§七；[v5 首次正式验收](../reviews/2026-10-04-p2-core-v5-first-run.md)（810/810）；P2 gold 权威包 `backend/var/p2-data/core-labels-v5-final/manifest.json`（frozen 2026-10-04T14:15:01Z，facts 810、documents 20、SEC 446 + A股 364）；ROADMAP 统一验收规则（≥20% 文档级 holdout、unscored 计入分母）；[ADR-0030](0030-p3-fts-environment-and-persistence.md)（全项目统一镜像与派生持久化）
- **相关位置**：评测库实例（待建）；[P3 冻结评测库启动检查单](../implementation/2026-10-06-p3-freeze-bootstrap.md)；split-v1.json、corpus manifest（Phase A Task 4/5 产物）
- **授权边界**：本文只定策略与顺序；不表示评测库实例已建、语料已摄入、split/manifest 已冻结、工具已建成或任何评测已执行。

## 背景

P3 业务验收需要 200 条 gold（Structured 60 + Table 单跳 50 + Narrative 单跳 50 + Diagnostic 40）、文档级 holdout ≥20%、每条 gold 的 allowed_doc_ids/路由/证据组标注。ROADMAP 不限定语料身份，语料可自由选，但有四条真实约束把选择压得很死：

1. **Structured 题的钥匙只能来自有背书的 gold。** P2 的 810 条真值（value/unit/scale/locator 齐备）经 v5 正式验收 810/810；新文档没有 gold facts，structured 题一旦落到新文档上，答案真值要从零人工标注，且答错时无法归因（分不清是 P3 检索还是标注本身）。
2. **holdout 只能给未暴露的报告。** 计划 §2.2.2：已用于调参、错误分析或指南试点的报告不能充当未见 Holdout。P2 的 20 份中 16 份开发文档经历五轮回归调参；intc-2024 / adbe-2024 / 600660-2024 / 600585-2024 四份 v5 保留报告未参与调参，唯一暴露是一次性验收抽取。
3. **facts 落库必须是流水线产物。** P2 原落库环境已清、dump 丢失，评测库 facts 表只能重跑抽取；若把 gold 直接灌表充当系统状态，结构化 60 题恒真，sufficient/insufficient/conflicting/ambiguous 标注与负例控制集失效。
4. **开发库不能当正式评测载体。** 计划 2026-10-05 只读检查点名：共享开发库缺 `content_tsv`/`source_anchor`，不能直接跑正式 ceiling；库内还混有 6 份无关 SEC 文档，manifest 不干净、内容随开发漂移。

另有一条绑定事实必须记录：`backend/tests/fixtures/p2/p2-gold-v1-revision-2.json`（781 条，frozen 2026-10-03T09:27:58Z）是被替换文档集（含 pep/pg/600887/601088）的旧快照，部分回归测试仍绑它；**P3 的 gold 钥匙唯一权威源是 `core-labels-v5-final/manifest.json`（810 条，documents 与最终 v5 roster 一致）**，引用金钥必须显式绑定权威包，不得顺手抓 fixture。

## 决策

### 1. 评测库用独立新实例，不共用开发库实例或 schema

新建独立数据库实例：同一 digest 镜像（`infra/postgres/versions.env` 登记的 fintrace-pg16-fts）+ init SQL（`infra/postgres/init/`）+ `alembic upgrade head`（当前 head：`20261005_1200_p3_blocks_anchor`）。到位后用只读探针验证环境 DoD——`content_tsv` generated column + GIN、FTS 函数/词典、HTML source_anchor、对应 migration、模型覆盖；缺任一项显式阻断，不允许 revision 内分叉降级。评测库全程存活，任何正式调参前不得变更。

### 2. 语料 = 20 份 P2（打底）+ 10 份新年报，总数 30

- 20 份 P2 = `core-labels-v5-final` 的 documents 全集（16 份开发文档 + intc/adbe/600660/600585 四份 v5 保留报告）。**Structured Fact/Compute 60 题只落在这 20 份上**：gold 810 条是唯一钥匙源，v5 810/810 背书，答错可干净归因。
- 10 份新年报补泛化轴：报告年份 2022/2023、P2 未覆盖行业（能源/电信/化工等）、SEC 与 A股混合，表格密度优先（词法通道的数字归一化在表格行上吃分）。**只进 chunk/embedding/FTS，不做 facts 抽取**；只承担 Table/Narrative/Diagnostic 共 140 题的证据。
- 名单与来源按 P2 抓取模式办理：来源、许可、市场/语言、P1/P2/工程期暴露历史随 roster 逐条登记（计划 §2.2.1）。

### 3. 文档级 holdout = 6/30

intc-2024、adbe-2024、600660-2024、600585-2024（未参与调参，唯一暴露是一次性验收抽取）+ 2 份新年报（从 10 份新的里按文档家族隔离抽定，seed 记录在案）。合计 6/30 = 20%，满足 ROADMAP 的 ≥20%。其余 24 份进 Train/Dev；题数配额 100/60/40 与实际检索题数 R_dev/R_holdout 按计划 §2.2.3 落入 split-v1.json，文档与 query family 交集为空。

### 4. facts 表只接受流水线产物；gold 只当钥匙

禁止把 810 条 gold 直接灌进评测库 facts 表充当系统状态（恒真、负例状态消失、违反计划 §2.3 "Gold 身份与当前数据库 binding 分离"）。唯一例外：显式留痕的工程 smoke——验证 structured 路径/schema/binding 连通性，产物数字全部作废，wipe 后重灌，记录哪张表被 seed、何时 wipe。

重跑 20 份 facts 的五条前置：v5 候选版本钉死（生产/评测 SHA256 绑定，见 v5 验收文档）；重跑 dump 落盘（P2 丢过一次，本次不得再丢）；覆盖对账（vs gold 810，差值即证据）；语料只加不删（先抽 20 份不浪费）；先冻结后标注 + 60 题钥匙可达性校验，不可达的按 unscored 单列报告（ROADMAP 规则 142：unscored 计入分母，不得悄悄删除）。

### 5. 冻结的顺序定义

ingest 可先行；split 与 corpus manifest 冻结在语料全集到位后、正式调参前落闸。corpus manifest 的 canonical hash 不含时间戳（Task 5）；fingerprint guard 单入口（Task 6）。Task 0 按 2026-10-05 用户拍板：以仓库计划修订稿为工作依据，不要求 v1.1 协议正文归档入库，不覆写历史。

## 备选方案

| 备选方案 | 为什么没选 |
|---|---|
| 纯 20 份 P2 语料 | holdout 只能 4/20（四份 v5 保留报告恰好 20%），无新年份/新行业泛化证据，调参集与泛化集同源 |
| 全新年报、弃用 P2 | Structured 60 题无背书 gold，需从零人工标注真值；等于把 P2 刚关闭的提取核对重做一遍，且归因混杂 |
| 把 gold 810 直接灌 facts 表 | 结构化题恒真；sufficiency 四态与负例控制集失效；违反 §2.3 Gold/binding 分离；只是省钱换一个生产不忠实的评测环境 |
| 共用开发库实例或 schema | 开发库缺 content_tsv/source_anchor（不能跑正式 ceiling）、混有 6 份无关 SEC 文档（manifest 不干净）、内容随开发漂移 |
| holdout 全用新年报 | Train/Dev 侧泛化证据不足且题量配额失衡；2 份新文档已覆盖"真正未见"的最强证据 |

## 代价

- 多一个评测库实例的运维面（备份、资源、监控）；init + upgrade head 的验证成本。
- +10 份的 ingest/embedding 成本与名单抓取工时；Structured 题的泛化面仍限于 P2 20 份（新文档无 gold facts，这是 accepted gap）。
- 重抽 20 份 facts 的 LLM token 成本省不掉；模型漂移风险靠覆盖对账显式暴露而非掩盖。
- 若新文档来源/许可受阻，按重估条件退回 20 份方案，manifest 与 split 重出。

## 触发重新评估的条件

1. 新年报合规来源不可得 → 退回 20 份语料（holdout = 4/20：intc/adbe/600660/600585），manifest 与 split 重出。
2. facts 重跑覆盖对账与 810 差异显著（阈值建议 >2%，Task 0 预检时定稿）→ 先定位模型/流水线漂移，再谈冻结。
3. 文档家族隔离约束（同报告多版本/近重复 query family）使 100/60/40 配额不可行 → 按计划 §2.2.3 补语料或重拟配额。
4. 评测库实例无法满足环境 DoD → 走 ADR-0030 镜像侧修复，禁止在 revision 内写条件分支降级。
