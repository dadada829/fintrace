# P3 冻结评测库启动检查单（2026-10-06，审查修订）

- **状态**：D2/D3 补充方案已采纳；独立空库 G1 已执行，Train/Dev 角色与 Task 1 工具已交付；正式 roster/数据与 Task 0 protocol/gates 未冻结，尚未启动候选验收。
- **依据**：[ADR-0031 D1～D6](../adr/0031-p3-eval-corpus-and-freeze-strategy.md)、[词法 A/B 计划](./2026-10-05-p3-lexical-ab-plan.md)、[P3 baseline](./2026-10-04-p3-retrieval-plan.md)。
- **审查记录**：[2026-10-06 冻结策略审查](../review/2026-10-06-p3-freeze-strategy-review.md)。
- **后续进展**：[D2/D3 拍板清单](./2026-10-06-p3-d2-d3-decision-checklist.md)、[G1 历史执行与后续校正](./2026-10-06-p3-eval-instance-bootstrap.md)、[Task 0 草案 v0.3](./2026-10-06-p3-task0-protocol-gates-draft.md)、[新文档审查](../review/2026-10-06-p3-new-docs-review.md)。
- **当前实施**：用户已授权按顺序实现；[Task 0/1 交付记录](./2026-10-06-p3-task01-bootstrap.md)包含协议提议、Gold 工具、来源候选、Train/Dev 角色和公开 pilot。历史审查/G1 原证据不改；未完成步骤仍是计划。

## 一、启动条件与修订结论

1. **评测库用独立新实例**，按 registry_digest 使用同一锁定镜像，显式绑定目标再迁移。
2. **20 份 P2 + 10 份新报告是 30 份规模目标**，不是已冻结 roster。v5 20/810 的
   权威参考是归档 manifest + approval 的内容 hash，本地 var 副本仅作经核验的副本。
3. **四份 v5 保留报告已经消费**，只能算已见回归。原“旧四份 + 新两份＝6/30”
   不能作未见验收；若新两份确未暴露，未见比例仍最多 2/30＝6.67%。
4. ADR-0031 已采纳补充方案：30 份时从新报告中预留至少 6 份合格未见文档；扩容
   后按 `ceil(0.20 × 去重 roster 总文档数)` 重算，并补齐
   Holdout Structured/Calc 的独立源真值与生产事实。名单/协议/每类覆盖未就绪前，不能
   标为正式验收方案已就绪；只抽 chunks 的新报告不足以承担该类验收。

P2 已正式退出，本轮不改其 810 条、approval/audit、消费记录或首次正式验收成绩。
P3 工程回归与未见业务验收分别记录，不能混合统计。

## 二、先做目标预检，再建 schema

```text
登记 eval 部署 profile / 宿主资源 / 容器端口卷 / DB 角色
       ↓
显式 migration + runtime 连接配置 → 只读核对目标身份，拒绝开发库
       ↓
registry_digest 镜像 + 独立空卷 init → 登记的明确 Alembic revision
       ↓
G1 schema 就绪（空库不检查模型数据覆盖）
       ↓
按已分文档的 Train/Dev roster 摄入 → G3 数据/来源/模型覆盖
```

使用 [versions.env](../../infra/postgres/versions.env) 的 `registry_digest`；当前
登记镜像与 [compose](../../infra/docker-compose.yml) 一致。本地 `final_digest` 不作为
远程 pull 的 manifest digest。新部署不得沿用开发容器名、端口冲突或数据卷。

`alembic` 默认通过 [migrations/env.py](../../backend/migrations/env.py) 的
`EnvSettings` 读取 `backend/.env`。执行 profile 必须显式提供
`FINTRACE_MIGRATION_DATABASE_URL` 和 `FINTRACE_DATABASE_URL`，核对两者 host/port/
database 与目标身份一致、符合 allowlist；缺值或命中开发目标即停止，DSN 凭证不写日志。

当前代码单 head 为 `20261005_1200_p3_blocks_anchor`、17 个 revision；这是本次目录
核验结果，不是未来恒定值。未来迁移先记录 commit/dirty patch 与明确 revision，
再执行该 revision，不能在漂移代码上以 `upgrade head` 自动追新版本。
init 只在空卷首启运行，恢复已有卷时依赖实际迁移/对象核验。

