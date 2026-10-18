# P4-B 实施方案与 LangGraph 选型比较

- 日期：2026-10-16；后续状态：**用户已授权实施原生方案，代码已落地，验收与生产启用分开判定**。
- 输入版本：`main@8dce8ffd00b4556fb46b493cdd1e258f5f3b391c`，包含当前未提交的 P4-A 复审修复。
- 推荐选择：**现有 PostgreSQL 内核 + 显式双层状态迁移 + asyncio.TaskGroup**。
- 选型比较、实测、代价及需调整的既有约定：[ADR-0053](../adr/0053-p4b-workflow-engine-choice.md)。
- 本文主体保留方案阶段事实与证据；后续代码、依赖、迁移和最终验证见 [实施记录](2026-10-17-p4b-native-delivery.md)。未向共享库应用新迁移。

## 1. 当前代码给出的实施边界

| 当前事实 | 位置 | P4-B 的处理 |
|---|---|---|
| worker 按单一线性游标推进 | `app/runs/worker.py:274`、`repository.py:1402` | 保留进程扫描/续租机制；按 kind 分派线性执行与尽调执行 |
| 任意 running/unknown/failed/denied 阻断整个线性游标 | `app/runs/repository.py` 的 `_blocking_steps` | 不能把该函数直接用于并行；改为按当前计划成员、当前并行组和依赖检查 |
| 任何步骤失败会使整个 run failed | 同文件 `fail_step` | 区分执行失败和业务评估要求修补；后者是成功取得的类型化评估结果 |
| 结算、步骤成功和 run 收敛已同事务 | 同文件 `settle_and_succeed/_converge_run` | 扩展为业务进度也同事务；尽调 run 须等待 final_verify，不能以“当前动作全完成”提前结束 |
| 计划顺序只有唯一的 step_seq，动作身份不含序号 | `app/db/models/runs.py` | step_seq 保持创建序号；另存版本化计划顺序，通过稳定 step_id 引用动作 |
| goal 被 DB 约束为 NULL；HTTP kind 仅 linear_audit | 同模型、`api/schemas/runs.py` | 新增有条件的 due_diligence 契约，兼容旧请求 |
| 注册动作只有假供应商；Action.execute 目前显式依赖 FakeProvider | `app/runs/actions.py` | 抽取统一动作执行边界；实际供应商能力与计量分别适配 |
| LLMClient 的结构化调用用于事实建议，返回文本，含隐藏 fallback | `app/llm/client.py:71` | 不能直接当规划器；规划/重规划需通用且可逐次计量的独立动作 |
| P4-A 真实计量与 P3 边界两门仍开放 | ADR-0034 D5/OQ9 | 作为 B0 的启动门，不将“基础 RAG 交付”当作两门已经关闭 |
| LangGraph、PG Saver、Jinja2 未安装 | 本轮包元数据核对 | 原生方案无需前两项；模板依赖 Jinja2，计量依赖按 OQ9 冻结；不因选型试验更改 uv.lock |

既有 P4-A 成绩保留在 [review.md](../../review.md) 与其证据目录，本轮没有重跑或更新该成绩。

本轮探针另复现一项前置缺口：`reserve(tokens=0)` 后 `settle(tokens=0)` 会在现有聚合路径报
`RUN_4002: settle 找不到对应 reserve`。见 [最终诊断](2026-10-16-p4b-plan-evidence/framework-probe-final.json)
的 `zero_reserve_diagnostic`；B0 必须补回归和修复。纯控制节点不应为了经过执行器而伪造一次工具调用。

## 2. 是否接 LangGraph

结论是**当前先不接入更合适，但保留以后重新评估的条件**。完整三方案比较见 ADR-0053。

| 问题 | 本项目当前结论 |
|---|---|
| 不接框架能否实现双层 Plan/Cursor？ | 可以；固定阶段由显式状态类型和纯路由表示，可变内容在版本化 Plan 中 |
| 不接框架能否并行与 join？ | 可以；单 owner 内用 TaskGroup 执行持久登记的有限成员组，PG 决定结果是否齐全 |
| 不接框架能否恢复？ | 现有动作协议已提供基础；仍须增加外层/内层进度持久化，不能只读动作行猜控制节点 |
| 接 LangGraph 能省哪些工作？ | 图拓扑表达、分支/子图机制及有 Saver 时的框架 checkpoint/interrupt 等 |
| 接框架仍要做哪些工作？ | goal 锁、Plan 修补约束、真实计量、动作身份、fencing、unknown 对账、业务授权和事务协议 |
| 本轮实测证明了什么？ | 三方式、三场景共 9/9 通过；PG 业务 digest 一致，故障后的动作去重仍依赖 PG 守卫 |
| 未证明什么？ | 完整 P4-B、真实 kill/恢复、P6 审批、真实供应商计量，以及任一框架的性能优势 |

