# P3 词法排序 A/B 评测计划（2026-10-05，审查修订稿）

> 状态：**计划已优化，待 Phase A 契约落盘与冻结；尚未执行正式 A/B。**
> 范围：保持候选生成规则不变，比较 `ts_rank`（lexical-v1）与
> `BM25-tsvector-v1`（lexical-v2），验证收益能否传到最终证据交付。
> 上游：[P3 实施方案 v1.3](./2026-10-04-p3-retrieval-plan.md)、
> [ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)、
> [ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)。
> 当前代码：[Lexical](../../backend/app/rag/lexical.py)、
> [fan-out](../../backend/app/rag/fanout.py)、[Hydration](../../backend/app/rag/hydration.py)。
> 本轮依据：[计划审查记录](../review/2026-10-05-p3-lexical-ab-plan-review.md)；
> [原稿快照](../review/2026-10-05-p3-lexical-ab-plan-review-evidence/original-plan.md)保留不改。

原稿称 Protocol v1.1 已在评审对话中冻结，但仓库尚无该正文或可核验的冻结记录，
也无 `docs/evaluation/p3/` 目录。Task 0 应先归档原协议及来源，再形成有变更记录的
新协议；本次修订不替代原协议、不声称新增门槛已被采纳。下文“冻结”均是执行前要求。

## 一、实验问题与边界

