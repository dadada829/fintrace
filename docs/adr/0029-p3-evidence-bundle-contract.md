# ADR-0029：P3 采用带类型、可追溯与双状态轴的 EvidenceBundle 契约

- **状态**：已采纳（2026-10-04 用户拍板，原文“待拍板事项”各项均已确认）
- **日期**：2026-10-04
- **关联阶段**：P3；P4/P5/P7 为下游消费者
- **依据**：[P3 实施方案 v1.3](../implementation/2026-10-04-p3-retrieval-plan.md) §三～五、§十～十八、§二十一～二十四及附录 A
- **关联决策**：[ADR-0002](0002-unified-response-envelope.md)、[ADR-0006](0006-segmented-error-codes.md)、[ADR-0013](0013-request-timeout-middleware.md)、[ADR-0027](0027-stage-acceptance-evidence-contract.md)、[ADR-0030](0030-p3-fts-environment-and-persistence.md)（已同日采纳）

本记录定义 P3 证据输出契约，已于 2026-10-04 拍板采纳。正式 EvidenceBundle 与 `/retrieve` API 的实施是采纳后动作（尚未完成），本文不声明实现完成、验证通过或 P3 验收关闭。文中起草期的“提议”措辞即拍板后的决策内容。FTS 的全局环境与持久化模型由 ADR-0030 单独决策（已采纳）。

## 背景

P3 是结构化优先的证据检索层：先查询 P2 已提交事实，必要时执行确定性计算，再检索 Table/Narrative 原文证据。其交付应回答“哪些证据支撑当前检索要求、源在哪里、还缺什么”，供 P4 安排下一步、P5 分析、P7 高亮原文使用。

现有 ARCHITECTURE §7.2 示例的单个 `page_no/bbox/table_id/cell_ref` 无法表达一行多个期间数值格、跨页表或跨块正文；三态充分性无法区分“证据缺少”与“口径有多个候选”。泛化的 item 也不能阻止正文数字覆盖可信事实、计算结果被伪装成源表单格，或把裸单元格值误当成 P2 已提交事实。

当前 Structured 路径中的 `StructuredOutcome/NumericSlot` 仅是中间类型，不等于本 ADR 所定义的正式 EvidenceBundle；本文不修改现有实现。

外部模型与检索通道可能失败，但仍留下足够的合法证据；正常完成检索也可能找不到证据。把链路健康与充分性合成一个字段会混淆两类情况。生产交付只取概率排名前 8 条，既有统计门使用前 10 条，也需要明确二者来自同次候选与评分过程。

## 决策

### 1. 以统一约束与当前意图的必需证据为 Bundle 的判断对象

提议以 `evidence-bundle-v1` 为初始契约标识，最终名称与精确 JSON 字段在采纳后的 schema/golden 中冻结；字段语义与本 ADR 保持一致。

| Bundle 字段 | 契约 |
|---|---|
| `schema_version`、`bundle_id` | 契约版本及本次证据包标识；响应 trace 使用 ADR-0002 信封的 `trace_id` |
| `query`、`intent` | 原查询与确定性控制面判定的意图；保留组合意图，不能因 Fact 命中将解释题改成直接数值题 |
| `constraints` | `allowed_doc_ids`、entity、metric、scope、period_type、period_start/end、currency 及解析来源；比较题分别保存两期约束 |
| `requirements` | 本意图需要的数值、计算输入、文本或表格支撑子需求及其缺口；充分性按全部必需子需求判断 |
| `items`、`answer_slots` | 带类型证据与答案数值槽的引用；槽只指向合法 Fact/Calc/Table 数值字段 |
| `sufficiency`、`retrieval_health` | 证据充分性四态与检索健康三态，按第 5 节组合表解释 |
| `reason_codes`、`gaps`、`warnings` | 可供机器消费的原因、未满足的子需求、质量或降级提示；不能仅用 message 文本表达 |
| `channel_diagnostics`、`ranking` | 每路实际状态、requested/returned、评分来源、截断/剔除数及排名引用 |
| `manifest_ref`、`evaluation_schema_ref` | 当前候选/配置/数据版本 manifest 及独立评测 schema 的版本与 hash；不得携带未见题目/gold 内容 |

