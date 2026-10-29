# P7 后端第一阶段：运行读模型、报告导航与访问控制

- 日期：2026-10-26（Asia/Shanghai）。
- 工作区：独立工作树 `fintrace/.worktrees/p7`，分支 `p7-observability`（基线 `ab83d35`）。
- 状态：WP01b／WP02、WP03 后端（含原件字节/安全文本）、WP04 后端、WP05 读模型与 WP06 工程骨架/在线审计完成；**压缩 40%／质量门开放**。**工程实现与真库集成通过，正式验收待条件**。
- 依据：[P7 总体实施方案](./2026-10-24-p7-master-plan.md)、[ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)、[ADR-0061](../adr/0061-p6-published-report-local-export.md)。

## 1. 结论

本轮把 P7 的后端“只读骨架”接上了既有 P4/P5/P6 能力：受控运行列表、单 run 快照、
事件分页、历史回放、已发布报告、引用/数字声明展开、取消/恢复命令登记，以及
“每批重验权限”的认证 SSE。所有读取使用 `REPEATABLE READ, READ ONLY` 事务，
回放不调用 worker、供应商或 MCP；报告读取不创建治理资源行、不拿写锁。
真库集成已跑通一条真实 P5 报告链：P7 创建 → 八阶段发布 → 报告授权 → 正文 →
引用 → 数字输入来源。

未完成项（真实账单对账、上下文压缩、PDF 视口坐标/浏览器高亮、四个前端页面、正式十 run /
100 引用 / 30 夹具验收）在 §6 单列，不能用本记录的工程结果代替正式退出。

## 2. 工作包状态

| 工作包 | 本轮状态 | 说明 |
| --- | --- | --- |
| WP01a 契约与上限 | 已完成 | 版本化响应模型、游标、分页/事件/回放上限；见 `app/p7/contracts.py`、`cursor.py` |
| WP01b 读取鉴权 | 已完成最小实现 | 复用 P6 Principal；新增 `view_run`/`view_all_runs`/`operate_run`/`operate_all_runs`/`create_run`；命令写事务内二次校验；旧端点防旁路 |
| WP02 运行/回放读模型 | 已完成 | 列表、快照、事件页、回放；历史尝试只由事件重建，缺字段显式 `incomplete` |
| WP03 报告与来源导航 | 后端纵向链完成 | 已发布报告、引用、数字声明及计算输入展开；原件字节按 `doc_id+hash` 读取（Range）、HTML 走安全块文本；PDF 视口/浏览器高亮未做 |
| WP04 任务/审批页与 SSE | 仅后端 | 创建、取消/恢复命令、认证 SSE；四页 UI 未做 |
| WP05 用量与成本 | 后端读模型完成；真实账单门待条件 | 逐调用展开预算账本/模型尝试/用量/已计算费用/未知项；无价格不估算成账单，多币种不合计 |
| WP06 上下文治理 | 工程骨架/在线审计完成；正式压缩门开放 | 版本化策略、受保护区块、确定性去重/空白规整、审计产物与读取 API；`runs.context_audit_enabled` 开启时在有效 lease 写事务内先审计后发送，审计失败阻止发送；公开归因输入理论缩减 **0.000000** |
| WP07 同候选验收 | 未开始 | 依赖正式 P5 run、真实回执与前端 |

## 3. 授权矩阵（WP01b 冻结）

| 能力 | 全局权限 | 资源范围 | 拒绝语义 |
| --- | --- | --- | --- |
| 运行列表/快照/事件/回放/SSE | `view_run` | 本单位主体拥有的 run，或 `view_all_runs` | 缺全局权限 403；不在范围 404 |
| 取消/恢复 | `operate_run` | 本单位主体拥有的 run，或 `operate_all_runs` | 同上；命令事务内重读当前政策 |
| 创建尽调 | `create_run` | 只接受 `due_diligence` + 服务端已登记 `input_sha256` | 缺权限 403；未登记输入 404 |
| 报告正文/引用/数字 | `view_report_content` | P6 该报告 `ReportGrant` 的 `read` 授权 | 缺全局权限 403；无授权/无发布 404 |
| 原件字节/块文本 | `read_source` | 报告 read 授权 + 该 doc 确实出现在当前报告引用中 | 缺来源权限 403；非引用来源 404；原件缺失 404 `source_unavailable` |

`p7.enabled` 默认 `false`。关闭时保持 P4/P6 旧端点行为；开启时（且必须同时
`governance.enabled`）旧的 `/runs` 查询、SSE、取消/恢复、创建与报告端点也套用
上表，避免“只在 `/p7` 加锁、旧入口仍匿名”的旁路。

