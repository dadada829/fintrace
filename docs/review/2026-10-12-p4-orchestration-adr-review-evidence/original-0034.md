# ADR-0034：P4 编排内核——持久线性内核先行，检索语义透传

- 日期：2026-10-11（2026-10-12 修订：与 P1 既有 `ingest_jobs` / `ingest_events` / SSE 端点、
  `enum_column` 约定、ADR-0004 配置分层逐条对齐；补齐 ADR-0010/0011/0003/0007/0027 关联；
  验证计划数值改引 ROADMAP 单一来源。决策本身未变。同日闭合 OQ2（只记 token 数，`detail` 带
  `model`）与 OQ6（`detail` 用 jsonb）。同日二次修订：`run_steps` 补 `seq` 执行顺序列、
  明确游标由步骤状态推导（不设 `runs.cursor` 独立列，避免双真相）、run 创建与计划物化同事务、
  D4 增四窗口时间线并收紧 W1 断言。同日三次修订：`run_steps.seq` 更名 `step_seq`
  （与 `runs.event_seq` 对仗，消除三个 `seq` 的指代歧义）、补 `uq_run_steps_run_id_step_seq`
  与游标推导专用的部分索引、新增"步骤终态 → run 终态"汇聚规则、时间线补 `reserve` 时点，
  并修掉二次修订引入的"重试是否改序号"自相矛盾。）
- 状态：**提议（待拍板）**——按 ADR 流程，用户拍板后翻"已采纳"，再更新 `docs/adr/README.md` 索引
- 关联阶段：P4（边界关联 P1 摄取编排、P3 检索评测线）
- 关联决策：
  [ADR-0026](./0026-durable-workflow-semantics.md)（已采纳：PostgreSQL 为工作流恢复唯一真相）、
  [ADR-0010](./0010-dynamic-dag-plan-cursor.md)（已采纳：双层 DAG 设计，**其 Redis 双层 checkpoint
  与 `run_id:state_id:step_id:seq` 幂等键被 ADR-0026 与本 ADR 取代，见 D2 注）、
  [ADR-0011](./0011-deterministic-core-llm-shell.md)（已采纳：确定性内核 + LLM 外壳）、
  [ADR-0015](./0015-ingest-job-state-table.md)（已采纳：任务状态独立成表先例）、
  [ADR-0003](./0003-trace-id-via-contextvar.md)（已采纳：trace_id 约定）、
  [ADR-0004](./0004-three-layer-configuration.md)（已采纳：三层配置 + 动态覆盖白名单）、
  [ADR-0007](./0007-degrade-instead-of-fail.md)（已采纳：依赖不可用降级而非失败）、
  [ADR-0027](./0027-stage-acceptance-evidence-contract.md)（已采纳：验收证据契约）、
  [ADR-0029](./0029-p3-evidence-bundle-contract.md)（evidence-bundle-v1 契约）、
  ROADMAP §Phase 4（**P4-A 退出门数值的唯一来源**）
- 相关既有代码：`app/db/models/jobs.py`、`migrations/versions/20260919_2100_p1_ingest_jobs.py`、
  `migrations/versions/20260930_1600_p1_ingest_events.py`、`app/api/routers/documents.py`（SSE 重放）、
  `app/db/base.py::enum_column`

---

## 背景

1. P3 评测验收链（ceiling → A/B → 校准 → 密封揭榜）与 P4 编排工程**无阻塞技术依赖**：
   A/B 结果与校准决定的是运行时**配置**（哪个 ranker、什么阈值），不是 P4 要写的代码。
   P4 消费的下游契约（`POST /retrieve`、`evidence-bundle-v1`、摄取恢复）均已版本化交付。
2. 但 P3 仍在变动检索层语义（v3 重摄入进行中、组合题双需求与充分性校准未定稿），
   P4 若在此时消费检索结果的**语义**（sufficiency、答案槽业务含义），就是在未冻结的地面上盖楼。
3. ROADMAP Phase 4 已给出任务清单与"线性内核先于动态图"的洞察；ADR-0026 已定恢复语义
   （单真相、同事务事件、lease+fencing、动作身份、预算账本）。本 ADR 不重复它们，
   只做三件增量决策：**并行启动的范围切分、表结构与参数的具体化、P3 协作边界**。
