# ADR-0010：动态 DAG = 固定图 + Plan 列表 + Cursor 指针

- **状态**：已采纳（设计定稿，P4 实现）
- **日期**：2026-09-17
- **关联阶段**：P4
- **相关代码**：`app/workflow/dd/`（待实现）
- **后续修订（2026-10-17）**：[ADR-0053](0053-p4b-workflow-engine-choice.md) 已采纳原生 PG＋asyncio 固定流程；双层 Plan/Cursor 原则保留，本文件中强制使用 LangGraph、Redis checkpoint 或序号幂等键的历史实现描述以 ADR-0026/0053 为准。当前模块为 `app/workflow/`。
- **借鉴来源**：`reference/Luna-AI/backend/ai-service/app/workflow/dag/engine.py`

## 背景

尽调任务是长程多步执行（8 个 State，每个 State 内含多个 Step），
且需要支持：断点恢复、实时进度展示、单步重试、单步审批挂起。

如果按最直觉的写法 —— 在一个 LangGraph 节点内部用循环跑完整个 Plan ——
会失去上述全部能力。

## 决策

采用双层结构：

```
动态 DAG = 固定 Graph（节点集合不变） + Plan（State 列表，可重规划） + Cursor（执行指针）
其中每个 State 的执行 = 固定子图 + Step 列表 + StepCursor
```

即：**把可变部分放进 state，把固定部分放进图。**

外层主图的节点集合是固定的（`run_init` / `goal_lock` / `plan_generation` /
`cursor_router` / `state_executor` / `state_evaluate` / `plan_replan` /
`cursor_advance` / `final_verify` / `report_generation`），
真正变化的是 state 里的 `plan` 列表与 `cursor` 整数。

## 理由

**核心洞察**：LangGraph 的 checkpoint 只在**节点边界**保存。因此

- 反面模式：整个 Plan 在一个节点内循环执行 → 该节点是**一次不可分割的调用** →
  崩在这里就全部重来；无法展示"当前第几步"；无法对单步做重试或审批挂起
- 正确模式：每一步都是**真实的节点调用** → **断点恢复能力是免费获得的**，
  不需要自己实现整个运行时的序列化

这一点同时解决四个需求：断点恢复、进度可视化、单步重试、单步审批。

### 配套机制

| 机制 | 作用 |
|---|---|
| 路由函数纯函数化 | `route_by_cursor` / `route_by_step_cursor` / `route_by_eval` 不碰 IO，可独立单测 → 状态机 bug 大幅减少 |
| 三维预算（token / 工具调用 / 重规划次数） | 自愈能力必须有成本上限，否则"能重规划"会变成烧钱循环 |
| Goal-Stable | `goal_lock` 之后 `goal` 字段只读（state 层写保护断言），防止长程任务目标漂移 |
| Plan-Mutable | 重规划只**在 Cursor 之后插入**修补步骤，不重排已完成步骤 |
| 幂等键 | `run_id:state_id:step_id:seq`，保证恢复重放时副作用不重复执行 |
| 双层 checkpoint | 图级（LangGraph `AsyncPostgresSaver`）+ 步骤级（Redis，覆盖并行步骤场景） |

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 单节点内循环跑完 Plan | 失去 checkpoint / 进度 / 单步重试 / 单步审批（见上） |
| 按 Plan 动态构建整张图（每个 State 一个节点，运行时 add_node） | 图拓扑随任务变化 → 图不可静态测试、不可复现；且 checkpoint 与图结构强耦合，重规划要改图 |
| 不用 LangGraph，自己写调度器 | 要自己实现 checkpoint / 中断恢复 / 状态持久化，且失去 LangGraph 的生态（如 HITL interrupt） |
| 多 Agent 协作（Planner/Executor/Critic） | 单人项目下多 Agent 的上下文治理成本会吞掉全部工期（Luna-AI 自身也未完成该阶段）。用 LangGraph 并行分支即可获得并行度 |

## 代价

- state 结构比"一把梭"复杂：需要显式维护 `plan` / `cursor` / `steps` / `step_cursor`
- 需要纪律：路由函数必须保持纯函数，否则单测价值丧失
- 调试时需要理解"图 + 数据"两层，上手门槛高于普通 LangGraph 用法
- 锁 LangGraph 版本：图构建集中在 `graph_factory.py`，节点实现与图拓扑解耦，降低升级影响面

## 实测验证（P4 待补）

五条路径单测：`pass` / `fail→replan` / `budget_exhausted` / `checkpoint_resume` /
`approval_suspend`；以及"并行步骤场景下 `kill -9` 后恢复且不重复执行副作用"的集成测试。
