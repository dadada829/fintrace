# P3 词法排序 A/B 评测计划（2026-10-05）

> 范围：P3 检索层词法通道的 ranking 消融实验——`ts_rank`（lexical-v1）vs BM25（lexical-v2）
> 的配对 A/B、候选集天花板测量、200 条 Evidence Gold、校准与 sealed holdout 验收。
> 上游：[P3 Evaluation Protocol v1.1]（已冻结，正文随 Task 0 落位
> `docs/evaluation/p3/lexical-ab-protocol-v1.1.md`）；本文件是它的执行计划。
> 关联：[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)（单一权威分词入口、
> `LEXICAL_RULE_VERSION` 钉版本）、[ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)、
> [P3 实施方案 v1.3](./2026-10-04-p3-retrieval-plan.md)、
> [lexical 通道实现](./2026-10-05-p3-rrf-step.md)（`app/rag/lexical.py`，双分支 AND + ts_rank）。
> 决策来源：2026-10-05 与评审逐条对过的协议 v1.0 → v1.1 评审链，无方法论 blocker。

---

## 一、结论先行：为什么是 A/B 而不是替换

1. **PG 核心没有 BM25**。现有词法通道全在 PG 原生 FTS 之上（`content_tsv`、GIN、
   `plainto_tsquery`、`ts_rank`）；上 BM25 扩展会自带 tokenizer/index，打破
   ADR-0030 §4 的单一权威分词入口，数字归一化（`fts.ft_norm_numbers_v1`）也要重做。
2. **RRF 融合摊薄打分函数差距**。词法不是最终排序器，向量路会兜住一部分词法排序
   误差；BM25 的 IDF 优势只在"词法通道内部序"上兑现。
3. **但年报语料是 BM25 的舒适区**：模板句密度高（IDF 压"可能面临的/截至/报告期"）、
   判别靠稀有术语（公司名、准则编号、科目名）。若词法通道实测是瓶颈，BM25 收益
   比一般语料大——所以值得测，但必须用数据决定，不凭理论替换。

**实验形态**：保留 pg_jieba + 数字归一化 + `plainto_tsquery` + `@@` AND 过滤 + 语料
完全不变，**唯一变量是排序函数**。`@@` 同时承担候选过滤与排序，本实验只动排序侧。

---

## 二、冻结的评测契约（违反任何一条 = 实验作废）

### 2.1 数据契约

- **两个评价宇宙**：Structured（FACTS/CALCULATION/CLARIFY/CONFLICTING，验证路由与
  数值正确性）与 Retrieval（TEXT_RETRIEVAL/TABLE_FALLBACK/COMPOSITE，承载本实验）。
  BM25 A/B 只跑 Retrieval subset。