4. 现状纪律：主工作树挂着 P3 评测线未提交改动，P4 必须在独立分支/工作树进行。

### 既有先例：P1 已经把这张表的形状写过一遍

这是本次修订最重要的补充——**P4-A 的四张表不是从零设计，P1 已有高度同形的落地**：

| P4-A 提议 | P1 既有对应 | 位置 |
|---|---|---|
| `runs` + `run_steps` + `run_events` + 预算账本 | `ingest_jobs` + `ingest_events` | 迁移 + `app/db/models/jobs.py` |
| 父表事件序号分配器 | `ingest_jobs.event_seq`（Integer） | `20260930_1600_p1_ingest_events.py` |
| `(run_id, event_id)` 联合主键 + `ON DELETE CASCADE` | `ingest_events(job_id, event_id)` 联合主键 + CASCADE | 同上 |
| SSE `Last-Event-ID` 重放 | `GET /ingest-events/{job_id}` 已实现（含游标越界校验、心跳、终止态收敛） | `app/api/routers/documents.py:117-160` |
| 枚举列 | `enum_column()`：VARCHAR(32) + CHECK，`native_enum=False` | `app/db/base.py:35-56` |
| `runs.status` 五态 | `JobStatus`：`pending/running/succeeded/failed/canceled` | `app/db/models/jobs.py` |

**因此 P4-A 的正确姿势是复用而非另起一套**：枚举走 `enum_column()`、SSE 复用
`documents.py` 的重放骨架、约束/索引命名沿用 `fk_<表>_<列>_<父表>` / `ix_` / `uq_` 约定。
自己另写一版的代价是两份会漂移的实现，而 P1 那份已经被真实摄取流量跑过。

---

## 决策

### D1：两段验收，P4-A 未过门不得启用 P4-B

与 ROADMAP 一致，正式化为 ADR 约束：

- **P4-A 持久线性内核**：四张表 + 单 worker lease + 线性 Plan/Cursor 执行器 + SSE 重放
  + 预算账本 + 四窗口 `kill -9` 测试。**不含** LangGraph、不含并行、不含动态重规划。
- **P4-B 动态图能力**：`DueDiligenceState` 双层 DAG、Executor 子图、纯函数路由、
  `AsyncPostgresSaver`（仅作 PG checkpoint 的序列化实现，不是恢复真相）、
  `POST /runs/{id}/resume`、五条路径单测。**P4-A 全门通过后才开始写 P4-B 第一行代码。**

**OQ4 与 SSE 门的依赖（必须一起定）**：ROADMAP 的 P4-A 退出门含"生成 1,000 个事件并在 20 个
断点重连……`event_id > Last-Event-ID` 零丢失"，而该门只能通过 HTTP 端点验证。
所以 OQ4 若判"API 留 P4-B"，则 **SSE 重放门必须同步移到 P4-B**，不能留在 P4-A 当未测项。
建议按 ROADMAP「交付物 = `POST /runs` 起任务 → SSE 可见状态流转」的口径，
**P4-A 含最小 API**（见 OQ4）。

### D2：P4-A 四张表（迁移草案）

**命名与结构纪律（沿用 P1，不是新约定）**：

- 枚举列一律 `enum_column()`（VARCHAR(32) + CHECK，`native_enum=False`）——不用 PG 原生 ENUM，
  理由见 `app/db/base.py` 文档字符串（加成员要 `ALTER TYPE ... ADD VALUE`）。
- 外键命名 `fk_<表>_<列>_<父表>`；索引 `ix_<表>_<列...>`；唯一/部分唯一 `uq_<表>_<语义>`。
- **迁移 `revision` 标识 ≤32 字符**（`alembic_version.version_num` 上限）。注意这条约束的是
  **标识而不是文件名**：既有文件名最长 54 字符（`20260923_2030_a3f1c0de5b27_p2_f03_facts_partial_unique.py`），
  其 `revision` 是短哈希 `a3f1c0de5b27`。**命名超长时用"描述性文件名 + 短哈希 revision"的既有模式**，
  不要为了塞进 32 字符把标识改得不可读。

