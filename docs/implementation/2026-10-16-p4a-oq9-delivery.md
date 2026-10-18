# P4-A OQ9 代码交付与待补验收

> 后续更新（2026-10-17）：数据库已恢复且用户重新授权测试，随后继续完成 P4-B。
> 本文保留 10-16 暂停时的交付快照；最新同候选工程验收见 [review.md](../../review.md) 与 [后续交付记录](2026-10-17-p4b-native-delivery.md)。

- 日期：2026-10-16。
- 授权：用户确认实施 [OQ9 方案](2026-10-16-p4a-oq9-implementation-plan.md)，后因数据库中途离线明确要求“先写代码，测试先不用做”。
- 当前状态：代码、配置入口、回归用例和验收装置已落地；最终候选的测试暂停，P4-A 两项接入门继续开放。
- 分支：独立工作树 `fintrace-p4a-oq9` / `codex/p4a-oq9` 开发，交付改动同步到原 `fintrace` 工作区。未 commit、未 push。
- 候选：[源码指纹与静态检查](../review/2026-10-16-p4-oq9-evidence/summary.json)。历史 P4 成绩仅代表各自历史候选。

## 已实现的行为

| 部分 | 代码 | 行为 |
|---|---|---|
| 发送扩展点 | `app/utils/model_request.py`、embedding/rerank 客户端 | 每个逻辑批次绑定一次，每次网络重试均经过同一计量守卫；未注入时沿用普通客户端路径 |
| 计量协议 | `app/runs/usage.py` | 冻结 provider/model/endpoint、usage 字段关系、已验证输入硬上界、尝试次数与回执大小；缺用量不记 0；向量/分数允许有限浮点数，拒绝 JSONB 无法保存的内容 |
| 调用事务 | `app/runs/repository.py` | 锁 run 后校验 lease、取消和预算；预留与发送意图原子落库；响应、真实用量、退款与调用完成事件原子提交；未决零额调用同样阻止父步骤成功 |
| 发送与对账 | `app/runs/metering.py` | 已确认响应本地重放；可能已发送者保持 unknown；查询回执自身计工具次数与 token，并受次数/余额限制；不重复发送原调用 |
| P3 动作 | `app/runs/retrieval.py` | 注册 `p3.retrieve@1`，调用现有 `run_evidence_retrieval`；固定 scope/parser/manifest，复用 EvidenceBundle 转换；P3 合法降级不能掩盖计量 unknown |
| 环境隔离 | `app/runs/isolation.py` | 独立受限只读角色；核对 host/port/database/role/search_path、迁移、schema 定义与全表内容 hash；漂移立即拒绝，禁止回落主写连接 |
| 装配 | `app/runs/wiring.py`、runs API/runtime/worker | API 与独立 worker 共用装配；创建时冻结能力与注册表版本；恢复前复核版本；关闭时清理专用客户端/连接池 |

实际写入仍是原四张 runs 表，没有新增迁移或 LangGraph 依赖。
`app/rag/`、`app/facts/` 的检索和评测语义没有因本次实施而修改；ADR-0053 的 P4-B 选型仍为提议。

取消发生在两个已确认子调用之间时，保留已花费账本和调用回执，将未完成父步骤封存在 canceled run 内；
父步骤不伪装成功，也不从 canceled 恢复。存在未决调用时仍须先对账，不能直接取消并退款。

## 启用约束与操作入口

默认 `backend/config.yaml` 的 `runs.retrieval_manifest_path: null`，只注册原假动作。
启用需要由服务端登记 `RetrievalManifest` JSON，并设置独立的 `FINTRACE_RUNS_RETRIEVAL_DATABASE_URL`。
embedding/rerank 密钥仍使用已有环境配置，不写入 manifest、回执或输出证据。
API 与 worker 必须使用同一 manifest；每个 run 保存完整非敏感配置与 SHA-256。

manifest 包含：`schema_version=p4-retrieval-runtime-v1`、`parser_version`、允许的文档 UUID、
embedding/rerank 的 `provider-capabilities-v1`、只读环境 `EnvironmentBinding`、超时及可选查询能力。
完整字段以代码模型为准；冻结环境需包含实际全部表内容与 schema 指纹、迁移版本，不能填占位 hash。
生产环境拒绝 `test_only`，未验证的真实供应商 profile 不能启用。

按已登记配置创建步骤时，`POST /api/v1/runs` 的计划项使用：

```json
{
  "logical_step_id": "retrieve-1",
  "operation": "p3.retrieve@1",
  "canonical_args": {
    "query": "需要检索的问题",
    "allowed_doc_ids": ["已登记的实际文档 UUID"],
    "manifest": {"parser_version": "已登记的实际 parser 版本"}
  }
}
```

同时提交原 API 要求的 kind 和三维 budget_limits；P4-A 的 replans 保持 0。
未知参数、超 scope、parser 漂移、评测 schema 选择在创建前被拒绝。
`GET /runs/{id}` 与 SSE 沿用原接口；未增加 resume API。

