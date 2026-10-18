# ADR-0034：P4 编排内核——持久线性内核先行，检索语义透传

- 日期：2026-10-11；最近修订：2026-10-12（补齐动作恢复、lease、预算与崩溃验收契约）
- 状态：**已采纳（2026-10-12 拍板）**。2026-10-12 补记：P4-A 已实现，退出门九门已有真库证据
  （崩溃矩阵 40/40、三道规模门、30 例集成测试）；token/真实计量与 P3 边界两门待 OQ9 适配器
  （见验证计划执行状态）；P4-B 未实施。OQ2/OQ6 沿用原稿已登记的决定。
  本次拍板已同步 `docs/adr/README.md` 的决策索引。
- 最近修订：2026-10-13（P4-A 审查修复轮）。本轮为**实现侧修订**，不改变任何已拍板决策与
  退出门数值：修复 20 项已复现缺陷，涉及参数规范化协议升版（v1 → v2）、账本金额 CHECK
  补非有限值排除、`canonicalization_version` 列改 Text、`execution_config` 补 DB 级形状
  CHECK、新增 `runs.allow_test_inject` / `sse_poll_s` / `sse_heartbeat_s` 三个结构性配置。
  逐项证据与复现命令见 [审查报告](../review/2026-10-13-p4-code-review.md)。

## 实施修订记录（2026-10-16 代码复审）

本轮继续修正 D2/D3/D4 的实现，不改变已采纳决策、退出门或 OQ9 的接入边界。
逐项发现与回归见根目录 [review.md](../../review.md)。

- 参数规范化保持 v2 的值语义：Decimal 转文本不依赖当前精度、不舍入；拒绝 NFC 后
  重复的对象键与 JSONB 无法存储的 NUL。合法输入的编码规则不变；不重写历史参数或 hash。
- 创建接口补冻 `suspect_after_missed_heartbeats`，扫描领取也使用该 run 冻结的 TTL。
  在 SQL 的 LIMIT 前排除本 worker 的在途 run，避免批次被已过期但仍执行的任务占满。
  心跳达到疑似失权阈值后，显式阻止本 worker 新发送；接管仍只认 PG 中 lease 到期。
- `ActionOutcome.confirmed_not_sent` 默认 False，只能由可信动作适配器在明确未发送时置位，
  公开请求参数不能提供此证明。确认、释放和重试/失败在同一父行锁事务提交，并记录
  `dispatch_not_sent` 事件。没有证明也没有回执时保持 unknown 和预留；有回执时先结算，
  不因重试次数已耗尽而漏记真实用量。该字段不替代 OQ9 的真实供应商协议验收。

## 实施修订记录（2026-10-13 审查修复轮）

本轮修订只落在实现侧，**未修改** D1~D6 的决策内容、OQ1~OQ9 拍板结果与 ROADMAP 退出门数值。

### 协议与契约变更（需重新过对应门）

| 变更 | 位置 | 理由 |
|---|---|---|
| 参数规范化协议 **v1 → v2** | `app/runs/canonical.py` | v1 按**表示**而非**值**散列 Decimal：`Decimal("1.10")` 与 `Decimal("1.1")`、`-0` 与 `0` 数值相等却得到不同 hash → 同一逻辑动作被物化成两行、外调两次、预算双记。v2 归一到值的唯一文本表示。按协议自身规则"变更必须升版本并重跑验收"，已同步升版并重跑规范化/预算门。 |
| 协议版本进入 `verify_canonical_args` | 同上 | v1 只复核 hash：升版后旧行会被按新规则重算，或在新旧规则恰好一致的语料上静默通过。现在版本不被当前内核实现即拒绝执行。 |
| `budget_ledger.amount` 补 `amount_finite` CHECK | 迁移 `20261013_1330_p4_ledger_finite` | ADR D2 要求"CHECK 排除 NaN/Infinity"，但 PG 14+ 的 numeric 支持 NaN/Infinity 且 `'NaN'::numeric >= 0` 为真（PG 16.15 实测），原有两条 CHECK 挡不住毒值。 |
| `run_steps.canonicalization_version` 改 Text | 同上 | 对齐 ADR D2 登记的 `text`（原为 VARCHAR(64)，无意义长度上限）。 |
| `runs.execution_config` 补 `execution_config_shape` CHECK | 同上 | ADR D2「JSON schema 校验三维上限和**冻结配置**」的后半句此前只在应用层 create_run，绕过它的写入可落残缺配置。 |
| digest 字段集 **v1 → v2**（步骤加 `error`） | `app/runs/digest.py` | D4 冻结的字段集只有 `status` 一个失败信号："预算不足"与"动作未注册"会得到同一 digest，崩溃矩阵无法区分"恢复成同一失败"与"改成了别种失败"。`error` 在写入时已统一 `redact_value` 脱敏（`start_step` 的拒绝路径此前是裸 `str(exc)`，已一并对齐）。按 D4「字段集合/规范化版本先冻结」，变更即升版本，已重跑崩溃矩阵确认同状态同 digest 仍成立。 |

### 行为修正（不改变契约，修复与契约相悖的实现）

按 ADR-0034 D2/D3/D4 逐条核对后修复的实现缺陷共 20 项，其中影响收敛性与身份的有：