**`runs`**（对齐 `ingest_jobs` 风格，见 ADR-0015 先例）

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` | uuid PK | `gen_random_uuid()`（同 `ingest_jobs.job_id`） |
| `trace_id` | varchar(128) | 关联观测系统；长度对齐 `ingest_jobs.trace_id` 与 ADR-0003 |
| `kind` | text | `linear_audit`（P4-A 唯一取值；`due_diligence` 留给 P4-B） |
| `status` | enum | `pending` / `running` / `succeeded` / `failed` / `canceled`——与 `JobStatus` 同构，**不含 `unknown`**（`unknown` 只是步骤级状态，见下） |
| `goal` | jsonb NULL | **P4-A 迁移即建此列但恒为 NULL**；`goal_lock` 后写入被 state 层断言拒绝。先建列避免 P4-B 再补一次迁移，P4-A 用 CHECK 或应用层断言保证它为空 |
| `budget_snapshot` | jsonb | **可重建快照**——余额真相在 `budget_ledger`，此字段仅加速读取 |
| `lease_owner` | text | worker 实例标识 |
| `lease_expires_at` | timestamptz | 过期后其他 worker 可 CAS 接管 |
| `fencing_token` | bigint | 单调递增，每次接管 +1；旧 worker 凭旧 token 写入被拒绝 |
| `event_seq` | bigint | 事件序号分配器（同事务递增）；**命名对齐 `ingest_jobs.event_seq`**，不用 `last_event_seq` |
| `created_at` / `updated_at` / `finished_at` | timestamptz | — |

索引：`ix_runs_status_lease_expires_at (status, lease_expires_at)`——worker 认领孤儿 run 的查询路径，
对应 `ingest_jobs` 的 `ix_ingest_jobs_status_created_at`。

**`run_steps`**

| 字段 | 类型 | 说明 |
|---|---|---|
| `step_id` | uuid PK | — |
| `run_id` | uuid FK → runs | `ON DELETE CASCADE`（同 `ingest_events`） |
| `step_seq` | int | **执行/展示顺序**（0 起始，与 `attempt` 的 1 起始故意不同）；线性执行器按 `ORDER BY step_seq` 取步骤。`step_seq` **不参与动作身份**（ADR-0026），重试不改它；P4-B 重规划插入修补步骤的 `step_seq` 策略（间隔制或重排未终态步骤）在 P4-B 登记后再用 |
| `logical_step_id` | text | **稳定动作身份的一部分**，展示序号不参与身份 |
| `operation` | text | — |
| `canonical_args_sha256` | text | `sha256(canonical_args)` |
| `status` | enum | `pending` / `running` / `succeeded` / `failed` / `unknown` / `denied`（ADR-0026 §4） |
| `attempt` | int | 重试 +1（同 `ingest_jobs.attempt`，默认 1） |
| `result` / `error` | jsonb / text | — |
| `started_at` / `finished_at` | timestamptz | — |

唯一约束：`(run_id, logical_step_id, operation, canonical_args_sha256, attempt)`。
另加 `uq_run_steps_run_id_step_seq (run_id, step_seq)`——**游标推导依赖它保证确定性**：
"按 `step_seq` 升序首个非终态步骤"若遇到两条同 `step_seq` 的行，`ORDER BY` 拿到哪条
取决于 PG 返回顺序，那是静默的不确定而非报错。P4-A 连续物化天然满足；
P4-B 重排未终态步骤时须防 `UPDATE` 交换两个值导致的**瞬时违反**（用间隔制，或把约束设为 `DEFERRABLE`）。
`unknown` 是一等状态：本地提交前崩溃的窗口落在它头上，恢复时**先对账再重试**，禁止盲重试。

索引：

- `ix_run_steps_run_id_step_seq_open (run_id, step_seq)
  WHERE status IN ('pending','running','unknown')`——**部分索引，只索引非终态行**，
  这是游标推导的查询路径。非终态步骤通常只有一两条，该索引恒小、查询 O(1)；
  若改用全量 `(run_id, step_seq)`，跑到第 190 步时要扫 190 个索引项 + 190 次堆回表，
  而这是**每一步都要做**的查询，长 run 会越跑越慢。手法同 `ingest_jobs` 的
  `uq_ingest_jobs_active_file_hash`（带 `postgresql_where` 的部分索引）。
- `ix_run_steps_run_id_status (run_id, status)`——主要服务 P4-B 多 worker 认领步骤；
  P4-A 单 worker 下与上行查询同源，可暂不建。

完整计划的按序展示（需要遍历全部步骤）在 P4-A 不是热路径，接受扫描或不建专索引。

**游标不设独立列**：线性执行器的"当前步骤"= 按 `step_seq` 升序首个非终态（`pending`/`running`/`unknown`）
步骤，**由步骤状态推导**。游标若落成 `runs.cursor` 独立列，就与步骤状态构成两份真相——
ADR-0026 的单真相原则在这里同样适用；ROADMAP `DueDiligenceState.cursor` 是 P4-B 的内存态，
落库同样以步骤状态为准。

**run 创建与计划物化同事务**：P4-A 的计划在创建 run 时一次性物化为 `run_steps` 行（`step_seq` 从 0 连续）。
不存在"先建 run、后补步骤"的中间态——否则崩溃恢复会遇到零步骤 run，而"零步骤 run 是合法状态
还是损坏状态"是个不该被提出的问题。代价是创建事务里要写 1 + N 条 `run_events`
（`run_created` + N 条 `step_created`），N 大时该事务偏重；P4-A 的 N 在数百量级，可接受。

**步骤终态 → run 终态汇聚（P4-A）**：`run_steps.status` 六值、`runs.status` 五值，
二者的对应关系必须钉死，否则 D4 的 run 终态断言和 SSE 的终止态收敛
（`documents.py:148` 的 `state.status in TERMINAL`）都无从判定：

- 任一步骤进入 `failed` 或 `denied` → run 转 `failed`，**后续步骤不再执行**（P4-A 不做部分成功）；
- 全部步骤终态且无 `failed` / `denied` → run 转 `succeeded`；
- `unknown` **不**阻断：run 保持 `running`，由接管 worker 先对账再决定该步骤去向；
- `canceled` 只由外部取消产生，任何步骤状态都不产生它。

`failed` 与 `denied` 的区别在**可否重试**（`failed` 可，`denied` 不可，语义见 ADR-0026 §4），
P4-A 内二者都终止 run，因此上表合并处理；若 P4-B 需要"跳过被拒步骤继续跑"，
在此处新增规则而不要改 `runs.status` 取值。

**`run_events`**

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` + `event_id` | uuid + bigint | 联合主键；`event_id` 在**状态迁移同一事务**内由 `runs.event_seq` 行锁递增分配 |
| `type` | text | 事件类型 |
| `payload` | jsonb | — |
| `created_at` | timestamptz | — |

