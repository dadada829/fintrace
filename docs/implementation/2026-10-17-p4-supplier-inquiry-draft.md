# P4 同步模型计费能力询证记录（原草稿）

状态：2026-10-17 15:40:20（Asia/Shanghai）已通过 Gmail 发送，并从“已发送”回读核对收件人、主题和完整 HTML 正文。发送前账户核验成功、同主题已发送查重为 0；只调用发送接口一次。此前登录失败作为历史记录保留。本询证用于取得公开资料尚未补齐的正式能力说明，不请求开放模型调用，不更改 ADR-0054 的硬预算约束。

收件人为 `contact@siliconflow.cn`，已于 2026-10-17 核对 [官方平台使用协议第 15.4 条](https://docs.siliconflow.cn/docs/legals/terms-of-service)。该地址是官方通用联系入口，邮件请其转交同步 API 计费/技术支持。外发仅包含下列询证内容及问候语，没有附工程接收条件、自管预检、仓库证据或内部配置。Gmail message/thread ID 均为 `1a148cdfbaf82a43`；SENT 与回读核验表明邮件已发出，不代表收件方已收到或作出正式答复。

原 [独立邮件正文](../review/2026-10-17-p4-live-sse/supplier-inquiry.txt)和 [EML](../review/2026-10-17-p4-live-sse/supplier-inquiry.eml)保留；实际发送为 HTML 格式，见 [发送原文](../review/2026-10-17-p4-live-sse/supplier-inquiry-sent.html)、[Gmail 回执](../review/2026-10-17-p4-live-sse/gmail-receipt.json)及 [完整发送状态](../review/2026-10-17-p4-live-sse/supplier-dispatch.json)。本地记录脱敏发件人，已验证其与当前 Gmail 账户一致；原文 SHA256 和实际发送 HTML 摘要均保存。

## 已发送内容

主题：请确认 BGE-M3 / Qwen3-Reranker-8B 同步 API 的总计费上界与失败计费协议

我们拟通过 SiliconFlow 中国站同步 `/v1/embeddings` 与 `/v1/rerank` 接入 `BAAI/bge-m3`（1024 维）和 `Qwen/Qwen3-Reranker-8B`。客户端需要在每次发送前预留可证明的最大用量，并在超时或响应丢失时避免重复计费。请提供适用于这两个托管型号、同步端点的正式文档或书面确认：

首轮范围可以限定为：embedding 单条 query；rerank 最多 100 个文档、每篇最多 4096 UTF-8 字节、query 最多 256 字节、不传自定义 instruction、top_n=10、return_documents=false；物理请求最多两次，无重试。若能对这个限定范围提供保证，已足够支持我们首先完成一次接入验证，不要求对所有配置作泛化承诺。

1. 对每条 embedding 文本、每个 rerank query-document 对，**输入加输出的计费 token 总数**是否有明确硬上限？若有，请给出具体值及适用条件。模型上下文长度与该计费上限是否一致？
2. rerank 的 query、instruction、默认指令、模板和特殊 token 如何计入每个文档对？是否每对重复计算？文本型 rerank 是否产生或收取输出 token？
3. Qwen3-Reranker-8B 的长 query / document 是拒绝、截断还是切块？切块次数及重叠是否影响计费？公开 API 将 max_chunks_per_doc 列为其他型号适用，请确认本型号可执行的限制方式。
4. 同步端点对输入列表数量、单条 token/字节及总请求大小有哪些硬限制？超限请求是否可能部分执行、部分收费？
5. `meta.tokens.input_tokens/output_tokens` 与 `meta.billed_units` 的关系是什么？分别表示实际 token、计费 token 还是其他计量单位？最低收费、舍入、缓存、隐藏服务端重试等是否会产生响应 usage 之外的费用？
6. 400、429、503、504、客户端超时/断开及服务端已计算但响应丢失，分别如何计费？哪些失败情形有“未执行/未收费”的正式保证？
7. 是否有面向同步请求、按 X-Trace-Id 或响应 ID 查询最终用量/计费状态的 API？如有，请提供鉴权、状态、保留期、最终性和查询自身费用。追踪标识能否防止重发重复执行，还是仅用于排查？
8. 是否存在**在服务执行前强制拒绝超额调用**的账户或 API Key 费用限额？请说明在并发、延迟入账、超时及欠费下是否仍有硬保证。仅有余额或消费告警不能满足这个要求。

请同时确认当前单价的完整收费范围，以及这些保证在模型版本或托管实现变更时的通知与版本绑定方式。若部分能力不提供，也请明确哪些场景只能保留未知费用状态，不能靠客户端推断成零费用。

本询证不附带 API Key、账户信息、连接串、内网地址或业务文档。可以先使用公开示例讨论协议，无需真实模型试跑。

## 工程接收条件

答复需能绑定具体型号、同步端点及版本/生效时间。将原文与来源归档后，逐项更新能力证据；只有得到覆盖全部计费项的硬上界，才生成可执行 profile。若没有查询能力，继续使用 unknown 和保留预留，不虚构 /receipts。

正式答复缺失时，不把小样本观测或 tokenizer 本地计数当作托管计费承诺。当前 [完整检索草案](../review/2026-10-17-p4-api-worker/full-chain-trial.draft.json)继续不可执行。

## 自管同模型的备选预检

仅执行了本机资源和依赖只读检查，没有下载权重、安装推理框架或变更模型/供应方式。本机为 8 GiB 级显存、约 16 GiB 系统内存，当前项目环境没有 torch/vLLM；[Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen3-Reranker-8B)示例使用约 8B 参数及半精度加载，因此不能假定现有机器能直接容纳未量化模型并与项目同时运行。[资源原始证据](../review/2026-10-17-p4-live-sse/local-runtime-readiness.json)已保存，瞬时空闲内存不作为容量保证。

自管需要另行冻结实现、内存/磁盘、token 上限、回执、恢复和质量适用范围；量化或换托管方式也需要单独评估。当前不将其列为已可执行替代，不以此绕过 SiliconFlow 的未验收能力。