原生方案的实现范围是“固定流程的持久状态迁移”，限定每个 run 一个有效 owner。
不会增加任意 DAG 拓扑编辑、跨进程步骤 owner、通用 ready queue 或分布式 worker pool。
若需求演进到这些能力，按 ADR 的触发条件重新选型。

## 3. 目标结构与模块分工

```text
POST /runs
   |
   +-- linear_audit ----> 现有线性执行路径
   |
   +-- due_diligence --> run_init -> ingest_gate -> entity_resolve
                            -> goal_lock -> plan_generation
                            -> cursor_router -> state_executor -> state_evaluate
                                  ^                  |              |
                                  |                  |       pass -> cursor_advance
                                  |                  |       repair -> plan_replan
                                  +------------------+--------------+
                            -> final_verify -> report_generation -> 收敛

state_executor:
  skill_screening -> step_plan -> step_cursor_router
                            -> [step_executor A || step_executor B]
                            -> step_evaluate -> step_retry / step_merge

所有持久完成边界:
  锁 runs -> 校验 lease/fencing/计划版本 -> 写动作/业务进度/账本/事件 -> 同事务提交
  外部调用只发生在预留和 intent 提交之后，不持数据库事务
```

每次执行一个持久节点或一个有界并行组，提交后重新加载进度，再决定下一节点。
进程内有循环，但循环本身不保存唯一 cursor；崩溃后不依赖 Python 调用栈恢复。

| 模块 | 负责的边界 | 不应散落给节点的细节 |
|---|---|---|
| `app/runs/worker.py` | 领取 run、续租、失权停止发送、按 kind 分派 | 各节点不自己启动心跳或抢 lease |
| 新增 `app/runs/executor.py` | 复用现有单动作执行、预留/intent/结算/对账协议 | 节点不手写 reserve/settle，也不直接调用模型 SDK |
| 新增 `app/workflow/domain.py` | Goal、Plan、State/Step、纯路由、修补校验、确定性合并 | 不含数据库或网络 IO |
| 新增 `app/workflow/engine.py` | 外层/内层节点推进、有限并行组执行 | 不实现通用图调度平台 |
| 新增 `app/workflow/repository.py` | 计划版本、进度、goal 锁及业务迁移的原子持久化 | 不允许调用方分两次 commit 完成一个逻辑迁移 |
| 新增 `app/workflow/nodes.py` | 各固定节点的输入/输出契约 | P4 使用确定性假业务能力；实际财务分析留 P5 |
| 新增 `app/prompts/registry.py` | 模板登记、严格渲染、版本冻结 | 恢复时不重新读取 active 模板 |

只拆出有明确职责的模块。复用仓库层锁内原语，避免复制一套预算或创建多个仅转发的服务层。

## 4. 数据模型与不变量

保留现有四表，拟新增以下业务表；细节在 B1 迁移设计中冻结。

| 表/变更 | 关键字段与用途 |
|---|---|
| `runs` 扩展 | `goal_locked_at`、`goal_sha256`；按 kind 校验 goal；冻结 engine/schema/policy 版本 |
| `run_workflows` | run_id 唯一、当前外层 phase、当前 state_id、active_plan_revision、version、block_reason、终止原因 |
| `run_plan_revisions` | `(run_id, revision)`、parent_revision、完整规范化计划/成员引用、patch_hash、replan_action_id；只增不改 |
| `run_states` | 稳定 State 实例 ID、State 类型、内层 phase、当前 group_id、评估结果、merge 引用；所属 run 的复合 FK |
| `prompt_templates` | `(template_id, version)`、不可变 content/content_hash、variables、active；同模板最多一个 active |

1. **Goal-Stable**：锁定的主体、期间、peer set、文档范围及 manifest 共同进入 goal hash。
   应用层使用深度只读模型；DB trigger 拒绝所有已锁 goal、锁时间/hash 的改写，覆盖直接 SQL、重规划和恢复写。
   需要改变目标时创建新 run。
