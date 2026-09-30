# ADR-0026：PostgreSQL 作为工作流恢复真相

- 日期：2026-09-29
- 状态：已采纳（规划约束，P4 实现时生效）
- 关联阶段：P4、P6、P7

## 背景

原设计把图级 checkpoint 放 PostgreSQL、步骤级 checkpoint 放 Redis（24 小时 TTL），同时用
`run_steps` 和工具调用幂等键补恢复。该方案存在两套恢复真相：Redis 过期、淘汰或故障后，一部分已完成
步骤会消失；状态更新与 SSE 发布不在同一事务，客户端会漏事件；`run_id + step_id + seq` 在重规划或
重试时不一定稳定；本地唯一索引也无法覆盖“外部系统已成功、本地提交前崩溃”的不确定窗口。
预算若先检查、外调后再扣，并行 worker 还会共同超支。单独的 hash chain 只能发现链内修改，无法发现
整链替换或尾部截断。

## 决策

1. PostgreSQL 是 `runs`、`run_steps`、checkpoint、`run_events`、预算账本和工具状态的唯一持久真相。
   Redis 只做可丢缓存、Pub/Sub 唤醒和跨实例通知。
2. 状态迁移与 `run_events` 在同一事务写入。SSE 以单调 `event_id` 支持 `Last-Event-ID` 重放，Redis
   通知丢失时轮询/重连仍可从 PostgreSQL 补齐。
3. P4 先实现线性单 worker 内核和四个 `kill -9` 窗口测试，再启用并行。worker 用 lease + fencing
   token 领取步骤，过期后通过 CAS 接管，旧 worker 不能覆盖新结果。
4. 外部动作身份为 `run_id + logical_step_id + operation + sha256(canonical_args)`；展示序号不参与身份。
   工具状态为 `pending/running/succeeded/failed/unknown/denied`。供应商支持时透传同一幂等键并保存回执；
   本地处于 `unknown` 时先查询/对账，无法确认的高风险动作进入 HITL，禁止盲目重试。
5. 预算采用 append-only `budget_ledger`。消耗动作前原子 reserve，结束后按真实 token/费用 settle，未用
   部分 release；unknown 保留预留直到对账。`runs` 上余额是可重建快照。
6. 审计表由应用角色 append-only 写入，链头用行锁/CAS 串行推进，并周期性签名后锚定到独立介质。
   对外只承诺“篡改可检测”，不宣称记录不可篡改或外部动作 exactly-once。

## 备选方案

- Redis 步骤 checkpoint + TTL：低延迟，但会丢唯一恢复状态且无法与 PG 事务提交，拒绝。
- 只使用 LangGraph saver：能保存图 state，却不能替代业务步骤、预算、事件和外部动作对账，拒绝作为
  完整恢复协议；允许作为 PostgreSQL checkpoint 的序列化实现。
- 一开始实现并行 DAG：会同时引入调度、部分完成、lease 与 join 语义，故障面过大；延后到线性恢复
  通过后。
- 以唯一幂等键宣称 exactly-once：本地数据库无法与任意外部供应商组成原子事务，拒绝该承诺。
- 仅用 append-only 或仅 hash chain：前者依赖权限，后者无法发现整链替换/截断；采用权限 + 链 + 外锚。

## 代价

PostgreSQL 写入量增加，SSE 需要事件保留与清理策略；lease/fencing、unknown 对账和预算账本比单个
checkpoint 表复杂。外部锚定还需要签名密钥轮换与独立存储。换来的收益是恢复语义只有一个真相，
并且每个崩溃窗口都有可测试、可解释的状态。

## 重新评估条件

- `run_events` 写入成为数据库瓶颈时，先做分区/归档；只有有压测证据后才引入独立持久消息系统。
- 所有目标供应商都提供可靠幂等查询协议时，可自动化更多 unknown 对账，但状态仍保留。
- 线性恢复测试稳定且确有并行收益时，才实现并行步骤与 join。

## 验证计划

P4 必须在真实 PostgreSQL 上覆盖：并发预算 reserve、lease 竞争、fencing 拒绝旧 worker、SSE 断线重放，
以及外调前/后与本地提交前/后的崩溃注入。P6 再覆盖供应商有/无幂等键、unknown 对账和 HITL。
