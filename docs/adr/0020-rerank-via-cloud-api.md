# ADR-0020：P3 重排走云端 rerank API（Qwen3-Reranker-8B）+ HNSW 候选集契约（ef_search + iterative_scan）

- **状态**：已采纳
- **日期**：2026-09-20
- **关联阶段**：P3（检索链路的重排组件）
- **相关代码**：`app/rerank/client.py`（客户端 + 单例）、`app/embed/store.py` 的 `nearest_chunks`
  （ef_search + iterative_scan 契约与缺额告警）、`app/config` 的 `rerank` 段（含 api_key 回退）、
  `app/errors` 的 `RERANK_*` 两个码、`scripts/run_ingest.py --rerank`（二段检索演示）
- **依赖**：[ADR-0019](./0019-embedding-via-cloud-api.md)（同一供应商同一套 key；向量通道的失败分类先例）
- **实测依据**：[docs/reviews/2026-09-20-p3-reranker-ab.md](../reviews/2026-09-20-p3-reranker-ab.md)
  （四模型 × 两真实案例 A/B + HNSW 候选集缺额实测）
- **修订**：ADR-0019 只定了"向量从哪来"；本 ADR 定"候选集怎么排序、候选集怎么取够"。
  2026-09-21 修订（审查 R-11）：候选集契约从"ef_search + 缺额告警"升级为
  "ef_search + iterative_scan 机制保证 + 缺额告警兜底"，见文末《后续修订》。

## 背景

ADR-0019 落地后的多样本检索实测（[2026-09-20 向量化链路验证](../reviews/2026-09-20-p1-embedding-chain-validation.md) §6）
暴露了两个连在一起的问题：

1. **答案行片在向量通道里排不上去**：合并资产负债表的 `Total assets` 行片在文档内排名
   NVDA 59 / AMZN 11 / KO 39 / GS 404 / JD 184，sim 0.4679~0.5838。事实型问题的 top-8
   被 text 片（审计报告开头、附注标题、MD&A）霸榜。根因是 bi-encoder 的固有局限：
   行片文本短（平均 185 字符），表面余弦相似度天然压不过长 text 片。
2. **候选集本身会静默缺额**：`nearest_chunks(doc_id=...)` 的计划是"HNSW 索引扫描
   （全局距离序）→ 后过滤 doc_id → LIMIT"。索引扫描的探索宽度 `hnsw.ef_search`
   默认 40，过滤把大部分行滤掉后 LIMIT 要不满 —— GS 实测 LIMIT 100 **实返 35 条**，
   且不报错。答案片（排名 404）根本进不了候选集，任何重排都无从下手。

## 决策

1. **重排走云端 OpenAI 兼容风格 `POST /rerank`（cross-encoder）**，与 embedding
   同供应商（硅基流动）。凭证**默认复用 embedding 的 key**（实测同一个 key 两边都通）；
   `FINTRACE_RERANK_API_KEY` 单独留一个变量，为"将来 rerank 换供应商"不改代码。
2. **选用 `Qwen/Qwen3-Reranker-8B`**：A/B 实测两个真实案例均第一（nvda 第 1 / gs 第 3）。
   `Qwen/Qwen3-Reranker-4B` 记为性价比备选（第 1 / 第 7，延迟更低）—— 若 8B 的计费
   不可接受，降档不换架构。`BAAI/bge-reranker-v2-m3` 与 `Qwen3-Reranker-0.6B`
   两个案例均失败（答案片垫底），**明确不采用**。
3. **`app/rerank/` 独立于 `app/embed/`**：不同模型角色（摄取期批量 vs 检索期按查询）、
   不同故障域（限流额度/模型可用性各自独立）。错误码独立（`INF_2009/2010`），
   失败分类同构：不可达/限流/超时可重试，契约不符（条数、index 越界、NaN）不可重试。
4. **候选集契约（`nearest_chunks`）**：
   - 总是在同一事务里显式 `SET LOCAL hnsw.ef_search`，不传时取 `max(2 * limit, 100)`
     —— 这是**启发式起点而非保证**；
   - 实返条数 < 请求条数时打 `nearest_chunks_candidate_shortfall` WARNING ——
     **真正的保证是这条告警**：上游看到它才知道"候选集可能没取够"；
   - `ef_search` 合法范围 1..1000（PG GUC 限制），超出钳制到上限并告警，不抛一句
     与业务无关的数据库错误；
   - `max_documents`（默认 100）超出**报错不截断**：截断会静默丢掉候选片，
     症状是"重排后排名变差"而不是报错。