2. **Plan-Mutable**：计划中的有序成员是稳定 ID 引用。新计划只在当前 cursor 后插入修补任务，
   已完成及在途动作的 ID、参数、顺序和输出不变。step_seq 不重编号。
3. **Cursor 单一来源**：外层 phase/current_state_id 与内层 phase/group_id 持久保存；
   展示用 cursor/step_cursor 从当前计划和这些稳定 ID 推导，禁止再维护另一套可独立前移的索引。
4. **未执行成员退役**：通过新计划版本移出，保留旧动作行和历史；在途/unknown/有未结预留的动作禁止移出。
   尽调收敛按当前有效成员与控制阶段判断，同时检查全 run 的未结预留。
5. **业务失败与执行失败**：`state_evaluate` 得到 `repair_needed` 是已完成的评估，
   不调用现有 `fail_step()`；不可恢复的执行错误仍按协议终结。
6. **推进原子性**：规划动作的结算/结果、新计划版本、进度和事件在同一事务提交。
   普通动作结果与其必要的业务进度同事务；不能先调用现有会收敛 run 的入口，再单独补写计划。
7. **冻结恢复版本**：图/引擎版本、模板版本和内容 hash、模型与计量协议、允许动作、manifest、
   lease 和预算策略随 run 固定；旧版本不可执行时明确挂起，不能用新版本悄悄续跑。

创建 due_diligence 时同事务生成内部 bootstrap 动作及 workflow 行，保留“创建失败无残留”的规则。
linear_audit 的非空计划及默认 kind 行为保持。迁移降级检测到尽调数据时拒绝静默丢弃；运行回退先关闭新建入口。

## 5. 四个关键运行协议

### 5.1 重规划

- 规划输出只允许注册 State/动作，校验有限步数、参数、依赖无环、文档范围和预算。
- `plan_replan` 先预留 replans=1 及所需 token/工具预算，再调用已登记动作。
  无效计划也已经发生调用，不能退还实际消耗或无限重新生成。
- 新动作 ID 在提案提交时固定；用计划修订动作的稳定身份去重，崩溃重放不另建一版相同计划。
- 同事务记录原 State 的修补结论、插入的计划版本与下一阶段。插入后推进到修补任务，不能反复评估原 State。
- 按业务进展键（如 rule_code + target）判重；无进展直接停止，重规划上限沿用架构的最多 2 次。
- 同请求的网络重试保持原动作键；修正 prompt/参数后形成新请求，必须创建新动作身份。

### 5.2 并行与 join

- 首版仅单 owner 内并行；建议默认并发 2，作为待冻结配置，不视作已有性能结论。
- 先持久化 group_id、plan_revision 和完整 expected_member_ids，再创建 TaskGroup。
- 同一个 step_id 的 pending→running 在父行锁下领取；重复调度不得再次发送。
- 某成员失败时取消并等待其他任务收尾。已经有 intent 的动作按可能发送处理，不能因协程取消就退还预算。
- join 检查当前版本的精确成员集合；缺失、重复结果冲突或 unknown 阻断。合并按稳定身份排序去重，
  同身份不同内容显式报错，禁止依赖协程完成顺序覆盖结果。
- join 的完成记录/结果和 cursor 推进同事务；用 group_id 和 version 防止重复 join。
- 有未收敛并行组时不得重规划、切换成员或推进到依赖它的 State。

### 5.3 恢复、挂起与 resume API

- 进程恢复先按冻结 TTL 领取 lease，执行既有 W1/W2/W3 对账，再读取 workflow/state/plan 的已提交进度。
- 已成功动作跳过，running 的处置以 intent/账本/回执为准；unknown 保留预算并阻断依赖路径。
- `POST /runs/{id}/resume` 接受请求去重 ID 和预期进度版本；不能接受替换 goal、计划或任意 checkpoint state。
- 有有效 owner、终态或进度版本冲突返回 409；重复的同一恢复请求返回原接受结果。
  API 记录恢复意图，实际执行仍由 worker 的 lease CAS 决定，不通过 HTTP 强抢租约。
- 挂起原因单独持久化并在 GET/SSE 展示。等待审批的 run 不被 scanner 自动放行；unknown 可按既有协议尝试对账。
- P4-B 的 `approval_suspend` 用受控假审批源覆盖协议。公开 resume 不能用一个 `approved=true` 放行；
  P6 的真实审批凭证、权限与审计不在本轮交付范围。

