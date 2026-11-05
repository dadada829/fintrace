# P7 F3 验收证据

- 日期：2026-11-04 至 2026-11-05
- 候选：工作树 `.worktrees/p7-frontend-f0`，分支 `codex/p7-frontend-f0`，HEAD `ee866fd1` + 未提交改动；Chrome `156.0.8078.81`；puppeteer-core 25.16.0（仓库外）。
- 隔离 schema：`p7_fe_dev_cea8fda1ebe54f938769a646eee5b6f3`。
- 入口：同源代理 `http://127.0.0.1:3010` → Next `3001` / FastAPI `8003`。
- 边界：F4、正式 100/20 引用矩阵、10 个 holdout、生产代理/TLS/HTTP2/限流未执行；本目录不是这些门的替代。

## 1. 文件

| 路径 | 内容 |
| --- | --- |
| `browser-user-perspective/checks.json` / `scope.json` | 2026-11-05 用户界面最终候选 19/19；只读真实页面与浏览器内拦截创建请求，未新增模型调用 |
| `browser-user-perspective/after-*.png` | 正文优先、创建交付选择、任务卡片与详情、审批历史、手机正文与创建页 |
| `browser/browser-check-f3.json` | F3 主流程 34 项原始结果 |
| `browser/desktop-01-report.png` | 创建者直接阅读报告与签核状态 |
| `browser/desktop-02-replay.png` | 冻结水位回放、尝试、费用、上下文 |
| `browser/desktop-03-approvals.png` | 工具许可/报告签核分区与待办 |
| `browser/desktop-04-approved.png` | 审批批准后的服务端状态 |
| `browser/desktop-05-signoff.png` | 报告内容签核历史 |
| `browser/mobile-01-tasks.png` … `mobile-04-approvals.png` | 390×844 任务/报告/回放/审批 |
| `browser-check.log` | F3 浏览器控制台原始输出 |
| `browser-report-quality/created-run.json` | 前端创建的真实报告 run id 与终态 |
| `browser-report-quality/browser-check.json` | 报告正文交付质量 22 项原始结果 |
| `browser-report-quality/desktop-1440x900-00-create-filled.png` | 前端创建页填写模型预算 |
| `browser-report-quality/desktop-1440x900-00-created-task.png` | 前端创建后任务成功、可阅读报告 |
| `browser-report-quality/desktop-1440x900-01-report-top.png` | 报告首屏与正文开头 |
| `browser-report-quality/desktop-1440x900-02-report-body.png` | 六节正文、数值/计算/规则入口 |
| `browser-report-quality/desktop-1440x900-03-report-metrics.png` | 可展开的 17 个计算依据 |
| `browser-report-quality/mobile-390x844-01-report-body.png` | 手机正文与无横向溢出 |
| `browser-report-quality/desktop-1440x900-04-legacy-no-reader.png` | 历史无正文报告明确提示 |
| `f2-regression/browser-check-f2.json` | F2 任务/SSE/创建/取消回归 38 项 |
| `f2-regression.log` | F2 回归原始输出 |
| `f1-regression/browser-check-real.json` | F1c 真实 PDF 回归 32 项（历史同工作树结果） |
| `f1-regression/browser-check-source-identity.json` | HTML/PDF 来源身份一致性 2 项（历史结果） |
| `f1-regression.log` / `f1-source-consistency.log` | F1 回归原始输出 |
| `f1-regression/*.png` | 真实 PDF/来源身份截图 |

## 2. 数据来源

- 尽调 run/报告：`seed-runs` 经真实 P7 创建 API 生成；报告由真实 P5 八阶段工作流发布。
- **报告正文质量样例**：2026-11-05 由前端 `/tasks/new` 选择 Apple Inc. 输入并显式填写 `30000 tokens / 1 工具调用 / 2 重规划`，经后端真实 `deepseek-flash` 调用、正文校验、P5 发布后由创建者页面阅读；run `fb3369bc-4a34-42da-8c79-8e17d3aafe11`，报告产物 `fd927eca-8695-5ee3-9491-b78987da0bdf`，发布摘要 `706dbd8daf78ef1946f19307af00be365bd15b183dee09b24a127b6867f58fac`，用量 7609/8596/16205 tokens。
- 样例是受限报告：只有 Apple 年度主表事实，R05～R12、同业、审计意见、会计政策等未评估；正文明确列出待补材料，不把任务成功写成全面尽调。
- 审批：通过既有治理请求入口创建 `import_document` L2 待办，执行端为本地假 MCP；不触发外部发送、付费工具或导出。
- 报告签核：`grant-signoff` 显式授予 `read+signoff` 后，通过 P7 签核端点提交；属工程内容决定。
- manifest 的 `report_grants` 仅为测试索引；新 schema 的创建者 `read` 授权由发布事务自动写入，未运行 `grant-reports`。
- 合成回放：`fixture_runs.synthetic_replay = 9a740b08-996f-4109-bd40-8d6d791f18b6`，2108 个持久事件，含失败后成功的两次尝试；仅用于分页/尝试重建工程验证，不计入真实业务或 holdout。
- 过期审批：夹具把 `expires_at` 推到过去，状态/历史由真实读模型返回。
- 响应丢失：浏览器在真实 POST 已返回后由页面 fetch 抛错，验证 UI 查询权威状态；不是 socket 层断包。

