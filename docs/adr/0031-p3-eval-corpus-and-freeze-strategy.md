# ADR-0031：P3 评测语料选型与冻结策略（审查修订）

- **状态**：原策略已采纳（原稿记录 2026-10-06 用户授权代拍板）；本轮发现 Holdout 资格与类型覆盖冲突，D2/D3 补充方案经[拍板清单](../implementation/2026-10-06-p3-d2-d3-decision-checklist.md)于 **2026-10-06 用户拍板全部采纳**（8 条均按建议选项）；Task 0 protocol/gates 冻结仍未完成，未采纳的门不运行正式验收。
- **日期**：2026-10-06。
- **关联阶段**：P3 业务验收 Phase A～B；P2 已正式退出，不重置其验收和消费历史。
- **依据**：[词法 A/B 计划](../implementation/2026-10-05-p3-lexical-ab-plan.md)、[P3 baseline](../implementation/2026-10-04-p3-retrieval-plan.md)、[ADR-0030](0030-p3-fts-environment-and-persistence.md)、[ADR-0027](0027-stage-acceptance-evidence-contract.md)、[v5 正式验收](../reviews/2026-10-04-p2-core-v5-first-run.md)。
- **执行入口**：[冻结评测库启动检查单](../implementation/2026-10-06-p3-freeze-bootstrap.md)；[本轮审查及证据](../review/2026-10-06-p3-freeze-strategy-review.md)。
- **当前进展（2026-10-06）**：用户已授权按顺序实施；[Task 0/1 交付](../implementation/2026-10-06-p3-task01-bootstrap.md)完成协议提议、Gold 校验工具、来源元数据、Train/Dev 非超级用户角色与公开生产 pilot。负责人使用自己的 VM 负责 Holdout，私有启动包已准备未部署；正式 split/manifest/guard/消费与协议采纳未完成。历史 [G1](../implementation/2026-10-06-p3-eval-instance-bootstrap.md)与[审查](../review/2026-10-06-p3-new-docs-review.md)原记录保留。

## 背景与核验事实

P3 使用 200 条 Gold：Structured 60、Table Single-hop 50、Narrative Single-hop 50、
Diagnostic 40；各类及主要市场/语言须在 Dev 和 Holdout 有预登记覆盖。Holdout 不仅
需要文档比例 ≥20%，还需要未消费资格、文档家族隔离和独立封存。

1. **P2 Gold 可复用为旧文档参考真值**。入库归档
   [manifest](../reviews/p2-core-labels-v5/manifest.json) 与本地
   `backend/var/p2-data/core-labels-v5-final/manifest.json` 本次逐字节一致：
   20 份文档、810 条事实，SHA256
   `a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7`。
   权威身份是冻结内容及 [approval](../reviews/p2-core-labels-v5/approval.json) 绑定，
   不是某个本地目录；本地副本须验证同 hash，不能取代可随 checkout 复现的归档。
   781 条旧 fixture 保留作历史回归，不能混入本轮 v5 真值。
2. **四份 v5 保留报告已消费**。intc-2024、adbe-2024、ashare-600660-2024、
   ashare-600585-2024 在 2026-10-04 正式验收事件
   `d2f4823827fa4778bd902f41f7a905f5` 中消费，记录在
   [消费历史](../evaluation/p2-consumption-v1.json)。没有参与调参不等于仍未消费。
   原提案的“四份旧报告 + 两份新报告”最多只有 2/30＝6.67% 未见文档，不能声称
   满足 20% 未见 Holdout；此次审查不影响 P2 已通过的首次验收。
3. **Structured 真值不必只来自旧 810 条**。新报告可以经独立人工源格标注产生
   P3 Gold。必须把独立真值与系统抽取输出分开；新真值不改写 P2 的 810 条分母。
   若所有 Structured 题只在旧报告上，则真正未见 Holdout 无该类型，不能完成 P3 验收。
