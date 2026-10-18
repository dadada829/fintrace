# P4-B 原生持久流程代码交付

- 日期：2026-10-17；任务及证据目录沿用启动日 2026-10-16。
- 授权：用户要求继续编写 P4-A，完成后编写 P4-B；数据库恢复后再次授权测试。
- 实现：采纳 [ADR-0053](../adr/0053-p4b-workflow-engine-choice.md) 的 PostgreSQL＋asyncio 方案。
- 状态：受控假业务代码已落地，默认关闭；正式供应商与实际 P3 保护库两项接入验收仍开放。
- 最终同候选验证：[机器汇总](../review/2026-10-16-p4ab-evidence/summary.json)、[review.md](../../review.md)。未 commit、未 push。
- 后续接入准备：[供应商与 P3 只读入口核查](2026-10-17-p4-supplier-and-p3-readiness.md)；已找到并实测四个公开只读入口，正式两门仍开放。

## 代码与行为

| 部分 | 位置 | 实现 |
|---|---|---|
| 目标与计划契约 | `app/workflow/domain.py` | 深度只读 Goal；有限有序 State/动作；依赖只能指向之前成员；修补保留已完成前缀与在途身份；join 校验精确成员集合与同身份结果冲突 |
| 持久业务状态 | `app/db/models/workflow.py`、新迁移 | `run_workflows`、`run_plan_revisions`、`run_states`、`prompt_templates`；复合 FK 限制跨 run 引用；计划修订只追加 |
| 目标与模板 DB 保护 | `app/db/workflow_guards.py`、新迁移 | 锁定 goal/目标 hash/锁时间/kind 后禁止改写；模板同版本内容不可变；同模板最多一个 active；尽调目标不允许 SQL NULL |
| 共享动作边界 | `app/runs/executor.py` | 从 worker 抽出原动作预留、发送意图、执行、结算、重试与故障窗口；线性与尽调共同消费，OQ9 仍按逐次调用计量 |
| 双层进度与规划 | `app/workflow/repository.py` | 每次锁 run、校验 owner/fencing/进度版本，再提交控制结果、业务进度和事件；本地重规划的 replans=1 与新计划/推进同事务 |
| 有限并行 | `app/workflow/engine.py` | 单 owner 内最多两个动作；先登记 group/版本/完整成员再 TaskGroup；失败取消并等待收尾；未确认调用阻止 join 和后续推进 |
| 受控假业务 | `app/workflow/nodes.py` | pass、repair、approval 三种确定性提案；不用 LLM 规划，不产生真实财务结论；预算不足与断点恢复由同一内核处理 |
| 严格模板 | `app/prompts/registry.py` | Jinja2 StrictUndefined＋沙箱；变量名严格匹配，只接收 JSON 数据；创建时冻结完整模板及内容 hash，用户文档不二次解释 |
| 恢复接口 | runs API、`workflow.repository.resume` | request_id 去重、expected_version 并发检查；有效 lease/终态/伪造审批拒绝；只登记意图，实际 owner 仍经 PG CAS 领取 |

外层控制流程完整表达初始化、摄取门、主体解析、目标锁、规划、执行、评估、修补、推进、
最终核验和报告。内层以持久 group_id 与已完成组定位下一组；展示 cursor 从稳定成员 ID 派生。
进程栈不是唯一进度来源；每次恢复重新读取已提交的 PG 业务状态。

本版摄取门、主体解析、规划、评估和报告使用明确标识的协议假业务；真实业务能力归 P5。
内层网络重试复用单动作执行器的有限重试规则，不产生新逻辑动作身份。
P3 EvidenceBundle 的 sufficiency/answer_slots 没有被加入自动修补或收费路由。

一个动作的成功不会直接让尽调 run 成功。只有当前有效计划所有成员完成、全部预留闭合，
且完成 `final_verify` 与 `report_generation` 才收敛。
并行预算拒绝持久化停止消耗标记；已获授权的在途请求继续结算或保持 unknown。
预算失败报告包含实际账本与缺口，`financial_conclusion=null`。

## 版本、挂起与恢复

运行创建时冻结 `native-workflow-v1`、进度 schema、允许动作、两成员并发策略、场景、
模板完整内容、lease 参数与动作注册表指纹。后续模板激活不会替换旧运行的快照。
引擎或动作注册表版本不可用时挂起，不换用新实现悄悄续跑。