> **列名从 `seq` 改为 `event_id`**：ROADMAP §Phase 4 两处（任务清单与退出门）写的都是
> `run_events.event_id`，且 P1 的 `ingest_events` 用的就是 `event_id`。原名与两处既有口径冲突，
> 本次统一。同理 `runs.last_event_seq` → `runs.event_seq`。

SSE 以 `event_id` 支持 `Last-Event-ID` 重放，**直接复用 `documents.py:117-160` 的骨架**
（游标解析、`cursor > event_seq` 越界拒绝、心跳、终止态收敛），只把数据源换成 `run_events`。
Redis Pub/Sub 只做唤醒，丢通知靠 PG 重放兜底（ADR-0026 §2）；Redis 不可用时按 ADR-0007
**降级为纯轮询**，不让 SSE 端点失败。
**状态迁移与事件必须同事务**——没有事件的状态迁移和没有状态的事件都是缺陷。

**`budget_ledger`**（append-only）

| 字段 | 类型 | 说明 |
|---|---|---|
| `entry_id` | bigserial PK | — |
| `run_id` | uuid FK | — |
| `dimension` | enum | `tokens` / `tool_calls` / `replans`（三维，P4-B 的 replan 才用第三维） |
| `op` | enum | `reserve` / `settle` / `release` |
| `amount` | numeric | — |
| `detail` | jsonb NULL | `dimension=tokens` 时必填：模型身份 `model` + 三类拆分 `prompt_tokens` / `completion_tokens` / `reasoning_tokens`（见下方命名约束与 OQ6） |
| `ref` | text | 步骤身份或工具调用回执 id |
| `created_at` | timestamptz | — |

