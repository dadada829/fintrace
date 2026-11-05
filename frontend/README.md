# FinTrace 前端（P7）

Next.js 16 App Router + TypeScript。实施依据见
[P7 前端实施方案](../docs/plans/2026-11-02-p7-frontend-implementation-plan.md)，
F0 交付与验证见 [F0 实施记录](../docs/implementation/2026-11-02-p7-frontend-f0.md)。

## 边界

- FastAPI 是唯一业务 API 与权限执行点；前端不复制审批、财务计算或预算规则。
- 浏览器只请求同源 `/api/v1/*`，由 `next.config.ts` 的 rewrites 转发到 `FINTRACE_API_ORIGIN`
  （服务端环境变量，默认 `http://127.0.0.1:8000`，不进入浏览器产物）。
- 操作者令牌只在标签页内存中（`lib/auth/session-store.ts`），不进 URL、Web Storage、Cookie、日志；
  刷新后需重新认证。401 清空会话；身份切换中止在途请求并丢弃迟到响应。
- 响应经 zod 运行时校验（`lib/api/schemas.ts`）；`schema_version` 不匹配显示“版本不兼容”。
  金额与时间保持字符串，不经 `Number` 重新计算。
- 状态规范在 `lib/ui/states.ts`；服务错误不会显示为“无可见记录”。

## 目录

```text
app/              页面入口、布局与错误边界（F0：/tasks）
features/tasks/   任务列表
lib/api/          类型化请求、响应校验、错误分类
lib/auth/         内存会话
lib/ui/           状态规范与展示格式化
components/       共享外壳、认证表单、状态组件
contracts/        后端 OpenAPI 快照（scripts/export_p7_openapi.py 生成，勿手改）
tests/            单元/契约测试；tests/integration 为真实 API 检查
```

## 命令

需要 Node ≥ 22.12。建议设置 `NEXT_TELEMETRY_DISABLED=1`（部分沙箱环境下遥测配置写入会使构建失败）。

```bash
npm ci
npm run typecheck && npm run lint && npm test && npm run build
python ../scripts/export_p7_openapi.py --check   # 契约快照与当前后端一致
```

真实 API 检查（隔离 schema，见 `scripts/p7_frontend_dev_stack.py` 文档字符串）：

```bash
python scripts/p7_frontend_dev_stack.py setup                       # 输出 manifest 路径
python scripts/p7_frontend_dev_stack.py serve --manifest <M>        # 另开终端，在 backend/ 下
python scripts/p7_frontend_dev_stack.py seed-runs --manifest <M>
npm run build && npm run start                                      # 另开终端，在 frontend/ 下
FINTRACE_DEV_MANIFEST=<M> npm run test:real-api
python scripts/p7_frontend_dev_stack.py teardown --manifest <M>
```
