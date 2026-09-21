# FinTrace 架构设计

> 本文档描述 FinTrace 的完整架构：分层、数据模型、LangGraph 图拓扑、状态机、数值锚定机制、工具治理，以及**与 Luna-AI 的逐条借鉴映射**。
>
> 配套文档：[`ROADMAP.md`](./ROADMAP.md)（分阶段实施路线）

---

## 目录

- [1. 设计目标与不变量](#1-设计目标与不变量)
- [2. 系统总览](#2-系统总览)
- [3. 控制面与数据面分离](#3-控制面与数据面分离)
- [4. 目录结构](#4-目录结构)
- [5. 数据模型](#5-数据模型)
- [6. LangGraph 编排内核](#6-langgraph-编排内核)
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
| I2 | **副作用必须经过网关** | 网关是唯一执行入口；单测断言无绕过路径 | 不可审计、不可控、危险动作失控 |
| I3 | **目标不可变，步骤可重规划** | `goal_lock` 后 state 层写保护断言 | 长程任务漂移，"跑偏了还在跑" |
| I4 | **任何一步都可断点恢复** | 每步为真实图节点 + checkpoint | 长任务崩溃即全部重来，不可用 |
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
│  │              LangGraph 编排内核（双层动态 DAG）                    │     │
│  │   固定主图 + Plan 列表 + Cursor 指针                              │     │
│  │   └─ StateExecutor 子图：固定子图 + Step 列表 + StepCursor        │     │
│  │   Checkpoint(图级 PG / 步骤级 Redis) · BudgetTracker · Replan     │     │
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
│   │        MCP 工具网关（副作用唯一入口）+ 风险分级 + 审计      │          │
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
│  Redis 7 :  短期工作记忆 · 事件总线(Pub/Sub) · 步骤级 checkpoint(24h TTL) │
│  MinIO(可选) : 原始 PDF · 页面渲染图                                       │
└──────────────────────────────────────────────────────────────────────────┘
```

### 2.2 依赖方向（分层约束）

```mermaid
flowchart TD
    A["api 层<br/>FastAPI / SSE / DTO"] --> B["workflow 层<br/>LangGraph 图与节点"]
    B --> C["领域服务层<br/>facts / rag / rules / grounding / mcp"]
    C --> D["基础设施层<br/>db / llm / cache / storage / observability"]

    A -.->|禁止| D
    C -.->|禁止反向依赖| B
    B -.->|禁止绕过网关直连副作用| E["外部副作用<br/>文件 / 网络 / 写库"]
    C --> E

    style E fill:#ffe6e6
```

**硬规则**：
- `api` 层不允许直接访问 DB（必须经领域服务）
- `workflow` 层不允许直接调用外部副作用（必须经 MCP 网关）
- 领域服务之间**不允许循环依赖**（`facts` 不依赖 `rag`，`rag` 可依赖 `facts` 的只读查询接口）

---

## 3. 控制面与数据面分离

借鉴 Luna-AI 最核心的一条：**Python 控制面是唯一权威（SSOT）**，模型只产出意图与参数，不产生副作用。

| 职责 | 归属 | 说明 |
|---|---|---|
| 状态流转决策 | 控制面 | LangGraph 路由函数是纯函数，可单测 |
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

> 标注 ✅ 的模块已在 **P0** 落地（含测试），其余为规划。P0 的实际实现见
> [README.md](./README.md) 与 [docs/adr/](./docs/adr/)（8 篇 P0 决策记录）。

```
fintrace/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── envelope.py       # ✅ EnvelopeAPIRoute（自动信封化，P0 核心机制）
│   │   │   ├── routers/          # ✅ health / meta；规划：documents / runs / retrieve / approvals
│   │   │   ├── schemas/          # ✅ ApiResponse / PageMeta
│   │   │   └── middleware/       # ✅ trace（纯 ASGI）/ errors（异常处理器）
│   │   ├── config/               # ✅ 三层配置 + 动态覆盖白名单 + fail-fast 校验
│   │   ├── errors/               # ✅ 分段错误码 + 异常体系（导入期三表自检）
│   │   ├── observability/        # ✅ trace 上下文 / JSON 日志 / 脱敏 / SSE
│   │   ├── health/               # ✅ 检查注册表 / 具体检查 / 服务（liveness 与 readiness 分离）
│   │   ├── db/                   # ✅ 引擎、会话、模型基类；规划：完整业务表
│   │   ├── cache/                # ✅ Redis 封装（降级不阻断启动）
│   │   ├── llm/                  # ✅ OpenAI Compatible 客户端（P0 仅健康检查能力）
│   │   ├── utils/                # ✅ ID、时钟
│   │   ├── ingest/               # ★ 文档摄取（P1）
│   │   │   ├── parser.py         #   PyMuPDF(fitz) 封装：文本层/版面/渲染
│   │   │   ├── layout.py         #   版面分析 → blocks
│   │   │   ├── tables.py         #   表格识别三级降级
│   │   │   ├── merge_tables.py   #   跨页表格合并 + header_path
│   │   │   ├── normalize.py      #   单位/期间/数值归一
│   │   │   └── pipeline.py       #   编排 + 进度事件 + 幂等
│   │   ├── chunking/             # 多策略 chunker（text / table_row / table_summary）
│   │   ├── embed/                # BGE-M3 批量向量化
│   │   ├── facts/                # ★ 结构化事实层
│   │   │   ├── extractor.py      #   双通道抽取
│   │   │   ├── metric_dict.py    #   指标字典
│   │   │   ├── concept_map.py    #   XBRL concept ↔ 中文科目
│   │   │   ├── calendar.py       #   期间/时间轴归一
│   │   │   ├── committer.py      #   ★ 事实唯一落盘入口
│   │   │   ├── reconcile.py      #   勾稽关系校验
│   │   │   └── xbrl_check.py     #   XBRL 交叉校验
│   │   ├── rag/                  # ★ 检索子系统
│   │   │   ├── bm25.py
│   │   │   ├── vector.py
│   │   │   ├── hybrid.py         #   RRF 融合
│   │   │   ├── rerank.py
│   │   │   ├── table_row.py      #   表格行级独立通道
│   │   │   ├── router.py         #   确定性优先路由（SQL 优先于向量）
│   │   │   ├── multi_hop.py      #   多跳 agentic 检索 + 预算
│   │   │   ├── evidence_eval.py  #   证据充分性评估
│   │   │   └── unicode_guard.py  #   乱码/截断防护
│   │   ├── grounding/            # ★ 数字锚定层
│   │   │   ├── extractor.py      #   从文本中抽取数字 token
│   │   │   ├── matcher.py        #   数字 → fact / cell 绑定
│   │   │   ├── validator.py      #   校验 + 降级策略
│   │   │   └── report_check.py   #   报告级全量校验
│   │   ├── rules/                # ★ 确定性规则引擎
│   │   │   ├── engine.py
│   │   │   ├── dsl.py            #   规则声明式定义
│   │   │   └── rules/            #   勾稽类 / 异动类 / 治理类
│   │   ├── workflow/             # ★ LangGraph 编排
│   │   │   ├── graph_factory.py  #   图构建（唯一入口）
│   │   │   ├── registry.py       #   节点/路由注册表
│   │   │   ├── context.py        #   DueDiligenceState 定义
│   │   │   ├── events.py         #   事件发布
│   │   │   ├── nodes/impl/       #   外层主图节点
│   │   │   └── dd/               #   Plan + Cursor 动态 DAG
│   │   │       ├── engine.py
│   │   │       ├── cursor_router.py
│   │   │       ├── budget.py
│   │   │       ├── checkpoint_manager.py
│   │   │       ├── planner.py
│   │   │       ├── replanner.py
│   │   │       └── nodes/        #   state_executor 子图节点
│   │   ├── mcp/                  # ★ 工具网关
│   │   │   ├── gateway.py        #   唯一入口 + 风险分级 + 三阶段路由
│   │   │   ├── registry.py       #   工具注册
│   │   │   ├── types.py          #   ToolRiskLevel L0~L3
│   │   │   ├── executor.py
│   │   │   └── tools/            #   具体工具实现
│   │   ├── gating/               # ★ HITL
│   │   │   ├── service.py        #   审批请求生命周期
│   │   │   └── resume.py         #   挂起/恢复
│   │   ├── memory/               # 分层记忆（克制版，见 §13）
│   │   ├── context/              # 上下文治理 + 压缩审计
│   │   ├── llm/                  # 统一模型层 + 结构化输出
│   │   ├── prompt/               # 模板注册 + 版本 + Jinja2 渲染
│   │   ├── repository/           # 数据访问（唯一 SQL 出口）
│   │   └── db/                   # 连接池 / 会话 / 迁移
│   ├── migrations/               # alembic
│   ├── eval/                     # 评测集、指标计算、消融脚本
│   └── tests/
├── frontend/                     # Next.js 14 + SSE
├── infra/                        # docker-compose / pg init / 种子数据
└── docs/
    ├── adr/                      # 架构决策记录
    └── eval/                     # 评测报告
```

---

## 5. 数据模型

### 5.1 ER 总览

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

### 5.2 数据分层

数据模型按"从原始到结论"分四层，**每层只依赖上一层**：

| 层 | 表 | 职责 | 可变性 |
|---|---|---|---|
| **L1 原始层** | `documents` `pages` `blocks` `tables` `table_cells` | 忠实还原 PDF | 一次写入，不可变 |
| **L2 检索层** | `chunks` `chunk_embeddings` `chunk_fts` | 支持召回 | 随切分策略版本重建 |
| **L3 事实层** | `facts` `metric_dict` `concept_map` `xbrl_facts` | **可信数字** | append-only + 版本化 |
| **L4 推理层** | `runs` `run_steps` `hypotheses` `evidence` `findings` `citations` | 推理与结论 | append-only |
| **治理层** | `tool_calls` `approvals` `audit_logs` `prompt_templates` | 审计与治理 | append-only |

> 另有一张**编排状态表** `ingest_jobs`（摄取进度 / SSE / 中断续跑，
> [ADR-0015](./docs/adr/0015-ingest-job-state-table.md)）：它不承载业务数据、
> 不属于上述分层，与 L1 的关系是"一次重跑产生一条任务记录"。

### 5.3 关键表字段说明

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
| `extractor` | text | `html_table` / `pdf_lines` / `pdf_text`。主路径与回退路径的质量差异显著，需可按来源统计（见 ADR-0014） |
| `extract_quality` | jsonb | `{is_rectangular, numeric_ratio, anchor_hits}`。**`find_tables` 的失败是静默的**，没有质量标志下游会把脏数据当事实 |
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
| `args_redacted` | 参数（脱敏后） |
| `result_digest` | 结果摘要 |
| `status` | `ok` / `error` / `timeout` / `pending` / `denied` |
| `idempotency_key` | **`run_id + state_id + step_id + seq`**，唯一索引 |
| `latency_ms` | 耗时 |

**`audit_logs`**（hash chain 防篡改）
| 字段 | 说明 |
|---|---|
| `seq` | 单调递增 |
| `entry_type` | `tool_call` / `approval` / `state_transition` / `fact_commit` |
| `payload` | 事件载荷 |
| `prev_hash` | 前一条的 `entry_hash` |
| `entry_hash` | `H(prev_hash ‖ payload ‖ seq)` |

> 校验脚本：从 `seq=1` 重算 hash 链，任意一条被改动都会导致后续全部不匹配。

---

## 6. LangGraph 编排内核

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

效果：**每一步执行都是真实的图节点调用 → checkpoint 断点恢复能力是免费获得的**，不需要自己实现整个运行时的序列化。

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

#### Run 级状态

```mermaid
stateDiagram-v2
    [*] --> PENDING: 创建 Run
    PENDING --> RUNNING: worker 领取
    RUNNING --> WAITING_APPROVAL: 命中 L2/L3 工具
    WAITING_APPROVAL --> RUNNING: 审批通过 resume
    WAITING_APPROVAL --> FAILED: 审批被拒
    RUNNING --> PAUSED: 用户暂停 / 进程崩溃
    PAUSED --> RUNNING: resume(checkpoint)
    RUNNING --> REPLANNING: state_evaluate = fail
    REPLANNING --> RUNNING: 修补步骤入队
    RUNNING --> DEGRADED: 预算耗尽
    DEGRADED --> SUCCEEDED: 降级产出报告
    RUNNING --> SUCCEEDED: final_verify + grounding_check 通过
    RUNNING --> FAILED: 不可恢复错误
    SUCCEEDED --> [*]
    FAILED --> [*]
```

**非法迁移（需断言拦截）**：
- `SUCCEEDED` / `FAILED` 是终态，不可再迁移（保证结果不可变）
- `WAITING_APPROVAL` 不允许直接 `SUCCEEDED`（必须经过 RUNNING）
- `PENDING → SUCCEEDED`（跳过执行）

#### 迁移表

| 当前 | 事件 | 下一状态 | 副作用 |
|---|---|---|---|
| PENDING | worker 领取 | RUNNING | 写 `run_steps` |
| RUNNING | 工具风险 ≥ L2 | WAITING_APPROVAL | 写 `approvals(pending)` + checkpoint |
| WAITING_APPROVAL | 批准 | RUNNING | 写 `audit_logs` + resume |
| WAITING_APPROVAL | 拒绝 | FAILED | 写 `audit_logs`；该工具进 run 级拒绝黑名单 |
| RUNNING | state_evaluate=fail | REPLANNING | 调 `plan_replan`（消耗重规划预算） |
| REPLANNING | 生成修补步骤 | RUNNING | plan 中插入步骤，cursor 不后退 |
| RUNNING | 预算耗尽 | DEGRADED | 标记未完成 State，继续到报告 |
| RUNNING | 进程崩溃 | PAUSED | （由重启后检测孤儿 run 触发） |
| PAUSED | resume | RUNNING | 加载 checkpoint，按幂等键跳过已完成步骤 |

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

1. **硬预算**：任一维度耗尽即拒绝新的消耗型操作，走降级而非报错
2. **进展断言**：`plan_replan` 生成的新步骤必须与已有步骤不重复（按 `rule_code + target` 去重）；重复即判定无进展，直接降级
3. **重规划上限**：Plan 级 replan 次数 ≤ 2（超过说明计划本身有问题，应降级产出而非继续烧钱）

### 6.7 Checkpoint 与恢复

```mermaid
sequenceDiagram
    autonumber
    participant W as workflow 节点
    participant LG as LangGraph<br/>AsyncPostgresSaver
    participant R as Redis<br/>步骤级快照
    participant DB as PostgreSQL
    participant API as resume 接口

    W->>DB: 写入 run_steps(started)
    W->>R: save_step_checkpoint(run_id, step_id, output_digest, 24h TTL)
    W->>LG: 节点返回 → 图级 checkpoint 落库
    W->>DB: 写入 run_steps(finished, tokens, cost)

    Note over W,DB: ── 进程崩溃 ──

    API->>DB: 查询 status=RUNNING 且心跳超时的 run
    DB-->>API: 孤儿 run 列表
    API->>DB: 标记为 PAUSED
    API->>LG: 加载最新图级 checkpoint
    API->>R: 加载步骤级快照
    API->>API: 按 idempotency_key 比对已完成步骤
    API->>W: resume，跳过已完成步骤（幂等）
    W->>DB: 写 audit_logs(resume)
```

**双层 checkpoint 的分工**：

| 层 | 存储 | 粒度 | 作用 |
|---|---|---|---|
| 图级 | LangGraph `AsyncPostgresSaver` | 节点边界 | 恢复图的执行位置与 state |
| 步骤级 | Redis（TTL 24h） | Step 边界 | 并行步骤场景下避免重复执行；比图级更细 |

> **为什么需要步骤级**：LangGraph 的 checkpoint 在节点边界，若一个 State 内部有并行 Step 且部分已完成，图级 checkpoint 无法区分。步骤级快照 + 幂等键补上这一层。借鉴自 Luna `dag/checkpoint_manager.py` 的 `checkpoint:parallel:{task_id}` 设计。

**幂等键构成**：

```
idempotency_key = f"{run_id}:{state_id}:{step_id}:{tool_call_seq}"
```

唯一索引保证同一 key 只执行一次。**恢复重放时，网关先查 `tool_calls` 表**：若该 key 已存在且 `status=ok`，直接返回缓存结果，不重新执行。这是 R6（重复执行副作用）的唯一防线。

---

## 7. 检索子系统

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
        text_r["text_retrieve<br/>BM25 + pgvector → RRF"]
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

**④ `EvidenceBundle` 结构**

```python
class EvidenceItem(BaseModel):
    source_type: Literal["chunk", "fact", "peer_stat", "rule", "calc"]
    source_ref: str                  # chunk_id / fact_id
    quote_text: str                  # 引文原文
    doc_id: UUID
    page_no: int
    bbox: list[float]                # 原文坐标
    table_id: UUID | None
    cell_ref: tuple[int, int] | None # (row, col)
    score: float
    rrf_score: float | None
    rerank_score: float | None

class EvidenceBundle(BaseModel):
    query: str
    constraints: QueryConstraints    # metric / period / scope（口径约束）
    items: list[EvidenceItem]
    sufficiency: Literal["sufficient", "insufficient", "conflicting"]
    coverage: float                  # 覆盖度
    hops: int                        # 实际跳数
    budget_left: int
```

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
    """口径三元组 + 期间，任一缺失则该 fact 不可用。"""
    scope: Literal["consolidated", "parent"]           # 合并 / 母公司
    period_type: Literal["point_in_time", "duration", "average"]
    unit: Literal["CNY", "USD", "HKD"]
    scale: Literal[1, 1000, 10000, 100000000]          # 元/千元/万元/亿元
    period_end: date
    period_start: date | None                          # duration 类必填

    def is_complete(self) -> bool:
        """不变量 I5 的判定入口。"""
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

### 10.1 网关作为副作用唯一入口

```mermaid
flowchart TD
    A["workflow 节点<br/>（模型输出的工具意图）"] --> B["MCP Gateway"]

    B --> C["① 注册表校验<br/>工具是否已注册"]
    C --> D["② Schema 校验<br/>参数是否符合 Pydantic 模型"]
    D --> E["③ 风险分级<br/>读取 ToolRiskLevel"]
    E --> F{"④ 幂等检查<br/>idempotency_key 是否已执行"}
    F -- "已执行" --> G["返回缓存结果<br/>不重复执行"]
    F -- "未执行" --> H{"⑤ 授权判定"}

    H -- "L0 / L1" --> I["直接执行"]
    H -- "L2 / L3" --> J["抛 ApprovalRequired<br/>→ HITL 流程"]
    H -- "在拒绝黑名单中" --> K["🚫 直接拒绝<br/>不进入审批"]

    I --> L["⑥ 执行 + 超时控制"]
    J --> M["挂起 → 等审批 → resume"]
    M --> L
    L --> N["⑦ 结果序列化 + 脱敏"]
    N --> O["⑧ 写 tool_calls 审计"]
    O --> P["⑨ 写 audit_logs（hash chain）"]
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
    participant WF as LangGraph 引擎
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
3. **无绕过路径**：单测断言 —— 任何领域服务都不允许直接引用工具实现模块，只能引用 `mcp.gateway`。可用静态检查（import-linter）强制。

---

## 11. 可观测性与审计

### 11.1 TraceID 贯穿

```
HTTP 请求 → 生成 trace_id（或透传）
   → 日志（结构化 JSON，每条带 trace_id）
   → LangGraph state（trace_id 存入 state）
   → run_steps（每个节点/步骤一行，带 trace_id）
   → tool_calls（每次工具调用带 trace_id）
   → LLM 调用（记录 prompt hash、tokens、latency、ttft）
   → SSE 事件（每个事件带 trace_id）
   → 前端回放页（按 trace_id 聚合全部记录）
```

### 11.2 审计日志的 hash chain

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

**校验接口**：`POST /audit/verify` 重算全链，返回首个不一致的 `seq`。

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

```sql
CREATE TABLE prompt_templates (
    template_id   text NOT NULL,     -- 如 'dag/state_evaluation'
    version       int  NOT NULL,
    content       text NOT NULL,
    content_hash  text NOT NULL,     -- 内容 hash，用于评测归因
    variables     jsonb NOT NULL,    -- 声明的变量清单
    created_at    timestamptz DEFAULT now(),
    is_active     bool DEFAULT false,
    PRIMARY KEY (template_id, version)
);
```

- 渲染时使用 `template_id + is_active`
- **每次 LLM 调用记录 `content_hash`** → 可以回答"这个指标下降是不是因为改了 prompt"
- 启动时校验模板声明的变量与实际传入是否一致（fail-fast）

---

## 13. 记忆系统（克制版）

Luna-AI 有完整的三层记忆（短期/情节/长期）。**财务尽调场景对记忆需求很弱**——每次尽调是一个独立任务，跨任务的知识沉淀价值有限（口径映射表已由 `metric_dict` / `concept_map` 承担）。

所以本项目**大幅降级**记忆模块，只保留：

| 层 | 保留 | 用途 | 存储 |
|---|---|---|---|
| run 工作记忆 | ✅ | 当前任务的 Plan / cursor / 证据池 | state + Redis |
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
| 动态 DAG（固定图 + Plan + Cursor） | `workflow/dag/engine.py` | 编排内核（§6） | **把可变部分放进 state，把固定部分放进图，从而每步都是真实节点 → 免费获得 checkpoint** |
| 路由函数纯函数化 | `workflow/dag/nodes/cursor_router.py` | `dd/cursor_router.py` | 决策逻辑无 IO → 可独立单测 → 状态机 bug 大幅减少 |
| 三维预算控制 | `workflow/dag/budget.py` | `dd/budget.py` | 自愈能力必须有成本上限，否则变成烧钱循环 |
| 并行步骤 checkpoint | `workflow/dag/checkpoint_manager.py` | `dd/checkpoint_manager.py` | 图级 checkpoint 粒度不够时，用步骤级快照补 |
| 图工厂与节点注册表分离 | `workflow/graph_factory.py`、`registry.py` | `workflow/graph_factory.py`、`registry.py` | 图拓扑与节点实现解耦 → 框架升级影响面可控 |
| 结构化输出强校验 | `agent/schemas/` | 全项目 | 模型输出必须过 Pydantic，不合格即重试/拒绝 |
| Prompt 目录化组织 | `prompt/simple/*` | `prompt/` | 模板按用途分目录，便于版本化与检索 |
| 副作用唯一入口 | `mcp/gateway.py` | `mcp/gateway.py` | 模型不能直连副作用，网关是唯一权威 |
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
| 审计日志 | 增加 **hash chain** 防篡改 | 尽调报告的审计要求高于陪伴型助理 |
| Prompt 版本化 | 增加 `content_hash` 写入 LLM 调用记录 | 支持"指标变化是否由 prompt 变更引起"的归因 |
| 状态机 | 增加"终态不可迁移"断言 | 尽调结果的不可变性是合规要求 |

### 14.3 明确不借鉴（含理由）

| Luna-AI 机制 | 不借鉴的理由 |
|---|---|
| **情绪状态机（ESM）** | 双轨状态机（WSM/ESM）是为"陪伴体验"服务。尽调场景引入情绪状态是纯粹复杂度，且在面试中会被质疑"为什么要做这个" |
| **Live2D / TTS / 多模态表现** | 产品体验层，与"高可靠尽调"主线无关。投入产出比极低 |
| **Electron 桌面端** | Next.js + SSE 能用 1/3 的时间达到同等演示效果。桌面端唯一优势（本地文件访问）在 Web 端用上传即可解决 |
| **多 Agent 协作（Phase 15）** | Luna 自己也未完成。单人项目做多 Agent 容易沦为一堆互相调用的玩具，不如把单条链路做深。**替代方案**：用 LangGraph 并行分支实现"多 hypothesis 并行归因"，既有并行度又不引入多 Agent 的上下文治理复杂度 |
| **自研 Worker Pool 调度器** | `worker_pool.py` + `ready_queue.py` 是自研调度。MVP 直接用 LangGraph 原生并行分支 + `state_join`。自研调度留作可选增强（只在前面都做完时才考虑） |
| **Qdrant 独立向量库** | pgvector 够用，且"一个 PostgreSQL 同时承载关系/向量/全文/审计"在简历上是**更强的加分点**（体现技术选型的克制） |
| **OS Keychain 密钥管理** | 桌面端特有能力。服务端用环境变量 + 启动 fail-fast 即可 |
| **主动感知与后台任务（Phase 16）** | 与本项目场景不符（尽调是用户主动发起的一次性任务） |

### 14.4 一句话总结借鉴策略

> **借"控制面设计"的内核，不借"陪伴产品"的外壳。**
>
> Luna 的可迁移资产是：控制面 SSOT、动态 DAG 的 Plan/Cursor 拆分、预算约束、副作用唯一入口、风险分级、可观测前置。这些是**架构模式**，与业务领域无关。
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
| ADR-02 | **动态 DAG = 固定图 + Plan + Cursor** | 单节点内 while 循环 / 每个任务动态建图 | 每步是真实节点 → 免费获得 checkpoint、可实时展示进度、可对单步做重试与审批；动态建图会失去图的可测试性 | state 结构更复杂；需要 cursor 路由的纯函数纪律 |
| ADR-03 | **确定性内核 + LLM 外壳** | 全 LLM 端到端 / 全规则 | 数字与规则由确定性代码负责 → 可靠性从概率域挪到确定域；消融实验可量化 LLM 的贡献与不足 | 需要维护规则库与指标字典（脏活）；规则覆盖不全时会漏检 |
| ADR-04 | 口径作为 **NOT NULL 一等公民** | 作为可选元数据注释 | 口径错用是财务分析最致命的错误；NOT NULL + 硬过滤让"防错"变成数据库层保障而非人的自觉 | 抽取阶段会有大量 fact 因口径不全被拒（这是**特性不是 bug**，同时产出 `fact_gaps` 诊断） |
| ADR-05 | 数字锚定层作为**后处理校验** | prompt 约束 / 让 LLM 直接读结构化表 | prompt 是概率约束，达不到 100%；后处理校验可被单元测试与属性测试守护 → 变成**可验证的不变量** | 多一轮校验开销；部分数字因无法锚定而降级，损失少量信息 |
| ADR-06 | 保留 **PG 全文索引 + jieba 应用层分词** | Elasticsearch / PG 的 zhparser 扩展 | 不引入 ES（运维成本）也不依赖 PG 扩展（可移植性）；中文分词在应用层可控可测 | 写入时多一步分词；无法利用 PG 内置中文分词优化 |
| ADR-07 | **PDF 解析选 PyMuPDF (fitz)** | pypdfium2 + pdfplumber（两者 MIT/BSD） | 本项目为**个人非商业项目，AGPL 可接受**；PyMuPDF 覆盖文本层抽取、版面 block、页面渲染，能力与性能均优于组合方案；**表格结构改由结构化申报源提供**（见 ADR-13 行） | **AGPL 是传染性许可**：若未来需闭源分发或商用，必须替换。因此 `ingest/parser.py` 必须保持为可替换的接口层（返回统一的 `PageData`/`TableData` 结构），回退方案已记录在案 → 详见 [ADR-0008](./docs/adr/0008-pdf-parsing-pymupdf.md) |
| ADR-13 | **表格抽取以结构化数据源为主路径** | ①PDF-only；②PDF + `pymupdf-layout` 布局模型；③TATR 结构识别；④视觉模型直读 | 5 份真实年报实测：三大表**没有线框**，`find_tables(strategy="lines")` 把行背景斑马纹当分隔线（三大表命中 0/5，JPMorgan 误报 5275 张表）；结构化表格解析命中 **14~15/15** | 需维护锚点词表与两类输入路径；PDF/扫描件只能 best-effort → 详见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md) |
| ADR-08 | **图表由代码生成配置，数字由 facts 提供** | 让 LLM 生成图表代码/图片 | LLM 只产出"画什么"的配置，数字仍走锚定层 → 图表不会成为数字泄漏的后门 | 图表类型受限（需预置模板） |
| ADR-09 | **不做多 Agent 协作** | Planner/Executor/Critic 多 Agent 架构 | 单人项目下多 Agent 的上下文治理成本会吞掉全部工期，且容易变成"互相调用的玩具"；用 LangGraph 并行分支可获得并行度而不引入该复杂度 | 失去"多 Agent"这个简历关键词（但可用"并行证据收集 + 计划-执行-评估循环"替代表述，反而更实在） |
| ADR-10 | **审批拒绝后进入 run 级黑名单** | 允许重规划再次提议 | 防止"换个说法再试一次"绕过人工否决；这是安全语义而非实现细节 | 某些合法场景下用户改主意后需新建 run |
| ADR-11 | **审计日志用 hash chain** | 普通 append-only 表 | append-only 只防误删，不防篡改；hash chain 使篡改可被检测 | 写入需串行（`FOR UPDATE`）→ 吞吐下降（本项目规模可接受） |
| ADR-12 | **数字与事实不参与上下文压缩** | 统一压缩全部上下文 | 压缩会破坏数值精确性；叙述可压缩，数字不可 | 上下文体积下降幅度受限 |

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

如果时间紧张，**MVP 必须包含**（这些是项目成立的最小集合）：

- ✅ P0 全部
- ✅ P1 的**结构化申报源表格路线**（放弃原生 PDF 与扫描件的高质量还原，
  它们降为 best-effort；见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）
- ✅ **P2 完整**（口径模型 + Grounding 雏形）— **不可裁**
- ✅ P3 的 BM25 + 向量 + RRF（放弃多跳与 rerank 调优）
- ✅ **P4 的 Plan/Cursor + checkpoint**（放弃并行步骤）
- ✅ P5 的 3 个 State（S1 定位 / S2 抽数 / S8 报告）+ 5 条规则
- ✅ P6 的 L0/L1 + 一个 L2 审批流
- ✅ P8 的数值锚定率 + 事实准确率两个指标

**MVP 可以砍掉**：多跳检索、并行证据收集、图表、回放 UI、上下文压缩、hash chain（用普通 append-only 替代）。

> **裁剪原则**：S 档能力（P2 事实层 + 口径 + Grounding）**永远不裁**，因为它们是这个项目存在的理由。裁掉的应该是 C 档（RAG 调优）和 D 档（前端美化）。

---

## 附：架构自检清单

实现过程中用这份清单定期自检——**每一项都应该能用一条测试或一个数据库约束证明**。

| # | 不变量 | 证明方式 | 状态 |
|:---:|---|---|:---:|
| I1 | 数字不可由 LLM 产生 | `validate_report` 单测 + 属性测试 + 端到端守恒断言 | ☐ |
| I2 | 副作用必须经过网关 | import-linter 静态检查 + 网关单元测试（无绕过路径） | ☐ |
| I3 | 目标不可变 | `goal_lock` 后写入 goal 抛异常的单测 | ☐ |
| I4 | 任何一步可断点恢复 | `kill -9` 集成测试（含并行步骤场景） | ☐ |
| I5 | 口径缺失不入推理 | DB NOT NULL 约束 + 检索层过滤单测 | ☐ |
| — | 幂等不重复执行 | `idempotency_key` 唯一索引 + 重放集成测试 | ☐ |
| — | 审计不可篡改 | hash chain 校验脚本 + 篡改注入测试 | ☐ |
| — | 拒绝不被绕过 | 拒绝黑名单 + 重规划不得重提的单测 | ☐ |
| — | 预算不超支 | BudgetTracker 单测（三个维度各一条） | ☐ |
