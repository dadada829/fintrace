# P6 代码审查与优化（2026-10-19）

本次已修复 **9 项问题（7 项 P1、2 项 P2）**，覆盖主体范围、撤权、响应与用量校验、请求重试、MCP 管道、审计归属、恢复和审批页事件连接。结论针对当前工作树的增量验证，**不代表 P6 阶段关闭或生产可启用**。

用户授权为“审查并优化当前项目 p6 的代码”。审查前已有大量未提交的 P5/P6 改动；本次保留其内容，未 commit、未 push。基准 HEAD 为 `b033dd51775877e46477fb2a4a2d1ba280952c7f`，工作树并非该提交的干净检出。修复前源码摘要见 [before-sources.json](2026-10-19-p6-code-review/before-sources.json)，本次最终源码摘要及逐组结果见 [verification.json](2026-10-19-p6-code-review/verification.json)。

## 审查发现与修复

位置为审查时文件与行号；修复后行号可能移动。下表的“实际输出”来自保留的失败日志，不代表当前仍失败。复现入口是同名回归用例；全部缺陷均先保存反例，再修改生产代码。

| 编号 / 优先级 | 位置 | 复现与实际输出 | 影响与修复结论 | 回归 |
|---|---|---|---|---|
| F-01 / P1 | `backend/app/gating/approvals.py:444,831` | `test_other_principal_cannot_decide_pending_approval`、`test_other_principal_cannot_reconcile_unknown_call`：[修复前](2026-10-19-p6-code-review/before.log)均返回 `200`，预期 `404` | 知道 ID 的其他主体可批准、拒绝或关闭别人的未知效果。决策、人工对账均在事务内检查所属主体；对账先取 run 锁再检查权限，消除反向取锁。已修复。 | 跨主体批准、拒绝、对账三项；原 L3 用例改为分别验证本人无破坏性权限 `403`、错误目标 `422`、成功执行 `200`，另由跨主体用例守住 `404`。 |
| F-02 / P1 | `backend/app/gating/repository.py:276`、`gateway.py:407` | `test_internal_creation_requires_current_submit_permission`、`test_revoked_requester_cannot_dispatch_low_risk_tool`：[修复前](2026-10-19-p6-code-review/before.log)为 `DID NOT RAISE ForbiddenError`、`succeeded != denied` | 服务层可绕过提交权限；L0/L1 只检查 enabled，撤销权限后仍发送。创建事务与发送事务重新锁定主体、验证 `submit_intent` 和授权版本；所有风险级冻结请求者版本。已修复。 | 当前无权限、旧身份快照、L0/L1 撤权后零业务发送。 |
| F-03 / P1 | `backend/app/gating/gateway.py:1096,1180`、`mcp/types.py:99` | `test_unverified_tool_response_cannot_settle_success`：[修复前](2026-10-19-p6-code-review/before.log)五种错误响应均为 `succeeded != unknown` | `ok=false`、错工具/指纹/回执或缺用量也能结算成功。统一校验工具名、成功标志、原指纹与回执身份；用量改为必填，不猜测为零。回执查询另校验原动作错误标志、完整归属和严格用量。不能核实则保留 unknown、预算和资源 pin。已修复。 | 五项真实 stdio 返回值破坏测试；八项对账错误/缺字段/非法用量；原真实回执恢复及不可查询场景复测。 |
| F-04 / P2 | `backend/app/gating/repository.py:248` | `test_pending_limit_does_not_block_idempotent_retry_or_reads`：[修复前](2026-10-19-p6-code-review/before.log)为 `409 != 202` | 满额检查在去重前执行，使丢响应后的同请求重试失败，也误拦无需审批的读取。移除事务外重复检查，保留主体行锁内针对新 L2/L3 请求的上限约束。已修复。 | 满额后原请求回读、低风险读取均成功；新高风险请求仍 `409`。 |
| F-05 / P1 | `backend/app/mcp/client.py:308,354,362` | `test_partial_write_failure_is_not_confirmed_unsent`、`test_short_pipe_writes_are_completed_before_flush`：[修复前](2026-10-19-p6-code-review/before.log)误报 `McpNotSentError`，只写入 `b'{"j'`；`test_request_timeout_also_bounds_stdin_write`：[超时反例](2026-10-19-p6-code-review/before-timeout.log)越过请求超时 | 写入开始后不能证明未发送，短写不能当作完整发送，阻塞写入必须有时限。写入异常保守归为可能已发送；循环完成短写；超时覆盖写入和等响应并清理进程/待办 future；替换坏连接前关闭旧连接。已修复。 | 三项管道/超时测试、真实 stdio 协议和响应丢失后回执恢复。 |
| F-06 / P1 | `backend/app/gating/sql.py:132`、`audit.py:202` | `test_signed_chain_detects_modified_event_identity`：[修复前](2026-10-19-p6-code-review/before.log)四项均为 `complete != failed` | 只改操作者、run、call 或 approval 归属，签名链仍被判完整。数据库追加函数把四项归属写进保留的 `_audit_context`，参与既有 payload 哈希；校验器比对原始已哈希文本与归属列。历史无绑定事件只能报告不完整身份保护。已修复。 | 四项签名链篡改、四项真实 PG 篡改、历史链降级、迁移升级/降级和 ORM 漂移检查。 |
| F-07 / P1 | `backend/app/gating/gateway.py:883`、`runs/worker.py:422` | `test_policy_change_preserves_inflight_reconciliation`：[修复前](2026-10-19-p6-code-review/before-recovery-stream.log)对 running/unknown 均执行了 `deny` | 版本变化不能把在途效果当未执行或释放 pin。先恢复/查询原回执，再检查新发送的政策；注册表不符时用治理 finalizer 同事务更新步骤、调用、效果和审计为 unknown，挂起工作流。已修复。 | 两项政策恢复、四项 worker/executor 注册表变化、真实 PG 原子挂起与占位保持。 |
| F-08 / P1 | `backend/app/gating/api.py:267` | `test_governance_event_stream_closes_after_revocation`：[修复前](2026-10-19-p6-code-review/before-recovery-stream.log)撤权后仍输出 `event: approvals` | 长连接一直沿用连接时的身份。现在逐轮重新认证并检查查看权限；撤权、换令牌或政策不可读时关闭连接，读失败留日志。已修复。 | 撤权后不输出数据，且不调用审批读取。 |
| F-09 / P2 | `backend/app/gating/page.py:158,181` | 运行真实页面 JS 的 [Node 探针](../../scripts/p6_probe_approval_page.cjs)：[修复前](2026-10-19-p6-code-review/before-page.log)为 `5 !== 1` | 收到审批事件刷新列表，列表刷新又重建事件连接，形成请求循环。连接只在操作者加载时创建；按事件帧解析，刷新列表不再重建连接，心跳不刷新。已修复。 | [实际输出](2026-10-19-p6-code-review/page.log)：`{"streams":1,"approvalReads":2}`。 |

