# P4 挂起取消修复与活动 SSE 验收

状态：本轮零费用工程验收完成，真实供应商与 P4 整体接入门保持开放。承接 [API/独立 worker 交付](2026-10-17-p4-api-worker-and-full-chain-readiness.md)，按用户授权自动完成后续阶段；[最终汇总](../review/2026-10-17-p4-live-sse/summary.json)与原始证据已保存。

## F-04：挂起工作流接受取消后无法收敛

HTTP 取消入口会持久化取消意图，但扫描、领取、工作流引擎及冻结版本检查仍会排除挂起流程。等待审批、旧引擎不可用及旧注册表不可用的流程因而永远不能处理已接受的取消。

修复前，三种挂起原因均由真实 PG/HTTP 回归复现，未挂起对照通过；另外一条未知费用回归也复现不能领取的问题。分别保存在 [四种取消回归](../review/2026-10-17-p4-live-sse/workflow-cancel-before.xml)及 [未知费用回归](../review/2026-10-17-p4-live-sse/workflow-unknown-before.xml)，运行前源码保存在 `before-source/`。

修复只允许带有取消意图的挂起流程被领取，进入对账和终态收敛。无取消意图时仍保持审批与版本挂起；取消处理不再依赖旧业务引擎和注册表，且不能分派新业务动作。未知调用或未结预留继续阻止终态；未知费用取消保留自然租约，避免扫描器立即重复领取。改动位于 `runs/repository.py`、`runs/worker.py`、`workflow/engine.py` 和 `workflow/repository.py`，未增加迁移或更改默认开关。

[最新五项回归](../review/2026-10-17-p4-live-sse/workflow-cancel-normalized.xml)通过：三种挂起原因及正常对照均取消收敛，假供应商回执数不增加；未知费用用例保持 running/unknown、未知调用的账本不变、无新发送且不能立即被再次领取。

首次完整回归为 335 通过、1 失败，保留在 `p4-final.xml/log`。失败来自新增夹具：并行组因 unknown 停止时，另一成员可能仍在 W1/W2，接管后应释放其已确认未发送的预留，不能断言全 run 快照完全不变。已在取消测试的基线建立前调用既有孤儿步骤对账，断言无 running 成员，再比较未知调用的预留。该修正不修改运行代码，也不放宽未知费用保护。原聚焦五项通过记录保留，最终使用规范化夹具重跑完整范围。

## 活动 SSE 验收范围

新工具 `scripts/p4_live_sse_acceptance.py` 通过真实 uvicorn 工厂、独立 HTTP 客户端及 PostgreSQL 验证活动流。每次接收完整 SSE 帧后才推进游标，20 次断开时流程仍在运行、数据库已有后续事件；第 10 次断开期间重启 API。最后与 PG 比对完整 1,000 条事件的编号、类型及负载摘要，检查无丢失、重复或内容漂移；冲突的 `after` 参数验证 `Last-Event-ID` 优先。

这是诊断事件与完成步骤的受控夹具，不是财务业务或真实模型测试。此前 API 工具的 20 次终态重放仍按原范围保留，不能冒充本次活动断点。新活动流不连接 P3，模型 HTTP 尝试为 0；临时写角色只获自有账本 schema 权限，退出后独立核对 schema、角色与连接清零。

## 候选与证据范围

[最终候选清单](../review/2026-10-17-p4-live-sse/candidate-verified.json)记录 195 份文件摘要。相对首轮完整回归的 `candidate-final.json`，只改变上述测试夹具；本轮四个运行文件的修复保持不变。活动流和实际副本 API 的各 152 份应用源码及工具摘要均与最终候选一致，核验见 [source-consistency.json](../review/2026-10-17-p4-live-sse/source-consistency.json)。

已完成的 [活动流](../review/2026-10-17-p4-live-sse/live-final/summary.json)、[API/独立 worker](../review/2026-10-17-p4-live-sse/api-worker-final/acceptance.json)及 [OQ9 24 项矩阵](../review/2026-10-17-p4-live-sse/oq9-final/evidence.json)均使用相同运行代码。API 复验复用既有公开 Train 单文档副本，覆盖真实 facts、取消、崩溃后自然租约接管、已完成步骤不重跑、API 重启和副本前后指纹保持；未调用真实向量或重排端点。OQ9 为持久本地 HTTP 假供应商，其中 4 项按协议保持 unknown，不是 24 项均收敛成功。

API 子进程在 Windows Ctrl+Break 下退出码为 3，工具同时要求停止、连接池释放和 `Application shutdown complete` 三条关闭日志；正常 worker 退出码为 0，故障注入 worker 的非零退出单独登记。未把全部子进程概括成退出码 0。

修复前的 `scale.xml`、`workflow.xml`、`p4-remaining.xml` 和 `workflow-crash/` 保留为过程证据；它们不能替代修复后同运行候选的完整验收。首轮活动流 `live-v1/` 也保留，交付引用 `live-final/`。最新 P3 v4 的完整源库审计沿用上轮的历史结论，本轮没有重新执行；实际副本前后核验是本轮新结果。

