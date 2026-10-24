# P4 C1：SiliconFlow 官方能力后继核对

- 日期：2026-10-24（Asia/Shanghai）。
- 范围：[P2～P5 推进方案](./2026-10-23-p2-p5-completion-plan.md)中 C1 的公开资料核对；未向供应商发送询问或业务请求。
- 结论：部分端点契约有明确依据，费用与未知调用恢复的硬门仍未闭合，C3 真实探针尚不可放行。

本机配置使用 SiliconFlow `https://api.siliconflow.cn/v1`、向量模型 `BAAI/bge-m3`、
重排模型 `Qwen/Qwen3-Reranker-8B`；本次仅核对模型及基址覆盖项，未读取或输出密钥。
来源：[本机配置模板](../../backend/config.yaml)及本机 `.env` 的非秘密模型/基址字段。

| 能力 | 官方资料所支持的判断 | 放行状态 |
| --- | --- | --- |
| Embedding 输入 | [`/embeddings` API](https://docs.siliconflow.cn/docs/api/embeddings-post)列明 `BAAI/bge-m3` 单输入最多 8192 tokens，成功响应有 `usage`；`X-Trace-Id` 用于排查 | 已确认端点参数与后验用量字段；总计费预留仍缺适用的前验 token 上界及价格/失败语义 |
| Rerank 请求 | [`/rerank` API](https://docs.siliconflow.cn/docs/api/rerank-post)列明 `query`、`documents`、`instruction`、`top_n`；示例响应包含 `meta.tokens` 与 `meta.billed_units` | 后验字段有样例；完整处理量和最终计费保证未证实 |
| 长文切分 | 同一 API 的参数说明把 `max_chunks_per_doc` 与 `overlap_tokens` 的支持范围限定于所列 BGE/有道模型，而页内 Qwen 示例却传入 `overlap_tokens` | 文档表述不一致；不能把该字段用于 Qwen3-Reranker-8B 的前验硬界 |
| 请求身份 | 两个 API 都把 `X-Trace-Id` 定义为日志排查标识，重排成功体另有 `id` | 未见该字段具备幂等或按 ID 查询最终收费的承诺；不能据此重试未知请求 |
| 账户费用 | [平台协议 §6](https://docs.siliconflow.cn/docs/legals/terms-of-service)说明服务可先于计费、可能欠费；[速率限制](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)是频率/吞吐限制 | 余额和 RPM/TPM 都不构成总额硬封顶 |
| 对账入口 | [财务 FAQ](https://docs.siliconflow.cn/docs/userguide/faqs/misc_finance)说明网站费用账单入口；[更新公告](https://docs.siliconflow.cn/docs/release-notes/overview)称旧 `/user/info` 已停用，替代账户 API 待公布 | 未确认可按本次 request/trace 自动查询最终账单、保留期及查询费用 |

公开资料尚未给出针对当前模型与本批完整请求的**前验最大收费处理量**、可强制
的总费用上限、失败/超时/断线后的最终计费规则，以及按请求身份取得最终状态的
可执行证明。这里的“未确认”是本轮材料结论，不断言供应商绝不提供该能力。
历史 84 份正常重排输入和原 ≤¥1 授权继续保留；先把完整请求/参数、本机独立
字节限制、适用价格版本及供应商保证绑定成可核验 profile，再按既有预算/unknown
协议决定是否发送。不能用 API 成功示例、后验用量或限流推出发送前总费用。

本轮实际业务发送 **0**，没有重新计价、改默认重试、启用生产或消费未见资料。
本记录为 C1 的公开资料核对，**C1 整体能力证明与 C2 金额绑定仍开放**。