请求必须给出文档范围：非空显式文档集合，或能确定性解析到有限文档集合的选择条件。遗漏范围、显式空数组或显式文档与 entity 不一致，提议按参数错误返回；不能默认全库。合法选择条件解析后没有可用文档，可返回 `normal + insufficient` 与 `no_documents`；API 边界在构造要求非空集合的 `QueryConstraints` 前短路返回空包，不调用结构化或检索通道，也不得放宽范围。财务身份缺失或歧义按充分性规则表达，不能把所有澄清需求改成参数格式错误。

Facts 必须经 `source_cell_id → table_cells → tables.doc_id` 过滤到同一允许集合后，再判断唯一性；不得先 `limit=1` 再过滤或猜口径。默认仅用未 superseded 事实。Calc 的全部输入、四路候选及 hydration 复核同一 entity/文档/财务范围；事实仅在范围外存在，在本请求中视为缺席。

### 2. EvidenceItem 使用 Fact / Calc / Table / Narrative 带类型联合

每条 item 使用 `source_type` 作为类型判别字段。公共信息包括 `evidence_id`、真实来源片段 `source_fragments`、版本、locator，以及适用的数值或评分字段。每个来源片段保存 `doc_id/document_hash/source_version/parser_version/locator_version/quote_normalization_version`、原文 `quote` 与 `locators[]`。Calc 可涉及多个文档，不能用一个虚构的单来源覆盖全部输入。

| `source_type` | 必须携带 | 答案数值资格与限制 |
|---|---|---|
| `fact` | `fact_id`、完整 identity、Decimal 数值字符串、unit/scale/currency、已提交事实版本与实际源格/已保留权威来源定位 | `value_source_tier=committed_fact`；必须确为 P2 已提交且来源有效的事实，不能只贴一个 fact 标签 |
| `calc` | formula/算子及版本、输入角色/顺序、`input_fact_ids`、全部输入 identity/数值/单位及来源 locator、输出 Decimal 字符串与单位 | `value_source_tier=deterministic_calc`；仅白名单确定性计算，输入必须是有效 Facts；输出没有单一源格，不伪造“计算值的原文格” |
| `table` | 表/行/列源坐标、行标签、期间列头、源格原文与口径；数值字段另绑定确切 `numeric_cell_locator` | 有完整数值口径且读取已解析 `table_cells.value_num` 时可用 `value_source_tier=table_cell`；intro 仅作上下文，没有答案数值槽 |
| `narrative` | 原文正文片段、稳定源区域与多 locator | 没有答案数值槽；原文数字可作为背景引用，不能作为答案数字或计算输入 |

财务数值全程使用 Decimal，JSON 使用十进制字符串；排名分数可用 float，但必须有限。缺失数值使用 `null`/明确缺口，不默认 0，不由 LLM 从 chunk 猜值、单位或币种。给任意 narrative 添加 cell 坐标仍不能使其成为合法数值载体：schema 类型、完整 identity、值、单位、真实源格与 quote 都必须一致。

`answer_slots` 的每个引用须同时约束 `source_type` 与 `value_source_tier`，只接受 `fact/committed_fact`、`calc/deterministic_calc`、`table/table_cell` 三种配对。`table_cell` 是证据层数值，不是已提交事实；P3 不补写或升级 P2 facts。tier 是来源类别，不承诺所有 Calc 或 Table 都充分：计算输入有效性、原文可定位与完整口径仍分别校验。

确定性计算复用 P2 Decimal、公式白名单与已验证输入规则。跨期算子另绑定两期顺序、期间长度可比性、scope/币种/单位一致性及零分母行为；P2 同期间公式与跨期算子分别验证。现有 P3 跨期中间结果仍需适配公式版本、输入角色与来源契约，不能以算子存在代替正式 Bundle 完整性。零分母、缺输入、期间不精确或不可比时不输出数值，给明确原因；输入歧义为 `ambiguous`，身份已定且输入存在已知互斥结构化值为 `conflicting`。舍入与输出量纲规则绑定版本。

直接 Fact/Calc 题成功后无需通过概率检索再次读数。解释/Diagnostic 题保留 Facts/Calc 与输入依赖，同时继续满足文本子需求；文本不得覆盖任何已确定的数值槽。身份歧义走澄清，不改走 RAG 猜数字；已知 metric 的 fact 缺席或未知 metric 可按方案走合法 Table fallback。未知算子不能自动降级为文本答数。LLM 仅作开放语言 query enrichment 与候选建议，经控制面复核，不改变确定性路由或显式约束。

