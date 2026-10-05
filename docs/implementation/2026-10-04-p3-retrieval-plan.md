# FinTrace P3 混合检索子系统最终实施方案（v1.3）

**状态**：**已采纳 / P3 implementation baseline**（v1.3 定稿；2026-10-04 用户明确指示按本方案开始 P3 代码撰写）。[ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)（EvidenceBundle）与 [ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)（FTS 全局环境策略）已于 2026-10-04 同日拍板采纳：正式 bundle/API 与 FTS 迁移的实施门均已打开（实施本身是后续步骤）。
**日期**：2026-10-04
**基础**：P3 方案 v1 → v1.0（评审 G-01～G-07 并入）→ v1.1（用户复审 R-01～R-08 并入）→ v1.2（第二轮复审 BR-01 + P-01～P-05 并入）→ **v1.3（代码对照评审 F-01～F-10 并入，见下表）**。本轮代码核对基线为 `a372cf3`；评审期间仓库更新至 `a99ead2`（仅 P2 文档/回归证据变更，相关实现代码未变），已同步最新 P2 状态引用。历史实测数字保留其原时间与范围，不作为当前数据库盘点。

## 修订历史

### v1.0 —— 只读评审发现（G-01～G-07）

| 编号 | 来源 | 改动 | 落点 |
|---|---|---|---|
| G-01 | 分词探针实测（2026-09-22） | Lexical 通道吸收"数字被切分"发现；工程顺序第 3 步改为"FTS 迁移 → baseline" | §八、§二十四 |
| G-02 | 评审 | 标注升级为独立工作线，与编码线并行 | §十七、§二十四 |
| G-03 | 评审 | 事实缺席/指标未知的合法路由；逐题违规定义；数值载体不变量 | §五、§二十三 |
| G-04 | 评审 | 充分性四态（新增 `ambiguous`）；检索健康与充分性两条正交状态轴 | §五、§十三、§十六 |
| G-05 | 评审 | 证据空间过滤的候选缺额风险显式化，纳入故障注入门 | §九、§二十三 |
| G-06 | 评审 | `has_header_path` 降权进入 Table 通道 | §十 |
| G-07 | 评审 | `/retrieve` 契约挂接 ADR-0002 / 0006 / 0013 | §二十二 |

### v1.1 —— 用户复审修改（R-01～R-08）

| 编号 | 问题 | 修改 | 落点 |
|---|---|---|---|
| R-01（必须） | FTS "generated column + 写入路径追加 token + UPDATE 回填"三者语义冲突 | 钉死单一持久化模型：**stored generated column + 数据库内 IMMUTABLE 归一化函数**；修正"免重建索引"的错误优势表述 | §八 |
| R-02（必须） | 四路候选可达 160，"去重后 ≤100"不成立，可能直接触发 Reranker 报错 | 钉死 **四路 → 去重 → RRF 全量评分 → RRF Top-100（正式 first-stage ranking）→ Reranker → Top-8** | §十、§二十二 |
| R-03（必须） | holdout"先标"≠"无泄漏"，工程期可见即可被无意调参 | **holdout gold 封存 + 一次揭榜**机制，继承 P2 未见集纪律；调参只允许依据 train/dev | §十七、§二十三、§二十四 |
| R-04（建议） | Text 的 conflicting 无确定性定义 | 第一版 conflicting **收窄为结构化冲突**；文本语义冲突交 P5 | §十六、附录 A |
| R-05（建议） | "约 30 个核心 concept"表述错误 | 修正为 **metric_dict 83 个科目**（`facts/metric_dict.py`、ROADMAP:338）；30 是 XBRL `concept_map` 的覆盖规模 | §三、§五 |
| R-06（建议） | Narrative gold locator 的 block order span 在 P1 layout 重构后仍会变 | PDF 加 **page+bbox+归一化引文哈希**；HTML 加 **source ordinal+归一化引文哈希**；block order 降为运行时辅助 | §十八 |
| R-07（建议） | LLM fallback 引入验收非确定性 | **60 条结构化题路由不得依赖 LLM**（LLM 通道关闭时结果不变）；LLM 只服务开放语言问题的 enrichment | §四、§二十三 |
| R-08（建议） | plan 已改称 Lexical，但 ROADMAP/ARCHITECTURE 仍写 BM25；EvidenceBundle 三态等旧描述同 | ADR-0029 采纳后**同步修订 ROADMAP / ARCHITECTURE** | 附录 A |

### v1.2 —— 用户复审第二轮（BR-01 + P-01～P-05）

| 编号 | 问题 | 修改 | 落点 |
|---|---|---|---|
| BR-01（blocker） | §8.5 暗示“正式环境路线 A、CI 缺扩展切路线 B”——同一 migration revision 在不同环境产生两套 schema，破坏 P0 迁移纪律（schema 唯一 / alembic check 零漂移），CI 失去验证价值 | FTS 环境策略改为**全局二选一**：方案 A = pg_jieba 为全项目必需 DB 能力（dev/test/CI/验收同一带扩展 PG 16 镜像，全部 generated column）；方案 B = 全项目应用层分词（全部普通持久列）；**禁止按环境混用**；推荐 A，ADR-0030 拍板前 FTS 迁移不动工 | §八 |
| P-01 | 退化片罚分不应预设有效性 | baseline 第一轮 penalty = neutral（不启用），dev set with/without 消融后再决定启用与取值 | §十 |
| P-02 | “高相关候选”阈值不得硬编码 | 阈值从第一轮 dev set 评分分布确定 | §十六 |
| P-03 | Table fallback 数值语义未划界 | cell 数值 = **证据层数值**；P3 不得补写 P2 facts（不越界成 Fact Committer） | §五 |
| P-04 | 指标层缺最终交付口径 | 正式记录三层：Pre-rerank Recall@100 / Post-rerank MRR·nDCG / **最终 Recall@8** | §十二、§十九 |
| P-05 | 1.5 周时间盒语义含糊 | 明确 = Engineering Complete 时间盒；Acceptance 进度取决于标注质量与揭榜，不为赶盒降低标注质量 | §二十一、§二十四 |

### v1.3 —— 代码对照评审与可执行性收口（F-01～F-10）

| 编号 | 问题 | 修改 | 落点 |
|---|---|---|---|
| F-01（高） | Facts 查询没有 doc scope，唯一事实路径可能绕过文档污染硬门 | 统一解析允许文档集；Facts 经源格/源表过滤，四路候选与 hydration 复核同一范围 | §三、§五、§十四、§二十三 |
| F-02（高） | 流程图遗漏 Facts + Text；LLM 准入与只做 enrichment 冲突；calc 无完整来源契约 | 按意图拆确定性、组合、Table fallback、澄清四条路径；明确 calc 依赖、期间和数值校验 | §四、§五、§十五、§二十二 |
| F-03（高） | Top-8 与 Recall@10 不同口径；Recall/MRR/多证据分母未定义 | 同一排名保留评测 Top-10，API 取 Top-8；冻结证据组、指标定义、逐切片分母及结构化数值校验 | §十二、§十七、§二十三 |
| F-04（高） | 调参、多跳决策出现在揭榜之后；一次揭榜与多配置消融未协调 | 冻结 gold → train/dev 调参和错误分析 → 冻结候选及实验矩阵 → 一次正式验收；声明隔离执行与消费时点 | §十七、§十九、§二十、§二十四 |
| F-05（高） | HTML 正文无稳定 source ordinal；table ordinal/bbox 不能保证跨解析器重建不变 | Gold 绑定解析版本与引文归一化版本；HTML 源锚点作为显式前置，覆盖与重复引文有确定性规则 | §十四、§十八 |
| F-06（高） | 充分性依赖 rerank 分数却允许 rerank 故障；冲突缺单位/期间比较规则 | 按实际评分路径校准充分性；无校准则 insufficient；结构化冲突复用 P2 口径和已持久化校验结果 | §十三、§十六 |
| F-07（中） | FTS 步骤仍写死 A；函数替换后存量派生值可能与查询规则不同 | 按采纳的 A/B 编写唯一迁移；函数/词典版本变更配套全量重算，补干净库与存量库验证 | §八、§二十四 |
| F-08（中） | Vector 默认 relaxed_order；按通道调参和并发会话边界未定义 | RRF 前按距离严格排序；受限 fan-out 不共享并发 AsyncSession；模型和向量覆盖显式检查 | §九、§十三 |
| F-09（中） | 去重可能丢通道排名；rerank 客户端接受缺条响应 | 去重保留每路 rank；确定性并列顺序；校验期望条数、输入索引和空候选路径 | §十、§十一、§十二 |
| F-10（中） | 指定 v3 开发却未绑定事实快照；性能和完成状态缺复现要素 | P2 状态引用最新公开记录；绑定事实/切片/向量快照与配置 hash；性能冻结负载、环境和相对回归门 | §二十一、§二十三、§二十四 |

---

# 一、先确定 P3 到底是什么

P3 最容易走偏的地方，是把它理解成：

> BM25 + Embedding + Reranker = 一个 RAG 模块。

这和 FinTrace 整体架构不一致。FinTrace 的核心价值不是"能够搜到相关文本"，而是"**尽量使用确定性数据回答问题，在必须使用概率检索时，也能把证据完整追溯到原文**"。

所以 P3 的定义是：

> **Structured-First Evidence Retrieval：结构化优先的证据检索层。**

P3 接收：**Query + Entity + Document Scope + Financial Scope**，最终只负责产生：**EvidenceBundle**——而不是产生最终分析结论。

系统边界：