## 3. 复跑

```powershell
# 后端
cd backend
python -m pytest tests/test_p7_run_operations.py tests/test_p7_contracts_and_access.py `
  tests/test_p7_api_contract.py tests/test_p7_input_access.py tests/test_p7_no_store.py `
  tests/test_p7_source_html.py tests/test_p7_cost.py tests/test_p7_context.py `
  tests/test_p7_sources.py -q
python -m pytest tests/test_p7_read_model_integration.py tests/test_p7_report_integration.py `
  tests/test_p7_approval_read_integration.py -m integration -q
python ../scripts/export_p7_openapi.py --check
python ../scripts/p7_proxy_probe.py

# 前端
cd frontend
npx tsc --noEmit
npx eslint .
npx vitest run
$env:NEXT_TELEMETRY_DISABLED=1; npx next build

# 真实 API
$env:FINTRACE_DEV_MANIFEST="<manifest>"
$env:FINTRACE_WEB_ORIGIN="http://127.0.0.1:3010"
$env:FINTRACE_PROXY_ORIGIN="http://127.0.0.1:3002"
$env:FINTRACE_SAME_ORIGIN_PROXY=1
npx vitest run --config vitest.integration.config.ts tests/integration/real-api.test.ts `
  tests/integration/reports.test.ts tests/integration/proxy.test.ts `
  tests/integration/f2.test.ts tests/integration/f3.test.ts

# 浏览器
$env:P7_PUPPETEER_MODULE="file:///<puppeteer-core.js>"
node ../scripts/p7_f3_browser_check.mjs "<manifest>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/browser"
$env:P7_WEB_ORIGIN="http://127.0.0.1:3010"
$env:P7_F2_TERMINAL_RUN="94c9d54f-d6f0-468f-b9ec-e2cf88ae0db6"
node ../scripts/p7_f2_browser_check.mjs "<manifest>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/f2-regression"
node ../scripts/p7_frontend_report_create.mjs "<manifest>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/browser-report-quality"
node ../scripts/p7_report_quality_browser_check.mjs "<manifest>" "<new-run-id>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/browser-report-quality"
node ../scripts/p7_f1c_real_check.mjs "<manifest>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/f1-regression"
node ../scripts/p7_source_consistency_check.mjs "<manifest>" "docs/implementation/2026-11-04-p7-frontend-f3-evidence/f1-regression"
```

## 4. 结果

| 套件 | 通过/失败/跳过 |
| --- | --- |
| 后端 P7 定向单元（9 文件） | 102 / 0 / 0（F3 历史） |
| 后端报告成文单元 | 2 / 0 / 0 |
| 后端 P7 真库集成（3 文件） | 17 / 0 / 0（F3 历史） |
| 后端相关集成（P7 读模型/报告/成文、P5 workflow/foundation） | 29 / 0 / 0 |
| 前端单元/渲染（13 文件） | 155 / 0 / 0 |
| 前端真实 API（5 文件） | 54 / 0 / 0 |
| 报告质量浏览器 | 22 / 22 |
| 前端创建真实任务 | 3 / 3 |
| 浏览器 F3 主流程 | 34 / 0 / 0（历史同工作树） |
| 浏览器 F2 回归 | 38 / 0 / 0 |
| 浏览器 F1c 真实 PDF 回归 | 32 / 0 / 0（历史同工作树） |
| HTML/PDF 来源身份一致性 | 2 / 0 / 0（历史同工作树） |
| TypeScript / ESLint / Next build / OpenAPI / ruff / 代理探针 | 本轮 TypeScript、ESLint、build、ruff 通过；其余为 F3 历史结果 |

完整后端 pytest 套件因工作树缺少 `backend/var/samples/other-b1-followup/wb-2024.htm` 等历史样本而出现大量 setup error，未计为通过；本轮以定向单元/集成、真实 API 和浏览器结果为准。

## 5. 未覆盖

- 真实 P5 run 的多次尝试、真实账单/多币种/跨 run 回执、真实上下文压缩审计产物；
- socket 层响应丢失、两标签页并发审批/签核；
- 生产反向代理/TLS/HTTP2/限流；
- 正式 100/20 引用矩阵、10 个 holdout、F4 集成验收；
- 样例仅覆盖 Apple 年度主表事实；R05～R12、同业、审计意见、会计政策、现金完整组成项仍缺材料/判断标准，不是完整尽调。