### 3. 多 locator 承载原文位置，并在 hydration 时复核范围与保真

`locators[]` 允许一条 evidence 对应多个数值格、行/列表头、跨页区域或跨块正文。运行时 chunk/block ID 与 block span 可作为 hydration 辅助，但不能作为跨重建的唯一身份。quote 必须来自原 block/cell；section prefix、row_qi、检索模板和模型改写均不能伪装成原文。

| 来源 | 定位契约与边界 |
|---|---|
| Table | document hash + source table ordinal + 原始 row/col + cell 原文/归一化引文 hash；绑定 P1 解析与跨页合并版本，必要时附原页/bbox；数值格与其行标签/期间列头分别定位 |
| PDF Narrative | document hash + 1 起 page + 原文片段/归一化引文 hash + bbox；坐标系、页旋转与容差绑定 locator 版本，跨块/跨页使用多 locator |
| HTML Narrative | document hash + 可重放的 DOM/文本源锚点 + 原文片段/归一化引文 hash；`page_no/bbox=null`，不编页码；运行期 block order 不冒充源锚点 |
| Fact / Calc | Fact 的完整 identity 与真实来源 locator；Calc 保存全部输入 Fact 的来源，不把派生比率引用成源表单格 |

仅切片重建时，来源位置应能重放；不承诺表检测/合并器或解析器升级后 ordinal 仍不变。当前 HTML 正文源锚点仍是方案列明的前置缺口，需先验证原 HTML 到运行时 block 的可重放映射，再冻结对应 gold；本 ADR 不宣称现有模型已满足它。

Hydration 统一复核 Fact、Calc 全部输入与 Table/Narrative 的 source doc/hash/版本、允许范围及真实引用。源被删除、hash 不符、locator 缺失或重复引文无法消歧，标记 `hydration_failed` 与缺口；失败 item 不进入数值槽或最终交付。重复引文要结合页/源锚点与上下文确定唯一出处，不能任选第一处。

引文归一化规则版本化，允许明确定义的空白/字符等价处理，不删负号、小数点、百分号、括号或关键比较符。保留原文片段供复核，hash 不代替原文。覆盖判定函数及其 golden 属于独立 evaluation schema，本 ADR 仅要求各级候选与交付使用同一版本和规则。

### 4. 概率候选沿一条排名链产生，同次保留 Top-10、最多交付 Top-8

```text
允许范围内的 Narrative Lex/Vector + Table Lex/Vector
                         │
       去重：保留每路 score/rank 与 candidate key
                         │
             对全部去重候选计算 RRF
                         │
           RRF Top-100（first-stage ranking）
                         │
   同次 Rerank Top-10；故障使用原 RRF Top-10
                         │
      Hydration / scope / 来源校验与剔除留痕
                         │
           同一排名中最多 8 条概率证据交付

Facts / Calc / 必要输入依赖另存，不参与概率排名预算
```

Candidate key 至少包含 `doc_id/chunk_version/chunk_id`；通道内先去重，每路对同一候选最多贡献一次，跨路合并保留各路 score 与最终 rank。RRF 使用方案初始 `Σ 1/(60+rank_i)`、四路权重 1，rank 从 1 起，未出现通道贡献 0；通道内与融合并列均用固定 key 稳定排序。Vector 必须在进入 RRF 前按实际距离严格排序。召回数、后续参数选择与充分性评分校准均只依冻结 train/dev 决定并绑定配置版本。

RRF 对去重后的全候选评分后截为 Top-100，记录候选总数和截断数，保证 Reranker 输入不超过 100。候选足够时只做同一次 `top_n=10` 请求；返回数量必须等于 `min(top_n, candidate_count)`，输入索引唯一且不越界、分数有限，并保留 index → candidate key 映射。空候选跳过模型调用；缺条、重复、越界或格式错误按 `rerank_invalid_response` 回退原 RRF，不将缺条响应伪装成正常 Top-8。

