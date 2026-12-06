# FinTrace 前端（P7）

Next.js 16 App Router + TypeScript。实施依据见
[P7 前端实施方案](../docs/plans/2026-11-02-p7-frontend-implementation-plan.md)，
F0 交付与验证见 [F0 实施记录](../docs/implementation/2026-11-02-p7-frontend-f0.md)。

## V1 本地入口

从仓库根目录打开两个 PowerShell 终端。后端使用本地部署提供的配置、资料与访问令牌。

```powershell
cd frontend
npm run build -- --webpack
npm run start
```

```powershell
# 仓库根目录。按本地后端实际监听地址修改 --backend
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_same_origin_proxy.py --listen 127.0.0.1:3002 --frontend 127.0.0.1:3000 --backend 127.0.0.1:8000
```

打开 [本地工作台](http://127.0.0.1:3002)。财报问答和上传沿用产品会话，尽调、审批与签核沿用 P7 内存令牌。浏览器中的产品 Cookie 由后端签发。测试写操作或 SSE 时使用同源代理入口。

开发时可用 `npm run dev -- --webpack` 并直接打开 3000 端口查看页面。录屏时通过同源代理访问 `next start`，以避免开发服务器的热更新 WebSocket 中断页面初始化。

| 页面 | 现有真实接口 |
| --- | --- |
| 财报与获取 | `/product-session`、`/product-documents`、`/documents`、`/ingest-jobs/{id}`、`/documents/{id}/processing`、`/report-acquisitions` 与候选、确认、继续、取消接口 |
| 财报问答 | `/answers`、`/conversations` 与轮次、`/memory-preferences`、授权原件 `/product-documents/{id}/source-pdf` |
| 创建与任务 | `/p7/inputs`、`/p7/inputs/from-document`、`/p7/report-writer`、`/p7/preparation-options`、`/p7/preparations` 及确认和启动、`/p7/runs` 及快照、事件、SSE、回放 |
| 报告与治理 | `/p7/runs/{id}/report`、引用、计算依赖与原件接口、`/p7/approvals`、`/p7/signoffs` |

创建页从 `/p7/report-writer` 读取成文配置是否可用。从上传材料交接需要审核登记的 A 股年报、映射到当前 P7 操作者的产品会话，以及配置 `p7.upload_input_policy_file` 和 `p7.upload_input_policy_sha256`。初次登记使用该文件内的业务政策、资源上界和预算上限。创建事务重新核对文档权限、版本、期间和成文预算。

### 上传年报审核登记

这里使用现有 `answer_synthesis.a_share_profile` 静态配置。部署审核人员持有目标库读权限，并通过已有的部署流程发布配置。`--reviewer` 用于回执标识，实际授权沿用数据库和部署文件的权限。普通操作者可上传和确认发行主体，使用管理员授予的产品会话和 P7 创建权限提交尽调。普通操作者没有发布审核配置的权限，也没有用于授予原件审核资格的 Web API。

1. 上传原件并等待 Fact 作业成功。运营审核人员独立取得同版官方 PDF，复核封面、证券市场和代码、财年、版本及非金融行业依据。审核请求的字段见 [工程复验样例](../scripts/fixtures/p7_annual_cold_reference.json) 中的 `review` 对象。
2. 指定现有部署 YAML、审核请求、官方 PDF 及两个新输出文件。将 `FINTRACE_ENV` 和 `FINTRACE_DATABASE_URL` 显式设为目标隔离实例。命令以只读事务比对保留原件字节、已摄取版本、稳定发行人标识及年度事实，用库内实际 ID 生成现有配置所需的登记。审核回执包含审核人、依据、时间、原件身份和新 YAML 摘要。
3. 通过现有部署流程将新 YAML 设为 `FINTRACE_CONFIG_FILE` 并重启服务。已有配置的审核条目和能力开关保留。首次登记默认启用营业收入及同报告同比，其余实验能力沿用默认值。现有生产环境开关仍会拒绝启用 A 股实验配置。
4. 普通操作者从导入页打开「核对尽调登记」。服务端用 `/p7/inputs/from-document` 复核当前文档及审核资格，然后按已登记政策建立输入。创建时复核同一份材料和当前治理权限。

### 空库复验

需要带项目所需扩展的本机 PostgreSQL、后端 venv 和 Chrome。先在 `frontend` 用锁定依赖构建。以下是飞科电器 2024 的分阶段命令。先上传，再由审核人员独立执行同一个运营命令，最后通过正常部署配置继续。`--official-pdf` 应指向审核人员拿到的官方副本。

```powershell
$out = "tmp/fintrace-cold-$(Get-Date -Format yyyyMMdd-HHmmss)"
$official = "backend/var/fintrace-v1-v0b-preflight/603868-2024.pdf"
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_empty_library_check.py --upload-only `
  --case flyco-2024 --out $out --unreviewed-pdf backend/var/fintrace-v1-v0b-preflight/603868-2023.pdf

$env:FINTRACE_ENV = "test"
$env:FINTRACE_DATABASE_URL = (Get-Content "$out/private/server.json" -Raw | ConvertFrom-Json).database_url
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_review_annual_pdf.py `
  --config "$out/private/base-config.yaml" --request "$out/review-request.json" `
  --official-pdf $official --reviewer "local-deployment-review" `
  --output "$out/private/reviewed-config.yaml" --receipt "$out/source-review.json"

& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_empty_library_check.py --out $out `
  --reviewed-config "$out/private/reviewed-config.yaml"
```

脚本从 `template0` 新建数据库、迁移到 head、启动 `next start` 和同源代理。正文使用本地 HTTPS 模型替身，问答与事实生产走实际确定性路径。复验欧普时换用 `--case opple-2024` 和 `603515-2024.pdf`，可以省略第二份未审核 PDF。脚本保留数据库和回执，`private/` 含本地验收凭据。

浏览器复测从仓库根目录执行。若 Chrome 不在默认位置，可设置 `FINTRACE_BROWSER`。输出放在仓库的忽略目录。

```powershell
node scripts/acquisition_browser_check.mjs --base http://127.0.0.1:3000 --out tmp/fintrace-v1-acquisition
node scripts/p7_v1_browser_check.mjs <manifest> http://127.0.0.1:3002 tmp/fintrace-v1-browser
```

获取浏览器脚本使用合成候选和错误响应。P7 浏览器脚本使用本地隔离后端复验任务、回放与续读，并独立重放已有的已校验模型成文回执，用于验证六节正文和证据导航。成文回执重放无需调用模型。开发模式下也可将 `FINTRACE_RENDER_ORIGIN` 设置为 Next 直连地址，让脚本只对 API 走同源代理。

### 正文发布门槛复验

沿用飞科电器 2024 空库复验留下的隔离数据库与已审核原件。`--reviewed` 指向包含 `source-review.json` 和本地部署私有配置的目录，默认使用 `tmp/fintrace-v1-reviewed-flyco-2024-02`。数据库应为本机独立的 `fintrace_cold_*` 实例。每轮新建独立存储目录和 Run，保留既有回执。使用 `--browser` 前先在 `frontend` 完成构建。

```powershell
$publicationCheck = "tmp/p7-publication-$(Get-Date -Format yyyyMMdd-HHmmss)"
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_publication_check.py --out $publicationCheck --browser
```

从已提交候选运行。本地 HTTPS 替身执行三条失败与一条成功用例。`summary.json` 绑定提交、脚本、审核配置、隔离配置和原件摘要，并记录各 Run 的发布结果。`--browser` 同时验证本次六节正文、第 64 页原件和历史 v3 正文的只读兼容。替身运行无需模型密钥。

真实模型冒烟需要明确授权。调用前查验 `gpt-5.4-mini-2026-03-17` 的官方可用性和标准单价，把核实的每百万输入与输出 token 美元单价传给 `--openai-prices`。以下示例对应 0.75 和 4.50 美元。模型版本固定，输入上限 22,000 token，输出上限 8,000 token，最坏费用上限 0.0525 美元。当前候选的浏览器通过回执和 `FINTRACE_SMOKE_OPENAI_API_KEY` 均为启动条件。脚本复核本地证据包摘要后仅发送一次，按返回用量估算费用。请求结果或费用不明时保留待对账回执。

```powershell
$passingMatrixSummary = Join-Path $publicationCheck "summary.json"
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_publication_check.py --authorize-openai $passingMatrixSummary --openai-prices 0.75 4.50 --out "tmp/p7-openai-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

飞科 TokenFlux 方向校验可从原 Run 的结算回执离线复现。原句引用同一合并现金流量表的 2024 年和 2023 年两格。原段落通过后，完整原稿仍因独立的无效事项引用被拒绝。以下复验从隔离库读取原稿，无外部模型调用。

```powershell
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_direction_replay.py
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_publication_check.py --local-worktree --tokenflux --browser --out "tmp/p7-direction-matrix-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

整稿离线诊断逐段使用发布校验，先隔离事项引用，再检查被引用错误遮住的数值错误。writer 提供正文可引用的事项别名，规则内部计算和政策阈值由报告的结构化区域展示。复验用同一冻结尽调输入运行原四项矩阵，并追加原稿、修正版、未知事项引用和缺证据的规则数值四个本地用例。浏览器核对修正版六节正文及第 64、67 页原格。

原稿逐段回放覆盖 14 段。新校验下首轮有 5 段被拒，引用对齐后仍有 3 段数值问题和 1 段规则状态问题，修正版逐段错误为零。R04 独立负例保持修正版的章节和引用，只把缺少毛利数据的「未评估」改成「未触发」。离线矩阵不使用外部模型。

```powershell
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_original_repair.py --out "tmp/p7-original-diagnostic-$(Get-Date -Format yyyyMMdd-HHmmss).json"
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_publication_check.py --tokenflux --repair-replay --browser --out "tmp/p7-repair-matrix-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

TokenFlux 真实复验需要本次明确授权、同一提交的九项矩阵回执和当前分组报价。报价 JSON 放在忽略目录，字段为 `model`（`deepseek-flash`）、`group`、`verified_on`（当地日期 `YYYY-MM-DD`）、`source`（TokenFlux 官方报价页）、`billing_unit`（`credits` 或 `USD`）、`per_million`（`input`、`cache_read`、`cache_write`、`output`）、`fixed_per_request` 和同单位的 `approved_ceiling`。最坏费用按 22,000 输入 token 计入输入和两项缓存费率，再计入 8,000 输出 token 和单次固定费用。报价或授权缺失时，真实复验停在创建 Run 之前。

```powershell
& backend/.venv/Scripts/python.exe -X utf8 scripts/p7_report_publication_check.py --authorize-tokenflux $passingTokenFluxMatrixSummary --tokenflux-quote tmp/p7-tokenflux-current-quote.json --out "tmp/p7-tokenflux-smoke-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

### V1 验收记录

- 类型检查与 Lint 通过，前端单测 201 项通过。隔离真实 API 集成串行复验 53 项通过、1 项跳过。
- P7 浏览器通过同源入口复验八阶段任务、历史规则底稿、预算拦截和权限反馈。终态 Run 从游标 1 接续，155 条事件连续，浏览只读回放的前后水位相同。后端 P7 契约测试 16 项通过。
- 使用已授权的欧普照明 2024 年报在隔离环境复验同会话营业收入与同比。第 75 页本期和比较期均能打开原格。复杂披露的第 112 页为段落区域，第 113 页为整页定位。披露使用本地模型替身，外部付费调用为零。
- 年报获取 12 个浏览器场景使用合成候选。另有 4 项后端定向集成测试通过，涉及确认、缺候选及成文发布链路，其中使用供应商替身。现有模型成文回执用于报告排版和引用复验。
- 上一轮 Webpack 构建完成页面生成后，Next.js 安全门令命令以非零退出。本轮将 Next.js 锁定到 16.4.5 后，同一构建命令退出码为 0。
- 欧普照明 2024 从 `template0` 冷启动验收退出码为 0。上传写入 223 条事实，同会话查到营业收入 7,096,343,305.89 元和同比 −8.96%，第 75 页两列原格可回查。Run `16429287-ce88-4f1b-a3a2-5b807aa1ba22` 的 159 条事件连续，发布一次，六节正文使用本地 HTTPS 模型替身生成并通过服务端校验。该轮审核身份由验收脚本绑定。
- 第二家公司工程复验通过。飞科电器 2024 与巨潮资讯原件字节一致，空库上传写入 214 条事实。只读审核登记后，同会话查到营业收入 4,147,209,853.76 元和同比 −18.03%，第 64 页两列原格可回查。Run `6673aa8b-b9e8-4146-b59d-fe9e2f53cba1` 使用本地 HTTPS 模型替身生成六节正文，校验后发布一次，续读水位 159。欧普回归也通过同一登记流程，新 Run `179c0c72-4c77-45e9-aabd-6585de68e6f9` 发布一次。飞科 2023 可读原件但未获审核，登记返回 422。错误版本或摘要均返回 422，正例提交前尽调 Run 数为零。正式独立验收和供应商模型验证仍单列。

## 边界

- FastAPI 是唯一业务 API 与权限执行点；前端不复制审批、财务计算或预算规则。
- 浏览器只请求同源 `/api/v1/*`，只读预览可由 `next.config.ts` 的 rewrites 转发到 `FINTRACE_API_ORIGIN`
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