**预算字段命名一律复数**：`prompt_tokens` / `completion_tokens` / `reasoning_tokens`
（单数 `token` 会触发项目脱敏规则，这是 TODO 里钉过的实现约束）。
注意区分三件事：

- `dimension` 是**账本的三条轴**（`tokens` / `tool_calls` / `replans`）；
- `amount` 是这一轴上本次结账的**总数**；
- `detail` 是 `tokens` 这一轴内部的**构成**，二者不可互相代替。

`detail` 在 `dimension=tokens` 时**必填 `model`**（如 `bge-m3` / `qwen3-reranker-8b`）。
理由：token 数是客观事实，成本是衍生量——现在只记 token 数（见 OQ2），
但若连"这笔 token 是哪个模型烧的"都不记，P5 要算成本时就没有归因依据，
`detail` 会退化成"永远算不出成本"而不是"以后再算"。
`model` 记**模型标识**而不是价格版本：价格会变、要版本化，模型身份不会。

索引：`ix_budget_ledger_run_id_dimension (run_id, dimension)`——重放重建余额的路径。

流程：外调前原子 `reserve` → 调用后按真实用量 `settle` → 未用部分 `release`；
`unknown` 的预留保留到对账；并发下 `reserve` 用行级原子操作，禁止"先查后扣"。

> **ADR-0010 被本 ADR 取代的两点**（记录在案，避免后人照旧文实现）：
> ① ADR-0010「双层 checkpoint：图级 `AsyncPostgresSaver` + 步骤级 Redis TTL」——
>    ADR-0026 已判定 Redis 不能作恢复真相，步骤级真相在 `run_steps`；
> ② ADR-0010 幂等键 `run_id:state_id:step_id:seq`——本 ADR 采用
>    `run_id + logical_step_id + operation + sha256(canonical_args)`，
>    **展示序号明确不参与身份**（重试会改序号，但动作是同一个）。

### D3：lease 语义与初始参数（预登记，压测后可修）

- `lease_ttl_s = 60`，heartbeat 间隔 20s（≥2 次丢失即视为疑似死亡）；
- 接管 = `UPDATE runs SET lease_owner=me, fencing_token=fencing_token+1, lease_expires_at=now()+ttl
  WHERE run_id=? AND lease_expires_at < now()` —— 单条 CAS，天然只允许一个接管者；
- 旧 worker 的任何写入必须携带自己领取时的 fencing_token，`runs.fencing_token` 不匹配即拒绝；
- 孤儿 run 只在 lease 过期后可接管，不提供任何"强制抢走"路径；
- 三个参数与 D2 表结构一起进 golden 钉死，调整 = 新版本。

**配置分层（ADR-0004）**：这三个数**不是** `dynamic_config` 白名单键——它们参与正确性判定
（fencing 窗口、死亡判定），运行时可调会把"为什么这个 worker 被判定死亡"变成不可复现的问题。
落地为 `config.yaml` 结构性配置 + 代码默认值，优先级按 ADR-0004 四层；
"golden 钉死"指的是**被测值必须与登记值一致**，不是禁止以后调——调整走新版本 + 重新跑 D4 全部门。

### D4：四窗口 `kill -9` 集成测试（P4-A 的验收核心）

步骤生命周期与四个注入窗口（时间从左到右）：