Top-8 是概率支撑条目的上限，不是 Bundle 总 item 数；Fact/Calc 及必要输入依赖不裁剪。候选不足不造证据。交付取同次排名、经 hydration 后仍有效的前 8 条；若剔除失败条目而补足，仅沿同次已保留 Top-10 排名向后取，保持原始排名，记录剔除原因，不额外检索或另调模型补成绩。评测保存各阶段原始排名与最终交付集合，不能只保存成功 item。

每个检索 item 保留每路原始 score/rank、RRF score、可用时的 rerank score、实际 `scoring_source` 与 calibration/config 版本。正常 rerank、无 rerank 的 RRF、lexical-only、vector-only 等实际路径分别使用适用的评分校准；无适用校准时标 `score_uncalibrated`，充分性为 `insufficient`，不能套用其他模型阈值或把非空等同充分。Fact/Calc 的确定性充分性不依赖 rerank 分数。

Table 的 `has_header_path` 调整如启用，只能影响 RRF 前的通道内排名；首轮 neutral，不预设罚分数值或增益，dev 消融证明后再冻结。它不从 RRF 后改分，也不直接剔除仍可用的退化片。

### 5. 四态充分性与三态健康正交表达，完整组合有明确出口

`sufficiency` 评价当前检索要求，而不是证明业务结论为真：

- `sufficient`：身份/范围/来源有效，且全部必需子需求满足；概率证据还须适用评分路径已校准。
- `insufficient`：缺证据、输入缺失、不可计算或评分未校准；附缺口与原因。
- `ambiguous`：必需 identity/口径无法唯一确定，列可供澄清的候选，不擅自选数值。
- `conflicting`：已解析且可比较的同一身份存在已知互斥结构化值；不输出有争议的答案数值。

`ambiguous/conflicting` 可以列出带数值与真实来源的候选/冲突证据供澄清或核查，但对应的争议 `answer_slots` 不得选择并输出一个答案值；候选证据不是已经选定的答案。

判定优先级固定为：必需身份歧义 → `ambiguous`；身份已定的已知结构化冲突 → `conflicting`；其余按全部必需子需求是否满足判 `sufficient/insufficient`。不同子需求的原因不丢失，仍在 `gaps/reason_codes` 中分别保存。

`conflicting` 第一版限于 fact vs fact、fact vs table cell、fact vs P2 已持久化权威第二来源校验结果。先比较 entity、metric、scope、period_type、period_start/end、currency，再按 unit/scale 还原同量纲，用 P2 已验证且版本化的舍入容差规则。不同期间、重述/superseded 值、不同单位的等价值不能按原始数值不等判冲突；未解析单位/期间要表达歧义或缺口。P3 只读取 P2 保留的来源/校验状态，不重跑外部抓取、Fact Committer 或新建事实裁决器。Narrative 语义矛盾留给 P5。

`retrieval_health` 评价本意图实际需要的链路：`normal` 为适用链路正常完成；`degraded` 为故障/覆盖缺口导致受控降级但仍能完成合法证据响应；`failed` 为必需链路/来源校验无法完成且无合法替代，或发生不可降级契约错误。按设计不调用的不适用通道记 skipped，不令直接 Fact/Calc 请求因未调用模型自动 degraded。某一通道 failed 也不直接等于整个 Bundle failed；失败通道候选不进入充分性统计。

| 健康 × 充分性 | `sufficient` | `insufficient` | `conflicting` | `ambiguous` |
|---|---|---|---|---|
| `normal` | **合法成功响应**：全部必需证据满足 | **合法成功响应**：正常执行但有缺口，可为空包 | **合法成功响应**：可比较结构化值互斥，输出冲突证据与原因 | **合法成功响应**：口径多解，输出澄清候选与原因 |
| `degraded` | **合法成功响应**：降级路径已校准，范围/来源及全部子需求仍满足 | **合法成功响应**：合法剩余证据与明确故障/缺口，可为空包 | **合法成功响应**：冲突已可靠成立，同时其他通道降级；不得用故障候选证明冲突 | **合法成功响应**：歧义已可靠成立，同时其他通道降级；不得伪选候选 |
| `failed` | **非法组合**：必需链路无法完成且无替代，不能宣称充分 | **仅失败诊断**：统一错误响应，不交付成功 Bundle | **仅失败诊断**：已由可信结构化信息确定冲突，后续必需来源/链路失败；不交付成功 Bundle | **仅失败诊断**：已确定身份歧义，后续必需来源/链路失败；不交付成功 Bundle |