4. **工程库与正式快照分开**。2026-10-06 连接恢复后只读核验：共享库 revision 为
   `20260930_1600_p1_ingest_events`，6 份文档、0 条 Facts，仍缺 content_tsv 与
   source_anchor，不能直接跑正式 ceiling。首次超时记录另存，未用历史数量代替复跑。
   这些结果不撤销 P2 正式退出。原稿称旧 P2 库已清、dump 丢失；备份是否可恢复
   须清点，不能仅凭共享库现状断言。

   > **2026-10-11 更新（必须先读）**：上述"revision 为
   > `20260930_1600_p1_ingest_events`、仍缺 content_tsv 与 source_anchor"**已不
   > 成立**。代码审查期间在未先取得授权的情况下对共享库执行了
   > `alembic upgrade head`，应用了 `20261004_1500_p3_chunk_fts` 与
   > `20261005_1200_p3_blocks_anchor` 两个既有迁移，随后又新增
   > `20261011_0200_p3_drop_dup_idx`（删除与唯一索引键集相同的冗余索引）。
   > 当前共享库 revision 为 `20261011_0200_p3_drop_dup_idx`。
   >
   > **这一条违背了本 ADR 与 TODO 中"禁止擅自迁移共享库"的纪律**，过程记录见
   > [2026-10-10 代码审查缺陷修复](../implementation/2026-10-10-code-review-defect-fixes.md)。
   > 保留现状（不回滚）是用户在同日明确选择的方案 B；回滚路径存在
   > （`alembic downgrade 20260930_1600_p1_ingest_events`），但未被采用。
   >
   > 数据侧未变，复核口径仍可用：6 文档、11,723 blocks、930 tables、
   > 165,108 table_cells、11,586 chunks、11,522 chunk_embeddings、0 Facts、
   > 0 fact_gaps、0 entities；`content_tsv` 已回填（0 条 NULL），
   > `source_anchor` 全 NULL（迁移设计即不回填存量 HTML 块）。
   > `alembic check` 零漂移。**但**：任何以"共享库旧 schema"为前提的冻结指纹、
   > 固定分母或 ceiling 结论都需重新核验才能引用——schema 变了，指纹不会自动跟上。

## 决策与修正方案

### D1：独立评测实例，连接目标与版本先核验

保留独立新实例策略，使用同一交付镜像：
[versions.env](../../infra/postgres/versions.env) 中的 **registry_digest** 与
[compose](../../infra/docker-compose.yml) 一致；`final_digest` 是本地 image ID，
不能当仓库拉取的 manifest digest。使用专用部署 profile、容器名/端口/卷与角色，
不直接复用开发 compose 的 `fintrace-postgres` 或 `postgres_data`。

迁移前必须显式绑定评测实例。`migrations/env.py` 默认通过 `EnvSettings` 读取
`backend/.env`，故不能在默认环境直接执行 `alembic upgrade head`。预检应核对：

- migration DSN 的 `FINTRACE_MIGRATION_DATABASE_URL` 与运行时
  `FINTRACE_DATABASE_URL` 解析到同一已登记评测实例/库；禁止缺省回落开发库。
- 只读确认实例部署身份、database/user 与目标 allowlist，拒绝开发目标；日志不含凭证。
- 冻结代码 commit/dirty patch、配置及明确 revision。当前仓库单 head 是
  `20261005_1200_p3_blocks_anchor`（17 版），后续执行须再次核对，使用登记的明确
  revision，不把随代码移动的 `head` 当永久冻结目标。

init SQL 只在空数据卷首启运行，不能代替迁移和对象探针。分两道门：空库先核验
schema/FTS 扩展/词典/generated column/GIN/source_anchor/vector(1024) 与索引；
摄入后再核验实际 HTML 锚点、来源定位、BGE-M3 数据覆盖和 embedding 模型/维度。
只有“列存在”不能证明存量 HTML 有锚点，模型数据覆盖也不能在空库被判定通过。

### D2：保留 20 份 P2 + 10 份新报告的规模目标，补足独立 Structured 真值

**30 是规模目标，最终 roster 须先完成资格和家族盘点。** 20 份 P2 文档只能承担
Train/Dev 与已见回归；Gold 810 是这些文档的参考来源，不是整个 P3 的唯一真值集合。
新报告优先补年份/行业/市场/语言及表格形态，但“2022/2023、新行业”不能替代暴露审计。