| 验收范围 | 当前结果 | 最终证据入口 |
|---|---|---|
| 挂起取消及未知费用保护 | 5 通过 | `workflow-cancel-normalized.xml` |
| 完整 P4 测试（含规模门及工作流） | 336 通过；失败/错误/跳过均 0，574.35 秒 | `p4-verified.xml/log` |
| 旧 W1/W2/W3/W4 | 各 10/10；共 40/40 | `legacy-final/evidence.json` |
| 旧计费/响应变体 | 4/4；3 项 unknown、1 项恢复 | 同上 |
| OQ9 独立 HTTP 终止恢复 | 24/24 符合预期；4 项 unknown | `oq9-final/evidence.json` |
| P4-B 终止恢复 | 20/20 符合预期；234.48 秒 | `workflow-final/evidence.json` |
| 活动 SSE | 1,000 事件、20 断点、1 次 API 重启 | `live-final/summary.json` |
| 实际副本 API/独立 worker | 全部列举检查通过、模型尝试 0 | `api-worker-final/acceptance.json` |

以上证据均位于 [本轮目录](../review/2026-10-17-p4-live-sse/)。旧四窗口、OQ9 和 P4-B 矩阵使用 60 秒自然租约；50 轮争抢规模测试用 SQL 使旧租约过期，属于加速的 fencing 夹具，不能表述为 50 次自然过期。预算规模门为 1,000 个完整预留/结算/退款周期和 5,000 行账本。

静态检查按 `backend/pyproject.toml` 执行：6 份变更文件 Ruff 与格式检查通过；聚焦 mypy 覆盖 4 个运行模块及新活动流工具。Ruff 从 `backend/` 工作目录运行，沿用项目既有的测试和 CLI 豁免；根目录默认配置及根目录显式配置的误用输出保留在 `ruff-verified.log`、`ruff-project.log`，未为此修改源码或规则。成功结果见 `ruff-backend-cwd.log`、`format-project.log`、`mypy-final.log` 和 `mypy.log`。这不是全项目 mypy 通过声明。

复跑使用不存在的新输出目录，不覆盖本轮证据。在仓库根的 PowerShell 显式覆盖默认“不跑集成”的 marker：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONPATH = (Get-Location).Path
$p4TestPaths = @(rg --files backend/tests -g 'test_p4*.py' | Sort-Object)
& backend/.venv/Scripts/python.exe -m pytest @p4TestPaths -m 'integration or not integration' --junitxml=<新结果路径>
& backend/.venv/Scripts/python.exe scripts/p4_crash_matrix.py --out <新目录> --repeat 10 --lease-ttl-s 60
& backend/.venv/Scripts/python.exe scripts/p4_oq9_acceptance.py --out <新目录>
& backend/.venv/Scripts/python.exe scripts/p4b_crash_matrix.py --out <新目录>
& backend/.venv/Scripts/python.exe scripts/p4_live_sse_acceptance.py --out <新目录>
& backend/.venv/Scripts/python.exe scripts/p4_oq9_api_acceptance.py --copy docs/review/2026-10-17-p4-reader-wiring/copy --out <新目录>
```

占位符需替换为实际路径；这些入口只写登记的隔离资源，不对共享业务库执行迁移。

完成后独立只读核对执行库目录：`p4_`/`p4b_` 前缀的临时 schema、角色与角色连接均为 0，见 [清理核验](../review/2026-10-17-p4-live-sse/cleanup-final.json)。API 和活动流还有各自按登记资源精确检查的清理证据；既有独立读副本和读角色有意保留。全程真实模型调用为 0。

新增记录按三份实际凭据文件中的 DSN、密码和 API Key 扫描；完整 DSN/长秘密作原始字节匹配，短密码要求完整 token 边界，避免把长 hash 或测试标识中的偶然短片段当作泄漏。初次子串告警和最终核验分别保留，见 [扫描结果](../review/2026-10-17-p4-live-sse/credential-scan.json)。未在记录中保存秘密值。

## 真实供应商与后续边界

[供应商询证](2026-10-17-p4-supplier-inquiry-draft.md)已于 2026-10-17 15:40:20（Asia/Shanghai）通过 Gmail 发往 `contact@siliconflow.cn`。恢复连接后账户核验成功，已发送查重为 0，只发送一次；随后回读核对收件人、主题、正文及 SENT 标签。message/thread ID 为 `1a148cdfbaf82a43`，见 [发送回执](../review/2026-10-17-p4-live-sse/gmail-receipt.json)。此前 `USER_NOT_LOGGED_IN` 和插件暂不可用保留为历史，不再作为当前阻断；发件人在本地记录中脱敏。邮件已发出，尚未归档供应商正式答复。

正式总计费用量上界与失败计费证明仍缺失，完整检索草案保持不可执行。外发授权不包含付费模型调用。

P4-A/OQ9 真实接入和整体退出门保持开放；P4-B 的故障验收仅覆盖既有受控假业务。默认检索 manifest 为 null，工作流默认关闭，生产守卫保持；未部署、未提交、未推送。P5/P6/P7 仍按交接中的前置条件推进。