```text
 pending ─领取─► running ─reserve─► [发起外调] ─► [==== 外调进行中 ====] ─返回─► [本地提交+事件,同一事务] ─► succeeded
    │              │                                    │              │                          │
   W1①            W1②                                  W2             W3                         W4
    │              │                                    │              │                          │
    ▼              ▼                                    ▼              ▼                          ▼
  步骤回         reserve 释放                        步骤 unknown     步骤 unknown                 状态与事件
  pending       （对账确认无                       （恢复先对账；   （对账发现                   已一致；
  （此刻尚无    外部副作用）                        高风险动作      外部已成功                   恢复直接续跑，
   reserve）                                       不自动重试）    → 翻 succeeded，            SSE 重连按
                                                                  不重复外调）                Last-Event-ID
                                                                                            补齐
```

W1 横跨"领取后、外调前"的两个子时点（`reserve` 之前与之后），断言同时覆盖两者：
子时点①还没有 `reserve`，子时点②的 `reserve` 必须被释放。
W2 是**区间内任意位置**，不是某一个精确时刻——这也是它和 W1/W3 的区别。

| 窗口 | 注入点 | 恢复后必须成立的断言 |
|---|---|---|
| W1 | 领取步骤后、外调前（含 `reserve` 前后两个子时点） | 步骤回 `pending`；对账确认无外部副作用；不存在既未 `settle` 也未 `release` 的孤儿 `reserve` |
| W2 | 外调进行中（区间内任意位置） | 步骤 `unknown`，恢复先对账；高风险动作不自动重试 |
| W3 | 外调返回后、本地提交前 | 对账发现外部已成功 → 步骤翻 `succeeded`，不重复外调（供应商有幂等键则透传同键，ADR-0026 §4） |
| W4 | 本地提交后 | 状态与事件同事务提交所以必然一致；恢复直接续跑，SSE 重连按 `Last-Event-ID` 补齐 |

四条测试**必须真实 PostgreSQL + 真实进程击杀**（`kill -9` / 进程组终止），mock 不算数——
这是"防线必须被测试验证真的会触发"的直接应用。

### D5：P3 协作边界（本 ADR 的并行条款）

1. **工作树隔离**：P4 在独立分支（建议 `p4-orchestration`）+ 独立 worktree 进行，
   不与 P3 评测线混树、不互代提交；
2. **代码边界**：P4 不修改 `app/rag/`、`app/facts/`、评测脚本与评测库；只消费
   `POST /retrieve`（或等价 `RetrievalDeps` 入口），请求带 `parser_version`，
   响应按 `evidence-bundle-v1` 的 `schema_version` 钉死；
3. **语义透传**：`sufficiency` 原样透传给上层，**在 `score_uncalibrated` 期间不作为
   任何编排决策输入**（不路由、不重试、不计费差异）——校准冻结（P3 Phase E1）后另立
   ADR 增补"语义感知编排"；
4. **P4 失败/降级不污染 P3 分母**：P4 的联调不跑评测脚本，不写评测库。
   联调用开发库（5432）；评测库（15432）与 P4 无关。

### D6：本 ADR 明确不做的事

并行 worker 与 join、动态重规划（P4-B）、HITL 审批流（P6）、MCP 工具市场（P7）、
前端（P8）、`sufficiency` 语义消费（P3 校准冻结后另立 ADR）、
`prompt_templates` 表（ROADMAP P4-B 清单，不在 P4-A）。

---

## 理由

- **线性先行**：故障面控制。并行/动态图引入调度、部分完成、join 语义，在没有被证明的
  恢复内核上叠加等于把两类 bug 混在一起归因（ADR-0026 备选方案已论证）。
- **先 ADR 后代码**：P4 是全新状态机，表结构、lease 参数、事件序号分配方式一旦有数据
  再改就是迁移 + 数据搬迁；在第一行迁移代码之前把语义钉死，成本最低的时刻就是现在。
- **复用 P1 而非另起一套**：`ingest_jobs` / `ingest_events` / SSE 重放已经把
  "父表序号分配器 + 联合主键事件表 + Last-Event-ID 重放 + VARCHAR+CHECK 枚举"这套形状
  在真实摄取流量上跑过。P4 的差异只在 lease/fencing/预算账本三处，为这三处新写，
  其余沿用。两份趋同实现必然漂移，而漂移的那天通常是事故当天。