关键取舍：

- **查看全量不推导操作全量**，报告授权不推导 run 事件读取，run 查看权不推导报告正文。
- `trace_id`、namespace、UUID 均不是权限凭据；无资源范围统一 404，避免枚举。
- 命令执行前先做一次只读授权，写入事务内再由 `precondition` 重读主体政策；撤权
  生效边界是“下一次授权检查之后”，不要求取消已经提交的写入。
- 旧 SSE 与新 SSE 都在每批读取前重验身份与资源范围；撤权后停止发送并结束流。
- 首版没有新增 per-run 授权表；历史 P4/P5 run 由受信任运维的 `view_all_runs`/
  `operate_all_runs` 覆盖。per-run 授权表、来源授权与 CLI 登记属于后续 WP01 扩展。
- 原件读取必须同时满足报告 read、`read_source`、且该 `doc_id` 出现在当前报告
  引用中；只服务受管 `ingest_jobs.source_data`，缺失返回 `source_unavailable`，
  不按同名文件从别的库临时替换。

### 3.1 成本口径（WP05）

- **预算**来自 append-only `budget_ledger`：`reserved = reserve - settle - release`，
  `spent = settle`，`available = limit - spent - reserved`；未闭合 ref 单列预算敞口。
- **用量**来自 `run_steps.receipt.metered_retrieval` 的每次尝试；`intent`/`unknown`
  仍是未知调用，`not_sent` 有释放账本证据，不能被算成 0 成本成功调用。
- **费用**只取已有 `actual_cost + cost_currency + price_basis_sha256` 的步骤结果；
  同一调用只归属一次。多个已结算调用共享一个步骤费用时拒绝平均/猜测归属。
- 不同币种分列，不生成合计；没有冻结价格、没有权威回执时显示 unknown，不用
  token 估算金额，也不把预算 settle 当作供应商账单。
- “零模型”必须同时满足：无已结算 tokens、无未闭合 ref，且调用记录为空或全部
  为有释放账本的 `not_sent`。

### 3.2 上下文口径（WP06）

- 受保护区块：system、候选命题、事实/引用、来源原文；从不改写。
- 只有显式标记为 `narrative` / `phase_summary` 且不含数字、否定、条件、范围词的
  区块，才做确定性空白规整与完全重复去重；含数字/否定/条件的一律保留原文。
- 审计绑定 run/step、策略/模板版本、输入输出 hash、字节数、可选 token 数、保留
  字段与删除片段摘要。未注入模型 tokenizer 时 `token_metrics_available=false`，
  不以字符数冒充 token。
- 公开 P5 归因输入（`repaired_inputs`）的完整请求为 **769 字节**：protected 769、
  compressible 0、理论缩减 **0.000000**。因此当前材料上无法达到 40% token 门；
  本记录不把“字段还在”写成质量通过，也不启用会改变 P5 发送体的在线压缩。
- 组装/压缩/审计已可独立复用；`runs.context_audit_enabled` 开启后，归因步骤在
  有效 lease 的写事务内先保存审计、再发送；审计写失败则不发送。当前策略
  **只审计、不改变请求体**，因为公开归因请求没有可压缩叙述。
- 在线接线需先冻结 tokenizer 与正式数据策略；正式压缩/质量门仍开放。

## 4. HTTP 契约（前缀 `/api/v1`）