### 5.4 预算与模型调用

- 共用现有三维账本，逐次真实发送前预留；模型内部 fallback/重试每次分别受限并记账。
- 对实际供应商缺 usage、无法给上界或查询协议不明确的动作，保持未验收/unknown，不能以默认 0 宣称通过。
- 预算拒绝后持久化停止消耗标记，后续 dispatch_intent 在同一父锁内检查该标记。
  此前已授权在途调用仍须按真实用量结算；不能承诺撤销已经发出的请求。
- replans=0 表示禁止重规划；进入需要重规划但无预算的分支时停止新消耗，不能把该初值解释为所有正常动作均禁止。
- 预算耗尽允许生成无外调的执行摘要与缺口说明。本版保留 failed + budget_exhausted 原因，
  不把未完成分析包装成财务结论通过；P5 再定义业务降级报告。

## 6. 模板、P3 接入及事件

模板使用 Jinja2 严格变量校验；`template_id + version + content_hash` 在创建 run 时冻结。
后续激活新模板只影响新 run。渲染后的 prompt hash、模型参数及输出 schema 参与动作请求身份。
用户文档只作为变量数据，不进行二次模板执行。过去 State 的完整证据不反复塞入后续 prompt，保留引用和摘要。

P3 接入使用真实请求契约和 manifest；保持 EvidenceBundle 原有字段与状态。
按 ADR-0034，sufficiency/answer_slots 继续不作为自动路由、重试或收费决策输入；
P4-B 的修补演示使用类型化假业务评估。消费真实检索语义需另立并采纳语义编排 ADR。

SSE 沿用 run_events 和 Last-Event-ID。提交后 Redis publish 可作为尽力唤醒，失败留诊断并由 PG 轮询补齐；
不新增第二套持久事件真相。若首版继续只轮询，须在采纳阶段登记与 ROADMAP 的通知任务偏差。

## 7. 分阶段实施与退出条件

以下是依赖顺序，不是用户已授权实现或提交的承诺。每阶段交付应能独立回退。

| 阶段 | 实施内容与主要文件 | 退出条件 |
|---|---|---|
| B0：前置关闭与选型采纳 | 固化当前 P4 复审候选；修复零额预留/结算；完成 OQ9 计量和 P3 接入边界；采纳 ADR-0053 并同步路线图 | P4-A 全门实测通过；新候选无新增质量错误；LangGraph 去留已明确 |
| B1：持久模型与纯函数 | workflow/plan/state/template 模型、迁移、domain 类型和路由；goal DB 写保护 | 迁移往返与漂移检查通过；锁定目标所有写路径拒绝；计划修补、退役/在途限制和版本冲突回归通过 |
| B2：抽取执行边界并串行跑通 | runs/executor、按 kind 分派、workflow 原子提交、固定外层及 Executor 子流程 | linear_audit 契约无回退；pass 路径和业务评估失败可解释；动作完成不会使尽调提前终态 |
| B3：重规划与模板 | 规划动作、严格模板与冻结版本、补丁插入、replans 账本 | fail→replan 有界终止；重复提案不重复插入/扣费；无进展及预算不足停止 |
| B4：有限并行与 join | 组成员持久化、TaskGroup、确定性合并、失权/取消收尾 | 成员不重复发送；部分完成可恢复；unknown 不被绕过；join 只提交一次 |
| B5：恢复与挂起接口 | resume 去重/版本检查、GET/SSE 进度、受控 approval_suspend、提交后通知 | 有效 lease/终态/伪造审批被拒；断线重放正确；假审批恢复不重复已有副作用 |
| B6：完整验收与交付 | 同源候选、假供应商独立进程、崩溃矩阵、质量门、操作说明 | 下表各门独立报告，不拼接不同候选成绩；未验收项明确保留 |

B0 关闭之前可继续方案、纯契约设计和隔离选型试验，不启用生产的并行或重规划。
用户后续明确授权先完成 P4-B 代码，实施范围据此扩展到受控开发环境；默认关闭及生产启用门继续保留，不将代码推进等同于 B0 通过。
本次零付费试验不自动授权后续真实付费计量试验；若关闭 OQ9 需要外调，先列清单价、次数和费用上限。
不将路线图原“2 周”直接视为当前剩余工作的保证工期；B0 完成并冻结范围后再估算。

## 8. 验收清单