| Phase | 核心问题 |
|---|---|
| P1 | 原文被解析成了什么？ |
| P2 | 哪些数字和财务事实是真的？ |
| **P3** | **支撑这个问题的证据在哪里？** |
| P4 | 下一步该执行什么？ |
| P5 | 这些事实与证据意味着什么？ |

P3 一旦越界开始"解释风险""写报告""Agent 决策"，后面 P4/P5 的边界就会混乱。

---

# 二、为什么必须"结构化优先"

假设用户问：

> 2024 年合并口径营业收入是多少？

普通 RAG 会做：Query → Embedding → Vector Search → 找到表格 → LLM 读取数字。

但 FinTrace 已经在 P2 建立了 `facts`。一个数字如果已经经过源格解析 → 口径识别 → Fact Committer → XBRL/官方来源校验，再让模型从文本重新读一次，等于主动绕过系统最可信的数据层。

因此 P3 的路由顺序固定为：**事实查询 → 确定性计算 → 概率检索。**

```text
Query
  ↓
Query Analysis
  ↓
Structured Probe
  │
  ├─ Fact Query ─────────→ Facts
  ├─ Calculation ────────→ Deterministic Calculation
  └─ Evidence Question ──→ Hybrid Retrieval
```

**结构化优先，不等于结构化数据永远能直接回答。**比如"2024 年毛利率为什么下降"：P2 能给出 2023/2024 毛利率、收入、成本，但"为什么"仍需要 MD&A、附注、分部信息等文本证据。这类问题采用 **Facts + Text Evidence**，而不是二选一。

---

# 三、核心查询模型

先把自然语言 Query 转换成明确的检索任务。至少区分四类 Intent：

| Intent | 示例 | 主要通道 |
|---|---|---|
| Fact Query | 2024 年收入是多少？ | Facts |
| Compute | 收入同比增长多少？ | Facts + Calculation |
| Text Evidence | 为什么毛利率下降？ | Hybrid Retrieval |
| Compare / Diagnostic | 应收账款增长是否异常？ | Facts + Retrieval |

同时解析财务问题中的关键约束：

| Dimension | 示例 |
|---|---|
| Entity | 贵州茅台 |
| Metric | Revenue |
| Period | FY2024 |
| Scope | Consolidated |
| Period Type | Duration |
| Currency | CNY |
| Comparison Period | FY2023 |
| Document | 2024 Annual Report |

真正驱动检索的不是原始字符串，而是类似：

```text
intent = TEXT_EVIDENCE
metric = revenue
period = FY2024
compare_period = FY2023
scope = consolidated
entity = company_x
```

**统一约束对象（F-01）**：Query Analysis 输出 `allowed_doc_ids`、唯一 entity、metric、`scope / period_type / period_start / period_end / currency` 及各维度的解析来源（显式输入、已验证文档元数据、缺失/歧义）。文档范围先解析为允许集合，所有通道复用；显式文档与 entity 不一致时返回受控参数错误，不得自行放宽范围。缺失范围由 API 契约明确处理，空集合不是“全库”。比较题分别记录两期约束；不能把同比题的两个期间都压成一个 `period_end`。

> 注意（R-05，修正 v1 表述）：`metric` 能否解析由 **metric_dict 是否收录**决定——当前 metric_dict 有 **83 个科目**（`backend/app/facts/metric_dict.py` 实数 83 个 `MetricDef`；ROADMAP:338"当前 83 个科目"）。v1 所写"约 30 个核心 concept"混淆了两个东西：30 是 **XBRL `concept_map`**（官方/第二来源校验的 concept 映射，ROADMAP:406"先覆盖 30 个核心 concept"）的覆盖规模，不是 metric_dict 的规模。Query Analysis 的 known/unknown 判定**只看 metric_dict**——用错口径会把大量已有 metric 误判为 unknown、错误地送进 Table 通道。解析失败的合法去向见 §五 路由矩阵，不算错误。

---

# 四、Query Analysis：规则优先、模型补充、验收不依赖 LLM

不建议一开始就让 LLM 全权决定 Fact / Compute / Text / Compare 的归类——不是成本问题，是可靠性问题。如果 Query Analysis 完全概率化，"2024 年营业收入是多少？"偶尔被误分类成 Text Query，就会绕开 Facts。

因此采用两层判断：

**第一层：确定性解析。**利用 P2 已有的 metric_dict（83 科目、中英文名、别名列表），以及日期、scope、比较算子（同比/环比/占比/差值）等规则，识别 metric / period / scope / 直接数值问题。绝大多数财务问题高度结构化。

**第二层：模型补充。**“公司这几年赚钱质量怎么样？”这类开放语言问题，可由 LLM 提议文本检索关键词和候选指标。**P3-core 中 LLM 不改变确定性路由、不覆盖显式约束、不使未解析的数值问题自动进入文本答数路径**。控制面重新验证候选建议；已由规则独立识别的 Facts 可作为 Diagnostic 的辅助证据，不能因为模型建议而把开放问题改成单一事实问题（F-02）。

Fact/Calculation 准入由确定性控制面判断（可测试）：

1. metric 解析为 `metric_dict` 中存在的 `code`，计算操作在明确的公式/算子白名单内；
2. entity 唯一，且与允许文档集一致；
3. 必需的 period / scope / period_type / currency 等维度完整，并与请求或已验证的文档元数据对应；无法证明唯一身份时返回 `ambiguous`，不得凭“当前只查到一行”补口径；
4. 缺事实才允许按 §五走 Table fallback；未知计算操作或输入歧义返回明确缺口/澄清，不把它们一律降级为 TEXT_EVIDENCE。

**验收确定性约束（R-07）**：

> **60 条 structured 题的路由必须由确定性解析器独立完成——LLM 通道整体关闭时，这 60 条的路由结果不变。**LLM fallback 只服务开放语言问题（本来就应进入 Text/Diagnostic 通道），且只做文本 query enrichment 与候选建议。

这样 Structured Routing ≥98% 度量的是**系统能力**而不是某个当前 LLM 的表现，也消除外部模型更新/漂移带来的验收非确定性。"LLM 关闭时 60 条路由不变"写成回归测试（§二十四 步骤 2）。

---

# 五、事实缺席、口径歧义与数值载体不变量（G-03 / G-04）

v1 已确立："Fact Identity 不完整 ≠ 改走 RAG"。本节把"结构化探针的所有可能结果"补成完整的行为矩阵：

| Structured Probe 结果 | 行为 | EvidenceBundle 表达 |
|---|---|---|
| 唯一 fact 命中（身份完整、源文档允许） | 直接数值题返回 fact；解释/诊断题继续补文本证据 | 数值槽只由 `source_type=fact` 承载；整体充分性还需检查意图要求 |
| 多个合法 fact（身份不完整：合并/母公司、多 entity、多期间形态） | **不转向 RAG 拿数字，不擅自补默认口径** | `ambiguous` + 原因码 `ambiguous_identity`，列出候选 |
| 多个 fact 数值互斥（同 identity 不同值） | 不产出数值 | `conflicting`（结构化冲突，定义见 §十六） |
| metric 在 metric_dict（83 科目）、fact 缺席（未披露或抽取缺口） | 转 **Table 通道**（合法路径） | 数值由带 cell 定位符的 chunk 承载，标注 `value_source_tier=table_cell` |
| metric 不在 metric_dict（未收录科目名） | 直接 Table 通道（合法路径） | constraints 记录 `metric_unknown` |
| 计算题输入不全 | 不产出数值 | `insufficient` + 原因码 `missing_inputs` |
| 文本证据题 / 解释或诊断题 | 文本题四路召回；组合题保留 Facts/Calc 并补四路文本证据 | 文本不得覆盖既有确定性数值槽；Facts 命中不代表解释证据已充分 |

**数值载体不变量**（"数字不可由 LLM 产生"在 P3 的落地，schema 层强制）：

> 任何作为"答案数值"出现的数字，载体只能是 (a) 已提交的 fact item，(b) 绑定输入 Facts 的确定性 calc item，或 (c) 绑定具体数值单元格的 table item；narrative 文本中的数字只能作为背景引用，不得充当答案数值。

实现上：答案数值槽在 EvidenceBundle schema 中只接受 `fact / calc / cell-locator` 三种 item，违规结构直接校验失败。**item 类型合法只是必要条件**：还要核验其 identity、值、单位/scale/币种和真实来源；给任意 narrative 补一个 cell 坐标不能成为合法数值载体。table intro 仅供检索上下文，不能直接承载答案数字；table fallback 读取 `table_cells.value_num` 与源格上下文，数值/口径未解析则返回 `insufficient` 或 `ambiguous`，不得让 LLM 从 chunk 重读并猜单位（F-02 / F-06）。

**Facts 文档过滤必须补在查询适配层（F-01）**：现有 `facts/query.py::query_facts` 不接收 doc scope，`FactView.source` 也未直接给出 doc_id。P3 查询通过 `source_cell_id → table_cells → tables.doc_id` 约束允许文档集合，并保留该 source doc/hash；不能先 `limit=1` 再做文档过滤或歧义判定。默认只用未 superseded 的事实。事实若只在范围外存在，在本请求中就是缺席，不得借其他报告的可信事实绕过范围。

**Calculation 契约（F-02）**：复用 `facts/calculations.py` 的 Decimal、公式白名单和输入校验，返回 formula/算子版本、input_fact_ids、所有输入来源定位符与输出单位；不得伪造单一原文单格。现有 `calculate_metric` 的同期间指标公式不是通用同比/环比实现，跨期算子需独立规定两期顺序、期间长度可比性、scope/币种/单位一致性和零分母行为。零分母、缺输入、期间不精确或不可比时不输出数值并给原因；输入歧义为 `ambiguous`，已知结构化冲突为 `conflicting`。