| 方法 | 路径 | 返回/语义 |
| --- | --- | --- |
| POST | `/p7/runs` | 创建服务端已登记输入的尽调；只接受 `due_diligence` + `input_sha256` |
| GET | `/p7/runs` | 可见 run 的键集分页；过滤 `kind`/`status`/`report_available`；`next_cursor` 绑定过滤条件 |
| GET | `/p7/runs/{run_id}` | 当前快照：状态、步骤、工作流进度、事件水位、报告可用性 |
| GET | `/p7/runs/{run_id}/events` | `after`/`limit` 事件分页；`next_after`、`terminal`、`watermark` |
| GET | `/p7/runs/{run_id}/replay` | 冻结水位内的事件时间线与尝试重建；`current_state` 独立分栏 |
| GET | `/p7/runs/{run_id}/cost` | 逐调用用量/已计算费用/未知项，State 分摊与预算敞口；多币种分列 |
| GET | `/p7/runs/{run_id}/contexts/{step_id}` | 该步骤的上下文策略/输入输出 hash/字节数/token 口径/删除片段审计 |
| GET | `/p7/runs/{run_id}/report` | 固定发布版本的完整报告 JSON（含 markdown/grounding） |
| GET | `/p7/runs/{run_id}/citations/{citation_id}` | 引用原文定位 + 其支持的数字声明与计算输入来源 |
| GET | `/p7/runs/{run_id}/claims/{claim_id}` | 单个数字声明、公式身份与全部输入来源 |
| GET | `/p7/runs/{run_id}/sources/{doc_id}/file` | 原字节（`Range` 单段；PDF inline、HTML 按 text/plain 附件） |
| GET | `/p7/runs/{run_id}/sources/{doc_id}/text` | 安全块文本：block/order/page/bbox/anchor，分页有界 |
| POST | `/p7/runs/{run_id}/cancel` | 登记取消意图；重复请求 `duplicate=true`，终态 409 |
| POST | `/p7/runs/{run_id}/resume` | 复用 P4-B 恢复语义，携带 `request_id`/`expected_version` |
| GET | `/p7/runs/{run_id}/stream` | 认证 SSE；每批重验身份与资源范围，终态追平后收流 |

契约版本：`p7-run-read-v1`、`p7-run-event-v1`、`p7-replay-v1`、
`p7-report-read-v1`、`p7-claim-read-v1`、`p7-cost-read-v1`、`p7-source-text-v1`、
`p7-context-audit-v1`。上限：列表 100、事件页 256、单次回放 2,000 事件、SSE 批量
256、原件 64 MiB、单段 Range 8 MiB、块文本 200 块 / 1 MiB、上下文审计单产物 1 MiB。

### 4.1 一致性边界

- 快照、事件和回放读同一只读事务的已提交版本；`current_state` 明确是“当前值”，
  不混入某个过去水位的历史重建。
- 事件分页只按 `RunEvent.event_id` 前进；序号只在单个 run 内递增，跨 run 不做全局排序。
- `step_retry_scheduled` 的 `attempt` 是新尝试序号，其 `error` 归到**上一次**尝试；
  这样“失败后重试成功”仍能看到失败尝试，而不会把错误挂到成功尝试上。
- 缺 `attempt` 的步骤事件（如历史 `step_denied` 写入路径）不猜测归属，计入
  `incomplete_reasons`，对应尝试列表保持空/不完整。

## 5. 实测

### 5.1 本轮实际执行

```powershell
# 工作树：fintrace/.worktrees/p7/backend
python -m pytest tests/test_p7_contracts_and_access.py `
  tests/test_p7_report_expansion.py tests/test_p7_api_contract.py `
  tests/test_p7_cost.py tests/test_p7_sources.py tests/test_p7_context.py -q
# 结果：64 passed

python -m pytest tests/test_envelope.py tests/test_p6_identity_and_page.py `
  tests/test_config.py tests/test_lifecycle.py tests/test_health.py -q
# 结果：111 passed

python -m pytest tests/test_p4_actions_and_provider.py tests/test_p4_budget_math.py `
  tests/test_p4_canonical.py tests/test_p4_oq9_p3_protection.py `
  tests/test_p4_oq9_prepare_reader.py tests/test_p4_oq9_supplier_audit.py `
  tests/test_p4_oq9_usage.py tests/test_p4_oq9_wiring.py `
  tests/test_p4_review_20261016.py tests/test_p4_review_fixes.py `
  tests/test_p4_runs_config.py tests/test_p4_worker_entrypoint.py `
  tests/test_p4b_domain.py -q
# 结果：218 passed（受影响的 P4/P4-B 单元范围）

ruff check app/p7 app/api/routers/p7.py app/gating/identity.py app/main.py `
  app/runs/repository.py app/workflow/repository.py tests/test_p7_*.py
# 结果：All checks passed

mypy app/p7 app/api/routers/p7.py app/gating/identity.py app/main.py `
  app/runs/repository.py app/workflow/repository.py
mypy tests/test_p7_contracts_and_access.py tests/test_p7_api_contract.py `
  tests/test_p7_report_expansion.py tests/test_p7_read_model_integration.py `
  tests/test_p7_report_integration.py tests/test_p7_cost.py tests/test_p7_sources.py `
  tests/test_p7_context.py
# 结果：Success: no issues found
```