表中 12 格涵盖内部判断与失败诊断；只有 `normal/degraded` 下的有效 Bundle 走 HTTP 200 / OK。两轴独立表达信息，不表示所有笛卡尔组合都能成为成功响应。失败出口若尚不能可靠判定歧义/冲突，诊断以 `failed + insufficient` 表示，不从异常本身推导冲突。P4/P5 根据两轴与原因决定澄清、补查或数据核查；`degraded + sufficient` 不替下游承诺可以作出业务结论。

### 6. `/retrieve` 继承统一 HTTP 信封、错误码与请求总超时

成功处理的证据结果使用 HTTP 200、`code=OK`、`data=EvidenceBundle`；`insufficient/conflicting/ambiguous` 都是合法检索结果，不单凭充分性改为 HTTP 故障。`items=[]/answer_slots=[]` 允许用于正常无证据、未决身份等可解释结果，但必须给状态/原因，不能以空包掩盖全链路故障。

失败走 ADR-0002 统一 `{code,message,data,trace_id,details?}`。提议失败 `data=null`；需要保留的状态/通道/数量/原因诊断可放入 `details`，仅含安全诊断，不回显内部堆栈、凭据、原始供应商异常或可消费的答案数值槽。错误信封不是 EvidenceBundle 成功结果。已有合法部分证据可留在内部审计记录供追溯，不绕过失败出口作为成功答案交付。

| 条件 | 提议出口 |
|---|---|
| 参数格式、缺失/显式空文档范围、显式文档与 entity 不一致 | ADR-0006 参数类受控错误；复用适用的 `SYS_1001` / HTTP 422 |
| 正常检索无相关证据，或合法空范围解析结果 | HTTP 200 / OK，`normal + insufficient` 空包及原因 |
| 单路不可用但有合法替代；Rerank 超时/限流/无效响应 | HTTP 200 / OK，`degraded`，剩余证据按实际路径判充分性 |
| Embedding model/维度/预处理与所绑定索引契约不兼容 | `embedding_model_mismatch` 显式受控失败，不靠 Lexical 回退伪装兼容；复用现有 `EMBEDDING_ERROR` / `INF_2008` / HTTP 502、不可重试，或采纳后登记同语义专用码 |
| 全部本意图必需证据通道暂时不可用、无合法替代 | 适用的 unavailable 错误 / HTTP 503；`failed` 仅出现在错误诊断中。供应商响应/模型契约错误按现行 ErrorCode 的 502 等映射，不能一概改成 503 |
| Hydration 部分失败，但剩余证据可合法响应 | `degraded` 与 `hydration_failed`，剔除失效条目后重新判充分性 |
| 必需来源不可解析、hash/版本不兼容，且无合法替代 | 显式受控失败；采纳后登记适用的 DOC/SYS 代码与状态，不用 normal 空包代替来源错误 |
| 请求总 deadline 到期 | ADR-0013 `SYS_1010` / HTTP 504，统一信封；不另造 P3 超时状态码 |

HTTP 状态以现行 ErrorCode 映射为准：`EMBEDDING_UNAVAILABLE/INF_2007` 与 `RERANK_UNAVAILABLE/INF_2009` 为 503；`EMBEDDING_ERROR/INF_2008` 与 `RERANK_ERROR/INF_2010` 为 502，后两者 `retryable=False`。ADR-0006 历史文字中“INF 统一 503”的概括不覆盖当前这些细分映射。可选 Rerank 的无效响应允许退回 RRF 并保留 reason；不可降级的模型兼容错误仍显式失败。

Bundle 内的 `reason_codes` 是检索/缺口诊断词汇，失败信封 `code` 才是 ADR-0006 的 HTTP ErrorCode，两者不混用，不新增 RAG 错误码段。新增错误码在采纳后按 ADR-0006 同时登记枚举、默认文案、HTTP 映射与 `retryable`；本文不预占未核对的编号。契约错误与暂时不可用分开，失败/降级均进入 warnings/日志及 trace。原因码至少覆盖 `embedding_unavailable/embedding_model_mismatch/rerank_timeout/rerank_rate_limited/rerank_invalid_response/lexical_unavailable/candidate_shortfall/hydration_failed/score_uncalibrated`。