查询协议 `provider-receipt-lookup-v1` 是本项目定义的适配契约：
`POST /receipts` 返回查询自身的 `usage` 与原请求的 `receipt`（call_id、request_hash、response）。
只有供应商适配端明确满足该协议才登记 `receipt_lookups`；本地服务实现它仅用于恢复验证。
**X-Trace-Id 只是关联标识，不代表幂等发送或供应商支持查询。**

当前没有启用真实供应商 profile，也没有执行真实付费请求。
真实配置仍需核实 token 硬上界、错误响应用量和可查询性，登记官方证据及脱敏响应；
有界付费运行须另冻结具体模型/请求数/重试数/单价来源/费用上限并取得对应授权。
不能通过手工改 `verified=true` 或使用夹具 token 上界替代这些证据。

## 保护库独立只读检查

`scripts/p4_oq9_protected_snapshot.py` 只接受 purpose 为 `p3-protected-audit` 的预登记环境，
DSN 仅来自 `FINTRACE_P3_PROTECTED_AUDIT_DATABASE_URL`，不复用应用读库或写库。
全程只读事务，只读取目录与表内容；不执行写入探针，也不运行迁移。
前后两次检查应覆盖实际登记的每个保护环境，输出到不同文件：

```powershell
& backend/.venv/Scripts/python.exe scripts/p4_oq9_protected_snapshot.py --manifest <已登记环境.json> --out <before.json>
# 中间执行已授权的 P4 验收。
& backend/.venv/Scripts/python.exe scripts/p4_oq9_protected_snapshot.py --manifest <同一环境.json> --out <after.json> --compare <before.json>
```

目前未提供并验证实际 P3 保护环境的独立审计配置；随机只读夹具不能替代此门。
指纹覆盖目标 schema 内表、列、约束、索引、函数、枚举、触发器、视图及所有可完整读取的表内容。
RLS 表或超过冻结扫描规模上限会拒绝；schema 外扩展/共享函数的部署依赖仍需在正式环境登记。

## 验收装置与暂停状态

新增 `test_p4_oq9_usage.py`、`test_p4_oq9_wiring.py`、两个 OQ9 集成测试文件，覆盖计量、
重试、预算、失权、取消、回执恢复、API 创建冻结、真实只读权限、环境漂移和默认 P3 调用入口。
新增边界用例已写入，**用户暂停后的修改没有运行测试**。

独立进程装置由 `p4_oq9_acceptance.py`、`p4_oq9_driver.py`、`p4_oq9_server.py`、
`p4_oq9_fixture.py` 组成：独立持久 HTTP 服务、真实 PG、60 秒自然 lease、预登记 24 次终止，
覆盖两个模型阶段及父步骤提交；四项预期保持 unknown。该数字是预登记分母，**不是通过数**。
脚本核对实际请求数、ledger 重放、事件连续性、结果 digest 与只读夹具前后指纹。
夹具内容是合成协议样本，不代表真实 P3 检索质量或真实供应商。
其固定 Bundle 身份用于协议矩阵；真实 P3 Bundle 含运行身份，正式业务对照还须登记身份字段的比较口径。

第一轮在 Windows 虚拟环境 launcher/worker PID 校验处失败，现已改为独立 worker PID 握手并验证 run 身份。
第二轮 PostgreSQL 中途断连，TCP 检查失败；用户随后暂停测试，未形成有效矩阵结论。
两个目录均保留为失败/中断现场，不计入通过成绩：
[第一轮](../review/2026-10-16-p4-oq9-crash-matrix/status.json)、
[第二轮](../review/2026-10-16-p4-oq9-crash-matrix-v2/status.json)。
中断前的开发期局部通过结果不汇总成最终候选成绩。

数据库恢复且用户恢复测试后，按顺序：

1. 核对并清理中断夹具的随机 schema/角色，限定在第二轮 `fixture-cleanup-targets.json` 列出的自有对象；清理未确认完成前不要声称环境已恢复。
2. 冻结新候选源码，跑 OQ9 与完整 P4 单元/集成、三个规模门及 P3 客户端/retrieve、P1 SSE 兼容回归。
3. 新目录运行 OQ9 24 次终止及原四窗口各 10 次与四变体；两套矩阵都必须完整通过。
4. 补齐真实供应商能力、有界付费证据、实际 P3 保护环境前后只读指纹，随后才判断 OQ9 两门与 P4-A 是否可以关闭。

复跑入口（本次没有继续执行）：

```powershell
# backend 目录，实际数据库来自现有受控配置；运行脚本前确保 PYTHONPATH 含仓库根。
$env:PYTHONPATH = (Resolve-Path ..).Path
$p4Tests = Get-ChildItem tests/test_p4*.py | Select-Object -ExpandProperty FullName
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration' @p4Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration @p4Tests
& .venv/Scripts/python.exe ../scripts/p4_oq9_acceptance.py --out ../docs/review/p4-oq9-next-candidate
& .venv/Scripts/python.exe ../scripts/p4_crash_matrix.py --repeat 10 --out ../docs/review/p4-oq9-legacy-next-candidate
```
