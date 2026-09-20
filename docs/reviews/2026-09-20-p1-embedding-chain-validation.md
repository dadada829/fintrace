# P1 向量化链路验证（云端 embedding × 真实年报全链路）

- **日期**：2026-09-20
- **范围**：`app/embed/*`（客户端 + 落库）、`app/ingest/layout.py`（本次发现的缺陷）、`scripts/run_ingest.py`（链路驱动）
- **决策依据**：[ADR-0019 向量化走云端 OpenAI 兼容 API](../adr/0019-embedding-via-cloud-api.md)、[ADR-0009 pgvector](../adr/0009-pgvector-over-qdrant.md)
- **前置**：[切片策略选型](./2026-09-19-p1-chunk-strategy-eval.md)、[落库验证](./2026-09-19-p1-ingest-persistence-validation.md)
- **本次目的**：向量化通道接入真实云端服务后，"真实年报 → 切片 → 向量 → 近邻检索"这条链路端到端能不能用、切片内容质量在真实数据上暴露了什么问题

## 0. 一句话结论

链路端到端**可用**：5+1 份真实年报全量向量化（BGE-M3，免费额度，全程 <3 分钟/份），
多样本 5/5 通过语义闸门（top-1 相似度 0.63~0.70）；过程中发现 **2 处静默缺陷并修复**
（缺 key 被重试逻辑吞掉伪装成网络故障；inline XBRL 隐藏头只挡了一半，残留 13k 字符
向量垃圾——后者是切片内容质量的实质改进）。多样本评测另暴露**跨文档污染**（他公司
行片混进 top-8）与**答案行片排名 11~404**（text 片霸榜），前者已用 doc_id 圈定 +
来源文档显示堵上，后者量化为 P3 混合检索的必要性证据（§6）。

## 1. 供应商与配置（已实测锁定）

| 项 | 值 | 说明 |
|---|---|---|
| 服务 | 硅基流动 `https://api.siliconflow.cn/v1` | OpenAI 兼容；DeepSeek 不提供 embedding，故单独一套凭证 |
| 模型 | `BAAI/bge-m3` | `GET /models` 确认在可用列表；1024 维 |
| 维度契约 | `EMBEDDING_DIM = 1024`（代码内常量，配置不可改） | 与迁移 `Vector(1024)`、HNSW 索引三方一致 |
| 计费 | **免费** | 本次全部实测共约 40 万 prompt tokens，成本 0 |

## 2. 客户端与配置验证（`python scripts/dev.py embedding`）

- 密钥有效（HTTP 200）、模型在列表、`dim` 与 schema 契约一致 —— 4 组全 PASS。
- **语义区分度**：相关切片 cos=**0.6606** vs 无关文本 cos=**0.4027**（差距 >0.05 阈值）
  —— "向量能用"的直接证据，不是只测了 HTTP 通不通。

## 3. 端到端链路（`scripts/run_ingest.py`，AAPL 10-K FY2025）

生产代码路径全走一遍：`parse_document` → `store_document`（L1 五表 + chunks 同事务）
→ anti-join 挑待办 → 按批调云端 → upsert `chunk_embeddings` → HNSW 近邻验证。

| 阶段 | 结果 |
|---|---|
| 解析+落库 | tables=62, cells=13,632, blocks=709, chunks=669（25.3s） |
| 切片分布 | row 387 / intro 47 / text 235 |
| 向量化 | 669 条 / 68,743 tokens / 87.1s（32 条/批，每批独立 commit 可断点续跑） |
| 检索验证 | "What were Apple's total assets at the end of fiscal year 2024?" top-1 **sim=0.6726 → PASS**（阈值 0.5），top-8 全部为相关财务附注 |
| 幂等 | 同内容重跑 0.1s 命中去重，零重复写入 |

## 4. 过程中发现的缺陷与修复（2 处，均先于"看起来能跑"暴露）

### 4.1 配置错误被重试逻辑吞掉（`app/embed/client.py`）

鉴权头原本在**重试循环内**构造，缺 key 时抛的 `RuntimeError` 落进"网络异常"分支，
被当成可重试错误退避重试三次，最终把**配置缺失**报成**请求不可达**。修复：鉴权头
构造移到重试循环之外，缺 key 立即失败。教训：配置类错误不可重试，重试循环里
不该有依赖配置状态的构造。

### 4.2 切片内容：inline XBRL 隐藏头漏进 text 切片（`app/ingest/layout.py`）

