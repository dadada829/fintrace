# P7 前端 F2 前置：同源入口、SSE、缓存与创建授权

- 日期：2026-11-04（Asia/Shanghai）
- 状态：**F2 必要前置工程完成**；F2 页面、实时状态机与创建/取消/恢复交互已在 [F2 实施记录](2026-11-04-p7-frontend-f2.md) 中完成并验收。本文保留前置范围与证据，不重复 F2 成绩。
- 依据：[P7 前端实施方案](../plans/2026-11-02-p7-frontend-implementation-plan.md) §5、§6.3；[F0 记录](2026-11-02-p7-frontend-f0.md) §4；[ADR-0070](../adr/0070-p7-input-authorization-and-budget-ceiling.md)。
- 工作区：`.worktrees/p7-frontend-f0`；未提交、未推送、未合并；正式业务数据未改。

## 1. G-01/G-02/G-03 的处理

不通过放宽后端 `same_origin`、鉴权或来源校验来“修代理”。

| 缺口 | 处理 | 验证 |
| --- | --- | --- |
| G-01：Next rewrites 改写 Host，同源 POST 被 403 | 新增 `scripts/p7_same_origin_proxy.py`：保留浏览器 `Host`，`/api/v1/*` 转 FastAPI，其余转 Next；后端仍按 `Origin==Host` 判断。Next rewrites 降级为只读本地预览入口 | 经代理创建 202、取消 202、恢复终态 409；跨来源仍 403 |
| G-02：认证 JSON 无 `no-store` | 后端新增 `NoStoreAuthenticatedJsonMiddleware`（有 Authorization 且响应 JSON 时加 `Cache-Control: no-store`/`Vary: Authorization`）；代理对认证 JSON 再兜底 | 真实 API header 与代理探针均为 no-store |
| G-03：Next 转发 30s 截断 SSE | 代理以无读超时的流式转发承载 SSE，显式处理 chunked、上游终止与客户端断线 | 受控上游 7 事件/35.0s 后 `: terminal`；真实终态 run 0.25s 追平；客户端中途断开后代理继续服务 |

代理不是生产部署本身：生产应由同源反向代理（Nginx/Caddy/受控入口）承担同一语义；本脚本是可复跑的开发/验收实现，已验证不注入令牌、不改业务正文、不把后端地址带给浏览器。

## 2. 创建前置：输入枚举、授权与预算天花板

新增 [ADR-0070](../adr/0070-p7-input-authorization-and-budget-ceiling.md) 与迁移 `backend/migrations/versions/20261104_1200_p7_input_grants.py`：

- `diligence_input_grants(input_sha256, principal_id, budget_limits, version, granted_by, created_at)`；
- 无授权行 fail-closed（404，不区分输入不存在/无授权）；
- `GET /p7/inputs` 只返回当前主体可用输入的摘要与天花板，不返回事实/来源正文；
- 创建在**同一写事务**内重读主体、授权行（`FOR SHARE`）、输入摘要，并逐维校验 `requested <= ceiling`；超限 422，不静默截断；
- 受信任登记走 `scripts/p7_input_authorize.py`，不新增 Web 授权入口；
- 开发环境 `p7_frontend_dev_stack.py setup/add-pdf-input` 自动为 `fe-owner`/`fe-peer` 登记授权；合成几何夹具自行登记。

实测：

- 预算 `tokens=1` 对天花板 0 → 422 `SYS_1001`，`details.over_budget.tokens={requested:"1",ceiling:"0"}`；
- 未授权输入 → 404，不能仅凭 `input_sha256` 创建；
- 输入枚举返回 4 条隔离输入，含 entity/期间/文档数/天花板。

## 3. 同源入口验证

```text
p7_proxy_probe.py
  PASS JSON: Host/Origin 保留，Cache-Control: no-store
  PASS SSE: 35.0s, 7 events, : terminal
  PASS short terminal: 0.20s
  PASS client disconnect: 代理仍可服务

frontend integration proxy.test.ts: 6/6
  no-store; 创建预算超限 422（非 Origin 403）；取消 409；恢复 409；跨来源 403；真实 SSE terminal
```

真实 API 集成（3000 代理入口）：`real-api.test.ts` **17/17**、`reports.test.ts` **14/14**；`proxy.test.ts` **6/6**。Next rewrites 直连模式仍保留 1 个 expected fail（G-01 直连限制），不作为生产/验收成绩。

## 4. 可由 F2 真实接入的部分

- 任务列表/详情已有 `GET /p7/runs`、快照、事件分页与真实 SSE 契约；同源代理可承载长连接。
- 创建：`GET /p7/inputs` 可生成输入选择；预算表单可显示/限制到服务端天花板；`POST /p7/runs` 已通过代理验证 Origin 与预算检查。
- 取消/恢复：P7 路由已有权限、版本/状态语义；代理可承载请求并返回 202/409。
- 前置之后的页面/状态机/命令交互与实测见 [F2 实施记录](2026-11-04-p7-frontend-f2.md)；本文不把前置写成 F2 全部完成。

## 5. 复跑

```powershell
# 代理探针（不依赖 Next/业务库）
python scripts/p7_proxy_probe.py

# 代理集成（需隔离后端 + 代理 3002）
$env:FINTRACE_DEV_MANIFEST="<manifest>"
$env:FINTRACE_PROXY_ORIGIN="http://127.0.0.1:3002"
cd frontend; npx vitest run --config vitest.integration.config.ts tests/integration/proxy.test.ts

# 迁移 SQL 冒烟：见实施记录；正式迁移仍应在目标库执行并核对 alembic head
```

## 6. 边界

- 未在真实生产反向代理/负载均衡上验收；本轮代理是 Python 标准库实现，适合开发/验收，不作为生产部署组件。
- 未验证 HTTP/2、TLS、代理缓冲、超时/限流等生产配置。
- `GET /p7/inputs` 未做分页；当前隔离输入量为 4，正式输入量上升前需补游标。
- 未改变 F2 的正式退出条件；F2 页面/实时状态与命令交互的结果另见 [F2 实施记录](2026-11-04-p7-frontend-f2.md)。
