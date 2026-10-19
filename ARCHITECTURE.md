# FinTrace 架构设计

> 本文档描述 FinTrace 的完整架构：分层、数据模型、原生 Plan/Cursor 与框架历史示意、状态机、数值锚定机制、工具治理，以及**与 Luna-AI 的逐条借鉴映射**。
>
> 配套文档：[`ROADMAP.md`](./ROADMAP.md)（分阶段实施路线）

## 文档口径与当前快照（2026-10-18）

本文区分当前实现和目标架构；已有代码不等于完整业务、正式阶段退出或生产启用。阶段状态与退出门统一见 [ROADMAP](ROADMAP.md)，执行任务见 [TODO](TODO.md)。本轮补齐 P5 十二规则、持久八 State、受控出口与评测工具；没有真实模型发送或生产启用。

| 状态 | 当前边界 |
|---|---|
| 已实现并正式关闭 | P0/P1 及 P2 SEC/A 股年度主表核心；扩展范围不自动继承关闭 |
| 已交付，严格验收开放 | P3 基础检索；原校准、最终候选/私有封存及一次消费仍待闭合 |
| 已实现并有工程证据，真实接入开放 | P4-A/OQ9/B；原生 PG＋asyncio、预算/恢复/事件、API/worker/SSE；B 默认关闭，假业务不证明真实财务或供应商 |
| 完整业务代码与隔离工程已实现 | P5 十二规则、同业/披露资格、假设修订、完整报告、十一表持久化、八 State/API/原子发布及受控出口；真实质量及在线门开放 |
| 代码已交付，阶段验收开放 | P6 MCP 网关、L0～L3、真实令牌授权/HITL、许可/拒绝/unknown、审计链与独立锚点及最小审批页；40 单元矩阵、30 次进程终止和真实 L2/L3 仍开放 |
| 规划 | P7 回放/上下文/UI、P8 统一收尾；部分上游原语已有 |

证据入口：[P0](docs/reviews/2026-09-30-p0-closure.md)、[P1](docs/reviews/2026-09-30-p1-full-closure.md)、[P2](docs/reviews/2026-10-04-p2-core-v5-first-run.md)、[P3 基础交付](docs/implementation/2026-10-16-p3-basic-rag-delivery.md)、[P4 最新工程验收](docs/implementation/2026-10-17-p4-cancel-and-live-sse.md)、[P5 方案](docs/implementation/2026-10-17-p5-overall-implementation-plan.md)、[P6 代码交付](docs/implementation/2026-10-19-p6-governance-delivery.md)。历史失败和候选保留，不拼成当前全项目成绩。

当前 P4 选型依据 [ADR-0053](docs/adr/0053-p4b-workflow-engine-choice.md)，真实计量依据 [ADR-0054](docs/adr/0054-p4a-metered-retrieval.md)，LangGraph/Saver 仅保留历史比较和未来重评条件。L1～L3、运行四表、工作流进度/计划及模板表均已在仓库迁移定义；P5 十一表业务迁移及 P6 十三张治理/审计表已定义并隔离验证，P6 阶段验收未关闭，不推定所有在线实例已升级。

[Windows 宿主身份隔离](docs/review/2026-10-12-host-isolation.md)已留证；私有最终生产绑定、收据和 CentOS 三方 Boundary/密封仍待完成。不能把历史恢复 root SSH 的记录覆盖此后的宿主隔离结论。

架构原则沿用 ADR-0025/0026/0027 的来源、恢复和同候选验收契约；具体门槛由 ROADMAP 及已采纳协议维护，本轮同步依据见[记录](docs/implementation/2026-10-17-progress-docs-sync.md)。

---

## 目录

