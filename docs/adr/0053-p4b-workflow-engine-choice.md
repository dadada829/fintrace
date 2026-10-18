# ADR-0053：P4-B 编排方式比较与原生内核扩展

- 日期：2026-10-16（Asia/Shanghai）
- 状态：**已采纳用于代码实现**。2026-10-16 用户继续授权“P4-A 写完就写 P4-B”，按已提出的原生方案实施；生产启用仍待两阶段接入门验收。
- 范围：P4-B 的双层 Plan/Cursor、受控并行、重规划与恢复接口。
- 配套：[实施方案](../implementation/2026-10-16-p4b-implementation-plan.md)。

## 背景

当前 `main@8dce8ff` 加本轮未提交的 P4 复审修复，已经具备 PostgreSQL 四表、动作身份、
lease/fencing、原子预算、持久事件、恢复对账和 SSE。LangGraph 尚未安装。
这些协议对本项目的业务约束是必要的，接入图框架后仍然需要保留。

[ADR-0010](0010-dynamic-dag-plan-cursor.md) 选择了 LangGraph；
[ADR-0026](0026-durable-workflow-semantics.md) 后来确定 PostgreSQL 是恢复真相；
[ADR-0034](0034-p4-orchestration-kernel.md) 以线性内核先行，并将 Saver 选型留作 OQ1。
这使“固定图 + 可变 Plan”与“必须使用特定框架”有了重新比较的空间。

P4-A 的 OQ9 真实计量与 P3 边界两门仍开放。方案研究不改变“P4-A 全门通过后启用 P4-B”的约束。

## 决策

**P4-B 第一版沿用现有 PG 内核，用 Python 显式状态迁移和 `asyncio.TaskGroup` 完成双层执行，暂不接入 LangGraph。**

限定支持固定外层节点、版本化 State/Step 列表、单 run 单一有效 owner、有限并行组和确定性 join。
每个节点的完成都落独立事务边界；路由循环每次重新读取 PG 的已提交进度。
不建设任意图拓扑调度器、分布式任务队列、跨进程步骤调度或通用工作流平台。

保留 `run_steps` 的动作身份及 `step_seq`；新增版本化计划和外层/内层进度持久化。
计划顺序通过成员引用表达，重规划不重编号已完成动作。框架选择不改变预算和不确定性契约。

## 比较与实测

| 方面 | A：现有内核 + asyncio（推荐） | B：LangGraph 图编排，PG 自管恢复 | C：LangGraph + AsyncPostgresSaver |
|---|---|---|---|
| 固定节点、分支、并行 | 显式迁移 + TaskGroup，需维护小型路由表 | 框架直接表达拓扑、分支、reducer | 同 B |
| 动作去重、预算、unknown、fencing | 继续复用现有实现 | 仍须保留现有实现 | 仍须保留现有实现 |
| 业务结果与进度同事务 | 可在现有 PG 事务内扩展 | 业务进度仍需自管 | 默认 Saver 与现有 SQLAlchemy 业务提交分别执行，需补一致性协议 |
| 审批挂起与恢复 | 需要持久挂起原因及恢复协议 | 不使用 Saver 时不能直接取得持久 interrupt 能力 | 原生 interrupt 可用，但业务授权、lease 和未知花费仍归项目负责 |
| 可视化与框架工具 | 现有事件/SSE；拓扑展示需后续补 | 有图表达与生态收益 | 另有 checkpoint 历史、框架恢复能力 |
| 运维与兼容 | 现有 Python/asyncpg 路径 | 引入框架及其依赖，仍维护业务恢复入口 | 再增加 Saver 表、psycopg 连接生命周期、checkpoint 版本/恢复优先级 |
| 适合的规模 | 当前受限的双层流程与少量并行组 | 分支复杂到显式迁移难维护，但仍坚持业务恢复独立时 | 框架级中断、历史回放和复杂子图已成为明确产品需求时 |

本轮在随机隔离 schema 内共用现有 `create_run/start_step/reserve_budget/record_dispatch_intent/settle_and_succeed`，
比较顺序执行、双分支 join、PG 提交后节点返回前故障三类场景。
**3 种方式 × 3 类场景，9/9 通过；各场景三种方式的 PG 业务结果 digest 一致。**
每例都是 3 次持久假供应商调用，tokens=6、tool_calls=3，无重复外发；新增真实模型调用 0。

故障场景中，A 从 PG 已完成步骤之后继续；B/C 的节点 a 都进入了 2 次，外部动作仍只执行 1 次，
去重来自共享的 PG 守卫。这证明默认接入 Saver 后，该守卫仍然不可省略；不说明 LangGraph 无法正确恢复。
并行场景使用双成员屏障确认重叠，并在两项 PG 成功后才执行 join。

试验版本：LangGraph 1.2.15、checkpoint-postgres 3.2.0、checkpoint 4.3.0、psycopg 3.3.6。
隔离解析得到 43 个发行包，其中 23 个在项目环境未安装、5 个与项目已有版本不同。
**这些是隔离解析结果，不代表项目必须新增全部 43 个包或必须升级这 5 个包。**
项目 `pyproject.toml`、`uv.lock` 与实际依赖环境保持原样。

Windows 上 Psycopg 异步连接在默认 ProactorEventLoop 下拒绝运行，隔离探针切换为 SelectorEventLoop 后完成。
接入方案 C 时须实际解决与应用启动方式的兼容，不能只添加依赖。