本轮修正方案（2026-10-06 已拍板采纳）：10 份新报告中预留至少 6 份合格且可隔离的报告给 Holdout，其余供
Train/Dev 补覆盖；若家族联动使 6/30 不可行，补语料并重新算比例，不能拆家族凑数。
实际下限为 `ceil(0.20 × 去重 source roster 总文档数)`，分母包含已见 P2；扩容至
31 份时至少 7 份，不能继续以“已有六份”为达标依据。
新 Holdout 必须包含 Structured/Calc 的独立真值和系统事实产物，因此不能继续规定
“10 份新报告全部不做 facts”。是否给其余新文档抽 facts 由预登记需求确定。

60 条 Structured 题总量不变：旧文档部分从 v5 稳定 identity/源格映射；新文档部分
独立标注 value/unit/scale/currency/scope/period/authority/source 与 Calc 全输入。
标注者依据源文档，不拿待测抽取结果作真值，也不据抽取成功与否挑题。实际题量按
文档家族和每类/市场/语言覆盖冻结，不在此臆定新文档必须提供多少条事实。

### D3：区分未见验收与已见复验，先 split 再正文摄入/出题

原“v5 四份 + 两份新报告”的 6/30 组合不再作为未见验收依据。补充方案（2026-10-06 已拍板采纳）有两种模式：

| 模式 | 文档资格与用途 | 验收结论 |
|---|---|---|
| 未见正式验收（策略已采纳，roster/protocol 待冻结） | 20 份 P2 不占未见名额；按 D2 从新报告中选满足实际比例下限的文档，未暴露且独立隔离 | 类型、比例、来源/范围、绝对业务门及一次批次全部通过后才可 P3 Acceptance |
| 已见工程复验 | 可以重用四份 v5 报告验证 P3 新功能，明确历史消费与已见身份 | 可支持调试/回归，不能用该批替代未见验收 |