- **settle 余款释放覆盖全部维度**（D2）：此前只释放 `usage` 里出现过的维度，供应商没报的那个维度永久 outstanding → `mark_step_succeeded` 永远抛「存在未闭合预留」、run 永不 succeeded（真实库实测）。
- **`schedule_step_retry` 前置校验**（D2/D4）：此前不校验旧预留是否闭合、是否已提交 `dispatch_intent`，造成孤儿预留与"有 intent 却盲重试"。
- **`_converge_run` 尊重 `cancel_requested_at`**（D2）：此前取消中 run 的最后一个步骤成功会收敛成 `succeeded`，取消永久失效。
- **供应商指纹纳入 `run_id` + `logical_step_id`**（D2）：此前同 run 内两个不同逻辑步骤用相同 operation + 相同参数会共享供应商幂等键，第二个步骤直接拿到第一个的回执、被标记成功却从未外调。
- **注册表版本绑定行为**（D3）：此前只散列操作名集合（退化成 `{"fake.noop@1": "fake.noop@1"}`），改 `safe_replay` / `risk_level` 不换版本号。
- **heartbeat 阈值化**（D3/OQ5）：此前一次续租失败即永久停止续租（`missed >= 2` 分支不可达、`suspect_after_missed_heartbeats` 无读取点），一次瞬时抖动被放大成必然丢租约。
- **worker 读回 `execution_config` 冻结参数**（D2/D3）：此前只用进程级 config，运营改配置重启后在飞 run 的 TTL/心跳/重试上限被静默替换。
- **结算与标记成功合入同一事务**（D2）：新增 `settle_and_succeed`，消除"预算已结算、步骤仍 running/unknown"的中间态与二次 settle 写出的空用量假结算记录。
- **参数复核失败走 `denied` + 事件**（D2）：此前抛裸 `CanonicalizationError` 逃出 worker，run 永久卡 running 且无事件、scanner 反复重领。

### 新增结构性配置（ADR-0004）

`runs.allow_test_inject`（默认 false，故障注入不再可由公开 `POST /runs` 经 `canonical_args.test_inject`
触发）、`runs.sse_poll_s`、`runs.sse_heartbeat_s`（SSE 心跳不再复用 lease 心跳间隔）。
均不进 dynamic_config 白名单。另加 `heartbeat_interval_s * 2 < lease_ttl_s` 启动校验，
避免"合法配置却必然被持续接管"。

### 验证

本轮重跑：P4 专项单测 79 passed、P4 集成测试 48 passed（含本轮新增 41 例回归：
23 单测 + 18 集成）、全量单测 3181 passed / 0 failed、`ruff check` 与 `ruff format --check` 全绿、
`mypy app tests` 287 文件无错误、`alembic upgrade/downgrade` 往返与 `alembic check` 无漂移。
崩溃矩阵 40/40 与三道规模门（3 passed）已在修复后重跑，证据与当前代码同源，
见 `docs/review/2026-10-13-p4-crash-matrix/` 与审查报告的"执行状态（2026-10-13）"。