覆盖内容：授权矩阵（含“查看全量不推导操作全量”）、SQL 可见范围编译、游标往返/
篡改/过滤条件绑定、重试尝试重建、缺 attempt 的诚实标记、契约时间与金额纪律、
无治理运行时 fail-closed、`p7.enabled` 与治理开关的依赖、路由挂载、SSE 超时豁免、
旧端点 guard 在 P7 关闭时为空操作、数字声明输入展开（计算/直接格/缺失输入/非法
scale）、来源响应超限受控失败、成本分账（已计算费用/无价格未知/未发送/预算敞口/
多币种不合计）、原件 Range/文件名清洗/HTML 不以可执行内容返回、上下文保护区块/
确定性去重/token 计数不可用显式标记。

**全套非集成用例未在本工作树完整执行**：P5 的大量测试直接读取未纳入 Git 的
`backend/var/samples` 原件（如 `aapl-10k.htm`）。全新工作树没有这些资产，
表现为 `FileNotFoundError` / collection ERROR，与本次改动无关；本记录不把它
写成“全量通过”。受影响范围采用上面的 P7 定向、路由/身份/配置回归和 P4/P4-B
单元结果，剩余 P5 数据夹具需在主工作区或具备样本资产的环境复跑。

### 5.2 真实 PostgreSQL 集成测试（本轮执行）

使用项目 `.env` 指向的 PostgreSQL，`p6_factory` 为每个测试创建随机 schema、按 ORM
建表并在结束后 `DROP SCHEMA`；不读写业务 schema。

```powershell
python -m pytest tests/test_p7_read_model_integration.py `
  tests/test_p7_report_integration.py -m integration `
  -p no:cacheprovider -p no:warnings
# 结果：14 passed（读模型/成本/上下文 12 + 报告成功链 1 + 在线审计 1）
```

覆盖：

- 可见范围隔离（A 全量、B 仅本单位、C 缺全局权限）；
- 快照字段与事件水位、事件分页与越界拒绝、键集游标及过滤条件绑定；
- 重试历史重建与缺 `attempt` 的 `incomplete` 标记；
- 取消授权（跨主体 404、操作全量 202、重复命令 `duplicate=true`）；
- 终态 SSE 重放与 `: terminal` 收流；
- 报告/数字的 403/404 受控失败；
- **成本投影**：逐调用费用、预算 settle、State 分摊、未知调用与预算敞口；
- **上下文审计**：受保护区块不变、重复叙述移除、审计产物落库与读取、有效 lease
  写事务内先审计后发送、同 body/policy 幂等；
- **报告成功链**：P7 创建 → P4/P5 八阶段发布 → 报告 read 授权 → 报告正文 →
  引用 `raw_text`/定位 → 数字声明输入展开；报告 read 不推导 run 查看权；
- **原件导航**：报告引用到的 doc 才能取字节；完整字节/ETag/Range 206、安全块文本；
  reader 无 `read_source` 被 403，非引用 doc 被 404。原件夹具使用
  `backend/var/samples/html/aapl-10k.htm`（未纳入 Git；与实际报告摘要一致）；
- **旧端点防旁路**：P7 开启后匿名读取 401、跨主体读取 404、报告端点复用 P7
  读取授权、旧创建入口拒绝未授权/非尽调/未登记输入。

- **受影响 P4 API / P5 归因**：`test_p4_runs_api_integration.py` 9 项 +
  `test_p5_attribution_integration.py` 2 项，共 **11 passed**；验证新增
  `p7_context_audit` 冻结字段与归因请求体构造未改变原发送行为。

- **受影响 P6/P4-B 集成**：`test_p6_report_authority_integration.py`（14）、
  `test_p6_governance_flow_integration.py`（7）、`test_p4b_workflow_integration.py`（18），
  共 **39 passed**；验证报告授权、治理流程与工作流恢复未受 P7 改动影响。

说明：远端库的 Alembic head 比当前仓库旧（`20261013_1330_p4_ledger_finite`），
但本轮集成夹具在独立 schema 内用当前 ORM 建表，不依赖业务库已迁移到最新版本；
这不构成对“生产库可升级”的验收。

### 5.3 环境说明

DSH Windows 沙箱下 pytest 的 `tmp_path`/cache 目录会因目录权限创建失败；本轮用
临时 `TEMP` + `--basetemp` + 一个不进入版本库的 `sitecustomize`（把
`os.mkdir(..., 0o700)` 降级为继承父目录 ACL）完成测试。该补丁只在
`backend/var/p7-probe/`，不属于交付代码；真实 CI/本机 Python 不需要它。