**G1 schema 就绪**：PG/扩展/词典指纹、Alembic 实际 revision、generated `content_tsv`、
GIN、FTS 函数、source_anchor 列、vector(1024)/HNSW 与 ORM 一致；缺能力显式阻断，
遵守 ADR-0030，禁止同 revision 条件降级。该门不意味着已有有效引用或模型数据。

## 三、Phase A Task 0～7 的真实状态

2026-10-06 已核验仓库目录、17 版迁移、P2 内容/approval 绑定与消费记录。
用户告知连接恢复后，复跑的共享开发库事务 READ ONLY：revision 为
`20260930_1600_p1_ingest_events`，文档 6、Facts 0，缺 content_tsv/source_anchor。
首次连接超时记录单独保留。当前共享库尚不能跑正式 ceiling；这些数据不改变 P2
历史正式退出。随后独立空库 G1 已执行；本次只读复核见新文档审查，不混用共享库和
评测库状态。本轮 Train/Dev 已建立非超级用户 ingest/readonly 角色并验证拒写；评测主库仍为 0 文档/0 Facts。
独立公开 pilot 为 1 文档/88 Facts/664 chunks/664 vectors，未混入正式主库。
Holdout 由项目负责人在自己的 VM 负责，启动包已准备未部署，消费入口未实现。

| Task | 现状 | 后续 DoD 与依赖 |
|---|---|---|
| 0 工作依据/协议/gates/预检 | D2/D3 已采纳；v0.3 草案已补齐 19 个策略提议，待采纳；G1 schema 已通过；**未闭合** | 当前 protocol/gates 版本化，所有预算/分母/切片/错误上限/独立 Holdout 判定及校准/统计/兼容政策冻结，角色/候选输入预检通过；旧 v1.1 正文免补不免这些项 |
| 1 Gold schema/validator | schema/validator、5 条真实 HTML 公开样例、PDF 三输入 ROA 契约与 38 项回归已交付；200 条/生产绑定未完成 | retrieval_ready/acceptance_ready、完整金融 identity/Calc inputs、负例控制、适用指标与 split 校验 |
| 2 Evidence match | 正式契约与 evaluator/golden 未建 | Narrative 子引文覆盖、Table cell+上下文、Fact/Calc 来源、重复出处消歧/迁移与固定分母规则 |
| 3 Quote contract | normalize_quote/quote-norm-v1 已实现；评测契约未建 | 引用真实实现/hash/golden；不加 NFC，不把可复用代码算作契约已冻结 |
| 4 Split/seal | 工具/正式 split 未建 | 先审计来源/暴露与家族，再分文档；所有类型/市场语言覆盖、独立访问/消费流程可执行 |
| 5 Corpus manifest | schema/builder 未建 | 逐条 source/chunk/text/tsvector/locator/facts/model 绑定，canonical hash 不含时间戳；区分参考与封存语料 |
| 6 Shared guard | 正式工具未建 | 强制 validated context 核验实际只读 snapshot，内容改变但数量不变时也拒绝；不能只读 manifest |
| 7 Candidate ceiling | 正式 evaluator 未建 | 复用 scope/space/tsquery、无 rank LIMIT、合法来源覆盖 EXISTS、有效 binding；Train/Dev Gold 与冻结库就绪 |

本轮已新增 Task 1 契约与 CLI 等 9 个 p3 脚本；原目录核验的 12 个环境/复审探针属于历史库存。
不能按旧 basename 是否存在判定功能完成，也不能把当前 Gold 校验工具算作 Task 2～7。
`p1_freeze_core.py/p1_freeze_holdout.py` 可参考下载封存方式，但其路径/访问纪律不能
直接证明 P3 家族 split、typed Gold、pipeline Facts、fingerprint guard 或未见资格。

## 四、分组、标注、摄入、冻结的执行顺序

```text
G0 补充方案/执行 profile/当前 protocol-gates 准备
 │
 ▼
候选 roster：来源/许可/hash/市场语言/暴露/文档家族（工程侧不读 Holdout 正文）
 │
 ▼
G2 先分文档、权限隔离 → Train/Dev 指南试点 → 指南冻结 → 独立 Gold 标注
 │                                   └→ 独立准备 Holdout Gold/source/私有 corpus 并封存
 ▼
Train/Dev ingest + anchors/chunks/FTS/embeddings + 独立系统 Facts
 │
 ▼
G3 来源/binding/模型覆盖与逐条对账；失败保留分母，系统输出不反馈为真值
 │
 ▼
G4 Gold + split + corpus + 统计参考 + baseline 快照冻结 → backup/restore 核验
 │
 ▼
Train/Dev ceiling → Train 参数拟合 → Dev 配对 → 冻结 winner/calibration/候选矩阵
 │
 ▼
G5/G6 不含正文的元数据/冻结处理程序预检 → 持久化消费 → 隔离候选执行 → 封存输出 → 评分/一次揭榜
```