Embedding/Rerank 子预算包括重试和退避，受 ADR-0013 总 deadline 约束并预留 hydration/序列化时间；预算不足时跳过可选模型并明确降级。取消释放 HTTP/数据库资源。可降级 SQL 错误须用独立会话或顺序共享会话的保存点/回滚隔离，不能继续使用已 aborted 事务。ANN 缺额/向量未齐与“小语料合法耗尽”分别记录，后者不能仅因 returned < requested 自动宣布模型故障。

### 7. 统计评测协议留在独立 evaluation schema，本 ADR 不另立或改阈值

Bundle/排名产物引用独立 evaluation schema 的版本与 hash，后者冻结 `required_evidence_groups`、locator 覆盖函数、固定分母、MRR/nDCG 定义、切片、split/封存/一次批次揭榜、配置实验矩阵及正式裁决口径。Gold 的 locator 不绑定可重建 chunk UUID。

本 ADR 只钉住排名/交付关系与所需记录：RRF Top-100 用于 pre-rerank 覆盖；同次最终 Top-10 用于既有 Recall@10/MRR@10；Top-8 实际有效交付用于 Recall@8，并保留 nDCG@8、Table Recall@5 所需数据。失败、缺额和 hydration 剔除不能从原题分母消失，生产与评测不能使用不同候选、补检索或模型预算。

ADR-0027 和当前已采纳方案的统计门继续适用；本 ADR 不新增 Recall@8 阻断阈值、不替换 Recall@10 门、不冻结尚未测得的高相关阈值/penalty。是否新增 Recall@8 门、holdout 独立裁决细节与具体分配，在正式揭榜前随 evaluation schema 另行拍板。充分性评分校准只用冻结 train/dev，按实际评分路径绑定版本；holdout 题目/gold/逐题反馈继续隔离，本次起草不解封、不读取。

## 理由

带类型 item、数值槽与来源 tier 将“数值只能来自事实、确定性计算或真实源格”的约束变成可校验契约，同时保留 Table fallback 的合法性。Calc 显式依赖和组合子需求避免可信数字被 RAG 覆盖，也避免解释题仅因 Facts 非空便提前结束。

多 locator 与原文/版本绑定能表达真实的多格、跨页、跨块证据，让来源复核与 P7 高亮使用同一事实；把运行时切片身份与原文身份分开，才能在切片重建后追溯。四态区分补查、澄清和数据核查，双状态轴让“正常但没证据”和“降级但仍充分”可被下游明确处理。

同次 Top-100/Top-10/Top-8 防止评分与交付各走一套路径。独立 evaluation schema 承担统计定义与验收协议，使 API 输出契约稳定，不因调参或评测集版本变化重复改动。

## 备选方案

| 备选 | 为什么没选 |
|---|---|
| 无类型通用 item，任意文本/表格都可填 value | 下游仍须猜测事实质量与数值来源，无法阻止 narrative 数字充当答案或 Table 值冒充已提交 Fact |
| 单 locator 或仅 chunk/block UUID | 无法表达多个期间数值格与跨页/跨块；切片重建会使身份漂移，P7 与评测要再次改契约 |
| 三态充分性，将歧义并入 insufficient/conflicting | 澄清口径、补证据和数据核查混为一类，P4 被迫从文案推断下一步 |
| 单字段合并健康与充分性 | 无法直接表达 degraded+sufficient，组合枚举随故障形态增加，业务结果与技术失败相互污染 |
| 所有无证据统一 HTTP 错误；或所有技术失败统一 200 空包 | 前者把合法缺口当故障，后者掩盖全链路失败并失去重试与告警语义 |
| 任何降级均沿正常 rerank 阈值判断 | RRF/PG rank/Vector 距离不与 rerank 同标度，会把非空或高原始分数误判为充分 |
| 首版用 LLM 判断 narrative 语义冲突/产生答案数字 | 引入非确定性硬依赖，越过 P3 retrieval 边界；确定性数值与语义推理分别属于 P2/P5 |
| 先选 Top-8，评测另做 Top-10；或把 Facts/Calc 放进同一 Top-8 | 评测与交付不再同源，或概率裁剪丢失确定性输入；不能解释最终答案依据 |
| 在本 ADR 写死新的 Recall@8/相关性/penalty 阈值 | 未有冻结 dev 的依据，且统计门变更需独立评测契约与正式采纳；不能通过文档起草擅改已采纳标准 |

