# FinTrace 路线图

> **一句话定义**：FinTrace 是一个面向财报尽调场景的**高可靠 Agent 系统**——输入一份年报 / 招股书 / 监管问询函，输出**每个数字都可锚定、每条结论都可回溯到原文坐标**的风险清单与财务异常报告。

**不要把它定位成"RAG 项目"。** 它真正的差异化在于"高可靠"三个字：确定性内核负责数字与规则，LLM 负责解释与归因，状态机负责可恢复的长程执行。RAG 只是其中一块拼图（见 §1 能力价值矩阵）。

---

## 目录

- [1. 能力价值矩阵（先看这个）](#1-能力价值矩阵先看这个)
- [2. 核心不变量](#2-核心不变量)
- [3. 技术选型](#3-技术选型)
- [4. 里程碑总览](#4-里程碑总览)
- [5. 分阶段路线图](#5-分阶段路线图)
- [6. 评测体系](#6-评测体系)
- [7. 风险登记册](#7-风险登记册)
- [8. 简历包装模板](#8-简历包装模板)
- [9. 实测记录（环境验证）](#9-实测记录环境验证)

---

## 1. 能力价值矩阵（先看这个）

分档标准：**面试官愿意聊多久** × **别人能不能轻易抄**。

| 档位 | 能力模块 | 解决什么问题 | 同质化 | 落在哪个 Phase |
|:---:|---|---|:---:|:---:|
| **S** | 数字锚定层 Numeric Grounding | LLM 输出的每个数字必须绑定到 `facts` 或 `table_cells`；绑不上则标 `[UNVERIFIED]` 或拒绝输出 | 极低 | P2 + P5 |
| **S** | 口径三元组建模 `scope × period × unit` | 合并/母公司、期末/期间、千元/万元——口径错一位结论全反 | 极低 | P2 |
| **S** | 确定性内核 + LLM 外壳的架构分离 | 数字与规则由确定性代码负责，LLM 只解释与归因 | 低 | P2 + P5 |
| **A** | 双层动态 DAG（固定图 + Plan + Cursor） | 每步都是真实 LangGraph 节点 → 断点恢复能力白拿 | 低 | P4 |
| **A** | Goal-Stable / Plan-Mutable + 三维预算 | 能自愈，但不会陷入重规划死循环 | 中 | P4 |
| **A** | Checkpoint 恢复 + 幂等键 | `kill -9` 后续跑；重放时危险动作不重复执行 | 中 | P4 + P6 |
| **A** | MCP 网关 + L0~L3 风险分级 + HITL | 副作用唯一入口；高风险挂起等人批准再恢复 | 中 | P6 |
| **A** | 证据链数据模型 + hash-chain 审计 | 每条结论挂证据；审计记录防篡改 | 低 | P5 + P6 |
| **B** | 表格感知解析 + 跨页表格还原 | 财报 70% 信息在表格里，普通切分直接废掉 | 中 | P1 |
| **B** | 财务规则库（勾稽 + 异动） | 资产=负债+权益、收入与现金流背离、毛利率偏离同业 | 中 | P5 |
| **B** | XBRL 交叉校验 | 用 SEC 官方数据当 ground truth 校验 PDF 抽取结果 | 低 | P2 |
| **B** | 假设生命周期 open→confirmed/rejected | 异常不是"发现"就完了，必须被证据验证或证伪 | 低 | P5 |
| **C** | 混合检索 BM25 + 向量 + RRF + 重排 | 召回质量 | 高 | P3 |
| **C** | 多跳 agentic 检索 | 复杂 query 的证据补全 | 高 | P3 |
| **C** | 上下文压缩治理 / Prompt 版本化 | 长上下文与提示词管理 | 高 | P7 |
| **D** | FastAPI / SSE / Docker / 日志 / 前端 | 能不能跑起来 | 极高 | P0 + P7 |

**读法**：S 档决定这个项目值不值得写进简历，A 档决定面试能不能聊满 30 分钟，B 档决定你是不是真懂财务，C 档只是"我用了主流技术栈"的证据，D 档是门槛不是加分项。

> ⚠️ **一个诚实的提醒**：A 档里相当多机制借鉴自 Luna-AI（如 `workflow/dag/engine.py` 的动态 DAG、`workflow/dag/budget.py`、`mcp/types.py` 的风险分级）。这些机制在面试中的价值**不取决于代码量，而取决于你能否讲清"为什么这样设计、备选方案是什么、代价是什么"**。所以下文每个 Phase 都要求你写一段决策记录（ADR），而不是照抄。

---

## 2. 核心不变量

这四条是整个系统的"宪法"。任何设计冲突时，优先级从高到低。

1. **数字不可由 LLM 产生。** 报告中出现的每一个数值，必须能追溯到 `facts` 表的一行或 `table_cells` 的一个单元格。违反此条的功能一律不做。
2. **副作用必须经过网关。** 模型不能直连数据库写入、文件系统、外部 API。所有写操作走 MCP 网关 + 风险分级 + 审计。
3. **全局目标不可变，局部步骤可重规划。** 目标一旦锁定（`goal_lock` 之后），重规划只能修改步骤，不能修改目标。
4. **任何一步执行都必须可从断点恢复。** 不为任何"跑得快所以不用存"的路径开后门。

---

## 3. 技术选型

| 层 | 选型 | 版本 | 备选 / 说明 |
|---|---|---|---|
| 语言 | Python | 3.11+ | 强类型 + asyncio |
| API | FastAPI | 0.110+ | HTTP + SSE |
| 编排 | LangGraph | 锁定版本 | 图构建集中在 `graph_factory.py`，节点与图解耦 |
| 主库 | PostgreSQL | 16 | 关系 + 向量 + 全文，一库多能 |
| 向量 | pgvector | 0.7+ | HNSW 索引；**不引入 Qdrant**——少一个组件是加分项 |
| 缓存 | Redis | 7 | 短期记忆 / 事件总线 / 并行 checkpoint（TTL 24h） |
| 对象存储 | MinIO（可选） | — | 存原始 PDF 与页面图；MVP 可先用本地磁盘 |
| PDF 解析 | PyMuPDF (fitz) | 1.24+ | 个人项目，**AGPL 许可可接受**；覆盖文本层/版面/渲染与**表格定位**。回退方案见 ADR-0008 |
| 表格结构 | **结构化申报源优先**（HTML 表格解析），PDF `find_tables` 回退 | — | 实测：年报三大表**没有线框**，`find_tables(strategy="lines")` 把行背景斑马纹当分隔线，三大表命中 0/5；结构化源 14~15/15。见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md) |
| OCR | RapidOCR / PaddleOCR | — | 仅扫描件走此路（PyMuPDF 可渲染页面图供 OCR） |
| Embedding | BGE-M3 | 1024 维 | 中文强、多粒度；备选 bge-large-zh-v1.5 |
| Rerank | **Qwen/Qwen3-Reranker-8B**（备选 4B） | — | 候选 ≤100 → top-8 |
| 中文分词 | `pg_jieba`（PG 扩展） | 1.1.1 | **已在目标服务器验证可用**（见下方实测记录），优先使用；应用层 jieba 作为回退方案 |
| LLM | OpenAI Compatible | — | 统一调用层 + Pydantic 强校验结构化输出 |
| 迁移 | Alembic | — | 所有 schema 变更走迁移 |
| 测试 | pytest + pytest-asyncio | — | 假 LLM（FakeLLM）跑图，保证测试快且可重复 |
| 前端 | Next.js 14 + SSE | — | 替代 Luna 的 Electron；省一半时间 |
| 可观测 | 自建 TraceID + OpenTelemetry（可选） | — | 见 §5 P0/P7 |
| 容器 | Docker Compose | — | postgres + redis（+ minio） |

**依赖管理**：`uv`（快）或 Poetry，二选一，锁死 lockfile。

---

## 4. 里程碑总览

假设投入 12~15 h/周。

| 阶段 | 名称 | 预估 | 档位 | 关键产出 |
|:---:|---|:---:|:---:|---|
| P0 | 工程基线与运行底座 | 0.5 周 | D | 可追踪、可配置、可复现的最小环境 |
| P1 | 文档摄取流水线 | 1.5 周 | B | 表格可还原、切片可回溯到单元格坐标 |
| **P2** | **结构化事实层与口径模型** | **2 周** | **S** | **可信数字的单一事实来源** |
| P3 | 混合检索子系统 | 1.5 周 | C | 带坐标的证据包 |
| **P4** | **LangGraph 编排内核** | **2 周** | **A** | **可断点恢复的双层动态 DAG** |
| P5 | 尽调业务节点与规则引擎 | 1.5 周 | S+B | 端到端尽调报告 |
| P6 | MCP 网关 / 风险分级 / HITL | 1 周 | A | 副作用治理与审计闭环 |
| P7 | 可观测 / 上下文治理 / 前端 | 1 周 | C+D | SSE 流式 + 引用高亮 + 回放 |
| P8 | 评测体系与收尾 | 0.5 周 | 方法论 | 消融实验 + 简历落地 |
| | **合计** | **≈11.5 周** | | |

**关键路径**：P1 → P2 → P5。P3/P4 可以并行推进，但**不能跳过 P2 直接做 P3**——理由见 §1 与 §5 P2。

---

## 5. 分阶段路线图

每个阶段的固定结构：**目标 → 任务清单 → 交付物 → 退出标准 → 简历可写点 → 风险与对策 → 借鉴来源**。

---

### Phase 0 — 工程基线与运行底座

**档位**：D（必备，无差异化）
**预估**：0.5 周
**目标**：在任何业务代码之前，先让系统"能被追踪、能被配置、能被复现"。

#### 任务清单

- [ ] 初始化仓库结构：`backend/` `frontend/` `infra/` `docs/`
- [ ] 工具链：`ruff`（lint + format）、`mypy`（strict 可选）、`pytest`、`pre-commit`
- [ ] `infra/docker-compose.yml`：`postgres:16`、`redis:7`（MinIO 可选）
- [ ] PostgreSQL 初始化脚本：启用 `pgvector`、`pg_trgm` 扩展
- [ ] Alembic 迁移骨架（第一个空迁移跑通）
- [ ] 配置分层：`.env`（密钥，不入库）+ `config.yaml`（静态）+ 数据库表（动态，可热重载）
- [ ] Pydantic Settings 统一校验，启动即 fail-fast
- [ ] 统一错误码枚举 + 结构化响应 `{code, message, data, trace_id}`
- [ ] 结构化日志：JSON 输出、`trace_id` 贯穿、敏感信息正则脱敏为 `[REDACTED]`
- [ ] TraceID 中间件：HTTP 入站生成或透传，SSE 事件携带同一 `trace_id`
- [ ] 健康检查：`/healthz`（进程）、`/readyz`（DB / Redis / 模型 / 磁盘）
- [ ] `Makefile`：`make up / migrate / dev / test / lint / eval`
- [ ] `docs/` 建 ADR 目录，写第一批决策记录

#### 交付物

`make up && make dev` 一键起服务；`curl /readyz` 全绿；任意请求可按 `trace_id` 查全链路日志。

#### 退出标准

新增一个 API 路由时，"打日志 / 带 trace / 抛错误码"三件事不需要额外做决策——都是默认行为。

#### 简历可写点

弱。它支撑后面所有"可观测 / 可治理"的话术，但不单独写。

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 中文分词 PG 扩展安装麻烦 | **原计划**：应用层 jieba 分词后写入 `tsvector`，不依赖 PG 扩展。**2026-09-17 实测后变更**：目标服务器已装 `pg_jieba 1.1.1`，直接用它（见下方实测记录）。应用层 jieba 保留为回退方案 |
| 一上来就想把配置中心做全 | 只做"静态 + 动态"两层的 MVP，热重载推到 P7 |

#### 借鉴来源

Luna-AI 把可观测性放在 Phase 4 而非最后（`backend/docs` 的日志与审计方案），以及"配置动静分离"。**借鉴点在于顺序：可观测性前置。**

---

### Phase 1 — 文档摄取流水线（Ingest）

**档位**：B（领域深度，无表格处理则整个项目失真）
**预估**：1.5 周
**前置**：P0

#### 目标

把一份 200~500 页 PDF 变成**结构化、可定位、可检索**的数据。

#### 任务清单

- [ ] 解析器封装：`PyMuPDF`（fitz）统一封装——文本层抽取、版面 block 切分、页面渲染图；
  表格结构由**独立的表格 provider** 提供（见下条），`PageData` / `TableData` 接口不变
- [ ] 版面分析：页级 block 切分，类型含 `title / para / table / figure / footnote / header / footer`，保留 `bbox` 与阅读顺序
- [ ] **表格抽取两条路径**（判据是"有没有可解析的表格结构"，不是"文件类型"）：
  1. **主路径**：结构化申报源（SEC 10-K/20-F 等 HTML 申报）→ 解析 `<table>/<tr>/<td>`，
     `colspan` 展开补 `NULL`、`rowspan` 向下继承 → 矩形矩阵。
     实测三大表命中 **14~15/15**，全 5 份样本 4.9s
  2. **回退**：原生 PDF（A 股/港股年报）→ `find_tables` 按 `lines` → `text` 探测；
     扫描件 → 渲染页面图 → OCR。**回退路径标注为 best-effort，不与主路径共用 TEDS 目标**
  - ⚠️ 为什么不是"线框表优先"：实测现代年报三大表**没有线框**，PDF 里的矢量线是
    行背景色斑马纹（`#efefef`），`strategy="lines"` 会把它当列分隔线 ——
    Apple 资产负债表被切成 34 列、文字撕裂，JPMorgan 单份误报 5275 张表。
    详见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)
- [ ] **抽取质量闸门**（**不可省**，因为 `find_tables` 的失败是静默的）：
  每次抽取输出 `is_rectangular` / `numeric_ratio` / `data_col_start` / `data_col_end` /
  `anchor_hits`；`numeric_ratio < 0.15` 或非矩形 → 照常入库但标记低质量、不参与指标抽取
- [ ] **跨页表格合并**：表头指纹 + 列数一致 + 页码连续 → 合并为一张逻辑表
- [ ] **多级表头还原**：先按语义锚点定 `statement_kind`（表头深度无法纯结构推断，
  实测封面页/目录页会被误判成 4~6 级表头），再在表内定 `header_rows` 并生成
  `header_path`（如 `["流动资产", "应收账款"]`）；**未识别出表头时 `header_path` 为 `NULL`**
- [ ] 文本归一化：弯引号 → 直引号（`’` U+2019 → `'`）、`\u00a0` → 空格。
  实测不归一化则 `stockholders' equity` 这类锚点直接匹配不上
- [ ] 锚点词表：从真实样本生长（**先 grep 再定**），持续维护；覆盖中英文与同义表述
  （`total revenue` / `net sales` / `营业收入`）
- [ ] 单位与期间归一：
  - 识别 `单位：人民币千元` / `单位：万元` → `unit` + `scale`
  - 识别 `本报告期 / 上年同期 / 期末 / 期初` → `period_type`
  - 数值字符串 → `value_num` + 处理负号、括号负数、`—` 空值
- [ ] 单元格级定位：`table_id + (row_idx, col_idx) + bbox`，供后续引用高亮
- [ ] 多策略 chunker：
  - `text_chunk`：按标题树 + 语义边界切
  - `table_row_chunk`：一行 + 其 `header_path` 拼成自然语言（如"合并资产负债表中，流动资产-应收账款，2023年末为 1,234 千元"）
  - `table_summary_chunk`：LLM 生成的表级摘要（**仅作补充通道**）
- [ ] 向量化：BGE-M3 批量 embedding → `chunk_embeddings` + HNSW 索引
- [ ] 全文索引：**优先 `pg_jieba`**（目标服务器已装 1.1.1）→ `tsvector` 列 + GIN 索引；若换到未装该扩展的环境，回退为应用层 jieba 分词后写入 `tsvector`
- [ ] 幂等与版本：`file_hash` 去重；更正公告等保留 `version` + `supersedes_id`
- [ ] 摄取进度事件：SSE 推送（页 / 表 / 切片 / embedding 四段进度），支持中断续跑

> **实现进度（2026-09-19，实测数据见[实现验证报告](./docs/reviews/2026-09-19-p1-ingest-implementation-validation.md)）**
>
> | 状态 | 任务 |
> |---|---|
> | ✅ 已实现并实测 | 解析器封装（`pdf_tables.py` = `PageData`/`TableData` 可替换层）、两条抽取路径（主路径 15/15、回退路径 93% 被闸门拦下）、抽取质量闸门、多级表头还原（56 张已分类报表中 51 张有 `header_path`）、文本与数值归一化、锚点词表与报表分类、单位/期间识别 |
> | ✅ 已落库并实测 | **摄取落库**（`app/ingest/store.py`：`file_hash` 幂等、单事务写五张表、单元格批量插入）+ **任务状态表** `ingest_jobs`（[ADR-0015](./docs/adr/0015-ingest-job-state-table.md)，含"同一文件只允许一个未结束任务"的部分唯一索引）。两者都在目标实例上验证：真实年报 13k 格往返、幂等重放不重复写、版本链 `version+1`、11 条集成测试（`-m integration`） |
> | ✅ 已实现（2026-09-19） | **表格切片 + 落库**（`app/chunking/tables.py`：ADR-0017 row_qi 配方——行片+问法后缀+intro 片，golden 测试钉死模板；`app/ingest/store.py` 同事务写入 `chunks` 表，L2 迁移 `20260919_2230_p1_l2_chunks` 已应用；选型实测见 [chunk 策略实测记录](./docs/reviews/2026-09-19-p1-chunk-strategy-eval.md)） |
> | ✅ 已实现（2026-09-19） | **版面块切分**（`app/ingest/layout.py`：HTML 标签语义 / PDF 区域几何双路径，[ADR-0018](./docs/adr/0018-layout-blocks.md)；blocks 随文档同事务落库，AAPL 实测 710 块） |
> | ✅ 已实现（2026-09-20） | **text_chunk**（`app/chunking/text.py`：标题链上下文 + 字数边界 800，golden 钉死；`chunks.chunk_type` 扩 text，迁移 `20260920_1000`） |
> | ⬜ 未开工 | 跨页表格合并（实测 `multi_page_tables = 0`）、BGE-M3 向量化、全文索引（`pg_jieba` 本地不可用）、SSE 进度事件（表已就绪）、`POST /documents` 与 `GET /documents/{id}/tables` |
>
> 仍未覆盖的缺口（A 股样本、跨页合并、`data_col_range` 语义、任务状态表、`other` 表表头）
> 逐条记在 [TODO.md](./TODO.md) 的"P1 期间"一节。

#### 交付物

> **2026-09-22 对账**：下一行的 `POST /documents` 上传 + SSE 进度**尚未实现**
> （当前 P1 的入口是 `scripts/run_ingest.py`，HTTP 侧只有 `/api/v1` 的健康与配置路由）。
> 它挂在 P4 的 `ingest_jobs` 编排上（[ADR-0015](./docs/adr/0015-ingest-job-state-table.md)），
> 已明确推迟到 P4 开工，不要在 P1 验收里当作已交付件 —— 见下方退出标准的同名处理。

`POST /documents` 上传 → 可查 `table_cells` / `chunks`；`GET /documents/{id}/tables` 返回还原后的表格（含 HTML 预览）。

#### 退出标准

> **2026-09-22 拍板：口径重定义。** 原口径写在 P1 开工之前，四条里有两条**从来没被测过**
> （TEDS、主要科目准确率）、一条**只在 PDF 路径成立**（坐标级高亮）。重定义的原则：
> 退出标准必须能用**本轮已有的实测数字**回答；答不了的两条 —— DOM 里根本不存在的（TEDS）
> 和事实层才存在的（科目准确率）—— **移到能测的阶段**，不删、也不假装已通过。
> 原文完整保留在下方，供追溯，不再作为验收依据。

**新口径（2026-09-22 起），四条全部有实测出处：**

**1. 结构化主路径：三大表定位 + 表头路径覆盖**

- 三大表（资产负债表 / 利润表 / 现金流量表）**定位**（锚点命中）：**15/15**，
  5 份 SEC 样本 × 994 张表 / 4.0 s（[实现验证 §3](./docs/reviews/2026-09-19-p1-ingest-implementation-validation.md)；
  修复前实测 14/15）；扩大到 10 份样本复测 **100/102（98%）**（[ADR-0016](./docs/adr/0016-other-table-header-path.md)）。
- 表头路径 `header_path`：已分类报表 **51/56（91%）**；`other` 表 **928 张**拿得到
  （C 类多数值列 **879/907 = 97%**；覆盖只按 C 类报，总数口径会误导）。
- 表格规模抽查 + 会计等式：Apple 资产负债表 **42×12**（与手工口径一致），
  `Total assets 364,980 = 负债 + 权益 364,980` 成立 —— 这是**列对齐 / rowspan 的先决判据**。

**2. 抽取质量闸门生效（语义是下限过滤，不是正确性证书）**

- 回退路径（原生 PDF）**8,338 / 8,953 = 93.1%** 判为低质量；锚点命中的三大表里
  通过闸门的是 aapl **0/4**、jpm **0/26**、tsla **0/8**、msft **3/4**、baba **4/18**。
- 验收演示改为"**故意喂一份切碎的表 → 标志位（`extract_quality` / `is_low_quality`）正确**"；
  原口径"不进入指标抽取"的**执行点在 P2 的事实层**（ADR-0014 已注明，`facts` 表尚不存在），
  已移到 P2 的进入条件。
- 已知盲区（不装作没有）：闸门量不出"固定宽度切字 / 表边界抓错"—— MSFT 那种 79% 长科目名
  只剩残片的表**照样通过闸门**（[TODO 5.7](./TODO.md)）。

**3. 可定位性：两种源的寻址键不同，都已定义并落库**

- **PDF 源**（有真坐标）：`chunks.table_id + row_idx → table_cells.(row_idx, col_idx).bbox/page_no`；
  `chunks.block_id → blocks.bbox/page_no`。
- **HTML 源**（DOM 没有页与坐标，`bbox=None`、`page_no` 是 0 占位不落库）：寻址键是
  **`tables.ordinal + (row_idx, col_idx) + 原始 HTML`**（ADR-0012 / ADR-0014 已定名的替代方案）。
  含义是"HTML 的高亮靠渲染原文件 + DOM 定位，不是页面图圈框"。
- 2026-09-22 定：P1 退出只要求"**寻址键已定义、落库字段齐备**"；前端高亮的渲染演示
  推迟到 P7（前端尚不存在），不构成 P1 未完成的理由。

**4. 主要科目抽取准确率：明确推迟到 P2**（原口径的 ≥95% 移入 P2 退出标准）

- 理由：这个指标度量"抽出来的数字对不对"，前提是先有"该抽什么"的定义
  （`metric_dict` + 口径三元组），而那是 P2 的产出。P1 阶段用探针测它，等于用临时脚本质疑事实层，
  数字也不可用于回归。
- P2 已有一条同源但更严的指标（主要科目 exact match ≥ 97%，含单位归一），不在此重复。

<details>
<summary>原口径（2026-09-17，保留以供追溯，不作验收依据）</summary>

- 抽 20 份真实年报，表格还原 **TEDS ≥ 0.85**（按抽取路径分别统计：结构化申报源为主指标；原生 PDF 单独报，达标线另定）
- 主要科目（营收 / 净利润 / 总资产 / 经营现金流）抽取准确率 **≥ 95%**
- **抽取质量闸门生效**：低质量抽取（非矩形 / `numeric_ratio < 0.15`）必须被标记，且不进入指标抽取
- 任意 chunk 能反查到 `page_no + bbox`，前端能高亮

</details>

**为什么不再追求 TEDS（2026-09-22 结论，写在这里免得后人再捡起来）**：

1. **主路径测它没有信息量**。TEDS 是"预测表格树 vs 真值表格树"的树编辑距离，而主路径的输入
   是 HTML `<table>` 元素 —— **结构本来就是真的**，树距离恒接近 1。主路径真正的失败模式是
   "表在但定位不到 / 表头路径丢"，量它的是上面第 1 条的锚点命中率与覆盖率。
2. **要有信息量就得手标 20 份年报的表格结构真值**，2 周量级，而引用这个数字的下游
   （检索 / 事实 / 报告）一个都没有。
3. "表结构对不对"在本项目里**已经换成三条可测判据**：三大表定位、`header_path` 覆盖、
   规模抽查 + 会计等式。

#### 简历可写点

"表格感知的文档解析流水线：结构化申报源主路径 15/15 定位三大表、`header_path` 覆盖 91%（`other` 表 97%），
PDF 回退路径 93.1% 被质量闸门拦下、失败不再静默；切片粒度可回溯至单元格（PDF）或 `ordinal` + (row, col)（HTML）。"

> 2026-09-22 改：原句写"TEDS 0.9x + 跨页表格自动合并"，**两项都未实现/未测量**
> （TEDS 从未计算，跨页合并样本实测触发 0 次，见 [TODO 5.1 / 5.2](./TODO.md)）——
> 简历口径必须和退出标准同源，改为上面这句可复核的表述。

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **表格是最大不确定性**，无框表/扫描件效果差 | 已完成前置验证（[ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）：主路径改为结构化申报源（命中 14~15/15），PDF 与扫描件明确标注 best-effort 并单独统计指标 |
| **抽取失败是静默的**（`find_tables` 总返回"表"，只是切错） | 质量闸门：每次抽取输出 `is_rectangular` / `numeric_ratio` / 有效列范围；低质量结果标记后不参与指标抽取。这条是硬要求，不是优化项 |
| 锚点词表覆盖不足导致"表在但定位不到" | 词表从真实样本生长（先 grep 再定）；归一化弯引号与不可见空白；A 股样本复测（见 [TODO](./TODO.md)） |
| 不同年份/不同公司报表格式差异大 | 评测集覆盖 3 个行业 × 2 个年份，先做深不做广 |
| AGPL 许可（个人项目可接受，但要划清边界） | 在 README 与 ADR-0008 显式声明 AGPL 依赖；若未来需闭源分发，回退为 `pypdfium2` + `pdfplumber`（已记录为回退方案，接口层需保持可替换） |

#### 借鉴来源

Luna-AI 的 `app/rag/chunker.py`（多策略切片、语义/段落/Token 三种粒度）与 `app/rag/unicode_guard.py`（防乱码/防 Unicode 截断）。**这两个是纯文本场景，你需要在此基础上加表格维度，这是超越点。**

---

### Phase 2 — 结构化事实层与口径模型（Facts）⭐

**档位**：**S（项目技术壁垒）**
**预估**：2 周
**前置**：P1——**注意这里是有意的顺序：先建立"可信数字从哪来"，再做检索。**

#### 目标

把数字从"文本里的字符串"变成**带口径的、可交叉验证的、可 SQL 查询的事实**。

这是整个项目最脏、最难、也最有价值的一层。市面上 90% 的"财报分析 Agent"跳过这一层，所以它们的数字经常是错的。

#### 任务清单

- [ ] 定义指标字典 `metric_dict`（≥ 80 个科目）：
  - 覆盖三表主要科目 + 常用比率（毛利率、ROE、周转天数、有息负债率…）
  - 每个指标含：`metric_code`、中英文名、别名列表、报表归属（BS/IS/CF）、`calc_formula`、默认单位
- [ ] **事实抽取双通道 + 冲突消解**：
  - 通道 A：表格规则匹配（基于 `header_path` + 指标别名精确/模糊匹配）
  - 通道 B：LLM 结构化输出（Pydantic 强校验）
  - 冲突时以通道 A / 交叉验证为准，并记录 `chosen_reason`
- [ ] **口径三元组建模**（核心）：
  - `scope`：合并 / 母公司
  - `period_type`：FY / Q / 期末余额 / 期间发生额 / 平均
  - `unit + scale`：元 / 千元 / 万元
- [ ] 时间轴归一：`period_end` 统一为 `date`；区分"上年同期"与"上期末"
- [ ] **XBRL 交叉校验（美股）**：
  - 从 `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` 拉官方事实（需带 `User-Agent`）
  - 与 PDF 抽取结果做 exact match / 容差比对（容差 = `1e-6 × max(|a|,|b|)`）
  - 输出 `fact_confidence` + 差异报告（这是**独立可信的第二来源**）
- [ ] A 股二次校验：交易所 / 巨潮公开数据 + `akshare`，维护口径映射表
- [ ] **勾稽关系校验（确定性）**：
  - 资产 = 负债 + 所有者权益
  - 三表联动：净利润 ↔ 经营活动现金流起点；期末现金 ↔ 现金净增加额
  - 表内小计 / 合计一致性（`header_path` 相同前缀求和）
- [ ] **冲突消解优先级**：XBRL / 官方数据 > 审计后报表 > 附注明细 > 管理层讨论与分析
- [ ] `facts` 表 + 索引 `(entity_id, metric_code, period_end, scope)`
- [ ] **事实写入必须由 Facts Committer 统一落盘**（借鉴 Luna "记忆写入不能由模型想写就写"）
- [ ] 自建事实抽取评测集：手标 20 份文档 × 主要科目 ≈ 数百条金标准

#### 交付物

- `query_facts(entity, metric, period, scope)` 可用
- 差异报告可导出（XBRL vs PDF 抽取）
- 口径覆盖度报告（哪些 fact 缺口径，缺的直接标记不可用于结论）

#### 退出标准

> **2026-09-22 追加两条承接项**（从 P1 退出标准迁来，原文见 P1 §退出标准的重定义）：
> 这两条在 P1 阶段要么没有执行点、要么缺定义，现在有了 —— 一并列在这里，
> 免得"移过来"变成"消失了"。

- 主要科目 exact match **≥ 97%**（含单位归一后）—— **含 P1 迁来的"主要科目抽取准确率 ≥ 95%"**，
  二者同源：前者是带容差与单位归一的版本，后者是原始口径的数字。以 ≥97% 为验收值。
- 任意 fact 可回溯到 `source_cell_id`
- 缺口径的 fact **不进入**后续推理（硬约束，不是警告）
- **（自 P1 迁来）质量闸门的"不进入指标抽取"执行点**：`extractor in (pdf_lines, pdf_text)`
  的行进入 `facts` 前必须过结构校验，不只看 `extract_quality` —— 验收演示改成
  "喂一张通过闸门但文字被截断的表（MSFT 形态，79% 残片）→ 事实层拒绝接纳"。
  依据：[TODO 5.7](./TODO.md) 与 [实现验证 §4.1](./docs/reviews/2026-09-19-p1-ingest-implementation-validation.md)。
- **（自 P1 迁来）坐标级高亮**：PDF 源 `page_no + bbox`、HTML 源 `ordinal + (row, col)`。
  寻址键在 P1 已定义并落库；渲染演示推迟到 P7（前端尚不存在），此处只要求
  `source_cell_id` 落到 `table_cells` 的主键上。

#### 简历可写点

"数值可信层：XBRL 官方数据交叉校验 + `scope×period×unit` 口径三元组建模，主要科目抽取准确率 97%+；口径缺失事实自动隔离，杜绝跨口径误用。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **口径映射是脏活，容易陷入无穷适配** | 只支持 3~5 家标的公司做深，评测集聚焦；口径映射表设计为可扩展配置而非硬编码 |
| SEC XBRL 的 concept 与中文科目名对不上 | 维护 `concept_map` 映射表（如 `Revenues` ↔ 营业收入），先覆盖 30 个核心 concept |
| 容差判定过严导致误报差异 | 用相对容差而非绝对容差；四舍五入差异单独归类为 `rounding_diff` |

#### 借鉴来源

- Luna-AI `agent/` 中大量使用 **Pydantic 强校验结构化输出**（如 `agent/schemas/`）
- Luna-AI 的"长期记忆写入必须经控制面 commit"原则 → **同构映射为"事实写入必须经 Facts Committer"**
- 差异点：Luna 不需要"数值交叉校验"，这一层是本项目独有的技术壁垒

---

### Phase 3 — 混合检索子系统（RAG）

**档位**：C（有含金量但同质化，**不要把它当项目卖点**）
**预估**：1.5 周
**前置**：P1（切片就绪）。**可以在 P2 完成前并行开发，但对外表述时必须强调它服务于 P2。**

#### 目标

给定一个 query + 口径约束，返回**带原文坐标的、经过充分性评估的**证据包。

#### 任务清单

- [ ] BM25 通道：查询分词 → `tsvector` 查询 → 排名
- [ ] 向量通道：BGE-M3 dense → pgvector HNSW（cosine）
- [ ] 融合：**RRF**（`score = Σ 1/(60 + rank_i)`），权重可配置
- [ ] 重排：`Qwen/Qwen3-Reranker-8B`（备选 4B），候选 ≤100 → top-8
- [ ] **表格行级检索独立通道**：`table_row_chunk` 单独检索（数值/表格类问题命中率显著更高）
- [ ] **结构化通道优先**：`query_analysis` 先做确定性路由，能走 SQL 的绝不走向量检索
- [ ] `query_analysis` 节点：
  - 意图分类：事实查询 / 文本证据 / 计算 / 对比
  - 要素抽取：指标、期间、口径、对比对象
- [ ] **多跳 agentic 检索**：
  - `evidence_evaluate` 判定充分性（覆盖度 / 置信度 / 冲突）
  - 不足 → `query_rewrite` 拆解重查 → 回到检索
  - 受 `RetrievalBudget` 硬约束：**轮次 ≤ 3，工具调用 ≤ N**
- [ ] `EvidenceBundle` 结构：每条证据带 `chunk_id / page_no / bbox / table_id / cell_ref / quote_text / score / source_type`
- [ ] 编码与乱码防护（借鉴 luna 的 unicode_guard 思路，自实现）
- [ ] 检索评测：人工标注 200 条 query-证据对，计算 Recall@5 / Recall@10 / MRR / nDCG

#### 交付物

`POST /retrieve` 返回带坐标的证据包；检索评测报告（含分意图类别的指标）。

#### 退出标准

- Recall@10 ≥ 0.90，MRR ≥ 0.75
- **表格类问题（数值定位）Recall@5 ≥ 0.85**
- 多跳检索在预算内 100% 收敛（不允许超预算）

#### 简历可写点

"混合检索（BM25 + 向量 + RRF + 重排）叠加多跳 agentic 检索与证据充分性评估，Recall@10 0.9x；表格类问题独立检索通道 Recall@5 0.8x。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **多跳检索容易失控**（无限改写、成本爆炸） | 预算硬上限 + 每轮必须产出"新增证据"否则终止 |
| 过度投入 RAG 调优（边际收益递减） | 给 P3 设定硬时间盒 1.5 周，到点即冻结，把精力还给 P2/P4 |

#### 借鉴来源

Luna-AI `app/rag/`：`hybrid_retriever.py`（混合召回）、`bm25_retriever.py`、`unicode_guard.py`、以及"动态 RAG 路由（Search / Modular / Agentic）"的分层思想。**你的超越点：加入表格行级通道与结构化优先路由。**

---

### Phase 4 — LangGraph 编排内核（双层动态 DAG）⭐

**档位**：**A（系统工程硬实力，面试主要战场）**
**预估**：2 周
**前置**：P0。可与 P2/P3 并行。

#### 目标

搭出"**固定图 + Plan 列表 + Cursor 指针**"的双层可恢复状态机。

#### 核心洞察（本项目最重要的借鉴）

```
动态 DAG = 固定 Graph（节点集合不变） + Plan（任务列表，可变） + Cursor（执行指针）
其中每个 State 的执行 = 固定子图 + Step 列表 + StepCursor
```

**为什么这样设计**：如果用 `while` 循环在单个节点内跑完整个 Plan，那么整个 Plan 执行就是一次不可分割的节点调用，**拿不到 LangGraph 的 checkpoint 能力**。拆成"每步都是真实节点调用"之后，断点恢复是**白拿的**，不需要自己实现序列化整个运行时。

> 这一条是本项目在面试中最值得展开的工程洞察。参考实现：`reference/Luna-AI/backend/ai-service/app/workflow/dag/engine.py` 开头的注释。

#### 任务清单

- [ ] `DueDiligenceState` 定义，字段至少含：
  - run 元数据（`run_id` / `trace_id` / `target_entity` / `peer_set`）
  - `goal`（锁定后只读）
  - `plan: list[State]`、`cursor: int`
  - 当前 State 的 `steps: list[Step]`、`step_cursor: int`
  - `evidence_pool` / `hypotheses` / `findings`
  - `budget` / `errors` / `events`
- [ ] **外层主图**节点：
  `run_init` → `ingest_gate` → `entity_resolve` → `goal_lock` → `plan_generation` → `cursor_router` ⇄ `state_executor(子图)` → `state_evaluate` → （`cursor_advance` | `plan_replan`）→ `final_verify` → `report_generation`
- [ ] **Executor 子图**节点：
  `skill_screening` → `step_plan` → `step_cursor_router` ⇄ `step_executor` → `step_evaluate` →（`step_retry` | `step_merge`）
- [ ] **路由函数纯函数化**：`route_by_cursor` / `route_by_step_cursor` / `route_by_eval`，不碰 IO，**可独立单测**（借鉴 Luna `dag/nodes/cursor_router.py` 的做法）
- [ ] **Checkpoint 双层**：
  - 图级：LangGraph `AsyncPostgresSaver`
  - 步骤级 / 并行快照：Redis，TTL 24h（借鉴 Luna `dag/checkpoint_manager.py`）
- [ ] **恢复接口**：`POST /runs/{id}/resume`，从断点继续
- [ ] **幂等键**：`idempotency_key = run_id + state_id + step_id + tool_call_seq`，保证恢复重放时**危险动作不重复执行**
- [ ] **BudgetTracker 三维预算**：token / 工具调用数 / 重规划次数（借鉴 Luna `dag/budget.py`）
- [ ] **Goal-Stable / Plan-Mutable**：
  - `goal_lock` 之后 `goal` 字段进入只读（在 state 层做写入断言）
  - `state_evaluate` 失败 → `plan_replan` 生成**修补步骤插入 Cursor 之后**，不重排已完成步骤
- [ ] **Prompt 模板注册与版本化**：`prompt_templates` 表 + Jinja2 渲染 + 内容 hash 版本（借鉴 Luna `prompt/simple/` 的目录化组织方式）
- [ ] 事件总线：节点状态 → Redis Pub/Sub → SSE
- [ ] **五条路径单测**（用 FakeLLM）：`pass` / `fail→replan` / `budget_exhausted` / `checkpoint_resume` / `approval_suspend`

#### 交付物

`POST /runs` 起任务 → SSE 可见状态流转 → `kill -9` → `resume` 续跑成功。

#### 退出标准

- 五条路径单测全绿
- **断点恢复成功率 100%（含并行步骤场景）**
- 重规划次数绝不超预算
- 同一 `idempotency_key` 的工具调用在整个 run 内只实际执行一次

#### 简历可写点

"设计并实现 Goal-Stable / Plan-Mutable 双层动态 DAG：固定 LangGraph 图 + Plan 列表 + Cursor 指针，使每一步执行都是真实节点调用，天然获得 checkpoint 断点恢复能力；三维预算约束防止重规划死循环；幂等键保证恢复重放不重复执行副作用。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| LangGraph 版本 API 变动导致返工 | **锁定版本**；图构建集中在 `graph_factory.py`；节点实现与图拓扑解耦 |
| 状态字段膨胀成"万能字典" | `DueDiligenceState` 分区块（run / plan / evidence / finance），每区块有明确 owner |
| 恢复时并行步骤重复执行 | 步骤级 Redis 快照 + 幂等键双保险；测试里专门覆盖 crash-during-parallel 场景 |

#### 借鉴来源

- 动态 DAG / Plan + Cursor：`app/workflow/dag/engine.py`
- 路由纯函数：`app/workflow/dag/nodes/cursor_router.py`
- 预算控制：`app/workflow/dag/budget.py`
- 并行 checkpoint：`app/workflow/dag/checkpoint_manager.py`
- 图工厂 + 节点注册表分离：`app/workflow/graph_factory.py`、`app/workflow/registry.py`

> **降级说明**：Luna 的 `worker_pool.py` + `ready_queue.py` 是自研并行调度器。你的 MVP **不需要自研调度器**——直接用 LangGraph 的并行分支 + `state_join` 即可，把自研调度留到有余力时再说（见 P8 可选增强）。

---

### Phase 5 — 尽调业务节点与规则引擎

**档位**：**S + B**（S 的"确定性内核"在这里落地，B 的财务深度在这里体现）
**预估**：1.5 周
**前置**：P2 + P3 + P4

#### 目标

把"可信数字 + 证据检索 + 状态机"组装成一条**真正的尽调流水线**，产出端到端报告。

#### 默认 Plan 模板（8 个 State）

| # | State | 内容 | 依赖 |
|:---:|---|---|---|
| S1 | 文档结构定位 | 定位三大报表 / 附注 / 审计意见 / 管理层讨论 | — |
| S2 | 核心事实抽取与校验 | 调用 P2 的 Facts 流水线 + XBRL 交叉校验 | S1 |
| S3 | 勾稽与内部一致性检查 | 确定性规则校验，产出 `consistency_findings` | S2 |
| S4 | 同业对标 | peer set 选取 + 可比公司数据 + 分位数计算 | S2 |
| S5 | 异常检测 | 规则引擎扫描 → 生成 `hypotheses` | S3, S4 |
| S6 | 异常归因 | 对每个 hypothesis 做多跳检索 + 证据评估 | S5 |
| S7 | 风险分级与排序 | 严重度 × 证据强度 × 影响面 | S6 |
| S8 | 报告与引用清单生成 | 结构化报告 + 全量数字锚定校验 | S7 |

> S5→S6 之间是典型的 **Plan-Mutable 触发点**：某个 hypothesis 证据不足时，插入"补充检索"步骤而非重跑整个 State。

#### 任务清单

- [ ] **确定性规则引擎 `rules/`**：规则 = 声明式定义（YAML 或 Python dataclass），每条规则声明「触发条件 + 所需证据类型 + 严重度基线」
  - **勾稽类**：资产=负债+权益；三表联动；小计合计自洽
  - **异动类**：收入增长与经营现金流背离；毛利率偏离同业 P75/P25；应收账款周转天数同比恶化；存货周转下降；商誉/净资产超阈值；其他应收款异常；有息负债与财务费用不匹配
  - **治理类**：审计意见类型；关联交易占比；会计政策/估计变更；非经常性损益占利润比
  - > 先做 **12~15 条高价值规则**，评测驱动迭代，**不做大而全**
- [ ] **Hypotheses 生命周期管理**：
  - `open` → `confirmed`（证据支持）/ `low_confidence`（证据不足）/ `rejected`（被证伪）
  - 每次状态变更写一条 `evidence` 记录（含支持/反对、权重、来源）
  - **关键**：`rejected` 必须留下"为什么排除"的记录——这是可解释性的核心资产
- [ ] 同业对标：peer set 生成策略（行业分类 / 规模 / 商业模式）+ 数据获取 + 分位数计算，**全部走确定性代码，LLM 不参与数字计算**
- [ ] 报告生成：
  - 结构化模板：结论 / 证据 / 影响 / 建议
  - **每条结论强制挂至少一条 citation**
  - 无证据的结论 → 自动降级为"待核实"而非删除（保留信息同时不越界）
- [ ] **报告级数字锚定全量校验**：报告中所有数值过一遍 Grounding 校验器
- [ ] 端到端集成测试：3 份真实年报 → 完整报告

#### 交付物

一份端到端尽调报告（Markdown + JSON），**每条 finding 可点击跳回原文坐标并高亮**。

#### 退出标准

- 异常检测在标注集上 **F1 ≥ 0.80**
- 报告中 **100% 数字可锚定**，0 条无证据的重大结论
- 至少 1 个 case 触发过 `plan_replan` 并成功收敛（证明 Plan-Mutable 真的工作）
- 至少 1 个 case 有 hypothesis 被 `rejected` 且理由可查（证明证据链真的双向）

#### 简历可写点

"确定性规则引擎 + LLM 归因双层架构：规则负责'发现异常'，LLM 负责'解释异常'，异常检测 F1 0.8x；假设生命周期管理（open/confirmed/rejected）使每条被排除的假设也可追溯。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 规则设计过度工程，变成"财务软件" | 硬约束：只做 12~15 条规则；每条规则必须有对应的失败 case 才允许写 |
| LLM 归因时"过度解释"（编造原因） | 归因结论必须绑定至少 1 条 citation，且引文必须来自 `hypotheses` 关联的证据池 |
| 同业数据获取不稳定 | peer 数据落库缓存；获取失败时该 State 降级为 `degraded` 而非整体失败 |

#### 借鉴来源

- Hypothesis 的 `rejected` 留痕 ← Luna 审计回放"展示被重规划修剪掉的失效子图"的思想
- 确定性内核 + LLM 外壳 ← Luna "模型不能想写就写"，只是这里扩展到"模型不能算数字"

---

### Phase 6 — MCP 网关、风险分级与 HITL

**档位**：A（副作用治理，安全类问题的主战场）
**预估**：1 周
**前置**：P4

#### 目标

让**所有副作用**只有一个入口，且高风险操作必须挂起等人批准。

#### 任务清单

- [ ] **MCP 网关作为副作用唯一入口**：注册 → schema 校验 → 风险分级 → 三阶段路由 → 执行 → 结果序列化（借鉴 Luna `mcp/gateway.py`）
- [ ] **工具清单与风险分级**：

| 风险 | 工具 | 策略 |
|:---:|---|---|
| L0 | `get_document_outline`、`search_chunks`、`get_page_image`、`query_facts`、`calc_financial_ratio`、`get_table_cells` | 直接放行 |
| L1 | `fetch_sec_xbrl`、`fetch_peer_filing`、`fetch_market_data`、`search_news` | 放行 + 审计 |
| L2 | `export_report`（外发/写盘）、`import_document`（入库占存储）、`recompute_all_facts`（重跑批处理） | **需人工确认** |
| L3 | `delete_document`、`purge_run_data` | **需显式授权**；`execute_sql_write` 默认不注册 |

- [ ] `tool_calls` 审计表：参数脱敏、结果摘要（**存 digest 不存全文**）、耗时、幂等键、状态
- [ ] **HITL 流程**：
  1. 命中 L2/L3 → 写 `approvals(status=pending)` + `tool_calls(status=pending)`
  2. 挂起 LangGraph（写 checkpoint）
  3. SSE 推 `EVT_APPROVAL_REQUIRED` 到前端
  4. 用户批准/拒绝 → 更新 `approvals`
  5. `resume(run_id, checkpoint_id)` → 继续执行（携带 `approval_id`）
- [ ] **拒绝后的硬约束**：被拒绝的工具在本次 run 内不允许被 `plan_replan` 再次提议（防止"换个说法再试一次"）
- [ ] 幂等与防重放：同 `idempotency_key` 只执行一次
- [ ] `audit_logs` 表：**append-only + hash chain**（`entry_hash = H(prev_hash + payload)`），提供篡改检测脚本

#### 交付物

审批流可跑通：触发 L2 工具 → 前端弹卡片 → 拒绝/批准 → 图正确挂起与恢复。

#### 退出标准

- L2/L3 **零绕过**（单测证明无法通过任何路径直连执行器）
- 拒绝后重规划不重复提议同一工具
- hash chain 校验脚本能检测出人为篡改的一条记录

#### 简历可写点

"副作用治理：MCP 网关作为唯一入口 + L0~L3 风险分级 + Human-in-the-loop 挂起恢复；审计日志采用 hash chain 防篡改，拒绝的操作在同一 run 内不可被重规划再次提议。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 财务场景多为只读，风险分级显得"没东西可分" | **把 gating 扩展到结论侧**：报告中标记为"重大"的 finding 必须至少一条可锚定证据，否则自动降级；报告外发前强制人工签核 |
| HITL 挂起与 checkpoint 恢复配合易出 bug | 专门写 `approval_suspend` + `resume_after_approval` 集成测试，纳入 P4 的第五条路径 |

#### 借鉴来源

- `app/mcp/gateway.py`、`app/mcp/types.py`（`ToolRiskLevel` L0~L3）、`app/gating/scheduler.py` + `service.py` + `snapshot.py`
- **注意**：Luna 的 `escalation` 主要针对"系统命令执行/文件修改"这类高危 OS 操作；你需要重新设计分级语义（外发 / 批处理 / 删除），这是真实的领域适配工作，不是照搬。

---

### Phase 7 — 可观测、上下文治理与前端

**档位**：C + D
**预估**：1 周
**前置**：P4/P5

#### 任务清单

- [ ] **TraceID 全链路回放**：按 `trace_id` 还原一次尽调的完整时间线（节点输入输出、耗时、token、工具调用、审批记录）
- [ ] `run_steps` 表补齐：`input_digest / output_digest / started_at / ended_at / tokens / cost / retry_count`
- [ ] **上下文治理**：
  - 任务日志与对话上下文分离存储
  - 超长时压缩为事实摘要（**压缩必须留审计**：记录压缩前 token、压缩后 token、压缩比、被丢弃内容 digest）
- [ ] 前端（Next.js + SSE）：
  - 任务状态流转可视化（当前 State / Step / 进度）
  - **报告视图：点击数字 → 高亮原文 bbox + 跳转页码**
  - 证据面板：展示每个 finding 的证据链与假设状态
  - 审批卡片（HITL）
  - 回放页面：按 trace_id 查全链路
- [ ] 成本面板：单份报告 token 成本、各 State 成本占比

#### 退出标准

任意一次尽调都能在 UI 里完整回看；点击报告中任意数字能定位到原文坐标。

#### 简历可写点

"全链路可观测：TraceID 贯穿 + 引用坐标高亮 + 任务回放；上下文压缩带压缩比审计。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 前端吃掉过多时间 | 明确 MVP 只做 4 个页面（任务流 / 报告 / 审批 / 回放）；引用高亮是唯一必须做精的交互 |

#### 借鉴来源

Luna-AI 的审计回放与 Context Visualizer 思路；**但砍掉 Live2D / TTS / 情绪状态机**——那是产品体验层，对简历项目的投入产出比极低。

---

### Phase 8 — 评测体系与收尾

**档位**：方法论（这一层才是"有数据支撑"的来源）
**预估**：0.5 周（评测集构建其实贯穿全程，这里只做汇总与消融）

#### 任务清单

- [ ] **评测脚本化**：`make eval` 一键跑全量评测，输出 Markdown 报告
- [ ] **消融实验**（简历数字的来源）：
  | 配置 | 指标 | 目的 |
  |---|---|---|
  | 完整系统 | 全指标 | 基线 |
  | − 数字锚定层 | 数值错误率 ↑ | 证明 Grounding 的价值 |
  | − 口径三元组 | 跨口径误用次数 ↑ | 证明口径建模的价值 |
  | − XBRL 交叉校验 | 事实准确率 ↓ | 证明第二来源的价值 |
  | − rerank | Recall@10 ↓ | 证明重排的价值 |
  | − 多跳检索 | 复杂 query 召回 ↓ | 证明 agentic 检索的价值 |
  | − 规则引擎（纯 LLM） | 异常检测 F1 ↓ | **证明"确定性内核"的价值** |
- [ ] README：架构图 + 一图流 demo + 快速开始 + 评测结果表
- [ ] 3 分钟 demo 视频 / GIF（评审只看 30 秒，GIF 必须直接展示"点数字跳原文"）
- [ ] ADR 汇总：把每个 Phase 的决策记录整理成 `docs/adr/`
- [ ] 简历与问答准备：为每个 S/A 档模块准备"为什么这么设计 + 备选方案 + 代价"三段式回答

#### 退出标准

- `make eval` 输出完整指标表与消融结果
- 陌生人按 README 能在 15 分钟内跑起来
- 你能不看稿讲清每个 S/A 档模块的设计权衡

#### 简历可写点

"建立包含数值准确率 / 引用正确率 / 异常检测 F1 / TEDS / 端到端时延与成本的评测体系，并通过消融实验量化各模块贡献。"

---

### 可选增强（时间富余时）

按性价比排序，不要都做：

1. **并行证据收集**（fan-out/fan-in）：S5→S6 阶段对多个 hypothesis 并行归因，展示 LangGraph 并行能力 + `state_join`
2. **反事实解释**：报告里给出"若 X 指标为 Y，则结论会变成 Z"，展示深度财务建模能力
3. **可视化图表生成**：让 LLM 生成图表**配置**（不是数字），数字仍来自 `facts`
4. **审计 hash chain 的可视化验证器**：前端一键验签
5. **多语言财报**：英文 10-K 的 `concept_map` 扩展
6. **自研并行调度器**（Luna 的 `worker_pool` 思路）：仅当 1~4 都做完且你想深入调度时才做

---

## 6. 评测体系

### 指标定义

| 层 | 指标 | 定义 | 目标 |
|---|---|---|---|
| 解析 | **TEDS** | 表格结构相似度（树编辑距离） | ≥ 0.85 |
| 解析 | 单元格定位准确率 | bbox 与人工标注 IoU ≥ 0.5 的比例 | ≥ 0.90 |
| 事实 | 数值 exact match | 归一后与金标准完全一致 | ≥ 0.97 |
| 事实 | 口径标注覆盖率 | 有完整 scope/period/unit 的 fact 占比 | ≥ 0.95 |
| 事实 | XBRL 一致率 | 与官方数据在相对容差内一致的比例 | ≥ 0.98 |
| 检索 | Recall@5 / @10 | 标注证据是否在 top-k | ≥ 0.85 / 0.90 |
| 检索 | MRR | 平均倒数排名 | ≥ 0.75 |
| 生成 | **数字可锚定率** | 报告中数字能绑定到 fact/cell 的比例 | **= 1.00** |
| 生成 | 引用正确率 | citation 真的支持该结论的比例 | ≥ 0.90 |
| 生成 | 事实一致性 Faithfulness | LLM-as-judge + 人工抽检 100 条 | ≥ 0.92 |
| 业务 | 异常检测 P / R / F1 | 对标注异常集 | F1 ≥ 0.80 |
| 系统 | 恢复成功率 | `kill -9` 后恢复且结果一致的比例 | = 1.00 |
| 系统 | 端到端时延 | P50 / P95（按 200 页文档） | 记录值 |
| 系统 | 单份成本 | token 费用 / 份 | 记录值 |

### 评测集构建

- **规模**：20 份文档（美股 10 + A 股 10），覆盖 3 个行业 × 2 个年份
- **金标准**：数值（对照 XBRL / 官方数据）+ 检索证据（人工标注 200 条）+ 异常（人工标注）+ 引用正确性（人工抽检 100 条）
- **原则**：评测集**先于**系统完成构建（否则会不自觉地把系统调到评测集上）

---

## 7. 风险登记册

| # | 风险 | 概率 | 影响 | 对策 | 触发信号 |
|:---:|---|:---:|:---:|---|---|
| R1 | 表格解析效果不达预期，拖垮后续所有指标 | 高 | 高 | 主路径改为结构化申报源 + 抽取质量闸门（[ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）；PDF/扫描件单独统计 | TEDS < 0.7（**已由前置验证消解**：结构化源三大表命中 14~15/15；残留风险转移到 A 股 PDF） |
| R2 | 口径映射陷入无穷适配 | 高 | 中 | 只做 3~5 家标的；映射表配置化 | 单家公司适配超 1 天 |
| R3 | RAG 调优边际收益递减，吃掉 P2/P4 时间 | 中 | 高 | P3 硬时间盒 1.5 周，到点冻结 | 超过 1.5 周仍在调参 |
| R4 | LangGraph 版本变动导致返工 | 中 | 中 | 锁版本；图与节点解耦 | 升级后图构建报错 |
| R5 | 范围膨胀（想做财务软件全套） | 高 | 高 | 严格遵守 §2 不变量与"只做 12~15 条规则" | 新增需求不在原 Plan 里 |
| R6 | 恢复逻辑 bug 导致重复执行副作用 | 中 | 极高 | 幂等键 + 专项集成测试（含并行场景） | 审计表出现重复 `idempotency_key` |
| R7 | 前端吃掉过多时间 | 中 | 中 | MVP 只做 4 个页面 | 单页面超过 2 天 |
| R8 | 数据源（SEC / 巨潮）访问受限或格式变更 | 中 | 中 | 落库缓存 + 解析层可替换 | 抓取失败率 > 10% |

---

## 8. 简历包装模板

### 项目标题（三选一）

- 面向财报尽调的高可靠 Agent 系统（FinTrace）
- 带确定性护栏与可恢复执行的财报尽调 Agent
- 财报尽调 Agent：数值零幻觉约束下的长程可恢复任务编排

> **不要**写成"基于 RAG 的财报问答系统"——那是另一个（更浅的）项目。

### 简历 Bullet 模板

> 括号内为占位，P8 完成后替换为真实数字。**每条 bullet 都对应一个档位，面试官追问时你能往下讲三层。**

**[S] 数值可信层**
> 设计并实现财报数值可信层：以 `scope×period×unit` 口径三元组建模消除跨口径误用，并通过 SEC XBRL 官方数据交叉校验 PDF 抽取结果，主要科目抽取准确率达 (97%+)，口径缺失事实自动隔离不进入推理链。

**[S] 架构分离**
> 采用"确定性内核 + LLM 外壳"双层架构：财务规则与数值计算全部由确定性代码承担，LLM 仅负责归因解释，将数值幻觉概率降至 0（报告中 (100%) 数字可锚定到原文单元格）。消融实验显示纯 LLM 方案的异常检测 F1 从 (0.8x) 降至 (0.6x)。

**[A] 状态机编排**
> 基于 LangGraph 实现 Goal-Stable / Plan-Mutable 双层动态 DAG（固定图 + Plan 列表 + Cursor 指针），使每次步骤执行均为真实节点调用，天然获得 checkpoint 断点恢复能力；配合 token/工具调用/重规划三维预算约束防止循环失控，进程被 `kill -9` 后断点恢复成功率 (100%)。

**[A] 副作用治理**
> 构建 MCP 工具网关作为副作用唯一入口，实现 L0~L3 风险分级与 Human-in-the-loop 挂起恢复；审计日志采用 hash chain 防篡改，被拒绝的高危操作在同一任务内不可被重规划再次提议。

**[B] 文档解析**
> 实现表格感知的文档解析流水线：跨页表格自动合并 + 多级表头路径还原，表格结构相似度 TEDS 达 (0.9x)，所有检索切片可回溯至原文单元格坐标。

**[方法论] 评测**
> 建立覆盖解析/事实/检索/生成/系统的五层评测体系（TEDS、数值准确率、引用正确率、异常检测 F1、恢复成功率等），并通过 (6) 组消融实验量化各模块贡献。

### 面试追问预案（每模块三段式）

对每个 S/A 档模块，准备：

1. **为什么这么设计**（解决什么真实痛点）
2. **备选方案是什么，为什么不选**（证明你做过权衡，不是抄的）
3. **代价是什么**（证明你清醒，不是自吹）

例（数字锚定层）：
1. 因为财务场景里"说得通但数字错"比"答不出来"危害大得多，而 LLM 在长数字复制上错误率不可忽略。
2. 备选一是 prompt 约束（无效，概率性约束达不到 100%）；备选二是让 LLM 直接读结构化表（成本高且仍会抄错）。最终选后处理锚定校验，因为它把约束变成**可测试的不变量**。
3. 代价是报告生成需要多一轮校验、并且部分数字因无法锚定而被降级标注，损失少量信息量——这个代价我们接受，因为可靠性优先。

---

## 9. 实测记录（环境验证）

记录"针对真实环境验证过什么"，避免把"以为能跑"当成"验证过"。

### 2026-09-17 · P0 环境验证

**目标环境**：PostgreSQL / Redis 均部署在 `192.168.100.128`（由项目方提供）。

**服务器实际状况（探测所得，非假设）**

| 项 | 结果 |
|---|---|
| PostgreSQL | 16.15 (Debian 16.15-1.pgdg13+2)，账号 `postgres` |
| Redis | 6379 可连通，密码认证通过 |
| 已装扩展 | `vector 0.8.6`（pgvector）、`pg_jieba 1.1.1`、`plpgsql` |
| 可装未装 | `pg_trgm 1.6`（由 P0 迁移创建） |
| 既有对象 | 库中曾有 6 张废弃的 LangGraph 实验表（`checkpoints` / `checkpoint_blobs` / `checkpoint_writes` / `checkpoint_migrations` / `store` / `store_migrations`，属 `thread_id=1` 的 18 个检查点）。**已确认废弃并清理**，见下方"遗留风险"第 1 条 |

**验证结论**

| 验证项 | 结果 |
|---|---|
| `alembic upgrade head` 真实执行 | ✅ 版本 `20250917_1200_p0_baseline`；`dynamic_config` 表、索引、默认值、`vector`/`pg_trgm` 扩展全部就位 |
| `/readyz` 真实依赖下状态 | ✅ `database ok (9.7ms)` / `redis ok (1.2ms)` / `disk ok` / `llm degraded`（未配密钥，符合预期） |
| 动态配置覆盖（白名单内） | ✅ 写入 `logging.level=DEBUG` → 启动后生效，`overrides_applied: ["logging.level"]` |
| 动态配置覆盖（白名单外） | ✅ 写入 `app.api_prefix=/hacked` → 被拒并记 `config_override_rejected`；`/api/v1/meta/ping` 仍 200、`/hacked/meta/ping` 404，前缀未被篡改 |
| 配置快照脱敏 | ✅ 响应中 DSN 显示为 `postgresql+asyncpg://postgres:[REDACTED]@...` |
| P0 全量验收脚本 | ✅ 全部通过 |
| 启动日志 | ✅ ERROR 条数 0 |

**两处需要注意的遗留风险**

1. ~~**`postgres` 库中已有他人/历史项目的 LangGraph 表**~~ → **已解决（2026-09-17）**

   清理前发现该批表**有真实数据**（`checkpoints` / `checkpoint_blobs` /
   `checkpoint_writes` 各 18 行，同属 `thread_id=1`，`checkpoint_migrations` 已到 v9）。
   这不是空壳，因此风险比我最初判断的更具体：`AsyncPostgresSaver.setup()` 见到
   `checkpoint_migrations` 已是 v9 会**跳过建表且不报错**，而 LangGraph 按
   `thread_id` 查最新检查点恢复执行 —— 一旦 `thread_id` 撞上 `"1"`，
   就可能恢复出**另一份实验的中间状态**，症状会表现为状态字段对不上、
   cursor 指向不存在的步骤，极难联想到是数据串了。

   经项目方确认属废弃实验数据后处理：
   - 删除前导出备份到 `backend/var/backups/langgraph_abandoned_<时间戳>.json`（该目录已被 gitignore）
   - 在**单个事务内** `DROP TABLE`（6 张，**未用 CASCADE**，确保若存在预期外依赖会报错而非被静默连带删除）
   - 删除前已确认无遗留序列 / 视图 / 自定义类型，不存在孤儿对象
   - 结果：`public` schema 仅剩 FinTrace 的 `alembic_version` 与 `dynamic_config`

   **教训（值得记住）**：`checkpoint_migrations` 这类"自管 schema 版本表"会让
   `setup()` 变成静默的空操作。接入任何自带建表逻辑的组件前，都应先确认
   目标库里的同名对象是谁的、有没有数据。
2. **`pg_jieba` 的存在改变了 P3 的技术选型**（见 §3 技术选型与 P3 任务）：
   原计划"应用层 jieba 分词"是为规避扩展安装成本，现在扩展已就绪，直接用 PG 侧分词
   可以省掉一层数据搬运，且能利用 PG 的索引优化。已同步更新相关章节。

### 2026-09-17 · LLM 接入实测（DeepSeek）

**接口形态核实**（不依赖记忆，直接探测）

| 项 | 实测结果 |
|---|---|
| 站点可达性 | `GET https://api.deepseek.com/` → 401（纯 API 域名，正常） |
| `/models` 端点 | `GET /models` 与 `GET /v1/models` 均返回 **401 而非 404** → 端点存在，`/v1` 前缀有无等价 |
| 带密钥 `GET /models` | 200，返回 `['deepseek-flash', 'deepseek-v4-pro']` |
| 带密钥 `POST /chat/completions` | 200，真实生成成功（约 500~660ms） |

⚠️ **模型名与常见记忆不符**：当前标识是 `deepseek-flash` / `deepseek-v4-pro`，
而广为人知的 `deepseek-chat` / `deepseek-reasoner` **已不在列表中**。
填错模型名会直接报模型不存在 —— 这类"记忆过期"导致的配置错误，
只能靠查官方接口而不是靠印象避免。已把这条写进 `.env.example` 注释。

**两个影响后续阶段设计的发现**

1. **响应含 `reasoning_content` 字段**（连 `deepseek-flash` 也会返回，
   实测一个"只回复两个字"的提示词也产生了 17~67 字符的思维链）。
   → **P2 的结构化输出解析必须只取 `message.content`**，
   若把 `reasoning_content` 混进去做 JSON 解析，会稳定失败且原因难辨。

2. **`usage` 含 `completion_tokens_details.reasoning_tokens`，且计费**。
   → **P4 的 `BudgetTracker` 必须把思维链 token 计入消耗**，
   否则 token 预算会被系统性低估（长链推理任务上偏差可能很大）。

**故意没做的一件事**：没有把 `llm.probe_on_ready` 打开。
readiness 探针每几秒被调用一次，让探针去发外部 HTTP 请求会带来三个问题：
探针延迟受外网抖动影响而误判、对按量计费服务产生无意义开销、高频探测可能触发限流。
因此"密钥能不能用"改为显式验证：`python scripts/dev.py llm`
（校验配置 → 列出模型 → 发一次最小补全请求，同时把上面两个发现作为 WARN 提示出来）。

**关于密钥存放**：DeepSeek 密钥只写在本地的 `backend/.env`（已被 `.gitignore` 忽略，
实测 `git check-ignore` 确认）。`.env.example` 与 `config.yaml` 只放不带密钥的示例。
另：该密钥在本轮对话中被明文提供过，若对话记录会被共享，建议轮换一次。

### 2026-09-17 · 密钥防线的一次真实事故（值得留档）

**事故**：在写"密钥不要进 Git"的防线测试时，我把**真实 API 密钥当作样本值
直接写进了 `tests/test_secrets.py`** —— 而那是受 Git 跟踪的文件。
如果当时执行了 commit，密钥就已经进版本历史，只能靠轮换补救。

**发现方式**：防线测试自己跑起来时把自己扫了出来。也就是说，**如果这道检查
没有在一开始就写成"扫描受跟踪文件"的形式，这个泄漏会一直留到 push 之后。**

**连带暴露的两个"检查器失灵"问题**（比事故本身更有价值）：

| 问题 | 表现 | 根因 |
|---|---|---|
| `grep -r --exclude-dir=...` 静默漏文件 | `.env` 明明含密钥却搜不到 | 本机 `grep` 实为 **ugrep 7.8.4**，`-r` 与 `--exclude-dir` 组合行为与 GNU grep 不一致 |
| `git grep` 恒返回"无命中" | 换用 git grep 后依然漏，且看不出异常 | **仓库还没有首个 commit，索引为空** → `git grep` 无 revision 参数时只搜"已跟踪文件"，于是搜了个空集合 |

第二个问题最危险：**它让检查变成恒真的空断言**，而输出看起来和"一切干净"完全一样。
这正是"失灵的检查比没有检查更危险"的具体形态。

**最终做法**（已固化为 `tests/test_secrets.py`）：

1. 用 `git ls-files --cached --others --exclude-standard` 取"**git 会追踪的全部文件**"——
   与索引状态无关，有没有 commit 都成立
2. 加入**扫描器自检用例**：断言文件集合非空且包含已知文件、断言真密钥能被识别、
   断言占位值与 fixture 不被误判。没有这组，"检查失灵"会再次静默发生
3. 建立 **fixture 命名约定**：测试里需要"看起来像密钥"的样本时统一带 `fixture` 标记
   （如 `sk-fixtureA1b2C3d4E5f6`）。约定比逐文件开白名单更易维护
4. 扫描器自检的**样本在运行时拼接**（`"sk-" + "Zq7..."`），避免文件里出现完整密钥字面量 ——
   否则扫描器会扫到自己，结果要么测试失败、要么为了通过而放松规则（等于自废检查）

**一条通用教训**：把"检查通过"当作结论之前，先确认**检查本身有效**。
具体做法就是给检查加自检用例 —— 这也适用于其他"看起来一定没问题"的守卫。

### 2026-09-18 · 同一道防线的第二次出现：定义漂移导致静默漏检

上面那次事故之后，防线"能扫到文件"了，但**它认不出某些密钥**：

| 防线 | 模式 | 对 `sk-proj-…` 的判断 |
|---|---|---|
| 脱敏层（`redaction.py`） | `sk-[A-Za-z0-9_\-]{8,}`（允许连字符） | 是密钥 → 打码 |
| 仓库扫描（`test_secrets.py`） | `sk-[A-Za-z0-9]{20,}`（不允许连字符） | 不是密钥 → 放行 |

同一个字符串，两道防线给出相反答案，而**扫描器"无命中"与"一切干净"长得一模一样**。
这是"恒真空断言"的第二种形态：不是检查没跑，而是**检查的判据本身比事实窄**。

修法（R-08）：把密钥形态抽成**一处**定义（`redaction.SECRET_SHAPE_RE`），
扫描器直接引用同一个对象（测试断言 `is` 同一对象，而不是"等价表达式"——复制会漂移），
并加"两道防线对同一个字符串判断一致"的自检用例。

**由此得到的通用教训**：同一条约束若有**两个执行者**（这里是"识别密钥"的脱敏层与扫描器），
它们必须共享同一个定义来源。"各自实现一份、看起来等价"就是下一次静默漏检的种子 ——
这与上面第 3 点的 fixture 约定是同一个思路：把约定收敛到一处，而不是靠人记得同步。

**未验证项（需 Docker 或另行准备环境）**

- `infra/docker-compose.yml` 未实测（本机无 Docker）。注意：目标服务器若已自建
  PostgreSQL / Redis，**不需要**再起 compose，直接用 `.env` 指向它即可
- `infra/postgres/init/00-extensions.sql` 未生效（那是数据卷为空时才执行的 initdb 脚本）。
  本环境已有数据，扩展的创建由 Alembic 迁移承担 —— 这正是把扩展放进迁移的原因

---

## 附：与 Luna-AI 的借鉴对照速查

| Luna-AI 机制 | 位置 | FinTrace 用法 | 是否降级 |
|---|---|---|:---:|
| 动态 DAG（固定图 + Plan + Cursor） | `workflow/dag/engine.py` | 全套采用，作为编排内核 | 否 |
| 路由纯函数 | `workflow/dag/nodes/cursor_router.py` | 全套采用 | 否 |
| 三维预算 | `workflow/dag/budget.py` | 全套采用 | 否 |
| 并行 checkpoint | `workflow/dag/checkpoint_manager.py` | 采用（Redis） | 否 |
| 图工厂 / 节点注册表分离 | `workflow/graph_factory.py`、`registry.py` | 全套采用 | 否 |
| MCP 网关 + L0~L3 | `mcp/gateway.py`、`mcp/types.py` | 采用，但重新定义分级语义（外发/批处理/删除） | 需改造 |
| HITL 挂起恢复 | `gating/scheduler.py`、`service.py`、`snapshot.py` | 采用，并扩展到"结论侧 gating" | 扩展 |
| 混合检索 + 多策略切片 | `rag/hybrid_retriever.py`、`chunker.py` | 采用，增加表格行级通道 | 增强 |
| 结构化输出强校验 | `agent/schemas/` | 全套采用 | 否 |
| Prompt 目录化 + 版本化 | `prompt/simple/` | 采用 | 否 |
| TraceID + 审计 + 回放 | `docs/system/日志、监控与审计方案.md` | 采用，审计加 hash chain | 增强 |
| 上下文压缩治理 | `context/compression_*.py` | 采用简化版（保留压缩比审计） | 降级 |
| 分层记忆（短期/长期） | `memory/manager.py` | **大幅降级**：财务场景记忆需求弱，只保留 run 级工作记忆 | 降级 |
| 多 Agent 协作 | Phase 15（未完成） | **不做**：单人项目做多 Agent 易成玩具 | 砍掉 |
| Worker Pool 自研调度 | `dag/worker_pool.py` | **不做**：用 LangGraph 原生并行 | 砍掉 |
| 情绪状态机 ESM | `state/`、`docs/.../工作状态机与情绪状态机方案.md` | **不做**：与本项目无关 | 砍掉 |
| Live2D / TTS / Electron | `frontend/` | **不做**：改 Next.js + SSE | 砍掉 |

---

**下一步**：阅读 `ARCHITECTURE.md` 获取完整的架构图、数据模型、图拓扑与 ADR。建议先把 P0 + P1 的第一周任务立项，P2 的设计（口径三元组与 XBRL 映射）可以在 P1 期间并行思考。
