# FinTrace

截至 2026-11-08，**other 的 B2、B3 整体验收关闭（用户确认），B4 首批三类现金支付验收通过**。**B5.1 贷款与存款、B5.2 净利息的独立与隔离真库验收通过**。手续费的表格及原文金额回查已接通，开发正例与独立覆盖仍有缺口；收入、支出和净额独立覆盖仍为 0/2、1/2、0/2 家。WR/F-03、正式评测与生产启用单列。见[B5 当前记录](docs/implementation/2026-11-07-other-table-b5.md)。

**P5 ADR-0066开发验收（2026-10-29）**：ADR-0066开发路径已接通：六成本视图4差异提醒／2 clear，双八阶段及43／43完整分母通过，未评估0；29定向及完整快速门通过。99标签、P3冻结、12视图原生抽取缺口及独立样本／阈值门保持，模型费用0。见[最终记录](docs/implementation/2026-10-29-p5-qualified-cost-acceptance.md)。

**P5 R10真实来源登记（2026-10-28）**：工程账户已恢复，32来源实际登记及独立reader回查完成：18 HTML／14 XML、941字段块，32成功作业另保留1历史失败。2／5／6项检查通过；原269包不改，事实／向量／模型增量0。完整画像、集团及可得性资格仍开放，Gold74。见[阶段记录](docs/implementation/2026-10-28-p5-r10-profile-runtime-registration.md)。

**P5 R02／R03小计来源准备（2026-10-28）**：两份SAP完整20-F、24源格和8视图已备好，7项检查通过；一处超相对容差差异保留原文舍入限定，同期跨原件版本禁止拼接。后继99文件／51家族、曝光202、保护交集2；人工判断为空，Gold74、容差及R10名单不变，工程账户暂缓期间连续推进。见[阶段记录](docs/implementation/2026-10-28-p5-r02-r03-source-preparation.md)。

**上传工作台与授权问答（2026-10-28）**：上传自动索引、主体识别、事实生产及引用问答已完成开发验收；提供 `/upload`，真实三原件9572向量／206事实，预算预留¥2.13／¥5。文字证据不足和生产边界保留，见[最终记录](docs/implementation/2026-10-28-upload-processing-acceptance.md)。

**P5 R10 持股更新阶段（2026-10-27）**：接续取得14份13G XML和3份前置8-K，原10项队列关闭；29报告人行／941原文路径、15检查通过，后继89文件／48家族。新增5主体排除、累计162，CRM／IBM保护交集2保持；控制集团／画像／同业准入仍0，Gold74、写库／模型0。见[阶段记录](docs/implementation/2026-10-27-p5-r10-ownership-updates.md)。

**P5 R10 控制事件阶段（2026-10-27）**：核对349条申报元数据、取得7份8-K及1份正式章程，11来源命题、16检查通过；后继72文件／48家族。新增1主体排除，CRM／IBM保护交集2保持；10条后续持股原文待查，集团／画像／同业准入仍0，Gold74、写库／模型0。见[阶段记录](docs/implementation/2026-10-27-p5-r10-control-events.md)。

**P5 R10 主线接续（2026-10-27）**：固定四案代理原件4/4补齐，12条控制上下文及4个日期分量、15检查通过；后继64文件／48家族。完整画像／集团／同业准入仍0，成本缺口保持；新增IBM旁及保护交集，与CRM合计2，旧密封名册不改。Gold74、模型／写库0，生产关闭。见[接续记录](docs/implementation/2026-10-27-p5-r10-control-resume.md)。

**上传事实功能最终开发验收关闭（2026-10-27）**：F-12报告核验状态传递及F-13范围拒绝已修复；新输入v2／报告v3，旧版逐字重放保留。两份真实上传产物按年度范围151事实进入两条8/8工作流，49数字／35源格引用核对通过；72定向／8真库及完整门禁通过，复用有效上传86／26和191事实证据。报告明确degraded／未评估，原85未验证缺口仍保留，生产关闭。见[关闭记录](docs/review/2026-10-27-upload-facts-final-acceptance-evidence/README.md)。

面向财报尽调的高可靠 Agent 系统。

项目目标：输入一份年报 / 招股书 / 监管问询函，输出**每个数字都可锚定、每条结论都可回溯到原文坐标**的风险清单与财务异常报告。

> 定位说明：这不是一个"RAG 问答应用"。系统的差异化在于 **确定性内核 + LLM 外壳**：
> 数字与规则由确定性代码负责，LLM 只做解释与归因；状态机负责可恢复的长程执行。
> RAG 只是其中一块拼图（详见 [ROADMAP.md §1 能力价值矩阵](./ROADMAP.md)）。

**当前进度（2026-11-10）**：P0/P1 和 P2 年度主表核心已关闭。P3 正文与表格词法统一使用 BM25，[F-02 验收](docs/implementation/2026-11-09-answer-calibration-handoff.md)登记范围已通过。P4 工作流工程、P5 持久业务流程、P6 本地报告导出及 P7 四页前端已有工程交付。生产启用及各阶段剩余验收见 [TODO](TODO.md) 和 [ROADMAP](ROADMAP.md)。

**前阶段进展（2026-10-26）**：R10 已完成 [Okta／CrowdStrike 四命题业务／成本意见绑定](docs/implementation/2026-10-26-p5-r10-business-review.md)：1 项实际答复、4 个具体命题、2 家公司，11 项检查通过；两案对应业务／成本待复核项已关闭，完整画像和最终控制仍待核验。[旁及曝光解析](docs/implementation/2026-10-26-p5-r10-exposure-resolution.md)明确解析 10 主体、5 名称继续保守排除，5 项检查通过；Salesforce（CRM／1108524）与 P3 保护名册有主体交集，已排除后续未见资格，原密封名单保留，正式评测前须由合格资料保管角色处理。