5. **二段检索的演示与验收走 `scripts/run_ingest.py --rerank`**：本文档落地时的实测
   —— NVDA 案例（答案片向量排名 59）候选集取 60 条时，8B 把它重排到第 1（0.9992），
   "向量第 59 条被提到第 1"。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 不加 reranker，纯向量序 + 检索侧降权 | 答案行片排名 11~404 是 bi-encoder 的固有局限，降权治不了；P3 验收（Recall@10 ≥ 0.90 / MRR ≥ 0.75）在"数字类问题"上不可达 |
| 本地跑 cross-encoder | 同 ADR-0019 的理由：无 GPU 的 CPU 推理 + 权重体积，开发机装得下不代表 CI/服务器装得下 |
| `BAAI/bge-reranker-v2-m3`（同 key、免费） | 两案例答案片垫底（nvda 9/9、gs 30/36）—— 免费但不可用等于不可用 |
| `Qwen3-Reranker-0.6B`（快） | NVDA 第 2 但 GS 垫底（35/36），质量断崖；快的代价是漏 |
| `Qwen3-Reranker-4B` | 留作备选（第 1 / 第 7）：8B 计费不可接受时降档，不动架构 |

## 代价与后果

- **检索期每次查询多一次外部调用**：实测 50 条候选 +0.4~1.1s；批量/离线无压力，
  交互场景需在 P3 检索接口上设预期。
- **计费未确认**：Qwen 系在硅基流动大概率按量计费（bge 系免费）。选型前需去控制台
  确认单价与额度；这是"8B vs 4B"的最终裁决依据，API 探不出来。
- **候选集缺额仍是静默风险，只是变得可观测**：ef_search 自动值是启发式（小图上
  ef=200 的覆盖率实测在 75~98/200 波动），够不够最终看告警。GS 类"答案排名 > 候选规模"
  的案例，重排无米下锅 —— 出路在 P3 的第一段检索本身（BM25 / 结构化路由）。
- **reranker 治不了"公司对、报表错"**：GS 案例里两个 Qwen reranker 的榜首都是母公司
  单体资产负债表的 `Total assets`（550,659，非合并口径 1,809,320）。合并/单体口径的
  区分只能靠结构化路由，已列为 P3 设计输入。
- **lifespan / health 接线不在本 ADR**：`app/rag/`（P3 检索路径）落地时再把
  `init_rerank` 挂进 lifespan、把 rerank 加进 health checks；现在只有客户端 + 配置 +
  验证脚本在用，提前接线是为不存在的调用方服务。

---

## 后续修订（2026-09-21，审查 R-11 落地后回写）

**背景**：本 ADR 原先把"缺额告警"当作候选集契约的唯一保证。2026-09-21 审查
（[docs/reviews/2026-09-21-p1-p3-retrieval-chain-code-review.md](../reviews/2026-09-21-p1-p3-retrieval-chain-code-review.md)
§2）实测推翻了这个前提的充分性：同一份 GS 文档、`limit=50`、自动
`ef_search=100`，问题换成 "total net revenues" 只返 **38 条**，换成
"total assets" 又满 50 条 —— 缺额是**查询相关**的，间歇且静默，告警只是让
它可观测，并没有让候选集取满。

**修订后的决策**（`nearest_chunks`，候选集契约改为"机制 + 告警"两层）：

1. **机制保证**：除 `SET LOCAL hnsw.ef_search` 外，显式
   `SET LOCAL hnsw.iterative_scan`（pgvector 0.8.0+ 引入），默认
   `relaxed_order` —— 本函数是候选集生成器（下游还有 rerank / RRF），
   要的是"够不够"不是严格距离序；向量序直接作为最终排名时（P3 的 vector
   通道）传 `strict_order`；`off` 保留旧行为供 A/B。实测同一查询
   `ef_search=40 + iterative_scan` 即 50/50 取满（修前 ef=100 只返 38）。
2. **告警兜底保留**：`nearest_chunks_candidate_shortfall` 字段增加
   `iterative_scan`，其余不变。
3. **旧库行为写实**：pgvector < 0.8 没有这个 GUC，而带点的名字不存在时 PG
   只会建自定义占位符（实测：不报错、静默无效）—— 行为回落到"只有
   ef_search"，缺额由告警暴露；SET 真被拒绝时（异常路径）走 SAVEPOINT
   降级 + WARNING，不会把一次检索变成 500。

**代价**：`nearest_chunks` 每次调用多一条 SET（包在 SAVEPOINT 里，实测亚毫秒级）；
pgvector 版本要求从"任意"变成"0.8+ 才有机制保证"（目标库 0.8.6，已实测）。

**触发重新评估的条件**：① P3 的 vector 通道若要把向量序当最终排名，
`strict_order` 的延迟代价需要实测；② pgvector 升级改变 iterative_scan 语义时；
③ 候选集缺额告警在 iterative_scan 开启后仍然频繁出现（说明问题不在探索宽度，
而在第一段检索本身，回到 BM25 / 结构化路由那条路）。