- **与 P3 并行的合法性**：两者唯一共享的运行时资源是数据库实例与人的注意力。数据库侧
  P4-A 用开发库（5432）联调，评测库（15432）与 P4 无关；注意力侧，P3 剩余瓶颈是标注
  人力件，P4 是工程件，正交。
- **事件同事务 + per-run 序号**：全局 bigserial 也能做 Last-Event-ID，但 per-run 序号让
  重放查询始终命中 `(run_id, event_id)` 索引且语义清晰；行锁递增分配在单 worker 下无竞争，
  P4-B 多 worker 时同一把行锁仍是正确的串行点。`ingest_events` 已采用同形主键。
- **lease 参数不进动态配置**：见 D3。可运行时调的参数不可复现，不可复现的参数无法进验收门。

---

## 备选方案（每行含"为什么没选"）

| 备选 | 为什么没选 |
|---|---|
| P4 与 P3 串行（等揭榜再动 P4） | P4-A 与评测结论零耦合，串行白等数周；且项目已有 P2 验收与 P3 准备并行的先例 |
| 直接实现 P4-B 双层动态图 | 故障面叠加；ROADMAP 明文"P4-A 未通过前不得启用 P4-B" |
| 步骤 checkpoint 放 Redis（TTL） | ADR-0026 已拒绝：Redis 过期/故障丢恢复真相，两套真相不可调和 |
| 预算"先查余额再扣" | 并发下共同超支；ADR-0026 §5 已定 reserve/settle/release |
| 事件发 Kafka/独立消息队列 | 无压测证据表明 `run_events` 是瓶颈；ADR-0026 重新评估条件写明"有压测证据后才引入" |
| `run_id+event_id` 换成全局 event_id | 跨 run 无意义且索引局部性差；per-run 序号 + 行锁分配更简单且 P4-B 下仍正确 |
| P4 直接消费 `sufficiency` 做编排 | 校准未冻结（当前全是 `score_uncalibrated`），在未冻结语义上建决策 = 在流沙上盖楼 |
| 为 P4 新写一套 SSE 事件端点与序列分配器 | `ingest_events` + `GET /ingest-events` 已是同形且经过真实流量；新写=两份会漂移的实现 |
| 枚举列用 PG 原生 ENUM | `enum_column()` 已定 VARCHAR+CHECK；原生类型加成员要 `ALTER TYPE ... ADD VALUE`，而 `run_steps.status` 会长成员 |
| `goal` 列留到 P4-B 再加 | 补一次迁移 + 一次空列默认值处理，成本高于 P4-A 建列但恒 NULL |

---

## 代价

- 四张表 + append-only 账本增加 PG 写入量；`run_events` 需要保留/清理策略（拍板点 OQ3）；
- lease/fencing/unknown 对账比"一张 checkpoint 表"复杂得多，四窗口测试是真枪实弹的集成测试，
  维护成本高于单元测试；
- P4-A 完成前 P4-B 全程冻结，动态能力延后；
- 双线并行要求提交纪律更严（分支归属、互不代提交），评审注意力是真实成本；
- 与 `ingest_jobs` / `ingest_events` 形状趋同是**有意的**，代价是两套表概念上易混——
  用 `kind` 列与命名前缀（`run_*` vs `ingest_*`）区分，文档与代码注释需持续强调二者不共享代码路径。

---

## 触发重新评估的条件

1. `run_events` 写入成为压测可测的瓶颈 → 先分区/归档，仍不够才考虑独立消息系统（ADR-0026 同款条件）；
2. P3 揭榜且校准冻结 → 另立 ADR 把 `sufficiency` 升级为编排决策输入（本 ADR D5-3 自动失效）；
3. 四窗口测试稳定且出现真实并行收益需求 → 才在 P4-B 内启用并行步骤与 join；
4. 所有外调供应商都提供可靠幂等查询协议 → `unknown` 对账可自动化（状态保留）；
5. lease 参数在压测中暴露不合理（如 60s TTL 与最长单步外调冲突）→ 参数表升版本，不静默改；
6. Redis 停机的频率与时长证明纯轮询降级不可接受 → 重新评估唤醒通道（ADR-0007 同款思路）。

---

## 验证计划（P4-A 退出门）