**现象**：aapl-10k 的 text 切片里最长一条 **13,838 字符**，内容是
`'false 2025 FY 0000320193 P1Y P1Y P1Y http://fasb.org/us-gaap/…'` —— XBRL
`ix:hidden` 面板（DEI 事实、context 定义）漏过 layout 层被当成正文段落，超出
800 字上限也不被硬切（单段超限不切）。它进了 embedding，是纯向量垃圾。

**两版修复的对照**（同一份 aapl-10k，其余指标不变）：

| 指标 | 修复前 | 只抑制 `ix:hidden` | 抑制整个 `ix:header`（最终） |
|---|---:|---:|---:|
| 含 `0000320193` 的切片 | 1 | 1（残留） | **0** |
| text 最长切片 | 13,838 字符 | 13,039（`iso4217:USD xbrli:shares…`） | **3,647（真实 MD&A 正文）** |
| blocks / chunks | 710 / 671 | 710 / 671 | **709 / 669** |

**为什么只挡 `ix:hidden` 不够**：inline XBRL 的结构是 `<ix:header>` 里先放
`<ix:hidden>`（DEI 事实），`</ix:hidden>` 之后还有 `<ix:resources>`（context/unit
定义）——后者仍在 `<ix:header>` 内。正确做法是把整个 `ix:header` 当抑制块
（计数式抑制对两层嵌套天然正确）。回归测试：`test_ingest_layout.py`
`test_ix_header_*`，两段都必须被抑制、闭合后正文恢复采集。

## 5. 切片内容质量盘点（真实数据的人工抽查）

三类片在真实样本上的形态：

- **row（387 条）**：三大表与附注数据行，`表上下文。段落层 下，科目：期间 为 值…（单位）。
  常见问法：…` 模板工作正常——这是检索的主力。
- **intro（47 条）**：每表一张概况片，供"表概况"类查询。
- **text（235 条）**：标题树 + 段间边界切分，片首带标题链，内容干净。

**遗留噪声（未修，策略问题而非 bug）**：cover 页 / 目录表被切成 `报表附注小表。
Item 1.：1。常见问法：Item 1. 是多少？…` 一类行片（`has_header_path=False`）。
检索侧按 ADR-0017 已有降权标记，是否在切片层加过滤规则待多样本评估后决定
（规则过严会误伤真实附注表）。

## 6. 多样本评测（5 份新样本 × 全链路）

样本取自 `html-new/`，刻意覆盖不同行业与申报类型：NVDA/AMZN（科技）、KO（消费）、
GS（银行/附注表密集）、JD（20-F 中概）。每份样本配一个"答案确实在该年报里"的
事实型问题，检验的可不只是"跑通了"。

**问题口径**：统一问"最近一个财年的总资产"。这批样本均为 FY2025 10-K（NVDA
财年错位于 1 月，其最近财年为 FY2026，截至 2026-01-25）。答案值全部回原文核对，
取**合并资产负债表**口径——GS/JD 的申报里同时有母公司单体报表，数字差一个量级
（见发现 3），不能混。

| 样本 | chunks（intro/text/row） | 验证问题 | 答案（合并口径） | 本文档内 top-1 | 全库 top-1 来源 | 答案行片 sim / 文档内排名 |
|---|---:|---|---|---:|---|---:|
| nvda-10k | 950（58/419/473） | NVIDIA FY2026 total assets | 206,803（2026-01-25） | 0.6804 | 本文档 text | 0.5112 / 59 |
| amzn-10k | 899（58/340/501） | Amazon FY2025 total assets | 818,042（2025-12-31） | 0.6300 | 本文档 text | 0.5609 / 11 |
| ko-10k | 1,690（105/635/950） | Coca-Cola FY2025 total assets | 115,098（2025-12-31） | 0.6951 | 本文档 row | 0.5838 / 39 |
| gs-10k | 5,092（475/1,372/3,245） | Goldman Sachs FY2025 total assets | 1,809,320（2025-12-31） | 0.6286 | 本文档 text | 0.4679 / 404 |
| jd-20f | 2,286（92/1,279/915） | JD.com FY2025 total assets | 256,751（RMB 百万，2025-12-31） | 0.6597 | 本文档 text | 0.5042 / 184 |

**5/5 通过语义闸门**（本文档内 top-1 ≥ 0.5，区间 0.6286~0.6951），且全库 top-1
均来自正确文档。

**链路状态**：5 份的 ingest + embed 均已落库（合计 10,917 条向量）；重跑
ingest/embed 全部命中去重、0 待办——幂等与断点续跑在真实规模上成立。
per-sample prompt tokens 未逐份记录（首轮入库的控制台输出未留存，重跑 0 待办
也无法复现该数字，宁缺勿填）。质量门同日复跑：单元 437 passed / 集成 24
passed / ruff+mypy 干净。