先用公开的 source metadata/由独立入口提供的 sha256/家族/许可/暴露记录形成候选 roster，登记访问边界，
按文档家族先分 Train/Dev/Holdout，再制作题与摄入正文。工程方只处理 Train/Dev；
Holdout 下载、解析、embedding、facts 抽取及标注由隔离入口处理，中间正文、标签、
候选与错误不流回调参者。元数据预检不消费；进入隔离候选执行/正式数据访问前按冻结
政策记录消费，开始后即使失败也不能恢复未见资格。
独立准备、候选执行、隔离评分的访问分账；准备角色不运行待选 ranker，候选 runner
首次读取前持久化消费，输出封存后评分器再读取 Gold。工程方不为取得 hash 下载
拟保留正文；具体规则仍须按 [Task 0 草案 §9](../implementation/2026-10-06-p3-task0-protocol-gates-draft.md#9-消费口径与隔离d3-3-落地)冻结，单一超级用户不证明隔离。

`split-v1.json` 的 100/60/40 是可行性目标；先记录实际文档/家族数及题型矩阵。
文档比例按同一 source roster 计数，另报家族比例与交集；重复格式/镜像不虚增分母。
跨文档题所需整组同 split，近重复 query family 不跨 split，空类型或关键切片不通过。

### D4：Facts 来自独立系统生产，Gold 保持评判角色

保留“facts 表只收流水线产物”。Gold seed 不能证明真实系统抽取、来源或缺席/冲突
行为；这并不表示注入 Gold 后所有路由和计算自动恒真，问题是验收绕过了真实生产。
工程 smoke 若确有需要，只在可丢弃的独立实例做，任何 DB、缓存或 derived artifact
不得进入正式集合；重建正式实例，不依靠只清 facts 表来证明污染已消除。

旧 P2 文档的生产事实准备可择其一：

- 恢复可核验的**真实流水线** dump：须有 producer/配置/源 hash/结果与版本记录，
  并验证 source tables、locator 与当前 P3 schema/HTML anchor 兼容；不是从 Gold 或
  对照答案 CSV 反造系统事实。没有合格备份再采用重跑。
- 重跑冻结的生产流水线：登记实际 extractor/model/prompt/config/响应或缓存及代码
  fingerprint。P2 参考候选与 P3 构建候选分别绑定；若当前摄入/源锚点变更使指纹
  不同，就报告兼容迁移/已见回归证据，不能把旧 810/810 成绩直接赋给新输出。

独立选择并冻结题/Gold，再对账输出。新抽取的来源/身份/值严重错误为零容忍；
缺事实、抽取失败和 Gold binding 问题分别归因，不能一律改成 `unscored` 或负例。
所有失败保留固定题集分母，不能删题、按成功结果换题或修 Gold 迎合系统。
原稿的“差异 >2%”未被采纳为门槛；差异应逐类报告，正式容许范围在 Task 0 冻结，
统计容差不能豁免严重错误。P2 正式退出保持不变，本轮只是 P3 数据准备和回归。

### D5：工作依据、数据冻结与实例生命周期分别管理

沿用原稿记录的“仓库计划修订稿为工作依据、不补旧 v1.1 对话正文”决定；这只免去
旧协议归档工作，**不代表 Task 0 已完成**。正式运行仍须版本化当前 protocol/gates，
将指标、切片分母、预算、错误上限、Holdout 独立通过线、统计表示和参考范围写齐。
没有机器可读 gate 或未采纳的门，不运行正式晋升/验收。

分开冻结：候选 roster/家族 split → 独立 Gold/题集 → 系统语料与来源/模型快照 →
baseline/统计参考/候选矩阵 → calibration → 一次 sealed 批次。候选选择前完成上游
要求的 200 条正式 Gold；摄入不能绕过先分文档与隔离规则。

冻结的是版本化源、chunks/content_tsv、Facts/bindings、embedding 和所用配置，
不是让整台实例停止所有后续写入。BM25 stats、运行日志、calibration 等 derived
artifact 可以在登记的版本/角色下生成，必须绑定冻结 reference/corpus fingerprint；
evaluator 使用只读 snapshot，核验实际内容，不能只检查 manifest 文件。
参考 N/df/avgdl 仅取 Train/Dev，禁止通过 stats builder、ANN/向量候选缓存或全库错误
报告泄露 Holdout；封存候选缓存与新文档局部表示只由隔离 runner 管理。

### D6：备份必须能恢复同一语料，降级不重置资格

备份包含 DB schema/data/FTS/Facts/embeddings，以及 DB 外原始 HTML/PDF、字典、
来源/配置/版本 manifest 和必要缓存；“只备 facts”不足以恢复检索与来源证明。
在独立恢复实例核验同一 canonical corpus fingerprint、源字节 hash、binding 和
模型覆盖后才标备份可用。`generated_at` 不进 canonical hash。

新来源受阻时，纯 20 份 P2 可继续做已见工程回归，但其未见报告数为 0；不能回退为
“四份 v5＝4/20 未见”。未消费前可版本化补 roster/重分家族并保留旧草案；消费后
更换正式候选或复验须新未见集合，禁止删尾/重置消费记录。

## 备选方案与代价

| 方案 | 判断 |
|---|---|
| 原 20 P2 + 10 新，旧四份 + 新两份 Holdout | 旧四份已消费，未见比例不足且缺 Structured 未见覆盖，不能作为正式模式 |
| 30 份目标、新报告满足 ≥20% 未见且含 Structured 标注（已采纳补充方案） | 保留规模和 P2 真值复用优势；新增独立标注、隔离抽取与恢复核验成本 |
| 只复用 20 份 P2 | 可尽快做已见回归；未见验收资格不足 |
| 全新语料 | 未见资格更清晰，但 Structured 真值与生产事实准备成本更高；不是无法标注或无法归因 |
| Gold 灌表或复用开发库默认连接 | 不作为正式验收；分别绕过事实生产、破坏实例/数据隔离 |

独立实例增加资源和备份成本；新 Structured 真值增加人工源格/Calc 输入复核；重跑
是否消耗 LLM token 取决于真实 producer 路径与合法缓存，不能先断言所有成本省不掉。
这些代价在 D2/D3 补充方案采纳与 Task 0 冻结时登记；没有取得未见资格前不发布泛化结论。

## 重新评估条件

来源/许可或未见家族不足、题型/市场语言覆盖缺失、30 份和 100/60/40 无法同时满足、
producer/source binding 不兼容、实际抽取漂移或备份恢复失败时重新评估。
变更升版本并保留旧结果，不能修改 P2 810 条、旧审计或已消费身份来通过。