这个顺序禁止工程方先 ingest 全 30 份、检查其错误后再划 Holdout。
Holdout 的生产准备可以由独立入口按冻结的输入/处理程序执行并保存私有 manifest，
不能把正文、producer 输出或误差回传工程调参。准备性下载/独立标注的访问与正式
候选消费分别记录；消费口径在 Task 0 明确，不能用“只是预摄入”绕过未见纪律。

20 份 P2 的原 810 真值只供独立标注/对账角色，生产抽取读取 source 与配置。
按 ADR-0031 D4 清点合格流水线备份，否则重跑实际候选；旧 P2 候选指纹与新构建
指纹分别记录，新输出须有来源/identity/value 与 parser/anchor 兼容证据。
已有 dump 若缺 source tables/raw HTML/PDF/版本绑定，不能直接认定可供 P3 使用。

**G3 数据就绪**：实际 HTML 锚点非空、可重放/唯一；PDF locator 有效；chunk/FTS
覆盖一致；binding 指向正确源；BGE-M3 在所用空间/文档有同模型 1024 维数据；Facts
及 Calc 全输入来自生产产物，并与独立真值对账。不能以列存在、总数一致或旧 810/810
替代上述检查。无事实/失败/身份错分别归因，保留题集分母，不按成功项重新选题。

**G4 冻结**：200 条类型完整、各 split/关键切片分母明确，100/60/40 经家族可行性
核验后登记。数据冻结前的公开试点只用于工具/指南准备，不能替代正式候选选择。
Train/Dev corpus 与 Holdout 封存输入/私有 corpus 分别绑定；reference N/df/avgdl
只读 Train/Dev，不从 Holdout 正文计算统计或向量候选缓存。

## 五、冻结后的写入与恢复纪律

源/语料/Facts/embedding/绑定与所用配置不能在版本内改变；运行日志、BM25 stats、
calibration 与候选缓存属于单独的版本化 derived artifact，由分离角色生成。
guard 校验实际 snapshot；derivative 变更不得修改冻结 source，也不得绕过 fingerprint。
实例可以维持运转，但“独立实例”本身不能保证只读、无漂移或无 Holdout 泄漏。

备份须包含 DB schema/data/FTS/Facts/embedding、外部原始 source、词典与配置、版本
manifest 和必要缓存。恢复到独立验证实例，重算 canonical corpus fingerprint、
source hash、locator/binding 与模型覆盖一致后才算恢复核验完成；“dump 已落盘”不等于
能够恢复。工程 smoke 的 seed 只留在可丢弃实例，不进入正式 DB/缓存/manifest。

来源受阻时可以做纯 20 份 P2 已见回归，不能重新声称四份 v5 是未见 Holdout。
新增/替换 roster 升版本并保留旧分组；消费后不恢复资格，不改 P2 历史记录。

## 六、后续工作与阻塞项

可用公开 Train/Dev 推进 schema、validator、覆盖 golden、quote 契约、manifest/guard
设计；用户本轮授权的 Task 0/1 与准备工作见交付记录，其余正式工具未完成。

正式执行至少还需：

- 已采纳 D2/D3 的 roster/角色落实及 Task 0 当前 protocol/gates：含题型/切片分配、预算、错误上限与
  独立 Holdout 判定；免旧 v1.1 归档不免这些字段。
- 新报告来源/许可/家族/暴露审计；20 已见 +10 候选、9 元数据已核实，合格未见当前 0；负责人承担私有标注/环境，仍须实际资格证明。
- 独立空库及 Train/Dev 运行角色已落实；Holdout 私有包待 VM 执行/权限核验，访问日志与持久化消费入口未落实。
- 实际 producer/模型/配置/合法缓存及原始 source，P2 旧产物恢复或重跑兼容方案。
- 正式 Phase A 工具、200 条标注、backup/restore 验证与只读 guard。

任一门未就绪均按实际缺项记录，不写“唯一阻塞只剩名单与宿主”或提前闭合 Task 0。
本轮 Task 0/1 与准备工作已实际执行；没有正式 Calibration、BM25 晋升或开封 Holdout。