PostgreSQL 原生 FTS 的 `@@` 负责匹配过滤，`ts_rank` 与 `ORDER BY` 负责排序；
本轮只替换后者。[官方排名说明](https://www.postgresql.org/docs/16/textsearch-controls.html#TEXTSEARCH-RANKING)
不提供现成的 BM25 接口，因此本计划在现有 `content_tsv` 上计算实验评分。

待验证的假设：IDF 和长度归一化可能改善年报中的模板句与稀有术语排序；RRF、向量与
reranker 可能削弱或保留该收益。是否有益由分层配对结果决定，不能提前写成结论。

| 方案 | 本轮处理 | 理由与代价 |
|---|---|---|
| 保持 ts_rank | 正式 baseline，也允许最终胜出 | 改动最少；是否存在排序瓶颈需测量 |
| 在现有 tsvector 上算 BM25 | 候选方案，待契约冻结 | 保持词项来源一致；需维护统计、SQL 性能与表示损失说明 |
| 引入 BM25 扩展/更换引擎 | 另立实验 | 核验具体扩展的 tokenizer/index；不能同时变更候选生成与排序来解释本轮收益 |
| OR、别名或 query expansion | candidate-v2，另立实验 | 会改变匹配集合；只在 ceiling 归因后评估 |

`candidate-v1/v2` 与 `lexical-v1/v2` 分别表示候选生成与排序版本。
field-aware retrieval 后置，须另行登记字段、通道数、RRF 权重与对照矩阵。

## 二、Gold、split 与证据覆盖契约

### 2.1 200 条 Gold 的类型和评价对象

沿用上游固定类型，不能把 200 条全部当作 BM25 的有效样本量：

| 类型 | 数量 | 评价用途 |
|---|---:|---|
| Structured Fact/Compute | 60 | 路由、完整金融 identity、Decimal 数值、公式和来源 |
| Table Single-hop | 50 | Table 召回与交付 |
| Narrative Single-hop | 50 | Narrative 召回与交付 |
| Diagnostic | 40 | 复合、跨表等诊断；按实际必需需求登记适用指标 |

BM25 的配对集合只含具有非空 retrieval evidence groups 的题；Structured 题另报，
Composite 必须同时验证 structured 与 retrieval 子需求。`CONFLICTING` 是
`Sufficiency` 的状态，不是 route；route 按当前枚举登记，充分性单独标注。

### 2.2 先按文档家族隔离，再生成题

1. 盘点来源、许可、市场/语言和 P1/P2/工程期暴露历史。先将同报告 HTML/PDF、镜像、
   扫描版、重述版及跨文档题所需的关联报告归入同一文档家族。
2. **先分文档，再出题和标注**。文档级 Holdout ≥20%；已用于调参、错误分析或指南
   试点的报告不能充当未见 Holdout。另审计近重复 query family 不跨 split。
3. Train/Dev/Holdout **100/60/40 是目标配额**，须在实际家族盘点后确认可行性；
   家族隔离优先，不能为凑数量拆组。若约束形成过大的关联组，补语料或重拟配额，
   在任何正式调参前冻结；总量及四类题数仍沿用上游 200 条要求。
4. `split-v1.json` 登记文档家族、query family、gold_id、seed 与稳定 split。
   输出两类 family 交集审计、各类/市场/语言/space 分母；Dev 与 Holdout 必须有
   上游要求的覆盖，空切片不是通过。实际 Retrieval Dev/Holdout 题数单独记为
   `R_dev/R_holdout`，不能用 60/40 代替。
5. Train/Dev 的 50 条指南试点完成后，由独立入口制作和复核 Holdout；其题目、标签、
   逐题反馈和未见正文均隔离。公开 roster、hash 与暴露记录，不公开工程可读 Gold。

### 2.3 稳定身份与覆盖函数

Gold 身份与当前数据库 binding 分离；`current_chunk_ids/current_fact_ids/current_cell_ids`
可迁移，不能当永久身份。使用统一的 `covers(candidate, evidence_group)`：

- Narrative：文档 hash + 稳定源 locator + 规范化引用的范围/内容证明。合法 chunk
  **覆盖该引用即可**，不要求整个 chunk 的 quote hash 等于 Gold 子片段 hash。
- Table：文档 hash + 表定位 + 目标 cell 坐标/语义列身份 + quote hash，并登记必需的
  row label、期间等上下文。row chunk 经来源定位证明覆盖目标 cell **及上下文**时可
  命中；不能仅因同 row、同数值或 intro 重复就算命中。`row_idx ±1` 不自动容忍。
- Fact：完整 entity/metric/period/scope/currency/unit/scale/authority identity、值及
  source-cell 证明；匹配源格不能代替身份核验。
- Calc：公式版本、具名且有角色/顺序的全部输入 identity 与来源、输出值和单位；
  不把派生结果伪造成一个源 cell。

组内显式登记的等价出处是 OR；独立 required groups 是 AND。表格覆盖规则不要求把
每个运行时 row chunk 预先抄入等价组，但必须有可重放的 locator 覆盖证明。
跨阶段 L0～L4 复用同一覆盖函数、去重规则与固定 Gold 分母。

引用归一化复用 `hydration.normalize_quote`，版本为 **`quote-norm-v1`**，由
`ingest.normalize_text` 的字符映射和空白处理定义；当前未做 Unicode NFC。
文档名可用 `quote-normalization-v1.md`，正文须写明真实实现版本、代码 hash 与 golden。
若未来加入 NFC，须单独升版本、迁移 Gold 与运行时并重建基线，不能只改 evaluator。

### 2.4 分阶段 schema 与错标处理

`gold-v1.schema` 通过 `annotation_stage` 区分：

- `retrieval_ready`：身份、query、scope、intent/route、requirements、evidence groups、
  locator、quote/hash、binding、split 和 slice 必填；仅用于 ceiling/排名。
- `acceptance_ready`：再补齐 answer slots、expected sufficiency、Calc inputs 等类型
  必需字段；Calibration 与正式验收必须全部达到此阶段。

所有 filter miss 在 Train/Dev 由来源审查复核，裁决者不看 A/B 排名与候选标识；
歧义样本双人裁决并保留字段差异和依据。确认 `gold_labeling_error` 后升 Gold 版本，
保留原分母/旧结果，两个 arm 在同一修订版完整重跑。纯来源纠错保留 split；如果改变
问题语义、query family 或文档归属，须重新检查隔离及 Dev 资格，不能借纠错继续调参。

Holdout 开封后错标使该批次 `Evaluation Invalid`；保留消费记录，不回滚为“未见”。
后续验收使用新 sealed 集。歧义、无证据、缺事实、未知指标、零分母、单位不明、
跨期不可比等**负例控制集单独冻结**，不得把删掉的失败题搬过去以改善 200 条分数。

## 三、rank-only 的变量控制与复现

### 3.1 正式 baseline 的实际预算

当前 `fanout.DEFAULT_LIMITS` 为下表；单独调用 lexical 函数的默认 40 不是全链路预算。

| 通道 | 冻结起点 |
|---|---:|
| Narrative Lexical | 40 |
| Table Lexical | 30 |
| Narrative Vector | 40 |
| Table Vector | 30 |
| RRF | k=60，Top100 |
| Rerank / Hydration | 同次 rerank Top10；effective_top≤10，交付 Top8 |

正式 A/B 两边使用同一预算；Table Recall@40 若额外测量，只是离线诊断，不能把扩出的
10 条注入 B 的正式 RRF。更改预算须另立候选版本、重跑 A/B，不能仍称只换 ranker。

固定的是 **`@@` 与 scope/space 过滤后的、LIMIT 前匹配关系**；两个 ranker 各自
对该关系评分、排序后取 Top-K，Top-K 成员允许不同。禁止先取 ts_rank Top-K 再重排，
也禁止用统计 JOIN 丢掉原本匹配的 chunk。每路固定 `score DESC, chunk_id ASC`。

同时固定 pg_jieba/词典、数字归一化、query 构造、source/parser/chunker、向量与 ANN
配置、RRF、reranker、hydration、覆盖函数；纯标点/空 query 沿用当前合法空结果。

### 3.2 快照、缓存与 fingerprint

拆分并绑定不可变 artifact：`corpus_fingerprint`、`gold/split/match/quote` hash、
`stats_reference_fingerprint`、arm config、模型/环境、evaluator 和 calibration hash。
语料 fingerprint 不混入 ranker 参数或生成时间，以免同一语料产生不同版本。

语料 hash 输入采用 canonical serialization 与稳定排序，至少包含每文档源字节 hash、
每 chunk 的 id/类型/来源范围/text hash/**已存 content_tsv hash**、绑定 locator、
source-anchor、parser/chunker/normalizer 版本、实际 FTS 表达式/函数/词典和镜像 digest。
数量是校验摘要，不足以代替逐条内容 hash；`generated_at` 仅是非 hash 元数据。
向量、Facts/P2 候选、代码 commit + dirty patch 和依赖环境另存不可变快照并纳入 run manifest。

guard 必须检查**实际使用的数据**与 artifact，而非仅重读 manifest 文件：在冻结的
只读快照/隔离库中核验，跨 builder/评测保持一致 snapshot；运行中发现漂移直接
`Evaluation Invalid`，不产出可晋升结果。反向探针须证明“只改一条文本/tsvector，
文档数与 chunk 数不变”仍能被阻断；所有正式入口强制使用 guard 创建的 validated context。

质量回放时向量候选按 query+scope+模型+索引/扫描配置+corpus hash 缓存并共用。
rerank 的 RRF 输入可能不同：按**每个 arm 的完整、有序输入文本与 query、模型配置**
建缓存键，禁止把 baseline 的 Top10 或评分直接套给 BM25 新候选。
两边正常链路使用相同 reranker；降级结果单列，不能与正常结果拼分。

## 四、BM25-tsvector-v1 的实现契约（Phase C 才实施）

### 4.1 统计范围与 SQL 路径

document = chunk；Narrative corpus = `text`，Table corpus = `row + intro`，与
`EvidenceSpace.chunk_types` 一致，分开统计 N/avgdl/df、拟合 k1/b。

**默认采用归纳式验收**：N/df/avgdl 只来自冻结的 Train/Dev 文档参考语料，不读取
Holdout 正文来构建统计。允许 scope 与统计参考范围分别登记：请求匹配仍严格限于
`allowed_doc_ids`；参考统计不随 query scope 重算。隔离验收器仅为 Holdout chunk
读取已存 tsvector 的局部 TF/dl，不更新 N/df/avgdl；未见词 df=0。
若采用含未见正文的全库统计，必须另行登记为 transductive 条件，不声称未见归纳验收。

统计结构至少包括：

- `bm25_space_stats(space, reference_version, N, avgdl)`；
- `bm25_term_stats(space, reference_version, lexeme, df)`；
- `bm25_chunk_stats(space, corpus_version, chunk_id, dl, content_tsv_hash)`，以及可在
  SQL 中取得匹配词 TF 的位置展开或物化结构。表/函数迁移、索引与成本在 Phase C 设计。

```text
scope + space + 原 tsquery + @@
             ↓（完整匹配关系，尚未 LIMIT）
关联同版本 dl/TF 和固定参考 N/avgdl/df
             ↓
SQL 评分 → ORDER BY score DESC, chunk_id ASC → LIMIT（Narrative 40 / Table 30）
```

stats builder 只展开既有 `content_tsv`，禁止再次 `to_tsvector` 或应用侧分词；
缺 chunk stats/版本错误必须显式失败，不能 INNER JOIN 后静默删候选；df 缺失只在
明确 OOV 情况按 0 处理。禁止把完整匹配集合拉到应用层排序。

### 4.2 冻结公式与表示限制

本修订提议的首轮公式如下，Task 0 冻结后才建 stats/实现/调参；实验期不得改式：

```text
Q = 原参数化 tsquery 的不同正向 lexeme（重复 query term 不额外加权）
tf(t,d) = 已存 tsvector 中该 lexeme 的 distinct positions 数
dl(d) = 全部 lexeme 的 tf 之和
df(t) = 参考语料内含 t 的不同 chunk 数；N = 该 space 的参考 chunk 总数
avgdl = sum(dl) / N
idf(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
score(d,Q) = sum[t in Q] idf(t) * tf(t,d)*(k1+1)
                         / (tf(t,d) + k1*(1-b+b*dl(d)/avgdl))
```

Q 从同一 DB tsquery 语义取得，提供引号/标点/数字 golden；不能重新分词，或用简单
字符串拆分猜 lexeme。空 tsvector 的 chunk 仍按冻结语料规则计入 N、dl=0；
N=0/avgdl=0 或 tf/df 异常时 BM25 不具备适用条件，不能制造分母或假分。
排序浮点评分须有限；金融值和计算继续使用 Decimal。

该实验比较的是**已存 FTS 表示上的 BM25**，不等价于原文真实词频 BM25：现有数字
辅助流使用 `DISTINCT`，positions 也有容量限制。Task 0 须明确采纳这一表示假设，
否则暂停 lexical-v2，不得用重新分词“补齐 TF”同时宣称 rank-only。

| 启用 stats 前的 probe | 处理 |
|---|---|
| 非空 lexeme 没有 positions（如 strip） | TF 无法按契约定义，阻断；合法空向量单列 |
| 每 lexeme positions 达 256 | 报受影响 chunk/词项数量、占比与切片；不得称原文 TF 完整 |
| position=16383 | 可能发生 clamp/去重，需同样报告；不得断言通常无害 |
| 向量接近 1MB、超长 lexeme、写入 NOTICE/错误 | 记录大小/导入异常与源覆盖；不能仅检查已存成功行后宣称无丢词 |
| numeric DISTINCT、流拼接与重复位置 | 固定当前表示及缺陷说明，不在 B 中单独修复 |
| stats stream identity | content_tsv hash、TF/dl/DF golden 与源快照一致，否则阻断 |

容量信号不能单凭当前向量反推出所有原始丢失量；需登记可观测范围与未知范围。
可观测的 capped 表示损失须在 Dev 前按固定政策记录并单列分析，未知的来源/统计损坏
阻断评测，不得删除受影响题或 chunk 以“通过”。
PostgreSQL 明确限制每 lexeme 最多 256 个位置，并将超过 16383 的位置压到 16383，
同词重复位置去重；这会改变 position-count TF。
[类型说明](https://www.postgresql.org/docs/16/datatype-textsearch.html#DATATYPE-TSVECTOR)、
[FTS 限制](https://www.postgresql.org/docs/16/textsearch-limitations.html)。

实验元数据与 calibration 的 config_ref 须绑定 ranker/stats/参数 fingerprint；
不能把 BM25 标成旧 ts_rank 来源，也不能仅按 `scoring_path=lexical` 复用旧阈值。

## 五、指标与裁决规则（看 Dev 前登记）

### 5.1 同一覆盖函数的指标阶梯

`Recall_q@K = 命中 required groups / required groups 总数`，正式 Recall 为固定题集
逐题宏平均；`Complete_q@K` 是全部必需组命中的二元值。任一阶段故障、缺额、缺来源
都留在原分母；hydration 失败不能算交付命中。无 retrieval 需求/合法无证据题按预登记
适用性报告，不临时从失败分母删除。

| 层级 | 指标与实际预算 |
|---|---|
| L0 Filter Ceiling | 不加 rank LIMIT 的 Evidence Recall 与 Complete；Narrative/Table/Overall 分列 |
| L1 Lexical | Narrative Recall/MRR@40，Table Recall/MRR@30；两路预算内并集的 query Complete |
| L2 Primary | **RRF Complete@100**，另报 Evidence Recall@100 |
| L3 Rerank | 同次 Top10 的 Recall/MRR@10、Table Recall@5、nDCG@8 |
| L4 Final | hydration 后交付 Recall@8 / Complete@8 |

MRR 沿用上游“首次命中完整证据组”的 rank；复合题另报全部组覆盖和完成位置，不能用
第一组命中代替完整支撑。nDCG 的相关等级、gain、理想序和等价/重复证据去重先冻结。
若要变更 Primary，另升协议版本，不能看结果后从 Complete 切到更好看的 Recall。

每个二元指标报 both hit / A only / B only / both miss、`net=B_only-A_only` 与实际题数；
不能把分数型 Recall/MRR/nDCG 放进二元胜负表。二元配对可报 exact McNemar，分数型
报 paired bootstrap/permutation；置信区间按文档/关联 query family 组采样，报告组数
和小样本限制。显著性是附加证据，不代替预登记的业务门。

### 5.2 Ceiling 与 Dev 晋升（本修订提议，Task 0 冻结）

Ceiling 只用 Train/Dev；Narrative/Table 各自 Evidence Recall **及 Complete ≥95%**，
分 split 报实际分母。空切片/错标未裁决/过期 binding 未迁移均不通过。失败时暂停本轮
排名晋升，另开 candidate-v2；允许保留失败快照，不能用 BM25 掩盖 filter miss。

BM25 作为 Dev winner 进入正式验收，须同时满足下表；主比较使用同一 `R_dev`，
各切片保留自己的固定子集分母，不能把一题在两路的命中重复计成两题：

| Gate | 可执行判定 |
|---|---|
| A：词法收益 | L1 预算内并集的 Complete 配对净胜 ≥3 题（保留原稿最低收益要求） |
| B：端到端传导 | Primary Complete@100 配对净胜 ≥1 题；只在词法层胜出但未传导，标为实验收益，不晋升 |
| C：最终交付 | L4 Complete 净胜 ≥0，Recall@8 宏平均不下降；hydrate 严重来源/范围/数值错误为 0 |
| D：切片 | Narrative/Table/Composite 及预登记主要市场/语言的适用集合 Complete 净降均不得 >1 题，任一退步均审计；不允许事后豁免或空切片通过 |
| E：性能 | 同环境三轮同负载比较；lexical 与 whole-retrieval p95 比值均 ≤1.20，另须满足预登记的绝对预算和错误/降级上限；缺预算配置不得正式裁决 |
| F：完整性 | 同版本数据/配置/来源、scope、完整金融 identity、数值载体与 Calc inputs 不变量通过；严重违规为 0 |

MIN_NET_WIN=3 是预注册题数要求，不是由 200 或 Dev60 自动换算的“比例规则”。
本稿增加 Primary 正收益条件；上游性能约束继续沿用无解释 >20% 退化阻断。
正式 protocol 必须将 gate 的指标、分母、绝对预算、错误上限和判定写成机器可读配置，
缺字段为 `Protocol Incomplete`；不得以“人工认为可接受”补 gate。

质量与性能分开运行：缓存回放用于复现质量，非缓存延迟另测，固定环境、cold/warm、
并发、随机 A/B 顺序、超时与样本数。失败/降级保留在性能分母；另报 p50/p95/p99、
stats 构建成本与存储。重复压测不增加 Gold 题数；小样本 p99 标为探索值。

Dev 只对 Train 已选定的一个 BM25 配置做正式选择。Dev 失败后不读取 Holdout 来救
候选；若反复依据 Dev 错误换参数/公式/候选规则，须登记 Dev 已被用于调参，并另备
新的独立选择集。BM25 被拒不妨碍 baseline 的绝对 P3 验收，但 baseline 也须先通过
自身适用的 Dev 准备门；若无合格配置，则停止正式验收。

## 六、Phase A — 基础设施与前置检查（Task 0～7）

Phase A 只建立评测契约与工具，不实现正式 BM25、不调 k1/b、不访问 Holdout。

| Task | 产出 | Definition of Done |
|---|---|---|
| 0：协议归档/修订与预检 | 原 v1.1 来源/冻结记录、修订协议及 gate 配置 | 不覆写历史；新版本明确本稿差异、采纳记录；预算/分母/判定无空项；核验 DB/模型/来源前置 |
| 1：Gold schema/validator | gold-v1.schema.json、p3_validate_gold.py | 区分 retrieval_ready/acceptance_ready；类型必需字段、负例控制、family/split 可验证 |
| 2：Evidence match | evidence-match-v1.md、覆盖函数 golden | 子引用覆盖、cell+上下文、Fact 完整 identity、Calc 全输入、去重/迁移/错标裁决规则明确 |
| 3：Quote contract | quote-normalization-v1.md | 复用真实 quote-norm-v1 与 golden；不新增 NFC，版本/hash 可复现 |
| 4：Document-first split/seal | p3_split_gold.py、split-v1.json/md、访问/消费流程 | 文档与 query family 交集为空；每类/主要市场语言覆盖；工程方不能读取 Holdout 题目/标签/正文 |
| 5：Corpus manifest | schema、p3_build_corpus_manifest.py、版本化快照 | canonical hash 不含时间戳；逐条内容/来源/FTS 绑定；参考统计与评测语料范围区分 |
| 6：Shared guard | p3_corpus_guard.py、validated context、负向探针 | 实际只读快照校验；所有正式入口强制 guard；同数量内容变化可触发拒绝 |
| 7：Candidate ceiling | p3_filter_ceiling.py、ceiling report | 复用线上 scope/space/tsquery；逐组/合法成员 EXISTS，无 rank LIMIT；binding 有效；固定分母和 miss taxonomy |

环境 DoD：冻结评测库具备 `content_tsv` generated column + GIN、FTS 函数/词典、
HTML source_anchor、对应 migration 和模型覆盖；缺能力显式阻断。2026-10-05 的只读
检查显示**当前共享开发库仍缺 content_tsv/source_anchor**，不能直接用它跑正式 ceiling。
此项是后续准备依赖，本次文档审查未迁移共享库。

P2 已正式退出，依据 [v5 首次正式验收](../reviews/2026-10-04-p2-core-v5-first-run.md)
及提交 `66537ed`。此前 hash 回归失败是冻结前 4 条消费记录与验收后合法追加的第 5 条
直接比较导致，不能据此撤销 P2 关闭状态。既有 `consumption-at-freeze.json` 字节与
audit 期望 hash 完全一致；回归应校验该冻结快照、当前日志摘要链及不可改写的历史前缀，
不得覆写旧 audit hash 或重置消费历史。P3 run manifest 继续绑定明确的 P2 候选/来源
快照与正式退出证据，不把后续可追加 ledger 的整文件 hash 当成永久静态输入。

Phase A Exit：协议/七类工具与契约、实际环境快照、负例、split/隔离/访问日志准备齐全；
Gold 标注未齐不声称进入正式 A/B。工具调试只用公开 Train/Dev，保持未见集密封。

## 七、Phase B — 标注、冻结与 Ceiling

```text
B1 先冻结文档家族 split、来源/暴露记录与隔离权限
B2 Train/Dev 50 条指南试点 → 指南冻结 → 独立制作/封存 Holdout
B3 铺开其余标注；Retrieval 与 Structured 并行，统一 staged schema 校验
B4 200 条正式 Gold 与 query family 审计完成；保留实际 split 分母
B5 冻结 corpus/参考统计语料/向量缓存/线上 baseline 配置
B6 仅 Train/Dev 跑 ceiling；来源盲审全部 miss，迁移失效 binding
B7 纠错升版本，两 arm/全部相关指标重跑；冻结 ceiling 报告
B8 95% ceiling gate PASS → Phase C；FAIL → 暂停 ranking 晋升，另立 candidate-v2
```

EXISTS 应按覆盖函数为每组枚举可证明的合法来源，避免全量物化高频词的大匹配关系；
同一目标 cell 缺期间/标签上下文的 row 不算 hit。全部 Gold 与标签冻结后才做正式
候选选择；`retrieval_ready` 可先支持 ceiling，但不替代正式 acceptance schema。

## 八、Phase C — Train 拟合与候选冻结

```text
C1 按 Task 0 已冻结的公式/表示/统计范围，跑完整性 probe；未过不建 stats
C2 建参考 N/df/avgdl 与局部 TF/dl 结构；hash/版本一致性校验
C3 实现 SQL 排序与参数化查询，证明匹配关系/预算/严格序不变
C4 接通 ranker 元数据、实际评分路径与 calibration config 版本绑定
C5 只在 Train 试预登记网格：
   Narrative k1={0.8,1.2,1.6,2.0}, b={0.4,0.6,0.75,0.9}
   Table     k1={0.6,1.0,1.4},     b={0,0.25,0.5}
C6 分 space 用 Train 的 Complete@预算 → Recall@预算 → MRR@预算择优；
   同分按预登记的参数顺序裁决，不看 Dev 选择组合
C7 冻结唯一 lexical-v2（stats/ref/公式/两个 space 参数）和全链路配置
```

Train 结果保留所有试验与失败；两个空间独立择优是本轮预注册方法，不声称它等价于
联合 RRF 最优。若要联合搜索，须在访问 Dev 前另行登记组合网格和选择目标。

## 九、Phase D — Dev 的一次完整配对判定

```text
Narrative/Table Lexical ─┐
                        ├→ RRF Top100 → Rerank Top10 → Hydration → Top8
Narrative/Table Vector ──┘                                   ↓
                             同版本 Evidence 覆盖 + 数值/来源不变量
```

fan-out 并发执行词法与向量，不是 Lexical → Vector 串行链。
同一批 Dev 题跑 A/B 的 L0～L4、切片、降级、hydration 六类失败/refill 与性能，
执行 §5.2 全部 gates 后才定 winner。不能先只按词法宣布 winner，再补端到端验证。

Dev report 区分：BM25 满足全部门；仅有词法收益；无收益/被拒；基线也未达准备门。
后两类不把 BM25 标为正式升级；所有 manifest、逐题配对与 error ledger 保留。

## 十、Phase E — Calibration 与一次密封验收批次

1. winner/公式/参数冻结且 acceptance_ready 标签齐全后，默认在 Train 拟合各实际
   scoring path 的 calibration、Dev 验证；拟合方式/目标和负例分母在 Task 0 登记。
   raw Recall/Complete 排名比较不依赖充分性阈值，EvidenceBundle 的充分性验收则须
   使用合法校准。正常 rerank、RRF 降级、lexical-only/vector-only 分开，绑定 arm 配置。
2. **同时准备 baseline 与 winner 的合法校准和完整配置**，不拿旧 ts_rank 阈值套 BM25；
   同为 baseline 时只登记一个配置。冻结 code/config/evaluator/corpus/cache/calibration
   与全部正式对照矩阵；本实验 A/B 不替代上游要求的适用消融/负例/故障验收。
3. 预检通过后，独立 runner 在**首次读取题目/正文/Gold 前**记录不可逆消费事件；一次
   正式批次执行 baseline + winner 及预登记的适用对照，结束后统一揭榜，不逐 arm
   开放错误。执行失败也保留已消费状态；预检失败且未读取数据才可不消费。
4. Holdout 同时报绝对指标与配对差异；BM25 相对 baseline 的 Primary/最终 Complete
   和 Recall 不回归、切片/性能/严重错误 gates 通过且收益方向未反转，才允许推荐晋升。
   样本不足时报告证据局限，不从 Holdout 错误继续调参；失败候选保持 rejected。
   保留 baseline 也可以完成有效的词法实验。
   Holdout 不重新选 winner：若 Dev 已选 BM25 而正式验收失败，不根据揭榜结果把
   baseline 改称新 winner。只有 Dev 已冻结 baseline 为验收配置时，才能按其独立
   绝对门裁决 P3；后续换候选验收须使用新 sealed 集。
5. 按上游验收矩阵判断 P3 Acceptance。P2 已正式退出，P3 仍须绑定其正式候选/来源
   与退出证据；P3 的 Gold/校准/密封验收等正式门未完成，状态保持
   **Acceptance Incomplete**，不能将“Holdout 没比 A 差”当成 P3 通过。

上游绝对门完整沿用，正式报告整体与 train/dev/holdout 分列：

| Gate | 已采纳要求 |
|---|---|
| 集合/隔离 | 200 条类型完整；文档级 Holdout ≥20%；每类/主要市场语言覆盖；一次批次揭榜 |
| Structured | Routing ≥98%（60 条至少 59/60，LLM 关闭不变）；全分母 identity/数值 exact/输入来源另报 |
| 数值载体 | Structured 违规 0；合法 fact/calc/cell-locator 载体 100% |
| Single-hop | 100 条宏平均 Recall@10 ≥90%，MRR@10 ≥0.70；同次重排 Top10 |
| Table / 切片 | 50 条 Table Recall@5 ≥85%；预登记市场/语言 Single-hop Recall@10 ≥85% |
| 来源与范围 | 跨文档/entity/financial scope 污染 0；严重来源/数值错误 0；Calc 输入完整 |
| 三层排名 | Recall@100、MRR@10/nDCG@8、最终 Recall@8 版本/分母完整；不擅加 Recall@8 绝对新阈值 |
| 故障/模型 | 模型不匹配显式失败；故障注入与歧义/缺事实/零分母等控制流门完整 |
| 性能/依赖 | 上游三轮性能门；同一冻结候选/环境；绑定的 P2 正式关闭 |
| Multi-hop（若实现） | 同 40 条 Diagnostic 配对 Recall@10 +5pp，≤3 hops，100% 终止，0 预算超支 |

Task 0 还须冻结 Holdout 的独立绝对通过口径及 rounding；上表 59/60 等总集整数条件
不能直接套到 Holdout 子集。仅当某指标恰以全部 40 题为分母时，1 题才是 2.5pp；
retrieval 子集/切片通常更小，且组 Recall 不是二元题数。不能用此规模声称精确证明 +2pp。
绝对 Recall@10/Table Recall@5 沿用同次 Top10 的原排名和合法来源覆盖；来源失败留在
原位置/原分母，不从 Top100 补进新的 rank 9/10，也不另调用 reranker。最终 Top8 的
refill 仍沿同次 Top10 的既定顺序执行，单独记录。

## 十一、里程碑与产物

| 里程碑 | 退出结果 |
|---|---|
| M1 契约就绪 | Protocol/Gold/Match/Quote/Split/Manifest/Guard 冻结且可核验，环境与隔离具备 |
| M2 Ceiling 已知 | 固定分母、覆盖、miss 裁决与原因清楚，正式 ranking 是否可继续已裁决 |
| M3/M4 词法与端到端结论 | 唯一 Train 候选在 Dev 全链路比较完成，收益/损失与归因明确；允许 baseline 胜出 |
| M5 Lexical Experiment Complete | sealed 批次有效执行，配对与绝对结论、复现 artifact 齐全；不等于 P3 Accepted |
| M6 P3 Acceptance Complete | 上游全部适用绝对门通过、P2 依赖关闭；无未完成业务验收 |

以下均为**计划产物**，目前不因列出名称就视为已实现：

```text
docs/evaluation/p3/
  protocol-v1.1-archive/          lexical-ab-protocol-<new-version>.md
  lexical-ab-gates-v1.json        gold-v1.schema.json / gold-v1-<version>.json
  evidence-match-v1.md            quote-normalization-v1.md
  split-v1.json / split-v1.md     exposure-roster / seal-access-consumption-log
  corpus-manifest-v1.schema.json  corpus-manifest-<version>.json + immutable snapshots
  candidate-ceiling-<version>.json  negative-controls-<version>.json
  lexical-v1-baseline.json        bm25-stats-manifest.json / tf-representation-report.json
  lexical-v2-train.json           lexical-ab-dev-report.md + paired-results.json
  calibration-<arm>-v1.json       sealed-batch-manifest.json
  holdout-v1-result.json          p3-acceptance-report.md
scripts/
  p3_validate_gold.py             p3_split_gold.py / p3_corpus_guard.py
  p3_build_corpus_manifest.py     p3_filter_ceiling.py / p3_probe_tf_source.py
  p3_build_bm25_stats.py          p3_eval_lexical.py / p3_compare_lexical_ab.py
  p3_calibrate_evidence.py        p3_run_sealed_acceptance.py
```

未来执行报告须保存命令/seed、代码与 dirty patch、环境/模型、实际 split/metric 分母、
候选矩阵、全部失败与降级、family 配对、源裁决及不可变 artifact 链。Phase A 完成前
不实施正式 BM25、调参、改其他通道、打开 Holdout 或做 Calibration。