**当前下一步**：原10条持股原文及基准日至代理日的元数据覆盖已补齐，接续完整控制链／章程协议和画像整体复核，按具体命题核对其余必要披露，处理Okta6000股差异及多来源可得日／运行快照绑定。SentinelOne服务／库存、Rubrik许可／重大权利成本缺口保持；CRM／IBM正式未见资格由合格角色处理，旧名册不改。不重问已答业务成本命题，集团／画像／同业准入仍0，Gold74，统计参数、M4/M5及生产保持开放。

| 当前能力 | 范围与依据 |
|---|---|
| 摄取和可信事实 | HTML/PDF、扫描页 OCR、来源/持久进度与 P2 年度主表核心，见 [P1 关闭](docs/reviews/2026-09-30-p1-full-closure.md)、[P2 正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md)；季度/港股/附注扩展仍开放 |
| 基础检索 | 结构化优先、四路混合检索、融合/重排及原文回查，见[基础交付](docs/implementation/2026-10-16-p3-basic-rag-delivery.md)；未校准文本保守拒答，pro 不作为每次请求的必经步骤 |
| 可恢复编排 | PG＋asyncio 双层 Plan/Cursor、预算/unknown、API/独立 worker、SSE/取消/重启工程验收，见[最新记录](docs/implementation/2026-10-17-p4-cancel-and-live-sse.md)；工作流默认关闭，真实向量/重排及费用门未闭合 |
| 尽调业务 | [P5.1 基础](docs/implementation/2026-10-18-p5-foundation.md)与[P5.2 首链](docs/implementation/2026-10-18-p5-first-chain.md)：冻结快照、十二规则输入目录、R01～R03、数字重算/引用、离线 JSON/Markdown 和最小事务恢复；后续已补齐十二规则、同业/假设、持久八 State/API、受控在线出口和评测工具，见[本轮交付](docs/implementation/2026-10-18-p5-business-delivery.md)；真实数据/在线总验收仍开放 |