| 门 | 必测断言 |
|---|---|
| 五条核心路径 | pass、fail→replan、budget_exhausted、checkpoint_resume、approval_suspend；每条包含正常和失败变体；checkpoint_resume 在原生方案中指 PG 业务断点恢复 |
| Goal-Stable | 应用写、直接 SQL、重规划写和恢复写都不能改变锁定目标/hash/锁标记 |
| Plan-Mutable | 插入发生在当前 cursor 之后；已完成成员身份、参数、顺序与结果 digest 保持；在途成员禁止退役 |
| 预算收敛 | token/tool_calls/replans 各自耗尽均停止新发送授权；缺 usage、超预留、重试/fallback 分次记账及零额边界 |
| 原子迁移 | 动作/计划/游标/账本/事件在事务中故障时整组回滚；不存在结算已提交但修补计划丢失的状态 |
| 身份与 ownership | 同一稳定动作不被两个 worker 同时发送；旧 fencing 拒绝所有写入；不承诺外部 exactly-once |
| 并行恢复 | 部分成员提交、join 提交前/后、重规划事务中终止；保留 PID、ref、恢复决定、成员集合与最终 digest |
| P4-A 回归 | 原四窗口各 10 次真实强制终止、50 轮 lease、1,000 次预算、1,000 事件/20 断点均保持原门 |
| HTTP/兼容 | 旧请求省略 kind 仍为 linear_audit；resume 去重/409；假审批不可从公开字段放行；P1 SSE 相关回归 |

新增并行/重规划终止场景的重复分母须在 B1 固定并写入验收 manifest，不能跑完再选择最好结果。
框架选型探针的 9/9 不计入这些正式退出门。

## 9. 本轮证据与复跑

- [最终三方式实测与零额诊断](2026-10-16-p4b-plan-evidence/framework-probe-final.json)。
- [Windows 异步驱动原始失败](2026-10-16-p4b-plan-evidence/psycopg-windows-event-loop.txt)。
- [隔离依赖版本清单](2026-10-16-p4b-plan-evidence/probe-requirements.txt)。
- [本轮源码指纹及环境检查](2026-10-16-p4b-plan-evidence/source-inventory.json)。
- [探针源文件](../../scripts/p4b_framework_probe.py)。

本轮 Ruff lint 全范围通过，[格式检查](2026-10-16-p4b-plan-evidence/ruff-format.txt) 为 556 文件通过；
见 [lint 输出](2026-10-16-p4b-plan-evidence/ruff-check.txt)。本轮业务源码指纹保持，不重复运行整套业务回归。

在仓库根使用当前后端解释器，依赖只安装到被忽略的隔离目录；输出路径必须使用新文件名：

```powershell
uv --cache-dir backend/var/p4b-framework-probe/uv-cache pip install `
  --python backend/.venv/Scripts/python.exe --target backend/var/p4b-framework-probe/packages `
  --link-mode copy -r docs/implementation/2026-10-16-p4b-plan-evidence/probe-requirements.txt
& backend/.venv/Scripts/python.exe scripts/p4b_framework_probe.py `
  --packages backend/var/p4b-framework-probe/packages --output backend/var/p4b-framework-rerun.json
```

本次没有改动 P4-A 复审代码、pyproject/uv.lock、P3 业务、ROADMAP 或已采纳 ADR 的决定。
新的 ADR 与本方案待评审；采纳前保持现有执行范围。

## 10. 后续修复补记（2026-10-16）

上文选型时复现的零额预留缺陷已在后续修复中解决，原始诊断快照保持不变。
新增真库回归 13/13、P4 单测 113/113、完整集成 75/75、四窗口 40/40 与变体 4/4 均通过；
原选型探针复跑 9/9，零额诊断已不再复现。
见 [review.md 的 F-11 与本次证据](../../review.md)。
B0 的零额修复项已完成，OQ9 两项验收、选型采纳与候选冻结仍需完成。

## 11. P4-A 前置实施方案补记（2026-10-16）

B0 中 OQ9 的真实计量与 P3 契约/隔离工作已拆成独立的
[P4-A 收尾实施方案](2026-10-16-p4a-oq9-implementation-plan.md)，按 A0～A5 推进；
发送入口与复合调用恢复的细化见 [ADR-0054 提议](../adr/0054-p4a-metered-retrieval.md)。
方案补齐不改变两门开放状态，也不代表 P4-B 已获得启动验收结论。