**违规定义（评测口径，逐题判定）**：gold 路由为 fact/calc 的评测题，若最终答案数值未由 fact/calc item 承载——即便文本通道命中了同值单元格——记一次 structured violation。该门在 60 条结构化题上必须 =0。60 条题均在 gold 中标注所期待的 identity、数值、单位和输入来源；期待数值却返回空结果/拒答也算本题失败，不能靠全部不答达到零违规。合法 abstention、未知科目和事实缺席另列为控制流回归场景，不混入这 60 条“可由 Facts/Calc 回答”的分母。运行期对应约束：结构化探针命中唯一 fact 后，文本通道不得覆盖同一数值槽。

**Table fallback 的边界（P-03）**：fact 缺席而由 Table 通道返回的数值是**证据层数值**（`value_source_tier=table_cell`），不是 committed fact。P3 只负责把它作为证据返回，**不得顺手补写 P2 facts**——把 cell 数值升级为 committed fact 只能走 P2 的 Fact Committer 流程，否则 P3 就越界成了 Fact Committer。

---

# 六、P3 文本检索不是一个通道，而是两个证据空间

进入概率检索后，数据划成两个逻辑检索空间：

| Evidence Space | 内容 |
|---|---|
| Narrative | 正文段落、MD&A、风险因素、附注解释 |
| Table | `table_row_chunk`（row 片）、表格 intro（表头片） |

不要把所有 chunks 混成一个池子——两者承担的作用不同：

- Narrative 擅长回答："为什么收入下降？""管理层怎么看流动性？""是否披露重大诉讼？"
- Table 擅长回答："某一科目在哪里出现？""某个数字在哪张表？""哪些年份存在该指标？"

`row_qi` 格式的表格行片经过 P1 实验选择（BM25-only 试验 MRR 0.552，仅用于选切片），本身就是为检索设计的表达，值得独立通道而不是一个 `chunk_type` 标签。

仓库现状支持：`ChunkType` 已含 `text` 且 text 片已随 blocks 落库（`ingest/store.py`），row/intro/text 三类齐全，双空间可直接成立。

---

# 七、Narrative 和 Table 内部都使用 Lexical + Vector

文本召回形成四路逻辑候选：

```text
Narrative Lexical
Narrative Vector
Table Lexical
Table Vector
```

统一融合。为什么不能只有 Vector？财务语料里有大量 embedding 不擅长、精确字符串非常擅长的对象：科目名称、法规名称、会计准则、公司名称、年份、附注标题、专有名词、特定数字。

为什么不能只有 Lexical？"流动性是否存在压力？"的原文可能是 "liquidity remained constrained" 或 "short-term funding pressure increased"，没有明显关键词重合。

Lexical 和 Vector 本质上承担不同错误类型，四路互补。

---

# 八、Lexical 通道：推荐 generated column，环境与持久化模型全局选定（R-01 / G-01）

## 8.1 命名与定位

PostgreSQL 原生 `ts_rank/ts_rank_cd` 不是严格意义的 BM25。P3-core 第一版定义为 **Lexical Retrieval**，用 `pg_jieba + tsvector + GIN + PostgreSQL ranking` 完成关键词召回；只有消融证明 Lexical 排序是主要瓶颈时，才考虑真正的 BM25。验收关心的是 Recall@10 / MRR / Recall@5，不要求特定 BM25 实现。

## 8.2 探针实测结论（2026-09-22，`docs/reviews/2026-09-22-p3-jieba-probe.md`，开发库实测）

- pg_jieba 1.1.1 已装于开发库，text search configuration 为 `jiebacfg`；
- 英文多词科目名被切成单词（`total cash and cash equivalents` → 单词词袋，可搜但短语精确匹配受限）；
- **数字被标点/中文单位切碎：`416,161` → `416`+`161`；`2024年12月31日` → `2024 年 12 月 31 日`；`1,234,567.89` → `234`+`567.89`——按申报原文形状搜数字必失配**；
- 输出混入空白 token，需在读侧过滤。

## 8.3 持久化模型（R-01：三选一，推荐方案与采纳前置）

v1.0 混用了“generated column / 应用写入追加 token / UPDATE 回填”三种语义，互相矛盾。本版**推荐路线 A，最终以 ADR-0030 为准**（路线 A 成立的前提是 §8.6 的方案 A 全局环境策略——若 ADR-0030 终选方案 B，则整体切换路线 B）：

| 路线 | 机制 | 为什么（没）选 |
|---|---|---|
| **A. stored generated column（已采纳，ADR-0030）** | `content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('<schema>.jiebacfg'::regconfig, text) \|\| to_tsvector('pg_catalog.simple'::regconfig, <schema>.ft_norm_numbers_v1(text))) STORED`（schema 占位由迁移固定） + GIN 列索引 | lexical index 本来就是 chunks 的派生层；**单一权威派生入口**，无双写状态，不会漂移 |
| B. 应用侧维护普通列 | 应用计算 tsvector，INSERT/UPDATE 显式双写 | 双写状态（text 与 content_tsv 可能漂移）；归一化规则要在应用与查询两处复制 |
| C. 表达式索引（查询时生成） | GIN on expression | 查询文本必须与索引同表达式；规则一改连索引一起重建；无法预计算 |

路线 A 若被采纳，其完整语义（三件事不再互相矛盾）：

1. **应用只写 `text`**，`content_tsv` 由数据库生成，应用不得也不能写入它；
2. **数字归一化发生在生成表达式内部**——`ft_norm_numbers_v1(text)` 是我们自建的 **IMMUTABLE SQL 函数**（regexp 提取 + 去千分位、整数/小数部分分 token，`1,234,567.89` → `1234567` + `89`，不做整数+小数拼接），不是应用侧"追加 token"；v1.0 的"写入路径追加"说法作废；
3. **存量回填由 `ALTER TABLE ... ADD COLUMN ... GENERATED ALWAYS AS (...) STORED` 自动完成**（PG 16 对存量行计算并重写表；11,586 仅是 2026-09-22 历史盘点，迁移前重新记录实际行数），**没有应用侧 UPDATE**。

前置校验（迁移前探针补两项）：`to_tsvector(regconfig, text)` 为 IMMUTABLE（PG 核心声明，复核 `pg_proc.provolatile`）；`ft_norm_numbers_v1` 建为 IMMUTABLE 并通过 golden 测试钉死行为（输入输出样例即 §8.2 探针形态）。

## 8.4 优势的正确表述（修正 v1.0 的错误承诺）

v1.0 写"规则调整不连带重建索引"——**不准确，作废**。只要最终 tsvector 内容变化，GIN 对应项必须更新；改变生成表达式本身就是 schema 迁移（列重写 + 索引重建）。

路线 A 的真实优势是：

> **索引表达式与查询逻辑不需要在多处复制，数据派生规则只有一个权威入口。**

查询端 tsquery 用**同一个** `ft_norm_numbers_v1` 函数构造（写入侧表达式与查询侧共享同一 DB 函数），彻底落实探针"切分规则两边必须一致"的要求。tsquery 与 tsvector 的具体拼接方式（AND/OR 组合策略）在迁移前用最小探针定稿。示例表达式是候选方案，探针未过不视为定稿；正文与查询同用版本化函数，空词项/仅标点输入走明确的空 lexical 结果，不构造全库匹配。

**派生规则的版本与迁移验证（F-07）**：

