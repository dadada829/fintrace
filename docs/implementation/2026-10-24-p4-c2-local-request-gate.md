# P4 C2：接入探针的本地请求约束

- 日期：2026-10-24（Asia/Shanghai）
- 范围：[P2～P5 推进方案](./2026-10-23-p2-p5-completion-plan.md) C2 中的发送前请求校验；[C1 官方资料核对](./2026-10-24-p4-c1-official-capability-audit.md)的费用/对账缺口继续开放。
- 结论：本地请求校验已接入现有 OQ9 `ProviderProfile.bound → _ProfileSender.bind`，不产生新执行内核或预算账本。真实供应商 profile 尚未登记为 verified；业务发送 **0**。

## 冻结的本地契约

`provider-capabilities-v2` 扩展原 profile：`min_inputs`、独立的 `max_query_bytes` 和规范化 JSON `fixed_parameters_json`。冻结能力的摘要包含这些非默认字段；v1 旧 profile 序列化与指纹保持不变。新的 v2 能力只接受当前客户端能实际发出的 embedding/rerank 参数形状；固定参数、字段集合、模型、端点、有序输入、每项 UTF-8 字节数及条数均在网络发送和预算意图写入之前核对。任何超限都拒绝，不静默截断、拆批或改模型。

探针可由 v2 profile 表达为：

| 阶段 | 本地约束 | 固定附加参数 |
| --- | --- | --- |
| Embedding | `BAAI/bge-m3`、`/v1/embeddings`、恰好 1 条公开文本、每条 ≤256 UTF-8 字节 | `{"encoding_format":"float"}` |
| Rerank | `Qwen/Qwen3-Reranker-8B`、`/v1/rerank`、10～100 篇、query ≤256 字节、每篇文档 ≤4096 字节 | `{"return_documents":false,"top_n":10}` |

上表仅是**本地拟定的探针范围**，尚未构造可发送的真实 verified profile。原 v1 夹具继续用于隔离回归；真实 `embedding`/`rerank` 若试图把 v1 标为 verified，加载时会拒绝。v2 也不能只因字段填满就自证供应商处理/收费硬界：`tokens_per_input` 仍必须来自适用供应商保证，不从字节数或样例 usage 推断；`meta.tokens` 与 `meta.billed_units` 的计价关系、价格版本、失败收费及最终对账仍待 C1/C2 证据。原 ≤¥1 的 84 份正常重排授权不能替代这两次接入探针的单独费用适用性判断。

## 本轮验证

| 检查 | 实际结果 |
| --- | --- |
| `pytest backend/tests/test_p4_oq9_usage.py -q`（默认排除 integration） | 47 项通过，覆盖旧指纹、v2 两类请求完整参数、独立字节/条数、越界及错误 profile |
| `pytest -m integration backend/tests/test_p4_oq9_metering_integration.py::test_v2_probe_rejects_oversize_text_before_intent_or_http -q -ra` | 1 项通过；随机 PostgreSQL schema 中 HTTP 请求 0、预算账本行 0、待确认调用 0 |
| Ruff check / format（本次三个 Python 文件） | 通过 |

本轮没有访问密钥、向供应商发送请求、改默认重试或启用生产。C3 放行仍需适用供应商总处理量/金额硬界、失败与对账语义、冻结 profile/价格和执行清单以及探针对应的付费授权；缺一项保持关闭。