**数值唯一来源是 ROADMAP §Phase 4「退出标准」**，此处不复制第二份，只补 ADR-层面的判定口径。
验收证据的版本化、固定分母与留存要求按 ADR-0027 执行；报告必须保存每次强制终止的
窗口、进程号、恢复决策与最终 digest。

| 门 | 通过线 | 口径补充 |
|---|---|---|
| 迁移 | 干净库 + 开发库副本 upgrade/downgrade 往返、`alembic check` 零漂移、revision 标识 ≤32 | 枚举列抽查为 VARCHAR+CHECK，无原生 ENUM |
| 状态机 | 线性 Plan 全程状态迁移与事件**同事务**（同一行 `run_events` 计数差为零容忍） | `runs.event_seq` 与 `max(run_events.event_id)` 必须逐 run 相等 |
| lease | 双 worker 竞争恰一个接管；旧 fencing token 写入被拒（真实并发测试） | 轮次与判定见 ROADMAP |
| 崩溃 | 四窗口 `kill -9` 全过，逐窗口断言见 D4 表 | 每窗口独立进程，禁 mock 替代 |
| 预算 | 并发 reserve 无超支；settle/release 与 ledger 重建的快照一致 | `detail` 三类之和须等于 `amount`；`dimension=tokens` 的行 `detail.model` 非空 |
| SSE | 断连重连按 `Last-Event-ID` 零丢失；Redis 停机时轮询补齐 | 复用 `documents.py` 骨架；Redis 停机属 ADR-0007 降级路径 |
| 边界 | 不触碰 `app/rag`、评测库（指纹前后一致）；工作树与 P3 隔离 | 评测库 15432 前后 13 表指纹一致 |

---

## 拍板点（需用户逐项决定后才能翻"已采纳"）

- **OQ1** LangGraph 取舍：确认"只用 `AsyncPostgresSaver` 作序列化、路由/持久语义自持"
  （ADR-0026 已定方向，此处确认进入 P4-B 实现清单）；
- **OQ2** 预算计价：只记 token 数，还是同时记成本（需引入价格表 + 版本化）。
  **2026-10-12 定：只记 token 数，成本留 P5。** 依据是"记事实可随时算衍生量，记衍生量无法还原事实"；
  价格表属报告层需求，P4 内核不提前背。配套约束见 D2：`detail` 必填 `model`，
  保证 P5 拿到价格表后仍可归因；
- **OQ3** `run_events` 保留策略：分区/归档阈值（建议先不分区，落一个"超 X 万行归档"的登记项）；
- **OQ4** P4-A 是否含最小 HTTP API（`POST /runs` / `GET /runs/{id}/events` / `resume`），
  还是先库内核心、API 留 P4-B。**注意 D1 的依赖：若判"留 P4-B"，SSE 重放门必须同步移到 P4-B**；
- **OQ5** lease 初始参数（60s/20s）是否按草案预登记；
- **OQ6** `budget_ledger.detail`：token 三类拆分（`prompt_tokens` / `completion_tokens` /
  `reasoning_tokens`）是否按 D2 落在 `detail` jsonb，还是提升为独立列/独立表。
  影响 settle 的写入形状与重放校验，建议前者（jsonb，随供应商字段增长不加迁移）。
  **2026-10-12 定：方案 A（jsonb）。** 键为 `model` + `prompt_tokens` /
  `completion_tokens` / `reasoning_tokens`；不提升为独立列（加新类型要迁移、且多数行为 NULL），
  不建独立表（账本是高频写入路径，不加 join）。与 `ingest_jobs.progress` 的 jsonb 取舍同源；
- **OQ7** `runs.goal` 是否按 D2 在 P4-A 迁移即建列但恒 NULL（建议是），还是留到 P4-B；
- **OQ8** P4-A 的 SSE 端点形态：扩展现有 `documents.py` 的 `format_sse` / 心跳 / 游标校验
  为共享工具后复用，还是在 `app/api/routers/runs.py` 内复制一份。建议前者（抽到
  `app/api/sse.py`），否则 P1 与 P4 两条 SSE 路径会漂移。