当前执行任务和所有剩余门统一维护在 [TODO](TODO.md) 与 [ROADMAP 当前状态](ROADMAP.md#当前实施状态2026-10-26)。历史标注、部分绑定和试验过程留在交付记录，不能继续作为当前“未开始”状态。

私有摄入/向量化及内容复核已有记录，[Windows 宿主隔离](docs/review/2026-10-12-host-isolation.md)已验证；私有最终来源绑定、前提/Gold 收据衔接、CentOS 三方 Boundary 及正式密封仍未闭合。P3 性能按已采纳协议 v2 将 13s 作为报告目标，其余质量/词法 50ms/可靠性等硬门保留。

HTTP 上传保留解析、切片及可选向量化；已迁移的独立实例启用自动事实生产后，会自动识别主体并调度独立事实作业，异常主体确认后自动续跑，默认旧实例行为保持。见[运行说明](docs/review/2026-10-26-upload-facts-runtime-evidence/runbook.md)。首链报告通过离线 CLI 获取；当前不提供完整尽调报告产品、前端或真实工具授权。本轮未启用线上业务、付费模型或生产迁移；过程与复现命令见[P5.2 记录](docs/implementation/2026-10-18-p5-first-chain.md)。

---

## 目录

- [快速开始](#快速开始)
- [P0 已落地的能力](#p0-已落地的能力)
- [P1 已落地的能力](#p1-已落地的能力)
- [P2 已落地的能力](#p2-已落地的能力)
- [P3 已交付的能力](#p3-已交付的能力)
- [P4 已交付的能力](#p4-已交付的能力)
- [P5 已交付的能力](#p5-已交付的能力)
- [P6 已交付的能力](#p6-已交付的能力)
- [API 约定](#api-约定)
- [如何新增一个 API 路由](#如何新增一个-api-路由)
- [配置说明](#配置说明)
- [健康检查语义](#健康检查语义)
- [质量门](#质量门)
- [目录结构](#目录结构)
- [安全设计](#安全设计)
- [文档索引](#文档索引)
- [许可证](#许可证)

---

## 快速开始

### 环境要求

| 组件 | 版本 | 必需性 |
|---|---|---|
| Python | 3.11+ | 必需 |
| uv | 0.12.21 | 必需 —— 工具版本与依赖锁一起固定 |
| Docker（含 Compose） | 任意近期版本 | 可选 —— 仅用于跑 PostgreSQL / Redis |
| `make` | — | 可选 —— 等价命令见下方 `scripts/dev.py` |

**不需要 Docker 也能跑起来**：服务在依赖全部不可用时依然会启动，只是 `/readyz` 返回 503。
这是刻意设计的（见[健康检查语义](#健康检查语义)），也便于在没有容器的机器上开发与测试。

### 安装

```bash
# 1) 安装固定版本的 uv，再检查锁并冻结安装依赖
python -m pip install uv==0.12.21
python scripts/dev.py install

# 2) 生成 .env（已存在则不会覆盖）
python scripts/dev.py env

# 3) 启动基础设施（可选，需要 Docker）
python scripts/dev.py up

# 4) 执行数据库迁移（需要 PostgreSQL 已启动）
python scripts/dev.py migrate

# 5) 启动开发服务器（热重载）
python scripts/dev.py dev
```

服务默认监听 `http://127.0.0.1:8000`，接口文档在 `/docs`。

> 装了 `make` 的话，上面命令一一对应：`make install` / `make env` / `make up` / `make migrate` / `make dev`。
>
> `dev.py install` 先运行 `uv lock --check --offline`，再执行 `uv sync --frozen --extra dev`。
> `--frozen` 单独使用不检查声明与锁是否一致，所以安装、完整质量门和提交钩子都显式检查锁。
> A 股在线探针额外执行 `uv sync --project backend --locked --extra dev --extra a-share`。
> 依赖变更时先修改 `backend/pyproject.toml`，再执行 `uv lock --project backend`，审查并同时提交两者。
> 具体决策见 [ADR-0028](./docs/adr/0028-uv-lockfile-reproducibility.md)。

默认环境为 `backend/.venv`。需要独立复验时设置 `UV_PROJECT_ENVIRONMENT` 为新目录的绝对路径，
执行 `uv sync --project backend --frozen --extra dev --python 3.11`；`dev.py` 和提交钩子会使用同一个环境。
本轮两套干净环境的命令与证据见 [P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md)。

### 验证 P0 运行底座

```bash
# 另开一个终端（服务需处于运行状态）
python scripts/smoke.py
```

这个脚本是 **P0 退出标准的可执行版本**：实测统一信封、trace 头回写与透传、
非法 trace 的注入防护、错误路径信封、配置快照脱敏。全部通过时输出 `验收通过`。

### 运行测试

```bash
python scripts/dev.py test      # 单元测试（不需要任何外部服务）
python scripts/dev.py check     # 依赖锁 + lint + typecheck + 单元/集成合并覆盖率
python scripts/dev.py cov       # 同一覆盖率门（需要真实 PostgreSQL）
```

---

## P0 已落地的能力

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 统一响应信封 | 成功 / 失败 / 异常一律 `{code, message, data, trace_id}`，由路由类**自动**套用 | `app/api/envelope.py` |
| 结构化错误码 | 分段编码（SYS/INF/DOC/RUN/GATE），三表齐全在导入期自检 | `app/errors/codes.py` |
| 全链路 TraceID | contextvar 贯穿日志与响应；外部传入会被校验（防日志注入） | `app/api/middleware/trace.py` |
| 请求级超时 | `http.request_timeout_s` 对每个请求生效，超时返回**信封** 504（`SYS_1010`）；SSE / 长连接走 `request_timeout_skip_paths` 豁免 | `app/api/middleware/timeout.py` |
| 结构化日志 | 单行 JSON、自动带 trace_id、**自动脱敏** | `app/observability/logging.py` |
| 敏感信息脱敏 | 键名（分词整词 + 复合词）+ 值模式双重匹配；容器递归而非整块抹除；**所有对外出口**（日志 / 响应 message / SSE）共用同一套规则 | `app/observability/redaction.py` |
| 三层配置 | `.env`（密钥）/ `config.yaml`（结构）/ `dynamic_config`（白名单覆盖），启动 fail-fast | `app/config/` |
| 健康检查 | liveness 与 readiness 语义分离；检查可插拔、可分关键级别 | `app/health/` |
| SSE 事件 | 统一构造，自动注入 trace_id 与业务上下文 | `app/observability/sse.py` |
| 基础设施客户端 | DB / Redis / LLM，延迟建连、失败降级不阻断启动 | `app/db/` `app/cache/` `app/llm/` |
| 迁移基线 | Alembic + pgvector / pg_trgm 扩展 + `dynamic_config` 表 | `migrations/` |

## P1 已落地的能力

P1 摄取流水线已正式关闭。扫描件 OCR 的能力和边界见下方[文档摄取](#文档摄取)说明。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 文档接入与解析 | 接收 SEC HTML / PDF，识别文本、表格和页面布局；扫描件可走 OCR | `backend/app/ingest/parser.py` `html_pass.py` `layout.py` `ocr.py` |
| 表格与来源定位 | 提取 HTML/PDF 表格、处理续表与表头上下文，保留页码、单元格和原文坐标 | `backend/app/ingest/html_tables.py` `pdf_tables.py` `continuations.py` `header.py` |
| 持久摄取任务 | 保存任务状态与进度，支持 SSE 进度回放、失败重试和中断恢复；重复文件可复用 | `backend/app/ingest/jobs.py` `store.py` `backend/app/api/routers/documents.py` |

## P2 已落地的能力

年度主表核心已正式验收关闭；季度、港股、附注及更广官方来源覆盖仍是扩展工作。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 财务事实抽取与核验 | 从 HTML、PDF、SEC XBRL 和 A 股来源生成候选事实，校验主体、期间、币种、单位及来源；冲突保留权威度与版本关系 | `backend/app/facts/pipeline.py` `extractor.py` `xbrl.py` `a_share.py` `authority.py` |
| 受控事实入库与查询 | 经 Facts Committer 写入可追溯事实，按实体、scope、期间和单位查询 | `backend/app/facts/committer.py` `query.py` `models.py` |
| 确定性财务计算 | 对合格事实做比率、增减和勾稽计算，派生结果保留输入事实引用 | `backend/app/facts/calculations.py` `validation.py` |

## P3 已交付的能力

基础 RAG 已交付。正文与表格词法统一使用 BM25，向量召回、RRF 融合与可选重排继续参与检索。[两路 BM25 实施与验收](docs/implementation/2026-11-09-bm25-switch-handoff.md) · [F-02 验收](docs/implementation/2026-11-09-answer-calibration-handoff.md)。P3 总体验收和 F-02 生产启用仍单列。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 结构化优先检索 | 可先从已核验财务事实和计算路径回答，再为文本问题构造检索计划 | `backend/app/rag/structured.py` `query_analysis.py` `facts_scope.py` |
| 多路召回与可选重排 | 正文与表格词法使用 BM25；向量召回经 RRF 融合，可按配置启用重排 | `backend/app/rag/lexical.py` `vector.py` `rrf.py` `rerank_stage.py` |
| 证据回查与充分性判断 | 返回带来源定位的证据包，回查原文并标记证据不足或评分未校准 | `backend/app/rag/models.py` `hydration.py` `source_eligibility.py` `evaluation.py` |

## P4 已交付的能力

持久工作流及零模型工程验收已交付；真实供应商能力、费用硬界及真实向量/重排全链仍待验，生产默认关闭。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 可恢复的 Plan/Cursor 工作流 | 用 PostgreSQL 保存计划、游标、步骤状态和事件，由 asyncio worker 执行；支持租约与 fencing，避免旧执行者覆盖新状态 | `backend/app/workflow/engine.py` `repository.py` `backend/app/runs/repository.py` `worker.py` |
| 预算与未知结果管理 | 逐次调用记录用量、费用预留和回执；无法确认外部动作结果时保留 `unknown`，恢复时不盲目重发 | `backend/app/runs/budget.py` `metering.py` `recovery.py` `usage.py` |
| 运行 API、SSE 与恢复 | 提供运行状态/事件读取、活动 SSE、取消、worker 接管与重启恢复 | `backend/app/api/routers/runs.py` `backend/app/runs/runtime.py` `recovery.py` |

## P5 已交付的能力

十二条规则、八阶段持久流程和报告工具已实现；当前仍在补真实业务输入、画像与 Gold 资格，在线 M4 和正式 M5 未完成。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| 冻结输入与规则评估 | 按冻结快照和版本化规则执行确定性财务检查；假设状态与证据分开保存，未评估不当作未触发 | `backend/app/diligence/snapshot.py` `analysis.py` `plan.py` `backend/app/db/models/diligence.py` |
| 可追溯计算与证据 | 把结论绑定到事实、来源和计算输入，保留口径及拒绝原因 | `backend/app/diligence/inputs.py` `evidence.py` `peers.py` `contracts.py` |
| 持久业务流程与报告 | 持久化八个业务状态，支持本地 JSON/Markdown 报告、报告声明和评测入口 | `backend/app/diligence/store.py` `report.py` `local.py` `evaluation.py` |

当前开发 Gold 为 74 条（36 正／38 负）；R10 规模方案 A 只获准用于开发候选，不代表同业准入或生产批准。详见 [TODO 当前状态](TODO.md#当前状态与推进顺序)。

## P6 已交付的能力

治理代码、审批流程和本地报告导出工程候选已有交付；WP06/P6 总验收仍开放，真实 L2/L3 工具及生产生命周期尚未完成。

| 能力 | 说明 | 关键文件 |
|---|---|---|
| MCP 工具治理 | 通过统一客户端调用工具，按 L0～L3 风险级别施加授权与回执要求；支持受控假服务进行工程验证 | `backend/app/mcp/client.py` `types.py` `fake_server.py` |
| 人工审批与恢复 | 高风险调用可挂起等待批准、拒绝、过期或撤权；恢复时核对原调用身份和状态 | `backend/app/gating/approvals.py` `workflow.py` `report_recovery.py` |
| 防篡改审计与报告导出 | 追加式 hash-chain 审计和独立签名锚点；本地报告导出受身份、资源范围及内容签核约束 | `backend/app/gating/audit.py` `report_api.py` `report_page.py` `backend/app/db/models/report_exports.py` |

---

## 文档摄取

上传支持 SEC HTML 和 PDF。扫描 PDF 需要安装 OCR 扩展：

```bash
uv sync --project backend --frozen --extra dev --extra ocr
python scripts/dev.py migrate
python scripts/dev.py dev
```

```bash
curl -F "file=@annual.pdf" http://127.0.0.1:8000/api/v1/documents
curl http://127.0.0.1:8000/api/v1/ingest-jobs/JOB_ID
curl -N http://127.0.0.1:8000/api/v1/ingest-events/JOB_ID
curl -X POST http://127.0.0.1:8000/api/v1/ingest-jobs/JOB_ID/resume
curl http://127.0.0.1:8000/api/v1/documents/DOC_ID/tables
```

上传返回 `202` 和 `data.job_id`，任务成功后可从状态接口取得 `doc_id`。
默认摄取文本、表格和切片；在上传 URL 添加 `?embed=true` 可同时向量化，需配置 embedding 供应商。
SSE 使用任务内递增事件 ID，断线后发送 `Last-Event-ID` 重放；页、表、切片和向量进度保存在任务状态中。
失败任务的 `/resume` 返回新的任务 ID；运行中断的任务沿用原 ID 恢复。重复上传同一文件复用已有文档。

默认上传上限 64 MB、同时执行 1 个任务，可通过 `ingest.max_upload_mb` 和
`ingest.max_concurrent_jobs` 配置。OCR 保留原页坐标与识别来源；当前提供文本切片，表格结构尚未重建。
表格接口含原文、数值、来源、span、质量原因和 HTML 预览；`offset`/`limit` 支持分页。

P1 的冻结输入、人工标签确认、全部运行证据和关闭边界见 [整体验收记录](./docs/reviews/2026-09-30-p1-full-closure.md)。

## API 约定

### 响应信封

任何接口（含错误）的响应体结构一致：

```json
{
  "code": "OK",
  "message": "success",
  "data": {},
  "trace_id": "0ebec44ad5e6b8919d9a50308dd1639e",
  "details": null
}
```

- `code`：成功固定为 `OK`，失败为结构化错误码（如 `RUN_4001`）
- `trace_id`：与响应头 `X-Trace-Id` **一致**，可直接用于向后端报障
- `details`：仅失败时可能出现，已脱敏，**不回显调用方传入的原始值**

### 错误码分段

| 前缀 | 含义 | 调用方应有行为 |
|---|---|---|
| `SYS_1xxx` | 系统级（参数、配置、权限） | 修正请求或联系后端 |
| `INF_2xxx` | 基础设施（DB / Redis / LLM / 存储） | 多数为 503，**稍后重试** |
| `DOC_3xxx` | 文档与摄取（P1 起用） | 检查文档本身 |
| `RUN_4xxx` | 任务与状态机（P4 起用） | 检查任务状态 |
| `GATE_5xxx` | 治理与审批（P6 起用） | 走人工审批流程 |

完整清单可直接取：`GET /healthz/error-codes`

### 追踪头

- 请求可携带 `X-Trace-Id`（名字由 `http.trace_header` 配置）；不传则后端生成
- 后端会校验传入值（字符集、长度），非法值会被替换为新生成的 ID
- 响应头始终回写，**包括 500 错误路径**

---

## 如何新增一个 API 路由

P0 的目标就是让下面这张表里**没有需要你做决策的项**。照抄即可：

```python
# app/api/routers/example.py
from app.api.envelope import make_router        # ← 必须用这个工厂，不要直接 APIRouter()
from app.api.schemas.response import ApiResponse
from app.errors import DocumentNotFoundError    # ← 错误直接抛，状态码/错误码已内置

router = make_router(prefix="/example", tags=["example"])


@router.get("/{doc_id}", response_model=ApiResponse[SomeModel])
async def get_doc(doc_id: str) -> SomeModel:
    doc = await load(doc_id)                    # 业务逻辑
    if doc is None:
        raise DocumentNotFoundError(f"文档不存在: {doc_id}", details={"doc_id": doc_id})
    return doc                                  # 只返回业务对象，不要手写信封
```

自动获得的行为：

| 项 | 谁负责 | 你需要做什么 |
|---|---|---|
| 响应信封（code/message/data/trace_id） | `EnvelopeAPIRoute` | **什么都不用做** |
| `X-Trace-Id` 响应头（含异常路径） | `TraceIdMiddleware` + 异常处理器 | **什么都不用做** |
| 日志带 trace_id | `ContextFilter` + `JsonFormatter` | 用 `get_logger(__name__)` |
| 敏感信息脱敏 | `JsonFormatter` / 异常处理器 | **什么都不用做**（但别把密钥拼进 message） |
| 错误码与 HTTP 状态 | `AppError` 子类 | `raise` 对应异常 |
| 参数校验错误的信封 | `handle_validation_error` | **什么都不用做** |
| OpenAPI 文档 | `EnvelopeAPIRoute` 自动包 `ApiResponse[X]` | 写 `response_model=ApiResponse[X]` |

三条硬约束（有测试守着）：

1. 业务路由必须用 `make_router()` 创建 —— `tests/test_envelope.py::test_all_business_routes_use_envelope_route` 会拦住绕过信封的路由
2. 不要在 handler 里手工返回 `ApiResponse` —— 除非确实需要自定义 `message`
3. 健康检查等基础设施接口挂根路径，业务接口挂 `api_prefix`

---

## 配置说明

三层，优先级从高到低：

| 层 | 内容 | 存放位置 | 是否入库 |
|---|---|---|---|
| `dynamic_config` 表 | 运行时可调项（**仅白名单键**） | PostgreSQL | 可审计 |
| `.env` | 密钥与部署差异（DSN、API Key） | `backend/.env` | ❌ 绝不 |
| `config.yaml` | 结构性配置与默认行为 | `backend/config.yaml` | ✅ 可进 Git |
| 代码默认值 | 保证没有配置文件也能跑 | — | ✅ |

**为什么动态覆盖必须走白名单**：允许任意键从数据库覆盖，等于开了一个"改数据库即可改变服务行为"的后门，
审计与回滚都无从谈起。白名单定义在 `app/config/manager.py::is_overridable`，
可用 `GET /api/v1/meta/config` 查看当前生效值与白名单。

### 真实地址与密码写在哪里

**写在 `backend/.env`，不要写进 `app/config/settings.py`。**
`settings.py` 受 Git 跟踪，一旦写入密码就等于提交进版本历史，后续删除也无法挽回；
它里面的 DSN 是**本地占位值**（指向 `127.0.0.1`、用不存在的账号），
作用是"忘了配 .env 时立刻连接失败"，而不是一份可用的配置。

`.env` 的路径在代码里用**绝对路径锚定**到 `backend/`，所以从任何目录启动
（仓库根、IDE、`uvicorn --app-dir`）都能读到同一份配置。
配置没生效时不必猜：`/readyz` 的 database/redis 检查会直接把
"当前仍在用本地占位配置（backend/.env 未生效或未配置）"写进失败原因。

确认当前到底用的是哪套配置：

```bash
GET /api/v1/meta/config        # 生效值（密钥只显示 configured/missing，DSN 密码已脱敏）
```

启动 fail-fast 的检查项（配错直接起不来，而不是等运行到某个分支才炸）：

- `FINTRACE_DATABASE_URL` 必须是 `postgresql+asyncpg://`（同步驱动会阻塞事件循环）
- `FINTRACE_REDIS_URL` 必须是 `redis://` / `rediss://`
- `prod` 环境不允许 `debug=true`，且日志格式必须是 `json`

---

## 健康检查语义

两套探针，语义刻意分开（这是容器编排里最容易做错的地方）：

| 端点 | 检查什么 | 失败时 | 何时用 |
|---|---|---|---|
| `/healthz` | **只判断进程存活**，不碰任何外部依赖 | 说明进程真的死了 | liveness probe |
| `/readyz` | DB / Redis / LLM / embedding / rerank / 磁盘 | `critical` 失败 → **503**（摘流量）；非 critical 失败 → 200 但 `degraded` | readiness probe |

**为什么 liveness 绝不检查依赖**：依赖抖动时若 liveness 失败，编排器会不停重启容器，
而重启根本修不好数据库 —— 结果是"某个依赖慢"被放大成"服务永久不可用"。

关键配置（`config.yaml` 的 `health.checks`）：

| 检查 | 默认 critical | 理由 |
|---|:---:|---|
| `database` | ✅ | 没有数据库，业务写接口确实无法工作 |
| `redis` | ❌ | Redis 是可选缓存与通知层；持久恢复状态不放在 Redis |
| `llm` | ❌ | 模型不可用不应该让整个服务下线 |
| `embedding` | ❌ | 向量化不可用只影响检索链路（失败时按 INF_2007 处理，可重试） |
| `rerank` | ❌ | 重排不可用时检索可显式降级到融合/向量排序 |
| `disk` | ✅ | 磁盘打满的表现往往是"数据库自身异常"，排查成本极高 |

模型类检查默认只验证配置齐备，不调用外部计费接口；需要真实验证时分别运行
`python scripts/dev.py llm|embedding|rerank`。

每个检查都带超时（探针自身不能挂住），失败信息会区分"连接被拒"与"检查超时"。

---

## 质量门

当前后端验证按代码变化选择受影响模块和相关回归，复用仍有效的已有结果；提交时保留锁文件、密钥、格式等轻量检查，不自动跑全量测试。需要全量非集成测试时使用 `pre-commit run backend-pytest-fast --hook-stage manual --all-files`；完整质量门入口仍为 `make check` 或 `python scripts/dev.py check`。

下表是 2026-09-30 P0 关闭时的同源快照，不是当前工作树的全量测试成绩。后续限定范围结果分别见
[P3 基础离线交付](docs/implementation/2026-10-16-p3-basic-rag-delivery.md)和[P4 最新工程验收](docs/implementation/2026-10-17-p4-cancel-and-live-sse.md)；
不能相加或拼成新的全项目通过结论。本次文档同步仅做静态/证据核对，不重跑业务或数据库验收。

```bash
python scripts/dev.py check
```

| 门 | 工具 | P0 关闭快照（2026-09-30） |
|---|---|---|
| 依赖锁 | `uv lock --check --offline`，通过后 frozen sync | 2026-09-30：双干净环境通过；过期/缺失锁的真实负向回归通过 |
| Lint | Ruff（含 `S` 安全规则、`ASYNC` 异步规则） | 2026-09-30：双环境均 `All checks passed!` |
| 格式 | `ruff format --check`（同范围，**只读不动文件**） | 2026-09-30：双环境均 203 files already formatted |
| 类型检查 | mypy（`app` 严格，`tests` 放宽夹具注解） | 2026-09-30：双环境均 152 source files，0 错误 |
| 单元测试 | pytest（**不依赖任何外部服务**） | 2026-09-30：双环境均 862 passed，68 deselected |
| 集成测试 | pytest（`-m integration`，需要真实 PostgreSQL） | 2026-09-30：双环境均 68 passed，862 deselected，未 SKIP |
| 覆盖率 | pytest-cov（单元与集成追加到同一分支覆盖率报告，阈值 90%） | 2026-09-30：双环境均 **91%**（5840 stmts / 412 missed / 1840 branches / 211 partial） |
| 提交前钩子 | pre-commit（离线锁门 + 私钥/格式扫描 + 快速测试） | 已安装；最终代码候选全仓 13 个钩子通过 |
| 端到端验收 | `scripts/p0_smoke.py` 启动真实 Uvicorn 后执行 `scripts/smoke.py` | 双环境均通过；lifespan 正常关闭、数据库引擎释放 |

本表同源候选为 `66c2a08`，精确耗时、失败与复跑输出见
[P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md)。测试各保留一条第三方 TestClient 弃用告警。
两套环境为同一 Windows 主机上的独立虚拟环境，不代表跨操作系统或远程 CI 验收。
HTTP smoke 显式禁用收费模型调用；Redis 不可达、模型未配置及数据目录缺失时 readiness 按契约降级，
不宣称所有运行依赖已健康，也不代替 P2/P3 的业务验收。

> **覆盖率是约束，不是展示数字**（2026-09-21 优化审查 O-25）：`pyproject.toml` 打开了
> 分支统计（`branch = true`）并设了 `fail_under = 90`（2026-09-29 合并基线为 91%）——本项目的卖点之一是"降级路径"，
> 而行覆盖率对 `try/except` 只看"走没走过这一行"，只走成功分支也算覆盖；带阈值后
> 覆盖率下滑会直接让 `check` 失败（打开分支统计当天实测 89.37%，行覆盖 91% 里那 2 个点
> 就是"只走了一条分支"的地方）。`cov` 先统计单元测试，再把集成测试追加到同一覆盖率数据，
> 最后统一应用 `fail_under`，避免漏算只由真库用例覆盖的数据库路径。
> **集成测试是一道自动门**（2026-09-21 优化审查 O-15）：真库可达就真跑（退出码即 pytest 的
> 退出码）；不可达时 `run_integration.py` 会打印 SKIP 与具体原因，但合并覆盖率仍会低于阈值，
> 因而完整质量门失败。单独运行 `python scripts/dev.py integration` 仍按开发机约定允许显式 SKIP；CI / 发布前用
> `python scripts/run_integration.py --require` 让"跳过"变成失败。
> 在此之前它不在任何自动路径里（addopts / pre-commit / Makefile / dev.py 四处都是
> `-m "not integration"`），而这张表照旧报"34 passed"—— 数字是真的，只是没有人自动验它
> （[优化机会审查 O-15](./docs/reviews/2026-09-21-p1-optimization-opportunities.md)）。
> 口径说明（2026-09-21 修复 R-12/R-13 后重跑）：数字分别由 `ruff check app tests migrations ../scripts`、
> `ruff format --check`（同范围）、`mypy`、`pytest -q`、`pytest --cov=app` 的 TOTAL 行产生，**不是手写维护的**；
> 复核时请重新跑命令，不要复述本表（上一版本停留在 178 / 84%，与实测漂移了一个数量级的事实，
> 详见 [docs/reviews/2026-09-18-p0-code-review.md](./docs/reviews/2026-09-18-p0-code-review.md) 的 R-07）。
> **Lint 与格式是两道门**：2026-09-21 审查实测 `ruff check` 全绿而 `ruff format --check` 20/108
> 不通过，README 却把两者并成一行写"通过"——从此拆成两行，各自的数字由各自的命令产生
> （[R-12](./docs/reviews/2026-09-21-p1-p3-retrieval-chain-code-review.md)）。
> 提交前钩子是**已安装**状态（不是"已配置"）：`python scripts/dev.py precommit` 安装后
> `ls .git/hooks/pre-commit` 应能看到文件；`.pre-commit-config.yaml` 存在但钩子未安装过，
> 三道钩子（detect-private-key / ruff-format / 快速测试）曾全部空转（[R-13](./docs/reviews/2026-09-21-p1-p3-retrieval-chain-code-review.md)）。
> 模型口径：**rerank 模型以 `backend/config.yaml` 的 `rerank.model` 为准**（当前
> `Qwen/Qwen3-Reranker-8B`，选型实测见 [2026-09-20 reranker A/B](./docs/reviews/2026-09-20-p3-reranker-ab.md)）。
> `bge-reranker-v2-m3` 只允许出现在 ADR / 审查记录的"被淘汰"语境里 —— 2026-09-21
> 审查发现 ROADMAP 与 ARCHITECTURE 还停在选型前的默认值，照着它们去申请 bge 额度会落空。
> 覆盖范围说明：**mypy 只覆盖 `app` + `tests`**；`migrations/` 与 `scripts/` 在 lint 范围内但不在类型检查范围内
> （`scripts/` 的 CLI 代码需要补注解才能纳入，属独立任务）。
>
> 一处环境陷阱（2026-09-19 实测）：`mypy app tests` 会因为**与项目无关的包**报错 ——
> venv 里若装了新版 `numpy`（本次是被否决的 `pymupdf-layout` 实验带进来的），
> 它的 stub 使用 PEP 695 语法，而 `pyproject.toml` 的 `python_version = "3.11"` 解析不了，
> 于是整个类型检查挂在一个语法错误上。装包前先看它会不会进 `app` 的导入链。
> 集成测试另有一条隔离约定（2026-09-20 实测）：链路评测（`scripts/run_ingest.py`）会往开发库
> 落真实年报，"从无到有落库"类测试因此需先在事务内清掉同内容文档再断言，否则命中去重假警报。

单测不依赖外部服务的做法：所有健康检查用桩函数注入、配置在内存里构造、
DSN 与 Redis 地址指向必然连不上的端口。这样任何"忘了用桩"的测试都会立刻失败，
而不是碰巧连上本机在跑的服务、表现不一致。

---

## 目录结构

```
fintrace/
├── backend/                        # Python 控制面（唯一权威 / SSOT）
│   ├── app/
│   │   ├── api/                    # 路由、信封、中间件
│   │   │   ├── envelope.py         #   ★ EnvelopeAPIRoute（自动信封化）
│   │   │   ├── routers/            #   health / meta / documents / retrieve / runs
│   │   │   └── middleware/         #   trace / timeout（纯 ASGI）/ errors（异常处理器）
│   │   ├── config/                 # 三层配置 + 动态覆盖白名单
│   │   ├── errors/                 # 错误码枚举 + 异常体系
│   │   ├── observability/          # trace 上下文 / JSON 日志 / 脱敏 / SSE
│   │   ├── health/                 # 检查注册表 + 具体检查 + 服务
│   │   ├── db/                     # 引擎、会话、模型基类
│   │   ├── cache/                  # Redis 封装
│   │   ├── llm/                    # OpenAI Compatible 客户端
│   │   ├── chunking/               # 切片：表格行片 row_qi（ADR-0017）+ 版面段落 text 片
│   │   ├── ingest/                 # 解析（HTML/PDF 表格、版面块）+ L1/L2 落库
│   │   ├── facts/                  # 事实抽取、口径查询、来源校验和确定性计算
│   │   ├── rag/                    # 结构化优先 + 四路检索 + 融合/重排/原文回查
│   │   ├── runs/                   # lease/fencing、预算、动作计量、恢复与 worker
│   │   ├── workflow/               # 原生双层 Plan/Cursor、有限并行与持久进度
│   │   ├── prompts/                # 模板/变量校验、版本登记与冻结
│   │   ├── embed/                  # 云端 embedding 客户端 + chunk_embeddings 近邻
│   │   ├── rerank/                 # 云端 rerank 客户端（cross-encoder 重排）
│   │   └── utils/                  # ID、时钟
│   ├── migrations/                 # Alembic（含 pgvector 扩展基线）
│   ├── tests/                      # 单测（不依赖外部服务），数量见上方质量门表
│   ├── config.yaml                 # 静态配置
│   └── .env.example                # 密钥模板
├── infra/
│   ├── docker-compose.yml          # 带 pg_jieba/pgvector 的 PG16 镜像 + Redis
│   └── postgres/init/              # 首次启动的扩展与自检函数
├── scripts/
│   ├── dev.py                      # 跨平台任务入口（Makefile 的等价物）
│   ├── smoke.py                    # P0 链路验收
│   ├── check_llm.py                # LLM 显式验证（dev.py llm）
│   ├── check_embedding.py          # 向量化显式验证（dev.py embedding）
│   ├── check_rerank.py             # 重排显式验证（dev.py rerank）
│   └── run_ingest.py               # 端到端摄取链路实测（真实年报 → 落库 → 向量化 → 近邻 + rerank）
├── docs/
│   ├── adr/                        # 架构决策记录（为什么这么设计）
│   ├── evaluation/                 # 冻结评测契约与数据准备
│   ├── implementation/             # 实现、修复及验证记录
│   ├── review/                     # 当前审查记录
│   └── reviews/                    # 历史代码审查及验收记录
├── Makefile
├── ROADMAP.md                      # 分阶段实施路线图
└── ARCHITECTURE.md                 # 架构设计（含与 Luna-AI 的借鉴映射）
```

---

## 安全设计

P0 就建立的几条底线，均有测试覆盖：

| 措施 | 防的是什么 | 测试 |
|---|---|---|
| 日志与响应**全量脱敏** | 密钥 / DSN 一旦进日志即不可撤回 | `tests/test_redaction.py`、`tests/test_envelope.py::test_app_error_message_is_redacted_in_response`、`tests/test_sse.py::TestSseRedaction` |
| 仓库密钥扫描复用脱敏层的密钥形态 | 扫描与脱敏对"什么是密钥"给出不同答案 → 静默漏检 | `tests/test_secrets.py::TestBothDefencesAgreeOnTheSameString` |
| 校验 `X-Trace-Id` 字符集与长度 | CRLF 日志注入、超长值撑爆日志存储 | `tests/test_trace.py` |
| 校验失败**不回显 input** | 参数校验错误变成信息泄露通道 | `tests/test_envelope.py` |
| 500 不回显堆栈 / 连接串 | 内部实现信息被用于下一步攻击 | `tests/test_envelope.py` |
| 审计 append-only + hash chain + 外部锚点（P6） | 事后被篡改 | `tests/test_p6_audit_chain.py`、`tests/test_p6_migration_integration.py` |
| `detect-private-key` 提交钩子（**已安装**：`python scripts/dev.py precommit`） | 密钥被推到远端（历史永久留存） | `.pre-commit-config.yaml` + `.git/hooks/pre-commit` |

> **已修复（2026-09-18 代码审查的 R-02 / R-08）**：这张表上一版本曾把第一行标为"已知缺口"——
> `AppError.message` 与 `HTTPException.detail` 只过日志侧脱敏、进响应体时原样回显，
> `format_sse` 也未脱敏。现在三处出口统一走 `redact_text` / `redact_value`，
> 仓库扫描与脱敏层共用同一个密钥形态定义（`redaction.SECRET_SHAPE_RE`），
> 连字符型密钥（`sk-proj-…`）不再漏检。修复明细见
> [docs/reviews/2026-09-18-p0-review-fixes.md](./docs/reviews/2026-09-18-p0-review-fixes.md)。

**一个值得单独说的点**：脱敏采用"键名 + 值模式"双重匹配，但**容器类型会被递归而不是整块抹除**。
原因是开发中真实踩到 —— 配置快照里有个叫 `secrets` 的节点，因为键名含 "secret"，
整块被替换成了字符串，导致响应 schema 校验失败、排障接口 500。
出于安全的过度处理把可用性做没了，等于把安全做成了对立面。

---

## 文档索引

| 文档 | 内容 |
|---|---|
| [ROADMAP.md](./ROADMAP.md) | 九个阶段的详细路线图、能力价值矩阵、评测体系、风险登记册、简历包装模板 |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | 当前原生 Plan/Cursor、分层/数据模型、目标 Grounding/治理、框架历史示意与关键决策 |
| [全量审查报告](./review.md) | 2026-09-29 全仓代码与架构发现、重构结果、验证证据和剩余风险 |
| [阶段验收标准重构](./docs/reviews/2026-09-30-stage-acceptance-redesign.md) | P0～P8 的版本化评测集、固定分母、holdout、硬错误与通过线 |
| [ADR 索引](./docs/adr/README.md) | 全部决策及状态，新增 ADR 同步登记 |
| [ADR-0022](./docs/adr/0022-p2-pdf-continuation-and-period-coordinates.md) | P2 PDF 期间列与跨页续表的设计及来源保留 |
| [ADR-0023](./docs/adr/0023-p2-authority-history-and-calculation.md) | P2 权威度、历史来源、版本链与确定性计算 |
| [ADR-0024](./docs/adr/0024-p2-external-validation-and-llm-channel.md) | P2 独立数据校验、发生额期间身份与 LLM 补充抽取 |
| [实现记录索引](./docs/implementation/README.md) | 实现阶段、质量门、真实样本结果和剩余问题 |
| [当前审查索引](./docs/review/README.md) | 新审查、自审和证据记录；[历史索引](./docs/reviews/README.md)保留原结果 |
| [P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md) | 分阶段提交、冻结安装、双干净环境完整质量门与失败/复跑证据 |
| [P2 总体验收记录](./docs/reviews/2026-09-29-p2-total-acceptance.md) | P2 完整质量门、真实样本证据与尚未关闭的退出标准 |
| [P2 本轮代码续做记录](./docs/reviews/2026-09-29-p2-code-continuation.md) | 20 份 A 股年报、Q1/Q3 季报、港股试解析及更新后的质量门 |
| [P2 本轮实现记录](./docs/implementation/2026-09-28-p2-completion.md) | 追加保存每次验证命令、真实输出及阶段交付总结 |

---

## 许可证

本项目以 **AGPL-3.0** 发布，原因是核心依赖 PyMuPDF（PDF 解析）为 AGPL 许可。
这是个人项目的可接受选择，但 **AGPL 具有传染性**：若未来需要闭源分发或商用，
必须替换为 `pypdfium2` + `pdfplumber`（均为 MIT/BSD）。

为此 `app/ingest/parser.py` 将保持为可替换的接口层（统一返回 `PageData` / `TableData`），
使替换成本可控。详见 [ARCHITECTURE.md](./ARCHITECTURE.md) 的 ADR-07。
