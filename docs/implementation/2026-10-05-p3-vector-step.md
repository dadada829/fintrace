# P3 步骤 4 记录（2026-10-05）：Vector 通道接线

> 范围：v1.3 方案（[P3 实施方案](./2026-10-04-p3-retrieval-plan.md)，已采纳）实施顺序
> **步骤 4**——F-08 接线要求落地：允许文档集 + 证据空间过滤、模型契约显式校验、
> RRF 前严格距离序、逐路缺额三分。fan-out 并发执行器与 RRF 融合属步骤 5。

## 交付清单

| 产物 | 内容 |
|---|---|
| `app/embed/store.py` | `nearest_chunks` 加性扩展：`doc_ids`（允许文档集，空集合拒绝）、`chunk_types`（证据空间白名单，空集合/未知值拒绝）；与 `doc_id`/`model` 同为后过滤；缺额告警字段补齐 |
| `app/rag/vector.py` | P3 向量通道：`EvidenceSpace`（narrative→text；table→row/intro）、`retrieve_vector_channel`（契约核对→HNSW 近邻→稳定重排→缺额分类）、`check_embedding_contract`（模型覆盖 + `atttypmod` 维度契约 + 混用模型观测）、`classify_shortfall`（corpus_exhausted / ann_scan_shortfall 三分）、`EmbeddingModelMismatchError` |
| `tests/test_rag_vector_channel.py` | 16 个单测：空间映射、缺额三分真值表、稳定排序键、`nearest_chunks` 新参数触库前校验、通道入参校验、契约报告构造 |
| `tests/test_rag_vector_integration.py` | 4 个开发库只读集成测试（rollback 会话，确定性伪随机查询向量，不发 embedding 请求） |

## 设计落点（对应方案条款）

- **F-01 文档范围**：通道强制非空 `allowed_doc_ids`，空集合 = 参数错误（与
  `QueryConstraints` 同一纪律）；
- **F-08 要求 1（缺额三分）**：`returned >= requested` 无缺额；范围内总数 ≤ 实返
  → `corpus_exhausted`（合法耗尽，只记录）；否则 `ann_scan_shortfall`（扫描不足，
  告警级）。不再"少于 LIMIT 就一律告警"；
- **F-08 要求 2（严格序）**：默认 `iterative_scan="strict_order"`，候选再按
  `(distance, chunk_id)` 稳定重排——RRF 消费排名，relaxed 序不进融合层；
- **模型契约显式失败**：允许范围内无该 model 的该空间向量即
  `EmbeddingModelMismatchError`（不静默回退别的模型）；列维度
  （`pg_attribute.atttypmod`）与客户端 1024 契约不符同样显式失败；
- **混用模型观测**：`ContractReport.stale_models` 记录范围内其他模型（不阻断——
  清旧向量是 ingest 职责，P3 只保证不静默使用）。

## 验证结果（真实运行）

- 单测：**48 passed**（向量通道 16 + `test_embed_store.py` 32 既有测试不回退）
- 集成测试（开发库只读，全部 rollback，无持久变更）：**4 passed**——
  真实向量上验证 narrative 空间过滤（逐候选核对 `chunk_type='text'`）、
  两次调用候选序一致、缺模型显式失败、契约报告维度/覆盖；
- 质量门：`ruff check` / `ruff format --check` 通过；`mypy` 199 文件无问题；
  全量单测 **1700 passed**（唯一失败为并行会话 P2 v5 对其在途文件的字节绑定，
  与本步骤无关）；`nearest_chunks` 既有调用方行为不变（加性参数默认 None）。

## 边界与下一步

- 一次查询向量的嵌入（两路共用）由调用方负责，通道只接受向量（F-08 要求 3）；
- fan-out 的"每路独立 AsyncSession / `SET LOCAL` 隔离"（F-08 要求 3）属步骤 5
  （RRF 融合执行器）落地；
- 步骤 5（RRF）不依赖标注线，可继续。