- **Gold 规模与切分**：Gold v1 = 200 条；Train 100 / Dev 60 / Holdout 40；
  按 intent/route/space/question type/source format/language/**query family** 分层，
  近重复模板（"2023 年营业收入"vs"2024 年…"）按 query family 同组切分，禁止跨
  split 泄漏。`split-v1.json` 是 gold_id → split 的稳定映射：修 Gold 内容永不重新
  指派 split。
- **Evidence Gold 身份**：`doc_hash + stable_locator + quote_hash`；
  `current_chunk_ids/current_fact_ids/current_cell_ids` 只是 implementation binding，
  不是身份本身（parser/chunker 升级会漂移）。
- **Evidence Group**：一题可有多条等价证据（source cell / row chunk / 等价披露），
  命中 = 至少命中一个显式登记的合法成员；多跳/复合题 = 多个 required group 的 AND，
  同时报 Evidence Recall 与 Query Complete Coverage。

### 2.2 匹配契约与错标处理

- **evidence-match-v1（保守）**：cell 与 row **不自动等价**——仅当 evidence group
  显式同时登记两者才视为等价命中；`row_idx ±1` 无 tolerance；parser 漂移走
  **Gold Migration**（doc hash + quote hash replay），不放宽评测规则；
  quote 归一化独立版本（quote-normalization-v1），evaluator 禁止临时模糊匹配。
- **failure taxonomy 含 `gold_labeling_error`**：ceiling gate 前必须逐条 adjudicate
  全部 filter miss；确认为错标 → 修 Gold + **bump gold_version** + 重跑对应评测，
  不得悄悄修分母。
- **adjudicate 循环只跑 Train+Dev**；holdout 全程密封。
- **双人 adjudication 留裁决记录**：每条 ambiguous 样本记录谁裁、依据哪条规则、
  改了哪个字段——裁决记录即 match 契约的判例库，扩 gold 时复用。
- **Holdout 错标**：unseal 后发现 = `Evaluation Invalid`（评测无效）≠ `Model
  Failure`；废弃该 holdout 验收资格，已见结果不参与任何后续调参，重建新 sealed
  holdout。

### 2.3 泄漏边界

- Holdout 创建即 sealed；Phase B/C 禁止访问 holdout 标签 / adjudicate / debug / 调参。
- **Dev promotion rule 未通过 → Holdout 不开封**（硬规则）。被拒版本状态 =
  experimental/rejected，保留 manifest + metrics + error ledger。
- sealed holdout 只为 winner（或整个 P3 验收）**开封一次**；不是第二次模型选择。

### 2.4 A/B 变量控制

- 固定：tokenizer、数字归一化、query 构造、`@@` filter、corpus、doc scope、
  候选池、Top-K、vector 通道（缓存候选）、RRF（k=60, Top100）、reranker、hydration。
- **第一轮禁止换检索引擎**（pg_search / VectorChord-BM25 等）——它们会同时改变
  分词、索引、候选生成与排序，A/B 失去因果解释。
- 候选生成与排序**版本轴正交**：`candidate-v1/v2` ⊥ `lexical-v1/v2`；filter ceiling
  不过关时开 `candidate-v2`（controlled OR / alias expansion / query expansion），
  不叫 lexical-v2，不混进本实验。

### 2.5 BM25 v1 实现约束

- **document = chunk**；Narrative 与 Table 是**两个独立 corpus**（N、avgdl、df 分开
  统计，k1/b 分开调）。
- **SQL 侧算分**（正式约束）：

```text
@@ filter → candidate relation → JOIN bm25 stats
→ SQL BM25 scoring → ORDER BY score DESC → LIMIT 40
```

  禁止把完整候选集拉到应用层排序（性能/内存/Top-K 行为失真）。
- **单一 lexeme stream**：stats builder 只读既有 `content_tsv` 的 lexeme/positions，
  **禁止二次调用 `to_tsvector`**——否则"只换 ranker"名存实亡。
- 统计表：`bm25_space_stats(space, corpus_version, document_count, avgdl)`、
  `bm25_term_stats(space, lexeme, corpus_version, document_frequency)`；
  `corpus_version ↔ corpus_manifest fingerprint` 一一绑定，corpus 漂移直接拒绝评测。
- 公式定义先冻结后实验（TF = chunk 内 position count；DF = 含该 lexeme 的 chunk 数
  按 space 统计；document length = content_tsv 中 lexeme occurrence 总数；IDF 首轮
  建议正值 Robertson 式 `ln(1 + (N-df+0.5)/(df+0.5))`），实验期间禁止换公式。

### 2.6 TF 来源完整性 probe（启用 stats builder 前必须全过）

| # | 检查 | 判定 |
|---|---|---|
| 1 | `content_tsv` 未被 `strip()`（positions 存在） | 被 strip → FAIL |
| 2 | 高频词 position count 触及 **256/lexeme** 上限 | 触及 → 该 lexeme TF 不可信，告警 |
| 3 | position 值 **16383** 聚集（clamp 信号） | 通常无害，记异常 corpus signal |
| 4 | `pg_column_size(content_tsv)` 接近 **1MB** | 提前报警；**真超限是 HARD ERROR（`string is too long for tsvector`，PROGRAM_LIMIT_EXCEEDED），不是静默截断**——超限属构建/写入错误 |
| 5 | stats stream identity | 只读既有 content_tsv，绝不二次分词 |
| 6 | （可选，不阻塞 freeze）ingestion 完整性：单 lexeme >2046 字节会被跳过且仅发 NOTICE——异步驱动里无感，是唯一真实的"安静丢词"路径（现实来源：URL/base64/PDF 抽文乱码）；ingestion 侧捕获 NOTICE 或预扫超长 token | 进 backlog |

### 2.7 指标阶梯与晋升规则

```text
L0 Filter Ceiling（Filter Evidence Recall / Filter Query Complete Coverage，按 Narrative/Table/Overall 分报）
L1 Lexical：Narrative/Table Recall@40 + MRR@40
L2 Primary：RRF Query Complete Coverage@100   ← lexical 改动影响 P3 的关键接口
   （若预注册用 RRF Evidence Recall@100，全程保持该口径，不得中途切换）
L3 Rerank：MRR@10 / nDCG@8
L4 Final：Recall@8 / Query Complete Coverage@8
另报：hydration success/refill（按 locator_missing/hash_mismatch/source_deleted/
      scope_violation/quote_mismatch/duplicate_quote_ambiguous 拆分）、
      lexical 与 whole-retrieval p50/p95/p99
```

- **配对比较**：每个 binary metric 报 both hit / A only / B only / both miss 与
  net paired gain（题数，不是百分比）；binary 用 McNemar/exact paired，ranking 用
  paired bootstrap/permutation；报 counts + % + delta + CI。
- **显著性是证据不是 gate**（200 条功效有限，报告并综合判断）。
- **晋升（预注册，看 Dev 前写死）**：`MIN_NET_WIN = 3 queries`（当前样本下比例
  规则就是 3，平铺直书；Gold 扩大后再改比例制）。BM25 进 holdout 须同时满足：
  - Gate A：Dev Lexical Top40 配对净胜 ≥ 3；
  - Gate B：Primary（§51 定义）逐 query 判断不净下降；
  - Gate C：Recall@8 不净回归；
  - Gate D：Narrative/Table/Composite 任一 slice 净降 >1 query → 人工审计；
  - Gate E：latency 无不可接受恶化。
- **三级结论**：Dev PASS → 进 holdout；holdout 无回归且方向一致 → promote
  lexical-v2；Dev FAIL → 不开 holdout，v2 = experimental/rejected。
- **Calibration 后置**：winner 冻结后才能做，按 scoring path（rerank/rrf/lexical/
  vector）分开校准，只用 Train+Dev；进入 calibration 前 Retrieval Gold 的
  sufficiency 等标签必须补齐。禁止拿 ts_rank 的旧 threshold 套 BM25。

---

## 三、Phase A — 评测基础设施（Task 0~7，当前阶段）

Phase A 完成前不写任何 BM25。

### Task 0 — 协议正文落位

把已冻结的 Protocol v1.1 全文提交到
`docs/evaluation/p3/lexical-ab-protocol-v1.1.md`（目前仅存在于评审对话中）。
DoD：文件在库、与本文档互链。

### Task 1 — `gold-v1.schema`

统一可机器校验的 Gold 格式：`gold_id / query / allowed_doc_ids / expected_intent /
expected_route / requirements[] / evidence_groups[]（成员含 source_type + 稳定身份 +
stable_locator + quote + quote_hash + current_*_ids binding）/ answer_slot（value/
unit/scale/currency/source_tier）/ expected_sufficiency / slice_labels[] /
query_family`。支持 Narrative/Table/Fact/Calc × PDF/HTML × 单证据/多证据。
产出 `docs/evaluation/p3/gold-v1.schema.json` + `scripts/p3_validate_gold.py`。
DoD：schema 可程序验证；表达 query family 与稳定 source identity。

### Task 2 — `evidence-match-v1`

冻结"什么叫命中"：四类身份（Narrative = doc_hash + stable source locator +
normalized quote_hash；Table cell = doc_hash + table_ordinal + row_idx + col_idx +
quote_hash；Table row = doc_hash + table_ordinal + row identity + quote_hash；Fact
→ source cell identity）+ 保守等价规则（§2.2）+ Gold Migration 流程。
产出 `docs/evaluation/p3/evidence-match-v1.md`。
DoD：评测脚本无需自猜"这算不算命中"——一切判断有契约依据。

### Task 3 — `quote-normalization-v1`

冻结 quote hash 前的归一化（Unicode NFC、换行、连续空白、NBSP、全/半角空格——
只做不改变语义与证据边界的归一）。产出 `docs/evaluation/p3/quote-normalization-v1.md`。
DoD：同一 source quote 的 hash 稳定可复现。

### Task 4 — split-v1 protocol

`gold_id → train/dev/holdout` 映射 + 分层/分族切分算法 + seal 流程。
产出 `scripts/p3_split_gold.py`、`docs/evaluation/p3/split-v1.{json,md}`。
DoD：能**证明**无 query-family 泄漏（切分时输出 family 重叠审计为空）；
holdout 标签存独立文件，评测脚本只见 gold_id 列表——sealed 可审计而非荣誉制度。

### Task 5 — corpus fingerprint contract

`corpus-manifest-v1`：document hashes/count、chunk counts（按 space）、
parser/chunking/lexical_rule 版本、embedding 模型、generated_at、fingerprint。
产出 `docs/evaluation/p3/corpus-manifest-v1.schema.json` +
`scripts/p3_build_corpus_manifest.py`。
DoD：同一 corpus → fingerprint 稳定；任何影响检索语料的变化 → fingerprint 变化。

### Task 6 — shared fingerprint guard

**单入口原则**：guard 是全系统**唯一**能取到 corpus fingerprint 的模块（evaluator
不自己读 manifest、不自己算 hash），而不是导出一个 `check()` 指望各脚本自觉调用。
落位 `scripts/p3_corpus_guard.py`（scripts/ 已是包，供各 p3_*.py 导入）；评测入
app 后再上移。调用方：filter ceiling / BM25 stats builder / lexical eval /
A/B compare / calibration / holdout runner。fingerprint 不匹配 → HARD FAIL，不产出
正式 evaluation result。
DoD：不存在任何绕过 fingerprint 检查的正式评测路径。

### Task 7 — `p3_filter_ceiling`

ranking 之前测 candidate-generation 天花板。输入 = Train+Dev Retrieval Gold
（**禁止读 Holdout**）。三个实现要点（写脚本前钉死）：

1. **scope 与线上一致**：`@@` 测试必须带 `allowed_doc_ids` + space `chunk_types`
   过滤（复用 `app/rag/lexical.py` 的查询构造），否则测出的不是生产天花板；
2. **逐 evidence EXISTS 判定**，不物化全量 matching set（低频词查询会拉数千行）；
3. **先复核 binding 时效**：`current_chunk_ids` 过期（parser/chunker 已升级）的
   evidence 先走 gold migration 再测——binding 腐烂是最隐蔽的假 miss 来源。

产出 `scripts/p3_filter_ceiling.py`、`docs/evaluation/p3/candidate-ceiling-v1.json`
（含 §2.7 L0 指标 + §2.2 taxonomy 分类计数）。
DoD：能回答"当前 `@@` filter 的真实 recall ceiling 是多少、miss 为什么发生"。

### Phase A Exit Checklist

```text
[ ] 协议正文在库（Task 0）
[ ] gold-v1.schema 冻结
[ ] evidence-match-v1 冻结
[ ] quote-normalization-v1 冻结
[ ] split 协议实现 + family 泄漏审计通过
[ ] corpus manifest 生成可用
[ ] fingerprint guard 单入口可用
[ ] ceiling evaluator 可用（scope 一致 + EXISTS + binding 时效复核）
[ ] holdout 访问隔离确认（独立存储 + 访问日志）
```

---

## 四、Phase B — Retrieval Gold + Candidate Ceiling

```text
B1 标 Retrieval Gold（先行字段：query/allowed_doc_ids/route/space/
   evidence groups/stable locator/quote+hash——不等 answer_slot/sufficiency）
B2 Structured Gold 并行标注（value/unit/scale/currency/fact identity/
   calc inputs/sufficiency——不阻塞 lexical 线）
B3 Gold review：schema/source/locator/quote/evidence-group 五项核验；
   模糊样本双人 adjudication 并留裁决记录（判例库）
B4 冻结 split-v1.json；holdout 自此 sealed
B5 冻结 corpus snapshot（manifest-v1）
B6 Ceiling 只跑 Train+Dev
B7 逐条 adjudicate 全部 filter miss
   ├─ gold_labeling_error → 修 Gold → bump gold_version → 保留 split → 重跑
   └─ confirmed system miss → 进 taxonomy 计数
B8 Ceiling Gate（Narrative ≥95% / Table ≥95%，首次执行前冻结阈值）
   ├─ PASS → Phase C
   └─ FAIL → STOP ranking promotion，开 candidate-generation-v2
      （controlled OR / alias expansion / query expansion / numeric logic /
        space routing / index completeness），不得用 BM25 掩盖 filter 问题
```

## 五、Phase C — 词法 Ranking A/B（Gate PASS 后）

```text
C1 冻结 lexical-v1 baseline（现网配置原样保存正式 baseline）
C2 跑 TF source integrity probe（§2.6 六项）
C3 建 BM25 stats（按 space；绑定 corpus fingerprint）
C4 SQL-side BM25 查询路径（§2.5 流程，禁止应用层排序）
C5 冻结公式定义（TF/DF/doclen/IDF）
C6 Train grid 调 k1/b（Narrative: k1 0.8/1.2/1.6/2.0 × b 0.4/0.6/0.75/0.9；
   Table: k1 0.6/1.0/1.4 × b 0.0/0.25/0.5）——只允许 Train
C7 冻结 lexical-v2（= BM25 stats version + k1/b）
C8 冻结其余通道（vector 候选缓存、RRF k=60/Top100、reranker top_n=10、
   hydration effective_top≤10/deliver Top8）
C9 Dev 配对 A/B（同批 query）→ L0~L4 + hydration + latency + error ledger
   → §2.7 晋升规则判定 → 三级结论
```

## 六、Phase D — 端到端传导验证（仅 Dev winner）

全链路：Lexical → Vector → RRF Top100 → Rerank Top10 → Hydration → Top8 →
Evidence Evaluation。回答四个问题：提升是否进入 RRF？是否被 reranker 保留？
是否到达 Top8？hydration 是否仍然可靠？

## 七、Phase E — Calibration + Sealed Holdout 验收

winner 冻结 → 补齐 sufficiency 标签 → Train/Dev 校准（按 scoring path 分开）→
冻结 calibration → 冻结 code/config/metric scripts/corpus manifest → **unseal
holdout 一次**（no-regression + 方向验证 + 最终纪律检查）→ P3 Acceptance Report
（回答协议 §77 的十个验收问题）。holdout 定位：1 query = 2.5pp，只做"无回归 +
方向确认"，不是精确差异测量——要证明 +2pt 须扩 gold。

---

## 八、Phase A 期间明确不做

```text
实现正式 BM25 / 调 k1/b / 改 RRF / 改 Vector / 改 Reranker /
打开 Holdout / 做 Calibration / 做 field-aware retrieval
```

field-aware v3 是后置实验：每字段（Narrative body / section title；Table row label /
title / body）**独立 ranked channel → RRF**，不做跨尺度加权和（3×row_label + …
的加权和重新引入 score scale 问题）。

## 九、里程碑与 Definition of Done

| 里程碑 | 回答的问题 |
|---|---|
| M1 评测契约就绪 | Gold/Match/Quote/Split/Fingerprint 五契约冻结 |
| M2 Candidate Ceiling 已知 | 当前 `@@` filter 理论上限是多少 |
| M3 Ranking winner 已知 | 同池内 ts_rank 还是 BM25 排得好、净胜几题 |
| M4 端到端 winner 已知 | 提升是否传导到 Top8 |
| M5 P3 Accepted | Calibration + sealed holdout + Acceptance Report |

**DoD 不是"BM25 上线"**，而是：有可信 Gold、知道 Ceiling、知道谁更好**且为什么**
（error ledger 归因）、知道收益是否传导、实验可复现（manifest 齐全）、holdout
未被用于调参、EvidenceBundle 有 sealed acceptance 证据。**ts_rank 胜出同样是成功**
——最终目标是用可复现、无泄漏、有因果解释的实验选出更好的 P3 检索方案。

## 十、产物清单

```text
docs/evaluation/p3/
  lexical-ab-protocol-v1.1.md     ← Task 0（协议正文落位）
  gold-v1.schema.json             evidence-match-v1.md   quote-normalization-v1.md
  split-v1.json / split-v1.md     corpus-manifest-v1.schema.json / corpus-manifest-v1.json
  candidate-ceiling-v1.json       lexical-v1-baseline.json
  lexical-v2-train.json           lexical-v2-dev.json
  lexical-ab-dev-report.md        calibration-v1.json
  holdout-v1-result.json          p3-acceptance-report.md

scripts/（沿用 p0_/p1_ 平铺命名惯例）
  p3_validate_gold.py        p3_split_gold.py          p3_corpus_guard.py（共享单入口）
  p3_build_corpus_manifest.py                          p3_filter_ceiling.py
  p3_probe_tsvector_integrity.py                       p3_build_bm25_stats.py
  p3_lexical_eval.py         p3_ab_compare.py          p3_calibrate.py
  p3_holdout_acceptance.py

每个正式 run 的 manifest：git commit / working tree / gold version / split version /
match & quote-normalization version / corpus fingerprint / parser & chunking version /
candidate & lexical version / BM25 stats version / k1,b / vector / RRF / reranker /
hydration config / calibration version / metric version / timestamp。
无完整 manifest 的结果只能标 exploratory，不得进入 Acceptance。
```