- 关联阶段：P4（边界关联 P1 摄取编排、P3 检索评测线）
- 关联决策：
  [ADR-0026](./0026-durable-workflow-semantics.md)（PG 为恢复唯一真相、lease/fencing、预算账本）、
  [ADR-0010](./0010-dynamic-dag-plan-cursor.md)（双层 DAG；旧 checkpoint/幂等约定的替代关系见 D2）、
  [ADR-0011](./0011-deterministic-core-llm-shell.md)（确定性内核 + LLM 外壳）、
  [ADR-0015](./0015-ingest-job-state-table.md)（独立任务状态表先例）、
  [ADR-0003](./0003-trace-id-via-contextvar.md)（trace_id）、
  [ADR-0004](./0004-three-layer-configuration.md)（配置分层）、
  [ADR-0007](./0007-degrade-instead-of-fail.md)（依赖故障显式降级）、
  [ADR-0013](./0013-request-timeout-middleware.md)（SSE 请求总超时豁免）、
  [ADR-0027](./0027-stage-acceptance-evidence-contract.md)（同源候选、固定分母、零容忍硬门）、
  [ADR-0029](./0029-p3-evidence-bundle-contract.md)（evidence-bundle-v1）、
  [ROADMAP §Phase 4](../../ROADMAP.md#phase-4--langgraph-编排内核双层动态-dag)（P4 退出门及其数值）
- 既有代码（均相对 `backend/`）：`app/db/models/jobs.py`、`app/ingest/jobs.py`、
  `app/api/routers/documents.py`、`app/observability/sse.py`、`app/db/base.py::enum_column`。
- 本轮依据与原稿快照见 [审查记录](../review/2026-10-12-p4-orchestration-adr-review.md)。

## 背景

1. P4-A 的持久线性内核可以独立于 P3 的 ceiling、A/B、校准与密封揭榜推进。
   检索请求与 EvidenceBundle 已有版本化契约，但**契约存在不等于计量接入已完成**：
   有费检索的 token 用量、内部重试和实际外调次数还需 D5 的适配。
2. P3 的检索语义仍在修订。P4-A 不以充分性或答案槽业务含义驱动编排。
3. ROADMAP 要求线性内核先行；ADR-0026 已定单真相、同事务事件、lease/fencing、动作身份及预算账本。
   本 ADR 具体化范围切分、四表结构、事务协议及 P3 协作边界。
4. P4 实现使用独立分支/工作树（建议 `codex/p4-orchestration`）。本次拍板在当前工作树完成，
   自拍板起可在该独立分支/worktree 启动 P4-A 实现；不在本工作树直接实施。

### P1 可复用的先例与边界

| P4 设计 | P1 对应 | 复用边界 |
|---|---|---|
| 父表分配事件序号 | `ingest_jobs.event_seq` + `append_event()` | 同一父行锁下分配、同事务提交；P4 使用 bigint |
| 联合主键事件表 | `ingest_events(job_id, event_id)` | 沿用 `(run_id, event_id)`，业务 payload 分开定义 |
| SSE 重放 | `documents.py::ingest_events` | 游标校验、心跳、断连清理、终态收敛；HTTP 路由单独实现 |
| SSE 帧格式与脱敏 | `app/observability/sse.py` | **直接复用已有工具**，不再另建格式化器 |
| 枚举与约束命名 | `app/db/base.py::enum_column` | VARCHAR(32) + CHECK、`fk_` / `ix_` / `uq_` |

P1 没有独立的步骤表和预算账本，不替代 P4 的 lease、fencing 与外部对账协议。
共享格式/查询辅助代码不表示摄取状态机和尽调状态机共用业务执行路径。

## 决策

### D1：分两段验收，P4-A 通过后才启用 P4-B

- **P4-A 持久线性内核**：四张表、每个 run 单一有效 worker、固定线性计划、SSE 重放、
  预算账本、真实进程崩溃测试。不含 LangGraph、步骤并行、join 或动态重规划。
  多个候选 worker 竞争接管、预算接口并发压测是正确性测试，不表示允许步骤并行。
- **P4-B 动态图能力**：`DueDiligenceState` 双层 DAG、Executor 子图、纯函数路由、五条路径测试、
  恢复 API 与可选 LangGraph saver 集成。P4-A 全门通过后进入实现。

**P4-A 最小 API** 为 `POST /runs`、`GET /runs/{id}`、`GET /runs/{id}/events`（OQ4 已拍板保留）。
创建接口提交计划后唤醒 worker；服务重启后的恢复由 lease 扫描器接管。
`POST /runs/{id}/resume` 留 P4-B，且不得绕过未过期 lease 或复活终态 run。
OQ4 已于 2026-10-12 拍板：保留上述最小 API（见文末拍板项），ROADMAP 的 P4-A SSE 退出门不变。
若日后决定 API 全部后移，必须先修订 ROADMAP 对应门，不能仅在本 ADR 内移门或跳过。
推荐保留上述最小 API，以验证真实 HTTP 断连重放。

### D2：四张表与恢复事务（迁移草案）

枚举列统一使用 `enum_column()`；迁移 `revision` 标识不超过 `alembic_version.version_num` 的长度上限。
超长描述使用描述性文件名 + 短 revision；文件名长度不是 revision 长度。
下表标 `NULL` 的列允许空，其余默认非空；计数使用精确整数或 Decimal，不使用 float。

#### `runs`

| 字段 | 类型 / 默认 | 说明 |
|---|---|---|
| `run_id` | uuid PK，`gen_random_uuid()` | — |
| `trace_id` | varchar(128) NULL | 对齐 P1；恢复时绑定原 run 的观测上下文 |
| `kind` | text | P4-A 为 `linear_audit`；P4-B 扩展 `due_diligence` |
| `status` | enum，`pending` | `pending/running/succeeded/failed/canceled`；unknown 只在步骤级 |
| `goal` | jsonb NULL | P4-A 建列且 CHECK 为 NULL（OQ7 已拍板）；P4-B 再定义 goal_lock |
| `execution_config` | jsonb | 创建时冻结内核/动作注册表版本、lease 参数与有限重试策略；恢复用原版本 |
| `budget_limits` | jsonb | `tokens/tool_calls/replans` 三维非负整数上限；创建后不可静默修改，P4-A 的 replans=0 |
| `budget_snapshot` | jsonb | 可重建的三维 spent/reserved/available；真相为固定上限 + ledger |
| `lease_owner` | text NULL | 含进程实例身份，不能只用可复用的 PID |
| `lease_expires_at` | timestamptz NULL | 未领取时 NULL；过期边界为数据库时间 <= |
| `fencing_token` | bigint，0 | 首次领取/接管 +1，不因 heartbeat 增加 |
| `event_seq` | bigint，0 | 同事务递增的分配器，事件从 1 起始 |
| `cancel_requested_at` | timestamptz NULL | 持久取消意图；未清理在途动作时不提前宣称 canceled |
| `created_at` / `updated_at` | timestamptz | — |
| `finished_at` | timestamptz NULL | 仅 run 终态设置 |

索引：`ix_runs_status_lease_expires_at (status, lease_expires_at)`，服务未领取/过期 run 的扫描。
CHECK 保证 owner 与 expires 同空/同非空、fencing/event 序号非负；JSON schema 校验三维上限和冻结配置。

#### `run_steps`

| 字段 | 类型 / 默认 | 说明 |
|---|---|---|
| `step_id` | uuid PK | **一行对应一个逻辑动作**；重试不新建步骤行 |
| `run_id` | uuid FK → runs | ON DELETE CASCADE；P4-A 应用不提供 run 删除入口 |
| `step_seq` | int | 执行顺序从 0 起始，重试不改；不参与动作身份 |
| `logical_step_id` | text | 计划内稳定身份 |
| `operation` | text | 注册动作及其版本；恢复不能换成新版本实现 |
| `canonical_args` | jsonb | **可恢复的完整业务参数**，含文档范围、解析版本和影响调用含义的配置；凭据使用引用 |
| `canonicalization_version` | text | 参数规范化协议版本，明确 Decimal 字符串、键顺序、缺失/null 与 Unicode 规则 |
| `canonical_args_sha256` | varchar(64) | 对保存参数按登记协议重算 hash；不一致则拒绝执行 |
| `status` | enum，`pending` | `pending/running/succeeded/failed/unknown/denied` |
| `attempt` | int，1 | 当前执行尝试，重试调度时 +1；历史尝试写事件，不覆盖历史记录 |
| `result` / `receipt` | jsonb NULL | 结果与供应商对账回执；可用时保存 request_id/幂等键/结果定位 |
| `error` | text NULL | 脱敏诊断 |
| `started_at` / `finished_at` | timestamptz NULL | 当前尝试时间；历史在事件中保留 |

约束：

- `uq_run_steps_action (run_id, logical_step_id, operation, canonical_args_sha256)`；
  **不包含 attempt**，防止同一动作被物化为多行。hash 匹配时仍复核保存参数与规范化版本。
- `uq_run_steps_run_id_step_seq (run_id, step_seq)`；CHECK `step_seq >= 0`、`attempt >= 1`。
- 稳定动作键由上述四元组无歧义编码产生；attempt、worker 和展示序号均不参与供应商幂等键。
  P4-A 参数/身份/顺序创建后冻结；P4-B 只改未执行计划，重排策略另行登记。

游标由 `ORDER BY step_seq` 的首个 pending/running/unknown 步骤推导，不另设 runs.cursor。
推进前检查 run 非终态、取消意图和失败状态；**遇到 unknown 必须阻断后续步骤**，先对账。
框架 checkpoint 在 P4-B 只能保存可校验的执行视图；恢复游标以 run_steps 为准。

`(run_id, step_seq)` 唯一约束已提供完整 B-tree 索引，P4-A 先复用。
部分索引 `WHERE status IN ('pending','running','unknown')` 仅在真实 `EXPLAIN (ANALYZE, BUFFERS)`
证明收益后增加：一次物化的未执行步骤都是 pending，非终态行并非恒定只有一两条，查询也不保证 O(1)。
采用部分索引还需证明实际 SQL 谓词（含预编译参数）能命中它，见 [PG 部分索引文档](https://www.postgresql.org/docs/16/indexes-partial.html)。

**创建事务**：先验证非空、有限计划及预算/动作版本，再一次性写 run、全部步骤和
run_created / step_created 事件。同事务全部提交后才唤醒 worker；空计划拒绝，失败不能留下零步骤 run。
P4-A 不引入独立 checkpoint 表；持久参数、步骤结果、事件和预算就是步骤 checkpoint。

**步骤与 run 的迁移规则**：

| 触发 | 步骤 / run 的结果 |
|---|---|
| 有效 worker 领取当前 pending 步骤 | 步骤 pending → running；run 首次领取时 pending → running |
| 确认成功且用量完成结算 | 步骤 running/unknown → succeeded；不可回退或再次外调 |
| 未发出请求，或对账确认调用已结束且可安全重试 | 旧预留闭合、有限重试策略允许后转 pending，attempt +1；记录原尝试错误/回执及重试事件 |
| 可重试错误耗尽次数，或确定不可恢复的失败 | 步骤转 failed，run 转 failed；后续 pending 步骤保留但不再执行 |
| 授权/预算/动作能力检查拒绝 | 步骤转 denied，run 转 failed，不发起调用 |
| 已登记发送意图，但外部结果或用量不可确认 | 步骤转 unknown；run 保持 running、停止推进，保留预留及待对账原因 |
| 全部步骤 succeeded 且全部预留闭合 | run 转 succeeded |
| 外部请求取消 | 持久取消意图、停止新调用；在途动作先确认结果/结算，未发送预留释放；无 running/unknown/未闭合预留后转 canceled |

可重试故障在预算与次数允许时先调度重试，不先把 run 置终态再复活。
P4-A 不提供终态 run 原地重试；P4-B 的 resume 也须遵守此边界。
取消不是外部副作用撤销：无法确认的在途动作仍为 unknown，不能靠取消释放其预算。
步骤终结、结算/释放、run 终态汇聚及相应事件在同一事务完成。

#### `run_events`

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` + `event_id` | uuid FK → runs + bigint，联合 PK | 同事务持有 run 行锁后递增 event_seq 分配；FK 为 CASCADE |
| `type` | text | run/步骤/尝试/预算/恢复决策等明确类型 |
| `payload` | jsonb | 含持久 run/trace/动作/尝试身份、迁移前后状态、结果摘要/持久引用及 ledger ref；公共输出脱敏 |
| `created_at` | timestamptz | — |

状态与相关事件同事务。允许 heartbeat/诊断等不改变 status 的事件，不能用事件总数等于状态迁移数代替验证。
按动作/尝试身份检查每次迁移都有事件，并验证回滚时状态、事件和预算一起回滚。
P4-A 保留全部事件；`event_seq = max(event_id) = count(*)`，从 1 起连续且不因恢复重置。
**偏差登记（2026-10-12）**：原稿“应用角色禁止 UPDATE/DELETE”未以数据库角色实现——应用当前以库
owner 连接（owner 无法对自己 REVOKE），硬禁止需要独立应用角色 + DSN 调整，列为生产加固项，
不在 P4-A 代码范围。P4-A 的实际防线是应用层只 INSERT（仓库层无任何 UPDATE/DELETE 路径），
由集成测试核验事件连续性约束。

#### `budget_ledger`（append-only）

| 字段 | 类型 | 说明 |
|---|---|---|
| `entry_id` | bigserial PK | 跨 run 顺序不作为业务身份 |
| `run_id` | uuid FK → runs | 不级联删除账本；应用层只 INSERT（角色级禁止同 run_events 的偏差登记），授权管理/迁移另行处理 |
| `dimension` | enum | tokens/tool_calls/replans |
| `op` | enum | reserve/settle/release |
| `amount` | numeric | 非负整数；CHECK 排除 NaN/Infinity、要求 amount >= 0 且 amount = trunc(amount)，不以定标舍入代替拒绝小数 |
| `detail` | jsonb NULL | tokens 行带模型/供应商与计量协议；真实拆分要求按 op 区分，见下 |
| `ref` | text | **调用前生成并保存的预留身份**，绑定 step_id + attempt + call_id；回执后补不能作唯一身份 |
| `created_at` | timestamptz | — |

`uq_budget_ledger_run_ref_dimension_op (run_id, ref, dimension, op)` 防止同一次操作重复记账。
`ix_budget_ledger_run_id_dimension (run_id, dimension)` 服务重放。
恢复对账沿用原 ref；真正的新 HTTP 尝试用新 call_id/ref，动作幂等键仍不变。
复合步骤有多个不同外部请求时，为各子动作登记稳定子身份、operation 和规范化请求 hash，
供应商幂等键从父动作键与该子身份派生；相同子请求重试不变，不能给不同请求直接复用整个 /retrieve 的键。
子身份/请求 hash 在发送意图中持久化；call_id 只区分实际发送尝试，不代替稳定子身份。
相同身份且相同内容重放返回原结果；相同身份不同金额/内容报冲突，不能用 ON CONFLICT DO NOTHING 掩盖。

对每个预留，设 `R=reserve.amount`、`S=settle.amount`、`L=release.amount`：

```text
outstanding = R - S - L                       （始终 >= 0）
spent       = sum(S)
reserved    = sum(outstanding)
available   = budget_limits - spent - reserved（始终 >= 0）
```

P4-A 每个 ref/维度只允许一次 reserve、一次最终 settle 和一次最终 release，不做分批结算。
调用完成时 S=真实用量、L=R-S 同事务写入；已确认未发送时只 release 全部 R。
unknown 保留 outstanding；缺 usage 不能当 0，也不能伪造 settle。
结果可确认但用量未确认时保存回执并保持 unknown。
用量超过预留必须记真实异常与诊断、保留待对账状态，不能截断实际用量以伪造预算门通过。

**原子协议**：锁 run 行 → 校验 D3 ownership/期限 → 校验固定上限和账本状态 →
同事务写 ledger、更新可重建 snapshot、追加事件。余额检查在锁内完成，禁止锁外先查后扣。
一个调用需要多个维度时一起 reserve，任一维度不足则全部回滚。
每次实际网络发送（含客户端自动重试/fallback）均受工具调用和适用 token 预算约束。
外调在提交 reserve 后执行，禁止持有数据库事务/行锁等待网络。
硬上限要求适配器在发送前给出可执行的最坏用量上界并限制供应商输出/重试，不能预留均值再补扣。
无法提供用量上界和对账的有费动作，不进入已验收的硬预算执行路径（见 D5/OQ9）。

**token 计量**：沿用 OQ2「只记 token 数」和 OQ6「detail 用 jsonb」，计量键保持复数以免脱敏误伤。

- tokens 的所有 op 均记录 model、provider、usage_schema_version，用于归因和重放；
  模型别名可能随供应商变化，可用时保存实际版本，不声称模型标识永远不变。
- reserve/release 记录上界/退还量及依据，**不要求编造实际三类拆分**。
- settle 记录供应商真实 prompt_tokens/completion_tokens/reasoning_tokens 及字段包含关系；
  缺失字段用 null，协议明确不适用时才记 0；须能按协议计算并校验 amount。
- 不把三类字段一律相加：例如 [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/)
  的 reasoning 是 completion 的拆分，`amount = prompt_tokens + completion_tokens`，reasoning 不重复计入。
  若供应商明确把 reasoning 单列且不含在 completion，按其版本化协议相加；缓存计量同样去重。
  可用时保留缓存命中等供应商明细，成本与价格表仍留 P5。

> ADR-0010 的两点替代：Redis TTL 步骤 checkpoint 被 ADR-0026 的 PG 单真相取代；
> run_id:state_id:step_id:seq 改为稳定动作四元组，**展示序号与重试次数均不参与身份**。
> 本 ADR 已于 2026-10-12 拍板采纳，上表即 P4-A 的建表依据；实现仍以迁移与验证计划验收为准。

### D3：lease、heartbeat 与 fencing（初始参数预登记）

预登记（OQ5 已拍板）`lease_ttl_s=60`、`heartbeat_interval_s=20`、`suspect_after_missed_heartbeats=2`。
疑似死亡只用于告警；**接管以 PG 中 lease 到期为准**，不能在疑似阈值抢占。
首次领取和到期接管共用 CAS（比较条件满足才更新）：

```sql
UPDATE runs
SET status = 'running',
    lease_owner = :worker_instance,
    fencing_token = fencing_token + 1,
    lease_expires_at = clock_timestamp() + :ttl_interval
WHERE run_id = :run_id
  AND status IN ('pending', 'running')
  AND (lease_expires_at IS NULL OR lease_expires_at <= clock_timestamp())
RETURNING fencing_token;
```

更新及领取/接管事件同事务提交；只有取得 RETURNING 且成功提交者才可执行。
取消待清理 run 可领取用于对账/释放，不能新发业务调用。终态 run 永不领取。
所有时间判断用数据库时间；now() 固定为事务开始时间，锁等待后可能过时，
到期判断使用 clock_timestamp()，见 [PG 时间函数](https://www.postgresql.org/docs/16/functions-datetime.html)。

heartbeat 同时匹配 owner、领取时的 fencing token、run 非终态及 lease 尚未到期；
更新 0 行即失权，不允许到期后续租复活。外调期间用独立异步任务/连接续租，不能等外调结束才 heartbeat。

**写入防线不是先 SELECT token 再无条件写子表**：所有 worker 写步骤/预算/事件，
必须在同一个短事务先 `SELECT runs ... FOR UPDATE`，获取锁后校验 owner/token/未到期/允许状态，
再写相关行并提交；锁顺序统一为 runs → run_steps → ledger/events。
接管使用同一父行锁串行化，旧 owner 的子表、账本及事件写入都被拒绝。
PG 行锁语义见 [显式锁文档](https://www.postgresql.org/docs/16/explicit-locking.html)。
创建/外部取消等非 worker 操作走独立授权入口，也必须持有 run 行锁并同事务记事件。
失权后 worker 停止新发送与写入；已发出的请求未必能撤销，fencing 只保护本地状态。
外部副作用按 D4 的 unknown/幂等/对账处理，不承诺外部 exactly-once。

参数走 ADR-0004 的结构性配置和代码默认值，不进 dynamic_config 白名单。
每个 run 创建时冻结生效值到 execution_config；defaults 调整不改变已有 run 的 lease 规则。
golden 固定版本化配置/序列化契约；参数新版本须重新通过 lease 与崩溃门，迁移 DDL 单独核验。

### D4：四个必测崩溃窗口与外部不确定性补充门

**必测窗口沿用 ROADMAP，重复次数和分母仅引用其退出标准**。
原稿把「外调进行中」替换成第二窗口，会遗漏单独的领取后门；本次恢复为 W1～W4，
在途外调作为附加矩阵，不挤占原分母。

执行器发送前持久化 `dispatch_intent`（发送意图事件），含动作键、attempt、ref 和供应商查询依据。
只有有效 lease、完成 reserve 并提交该事件后才能网络发送。
它不能证明外部一定收到请求；**存在 intent 且缺结果提交，一律按可能已发送处理**。
恢复时能从缺少 intent 证明「协议内没有发送」，不能从缺少回执推导「供应商没有执行」。

```text
领取步骤         预留提交        发送意图提交       外调         返回       结果/结算/事件提交
   |                |                |               |           |                  |
  W1               W2         在途补充门起点 <--------+---------> W3                 W4
   |                |                |
 无 reserve     有 reserve       从这里起若缺本地结果，先进入 unknown
 无 intent      无 intent        即使进程死在真正发送之前，也不能直接释放/盲重试
```

| 窗口 | 精确注入点 | 恢复断言 |
|---|---|---|
| W1 领取后 | running + 领取事件已提交，reserve 前 | 步骤回 pending；无该尝试预留或发送意图；重新领取受 lease/fencing 保护 |
| W2 外调前 | reserve 已提交，dispatch_intent 前 | 确认未发送，原 ref 全额 release 同事务回 pending；不留孤儿预留 |
| W3 外调成功后/本地提交前 | 独立供应商已持久成功回执，本地结果/结算未提交 | 先 unknown；可查询时取回结果与真实用量、同事务结算并成功，不重复副作用 |
| W4 提交后 | 步骤结果、预算、事件及必要 run 汇聚均已提交 | 不重跑完成动作，续跑后续步骤；SSE 从 Last-Event-ID 补齐 |

W1/W2/W4 的基线与崩溃候选须最终同状态、同结果 digest；W3 的可查询供应商也是如此。
digest 的字段集合/规范化版本先冻结，只覆盖业务结果，排除 run/trace 身份、时间、attempt、
fencing 和事件序号；实际调用次数与预算差异另按各自硬门核验，不用 digest 隐藏重复消费。
**W3 无法确认结果/用量的变体应停在 unknown**，这是外部不确定性门的正确结果，
不能混入可恢复基线分母伪称成功。L2/L3 高风险动作（有业务副作用、不可安全重放）不自动重试。
P4-A 只交付持久挂起和诊断；人工裁决/HITL 在 P6，不为完成演示临时放行高风险调用。
纯读取也可能重复计费，只有登记安全重放及预算策略才可重试。

附加矩阵覆盖 intent 提交后实际发送前、请求在途、无查询协议、回执/usage 缺失、
重复对账、lease 丢失、结果事务提交期间被杀，以及取消与 unknown 的交错。
提交期间被杀必须整事务成功或整事务回滚，无步骤成功但缺结算/事件的中间态。

使用真实 PostgreSQL、独立 worker 进程和**独立持久假供应商**（ADR-0027）：
worker 被杀时供应商和数据库保持运行。同步探针固定窗口，记录 PID、intent/ref、
供应商回执与恢复决策；真实 kill -9 / 平台强制终止，mock 抛异常仅作补充。
不依赖真实付费供应商执行崩溃矩阵，也不把假供应商能力推广为所有供应商的保证。

### D5：P3 协作边界与计量接入前提

1. **工作树隔离**：P4 实现在独立分支（建议 `codex/p4-orchestration`）与 worktree；不互代提交。
2. **契约消费**：不修改 app/rag/、app/facts/、评测脚本和评测库。
   HTTP 使用真实请求结构：非空 `allowed_doc_ids`、`manifest.parser_version`；
   请求范围和版本随 canonical_args 持久化；响应校验 `schema_version=evidence-bundle-v1`。
   契约/传输失败走明确错误；合法不足/冲突/歧义结果保留，不能当 HTTP 故障无限重试。
3. **语义透传**：本 ADR 有效期间，sufficiency、answer_slots 的业务语义均不作路由、重试或计费差异输入。
   保留 retrieval_health/reason_codes/gaps/warnings。P3 校准冻结只触发重评；
   **新的语义编排 ADR 采纳前禁令仍有效**，不能因响应没有 score_uncalibrated 就自行消费。
4. **真实预算是接入前提**：现有 EvidenceBundleModel 没有完整供应商 usage/实际外调账本；
   EmbeddingResult 有聚合 prompt_tokens，但缺失 usage 会落 0，rerank 返回下标/分数，
   内部重试也不能只按一次 /retrieve 请求计量。只消费 HTTP Bundle 不足以证明 token/工具硬预算。
   按 OQ9 已拍板方向，通过 RetrievalDeps.embedding/rerank 注入 P4 预算适配器：逐次真实发送前 reserve、
   保存 usage/回执并限制重试；必要时适配通用客户端计量入口，不改变 RAG 语义，见 OQ9。
   适配器未完成前，内核用持久假供应商/明确无外调步骤验证；真实有费检索接入保持未验收。
5. **环境隔离**：P4 联调目标登记主机/端口/数据库/角色，迁移、运行时 DSN 必须一致；
   禁止缺省回落或指向 P3 任一评测/冻结库。5432/15432 只是常用端口，不能代替数据库身份校验。
   P3/P4 可能共享模型配额、服务配置、缓存及硬件，使用独立配置/限额并避开正式评测窗口。
   核验评测库未变时，使用独立只读角色和登记 manifest 的全部表/schema 指纹，不硬编码「13 表」。

### D6：本 ADR 不包含的阶段能力

P4-B 的步骤并行/join、动态重规划、LangGraph 集成、resume API 和 prompt_templates；
P6 的审批/HITL、P7 的 MCP 工具市场、P8 的前端。
P4-A 保留 unknown 状态和诊断，不表示已交付人工裁决流程。

## 理由

- 线性计划将恢复、外部不确定性与图调度分开验证；有效 owner 唯一不等于不测试竞争。
- PG 业务表为恢复真相；框架 checkpoint 不能覆盖已提交步骤、预算或动作身份。
- 复用 P1 的事件/SSE 先例降低重复实现，新增步骤/账本/对账协议仍须独立验证。
- 动作身份、执行顺序、尝试编号、预留身份各有职责：重试不制造新逻辑动作，实际计费不漏记新发送。
- P4-A 可在校准前建设，真实有费检索必须补计量能力，工程并行不表示零依赖或零资源竞争。

## 备选方案

| 备选 | 为什么没选 |
|---|---|
| 等 P3 全验收才开始 P4-A | 线性内核可独立验证；检索计量/语义依赖分别设接入门 |
| 直接实现双层动态图 | 叠加调度和恢复故障面，违背 ROADMAP 分阶段门 |
| Redis TTL 保存步骤真相 | ADR-0026 已拒绝，不能与 PG 状态/预算组成同一事务 |
| 每次重试新增同 seq 的步骤行 | 与唯一顺序冲突；用同一步骤行 + attempt + 历史事件 |
| 只保存参数 hash | 无法还原请求/复核 hash；保存参数与规范化版本 |
| 仅查 fencing token、不锁父行 | 校验后可能接管；所有写入与接管在同一父行锁串行 |
| 先查余额、调用后再扣 | 并发超支、崩溃漏扣；先 reserve，再可幂等 settle/release |
| prompt/completion/reasoning 恒相加 | 可能重复记账；用版本化供应商协议 |
| 复制 SSE 格式函数 | app/observability/sse.py 已提供格式/脱敏，直接复用 |
| 先建部分索引并承诺常数查询 | 全计划 pending 都进入索引，缺实测收益；先复用唯一约束索引 |
| 原生 PG ENUM | 已统一 VARCHAR+CHECK，沿用 enum_column |
| 提前引入消息队列 | 未证明 run_events 是瓶颈，先用 PG 持久事件 |

## 代价

- 四张表（已包含账本）及同事务事件增加 PG 写入；预留闭合、append-only 权限和参数版本需维护。
- unknown 可能长期挂起并占用预算，不能为自动完成释放未确认预留；生产前需定义人工处置责任。
- 父行锁串行化同一 run 的写入；P4-B 并行收益和锁争用须实测。
- P4-A 事件暂不清理，存储持续增长；生产保留/归档政策见 OQ3。
- 计量适配比调用检索 API 多一层工作，旧客户端自动重试/usage 缺口不能忽略。
- 两线并行仍需资源/提交协调；共享 SSE 查询逻辑变动需验证 P1 回归。

## 触发重新评估的条件

1. run_events 写入出现可复现瓶颈：先评估分区/归档，有证据后才引入其他持久消息系统。
2. P3 校准冻结：另立语义编排 ADR，采纳后才调整 D5 透传边界。
3. 线性内核全门通过且有并行收益：进入 P4-B，补并行恢复/join 与锁争用验证。
4. 供应商幂等/查询/usage 协议变化：升级动作/计量协议，重跑不确定性和预算门。
5. heartbeat 延迟或锁等待使 TTL 不合理：登记新配置版本并重验；长外调应持续续租。
6. 需清理事件：先定义重放范围与过期游标错误/归档读取，不能静默返回被删事件后的子集。

## 验证计划（P4-A）

重复次数、事件数和并发规模唯一来源为 ROADMAP §Phase 4 退出标准；本表补判定口径，不缩小原门。
证据按 ADR-0027 绑定同一候选、环境、配置、manifest 与完整分母。

**执行状态（2026-10-12）**：迁移、恢复状态、同事务事件、lease/fencing、四窗口崩溃、外部不确定性、
原子预算、SSE、HTTP 配置九门已有真库证据——崩溃矩阵 40/40（四窗口各 10 次独立进程 SIGKILL，
恢复后与无崩溃基线同状态同 digest）、三道规模门（50 轮 lease 抢占、1,000 次预算操作、
1,000 事件 20 断点 SSE 重放）、30 例集成测试；证据见 `docs/review/2026-10-12-p4-crash-matrix/`
与 `backend/tests/test_p4_runs_*_integration.py`。token/真实计量与 P3 边界两门待 OQ9 适配器
（行内标注）。下表仍是完整口径，不因部分通过而缩小。

**执行状态（2026-10-13 审查修复后重跑）**：本轮 20 项修复覆盖 worker/预算/恢复路径，
按 ADR-0027「同源候选」要求重跑了两项涉时序门，证据与当前代码同源：

- **崩溃矩阵 40/40 + 4 变体全通过**：四窗口各 10 次独立进程 SIGKILL，恢复后与无崩溃基线
  同状态同 digest（基线 digest `768ed5030c04…`、spent tokens=93、回执 3 张）；
  变体 INTENT_before_send / W3_no_protocol / W3_usage_missing 停在 unknown，
  W3_settle_flushed 整事务回滚后按回执对账成功。证据见
  `docs/review/2026-10-13-p4-crash-matrix/`。
- **三道规模门 3 passed**（116s）：50 轮 lease 抢占、1,000 次预算操作、
  1,000 事件 20 断点 SSE 重放，`backend/tests/test_p4_runs_scale_gates_integration.py`。
- 重跑中抓到一个**探针失效**并已修：`settle_budget` 与 `mark_step_succeeded` 合入同一事务
  （新 `settle_and_succeed`）后，`W3_settle_flushed_before_commit` 注入点只留在仅被测试调用的
  `settle_budget` 里，该变体永远不会触发——表现为"进程正常结束、未被硬杀"的假通过。
  探针已补到生产路径的 flush 之后、commit 之前（见审查报告遗留事项 2）。

| 门 | 必须覆盖的断言 |
|---|---|
| 迁移 | 干净库/开发库副本 upgrade/downgrade 往返、alembic check；revision 合法、VARCHAR+CHECK、FK/唯一性/非空/default；账本/事件只增不改（应用层无 UPDATE/DELETE 路径，角色级禁止见 D2 偏差登记） |
| 恢复状态 | 空计划拒绝且创建失败无残留；参数 hash 重算一致；重试不改 step_seq/动作键、attempt 增加且历史在；终态不回退，unknown 阻断后续 |
| 同事务事件 | 按动作/attempt 重放核对状态和结果；每次迁移有事件；强制回滚三者均回滚；event_seq/max/count 连续一致，不能只对总数 |
| lease/fencing | 首次 NULL lease 可领取；到期竞争唯一胜者；终态不领取；过期 heartbeat 被拒；旧 owner 写步骤/ledger/events 全拒；覆盖校验/接管竞争、锁等待及长外调续租 |
| 四窗口崩溃 | D4 W1～W4 对可查询供应商逐窗口满足原分母；同基线最终状态/digest；在途/无协议/事务中断补充矩阵独立报告 |
| 外部不确定性 | intent 存在无回执时 unknown；可查询先对账不重复副作用；无协议高风险动作不重放；unknown/取消不提前释放预算 |
| 原子预算 | 并发不超上限，多维 reserve 全成或全败；重复 settle/release 不双扣/双退，内容冲突报错；每 ref 的 R-S-L 非负，重放与 snapshot 一致 |
| token/真实计量 | 字段包含关系去重，reserve/release 不伪造拆分；缺 usage 保留预留；内部重试/fallback 逐次受限记账；超预留不能截断或伪称通过。**待 OQ9**：真实有费检索适配器完成前不验收；当前以持久假供应商路径验证（回执缺用量 → unknown、超预留报冲突不截断） |
| SSE | HTTP 断连重放、严格递增；非法/越界游标拒绝；耗尽终态事件才关闭；断连后 session/任务清理。**实现说明（2026-10-12）**：P4-A 的 SSE 直接 PG 轮询、不经 Redis，"Redis 断开降级"条目不适用；worker 唤醒同为 scanner 轮询（ROADMAP 任务里的 Redis Pub/Sub 唤醒未实现，唤醒延迟 ≤ `scanner_poll_s`，引入时机沿用备选方案"消息队列"条的判据） |
| HTTP 配置 | SSE 路径纳入 http.request_timeout_skip_paths；统一错误信封、trace_id、已有 SSE 脱敏；共享辅助变动须过 P1 SSE 回归 |
| P3 边界 | canonical_args 内 allowed_doc_ids/manifest.parser_version 明确；schema 版本拒绝测试；语义仍透传；DSN 身份与只读指纹核验，禁止评测写入。**待 OQ9**：canonical_args 结构已就位；schema 拒绝与 DSN 指纹测试随真实检索接入补齐（D5 边界本身已遵守：未改 app/rag/、app/facts/） |

## 拍板点与已登记决定

2026-10-12 拍板：本 ADR 由「提议」转为「已采纳」。下表为全部拍板结果；
**待定项不自动变成采纳项**，已拍板项自此作为 P4 实现与验收的执行依据。
OQ1 属 P4-B，OQ9 已定方向、细节为真实有费接入前的硬门。

- **OQ1（P4-B 待定，本次维持）**：是否采用 AsyncPostgresSaver。ADR-0026 仅允许作为 PG checkpoint
  序列化实现，未要求必须采用；若采用须登记与业务表的写入事务/版本及恢复优先级。
  2026-10-17 补记：依 ADR-0053，第一版 P4-B 采用原生 PG 进度，不引入 Saver；生产启用门不变。
- **OQ2（2026-10-12 原稿已登记）**：只记 token 数，成本/价格表留 P5。
  保留模型/供应商、时间、计量协议及可用明细，支持后续归因；不改变此决定。
- **OQ3（2026-10-12 拍板）**：P4-A 不删事件/账本，登记增长监控；生产归档阈值、期限及过期游标
  协议在 P4-A 全门通过后、生产化之前另立 ADR 或修订本 ADR 确定；
  在协议落地前，不以未填写的「X 万行」之类数值充当可执行政策。
- **OQ4（2026-10-12 拍板）**：P4-A 保留最小 API `POST /runs`、`GET /runs/{id}`、
  `GET /runs/{id}/events`，用于验证真实 HTTP 断连重放；`resume` 留 P4-B，API 不后移，
  不改 ROADMAP 的 P4-A SSE 退出门。
- **OQ5（2026-10-12 拍板）**：按 D3 预登记 `lease_ttl_s=60`、`heartbeat_interval_s=20`、
  `suspect_after_missed_heartbeats=2`；疑似死亡只告警，接管仅按 PG 中 lease 实际到期。
  参数走 ADR-0004 结构性配置与代码默认值，新版本须重新通过 lease 与崩溃门。
- **OQ6（2026-10-12 原稿已登记）**：detail 用 jsonb，保留 model 和三类复数字段，不提升为列/独立表。
  D2 补充的不同 op 适用性、缺失值和字段包含关系，随本 ADR 采纳生效。
- **OQ7（2026-10-12 拍板）**：P4-A 建 `goal` 列且 CHECK 为 NULL；`goal_lock` 在 P4-B 生效。
- **OQ8（2026-10-12 拍板）**：直接复用 `app/observability/sse.py`，P4-A 不新增重复格式化模块；
  是否额外抽取公共重放查询/游标辅助留在实现方案中决定，若抽取必须过 P1 SSE 回归。
- **OQ9（2026-10-12 拍板方向；细节为真实有费接入前硬门）**：预算适配器方向定为经
  `RetrievalDeps.embedding/rerank` 注入（必要时适配通用客户端计量入口），逐次真实发送前 reserve、
  保存 usage/回执并限制重试；具体 usage 协议、最大用量上界、内部重试拦截与恢复对账，
  须在真实有费检索接入前确认。适配器未确认前，内核以持久假供应商/明确无外调步骤验证，
  真实有费检索接入保持未验收。

### OQ9 实施细化（2026-10-16）

用户确认 [ADR-0054](0054-p4a-metered-retrieval.md) 与配套实施方案，复合检索复用四表：
每次子调用的预留/意图先原子提交，响应/用量/退款/完成事件再原子提交；
父步骤只在所有子调用可确认后原子写 Bundle、成功状态与收敛事件。
子调用已结算而父步骤未完成是合法检查点，恢复重用对应响应，不能重新消费。
未决 intent 即使预留为 0 也阻止成功或取消收敛。

取消发生在子调用之间且费用全部已确认时，可将未完成父步骤封存为 pending，run 终态为 canceled；
保留调用回执和 spent，不虚构父步骤成功、不复活终态。未知调用仍按原规则先对账。
恢复入口必须先核对创建时冻结注册表与能力，远程对账本身也经过计量守卫。

代码交付与验收状态见 [实施记录](../implementation/2026-10-16-p4a-oq9-delivery.md)。
数据库中断后用户要求先完成代码、暂停测试；真实计量与 P3 边界两门尚未关闭，原验收分母不变。

2026-10-17 续接完成 [API 与独立 worker 零模型验收](../implementation/2026-10-17-p4-api-worker-and-full-chain-readiness.md)：
共用配置路径、HTTP 取消意图、SSE 续传、自然租约接管及进程关闭通过；unknown 取消仍保留预留。
这补齐部署接线证据，未替代真实供应商接入、原规模门或最终同候选矩阵；P4-A/OQ9 继续开放。

2026-10-17 [后续修复与验收](../implementation/2026-10-17-p4-cancel-and-live-sse.md)允许有取消意图的挂起工作流
进入领取、对账及纯数据库收敛，无取消意图仍不能绕过审批/版本守卫。未知调用保留预留并阻止终态；
已证明未发送的 W1/W2 按原协议恢复/释放，不能把这类退款误记成未知费用释放。活动 SSE 的
1,000 事件/20 次断线及中途 API 重启已有独立证据，真实供应商门保持。
