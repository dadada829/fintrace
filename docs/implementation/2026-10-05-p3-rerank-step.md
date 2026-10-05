# P3 步骤 6 记录（2026-10-05）：Reranker 接入

> 范围：v1.3 方案（[P3 实施方案](./2026-10-04-p3-retrieval-plan.md)，已采纳）实施顺序
> **步骤 6**——ADR-0029 §4 / 方案 §十二 / F-09：同次 Top-10 评测口径与
> Top-8 交付口径、期望条数/index 校验、失败降级、请求预算、三层排名同源记录。

## 交付清单

| 产物 | 内容 |
|---|---|
| `app/rag/rerank_stage.py` | rerank 阶段：`RankingChain`（pre-rerank / reranked / delivered 三层同源）、`run_rerank_stage`（外部调用唯一入口）、`build_ranking_chain`（纯函数组装）、`RerankClientProtocol`（最小客户端面） |
| `tests/test_rag_rerank_stage.py` | 12 个单测（假客户端，不连库）：同次 Top-10/交付 Top-8、**缺条降级**、分类原因码、预算跳过、空候选不调用、超量结构错误、并列稳定、config_ref 版本记录 |

## 契约落点（ADR-0029 §4 / §十二 / F-09）

- **同次排名**：一次 rerank 请求取 `top_n=10`（评测口径），API 默认交付前 8——两者来自同一次调用与同一排名，不在揭榜时另调；
- **空候选不调用外部模型**（`skipped`），交付空链；
- **候选 ≤100 结构保证**：RRF Top-100 之上不放大；超过客户端 `max_documents` 是结构错误直接抛错（不静默截断）；
- **缺条校验（F-09 的核心缺口）**：现客户端接受少于请求条数的响应；适配层补 `len(items) == min(top_n, 候选数)` 校验，缺条 → `rerank_invalid_response` 并按原 RRF 序受控降级——**不把缺条当正常 Top-8**；
- ** index 不重编号**：客户端返回的 index 即 RRF 名次减一，本层按 index 映射回 candidate key；并列按（分数降序，输入下标升序）；
- **失败分类**：`RateLimitedError → rerank_rate_limited`、`RerankUnavailableError → rerank_timeout`、`RerankError/ValueError → rerank_invalid_response`，全部降级为 RRF 序并显式标记（降级不静默）；
- **请求预算（ADR-0013）**：`deadline_monotonic` 剩余不足即跳过外调，`rerank_deadline_exhausted` 显式降级——不等总超时才失去全部已有证据；
- **三层同源记录**：`RankingChain.pre_rerank / reranked / delivered` 让 Recall@100、MRR@10/nDCG@8、Recall@8 从同一次运行切片（评测接口地基；指标计算本体属步骤 9 的 evaluation schema）。

## 验证结果（真实运行）

- 单测：**120 passed**（rag 全家桶 + FTS 映射）；新增 12 个全部通过
- 集成测试：**6 passed**（不回退；rerank 外部调用无集成测试——契约由
  `test_rerank_client.py` 客户端层 + 本阶段假客户端分层覆盖）
- 质量门：`ruff check` / `ruff format --check` 通过；`mypy` 208 文件无问题；
  全量单测 **1744 passed**（唯一失败为并行会话 P2 v5 对其在途文件的字节绑定，
  与本步骤无关）

## 边界与下一步

- rerank 的**评分充分性校准**（§十六：`score_uncalibrated`、按实际评分路径
  分别校准）与 hydration 后的剔除补足（§十四）属步骤 7/8；
- 步骤 7（Hydration 全域回原文）前置：HTML 正文源锚点验证（ADR-0029 §3 /
  方案 F-05）需要真库样本盘点，随后才是 Table/Narrative/Fact/Calc 统一
  hydration 与 scope/来源复核。