完整数据、版本及限制见 [framework-probe-final.json](../implementation/2026-10-16-p4b-plan-evidence/framework-probe-final.json)，
复跑入口见 [p4b_framework_probe.py](../../scripts/p4b_framework_probe.py)。
本轮为 Windows/Python 3.13.12 单次概念验证；不据单次耗时排名性能。
它未实现完整 P4-B，也未替代进程强制终止、审批、计量或业务正确性验收。

## 理由

1. 当前最难的部分是跨动作、计划进度、预算与事件的原子协议；现有内核已经承担这部分。
2. 双层固定流程加有限并行组的范围，允许用明确的状态类型和小型迁移表表达，暂未证明需要通用图运行时。
3. 引入 B 会保留大部分自管恢复代码，同时增加框架映射；引入 C 还需处理两种持久表示的关联和失权写入。
4. A 仍需实现计划版本、goal 锁、join 和 resume；这些也无法由 B/C 自动满足本项目的业务契约。
5. P6/P7 对复杂 interrupt、子图与集成生态的实际需求出现后，重新评估的依据会更充分。

这是基于当前规模与代码的工程判断，不是“LangGraph 一般不适用”的结论。

## 备选方案

| 方案 | 本轮未选的理由 |
|---|---|
| B：只接 LangGraph 图编排 | 能改善拓扑表达，但持久恢复仍自管；当前未见足够收益抵消依赖和映射成本 |
| C：LangGraph + PG Saver | 需要框架中断/历史能力时有价值；当前增加持久表示、Windows 驱动适配及恢复版本治理 |
| 自定义 LangGraph Saver 与业务表同事务 | 要维护框架序列化协议及调用时序，复杂度较高；先证明现成框架收益再评估 |
| Temporal 等其他运行时 | 会引入新的运行平台和运维面；本轮没有足够证据支持扩张 |
| 继续仅交付 P4-A | 可暂缓实现，但不能交付目标锁、计划修补和双层执行等 P4-B 需求 |

## 代价

- 需要自行维护显式迁移与恢复测试，无法直接获得 LangGraph 的可视拓扑、时间回放或原生 interrupt。
- 将来迁移图框架仍需适配，但业务状态、动作执行与持久协议应能独立保留。
- 新增业务进度/计划表和模板表；两种框架方案也需要其中的业务约束。
- 技术栈将与既有路线图的 LangGraph 选择产生偏差，采纳后必须同步文档，不沿用框架已交付的表述。

## 采纳后需同步的约定

- ADR-0010：保留固定节点、Plan/Cursor 和两层执行主张，修订 LangGraph 的强制选型；引用 ADR-0026 替代旧 Redis checkpoint 和序号幂等键描述。
- ADR-0034 D1/OQ1：登记 P4-B 第一版采用原生执行、暂不引入 Saver。
- ROADMAP：技术栈、P4 标题/任务和“不得自研调度器”的边界改为受限状态迁移；业务能力及退出门保持。
- ARCHITECTURE：框架接线示意与实际实现对齐；不改变 PG 唯一恢复真相、目标只读和动作身份原则。

方案编写时仅提出上述修订；代码实施后已将当前选择同步到相关架构与路线图，历史选型证据保留。

## 实施补记（2026-10-17）

原生执行、目标锁、计划修订、严格模板、有限并行与 join、恢复及受控假审批已写入代码，
详见 [代码交付记录](../implementation/2026-10-17-p4b-native-delivery.md)。
本版只轮询 PG 持久事件，Redis Pub/Sub 唤醒暂缓；SSE 重放仍只依赖 PG。
正式供应商计量与实际 P3 保护库审计继续作为启用门，未被假业务或进程矩阵替代。

## 触发重新评估的条件

- 显式迁移开始大量重复分支/子图，修改一个流程需要同步多个路由，维护成本有实际记录。
- 产品确实需要跨子图多点中断、框架历史回放或成熟可视调试，并有可交付的使用场景。
- P6/P7 接入使现有单 owner、有限并行组模型不再满足需求。
- 同源样例显示 LangGraph 能减少维护代码/故障面，且 PG 对账、fencing、原子预算和崩溃矩阵全部通过。

重新评估时先做边界适配试验，不因框架流行度或单次微基准更快就替换内核。

## 外部依据

- [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)：checkpoint 在 super-step 边界，另有 task pending writes；sync 是框架持久化时序。
- [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)：原生分支、Send 与 reducer 能力。
- [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)：恢复会从节点开头重新执行，副作用仍需幂等安排。
- [Postgres Saver 项目说明](https://pypi.org/project/langgraph-checkpoint-postgres/)：独立包、psycopg 与 setup/连接要求。

上述资料支持框架行为；“当前先选 A”是本项目的设计推论。

2026-10-17 [续接验证](../implementation/2026-10-17-p4-api-worker-and-full-chain-readiness.md)再次通过隔离
P4-A→B 迁移往返及保护；进程接线本轮仅验收 A 的事实路径，B 五条路径最终验收继续按交接顺序
等待 A 真实接入闭合。本记录不改变 PostgreSQL + asyncio TaskGroup 决策，也不代表真实财务业务已验收。

2026-10-17 [后续验收](../implementation/2026-10-17-p4-cancel-and-live-sse.md)修复审批、引擎版本不可用及
注册表不可用导致的挂起取消停滞。取消不执行新业务，也不将公开 resume 当作审批；unknown 和
未结预留继续阻止终态。修复后 B 的 20 次自然租约终止矩阵通过，仍为受控假业务，不改变生产启用门。