## 最终验证

按 [verification.json](2026-10-19-p6-code-review/verification.json) 的测试标识去重，最终 **271 项通过、0 项失败、0 项跳过**：

| 范围 | 最终结果 | 证据 |
|---|---|---|
| P6 单元及 PostgreSQL 集成 | 102 项通过（56 单元、46 集成） | [单元](2026-10-19-p6-code-review/unit-final.xml)、[集成基线](2026-10-19-p6-code-review/integration-first.xml)、[权限/审计补测](2026-10-19-p6-code-review/integration-followup.xml)、[原子恢复](2026-10-19-p6-code-review/recovery-integration.xml)、[恢复/管道单元补测](2026-10-19-p6-code-review/recovery-transport-final.xml)、[MCP 恢复集成补测](2026-10-19-p6-code-review/transport-integration-final.xml) |
| 迁移文件契约 | 3 项通过 | [unit-final.xml](2026-10-19-p6-code-review/unit-final.xml) |
| P4/P5 受影响回归 | 166 项通过 | [affected-valid.xml](2026-10-19-p6-code-review/affected-valid.xml) |
| 审批页真实 JS 探针 | 1 个事件连接、2 次审批列表读取；退出 0 | [page.log](2026-10-19-p6-code-review/page.log) |
| Ruff 检查及格式 | 通过；723 文件格式符合 | [lint-complete.log](2026-10-19-p6-code-review/lint-complete.log) |
| mypy | 447 源文件通过 | [typecheck-complete.log](2026-10-19-p6-code-review/typecheck-complete.log) |