- PG 16 的 stored generated column 在行写入时计算；只替换函数体或分词词典不会主动改写已有行。因此函数/词典变更必须走新 revision：升级派生规则、重算全部存量值、更新 GIN，再放行新版查询；不得只执行 `CREATE OR REPLACE FUNCTION` 就宣称索引已同步。采用新版本函数，保留明确的回退路径。[PostgreSQL 16 generated column 说明](https://www.postgresql.org/docs/16/ddl-generated-columns.html)
- 迁移固定 schema、regconfig、pg_jieba/词典版本；数字归一化只做检索辅助，不改写原文/源格数值。负号、括号负数、小数、千分位、百分号、中文量级和日期分别纳入真实样例 golden，避免把不同数值形态宣称为精确等价。
- ADR-0030 采纳 A 后，镜像绑定 digest 与扩展构建版本；真实验证干净库 upgrade、带存量 chunks 的 upgrade、文本更新后派生值同步、downgrade 后 re-upgrade、`alembic check` 及 GIN 查询计划。记录表重写的锁等待/耗时，迁移失败不提供“正常” lexical 服务。若采纳 B，则所有环境使用普通列，并验证 ingest、重建、补写等写入路径的派生一致性；同 revision 不做环境条件分支。

## 8.5 精确数值查询的分工

可由 P2 Facts 回答的精确数值槽优先走 Facts；事实缺席/未知科目按 §五使用有完整口径的源格证据。Lexical 只负责召回线索，不承担从自由文本生成答案数字。

## 8.6 环境策略：全局二选一，禁止按环境混用（BR-01，blocker 修正）

v1.1 的写法（“正式环境用路线 A generated column；本地/CI 缺 pg_jieba 就切路线 B 应用维护列”）**作废**。那意味着同一个 migration revision 在不同环境产生两套 schema：正式环境是 `GENERATED ALWAYS AS (...) STORED`，CI 是普通列 + 应用维护。这直接破坏 P0 已建立的迁移纪律（Alembic migration → schema 唯一 → alembic check 零漂移 → 干净环境可复现），CI 对正式环境 FTS migration 的验证也失去意义。

持久化模型与环境策略必须**全项目一个选择**：

| 方案 | 内容 | 影响 |
|---|---|---|
| **A（推荐）** | **pg_jieba 是 P3 必需数据库能力**：dev / test / CI / 验收环境全部使用带 pg_jieba 的同一 PostgreSQL 16 镜像；所有环境 `content_tsv` generated column | 交付物是“确定的带 pg_jieba 的 PG 16 环境”（在 infra 现用 `pgvector/pgvector:pg16` 基础上叠加 pg_jieba 的确定性镜像），属于 P3-1 工作项——**为 CI 补环境，而不是为 CI 改生产 schema** |
| B | 为环境可移植性全项目统一应用层分词：所有环境普通持久列 + 应用维护（即 §8.3 路线 B） | 失去单一派生入口、引入应用双写；仅当任何环境都无法保证扩展时才值得 |

**推荐方案 A**：ROADMAP 已正式选择 pg_jieba（目标实例 1.1.1 已实测可用），generated column 设计已收敛；真正要解决的是 CI/本地测试环境的确定性供给。**任何环境下都不允许 A/B 并存。**

该全局决策已由 [ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md) 于 2026-10-04 拍板采纳（全项目方案 A）；**工程线步骤 3 的 FTS 迁移按 ADR-0030 的采纳后动作实施**。

---

# 九、Vector 通道：复用现有能力 + 证据空间过滤（G-05）

P3 最成熟的原语就是 Vector，全部复用、不重新设计：BGE-M3、1024 维（`embed/constants.py`）、pgvector HNSW、cosine distance、model/doc 后过滤、候选缺额告警、iterative scan（`embed/store.py`）。P3 服务层负责 Query → Query Embedding → Candidate Retrieval，并将下列新增过滤、排名与健康信息接入统一契约；现有原语的返回值/默认参数不能直接当作完整 P3 契约。

**新增能力：按 Evidence Space 过滤**——Narrative Vector 只检索 `chunk_type='text'`；Table Vector 只检索 `chunk_type IN ('row','intro')`。如果全库 ANN 完成后才区分类型，narrative chunk 多时会提前占满 top-N，table candidate 没机会进入融合层。

**缺额风险显式化（G-05）**：`chunk_type` 过滤叠加在 doc/model 后过滤之上，候选选择性显著上升，HNSW 的 `ef_search` 与 `iterative_scan` 候选契约需要**按通道独立重调**。机制已有（`nearest_chunks_candidate_shortfall`），需要的是配置与测试：**证据空间过滤下的候选缺额必须显式告警，不得静默**——纳入 §二十三 故障注入门。

**接线要求（F-08）**：

1. P3 查询必须显式传期望 model、允许文档集和 evidence-space 条件；现有 `nearest_chunks` 只支持单 doc、尚无 chunk_type 参数，需扩展查询适配层。缺额记录 requested/returned、实际模型覆盖、doc/space 和扫描配置；区分语料本身不足、向量未齐与 ANN 扫描不足，不因任何少于 LIMIT 就断言模型故障。小语料的合法耗尽只记录数量/原因；ANN 缺额或向量未齐才产生相应质量告警。
2. RRF 消费的是排名。默认 `relaxed_order` 可能不严格按距离排序，接入 RRF 前使用 `strict_order`，或把 relaxed 候选按实际 distance 升序重新稳定排序；并列以确定的 candidate key 打破，不能直接枚举默认返回顺序。扫描仍受 `max_scan_tuples`/内存上限约束，iterative scan 不是取满保证。[pgvector 官方排序与扫描说明](https://github.com/pgvector/pgvector#iterative-index-scans)
3. 同一查询的向量由一次 query embedding 供两路 vector 共用。四路 fan-out 若并发执行数据库查询，每个任务独立 AsyncSession/事务并受连接池并发限制；若共用请求会话则顺序执行。`SET LOCAL` 的每路参数在各自事务内设置，避免同一会话并发或参数串路。正式评测绑定同一冻结数据快照。[SQLAlchemy 并发会话说明](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-asyncsession-with-concurrent-tasks)

---

# 十、候选链钉死：RRF Top-100 是正式的 first-stage ranking（R-02 / G-06）

## 10.1 完整候选链

v1.0 的"去重后 unique ≤100"不能保证成立——四路各取 30~50 时极端情况下去重后仍可接近 160 个不同 chunk，"希望去重后少于 100"不是设计。钉死为：

```text
四路召回（起点：Narrative Lex 30~50 / Narr Vec 30~50 / Table Lex 20~30 / Table Vec 20~30）
        ↓
统一 candidate identity 去重（chunk 粒度，保留每个通道的 rank/score）
        ↓
RRF 全量评分（对去重后全部候选，score = Σ 1/(60 + rank_i)）
        ↓
RRF Top-100   ← 正式 first-stage ranking：按 RRF 排名截断，候选总数与
        ↓        截断数落日志/manifest，非静默
Qwen3-Reranker（max_documents=100 硬契约，超限报错不截断——链路保证永不触达）
        ↓
Top 8
```

Top-100 与 `rerank/client.py` 的 `max_documents=100` 是**硬契约对应关系**：上游结构保证永不超限，而不是靠 Reranker 报错兜底。各路召回数（30/20 等）是起点不是定值，只在冻结 train/dev 上调。

**去重与分数溯源（F-09）**：candidate key 至少包含 doc_id、切片版本和 chunk_id；通道内先去重复，跨通道合并保留每路原始 score 与最终 rank。RRF 对同一候选在每路最多计一次，rank 从 1 开始，未出现通道贡献 0；去重不能把另一路命中信息丢掉。通道内并列与 RRF 并列均使用固定 key 稳定排序。概率候选去重只用于召回融合，Fact/Calc 依赖项不并入 RRF，文本不能覆盖确定性数值槽。

## 10.2 `has_header_path` 罚分的位置（G-06 / R 复审补充）

RRF 只看 rank 不看 raw score，所以罚分必须定义在**排名生成之前**：

```text
通道内原始排序（ts_rank / cosine 距离序）
        ↓
table 质量调整：has_header_path=false 退化片罚分（configurable parameter）
        ↓
通道内最终排名
        ↓
RRF
```

选择“进 RRF 前影响通道内部排名”而非“RRF 后再罚”的理由：RRF 的无标度性建立在“只消费排名”上，事后改分等于引入第二套融合逻辑。罚分第一版**不拍脑袋定值**（不写 0.72 这种数），作为 configurable parameter，Evaluation 后确定；降权不剔除——退化片仍有检索价值。

**baseline 第一轮 penalty 先设 neutral（P-01）**：首轮评测在**不启用降权**的状态下跑完，然后用 dev set 做 with/without penalty 消融——用数字证明降权真的有价值后，再决定启用与取值。避免把“退化片该降权”本身当成未经验证的前提。

---

# 十一、RRF 是最合理的第一版融合策略

不同召回通道的 score 不可直接比较（cosine similarity vs PG rank），做加权线性融合要先解决 score calibration，P3 没必要。RRF 直接用排名位置融合：`score = Σ 1/(60 + rank_i)`。

初始参数极简：RRF k=60，四通道权重全部 = 1。**不设计 1.27 / 0.85 这类"精确权重"**——那是对评测集的隐性过拟合。第一轮先证明 Hybrid > Lexical Only 且 Hybrid > Vector Only，之后再谈权重。

---

# 十二、Reranker 的作用与评测排名口径（F-03 / F-09）

```text
四路召回 → 去重保留通道排名 → RRF Top-100 → Qwen3-Reranker-8B
                                                │
                           同一次请求保留 Top-10 排名与来源
                                                │
                             API 默认只交付其中 Top-8
```

正确证据没进入 RRF Top-100，Reranker 无法补召回。生产与评测共用同一候选集、同一重排请求及排名；有足够候选时请求 `top_n=10`，默认 EvidenceBundle 取前 8。评测保留 rank 9/10，不在揭榜时另调一套 top-N/模型/预算。候选不足不填充伪证据，所有指标保持原分母。结构化 Facts/Calc 及输入依赖单独携带，不计入概率候选 Recall 的排名（F-02）。

正式记录三层指标：

- **Pre-rerank Recall@100**：RRF Top-100 的候选覆盖。
- **Post-rerank MRR@10 / nDCG@8**：同一次重排的排序质量；原 ROADMAP MRR 在本版明确截断到 10，未命中记 0。
- **最终 Recall@8**：经 hydration/约束校验后实际交付的概率证据覆盖；同时报告同一排名的 Recall@10（既有门）与 Table Recall@5。

**冻结指标定义（F-03）**：gold 用 `required_evidence_groups` 表达每个必需证据，组内 locator 是同一证据的可替代出处；组间是必须同时覆盖的独立支撑。`Recall_q@K = 命中证据组数 / 必需组数`，正式 Recall 为固定题集的逐题宏平均；同步保存每题命中组/必需组数及全题分母。不能把“命中任意一组”的 Hit@K 冒充多证据 Recall。MRR@10 为首次命中完整证据组的 rank 倒数，未命中为 0，分母含所有该类题；nDCG@8 的相关等级、gain、理想排序和等价/重复 locator 去重规则随 evaluator 版本固定并用 golden 验证。Table/Narrative 单跳、40 条 Diagnostic、市场/语言、train/dev/holdout 分列，不能把 200 条混成一个 Recall 掩盖类别差异。

**重排边界（F-09）**：空候选跳过外部调用，给 `insufficient`；非空时调用前候选数 ≤100，返回数量须为 `min(请求 top_n, 候选数)`，并验证唯一索引、范围与有限分数。现客户端拦截超量/重复/越界，仍接受缺条响应，因此 P3 适配层还需验证期望条数；缺条或格式错误走 `rerank_invalid_response`，按原 RRF 排名受控降级，不能把缺条当作正常 Top-8。保留输入 index → candidate key 的映射，不重编号。

评测器对各级候选使用同一 locator 覆盖函数。hydration 失败的条目不能作为交付命中，失败计入原题分母；不得只评成功返回的题或在评测专用路径隐藏失败。最终 Recall@8 必报，其独立阻断阈值如需新增，在 ADR-0029/评测契约采纳时同时更新 ROADMAP；本轮不自行把 Recall@10 ≥90% 改成新阈值。

---

# 十三、降级：检索健康轴与失败类型（G-04 / F-06 / F-08）

外部依赖失败需区分“暂时不可用”和“配置/数据契约错误”：

| 情况 | 行为与健康状态 |
|---|---|
| Embedding 超时/限流/服务不可用 | 两路 Vector 失败；可用 Lexical 继续，`degraded` |
| Reranker 超时/限流/无效响应 | 使用原 RRF 排序，`degraded`，保留失败原因 |
| Lexical 不可用、Vector 可用 | Vector 继续，`degraded`；不会仅因 FTS 故障就宣布所有检索失败 |
| 所有本意图必需的证据通道不可用，且无合法替代 | `failed` / 统一受控错误；不能返回 normal 空包 |
| model/维度与所绑定索引契约不一致 | 显式受控失败 `embedding_model_mismatch`；不降级后伪装正常验收 |
| 候选缺额、索引覆盖未齐、locator 无法解析 | 记录通道/数量/原因；按实际可用证据产生 degraded 与缺口 |

**任何降级不能静默。** EvidenceBundle 使用 `retrieval_health=normal / degraded / failed`，附每通道状态、实际评分来源、reason codes 和候选 requested/returned。原因码至少区分 `embedding_unavailable / embedding_model_mismatch / rerank_timeout / rerank_rate_limited / rerank_invalid_response / lexical_unavailable / candidate_shortfall / hydration_failed`。`insufficient` 本身不是技术故障，正常检索无相关证据可以是 `normal + insufficient`。可降级的单路 SQL 错误也须隔离事务：独立会话执行，或共享顺序会话时用保存点/回滚恢复后再查其他通道，不能把已 aborted 的事务继续当作可用数据库。

向量 model 相同字符串不足以证明兼容：工程线登记模型标识、维度、预处理/切片版本和向量覆盖快照，检测缺模型、混用与 stale vectors。已有查询的 model WHERE 只会筛结果，不能替代 P3 的显式契约校验。向量未齐不得靠 Lexical 的成绩宣称 Vector 验收完成。

超时遵循 ADR-0013 请求总 deadline，Embedding/Rerank 子预算含重试与退避，并预留 hydration/序列化时间；剩余预算不足就跳过可选外调并明确降级，不等到总请求超时才失去全部已有证据。取消应释放 HTTP/数据库资源。总 deadline 到期仍返回统一 `SYS_1010`/504，不另造裸响应。

检索健康与充分性（§十六）是正交状态轴。`degraded + sufficient` 需满足该实际评分路径已校准、约束和来源有效、且当前意图要求仍被满足；不能因为“还有非空候选”就判 sufficient。

---

# 十四、Evidence Hydration 是 P3 真正的核心交付

Retriever 返回 chunk ID 不叫"证据"，FinTrace 的证据必须能定位回原文。检索完成后做 **Evidence Hydration**：

```text
Table Chunk:   chunk → table_id → row_idx → table_cells → page / bbox / cell 坐标
Narrative:     chunk → min/max_block_order → blocks → page / bbox
Fact:          fact → source_cell / 外部来源 → page / table / cell / original source
```

最终返回的不是"我搜到了一个相关 chunk"，而是"这条 Evidence 来自第 87 页某表第 14 行第 3 列，或正文第 42 页的这些 bounding boxes"。`table_cells` 已带逐格 bbox，Table 的 `source_pages` 保存跨页“逻辑行 → 页码/bbox/原始行列”映射（`db/models/ingest.py`、`ingest/store.py`），hydration 有现成地基。

**hydration 也是范围与保真的最后一道校验（F-01 / F-05）**：Fact、Calc 输入和检索条目统一验证 source doc/hash 属于允许集合，再从原 block/cell 生成 quote；检索用的 section prefix、row_qi 模板不能伪装成原文引文。Table 行证据要带行标签、期间列头及所引用数值 cell 的定位符，跨页使用 `source_pages` 的原始坐标。HTML 的 page_no/bbox 保持 NULL，以源锚点定位，不编页码。

批量读取所需 blocks/cells 避免每条证据各做一轮查询；定位符缺失、hash 不符、源已删除或重复引文无法消歧时返回 `hydration_failed` 与明确缺口。失败 item 不进入答案数值槽或最终 Recall@8；用既定候选序补足有效条目时必须沿原排名顺序、记录剔除原因，评测也走同一规则，不能额外检索“补好成绩”。

---

# 十五、EvidenceItem 必须支持多定位符（ADR-0029 核心）

现有 ARCHITECTURE 把 EvidenceItem 表达为单一 `page_no / bbox / table_id / cell_ref`，对真实 chunk 过于简单：一个 table row chunk 含 2022/2023/2024 三个 cell，三个 cell bbox 各异，跨页表还可能跨 page；narrative chunk 也可能跨多个 block。

优化后的语义：

```text
Evidence Item
    source
    quote
    ranking scores
    locators:
        locator 1
        locator 2
        locator 3
```

一条 Evidence 拥有多个 Source Locator，locator 可表示 page+bbox、table+row+col 或 block 范围。

**最小可测试 schema（F-02）**：item 为 `fact / calc / table / narrative` 的带类型联合，包含 `evidence_id`、source doc/hash/version、原文 quote 与 locators；检索条目保存通道 score/rank、RRF/rerank score 及实际评分来源。fact 带 fact_id、identity、Decimal 数值字符串和单位/scale/币种；calc 带 formula/算子版本、input_fact_ids 与输入定位符，质量层级为 `deterministic_calc`；table 数值槽绑定具体 cell 及完整口径，层级为 `table_cell`。narrative 与 table intro 没有答案数值槽。Bundle 带已解析 constraints、四态 sufficiency、双轴健康、原因/缺口和版本 manifest 引用。

排名分数可用 float，财务数值全程 Decimal、JSON 以十进制字符串保真；禁止把派生比率作为源表原格引用。Top-8 是概率支撑条目的预算，Facts/Calc 与必要输入依赖分别记录，不因召回裁剪丢计算依据。这样 P7 做 PDF Highlight 时不需要再改一次 Evidence Schema。

**该设计已由 [ADR-0029](../adr/0029-p3-evidence-bundle-contract.md) 于 2026-10-04 拍板固化。**ARCHITECTURE §7.2 的示例结构按 R-08 同步修订（采纳后动作见附录 A）。

---

# 十六、Evidence Evaluation：四态充分性 + 收窄的冲突判定（G-04 / R-04）

**充分性四态**：`sufficient / insufficient / conflicting / ambiguous`。

为什么新增 `ambiguous`：三种"不通过"对应三种**不同的后续动作**——

- `insufficient` → 换查询 / 扩范围重查；
- `conflicting` → 数据质量核查（P5 关心）；
- `ambiguous` → 澄清口径后重问（P4 发起澄清）。

三态枚举会迫使 P4 去猜。现 ARCHITECTURE 三态示例在 ADR-0029 中修订。

**conflicting 第一版收窄为结构化冲突（R-04）**：

> P3 的 `conflicting` = 对同一个**已解析完成且可比较的** identity / constraint，出现互斥的**结构化**值——fact vs fact、fact vs table cell、fact vs 已持久化的权威第二来源校验结果。

比较须覆盖 entity、metric、scope、period_type、period_start/end、currency，并用 Decimal 按 unit/scale 还原到同一量纲；期间/币种/单位未解析不能宣布冲突，需明确 ambiguous/insufficient。默认过滤 superseded 版本；不同报告的重述值或不同单位的等价值不能直接按原始数字不等判冲突。舍入容差复用 P2 已验证的校验规则并绑定版本。`facts` 的当前 identity 有唯一索引，P3 不能假设能从活动事实表读出所有被淘汰冲突：只汇集 P2 已保留的来源/校验状态，不重跑外部抓取、Fact Committer 或新增事实裁决器（F-06）。

文本中的观点/语义冲突（"管理层说需求强劲" vs "某地区需求放缓"）**不由 P3 判定**——纯规则无法可靠判断 narrative 语义矛盾，引入 LLM 判定又会破坏确定性并越界到 reasoning。P3 保留原始 evidence 原文原样输出，语义冲突分析交 P5。P3 始终是 retrieval 层，不偷偷变成 reasoning engine。

**判定规则从可验证的规则开始，不让 LLM 当硬依赖**：

- Fact：身份完整、唯一、在允许文档范围且来源有效 → 数值子需求 `sufficient`；缺席先按 §五尝试合法 Table fallback，仍无可用证据则 `insufficient`；已知同身份互斥 → `conflicting`；必需维度无法唯一解析 → `ambiguous`。
- Calculation：输入身份完整唯一、来源有效、期间/单位可比且计算成功 → `sufficient`；缺失/不可计算 → `insufficient`；输入歧义 → `ambiguous`；可比较输入互斥 → `conflicting`。
- Text Retrieval：目标文档与显式约束正确、存在经实际评分路径校准的相关证据、来源可解析，且没有已知结构化冲突；组合题需同时满足数值子需求和文本子需求，不能因 Facts 非空就结束解释题。

“高相关”的阈值只在冻结 dev 上确定，并绑定模型/版本/通道配置（P-02 / F-06）：正常 rerank、无 rerank 的 RRF、lexical-only 分别使用各自评分规则，不将 rerank 阈值套到 RRF/PG rank。没有适用校准或支持不足时返回 `insufficient`（如 `score_uncalibrated`），不能凭非空候选判 sufficient。校准样例必须含不相关/无证据题；这些可作为控制流回归，不偷换 200 条核心评测的正例分母。状态优先级冻结为：必需身份歧义 → ambiguous；身份已定的已知冲突 → conflicting；其余按全部必需子需求完整性判断 sufficient/insufficient。

P3-core 的 `sufficient` 语义：**检索证据满足当前明确的检索要求**，而不是"已证明某个业务结论为真"——后者属于 P5。

**两条状态轴的组合**：EvidenceBundle 同时携带 `sufficiency` 与 `retrieval_health`。典型组合：`degraded + sufficient` = reranker 挂了，但 lexical + vector/RRF 的降级评分路径已校准，来源和必需证据仍完整——语义干净，P4/P5 自行决定是否采信；`failed` 通道的候选不进入充分性统计。完整组合表在 ADR-0029 定死。

---

# 十七、评测集：并行标注、隔离调参与一次揭榜（G-02 / R-03 / F-03 / F-04）

| Query 类型 | 固定数量 | 验收用途 |
|---|---:|---|
| Structured Fact / Compute | 60 | 确定性路由、identity/数值/计算输入与来源校验 |
| Table Single-hop | 50 | 单跳总体及表格 Recall@5 |
| Narrative Single-hop | 50 | 单跳总体及市场/语言切片 |
| Multi-hop Diagnostic | 40 | 单跳参考能力；多跳若实现则配对实验，不是 P3-core 默认门 |
| **Total** | **200** | 分类报告，不能混合分母 |

**先分文档，再生成题与标注**：train/dev/holdout 以原始报告及关联版本为分组单位，同报告 HTML/PDF、扫描变体、重述/镜像和同义改写不跨集合。跨文档题涉及的整组文档放在同一 split。文档级 holdout ≥20%，同时报告文档数/总文档数及每类题数；每类与主要市场/语言都须有预先登记的 dev 和 holdout 覆盖，空切片不得按通过处理。具体分配在实际语料盘点后冻结，不临场调整分母。小文档集不足以支持市场/语言泛化时报告局限并补未见文档，不拿 aggregate 高分代替切片门（F-03）。

**标注是独立工作线**：先划 split；50 条可供工程试点的标注来自 train/dev，用于校准指南与标注成本。指南定稿后，独立标注/复核 holdout 并封存，同时铺开其余 train/dev 题；holdout 不参与指南调优。gold 至少含 query_id、query、intent、split、allowed target docs、显式 constraints、gold routing、required_evidence_groups/稳定 locator、结构化预期 identity/值/单位/公式输入、市场/语言、标注者与版本。已知歧义、事实缺席、无证据、单位不明、零分母等负例另外作为控制流回归，明确其适用来源与分母。

**holdout 隔离不只是一串 hash（F-04）**：题目、gold 和逐题错误报告由独立标注/验收入口保管，工程期不打开；hash、文档 roster、来源/暴露历史可公开。记录谁能读取、何时首次解封及消费事件；已经用于错误分析、P3 调参或指南试点的报告不能再当未见 holdout。同报告曾用于 P1/P2 的暴露历史必须声明，不能把“本阶段没调过参”冒称“全新未见”。若按 P2 未见纪律验收，应使用工程方未消费的新报告；无隔离条件时标为已见复验，不声称未见验收。

```text
冻结 200 条 gold / split / 指标 / locator 覆盖规则
        │
        ├── train/dev 可见 → baseline、调参、消融、错误分析、多跳是否实现
        │                           ↓
        │                 冻结 release candidate + 实验矩阵
        │                           ↓
        └── holdout 封存 ──→ 预检 → 记录消费 → 一次隔离验收批次 → 揭榜
```

- 调参白名单含 candidate count、RRF 参数、ef_search/扫描上限、penalty、评分充分性阈值、rerank 排名/预算；全部只依据冻结 train/dev。冻结试点可做不影响 holdout 的功能 baseline，200 条正式集合完整冻结后才进行候选选择和系统性调参。
- “一次揭榜”指一次预登记的正式验收批次：所有配置、baseline/候选及多跳对照在解封前绑定同一 manifest，由隔离评测器执行，结束后统一揭榜；不允许跑一个配置、查看 holdout 错误再补另一个配置。中间结果不得暴露给调参者。
- 首次访问 gold/逐题反馈或进入正式评分前写不可回退消费记录；预检失败且尚未接触 gold 不算揭榜。进入消费后即使进程/外部服务失败也不得恢复未见资格。失败后的固定集重跑明确标“已见回归”；新正式验收须另冻未消费集合，不拼接不同候选成绩。
- 标注滞后可先完成工程与已冻结 train/dev 的回归，Acceptance 保持未完成；不得用未冻结 gold 或 holdout 补调参数据。

---

# 十八、Gold Evidence：稳定定位的能力边界与覆盖规则（R-06 / F-05）

`chunks` 是可重建层；chunk UUID 不进入冻结 gold。Source Locator 以原始文档 hash 与可复核引文为锚，运行时 block/chunk ID 只作 hydration 辅助。

| 证据形态 | Gold 定位符与边界 |
|---|---|
| Table | document hash + source table ordinal + row/col + cell 引文哈希；冻结 P1 解析/跨页表合并版本，必要时附原页/bbox。仅切片重建时坐标稳定，不承诺表检测/合并器升级后 ordinal 不变 |
| Narrative（PDF） | document hash + 1 起 page + 原文引文哈希/原文片段 + bbox；固定坐标系/页旋转/容差，bbox 是位置校验，不单独作为跨 layout 版本身份 |
| Narrative（HTML） | document hash + 原始 HTML 可重放的 DOM/文本源锚点 + 引文哈希/原文片段；不能用运行期 block order 假冒 source ordinal |
| Fact / Calc | 完整 fact identity（含 period_start/end、currency、unit/scale）+ source locator；Calc 另绑定公式与全部输入 fact 来源 |

**HTML 前置缺口（F-05）**：当前 `Block` 只有 `order_index` 与表格专用 `source_table_ordinal`；`HtmlBlockCollector` 的正文 order 来自已发出的 block 数量，没有持久化独立正文源锚点。P3-1 先验证从原始 HTML 构造可重放 source anchor，并落实源锚点到运行时 block 的映射（若需字段，走唯一 schema 迁移）；映射回归过后才冻结 HTML narrative gold，不能宣称现有模型已满足此条件。该工作仅服务来源映射，不顺带重构 P1 布局。

**覆盖函数是唯一评测入口**：

1. 先验证 document hash、source/parser/locator/归一化版本与允许文档集；版本不兼容即明确报错，不能偷偷重绑定 gold。
2. Table 必须覆盖所需数值源格以及解释该格的行标签/列期间上下文，命中 intro 或同行的另一个期间列不算该 gold cell 命中；合并覆盖格映射到真实锚点，跨页用原始行列/页坐标。
3. Narrative 在定位到的源区域验证完整归一化引文覆盖，不仅 bbox 相交或整块 hash 相等；gold 引文可能只是检索块的子串。重复引文结合页/源锚点与上下文消歧，无法唯一定位记 unresolved，不能任选第一处。
4. 引文归一化版本固定，允许空白与明确定义的字符等价替换；不能删掉负号、小数点、百分号、括号或关键比较符而改变财务含义。gold 留原文片段供审计，hash 不能替代原文复核。

覆盖规则的 golden 包含：正确子串、跨块/跨页证据、重复引文、不同文档同文、错误年份列、已删除源、bbox 坐标差异和 chunk 重建前后等价定位。解析器变化需做 locator 兼容探针；失败则冻结新 gold 版本，不改写旧验收快照。

---

# 十九、消融使用冻结配置，避免揭榜后择优（F-04）

“Hybrid”必须明确其通道与融合器，不能将 `+ Table`、`+ RRF` 写成定义不清的累加步骤。train/dev 至少做如下可解释对照；不支持的实验不放入正式成绩表。

| Configuration | 固定含义与目的 |
|---|---|
| Lexical Only | Narrative/Table 两路 lexical；多路仍用固定 RRF，隔离向量增益 |
| Vector Only | Narrative/Table 两路 vector；同一 RRF，隔离词法增益 |
| Narrative Hybrid | Narrative lexical + vector + RRF，作为无 Table 对照 |
| Four-channel Hybrid | 四路 + RRF；与上一组比较 Table 通道增益 |
| Four-channel Hybrid + Reranker | 候选完全相同，比较排序变化与最终 Recall@8 |
| penalty neutral / enabled | dev 上比较退化片降权，启用前证明增益 |
| + Multi-hop（若实现） | 同一 Diagnostic 题集、预算与候选版本，对照最佳 dev single-hop |

RRF 本身的替代融合实验仅在有明确比较需求时增列，不把 raw score 直接混合当作公平 baseline。首轮 Hybrid 是否胜过单通道由数据决定；负增益如实保留，不以预定结论挑配置。

所有组使用同一数据/locator/指标规则，报告 Recall@100、MRR@10/nDCG@8、Recall@8/10 和 Table Recall@5；模型缺失的组标 N/A 与实际降级路径，不伪造 rerank score。正式 holdout 对照矩阵在候选冻结前登记，按 §十七一次批次揭榜；工程期错误分析仅用 train/dev。

---

# 二十、Multi-hop 是实验结果，不是产品需求

P3-core 不需要 Multi-hop 才能退出。先跑 100 条 single-hop，对错误分类（embedding 不行 / 分词不行 / table row 没进候选 / doc filter 错 / chunk 太大 / query analysis 错），这些问题都不该用 Multi-hop 掩盖。

只有当大量失败确实属于"必须先找到 Evidence A，再据 A 构造 Query B"时才实现。若实现：

- 最多 3 hops；
- 每轮必须出现至少一个新 Evidence（`Hop1 → A B C；Hop2 → A B C` 立即终止）；
- 必须在**同一组 40 条 Diagnostic 题**上相对提前用 dev 选定并冻结的最佳 single-hop Recall@10 提升 ≥5pp；不能拿 Diagnostic 多跳成绩减去 100 条单跳题成绩；
- 每题总预算、外调次数、累计候选数和 deadline 预先冻结；≤3 hops、100% 终止、0 次预算超支，hops/budget/停止原因逐题保留；
- 错误分析、是否实现与预算调优全部发生在正式揭榜之前。正式批次中配对评估冻结 single-hop 与 multi-hop；增益未达或预算硬门失败，该增强候选不通过，不能在揭榜后改参数再测同一未见集。删除路径后要以新候选按未见规则验收；未启用多跳的 P3-core 仍独立适用原退出门。

---

# 二十一、P3 与 P2 状态解耦（含当前状态钉板）

P2 当前正式退出仍待新未见报告，见 ROADMAP 当前实施状态与 [v4 完整固定集回归记录](../reviews/2026-10-04-p2-v4-full-regression.md)。评审期间新增完整固定集回归已满足业务门，但仍是已消费集合上的回归，不恢复未见资格、不等于正式关闭；v3/v4 未见资格均已消费。这里引用已有状态说明，不把历史指标当作本次重跑结果（F-10）。P3 拆成两个状态：

**P3 Engineering Complete**：Query Analysis / Structured Router / Lexical / Vector / Table Channel / RRF / Rerank / Evidence Hydration / Evidence Evaluation / Retrieve API——按 ROADMAP P3 的 P1 前置，允许与 P2 修复并行开发；使用明确的 P2 开发快照，v3 只作可复现参考，不把当前数据库自动称为“v3”。工程完成需相关契约/迁移/故障/来源回归与 `/retrieve` 同源验证通过；数据标注/正式验收未完成不改称阶段关闭。

**P3 Acceptance Complete**：必须绑定明确的 **P2 facts candidate 版本**——60 条结构化题的结果依赖 P2 facts，事实库变化会改变 Routing / Fact Recall 结果。当前候选的 P2 总退出门未关闭时，P3 可以给开发评测结果，但 Acceptance 保持未完成。P2 facts/解析/向量快照若在揭榜前变化，先在 train/dev 复跑影响检查，再冻结新 manifest；揭榜后变更就是新候选，不能只替换 60 条成绩而沿用旧文本成绩。

**时间盒语义（P-05）**：1.5 周硬时间盒只约束 **Engineering Complete**（ROADMAP 该对策针对的是“过度投入 RAG 调优”）；**Acceptance Complete 的进度取决于 200 条 gold 的标注质量与 holdout 揭榜结果**，不为赶时间盒降低标注质量、压缩揭榜流程。

`p3-retrieval-v1` Manifest 至少绑定：commit + dirty/patch digest、P1 解析/归一化/切片 golden 版本、P2 facts candidate 与数据快照 digest、文档 roster/hash/来源许可、gold/split/locator/evaluator 版本与 hash、embedding model/维度/预处理/覆盖快照、rerank model/端点能力、FTS 规则/词典/扩展版本、retrieval config hash、候选实验矩阵、数据库镜像 digest/依赖、完整命令和随机种子（如使用）。云模型只给别名无法锁定权重时明确供应商可复现性的限制，保存本次原始评分输出；不能声称跨供应商更新逐位一致。

**性能基线（F-10）**：三轮使用同一候选、冻结 query 顺序/类别比例、doc/space 规模、并发、cache 冷热状态、网络与数据库/模型环境；每轮报告完整题数、成功/失败/降级分母、端到端及各阶段 P50/P95、每路 requested/returned、RRF 截断数、外调/重试次数、可获得的 tokens/费用来源。费用不可得标 unknown，不填 0。遵循 ADR-0027：首版冻结基线，后续同环境无解释退化 >20% 才阻断，不临时新增绝对秒数门。

---

# 二十二、最终运行链（F-01 / F-02 / F-03）

```text
Query + 显式 Entity/Document/Financial Scope
                  │
        Query Analysis + 统一允许文档集
                  │
           Structured Probe
                  │
     ┌────────────┼───────────────┬────────────────┐
     │            │               │                │
直接 Fact/Calc 解释/Diagnostic   事实缺席/未知科目  身份歧义/输入不可计算
     │            │               │                │
Facts/Calc    保留 Facts/Calc     Table 两路         澄清/缺口
     │        + 文本四路           │                │
     │            └───────┬───────┘                │
     │                    │                        │
     │           每路排名 → 合并保留 rank           │
     │                    │                        │
     │             RRF → Top-100                   │
     │                    │                        │
     │         Reranker（故障退回 RRF）              │
     │                    │                        │
     │           同次 Top-10 评测排名               │
     │           Top-8 概率证据交付                 │
     │                    │                        │
     └────────────────────┼────────────────────────┘
                          │
          统一 Hydration + 源文档/identity 复核
                          │
          意图必需证据 Evaluation + 双状态轴
                          │
                   EvidenceBundle
                          │
         POST /retrieve（ADR-0002/0006/0013）
```

纯 Text Evidence 直接进入四路检索；直接 Fact/Calc 成功后不做无必要的概率答数。解释/诊断即使 Facts 完整也继续找文本，文本不能覆盖 fact/calc 数值槽。歧义路径返回可供澄清的候选，不擅自选一个值。API 对失败仍走统一包络、分段错误码与请求超时契约。

P4/P5 消费 EvidenceBundle 的约束、来源、缺口与状态，检索内部排名方法留在 P3。

---

# 二十三、最终验收门

P3 不以“代码完成”为结束；现有统计阈值保留，新增契约完整性要求纳入待采纳方案。全部适用门通过且依赖关闭后才标 Acceptance Complete。整体与 train/dev/holdout 分列报告，holdout 独立通过口径在揭榜前随评测契约冻结，不能揭榜后才决定只看总体：

| Gate | Pass |
|---|---|
| Evaluation Set | 200 条按类型完整冻结，文档级 holdout ≥20%，每类/主要市场语言有预登记覆盖；跨格式/变体/改写不跨 split；题目/gold 封存，一次候选实验批次揭榜（§十七） |
| Structured Routing | ≥98%（60 条，至少 59/60 正确；关闭 LLM 结果不变）；另报全分母 identity/数值 exact 与输入来源完整性，不用路由正确代替答案正确 |
| Numeric Structured Violation | **0**（定义见 §五：gold 为 fact/calc 的题，答案数值未由 fact/calc item 承载即违规，即使文本通道命中同值单元格） |
| 数值载体不变量 | 100%——所有数值答案 item 均为 fact / calc / cell-locator 载体（schema 校验）（G-03） |
| Single-hop Recall@10 | 100 条 Table/Narrative 固定单跳题的宏平均 ≥90%；同次重排 Top-10，失败/缺额/未返回保留分母 |
| Single-hop MRR@10 | 同一 100 条单跳题 ≥0.70；未命中记 0，按 §十二定义 |
| Table Recall@5 | 固定 50 条 Table 单跳题宏平均 ≥85%，不得只评已返回数字的题 |
| Market/Language Slice Recall@10 | 单跳集各预登记市场/语言切片 ≥85%；同时分 train/dev/holdout 报题数与命中，空切片不通过 |
| Cross-document / Entity / Financial Scope contamination | **0**；Facts、Calc 全部输入、四路候选、评测 Top-10 与交付 Top-8 同时核验允许范围 |
| Source / Numeric integrity | **0** 严重错误；Fact/Calc/Table identity、值和真实来源一致，Calc 无伪造单格，所有有效交付可 hydration |
| 三层排名记录 | Recall@100、MRR@10/nDCG@8、最终 Recall@8 全部具备版本与固定分母；Recall@8 独立新阈值待契约采纳，不自动替换现有 Recall@10 门 |
| Embedding model mismatch | 必须显式失败 |
| Fault injection / 控制流 | Embedding、Rerank、FTS、源缺失、缺额、无效响应、总超时/取消均显式 degraded / controlled error；补歧义、缺事实、未知指标、零分母、跨期/单位不可比回归 |
| Performance | 按 §二十一三轮同负载/同环境基线，失败/降级不从延迟或成本分母消失；后续相同环境无解释 >20% 退化阻断 |
| Multi-hop | P3-core 非硬门；若实现，40 条 Diagnostic 同集配对 Recall@10 +5pp、≤3 hops、100% 终止、0 预算超支 |
| Candidate / Dependencies | 全部退出门来自同一冻结 candidate/配置/数据/环境；当前绑定的 P2 已正式关闭，否则仅开发验证，不标 Acceptance Complete |

所有零容忍门独立裁决：跨文档/实体/口径污染 = 0；可由 facts 回答的数字绕过 Facts/Calc = 0；来源、数值与确定性计算严重错误 = 0。这些硬错误不能被 Recall 的统计增益抵消。

---

# 二十四、实施顺序：先开发调参，再冻结候选揭榜（F-04 / F-07 / F-10）

```text
工程线：契约/ADR → 结构化+来源 → FTS → Vector → RRF → Rerank → Hydration/充分性
            │            │                                    │
标注线：split/指南 → 冻结 train/dev 试点 → 200 条完整冻结、holdout 隔离
                                                               │
                        train/dev baseline/消融/调参/错误分析 ←─┘
                                         │
                              决定是否实现 Multi-hop
                                         │
                            冻结 candidate + 预登记实验矩阵
                                         │
                            预检/消费记录 → 一次揭榜 → 裁决
```

**工程线（1.5 周为 Engineering Complete 时间盒；Acceptance 另计）**：

1. **契约与前置**：固化意图、统一 constraints、typed EvidenceItem、locator/覆盖函数、指标分母、split/封存与一次批次协议。HTML 正文源锚点原型/映射验证纳入本步，未通过不冻结对应 gold。**ADR-0029 / ADR-0030 已于 2026-10-04 拍板采纳**：正式 bundle/API 与 FTS 迁移的实施门均已打开。
2. **Structured 路径**：确定性解析 → 按源文档过滤 Facts → Decimal Calculation → 合法 Table fallback/澄清；测试 LLM 关闭路由不变、跨报告/实体/scope/期间约束、组合题不丢文本需求、数值载体及 calc 输入完整性。只使用工程可见样例，不在开发步骤打开 holdout 60 题。
3. **FTS + Lexical baseline**：按 ADR-0030 实际采纳的全局模型写唯一迁移。A 为 generated column + 版本化 IMMUTABLE 函数；B 为普通列 + 全写入路径维护，不按环境分叉。完成 §八干净/存量库与回退验证，存量数量由迁移前盘点产生。用冻结 train/dev 试点测 Narrative/Table baseline，不抢先调复杂权重。
4. **Vector 接线**：允许文档集与证据空间过滤、模型/覆盖校验、严格通道排名、受限会话与逐路缺额状态；真实验证过滤后排名和候选数量。
5. **RRF**：保留每路 rank/score、去重/并列排序、Top-100 及截断日志，做候选完整性回归；Lexical/Vector/Hybrid 正式消融须等完整 gold 冻结。
6. **Reranker**：同次 Top-10 排名与 Top-8 交付、期望条数/index 校验、失败降级、请求/重试预算；完成三层指标评测接口。
7. **Hydration**：Facts、Calc 输入、Table/Narrative 统一回原文，原文 quote 与多 locator 保真、source scope 复核、缺失/删除/hash 不一致受控失败；这是 `/retrieve` 正式开放的前提。
8. **Evidence Evaluation 与工程关闭检查**：四态/健康轴、组合需求、按评分路径校准、P2 已知冲突输入；完成适用单元/真库/迁移/API 故障质量门，状态最多为 Engineering Complete。
9. **200 条完整 gold 冻结后，在 train/dev 调参与消融**：完成基线、评分校准、penalty/召回数/扫描配置等候选选择和错误分析，再决定是否实验 Multi-hop。holdout 全程封存；有增益才保留复杂度。
10. **冻结正式候选后验收**：绑定 §二十一 manifest、baseline/消融/多跳对照矩阵、P2 前置、运行命令和预算，做不读 gold 的预检；记录消费后执行一次隔离批次并统一揭榜。通过全部适用门才关闭；失败保留快照，后续修复用 train/dev 或已消费回归，再按未见纪律冻结新候选/集合。

**标注线**按 §十七并行。标注滞后不阻止合理工程回归，但阻止系统性候选选择与 Acceptance；时间盒到点冻结工程范围，不自动扩展成长期 RAG 调优。

---

# 二十五、P3 明确不做的事情

为保证 1.5 周时间盒，以下全部范围外：

LLM Table Summary / HyDE / 复杂 Query Expansion / 多 Embedding Model / 独立 Vector DB / Retrieval Redis Cache / LangGraph Retrieval Workflow / 无限 Agentic Search / 复杂 Parent-Child Retrieval / 自动报告生成 / Prompt 大规模调优 / **narrative 语义冲突判定**（R-04，交 P5）。

不是永远不能做，而是必须回答："当前 Evaluation 表明它解决了什么失败模式？"回答不了，就不做。

---

# 二十六、最终版本的一句话定义

> **P3 构建一个结构化优先、口径约束感知、可显式降级的证据检索层：可由 Facts 或确定性计算回答的数值槽禁止由概率检索覆盖，解释/诊断问题可组合结构化数值与文本；任何数值答案只能由已提交事实、带输入来源的确定性计算或带完整口径与单元格坐标的表格证据承载；其余问题通过 Narrative/Table 双证据空间的词法与向量混合召回、RRF（Top-100 first-stage）与重排得到候选，再解析回稳定的原文坐标并进行充分性（四态）与结构化冲突判断，最终形成 EvidenceBundle。**

P3 的卖点不再是"我用了 BGE-M3、pgvector、RRF 和 Qwen Reranker"，而是：

> **"我设计了一套能区分确定性事实和概率性证据检索的 retrieval control plane，并用冻结评测证明它不会让 RAG 覆盖已经可信的财务事实。"**

---

# 附录 A：EvidenceBundle ADR-0029 起草清单（状态：已采纳 2026-10-04，正文以 [ADR-0029](../adr/0029-p3-evidence-bundle-contract.md) 为准）

**背景**：现有 ARCHITECTURE §7.2 的 EvidenceItem 为单 locator（`page_no/bbox/table_id/cell_ref`）+ 三态 sufficiency，无法表达行片跨多 cell/跨页、narrative 跨块；无法区分"证据不够""口径歧义""链路降级"；也缺少结构化冲突的判定边界。

**已拍板决策（2026-10-04，每条含理由与备选；完整文本以 [ADR-0029](../adr/0029-p3-evidence-bundle-contract.md) 为准）**：

| 决策 | 理由 | 备选方案（为什么没选） |
|---|---|---|
| EvidenceItem 支持多 locator（page+bbox / table+row+col / block span） | 行片跨 3 期 3 cell、bbox 各异；跨页表跨 page | 单 locator（P7 高亮时必须重改 schema，返工） |
| sufficiency 四态，新增 `ambiguous` | 三种不通过对应三种不同后续动作（重查 / 数据质量核查 / 澄清口径） | 归入 conflicting（后续动作混淆）；归入 insufficient（丢失"多候选"信息） |
| `retrieval_health` 与 `sufficiency` 两条正交状态轴 | 链路健康与证据充分性独立（degraded+sufficient 语义干净），合并会组合爆炸 | 单字段（无法表达"链路降级但证据够用"） |
| `value_source_tier`：`committed_fact / deterministic_calc / table_cell` | 数值载体不变量需要 P4/P5 可感知的质量分层 | 不分层（facts 与裸 cell 数值在 bundle 中不可区分） |
| typed Fact/Calc/Table/Narrative 数值槽与依赖、统一 scope / 原文 locator / 评分来源 | 避免合法类型承载错误来源、计算伪造源格或组合需求被短路 | 泛化无类型 item（下游仍需猜测数值来源和依赖） |
| conflicting 第一版收窄为结构化冲突（R-04） | P3 是 retrieval 不是 reasoning；语义矛盾判定需 LLM，引入非确定性且越界 P5 | narrative 语义冲突检测（非确定性、越界） |
| `has_header_path` 罚分在通道内排名生成前生效（configurable，Evaluation 后定值） | RRF 只消费排名，事后罚分破坏无标度性 | RRF 后罚分（引入第二套融合逻辑）；剔除（弃权可用候选） |
| `/retrieve` 响应走 ADR-0002 包络 + ADR-0006 分段错误码 + ADR-0013 超时 | 与全项目契约一致 | 自定义响应结构（游离于统一包络之外） |

**评测协议决策（随 Evaluation Schema 冻结，ADR-0029 引用其版本）**：按文档家族分 split、题目/gold 隔离、冻结实验矩阵后一次批次揭榜（§十七）；structured routing 无 LLM 依赖（§四）；证据组 Recall、MRR@10/nDCG@8、同次 Top-10 评测与 Top-8 交付及固定分母（§十二）；holdout 独立裁决口径与是否新增 Recall@8 阈值须在揭榜前拍板；penalty 先 neutral、dev 消融后决定（§十）；多跳在 40 条 Diagnostic 同集配对比较（§二十）。**FTS 全局环境策略**已由 [ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md) 于 2026-10-04 拍板：全项目方案 A（pg_jieba 为必需 DB 能力、CI/本地供给带 pg_jieba 的 PG 16 确定性镜像；禁止按环境混用持久化模型）。

**代价**：EvidenceItem 结构比 v1 复杂；评测覆盖判定函数需处理多 locator 匹配；conflicting 收窄后 P5 需自行承担语义冲突分析。

**触发重新评估的条件**：P7 高亮需求变化；出现第三种证据形态（如图表类证据）；四态在实测中仍迫使 P4 猜测后续动作；结构化冲突判定覆盖不了实际验收中出现的争议形态。

**采纳后动作（R-08，2026-10-04 拍板后执行）**：

1. 同步修订 **ARCHITECTURE**：§7.2 EvidenceItem/EvidenceBundle 示例（多 locator、四态、双状态轴）；BM25 → Lexical 表述；
2. 同步修订 **ROADMAP**：P3 任务中的 BM25 → Lexical、P1 FTS 环境回退旧表述（ADR-0030 后不再允许按环境回退）、`p3-retrieval-v1` 的 locator/指标/分母/holdout 规则与本方案一致；凡正式阈值变更只在采纳时同步，不在本轮评审擅改已采纳门槛；
3. 更新 `docs/implementation/README.md` 索引收录本方案与 ADR-0029/0030。