等待假审批时 scanner 不领取。worker 等所有协程结束后主动交还挂起 run 的 lease；
公开 resume 不接受 approved、goal、plan 或任意 checkpoint 状态。
`grant_fixture_approval` 只供受信任的协议夹具调用，没有公开 HTTP 入口，不能代表 P6 审批授权。
unknown 的费用保留与对账规则继续沿用 P4-A。

GET 返回 goal/锁定 hash、workflow 版本、阶段、State/组身份与阻塞原因。
run、动作和工作流视图共用只读一致性事务；SSE 沿用持久 run_events 与 Last-Event-ID。
首版仅使用 PG 轮询，Redis 提交后唤醒暂缓；这是明确登记的通知方式偏差，不增加第二份持久事件真相。

## 配置与迁移

新增依赖仅 Jinja2，锁文件已更新；没有 LangGraph/Saver 依赖。
默认 `runs.workflow_enabled: false`。生产环境启用该开关会被当前装配拒绝，正式接入门没有被提前关闭。
受控本地环境应用新迁移、登记模板且显式启用后，API 与独立 worker 共用该开关。

迁移 `20261016_1900_p4b_native_workflow.py` 增加业务表和 runs 的目标锁/停止消耗列，
替换 P4-A 的 goal 恒 NULL 约束为按 kind 校验；线性 run 仍要求 goal/锁/hash 全为 NULL。
迁移已在随机 schema 往返验证并与 ORM 对照；**没有应用到共享库**。
存在尽调运行或自定义模板数据时拒绝降级丢弃。

创建请求示例中的 UUID/hash 必须换成受控夹具的实际登记值：

```json
{
  "kind": "due_diligence",
  "workflow": {
    "scenario": "repair",
    "goal": {
      "subject": "协议夹具",
      "periods": ["2025"],
      "peers": [],
      "allowed_doc_ids": ["00000000-0000-0000-0000-000000000001"],
      "parser_version": "fixture-v1",
      "manifest_sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  },
  "budget_limits": {"tokens": "1000", "tool_calls": "20", "replans": "2"}
}
```

调用 `POST /api/v1/runs`；尽调请求不接受调用方 plan 或故障注入。
`POST /api/v1/runs/{id}/resume` 只接受 request_id 和 expected_version。
原请求省略 kind 仍是 linear_audit，且继续要求非空 plan。

## 验证范围与保留边界

最终全项目单元测试 **4,119 passed、0 failed**；P4 专项真实 PG 集成 **125 passed、0 failed**，
包含三道规模门与迁移往返。Ruff 全范围通过、587 文件格式通过；聚焦类型检查 34 个源文件及向量复用校验脚本分别通过。
原 P4 四窗口 **40/40**、四变体 **4/4**，OQ9 **24/24**，P4-B **20/20**；原始日志和精确范围见根 review。

新增纯函数、真实 PG 集成与迁移测试，覆盖五条核心路径、实际双协程重叠、部分预算拒绝、
目标/模板/计划 SQL 写保护、版本/fencing 拒绝、HTTP resume 去重/409 及事务 flush 后回滚。

[P4-B 终止矩阵](../review/2026-10-16-p4b-native-crash/report.md) 的预登记 **20/20** 次独立 worker 终止全部符合预期，
覆盖两成员间、动作结算前后、目标锁、计划生成/修补、join 和报告提交。
使用真实 PG、60 秒自然租约与持久文件假供应商；不是外部网络供应商。
假业务结果 digest 排除跨 run 身份，另外核对原始请求数、稳定身份去重、计划 hash、实际账本重放、事件连续性与 goal 不变。
它不证明任意 DAG、跨进程步骤调度或外部 exactly-once。

[OQ9 独立 HTTP 矩阵](../review/2026-10-16-p4ab-oq9-crash/report.md) **24/24** 符合预期，包含四项应保持 unknown；
原四窗口与四变体继续独立验证，最终精确统计见本次 review 与机器汇总，不拼接历史候选成绩。

全量单测发现旧公开向量复用的 AST 守卫尚不认识默认未注入的 OQ9 入口。
已为默认 None 的已登记六处语法增加精确投影，编码、请求体、重试及响应解析仍参与整树比较；
六个额外反例确保改变编码、默认值或控制分支时仍拒绝复用。没有改动旧向量/评测数据或放宽数值门槛。

真实付费调用为 0。正式供应商计量、实际 P3 保护环境前后独立只读指纹、生产审批与财务分析不由这些夹具关闭。
P4-A/P4-B 的实现完成、工程回归通过和生产接入验收分别登记。