修复前反例为 23 项 pytest 失败及 1 项页面脚本断言失败；原始失败快照均保留。P6 首轮集成中的原 L3 用例因权限测试混入跨主体审批而失败，随后修正夹具并保留 `403/422/200` 的实质断言；最终有效状态见合并结果。本次没有复用任务开始前的历史测试成绩。

复跑入口（仓库根，PowerShell）：

```powershell
$tests = (Get-ChildItem backend/tests/test_p6_*.py).FullName
& backend/.venv/Scripts/python.exe -m pytest @tests backend/tests/test_migration_file_discipline.py -m "not integration"
& backend/.venv/Scripts/python.exe -m pytest @tests -m integration
& backend/.venv/Scripts/python.exe scripts/dev.py lint
& backend/.venv/Scripts/python.exe scripts/dev.py typecheck
& backend/.venv/Scripts/python.exe docs/review/2026-10-19-p6-code-review/summarize.py
```

P4/P5 本次回归范围为 `test_p4_runs_repository_integration.py`、`test_p4_runs_api_integration.py`、`test_p4_zero_budget_integration.py`、`test_p4_review_fixes_integration.py`、`test_p4b_workflow_integration.py`、`test_p4_review_20261016.py`、`test_p4_worker_entrypoint.py`、`test_p4_review_fixes.py`、`test_p5_business.py`、`test_p5_local_integration.py`，均位于 `backend/tests/`，显式使用 `-m "integration or not integration"`。没有运行仓库全量测试。

页面探针复跑：将 `app.gating.page.render_approval_page(nonce="probe")` 的 HTML 输出经 stdin 传给 `node scripts/p6_probe_approval_page.cjs`；它执行真实页面脚本，验证连接与刷新次数。

本次以影响范围增量验证。`verification.json` 按测试标识合并 JUnit，重复测试采用最新有效结果，原失败快照继续保留；不是把不同版本的最好成绩拼成阶段验收。P4/P5 用例未涉及后续修改的治理分支，其结果继续有效；治理分支与 MCP 收尾改动另做定向补测。运行时出现第三方 `StarletteDeprecationWarning`；测试 app 的 Redis 非必需连接失败有日志，未据此宣称 Redis 健康。

## 迁移和剩余边界

- 新增 `20261019_1800_p6_audit_identity.py`，只替换追加函数，不改写已存在事件、哈希和锚点；旧迁移定义保持原样。所有数据库写入测试均使用随机测试 schema；本次未对生产执行迁移。
- 历史未绑定事件无法事后证明归属。即使其 hash 与签名正确，校验结果也不会再报告完整身份保护。
- 旧待执行请求若缺少冻结的请求者授权版本，将拒绝新的发送；工具输出契约变化也会改变 schema 摘要。在途调用继续保持待对账，不能用新请求绕过。
- `p6-gateway-v1` 的完整入口矩阵、独立进程终止矩阵、嵌套凭据/大结果总分母、P5 来源工作流内联挂起及真实 L2/L3 适配器资格仍开放；沿用[此前交付记录](../implementation/2026-10-19-p6-governance-delivery.md)的边界。
- 当前 MCP 客户端为项目自己的 stdio JSON-RPC 实现，尚未满足 ADR-0057 D3 指定官方 Python SDK 的接入要求；此次修复其安全与故障语义，没有将该要求判为完成。
- 无真实模型调用、报告外发或业务删除；受控假 MCP 动作不等于真实动作已经启用。未 commit、未 push。

提交整理说明：审查时的原始摘要与测试快照保持原样；分阶段提交后，[commit-verification.json](2026-10-19-p6-code-review/commit-verification.json) 记录 20 个受验证源文件在提交中的摘要。其中 3 个文件仅由 CRLF 规范化为 LF，其余字节一致。上述 271 项为既有定向验证结果；提交阶段另运行规定的 pre-commit 检查。前文“未 commit”描述审查完成时的状态。