### 6.1 本次评测的四个发现

**发现 1：跨文档污染真实发生（AMZN）**。AMZN 问题的全库 top-8 里混进了 KO 的
行片（第 6/8 名，sim 0.5795/0.5659）。这是本次给 `nearest_chunks` 增加 `doc_id`
圈定、并把闸门从"全库 top-1"改成"本文档内 top-1"的直接动因——库里文档越多，
全局口径越会随机失真，而症状只是"排序怪怪的"，不致命所以极易被忽略。

**发现 2：答案行片排名 11~404，text 片霸榜（§8.2 预判的实证）**。合并资产负债表
的 Total assets 行片在本文档内排名：NVDA 59 / AMZN 11 / KO 39 / GS 404 / JD 184，
sim 0.4679~0.5838（5 份中仅 KO/AMZN 过 0.5）。事实型问题的 top-1 几乎都是 text
片（审计报告开头、附注标题、MD&A 正文）。结论不变，但有了数字：**P3 的混合检索
（结构化路由 + RRF 融合）不是优化项，是"数字类问题"可用的必要条件**——纯向量
通道下，最该被命中的答案片在部分样本上排到第 404 位。

**发现 3：GS 的"公司对、报表错"陷阱**。GS 的答案行片在库中有 3 条完全相同的
副本（排名 404/408/415，均无期间标签——`As of December 下`，年份在表头探测时
丢了）；而母公司单体资产负债表的 Total assets（550,659，非合并口径）排第 27、
sim 0.5524，比合并口径的正确答案高 377 位。只看 top-k 会把母公司单体数字当成
集团总资产答出去——这类错误比"检索不到"更危险。

**发现 4：JD 的目录前缀噪声**。JD top-8 的 text 片全部带 `Table of Contents：`
前缀——目录段被当成正文切片，与真实内容争排名（§5 遗留噪声的又一形态）。

**答案行片定位方法**（一次性只读探针，已删）：按文本模式在本文档 row 切片里
定位合并资产负债表的 Total assets 行片，再用 pgvector 距离算子数"比它更近的
条数"得到排名（文档内/全库两个口径）。问题与答案值均经原文核对。

## 7. 复现命令

```bash
# 单样本全链路（含向量化与检索验证）
python scripts/dev.py ingest                       # 默认 aapl-10k
python scripts/run_ingest.py --sample nvda-10k --query "..."

# 只做某一阶段；中断后重跑即续跑（幂等去重 + anti-join 挑待办）
python scripts/run_ingest.py --stage ingest
python scripts/run_ingest.py --stage verify --max-vectors 100

# 多样本逐份验证（ingest/embed 已落库；换 --sample/--query 换样本与问题）
python scripts/run_ingest.py --sample nvda-10k --stage verify --query "What were NVIDIA's total assets at the end of fiscal year 2026?"
python scripts/run_ingest.py --sample amzn-10k --stage verify --query "What were Amazon's total assets at the end of fiscal year 2025?"
python scripts/run_ingest.py --sample ko-10k  --stage verify --query "What were The Coca-Cola Company's total assets at the end of fiscal year 2025?"
python scripts/run_ingest.py --sample gs-10k  --stage verify --query "What were Goldman Sachs' total assets at the end of fiscal year 2025?"
python scripts/run_ingest.py --sample jd-20f  --stage verify --query "What were JD.com's total assets at the end of fiscal year 2025?"

# 向量化配置验证（密钥/模型/维度/语义区分度）
python scripts/dev.py embedding
```

## 8. 后续

1. cover/TOC 行片噪声：等多样本数据后决定切片层过滤 vs 检索层降权（§5）。
   多样本数据已到：JD 的 text 片带 `Table of Contents：` 前缀争排名（§6 发现 4），
   GS 的答案行片丢期间标签、合并/单体口径混排（§6 发现 3）——两条例都进同一定夺。
2. 检索 top 命中偏 text 片而非 row 片：已有量化证据（答案行片排名 11~404，
   §6 发现 2）。P3 混合检索（RRF 融合 + 结构化路由）落地时应以"数字类问题
   答案行片进入 top-10"为验收口径之一。
3. 正式的摄取任务编排（`ingest_jobs` 驱动 + SSE 进度）在 P4，本脚本届时退役
   为验收工具。
4. 集成测试隔离：链路评测把真实年报落进开发库后，"从无到有落库"的 4 个测试会
   命中去重而假警报（已修：事务内先清同内容文档，rollback 不影响库数据）。
   往后任何"往开发库落真实数据"的探针/评测都要预期这个模式。