## 代价

Bundle 比现有示例复杂：联合类型、依赖、多个源片段、状态组合、评分与版本都需校验；消费者需要先检查状态/缺口，再读取数值槽，不能直接取第一条 value。多 locator 的覆盖函数和 hydration 要维护解析/归一化兼容性；HTML 源锚点仍需单独完成前置验证。

降级评分路径需要独立校准；无校准时诚实返回 insufficient 会减少表面上的“可回答”比例。失败出口不交付部分答案，保留来源失败的可观测性，同时要求内部审计记录支持定位。收窄结构化冲突使 P5 继续承担文本观点冲突分析。

## 触发重新评估的条件

- P7 高亮、图表类证据或新的来源形态无法用现有 source fragment/locator 表达。
- train/dev 实测中四态与原因仍不能让 P4 明确区分澄清、补查和数据核查，或组合需求优先级丢失关键信息。
- P2 新的权威校验/重述模型超出当前可比较结构化冲突边界，或 Calc 必须支持非 Fact 输入；后一项需重新审查数值来源不变量。
- 解析/跨页合并器升级导致 locator 兼容性失败，或供应商模型更新使已冻结评分校准失效。
- 生产预算需要改变概率交付条数或 rerank 最大输入；需连同同次排名记录与 evaluation schema 评估，不静默改变历史结果口径。

## 验证与采纳后动作

以下为采纳后的验证计划，本文没有执行这些业务测试或评测，也没有消费未见样本。

1. 冻结精确 schema、12 格组合表与响应 golden。覆盖各类型合法/非法数值槽、Decimal 字符串、Calc 全输入依赖、跨期不可比/零分母、显式空范围与候选澄清；非法结构必须真实失败。
2. 用工程可见的来源样例验证 Facts/Calc/Table/Narrative 同范围过滤与 hydration；覆盖跨文档/entity/scope、错误年份格、跨页/跨块、重复引文、源删除/hash 不符及切片重建。HTML 源锚点映射通过后才冻结对应 gold。
3. 验证直接数值与组合意图，LLM 关闭不改变结构化路由；Fact 命中不覆盖、不丢解释文本子需求；Table fallback 不写 P2 facts，计算不伪造原文单格。
4. 验证同次 Top-100/Top-10/Top-8、稳定并列与通道 rank 保留、候选缺额、空候选、Rerank 缺条/重复/越界/非有限分数、hydration 剔除与沿同次排名补足。验证失败条目和请求保留在评测固定分母。
5. 故障注入验证各模型/FTS 不可用、模型不兼容、未校准评分、SQL 隔离、子预算/取消/总 deadline；核对 200 合法空包与 422/502/503/504/其他受控来源失败的信封、trace、原因与 retryable。健康 failed 不得作为成功 Bundle，failed+sufficient 必须被拦截。
6. 采纳后同步 ARCHITECTURE §7.2 的带类型、多 locator、四态与双轴示例，以及 ROADMAP 的 Lexical 表述/同源排名记录；新增或改变统计门只随独立 evaluation schema 正式拍板同步，不在本次起草阶段改阈值。更新 ADR/implementation 索引并登记相关错误码。
7. 正式 schema/API 实现与工程验证完成后，状态最多按实际证据标 Engineering Complete；Acceptance 另按 ADR-0027 与冻结 evaluation schema，在同一候选/配置/数据/环境及 P2 前置关闭后裁决，不能以本文或工程测试代替正式验收。

## 已确认事项（2026-10-04 拍板）

上文第 1～6 节决策整体采纳。同时确认：`failed` 只出现在失败诊断、`failed+sufficient` 非法；请求文档范围必填且显式空范围为参数错误；交付仅沿已保留同次 Top-10 补足有效前 8；模型不兼容为不可重试的受控契约失败，不作 unavailable 降级。

精确字段/错误码编号与 HTML 锚点实现仍在采纳后冻结；评分阈值、penalty、gold/split/覆盖函数版本、holdout 独立裁决及是否新增 Recall@8 门由独立 evaluation schema 另行确认（见 §7 与“验证与采纳后动作”）。