真实 PG 集成通过环境变量加载主工作区 `backend/.env` 的目标库运行；测试自建随机
schema 并清理，未读写业务 schema。

## 6. 未完成与边界

| 项 | 状态 | 影响 |
| --- | --- | --- |
| WP05 真实账单对账/跨 run 归属 | 读模型完成；权威账单门开放 | 当前费用来自冻结单价 × 实际用量；供应商/客户端账单、跨 run 导出/回执归属与误差 ≤1% 门未验 |
| WP06 上下文组装/压缩/审计 | 工程骨架/在线审计完成；正式压缩/质量门开放 | 已交付策略、受保护区块、确定性去重/空白规整、审计落库/读取与发送前审计；公开归因输入 769 B、理论缩减 0.000000，tokenizer 未冻结，30 份夹具未测 |
| HTML 原页渲染、PDF 视口坐标/旋转/cropbox | 未实现 | 原件字节与安全块文本已可读；浏览器原页高亮仍需前端与服务端 viewport 契约 |
| 四个前端页面 | 未实现 | 本记录只交付后端契约与 API |
| per-source 版本级授权 | 未实现 | 已有 `read_source` + 报告引用成员校验；按来源版本单独登记的权利表尚未建立 |
| 创建预算天花板 | 未绑定 | `create_run` 仍接受请求体 `budget_limits`，只做既有三维校验；服务端上限需随输入授权表一起落地 |
| 其他旧接口 | 未纳入 | `documents`/`retrieve`/`fact_production` 等 P1～P5 接口不属于 run 读取链，本轮没有改其鉴权；P7 正式启用前需单独核对资源边界 |
| 报告完整发布夹具 | 成功链已覆盖 1 条 | 用真实 P5 输入跑通“创建→发布→报告→引用→数字”一条链；100 有效/20 无效引用正式矩阵仍未执行 |
| 未知事件 schema 的“不兼容”展示 | 未实现 | 首版事件统一标记 `p7-run-event-v1` |
| 正式验收数据 | 未就绪 | 十个 P5 holdout run、100 有效/20 无效引用、30 份压缩夹具、双视口均未执行 |

## 7. 复跑入口

```powershell
cd fintrace/.worktrees/p7/backend
python -m pytest tests/test_p7_contracts_and_access.py `
  tests/test_p7_report_expansion.py tests/test_p7_api_contract.py `
  tests/test_p7_cost.py tests/test_p7_sources.py tests/test_p7_context.py -q
python -m pytest tests/test_p7_read_model_integration.py `
  tests/test_p7_report_integration.py tests/test_p7_context_online_integration.py `
  -m integration -q  # 需真实 PG 与原件样本
```

## 8. 文件清单

新增：

- `backend/app/p7/{__init__,contracts,cursor,access,events,read_model,report,cost,sources,context,api,legacy}.py`
- `backend/app/api/routers/p7.py`
- `backend/tests/test_p7_contracts_and_access.py`
- `backend/tests/test_p7_report_expansion.py`
- `backend/tests/test_p7_api_contract.py`
- `backend/tests/test_p7_cost.py`
- `backend/tests/test_p7_sources.py`
- `backend/tests/test_p7_context.py`
- `backend/tests/test_p7_read_model_integration.py`
- `backend/tests/test_p7_report_integration.py`
- `backend/tests/test_p7_context_online_integration.py`

修改：

- `backend/app/gating/identity.py`：新增六个 P7 权限。
- `backend/app/config/models.py`：新增 `p7.enabled`、`runs.context_audit_*`，要求 `p7` 依赖 `governance.enabled`。
- `backend/app/main.py`：挂载 P7 路由、暴露 `app.state.p7_enabled`。
- `backend/app/api/routers/runs.py`：P7 开启时旧 run 端点套用同一鉴权；创建时冻结上下文审计开关/策略版本。
- `backend/app/diligence/online.py`：归因请求体改用共享构造器；审计开启时发送前写审计，失败不发。
- `backend/app/gating/report_api.py`：P7 开启时旧报告端点改用解耦的读取鉴权。
- `backend/app/runs/repository.py`：`request_cancel` 增加可选写事务内授权钩子。
- `backend/app/workflow/repository.py`：`resume` 增加同一钩子。
- `backend/config.yaml`：`/api/v1/p7` 加入超时豁免（覆盖 SSE）；新增 `p7.enabled: false` 与 `runs.context_audit_*`。
- `backend/tests/p6_support.py`：P6 测试夹支持显式 `p7` 段（默认关闭，旧测试不变）。