- [1. 设计目标与不变量](#1-设计目标与不变量)
- [2. 系统总览](#2-系统总览)
- [3. 控制面与数据面分离](#3-控制面与数据面分离)
- [4. 目录结构](#4-目录结构)
- [5. 数据模型](#5-数据模型)
- [6. 持久编排内核与历史图示](#6-持久编排内核与历史图示)
- [7. 检索子系统](#7-检索子系统)
- [8. 数值锚定层（核心）](#8-数值锚定层核心)
- [9. 口径模型](#9-口径模型)
- [10. 工具治理：MCP 网关与 HITL](#10-工具治理mcp-网关与-hitl)
- [11. 可观测性与审计](#11-可观测性与审计)
- [12. 上下文治理与 Prompt 版本化](#12-上下文治理与-prompt-版本化)
- [13. 记忆系统（克制版）](#13-记忆系统克制版)
- [14. 与 Luna-AI 的借鉴映射](#14-与-luna-ai-的借鉴映射)
- [15. 关键设计决策（ADR）](#15-关键设计决策adr)
- [16. 演进路线](#16-演进路线)

---

## 1. 设计目标与不变量

### 1.1 一句话定位

FinTrace 是一个**面向财报尽调的高可靠 Agent 系统**：输入一份年报/招股书/监管问询函，输出**每个数字都可锚定、每条结论都可回溯到原文坐标**的风险清单与财务异常报告。

### 1.2 五个架构级不变量

不变量（invariant）= 在任何设计冲突下都不让步的硬约束。它们不是"最佳实践建议"，而是代码里需要断言/测试守护的东西。

| # | 不变量 | 强制手段 | 违反的后果 |
|:---:|---|---|---|
| I1 | **数字不可由 LLM 产生** | Grounding 校验器 + 报告生成后置校验 | 报告不可信，整个项目失去意义 |
| I2 | **模型发起的外部副作用必须经过网关** | 工具网关是模型调用外部能力的唯一入口；内部确定性写入走领域服务事务 | 不可审计、不可控、危险动作失控 |
| I3 | **目标不可变，步骤可重规划** | `goal_lock` 后 state 层写保护断言 | 长程任务漂移，"跑偏了还在跑" |
| I4 | **已确认完成的一步可从持久状态恢复** | PostgreSQL 持久化状态、步骤与事件；恢复协议实测 | 长任务崩溃后重复执行或丢进度 |
| I5 | **口径缺失的数据不可进入推理** | Facts 层硬过滤（不是警告） | 合并/母公司混用，结论反向 |

> I1 与 I5 是本项目区别于"又一个财报 Agent"的根本。市面上大量同类项目的失败模式正是：**能流畅回答，但数字和口径是错的**。

### 1.3 非目标（明确不做）

- ❌ 不做通用财务软件（不做记账、不做报表编制）
- ❌ 不做实时行情/交易决策（合规与数据实时性都不匹配）
- ❌ 不做多租户 SaaS（单人项目，复杂度换不来简历价值）
- ❌ 不做多 Agent 协作、情绪状态机、Live2D/TTS（见 §14.3）
- ❌ 不做投资建议（报告定位为"尽调辅助"，输出风险发现而非买卖建议）

---

## 2. 系统总览

### 2.1 ASCII 总览

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          前端 (Next.js + SSE)                             │
│   任务流视图 │ 报告视图(数字→原文高亮) │ 证据/假设面板 │ 审批卡片 │ 回放    │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │ HTTP + SSE (trace_id 贯穿)
┌────────────────────────────────┴─────────────────────────────────────────┐
│                      API 层 (FastAPI)                                     │
│   /documents  /runs  /runs/{id}/resume  /retrieve  /approvals  /replay    │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
┌────────────────────────────────┴─────────────────────────────────────────┐
│                    ★ Python 控制面（唯一权威 / SSOT）★                     │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐     │
│  │              原生持久编排（双层 Plan/Cursor）                    │     │
│  │   固定主图 + Plan 列表 + Cursor 指针                              │     │
│  │   └─ StateExecutor 子图：固定子图 + Step 列表 + StepCursor        │     │
│  │   PostgreSQL 持久 checkpoint/run_steps · Budget Ledger · Replan   │     │
│  └───────┬──────────────┬──────────────┬──────────────┬────────────┘     │
│          │              │              │              │                   │
│   ┌──────┴─────┐ ┌──────┴─────┐ ┌──────┴─────┐ ┌──────┴──────┐          │
│   │ Facts 层   │ │ 检索子系统 │ │ 规则引擎   │ │ Grounding   │          │
│   │ 事实抽取   │ │ 混合+多跳  │ │ 勾稽+异动  │ │ 数字锚定    │          │
│   │ 口径建模   │ │ 证据评估   │ │ 假设生命周期│ │ 校验+降级   │          │
│   │ XBRL 校验  │ │            │ │            │ │             │          │
│   └──────┬─────┘ └──────┬─────┘ └──────┬─────┘ └──────┬──────┘          │
│          │              │              │              │                   │
│   ┌──────┴──────────────┴──────────────┴──────────────┴──────┐          │
│   │    模型工具网关（外部副作用唯一入口）+ 风险分级 + 审计       │          │
│   └──────┬──────────────────────────────────────────┬─────────┘          │
│          │                                          │                     │
│   ┌──────┴──────┐                          ┌────────┴────────┐           │
│   │ HITL 审批    │                          │  LLM 统一调用层  │           │
│   │ 挂起/恢复    │                          │  结构化输出校验  │           │
│   └─────────────┘                          └─────────────────┘           │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
┌────────────────────────────────┴─────────────────────────────────────────┐
│                            数据面                                         │
│  PostgreSQL 16 + pgvector                                                 │
│   documents / pages / blocks / tables / table_cells                       │
│   chunks / chunk_embeddings / chunk_fts                                   │
│   facts / metric_dict / concept_map / xbrl_facts                          │
│   runs / run_steps / hypotheses / evidence / findings / citations         │
│   tool_calls / approvals / audit_logs(hash-chain) / prompt_templates      │
│  ────────────────────────────────────────────────────────                 │
│  Redis 7 :  可丢缓存 · Pub/Sub 唤醒/通知（不承载唯一恢复状态）           │
│  MinIO(可选) : 原始 PDF · 页面渲染图                                       │
└──────────────────────────────────────────────────────────────────────────┘
```

### 2.2 依赖方向（分层约束）

```mermaid
flowchart TD
    A["api 层<br/>FastAPI / SSE / DTO"] --> B["应用服务层<br/>用例 / workflow / 事务边界"]
    B --> C["领域层<br/>ingest / facts / rag / rules / grounding"]
    B --> P["基础设施端口"]
    C --> P
    D["组合根 app.main<br/>构造并注入资源"] --> A
    D --> I["基础设施实现<br/>db / llm / cache / storage / observability"]
    I -.->|实现| P
    B --> G["模型工具网关<br/>外部副作用 / HITL / 审计"]
    G --> E["外部系统"]

    style G fill:#fff2cc
    style E fill:#ffe6e6
```

**硬规则**：
- `api` 路由不直接拼 SQL；通过应用服务或注入的健康/查询服务访问资源
- 模型提出的网络、外发、批处理、导入或删除操作必须经工具网关；确定性的内部落库由领域服务
  在显式事务中直接完成，避免把普通数据库写入伪装成 MCP 调用
- 领域服务之间**不允许循环依赖**（`facts` 不依赖 `rag`，`rag` 可依赖 `facts` 的只读查询接口）
- `app.main` 是组合根，允许依赖具体基础设施以完成构造；业务模块通过窄接口接收资源

---

## 3. 控制面与数据面分离

借鉴 Luna-AI 最核心的一条：**Python 控制面是唯一权威（SSOT）**，模型只产出意图与参数，
不能自行执行外部副作用或直接写事实。

| 职责 | 归属 | 说明 |
|---|---|---|
| 状态流转决策 | 控制面 | 领域校验/决策与受控持久迁移分离，纯逻辑可独立单测 |
| 工具调用执行 | 控制面（网关） | 模型输出"想调什么 + 参数"，网关决定"能不能调" |
| 数字计算 | 控制面（确定性代码） | 比率、分位数、同比全部用代码算 |
| 事实落盘 | 控制面（Facts Committer） | **模型不能想写就写** |
| 证据充分性判定 | 控制面（规则 + 阈值） | 不是"问 LLM 够不够" |
| 自然语言解释 | LLM | 归因、措辞、总结 |
| 意图理解与参数抽取 | LLM（受 schema 约束） | 必须通过 Pydantic 校验 |
| 计划生成 | LLM（受 schema + 预算约束） | 生成的 Plan 必须通过结构与预算校验 |

**为什么这不是"过度设计"**：因为财务场景里，一次错误的数字或一次越权的副作用，代价远大于一次"答不出来"。控制面分离的本质是**把可靠性从概率领域挪到确定领域**。

---

## 4. 目录结构

本节把**当前文件**和**目标增量**分开。当前树只列仓库中真实存在的模块；完整文件清单以
`rg --files backend/app` 为准。目标模块不再用 ✅/★ 伪装成目录存在性断言。

### 4.1 当前后端关键模块（2026-10-18）

```text
backend/app/
├── api/
│   ├── envelope.py
│   ├── middleware/{errors,timeout,trace}.py
│   ├── routers/{health,meta,documents,retrieve,runs}.py
│   └── schemas/{response,retrieve,runs}.py
├── cache/redis.py
├── chunking/{tables,text}.py
├── config/{loader,manager,models,settings,store}.py
├── db/
│   ├── {base,session}.py
│   └── models/{chunk_embeddings,chunks,dynamic_config,facts,ingest,jobs,runs,workflow}.py
├── embed/{client,constants,store}.py
├── errors/{codes,exceptions}.py
├── facts/
│   ├── {authority,committer,extractor,llm_extractor,models,validation}.py
│   ├── {metric_dict,calculations,query,pipeline,pdf_guard}.py
│   ├── {xbrl,a_share,cninfo_snapshot,sse_xbrl}.py
│   └── {backfill,chunk_lifecycle,calendar}.py
├── health/{checks,registry,service}.py
├── ingest/
│   ├── {parser,models,layout,store,quality,jobs,ocr,pdf_quality}.py
│   ├── {html_pass,html_tables,inline_xbrl}.py
│   ├── {pdf_tables,pdf_context,continuations}.py
│   └── {header,normalize,periods,statements,unit_inherit}.py
├── llm/client.py
├── observability/{context,logging,redaction,sse}.py
├── rag/
│   ├── {models,query_analysis,structured,facts_scope}.py
│   ├── {lexical,vector,fanout,rrf,rerank_stage}.py
│   └── {hydration,evaluation}.py
├── rerank/client.py
├── runs/{actions,budget,canonical,executor,repository,runtime,worker}.py
├── runs/{isolation,metering,recovery,retrieval,usage,wiring}.py
├── workflow/{domain,engine,nodes,repository}.py
├── prompts/registry.py
├── utils/{clock,http_pool,ids,paths,model_request}.py
└── main.py
```

`concept_map` 当前是数据库表及映射数据，不是 `facts/concept_map.py`；勾稽实现位于
`facts/calculations.py`，XBRL 适配位于 `facts/xbrl.py` 等真实文件。`facts/calendar.py` 仅保留兼容导出，
期间实现已移到 `ingest/periods.py`。

### 4.2 目标增量

| 阶段 | 尚待交付的主要模块/工具 |
|---|---|
| P3 | 基础 rag/、公开工具、对照及校准测量已交付；余下严格支持资格、最终候选兼容/性能、私有绑定/封存及一次消费；多跳和通用编码防护为未完成/条件性增强 |
| P4 | runs/workflow/prompts 及 API/worker 已实现并有零模型工程验收；余下正式供应商、真实向量/重排全链及整体退出，默认生产关闭 |
| P5 | 十二规则、同业/披露资格、假设修订与完整报告、十一表及持久八 State/API/发布、受控在线出口和评测工具已实现；真实在线及 M5 总门开放 |
| P6 | mcp/gating、令牌授权/HITL、拒绝/许可/unknown、治理及防篡改审计、最小审批页已实现；40 单元矩阵、30 次 P6 进程终止、100 组秘密夹具、工作流内联挂起和真实 L2/L3 适配器仍开放 |
| P7 | context、完整 Trace 回放读模型与 frontend 四页面；复用已交付的事件/SSE、账本和 prompt 注册 |
| P8 | 统一 eval/消融/跨阶段复现与报告；已有阶段评测工具不是统一阶段完成 |

新增模块时先更新实际树或由脚本生成清单，再更新目标表；不能只改注释标记阶段完成。

---

## 5. 数据模型

### 5.1 当前已实现表与目标模型

截至 2026-10-18，仓库迁移定义的主要表如下；P4 在自有隔离 schema 已验，各在线实例是否已迁移仍须单独核验：

| 范围 | 当前表 |
|---|---|
| 配置/任务 | `dynamic_config`、`ingest_jobs`、`ingest_events` |
| L1 原始层 | `documents`、`pages`、`blocks`、`tables`、`table_cells` |
| L2 检索层 | `chunks`、`chunk_embeddings` |
| L3 事实层 | `entities`、`metric_dict`、`facts`、`fact_gaps`、`xbrl_facts`、`concept_map` |
| P4 运行 | `runs`、`run_steps`、`run_events`、`budget_ledger` |
| P4 流程/模板 | `run_workflows`、`run_plan_revisions`、`run_states`、`prompt_templates` |

P3 迁移已增加 `chunks.content_tsv` generated column/GIN 与 `blocks.source_anchor`；
FTS 通过现有 chunks 表承载，没有独立 `chunk_fts` 表。

关键现行约束包括：文档内 block 阅读序与 table 序号唯一；block 可用
`source_table_ordinal` 指向同文档原表；表格数值使用无固定精度上限的 `numeric`；fact 的倍率、
置信度、期间与有限数值受数据库约束；一个 chunk/model 当前只保留一条向量。若将来要求同模型的
多版本向量并存，再以 `embedding_revision` 扩展复合键，不能在配置层假装已经支持。

下面的 ER 图是**目标业务关系总览**；运行/流程表已实现，hypotheses/evidence/findings/citations 及治理表仍待 P5/P6。不能把目标图当作全部已迁移部署。

### 5.2 目标 ER 总览

```mermaid
erDiagram
    documents ||--o{ pages : contains
    pages ||--o{ blocks : contains
    pages ||--o{ tables : contains
    tables ||--o{ table_cells : contains
    blocks ||--o{ chunks : "sliced into"
    tables ||--o{ chunks : "sliced into"
    chunks ||--o| chunk_embeddings : "vectorized as"
    documents ||--o{ facts : "yields"
    table_cells ||--o{ facts : "sourced from"
    metric_dict ||--o{ facts : classifies
    entities ||--o{ facts : "reported by"
    xbrl_facts }o--|| entities : "official data of"
    runs ||--o{ run_steps : executes
    runs ||--o{ hypotheses : produces
    hypotheses ||--o{ evidence : "supported by"
    runs ||--o{ findings : produces
    findings ||--o{ citations : "evidenced by"
    facts ||--o{ citations : "anchored by"
    runs ||--o{ tool_calls : invokes
    tool_calls ||--o| approvals : "may require"
```

### 5.3 数据分层

数据模型按"从原始到结论"分四层，**每层只依赖上一层**：

| 层 | 表 | 职责 | 可变性 |
|---|---|---|---|
| **L1 原始层** | `documents` `pages` `blocks` `tables` `table_cells` | 忠实还原 PDF | 一次写入，不可变 |
| **L2 检索层** | `chunks`（含 `content_tsv`/GIN）`chunk_embeddings` | 支持词法与向量召回 | 随切分策略版本重建 |
| **L3 事实层** | `facts` `metric_dict` `concept_map` `xbrl_facts` | **可信数字** | append-only + 版本化 |
| **L4 运行（已实现）** | `runs` `run_steps` `run_events` `budget_ledger` 及流程/计划/模板表 | 受控执行与恢复 | 状态行受控更新，事件 append-only |
| **L4 业务（P5 已实现）** | `hypotheses` `evidence` `findings` `citations`、输入/产物/绑定/发布及关联表 | 不可变命题、来源与报告 | 十一表迁移与隔离工程验证；真实质量门开放 |
| **治理层（规划）** | `tool_calls` `approvals` `audit_logs` `prompt_templates` `budget_ledger` | 审计与治理 | 状态机受控更新，日志/账本 append-only |

> 摄取编排使用 `ingest_jobs` 和 `ingest_events`，不属于上述业务分层，遵循
> [ADR-0015](./docs/adr/0015-ingest-job-state-table.md)。任务保存上传输入、进度、水位和执行器 token；
> 事件与任务状态同事务写入，SSE 按任务内序号重放。失败重试创建新 job；进程中断恢复沿用 job
> 并增加 attempt。解析整份重跑，L1 与 chunks 同事务写入，向量按实际落库水位续跑。
> 这是 P1 的最小摄取执行器；P4 的动态 DAG、lease 与预算内核仍是目标增量。

### 5.4 关键表字段说明

#### L1：版面与表格（引用回溯的基础）

**`pages`**
| 字段 | 类型 | 说明 |
|---|---|---|
| `doc_id` / `page_no` | uuid / int | 复合主键 |
| `width` / `height` | numeric | PDF 点单位，坐标换算基准 |
| `text_layer_ok` | bool | 是否有可用文本层（否则走 OCR） |
| `render_key` | text | 页面图在对象存储中的 key（供高亮渲染） |

**`blocks`**
| 字段 | 类型 | 说明 |
|---|---|---|
| `block_id` | uuid | 主键 |
| `doc_id` / `page_no` | — | 定位 |
| `block_type` | enum | `title/para/table/figure/footnote/header/footer` |
| `bbox` | jsonb | `[x0,y0,x1,y1]`，引用高亮的落点 |
| `order_index` | int | 阅读顺序 |
| `parent_block_id` | uuid | 标题树父子关系（切片用） |
| `text` | text | 归一化后的文本 |

**`tables`**
| 字段 | 类型 | 说明 |
|---|---|---|
| `table_id` | uuid | 主键 |
| `title` | text | 表标题（如"合并资产负债表"） |
| `n_rows` / `n_cols` | int | 逻辑表尺寸（跨页合并后，即展开后的矩形矩阵尺寸） |
| `header_rows` | int | 表头行数（多级表头 > 1）。实测 1~6 级不等 |
| `data_col_start` / `data_col_end` | int | **数值列范围** `[start, end)`。实测"18 列里只有 7 列有内容"，其余是排版占位列；不存这个，下游取数值列必然落空。2026-09-19 按实测修正语义：按**含数字的列**取首尾（旧实现按"有内容的列"，会把标签列算进来 → 真实表上退化成 `(0, n_cols)`）。无数据列时为 `(0, 0)`；**逐列**选数据列请看 `TableData.numeric_column_counts()` |
| `statement_kind` | enum | `balance_sheet` / `income_statement` / `cash_flow` / `other`。表头深度无法纯结构推断（封面页/目录页会被误判），必须先按语义锚点定位已知报表 |
| `extractor` | text | `html_table` / `pdf_lines` / `pdf_text`；CHECK 也允许 `rapidocr`，当前 OCR 只生成识别文本块，不重建表格。主路径与回退路径按来源分别统计（见 ADR-0014） |
| `extract_quality` | jsonb | 矩形/数值密度/锚点等下限，另含 `needs_review`、拒收原因和原页词/bbox 碎裂反例。L1 保留原数据；进入 P2 仍须独立结构校验 |
| `unit` / `scale` / `currency` | text | **口径来源**：如 `千元` / `1000` / `CNY` |
| `period_hint` | text | 从表头识别的期间提示 |
| `spans_pages` | int[] | 跨页表格占据的页码列表 |
| `source_pages` | jsonb | 每个逻辑行 → 原始页码+bbox 的映射（跨页还原关键） |

**`table_cells`**
| 字段 | 类型 | 说明 |
|---|---|---|
| `cell_id` | uuid | 主键 |
| `table_id` / `row_idx` / `col_idx` | — | 逻辑坐标。**存展开后的完整矩形矩阵**（`n_rows × n_cols` 行） |
| `row_span` / `col_span` | int | 合并单元格。**只写在锚点格上**，默认 1 |
| `header_path` | text[] | **多级表头路径**，如 `{流动资产,应收账款}`。未识别出表头时为 `NULL`（不是空数组） |
| `raw_text` | text | 原文（保真、可追溯） |
| `norm_text` | text | **归一化文本**：弯引号 → 直引号（`’`→`'`）、`\u00a0` → 空格、去首尾空白。实测财报用 U+2019，不归一化则 `stockholders' equity` 这类锚点匹配不上 |
| `value_num` | numeric | 归一后数值（处理括号负数/破折号） |
| `value_type` | enum | `number/text/date/percent/empty/covered`。`covered` = 被合并覆盖，与 `empty`（源表确实为空）区分 |
| `is_header` | bool | — |
| `bbox` | jsonb | 单元格坐标（引用最细粒度落点）。被覆盖格取锚点格 bbox，保证任何格都能反查到坐标 |
| `page_no` | int | 跨页表格中该行所在页 |

#### L3：事实层（数值可信的核心）

**`facts`**
| 字段 | 类型 | 说明 |
|---|---|---|
| `fact_id` | uuid | 主键 |
| `entity_id` | uuid | 标的公司 |
| `metric_code` | text | 指标代码（外键 `metric_dict`） |
| `scope` | enum | **`consolidated` / `parent`**（合并/母公司） |
| `period_type` | enum | **`point_in_time` / `duration` / `average`** |
| `period_end` | date | 期末日 |
| `period_start` | date | 期间起始（duration 类） |
| `value_num` | numeric | 数值 |
| `unit` / `scale` / `currency` | text | 单位/数量级/币种 |
| `source_cell_id` | uuid | **溯源到单元格** |
| `source_chunk_id` | uuid | 溯源到切片 |
| `extractor` | text | `rule` / `llm` / `xbrl` |
| `confidence` | numeric | 置信度 |
| `xbrl_agreement` | enum | `match` / `mismatch` / `rounding_diff` / `no_data` |
| `superseded_by` | uuid | 版本链（更正公告场景） |
| `chosen_reason` | text | 冲突时为何选它 |

> **强制性约束（用 CHECK 约束 + 应用层断言双重保障）**：
> `facts` 中 `scope`、`period_type`、`unit`、`scale`、`period_end` **全部 NOT NULL**。
> 抽不出来就**不写入 facts**，而是写进 `fact_gaps` 表用于诊断。这样 I5（口径缺失不入推理）在数据库层就被强制了。

#### L4：推理层

**`hypotheses`**（异常假设的生命周期）
| 字段 | 说明 |
|---|---|
| `hypothesis_id` / `run_id` | — |
| `rule_code` | 触发的规则 |
| `statement` | 假设的自然语言表述 |
| `status` | `open` / `confirmed` / `low_confidence` / `rejected` |
| `confidence` | 综合置信度 |
| `rejection_reason` | **被证伪的原因（可解释性资产）** |

**`evidence`**（证据链，支撑/反对双向）
| 字段 | 说明 |
|---|---|
| `evidence_id` / `run_id` / `hypothesis_id` | — |
| `polarity` | `supports` / `refutes` |
| `source_type` | `chunk` / `fact` / `peer_stat` / `rule` |
| `source_ref` | 指向 chunk_id / fact_id |
| `content_digest` | 内容摘要（不存全文，控体积） |
| `weight` | 权重 |
| `tool_call_id` | 若来自工具调用 |

**`citations`**（引用，结论可信的落点）
| 字段 | 说明 |
|---|---|
| `citation_id` / `owner_type` / `owner_id` | `owner_type` ∈ `fact/claim/finding` |
| `doc_id` / `page_no` / `bbox` | 定位 |
| `table_id` / `cell_ref` | `{row, col}` 单元格级定位 |
| `quote_text` | 引文原文（供前端预览） |
| `char_span` | 文本内字符区间 |

#### 治理层

**`tool_calls`**
| 字段 | 说明 |
|---|---|
| `call_id` / `run_id` / `step_id` | — |
| `server` / `tool` | 工具标识 |
| `risk_level` | L0~L3 |
| `logical_step_id` / `operation` | 跨恢复稳定的逻辑动作身份；不能由重试次数生成 |
| `request_hash` | 规范化参数的摘要；同逻辑动作参数变化必须冲突而非复用旧结果 |
| `args_redacted` | 参数（脱敏后） |
| `result_digest` | 结果摘要 |
| `status` | `pending` / `running` / `succeeded` / `failed` / `unknown` / `denied` |
| `idempotency_key` | `run_id + logical_step_id + operation + request_hash`，唯一索引 |
| `lease_owner` / `lease_until` / `fencing_token` | 防止两个恢复进程同时执行同一动作 |
| `provider_request_id` | 外部系统的幂等键或回执；用于对账与 unknown 状态恢复 |
| `latency_ms` | 耗时 |

> 唯一索引只能阻止本地重复领取，不能证明外部副作用“恰好一次”。进程可能在外部系统成功后、
> 本地写 `succeeded` 前崩溃，此时必须进入 `unknown` 并调用供应商查询/对账；无法对账的 L2/L3
> 动作进入 HITL，禁止盲目重试。只有供应商支持幂等键时，才能把同一个 key 透传给对方。

**`audit_logs`**（tamper-evident hash chain，规划）
| 字段 | 说明 |
|---|---|
| `seq` | 单调递增 |
| `entry_type` | `tool_call` / `approval` / `state_transition` / `fact_commit` |
| `payload` | 事件载荷 |
| `prev_hash` | 前一条的 `entry_hash` |
| `entry_hash` | `H(prev_hash ‖ payload ‖ seq)` |

> hash chain 能发现链内内容被修改，但单独使用时不能发现整条链被替换或尾部被截断。实现时还要：
> 让应用角色只拥有 INSERT 权限；用行锁/CAS 串行推进链头；周期性把签名后的链头锚定到独立介质。
> 校验脚本同时核对序号连续性、链头签名与外部锚点。文档统一称“可检测篡改”，不称“防篡改”。

---

<a id="6-langgraph-编排内核"></a>

## 6. 持久编排内核与历史图示

> 2026-10-17 实现更新：依 [ADR-0053](docs/adr/0053-p4b-workflow-engine-choice.md)，首版使用 PostgreSQL＋asyncio 显式迁移与 TaskGroup。
> 下文固定外层/内层与 Plan/Cursor 的架构原则保留；LangGraph 图接线为历史设计，不代表已安装或启用。
> 实际进度与代码边界见 [P4-B 交付记录](docs/implementation/2026-10-17-p4b-native-delivery.md)；不建设通用 worker pool。

### 6.1 核心公式：双层动态 DAG

```
┌─ 外层 ──────────────────────────────────────────────────────────┐
│  动态 DAG = 固定 Graph（节点集合不变）                            │
│             + Plan（State 列表，可重规划）                        │
│             + Cursor（指向当前 State 的指针）                     │
└──────────────────────────────────────────────────────────────────┘
                              ↓ 每个 State 内部
┌─ 内层 ──────────────────────────────────────────────────────────┐
│  State 执行 = 固定子图（节点集合不变）                            │
│               + Step 列表（该 State 的任务拆解）                  │
│               + StepCursor（指向当前 Step 的指针）                │
└──────────────────────────────────────────────────────────────────┘
```

### 6.2 为什么必须这样设计（本项目的核心工程洞察）

**反例（常见做法）**：在一个 LangGraph 节点内部用 `while` 循环跑完整个 Plan。

```python
# ❌ 反面模式
async def dag_engine_node(state):
    plan = await generate_plan(state)
    for i, task in enumerate(plan):        # ← 整个 Plan 在一个节点内跑完
        result = await execute(task)       # ← 崩溃在这里 = 前面全部白跑
        plan = await maybe_replan(plan, i, result)
    return {"result": plan}
```

问题：整个 Plan 执行是**一次不可分割的节点调用**。LangGraph 的 checkpoint 只能在节点边界保存，所以：
- 崩溃后只能从"整个节点"重来
- 无法在 UI 上实时展示"当前跑到第几步"
- 无法对单个步骤做重试/审批挂起

**正解**：

```python
# ✅ 正确模式：Plan/Cursor 放进 state，每步是真实节点调用
async def cursor_router_node(state): ...      # 纯函数：决定下一个 State 或结束
async def state_executor_node(state): ...     # 执行一个 State（内部再分 Step 子图）
async def state_evaluate_node(state): ...     # 评估这个 State 的结果
async def plan_replan_node(state): ...        # 失败时生成修补步骤
```

效果：每一步执行都有稳定的 checkpoint 边界，可单步展示、重试和审批。真正的断点恢复仍需
PostgreSQL 状态模型、事务边界、lease、幂等与外部调用对账；图节点边界只提供落盘时机，
不会“免费”解决 crash consistency。

> 借鉴自 Luna-AI：`reference/Luna-AI/backend/ai-service/app/workflow/dag/engine.py` 开头的注释明确记录了这次重构的动机。这是整个项目最值得在面试中展开的设计点。

### 6.3 外层主图拓扑

```mermaid
flowchart TD
    START(["START"]) --> run_init["run_init<br/>加载或恢复 Run 上下文"]
    run_init --> ingest_gate{"ingest_gate<br/>文档是否已就绪"}

    ingest_gate -- "否" --> ingest_sub[["文档摄取子图<br/>parse→layout→tables→chunk→embed"]]
    ingest_sub --> entity_resolve
    ingest_gate -- "是" --> entity_resolve["entity_resolve<br/>标的识别 + 口径字典加载"]

    entity_resolve --> goal_lock["goal_lock<br/>锁定目标 / 期间 / peer set<br/>此后 goal 只读"]
    goal_lock --> plan_generation["plan_generation<br/>生成 Plan（受预算校验）"]
    plan_generation --> cursor_router{"cursor_router<br/>按 Cursor 分派"}

    cursor_router -- "有下一个 State" --> state_executor[["state_executor 子图<br/>见 §6.4"]]
    cursor_router -- "Plan 完成" --> final_verify
    cursor_router -- "预算耗尽" --> degrade["degrade_and_report<br/>降级产出"]

    state_executor --> state_evaluate{"state_evaluate<br/>结果评估"}
    state_evaluate -- "pass" --> cursor_advance["cursor_advance<br/>cursor += 1"]
    state_evaluate -- "fail 且预算允许" --> plan_replan["plan_replan<br/>生成修补步骤插入 Cursor 之后"]
    state_evaluate -- "需人工确认" --> gating[["HITL 挂起<br/>写 checkpoint → 等审批"]]

    gating --> cursor_advance
    plan_replan --> cursor_router
    cursor_advance --> cursor_router

    final_verify["final_verify<br/>数字一致性 / 引用完整性 / 口径一致性"]
    final_verify --> report_generation["report_generation<br/>报告 + 引用清单"]
    degrade --> report_generation

    report_generation --> grounding_check{"report_check<br/>全量数字锚定校验"}
    grounding_check -- "存在未锚定数字" --> report_repair["report_repair<br/>降级或标注 UNVERIFIED"]
    grounding_check -- "全部锚定" --> END(["END"])
    report_repair --> END

    style goal_lock fill:#e1f5ff
    style cursor_router fill:#fff4e1
    style plan_replan fill:#ffe6e6
    style grounding_check fill:#e6ffe6
```

**关键路由语义**：

| 路由 | 判定 | 说明 |
|---|---|---|
| `ingest_gate` | 文档解析产物是否完整 | 不完整进摄取子图；已完整则复用（幂等） |
| `cursor_router` | `cursor < len(plan)` | 同时检查预算，预算耗尽走降级而非报错 |
| `state_evaluate` | 该 State 的产出是否满足其退出条件 | 三态：`pass` / `fail` / `need_approval` |
| `grounding_check` | 报告中每个数字能否锚定 | **唯一能阻止 END 的校验**（守护 I1） |

### 6.4 StateExecutor 子图

```mermaid
flowchart TD
    sub_start(["进入 State"]) --> skill_screening["skill_screening<br/>筛选本 State 可用工具/检索策略<br/>（按 State 类型裁剪工具集，减小 LLM 选择空间）"]
    skill_screening --> step_plan["step_plan<br/>把 State 拆成 Step 列表<br/>（受步数上限约束）"]
    step_plan --> step_cursor{"step_cursor_router"}

    step_cursor -- "有下一个 Step" --> step_executor["step_executor<br/>LLM 推理 / 工具调用 / 检索 / SQL 取数"]
    step_cursor -- "全部完成" --> step_merge["step_merge<br/>结果合并 + 去重 + 冲突标记"]
    step_cursor -- "重试超限" --> state_fail["state_fail<br/>标记该 State 失败"]

    step_executor --> step_eval{"step_evaluate<br/>本步产出是否可用"}
    step_eval -- "ok" --> step_cursor
    step_eval -- "可重试" --> step_retry["step_retry<br/>带修正提示重试<br/>（重试计数 ≤ N）"]
    step_retry --> step_executor
    step_eval -- "不可恢复" --> state_fail

    step_merge --> sub_end(["返回 State 结果"])
    state_fail --> sub_end

    style step_executor fill:#fff4e1
```

**设计要点**：

1. **`skill_screening` 的作用是"收窄选择空间"**：全量注册 20 个工具让 LLM 挑，错误率会显著上升。按 State 类型裁剪（如 S2 事实抽取只给 `query_facts` / `get_table_cells` / `fetch_sec_xbrl`）能同时降低错误率和 token 成本。
2. **`step_evaluate` 与 `state_evaluate` 是两级评估**：单步评估看"这步产出能不能用"，State 评估看"整个 State 的目标达没达"。两级分离使得"某一步重试"不必触发"整个 State 重规划"。
3. **`step_merge` 不只是拼接**：还负责标记冲突（如两个 Step 抽到同一科目但数值不同）——冲突必须显式暴露给 `state_evaluate`，不能静默取其一。

### 6.5 状态机定义

#### Run 级状态（当前实现）

`RunStatus` 仅含 pending/running/succeeded/failed/canceled；审批等待、重规划和版本挂起是工作流/State 状态，unknown 是步骤/调用状态，completed/degraded 是 P5 报告覆盖状态；当前首链报告为 degraded。它们不能混成一张 run 枚举。

```mermaid
stateDiagram-v2
    [*] --> pending: 创建运行
    pending --> running: worker 领取
    running --> succeeded: 最终校验及全部适用完成条件满足
    running --> failed: 已确认不可恢复且可安全收敛
    running --> canceled: 取消已请求且对账/预留可收敛
    succeeded --> [*]
    failed --> [*]
    canceled --> [*]
```

上图描述常见主路径；精确迁移以 `runs/repository.py` 及 DB 约束为准。三个终态不可由公开 resume 复活。

| 情况 | 当前持久语义 | 恢复/推进规则 |
|---|---|---|
| 进程中断 | run 不新增 paused 状态，lease 留在 PG | 过期后由 worker CAS/fencing 接管，先核对 running/unknown 调用 |
| 审批/版本挂起 | run 保持 running，workflow.phase=suspended，有明确 block_reason | 公开 resume 校验请求/版本，不构成业务授权；真实 grant 留 P6 |
| 需要修补 | workflow 进入 replan，当前及已完成前缀不改 | 后缀新修订按稳定身份安装，最多两次 replan |
| 用量或结果未知 | step/call=unknown，保留预算预留，run 不能终态 | 先对账；没有证明不能盲重发、释放或记 0 |
| 取消已请求 | 持久化意图，包括挂起/旧版本流程的安全 drain | 不发新业务；unknown/未结预留仍阻止终态 |
| 业务缺口 | 由业务评估/拟议报告表达 | 不自动改成 run 的 degraded 状态；技术失败不得伪装为正常缺口 |

### 6.6 预算与防死循环

```mermaid
flowchart LR
    A["BudgetTracker"] --> B["token 预算<br/>单 run 总上限"]
    A --> C["工具调用预算<br/>总数 + 单工具次数"]
    A --> D["重规划预算<br/>Plan 级 replay 次数"]
    A --> E["检索预算<br/>多跳轮次 ≤ 3"]

    B --> F{"任一耗尽"}
    C --> F
    D --> F
    E --> F
    F -- "是" --> G["拒绝新的消耗型操作<br/>路由到 degrade"]
    F -- "否" --> H["正常执行"]
```

**防死循环三道闸**：

1. **硬预算**：任一维度耗尽即拒绝新的消耗型操作，按冻结协议停止/收敛；不能保证所有技术失败都有降级报告。检查与扣减必须是
   PostgreSQL 中的一次原子预留（条件更新或锁定账本行），不能“先检查、调用后再扣”，否则并行
   worker 会同时看到余额充足而超支。调用结束后按真实 token/费用结算，释放未使用预留；结果未知时
   保留预留直到对账或人工裁决
2. **进展断言**：现有 P4 通过稳定动作、progress_key 和计划保护防止无进展重复；P5 的 hypothesis/requirement/来源版本去重仍按提案实现，不把简单关键词判等当作业务新证据
3. **重规划上限**：Plan 级 replan 次数 ≤ 2（超过说明计划本身有问题，应降级产出而非继续烧钱）

预算变化写入 append-only `budget_ledger`（reserve/settle/release），`runs` 上的余额只是可重建快照。
这样 crash recovery 不会靠进程内计数猜剩余额度，思维链 token 也必须计入实际结算。

### 6.7 Checkpoint 与恢复

当前恢复权威是 PG 的 runs/run_steps、run_workflows/run_states 与 run_plan_revisions；不使用 LangGraph Saver。每个 run 同时只有一个有效 owner，恢复由 worker 扫描/领取，resume 接口仅登记适用的控制请求，不直接抢占 lease。

```text
worker -> PG：领取/开始步骤、预算 reserve、发送 intent 分别持久化
worker -> supplier：事务外发送或查询
worker -> PG：核对 owner/fencing，结算+步骤结果+事件同事务

进程中断 -> 自然 lease 到期 -> 新 worker CAS 接管
         -> 先对账 running/unknown -> 复用已提交结果/安全继续
SSE -> PG：按 Last-Event-ID 查询已提交事件
```

| 数据 | 唯一权威存储 | 当前作用 |
|---|---|---|
| run/工作流/计划/State | PostgreSQL | owner、冻结版本、进度与活动计划修订 |
| run_steps | PostgreSQL | 稳定身份、规范化输入及摘要、结果/回执、attempt/时间 |
| run_events / budget_ledger | PostgreSQL | 状态事件与用量账本，均可重放核对 |
| Redis | 无恢复权威 | 可选通知，P4 首版唤醒/跨实例 Pub/Sub 暂缓；当前 PG 轮询 |

未来引入 Saver 仍须按 ADR-0053 重评，并保持单一恢复权威；不因为早期图示出现 Redis 或框架名称就视为已实现。P4-A 后续已有有限并行/计划修补代码及假业务验证，真实业务与费用接入仍开放。

**稳定动作身份**：

```
request_hash = sha256(canonical_json(validated_args))
idempotency_key = f"{run_id}:{logical_step_id}:{operation}:{request_hash}"
```

`logical_step_id` 在重试和恢复间不变，`tool_call_seq` 只用于展示，不能参与动作身份。恢复时：

1. `succeeded` 直接复用已持久化结果摘要；`failed` 按显式重试策略处理。
2. `running` 且 lease 未过期由原 worker 继续；lease 过期后用 fencing token 防止旧 worker 回写。
3. `unknown` 先用 `provider_request_id/idempotency_key` 对账；无法确认的高风险动作转人工裁决。
4. 内部数据库写入依赖同一事务、唯一约束和 compare-and-swap；外部系统没有幂等协议时不承诺
   exactly-once，只承诺不盲目重复执行和状态可解释。

---

## 7. 检索子系统

当前生产入口为 `POST /api/v1/retrieve`：结构化探针优先，必要时四路检索、RRF、同次重排和原文回查，
最后组装 EvidenceBundle。默认评分未校准时返回 `score_uncalibrated / insufficient`。
下图保留目标增强路径；其中多跳改写及完整尽调编排尚未实现，不作为当前已交付能力。

### 7.1 检索子图

```mermaid
flowchart TD
    q(["Query + 口径约束<br/>metric / period / scope"]) --> qa["query_analysis<br/>意图分类 + 要素抽取"]

    qa --> route{"router<br/>确定性优先路由"}

    route -- "事实查询（可 SQL）" --> fact_sql["fact_retrieve<br/>SQL 精确取数<br/>★ 不走向量"]
    route -- "需要文本证据" --> fanout
    route -- "需要计算" --> calc["确定性计算节点<br/>ratio / 同比 / 分位数"]

    subgraph fanout["并行检索 fan-out"]
        direction LR
        text_r["text_retrieve<br/>Lexical(pg_jieba) + pgvector → RRF"]
        table_r["table_row_retrieve<br/>表格行级独立通道"]
    end

    fanout --> rerank["rerank<br/>Qwen/Qwen3-Reranker-8B<br/>候选 ≤100 → top-8"]
    fact_sql --> bundle
    calc --> bundle
    rerank --> ev{"evidence_evaluate<br/>覆盖度 / 置信度 / 冲突"}

    ev -- "不足 且 预算允许" --> rewrite["query_rewrite<br/>多跳拆解 / 改写"]
    rewrite --> fanout
    ev -- "不足 且 预算耗尽" --> low_conf["low_confidence_bundle<br/>标记置信度不足"]
    ev -- "充分" --> ground["numeric_ground<br/>数字绑定 facts / cells"]
    ground --> bundle["EvidenceBundle"]
    low_conf --> bundle
    bundle --> ret_end(["返回证据包"])

    style route fill:#fff4e1
    style fact_sql fill:#e6ffe6
    style ev fill:#e1f5ff
```

### 7.2 设计要点

**① 确定性路由优先（这是与普通 RAG 项目的分水岭）**

```python
# 伪代码：先判断能不能确定性地回答
if intent == "fact_query" and metric_resolved and scope_resolved:
    return await fact_sql_query(...)      # ← 确定性，100% 准确
elif intent == "compute":
    return await deterministic_calc(...)  # ← 确定性
else:
    return await vector_retrieve(...)     # ← 概率性，仅用于"文本证据"
```

财务问题的正确答案大多在结构化数据里。用向量检索回答"毛利率是多少"是架构错配。

**② 表格行级独立通道**

`table_row_chunk` 的文本形态是自然语言化的行数据：

```
"合并资产负债表中，流动资产 > 应收账款，2023年12月31日为 1,234,567 千元"
```

数值型问题在这种切片上的召回率显著高于段落切片——因为段落切片的语义被无关文字稀释了。

**③ 多跳检索的收敛条件**

不是"轮次到了就停"，而是每轮必须满足**进展要求**：新增证据必须在 top-k 中出现至少一条此前未召回的证据。无新增即提前终止（省钱且避免无意义循环）。

**④ `EvidenceBundle` 结构**（完整契约见 [ADR-0029](./docs/adr/0029-p3-evidence-bundle-contract.md)，已采纳；以下为概览）

```python
class SourceFragment(BaseModel):
    """一个原文来源片段。一条证据可有多 fragment / 多 locator（行片跨多期
    数值格、跨页表、跨块正文）；原文 quote 不得由 section prefix / row_qi
    模板或模型改写伪装。"""
    doc_id: UUID
    document_hash: str
    source_version: str              # 解析/切片版本（切片重建后可追溯）
    parser_version: str
    locator_version: str
    quote_normalization_version: str
    quote: str
    locators: list[SourceLocator]    # page+bbox / table+row+col / block span / HTML DOM 锚点

class EvidenceItem(BaseModel):
    """带类型证据联合，判别字段 source_type。"""
    evidence_id: UUID
    source_type: Literal["fact", "calc", "table", "narrative"]
    source_fragments: list[SourceFragment]
    # fact：identity + Decimal 字符串 + unit/scale/currency + 真实源格定位
    # calc：公式/算子版本 + input_fact_ids + 全部输入 locator + 输出单位
    # table：行标签/期间列头/源格口径 + numeric_cell_locator（数值答案的唯一入口）
    # narrative：只作文本证据，无答案数值槽（正文数字不得充当答案数值）
    value_source_tier: Literal["committed_fact", "deterministic_calc", "table_cell"] | None
    scores: ChannelScores            # 各通道 score/rank + rrf + rerank + scoring_source

class EvidenceBundle(BaseModel):
    query: str
    intent: Intent                   # 确定性控制面判定；解释/诊断保留组合意图
    constraints: QueryConstraints    # allowed_doc_ids / entity / metric / scope /
                                     # period_type / period_start-end / currency + 解析来源
    requirements: list[SubRequirement]
    items: list[EvidenceItem]
    answer_slots: list[AnswerSlotRef]   # 只接受 fact/calc/table-cell 三种数值载体
    sufficiency: Literal["sufficient", "insufficient", "conflicting", "ambiguous"]
    retrieval_health: Literal["normal", "degraded", "failed"]   # 与 sufficiency 正交
    reason_codes: list[str]          # 检索/缺口诊断词汇（不复用 HTTP ErrorCode）
    gaps: list[Gap]
    warnings: list[Warning]
    channel_diagnostics: ChannelDiagnostics   # 每路 requested/returned/评分来源/剔除
    ranking: RankingRef              # RRF Top-100 / 同次 Top-10 / 交付 Top-8
    manifest_ref: str
    evaluation_schema_ref: str
```

同次排名关系：四路 → 去重 → RRF 全量评分 → **Top-100**（first-stage ranking）→
同一次 Rerank **Top-10**（评测口径）→ hydration 校验后最多 **Top-8** 概率证据交付；
Facts/Calc 及必要输入依赖不占概率 Top-8 预算。

### 7.3 与 Luna-AI 的差异

| 维度 | Luna-AI | FinTrace | 原因 |
|---|---|---|---|
| 向量库 | Qdrant 独立部署 | **pgvector** | 少一个组件；且事实、审计、向量同库便于事务一致性 |
| 检索路由 | Search / Modular / Agentic | **SQL 优先 + 文本通道 + 计算通道** | 财务场景有大量确定性可答问题 |
| 切片策略 | 语义 / 段落 / Token | **+ 表格行级 + 表摘要** | 财报 70% 信息在表格 |
| 证据评估 | Evidence Evaluator | 同思路 + **口径约束校验** | 必须检查证据的口径与查询口径一致 |
| 乱码防护 | `unicode_guard.py` | 自实现同能力 | 财报数字中的全半角、千分位、括号负数问题更严重 |

---

## 8. 数值锚定层（核心）

这是本项目 S 档能力的技术落点，也是与所有同类项目拉开差距的地方。

### 8.1 问题陈述

LLM 在处理长数字时错误率不可忽略，典型错误模式：

| 错误类型 | 例子 | 危害 |
|---|---|---|
| 数字抄错 | `1,234,567` → `1,234,576` | 结论可能反向 |
| 单位错位 | 千元当元，放大 1000 倍 | 量级完全错误 |
| 口径混用 | 母公司数据当合并数据 | 结论无效 |
| 期间错配 | 上年同期当本期 | 趋势判断反向 |
| 凭空生成 | 编造一个"合理"的数字 | 最危险 |
| 单位换算错 | 万元→亿元少除一位 | 量级错误 |

Prompt 约束是概率性的，**达不到 100%**。所以必须在生成之后加一道**确定性校验**。

### 8.2 锚定流水线

```mermaid
flowchart TD
    A["LLM 生成的文本 / 结构化结论"] --> B["数字 Token 抽取<br/>正则 + 单位上下文识别"]
    B --> C{"逐个数字查找锚点"}

    C -- "匹配 facts" --> D["按 metric + period + scope 精确匹配"]
    C -- "匹配 table_cells" --> E["按数值 + 单位 + 表上下文匹配"]

    D --> F{"匹配唯一?"}
    E --> F

    F -- "是" --> G["✅ 锚定成功<br/>写入 citations<br/>（page/bbox/cell_ref）"]
    F -- "多个候选" --> H["消歧：<br/>用口径约束 + 表标题 + 期间过滤"]
    F -- "无候选" --> I["❌ 未锚定"]

    H --> J{"消歧后唯一?"}
    J -- "是" --> G
    J -- "否" --> I

    I --> K{"数值是否可由<br/>已锚定值计算得出?"}
    K -- "是" --> L["✅ 计算锚定<br/>记录 calc_formula 与输入 fact_ids"]
    K -- "否" --> M["❌ 标记 UNVERIFIED"]

    G --> N["校验通过"]
    L --> N
    M --> O{"该数字所在结论的严重度"}
    O -- "重大" --> P["🚫 拒绝输出该结论<br/>降级为'待核实'"]
    O -- "一般" --> Q["⚠️ 保留但显式标注 UNVERIFIED"]

    style G fill:#e6ffe6
    style L fill:#e6ffe6
    style M fill:#ffe6e6
    style P fill:#ffe6e6
```

### 8.3 校验器接口

```python
class GroundingResult(BaseModel):
    status: Literal["anchored", "computed", "unverified"]
    anchor_type: Literal["fact", "cell", "calc"] | None
    fact_id: UUID | None
    cell_ref: tuple[UUID, int, int] | None
    calc_formula: str | None
    calc_inputs: list[UUID] | None
    evidence: Citation | None

class GroundingValidator:
    async def validate_number(
        self,
        raw: str,                      # 原文数字串
        value: Decimal,                # 解析后的数值
        context: TextContext,          # 所在句子 + 段落
        constraints: QueryConstraints, # 当前口径约束
    ) -> GroundingResult: ...

    async def validate_report(
        self, report: Report
    ) -> ReportGroundingReport:
        """报告级全量校验。返回每个数字的锚定结果 + 违规清单。"""
```

### 8.4 强制策略（对应不变量 I1）

| 场景 | 策略 |
|---|---|
| 数字锚定成功 | 正常输出，附带 citation |
| 数字可由已锚定值计算得出 | 允许，但必须记录公式与输入 fact_ids（可复算） |
| 数字未锚定 + 所在结论严重度 = 重大 | **拒绝输出**，该结论降级为"待核实（数字无法核实）" |
| 数字未锚定 + 所在结论严重度 = 一般 | 保留但显式标注 `[UNVERIFIED]`，且计入报告统计 |
| 报告中"重大结论无 citation" | **拒绝 END**，路由回 `report_repair` |

### 8.5 怎么测这个不变量

数值锚定是**可测试的不变量**，这是它比 prompt 约束强的地方：

1. **单元测试**：构造 100 条"数字 + 上下文"用例，覆盖 6 种错误模式，断言校验器全部拦截
2. **属性测试（property-based）**：随机生成数值与单位组合，断言"锚定成功的数字，其值必然等于锚点值"
3. **端到端断言**：任何一次 run 结束后，断言 `报告数字总数 == 锚定成功数 + 显式标注 UNVERIFIED 数`（守恒）

> 这三条测试是面试里最有力的证据——它证明你的可靠性主张是**被验证过的**，而不是"我加了 prompt 约束所以应该没问题"。

---

## 9. 口径模型

### 9.1 为什么口径是独立的架构层

同一个"净利润"在不同口径下是完全不同的数字：

| 维度 | 取值 | 混淆后果 |
|---|---|---|
| 合并范围 `scope` | 合并 / 母公司 | 合并口径含少数股东权益，两值差异可能巨大 |
| 时点/期间 `period_type` | 期末余额 / 期间发生额 / 平均 | 资产负债表用期末，利润表用期间，用反了数字无意义 |
| 时间区间 | 本期 / 上年同期 / 单季度 / 累计 | 单季与累计差异 4 倍 |
| 单位量纲 | 元 / 千元 / 万元 / 亿元 | 量级错误 |
| 币种 | CNY / USD / HKD | 跨国标的必须区分 |

**核心设计**：口径不是"元数据注释"，而是**一等公民**——它是 `facts` 表的 NOT NULL 约束字段，是检索的过滤条件，是证据评估的校验项，也是报告结论的显式标注项。

### 9.2 口径三元组

```python
class FactScope(BaseModel):
    """口径三元组 + 期间，任一必填项缺失则该 fact 不可用。"""
    scope: Literal["consolidated", "parent"]           # 合并 / 母公司
    period_type: Literal["point_in_time", "duration", "average"]
    unit: str                                           # 元/million/千元等计量单位文本
    scale: int                                          # > 0；可含 million/billion 的倍率
    currency: Literal["CNY", "USD", "HKD"] | None     # 币种独立于单位；来源未披露时不猜
    period_end: date
    period_start: date | None                          # duration 类必填

    def is_complete(self) -> bool:
        """不变量 I5 的判定入口。"""
        if not self.unit or self.scale <= 0:
            return False
        if self.period_type == "duration" and self.period_start is None:
            return False
        return True
```

### 9.3 口径在四个环节的强制作用

```mermaid
flowchart LR
    A["① 抽取环节<br/>NOT NULL 约束<br/>缺口径 → 写 fact_gaps<br/>不进 facts"] --> B["② 检索环节<br/>作为 SQL 过滤条件<br/>AND scope=? AND period_type=?"]
    B --> C["③ 证据评估环节<br/>校验证据口径<br/>与查询口径一致"]
    C --> D["④ 报告环节<br/>每条数字结论<br/>显式标注口径"]

    style A fill:#ffe6e6
    style D fill:#e6ffe6
```

**报告中的口径标注长这样**：

> 2023 年度（合并口径，期间发生额，人民币千元）营业收入为 1,234,567 千元，较上年同期增长 12.3%。

每个数字后面挂 `(scope=consolidated, period_type=duration, unit=CNY, scale=1000)` 的结构化标注，前端可折叠展示，导出 JSON 时保留。

### 9.4 口径对齐（同业对标的关键难点）

与同业对比时，**必须先把口径对齐再比**。这是财务分析的专业性所在，也是规则引擎必须做的事：

```python
async def align_scope(
    target: Fact, peer: Fact
) -> tuple[Fact, Fact] | AlignFailure:
    """口径对齐。无法对齐时返回失败而非强行比较。"""
    if target.scope != peer.scope:
        # 尝试通过附注数据换算（如母公司 + 少数股东权益 = 合并）
        converted = await try_convert_scope(peer, target.scope)
        if converted is None:
            return AlignFailure(reason="scope 不可对齐")
        peer = converted
    if target.scale != peer.scale:
        peer = rescale(peer, target.scale)
    return target, peer
```

> **无法对齐时必须显式失败**，而不是"差不多就比"。规则引擎输出 `AlignFailure` 后，对应的对标结论标记为"口径不可比"——这本身就是一条有价值的尽调发现。

---

## 10. 工具治理：MCP 网关与 HITL

### 10.1 网关作为模型外部副作用的唯一入口

本节约束模型/工作流发起的外部工具动作。`FactsCommitter`、摄取落库、状态迁移等内部确定性
写入继续走领域服务与数据库事务；把这些内部写入强行绕到 MCP 会破坏事务原子性，也不会增加安全性。

```mermaid
flowchart TD
    A["workflow 节点<br/>（模型输出的工具意图）"] --> B["MCP Gateway"]

    B --> C["① 注册表校验<br/>工具是否已注册"]
    C --> D["② Schema 校验<br/>参数是否符合 Pydantic 模型"]
    D --> E["③ 风险分级<br/>读取 ToolRiskLevel"]
    E --> F{"④ 稳定动作身份<br/>状态 + lease + request_hash"}
    F -- "succeeded" --> G["返回已持久化结果<br/>不重复执行"]
    F -- "running / unknown" --> R["续租或对账<br/>必要时转 HITL"]
    F -- "可领取" --> H{"⑤ 授权与预算预留"}

    H -- "L0 / L1" --> I["直接执行"]
    H -- "L2 / L3" --> J["抛 ApprovalRequired<br/>→ HITL 流程"]
    H -- "在拒绝黑名单中" --> K["🚫 直接拒绝<br/>不进入审批"]

    I --> L["⑥ 写 running 后执行<br/>透传供应商幂等键"]
    J --> M["挂起 → 等审批 → resume"]
    M --> L
    L --> N["⑦ 结果序列化 + 脱敏"]
    N --> O["⑧ 事务写 tool_calls 状态<br/>run_event + budget settle"]
    O --> P["⑨ 写 audit_logs（可检测篡改链）"]
    P --> Q["返回给 workflow"]

    style J fill:#ffe6e6
    style K fill:#ffe6e6
    style G fill:#e1f5ff
```

### 10.2 风险分级（为财务场景重新定义语义）

Luna-AI 的分级是为"OS 操作"设计的（文件修改、系统命令）。财务场景需要重新定义：

| 等级 | 语义 | 工具 | 策略 |
|:---:|---|---|---|
| **L0** | 纯读取，无外部依赖 | `get_document_outline`、`search_chunks`、`get_page_image`、`query_facts`、`get_table_cells`、`calc_financial_ratio` | 直接放行 |
| **L1** | 读外部数据（有网络/配额成本） | `fetch_sec_xbrl`、`fetch_peer_filing`、`fetch_market_data`、`search_news` | 放行 + 审计 |
| **L2** | **产生持久副作用或外发** | `export_report`（写盘/外发）、`import_document`（入库、占存储）、`recompute_all_facts`（重跑批处理、耗资源） | **需人工确认** |
| **L3** | 破坏性或不可逆 | `delete_document`、`purge_run_data` | **需显式授权**；`execute_sql_write` **默认不注册** |

**为什么 L1 也要审计**：外部数据会影响结论，必须能回答"这个结论是基于什么时候拉的什么数据"。

### 10.3 结论侧 Gating（本项目对 Luna 的扩展）

Luna 的 gating 只作用于"工具调用"。财务场景里，**最危险的输出不是工具调用，而是报告里的断言**。所以把 gating 扩展到结论侧：

| 触发条件 | 动作 |
|---|---|
| 结论严重度 = 重大 且 citation 数 = 0 | **拒绝输出**，降级为"待核实" |
| 结论严重度 = 重大 且 存在 UNVERIFIED 数字 | **拒绝输出**，降级 |
| 报告外发（`export_report`） | L2，强制人工签核 |
| 报告中 confirmed 假设数 = 0 但 rejected 数 > 5 | 提示"证据充分性异常"，建议人工复核 |

> 这个概念（gating 从"管副作用"扩展到"管结论"）在面试里很好展开：**它体现你理解"Agent 的风险面不只在动作，也在输出"**。

### 10.4 HITL 挂起与恢复时序

```mermaid
sequenceDiagram
    autonumber
    participant WF as 原生工作流引擎
    participant GW as MCP Gateway
    participant DB as PostgreSQL
    participant API as FastAPI
    participant UI as 前端 (SSE)

    WF->>GW: invoke_tool(tool, args, run_id, step_id)
    GW->>GW: 幂等检查 + 风险分级
    GW->>DB: INSERT tool_calls(status=pending, idempotency_key)

    alt L0 / L1
        GW->>DB: UPDATE tool_calls(status=ok, result_digest)
        GW->>DB: INSERT audit_logs
        GW-->>WF: 返回结果
    else L2 / L3
        GW->>DB: INSERT approvals(status=pending, call_id, risk_level, payload)
        GW-->>WF: raise ApprovalRequired(approval_id)
        WF->>DB: 写 checkpoint（挂起态）+ run.status=WAITING_APPROVAL
        WF->>API: publish EVT_APPROVAL_REQUIRED
        API-->>UI: SSE 推送审批卡片<br/>（工具名 / 风险等级 / 参数 / 影响说明）
        UI->>API: POST /approvals/{id}/decide {decision, reason}
        API->>DB: UPDATE approvals(status=approved|denied, decided_by, decided_at)
        API->>DB: INSERT audit_logs(approval_decision)

        alt 批准
            API->>WF: resume(run_id, checkpoint_id, approval_id)
            WF->>GW: 重新调用（携带 approval_id）
            GW->>GW: 校验 approval 有效且属于本 call
            GW->>DB: UPDATE tool_calls(status=ok)
            GW-->>WF: 结果
        else 拒绝
            API->>DB: INSERT run 级拒绝黑名单(tool, rule_code)
            API->>WF: resume(run_id, 携带 denied 结果)
            WF->>WF: state_evaluate = fail → plan_replan<br/>（不得再提议同一工具）
        end
    end
```

### 10.5 三个关键约束

1. **审批失效保护**：`approval_id` 必须与本 `call_id` 绑定，且一次性使用。防止"批了 A 却被用来执行 B"。
2. **拒绝黑名单**：被拒工具在本次 run 内不允许被 `plan_replan` 再次提议。这是防止"换个说法再试一次"的关键（R6 的兄弟风险）。
3. **无绕过路径**：单测断言 —— workflow 中由模型选择的工具不允许直接引用工具实现模块，
   只能引用 `mcp.gateway`。内部领域持久化不属于这条规则。

---

## 11. 可观测性与审计

### 11.1 TraceID 贯穿

```
HTTP 请求 → 生成 trace_id（或透传）
   → 日志（结构化 JSON，每条带 trace_id）
   → run/workflow 上下文与持久事件（trace_id 随运行传递）
   → run_steps（每个节点/步骤一行，带 trace_id）
   → tool_calls（每次工具调用带 trace_id）
   → LLM 调用（记录 prompt hash、tokens、latency、ttft）
   → SSE 事件（每个事件带 trace_id）
   → 前端回放页（按 trace_id 聚合全部记录）
```

### 11.2 审计日志的 hash chain 与外部锚定

```python
async def append_audit(entry_type: str, payload: dict) -> None:
    async with db.transaction():
        prev = await db.fetch_one(
            "SELECT seq, entry_hash FROM audit_logs ORDER BY seq DESC LIMIT 1 FOR UPDATE"
        )
        seq = (prev.seq + 1) if prev else 1
        prev_hash = prev.entry_hash if prev else "GENESIS"
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        entry_hash = sha256(f"{prev_hash}|{seq}|{canonical}".encode()).hexdigest()
        await db.execute(
            "INSERT INTO audit_logs(seq, entry_type, payload, prev_hash, entry_hash) "
            "VALUES ($1,$2,$3,$4,$5)",
            seq, entry_type, payload, prev_hash, entry_hash,
        )
```

**`FOR UPDATE` 是必须的**：否则并发写入会产生 hash 链分叉。这是并发场景下容易被忽略的正确性细节。

应用数据库角色对审计表只授予 INSERT/SELECT；链头按固定周期签名后写入独立对象存储或外部
日志系统。没有这个外部锚点，攻击者可重写整链或删除尾部再重算，内部校验仍会通过。

**校验接口**：`POST /audit/verify` 重算全链、检查 `seq` 连续性，并核对最近外部签名链头；
返回首个不一致位置。该机制提供 tamper evidence，不声称数据库记录不可篡改。

### 11.3 回放（Replay）

按 `trace_id` 聚合出完整时间线，前端展示：

| 时间 | 节点 | 事件 | 详情 |
|---|---|---|---|
| t0 | run_init | state_transition | 加载 run，恢复 cursor=3 |
| t1 | state_executor | step_start | State S2 / Step 1 |
| t2 | — | tool_call | `query_facts` (L0) → 12 rows, 45ms |
| t3 | — | llm_call | prompt#a3f2, 1.2k in / 0.4k out, ttft 380ms |
| t4 | state_evaluate | verdict=fail | 缺 S4 对标数据 |
| t5 | plan_replan | replan#1 | 插入 2 个修补步骤 |
| t6 | — | approval_required | `fetch_peer_filing` (L1) 自动放行 |
| t7 | final_verify | grounding_check | 3 个数字 UNVERIFIED → 1 条结论降级 |

> 回放的价值在于回答"**为什么排除了假设 2**"这类问题。所以 `evidence` 表里 `polarity=refutes` 的记录必须在回放中可见。

---

## 12. 上下文治理与 Prompt 版本化

### 12.1 上下文分层

| 层 | 内容 | 生命周期 | 存储 |
|---|---|---|---|
| 系统层 | 角色设定、输出规范、口径纪律 | 固定 | Prompt 模板 |
| 任务层 | goal、peer set、期间范围 | run 级 | `runs.goal` |
| 计划层 | Plan、cursor、已完成 State 摘要 | run 级 | state + `run_steps` |
| 证据层 | 当前 State 的证据包 | 步骤级 | `EvidenceBundle` |
| 摘要层 | 已完成 State 的压缩摘要 | run 级 | state（压缩后） |

**关键纪律**：**已完成 State 的原始证据不进入后续 State 的 prompt**，只进摘要。否则上下文会被大量无关证据污染（GIGO），且 token 成本线性爆炸。

### 12.2 压缩必须留审计

```python
class CompressionAudit(BaseModel):
    scope: str                  # 压缩范围（哪个 State / 哪个阶段）
    tokens_before: int
    tokens_after: int
    ratio: float
    dropped_digests: list[str]  # 被丢弃内容的 digest（可追溯，不存全文）
    kept_fact_ids: list[UUID]   # 被保留的事实（数字不压缩）
    strategy: str               # 压缩策略标识
```

> **数字与事实不参与压缩**。压缩只作用于叙述性文本与中间推理。这是与通用上下文压缩的关键差异。

### 12.3 Prompt 版本化

当前已在 P4 实现，模型见 `db/models/workflow.py::PromptTemplate`，登记/严格渲染/激活见 `prompts/registry.py`：

| 字段/契约 | 当前语义 |
|---|---|
| template_id + version | 复合身份；同版本内容/变量冲突拒绝 |
| content / content_sha256 / variables | 内容、摘要和声明变量共同校验，StrictUndefined 拒绝缺失/额外变量 |
| active | 每个 template_id 至多一个 active；新登记不自动激活 |
| run 内模板快照 | 创建流程时冻结版本、内容、hash 和变量，恢复不重新读取当前 active |

当前默认模板服务于 P4 协议夹具，不等于真实归因模型已接入。P5 将真实提示/输出及每次发送计量绑定到冻结版本；P7 的上下文治理继续复用已有注册表，不再重复建模板表。

---

## 13. 记忆系统（克制版）

Luna-AI 有完整的三层记忆（短期/情节/长期）。**财务尽调场景对记忆需求很弱**——每次尽调是一个独立任务，跨任务的知识沉淀价值有限（口径映射表已由 `metric_dict` / `concept_map` 承担）。

所以本项目**大幅降级**记忆模块，只保留：

| 层 | 保留 | 用途 | 存储 |
|---|---|---|---|
| run 工作记忆 | ✅（P4 规划） | 当前任务的 Plan / cursor / 证据池 | PostgreSQL checkpoint；Redis 仅缓存 |
| 标的画像 | ✅（轻量） | 某标的历史口径偏好（如该公司习惯用"千元"） | PG |
| 跨会话长期记忆 | ❌ | 不做 | — |
| 情节记忆 | ❌ | 不做 | — |

**理由**：简历项目的每一分精力都应该投入差异化能力。把长期记忆做成"能记住用户偏好"是通用聊天机器人的能力，对本项目不构成加分，反而稀释了"数值可信"的主线。

> 但**保留"事实写入必须经控制面 commit"这一原则**——它从 Luna 的"记忆提交控制"同构映射为 `FactsCommitter`，是 I1/I5 的实现手段。

---

## 14. 与 Luna-AI 的借鉴映射

### 14.1 直接采用（全套借鉴）

| Luna-AI 机制 | 源文件 | FinTrace 用法 | 借鉴的核心思想 |
|---|---|---|---|
| 动态 DAG（固定图 + Plan + Cursor） | `workflow/dag/engine.py` | 编排内核（§6） | 把可变部分放进 state、固定部分放进图，为每步提供明确持久化边界 |
| 路由函数纯函数化 | `workflow/dag/nodes/cursor_router.py` | `dd/cursor_router.py` | 决策逻辑无 IO → 可独立单测 → 状态机 bug 大幅减少 |
| 三维预算控制 | `workflow/dag/budget.py` | `dd/budget.py` | 自愈能力必须有成本上限，否则变成烧钱循环 |
| 并行步骤 checkpoint | `workflow/dag/checkpoint_manager.py` | P4 后续并行阶段 | 借鉴粒度思想；唯一恢复状态改存 PostgreSQL，不采用 Redis TTL 作为真相 |
| 图工厂与节点注册表分离 | `workflow/graph_factory.py`、`registry.py` | `workflow/graph_factory.py`、`registry.py` | 图拓扑与节点实现解耦 → 框架升级影响面可控 |
| 结构化输出强校验 | `agent/schemas/` | 全项目 | 模型输出必须过 Pydantic，不合格即重试/拒绝 |
| Prompt 目录化组织 | `prompt/simple/*` | `prompt/` | 模板按用途分目录，便于版本化与检索 |
| 模型外部副作用唯一入口 | `mcp/gateway.py` | `mcp/gateway.py` | 模型不能直连外部动作，网关负责授权、预算、审计与对账 |
| Risk Level 分级 | `mcp/types.py`（L0~L3） | `mcp/types.py` | 风险分级而非布尔开关，策略可细调 |
| HITL 挂起/恢复 | `gating/scheduler.py`、`service.py`、`snapshot.py` | `gating/` | 审批与 checkpoint 结合 → 危险动作可控且可恢复 |
| TraceID 全链路 | `docs/system/日志、监控与审计方案.md` | `observability/` | 可观测性前置，不留到最后 |
| 多策略切片 | `rag/chunker.py` | `chunking/` | 不同内容形态需要不同切片策略 |
| 混合检索 | `rag/hybrid_retriever.py`、`bm25_retriever.py` | `rag/hybrid.py` | 词频与语义互补，单一路径不够 |
| 编码防护 | `rag/unicode_guard.py` | `rag/unicode_guard.py` | 中文场景的编码/截断问题必须显式处理 |

### 14.2 采用但需改造

| Luna-AI 机制 | 改造点 | 为什么必须改造 |
|---|---|---|
| MCP 风险分级语义 | L0~L3 语义从"OS 操作"改为"读取/外发/破坏" | Luna 面向桌面 OS 操作（文件、命令），财务场景的副作用形态完全不同 |
| HITL 作用域 | 从"工具调用侧"扩展到"**结论侧**"（§10.3） | 财务场景最危险的输出是报告断言，不只是工具调用 |
| 混合检索路由 | 增加"**SQL 优先**"的确定性路由 | 财务问题大量可确定性回答，用向量检索是架构错配 |
| 切片策略 | 增加表格行级、表摘要切片 | 财报 70% 信息在表格 |
| 记忆系统 | 大幅降级为 run 级工作记忆（§13） | 尽调任务独立性强，长期记忆价值低 |
| 上下文压缩 | 增加"**数字与事实不参与压缩**"约束 | 通用压缩会破坏数值精确性 |
| 审计日志 | 增加 **hash chain + 外部锚定** 以检测篡改 | 尽调报告的审计要求高于陪伴型助理；单链不能防整链替换/截断 |
| Prompt 版本化 | 增加 `content_hash` 写入 LLM 调用记录 | 支持"指标变化是否由 prompt 变更引起"的归因 |
| 状态机 | 增加"终态不可迁移"断言 | 尽调结果的不可变性是合规要求 |

### 14.3 明确不借鉴（含理由）

| Luna-AI 机制 | 不借鉴的理由 |
|---|---|
| **情绪状态机（ESM）** | 双轨状态机（WSM/ESM）是为"陪伴体验"服务。尽调场景引入情绪状态是纯粹复杂度，且在面试中会被质疑"为什么要做这个" |
| **Live2D / TTS / 多模态表现** | 产品体验层，与"高可靠尽调"主线无关。投入产出比极低 |
| **Electron 桌面端** | Next.js + SSE 能用 1/3 的时间达到同等演示效果。桌面端唯一优势（本地文件访问）在 Web 端用上传即可解决 |
| **多 Agent 协作（Phase 15）** | Luna 自己也未完成。单人项目做多 Agent 容易沦为一堆互相调用的玩具，不如把单条链路做深。**替代方案**：用 P4 有限动作组/TaskGroup 实现"多 hypothesis 并行归因"，既有并行度又不引入多 Agent 的上下文治理复杂度 |
| **自研 Worker Pool 调度器** | `worker_pool.py` + `ready_queue.py` 是自研调度。MVP 复用已实现的有限动作组、TaskGroup 和确定性 join。自研调度留作可选增强（只在前面都做完时才考虑） |
| **Qdrant 独立向量库** | pgvector 够用，且"一个 PostgreSQL 同时承载关系/向量/全文/审计"在简历上是**更强的加分点**（体现技术选型的克制） |
| **OS Keychain 密钥管理** | 桌面端特有能力。服务端用环境变量 + 启动 fail-fast 即可 |
| **主动感知与后台任务（Phase 16）** | 与本项目场景不符（尽调是用户主动发起的一次性任务） |

### 14.4 一句话总结借鉴策略

> **借"控制面设计"的内核，不借"陪伴产品"的外壳。**
>
> Luna 的可迁移资产是：控制面 SSOT、动态 DAG 的 Plan/Cursor 拆分、预算约束、模型工具网关、风险分级、可观测前置。这些是**架构模式**，与业务领域无关。
>
> Luna 不可迁移的是：情绪状态机、多模态表现、桌面端集成。这些是**产品形态**，换个领域就失去意义。

---

## 15. 关键设计决策（ADR）

每条 ADR 都是面试中"为什么这么设计"的答案。**P0 的 8 篇决策记录已落地在
[`docs/adr/`](./docs/adr/)**（含背景 / 决策 / 备选 / 代价四段）。下表是架构级决策总览，
其中 ADR-07 已细化为独立文档 [`docs/adr/0008-pdf-parsing-pymupdf.md`](./docs/adr/0008-pdf-parsing-pymupdf.md)。

| # | 决策 | 备选方案 | 选择理由 | 代价 |
|:---:|---|---|---|---|
| ADR-01 | 用 **pgvector** 而非 Qdrant | Qdrant / Milvus / Chroma | 关系数据、向量、全文、审计同库 → 事务一致（事实与向量可同事务写入）、少一个运维组件 | 超大规模（亿级向量）性能不及专用库；本项目规模远未触及 |
| ADR-02 | **动态 DAG = 固定图 + Plan + Cursor** | 单节点内 while 循环 / 每个任务动态建图 | 每步是真实节点 → 获得明确持久化边界、可实时展示进度、可单步重试与审批；动态建图会失去图的可测试性 | 仍需实现持久状态、事务、lease 与恢复协议；state 更复杂 |
| ADR-03 | **确定性内核 + LLM 外壳** | 全 LLM 端到端 / 全规则 | 数字与规则由确定性代码负责 → 可靠性从概率域挪到确定域；消融实验可量化 LLM 的贡献与不足 | 需要维护规则库与指标字典（脏活）；规则覆盖不全时会漏检 |
| ADR-04 | 口径作为 **NOT NULL 一等公民** | 作为可选元数据注释 | 口径错用是财务分析最致命的错误；NOT NULL + 硬过滤让"防错"变成数据库层保障而非人的自觉 | 抽取阶段会有大量 fact 因口径不全被拒（这是**特性不是 bug**，同时产出 `fact_gaps` 诊断） |
| ADR-05 | 数字锚定层作为**后处理校验** | prompt 约束 / 让 LLM 直接读结构化表 | prompt 是概率约束，达不到 100%；后处理校验可被单元测试与属性测试守护 → 变成**可验证的不变量** | 多一轮校验开销；部分数字因无法锚定而降级，损失少量信息 |
| ADR-06 | 保留 **PG 全文索引 + jieba 应用层分词** | Elasticsearch / PG 的 zhparser 扩展 | 不引入 ES（运维成本）也不依赖 PG 扩展（可移植性）；中文分词在应用层可控可测 | 写入时多一步分词；无法利用 PG 内置中文分词优化 |
| ADR-07 | **PDF 解析选 PyMuPDF (fitz)** | pypdfium2 + pdfplumber（两者 MIT/BSD） | 本项目为**个人非商业项目，AGPL 可接受**；PyMuPDF 覆盖文本层抽取、版面 block、页面渲染，能力与性能均优于组合方案；**表格结构改由结构化申报源提供**（见 ADR-13 行） | **AGPL 是传染性许可**：若未来需闭源分发或商用，必须替换。因此 `ingest/parser.py` 必须保持为可替换的接口层（返回统一的 `PageData`/`TableData` 结构），回退方案已记录在案 → 详见 [ADR-0008](./docs/adr/0008-pdf-parsing-pymupdf.md) |
| ADR-13 | **表格抽取以结构化数据源为主路径** | ①PDF-only；②PDF + `pymupdf-layout` 布局模型；③TATR 结构识别；④视觉模型直读 | 5 份真实年报实测：三大表**没有线框**，`find_tables(strategy="lines")` 把行背景斑马纹当分隔线（三大表命中 0/5，JPMorgan 误报 5275 张表）；结构化表格解析命中 **14~15/15** | 需维护锚点词表与两类输入路径；PDF/扫描件只能 best-effort → 详见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md) |
| ADR-08 | **图表由代码生成配置，数字由 facts 提供** | 让 LLM 生成图表代码/图片 | LLM 只产出"画什么"的配置，数字仍走锚定层 → 图表不会成为数字泄漏的后门 | 图表类型受限（需预置模板） |
| ADR-09 | **不做多 Agent 协作** | Planner/Executor/Critic 多 Agent 架构 | 单人项目下多 Agent 的上下文治理成本会吞掉全部工期，且容易变成"互相调用的玩具"；用现有有限动作组可获得并行度而不引入该复杂度 | 失去"多 Agent"这个简历关键词（但可用"并行证据收集 + 计划-执行-评估循环"替代表述，反而更实在） |
| ADR-10 | **审批拒绝后进入 run 级黑名单** | 允许重规划再次提议 | 防止"换个说法再试一次"绕过人工否决；这是安全语义而非实现细节 | 某些合法场景下用户改主意后需新建 run |
| ADR-11 | **审计日志用 hash chain + 外部签名链头** | 普通 append-only 表 / 仅 hash chain | 链内修改、尾部截断和整链替换都有独立校验材料 | 写入需串行，且要维护独立锚点与密钥轮换 |
| ADR-12 | **数字与事实不参与上下文压缩** | 统一压缩全部上下文 | 压缩会破坏数值精确性；叙述可压缩，数字不可 | 上下文体积下降幅度受限 |
| ADR-14 | **阶段验收用版本化评测集与全分母指标** | 单一准确率 / 单测与覆盖率代替业务评测 | 固定 manifest、holdout、分子/分母和零容忍错误，避免高精确率掩盖大量 `no_data` | 标注与数据治理成本增加；总体高分仍可能被硬错误阻断（详见 [ADR-0027](./docs/adr/0027-stage-acceptance-evidence-contract.md)） |
| ADR-15 | **用 `uv.lock` 固定 Python 依赖** | Poetry / pip freeze / 仅版本下限 | 标准 PEP 621 声明不变，冻结安装共享同一解析图；双干净环境已验收 | 增加固定版本 uv 工具与 lock diff 维护（详见 [ADR-0028](./docs/adr/0028-uv-lockfile-reproducibility.md)）；远程 CI 尚未实测 |

---

## 16. 演进路线

架构与 `ROADMAP.md` 的 Phase 一一对应。这里给出"每个 Phase 完成后架构上新增了什么"。

```mermaid
flowchart LR
    P0["P0 工程基线<br/>trace_id · 配置 · 健康检查"] --> P1["P1 摄取层<br/>L1 原始层数据模型就绪"]
    P1 --> P2["P2 事实层<br/>L3 事实层 + 口径模型 + Grounding 雏形"]
    P2 --> P3["P3 检索层<br/>L2 检索层 + EvidenceBundle"]
    P3 --> P4["P4 编排内核<br/>双层动态 DAG + checkpoint + 预算"]
    P4 --> P5["P5 业务层<br/>规则引擎 + 假设生命周期 + 报告 + Grounding 全量"]
    P5 --> P6["P6 治理层<br/>MCP 网关 + HITL + hash-chain 审计"]
    P6 --> P7["P7 可观测/前端<br/>回放 + 引用高亮 + SSE"]
    P7 --> P8["P8 评测<br/>消融实验 + 指标固化"]

    style P2 fill:#ffe6e6
    style P4 fill:#e1f5ff
    style P5 fill:#ffe6e6
```

### MVP 边界（最小可演示版本）

以下是早期演示裁剪设想，不能替代现行阶段退出门；尤其 P5 的完整提案和 ROADMAP 要求不因“少数 State/规则演示”自动完成。若以后实际裁剪范围，须明确版本和交付边界，不能改签旧成绩。

如果时间紧张，早期设想的演示集合包括：

- P0 全部
- P1 的**结构化申报源表格路线**（放弃原生 PDF 与扫描件的高质量还原，
  它们降为 best-effort；见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）
- **P2 完整**（口径模型 + Grounding 雏形）— **不可裁**
- P3 的 Lexical + 向量 + RRF（放弃多跳与 rerank 调优）
- **P4 的 Plan/Cursor + PostgreSQL 持久恢复**（放弃并行步骤）
- P5 的 3 个 State（S1 定位 / S2 抽数 / S8 报告）+ 5 条规则
- P6 的 L0/L1 + 一个 L2 审批流
- P8 的数值锚定率 + 事实准确率两个指标

**MVP 可以砍掉**：多跳检索、并行证据收集、图表、回放 UI、上下文压缩、hash chain（用普通 append-only 替代）。

> **裁剪原则**：S 档能力（P2 事实层 + 口径 + Grounding）**永远不裁**，因为它们是这个项目存在的理由。裁掉的应该是 C 档（RAG 调优）和 D 档（前端美化）。

---

## 附：架构自检清单

实现过程中用这份清单定期自检——**每一项都应该能用一条测试或一个数据库约束证明**。

| # | 不变量 | 证明方式 | 状态 |
|:---:|---|---|:---:|
| I1 | 数字不可由 LLM 产生 | `validate_report` 单测 + 属性测试 + 端到端守恒断言 | ☐ |
| I2 | 模型外部副作用必须经过网关 | import-linter 静态检查 + 网关单元测试（无绕过路径） | ☐ |
| I3 | 目标不可变 | `goal_lock` 后写入 goal 抛异常的单测 | ☐ |
| I4 | 已确认步骤可断点恢复 | 四个窗口各 10 次真实 `kill -9`/强制终止；最终状态与结果 digest 对齐基线 | ☐ |
| I5 | 口径缺失不入推理 | DB NOT NULL 约束 + 检索层过滤单测 | ☐ |
| — | 外部动作不盲目重放 | 稳定动作键 + lease/fencing + unknown 对账集成测试 | ☐ |
| — | 审计篡改可检测 | hash chain + 外部链头；修改/截断/整链替换各 ≥30 个注入变体，检测率 100% | ☐ |
| — | 拒绝不被绕过 | 拒绝黑名单 + 重规划不得重提的单测 | ☐ |
| — | 预算不超支 | 10 worker、≥1,000 次并发 reserve/settle/release；0 超支且账本可重建快照 | ☐ |
