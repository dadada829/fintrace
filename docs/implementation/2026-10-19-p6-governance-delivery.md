# P6 工具治理、人工审批与审计链代码交付

日期：2026-10-19（Asia/Shanghai）。依据：[ADR-0057](../adr/0057-p6-tool-governance-and-human-approval.md)、
[P6 方案六轮审查](../review/2026-10-19-p6-plan-review.md)及 [ROADMAP Phase 6](../../ROADMAP.md#phase-6--mcp-网关风险分级与-hitl)。

状态：**WP01～WP05 代码已落地并通过 61 项定向回归；WP06 冻结与 `p6-gateway-v1` 总验收未完成。**
本记录只陈述实际执行过的测试，不把假工具、开发库或单元测试称为 P6 阶段关闭。

## 交付范围

| 工作包 | 已落地内容 | 主要入口 |
|---|---|---|
| WP01 契约与薄纵向链 | 冻结工具/风险政策、严格输入 schema、本地 stdio MCP 客户端、独立假 MCP 服务、操作者令牌认证、治理请求创建去重 | `app/mcp/types.py`、`app/mcp/client.py`、`app/mcp/fake_server.py`、`app/gating/identity.py` |
| WP02 持久化与 P4 接线 | 13 张治理/审计表、`runs.principal_id/authority_run_id`、session 内步骤/预算/治理/审计同事务 finalizer、`governed_tools` worker 路由、统一 Gateway | `migrations/versions/20261019_1200_p6_governance.py`、`app/gating/repository.py`、`app/gating/gateway.py`、`app/runs/repository.py` |
| WP03 审批完整状态机 | 审批单终态、许可代次/消费/失效、续批、跨 run 拒绝约束、效果占位、资源 pin、到期扫描、人工对账、unknown 对账、来源工作流 `invoke` | `app/gating/approvals.py`、`app/gating/gateway.py`、`app/gating/engine.py` |
| WP04 审计与独立锚点 | append-only 触发器、串行 hash 链、Ed25519 签名链头、独立锚点目录、genesis/公钥/最新收据校验、修改/截断/整链替换检测 | `app/gating/sql.py`、`app/gating/audit.py`、`app/gating/anchor.py`、`app/gating/verification.py` |
| WP05 报告签核与最小审批页 | 不可变报告 hash/目标绑定、删除与 pin 竞态、CSP 最小审批页、认证 SSE、刷新回读 | `app/gating/api.py`、`app/gating/page.py`、`app/api/routers/governance.py` |

## 本次修复的实质缺口

1. `app/main.py` 重复启动 inline worker；关闭顺序改为先停治理扫描器/MCP，再停 worker。
2. 过期扫描原先只看 `approvals.expires_at`，漏掉“许可先到期”和“调用绝对截止”；现同时覆盖三类候选，且合并后有界。
3. 效果键原先包含 `authority_run_id`，新建子 run/独立请求可绕过同一效果的 unknown 占位；现按主体/能力族/资源范围全局唯一。
4. 导出目标正则只限字符集，`exports/../secret` 可通过；现接入 `assert_safe_target` 并拒绝路径穿越。
5. 发送前未复核拒绝约束、动作指纹和 policy/schema 版本；现在实际发送前再验证，版本变化停用旧动作。
6. 续批/决策的重复请求回读未校验主体；现不能读取其他主体的审批。
7. MCP 关闭配置原先未生效；现 `mcp_enabled=false` 明确按工具不可用拒绝，不静默放行。
8. MCP 握手失败/工具清单失败会遗留子进程；现在失败路径关闭客户端，写失败不再用断言。
9. 回执查询未校验回执身份/指纹/call_id；现在不一致即保持 unknown。
10. 新增 `Gateway.invoke`/`GovernanceRuntime.invoke`：既有工作流用稳定请求 ID 派生受治理子 run，共享 authority 约束。
11. P6 集成测试夹具此前未注册，默认 `-m 'not integration'` 掩盖了真实库用例；现在
    `tests/conftest.py` 显式注册 `tests.p6_support`。
12. `uv.lock` 补齐 `cryptography`；mypy 按配置说明显式跳过 `scripts/`，避免测试 import 把不在范围的 CLI 拉进类型门。

## 实际验证

| 检查 | 命令（仓库根） | 结果 |
|---|---|---|
| P6 单元 | `backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p6_*.py -m "not integration"` | **33/33 通过** |
| P6 真实 PostgreSQL 集成 | 同上，`-m integration` | **28/28 通过** |
| P4 受影响回归 | 运行 P4 repository/API/worker/workflow/预算/审查修复 7 个测试文件 | **122/122 通过** |
| P5 受影响回归 | 运行 business/local/workflow/first-chain/foundation，排除 7 个需要派生子进程的崩溃用例 | **110/110 通过** |
| 全量单元 | `pytest backend/tests -m "not integration"` | 除 1 个 P3 Windows PowerShell 控制台辅助用例被沙箱拒绝外全部通过；该用例不属 P6，未改写成通过 |
| 迁移与审计约束 | `test_p6_migration_integration.py` | 13 张治理表、ORM 零漂移、upgrade/downgrade、append-only 触发器与锚点权限通过 |
| 审计破坏检测 | `test_p6_audit_chain.py` | 1,000 条干净链；内容修改 30、截断 30、整链替换 30、修改 hash 30，另伪造更大序号/签名各 1，全部检测失败 |
| 并发决策 | `test_p6_governance_flow_integration.py` | 50 轮并发批准/重复提交，1 个 200、49 个 409，仅 1 个终态/许可 |
| 拒绝后重规划 | 同上 | 20 次同能力族重规划全部被拒，未新增治理请求 |
| 路径/来源/过期/拒绝传播/跨主体回归 | `test_p6_governance_regressions.py` | 13/13 通过 |
| Ruff | `backend/.venv/Scripts/python.exe scripts/dev.py lint` | 全仓通过；721 文件格式检查通过 |
| mypy | `backend/.venv/Scripts/python.exe scripts/dev.py typecheck` | 445 源文件通过（`scripts/` 按声明范围忽略） |
| 依赖锁 | `UV_CACHE_DIR=backend/var/uv-cache ... scripts/dev.py lock-check` | 106 包解析一致；新增 `cryptography 50.0.2` |

未计入上表的用例：P5 的 7 个 `test_process_kill...` / `test_independent_process_death...` 在当前
Windows 受限沙箱中以 `PermissionError [WinError 5]` 创建命名管道失败，属于运行环境阻断，未改写成通过。

## 仍未完成的 P6 退出项

- **`p6-gateway-v1` 40 个具名矩阵单元**：API/workflow/replan/resume/replay × 8 工具尚未形成同一候选的完整证据包。
- **P6 三窗口 30 次真实进程终止**：本次只验证了假服务“已执行/响应丢失 → unknown → 回执对账”，未完成外调前/后/提交后的 30 次独立进程终止矩阵。
- **100 组嵌套凭据/大结果夹具**：现有回归只覆盖单组脱敏；完整分母未执行。
- **工作流内挂起语义**：`Gateway.invoke` 采用派生受治理子 run 的接线，尚未把来源 P5 工作流本身持久挂起在同一审批上；ADR D6 的两种入口仍需业务侧接线后才能称完成。
- **真实 L2/L3 适配器与生产启用**：当前只有受控假服务；真实外发/删除、供应商幂等/对账、独立操作系统身份与锚定进程权限边界均未验收。
- **报告签核的真实 P5 内容交付**：最小页与不可变 resource pin 已实现，但尚未用真实已发布报告完成“批准发送”闭环。
- **性能/费用基线**：P6 尚无冻结硬件上的 P50/P95、token/费用基线。
- **提交状态**：本轮未 commit、未 push；代码与文档仍在工作树。

因此本记录支持“P6 代码已交付、定向测试通过”，不支持“P6 阶段关闭”或“生产可启用”。
