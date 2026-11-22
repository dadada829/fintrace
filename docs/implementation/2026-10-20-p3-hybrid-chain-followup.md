# P3 混合候选分项报告与重排失效实测

日期：2026-10-20（Asia/Shanghai）。表格 BM25、正文 ts_rank 继续作为独立候选，生产默认不变。本轮完成词法结果分项、查询向量冻结及基线/候选重排失效链路对照；正常付费链路未运行。

## 词法分项

本表是对已通过 guard 的旧词法实测重新汇总，按注册 gold 的所需空间划分；不是新增实测，不与下面的新候选成绩拼成同一次验收。

| 所需空间 / 对应词法通道 | 完整命中（基线 → 候选） | MRR | nDCG |
|---|---|---|---|
| 正文 27 题 | 24/27 → 24/27 | 0.612434 → 0.612434 | 0.676736 → 0.676736 |
| 表格 15 题 | 15/15 → 15/15 | 0.646667 → 1.000000 | 0.736100 → 1.000000 |

表格 MRR/nDCG 配对：9 题改善、6 题持平、0 题退步。正文词法顺序 27/27 相同。此前以全部 42 题作为每条通道分母的数字仍保留在历史报告，本表用于回答各类题目表现。

## 重排立即不可用链路

工程 Windows 身份下，以只读 v4 公开语料、Train 冻结参数、同一数据库快照运行两臂。每臂 60 道 Dev；42 道适用排名，18 道纯结构化题单列。使用同一批 45 条真实免费 BGE-M3 查询向量；运行过程中不再请求模型。记录实际重排输入后，在生产调用点注入 RerankUnavailableError，随后走生产 RRF 回落和原文核验。

| 范围 / 层 | 完整命中（基线 → 候选） | MRR | nDCG |
|---|---|---|---|
| 全部适用题 / L2_rrf100 | 42/42 → 42/42 | 0.644895 → 0.689815 | 0.728655 → 0.762745 |
| 全部适用题 / L4_delivered8 | 40/42 → 40/42 | 0.643452 → 0.688492 | 0.719295 → 0.753604 |
| narrative / L2_rrf100 | 27/27 → 27/27 | 0.541751 → 0.545267 | 0.649118 → 0.652023 |
| narrative / L4_delivered8 | 25/27 → 25/27 | 0.539506 → 0.543210 | 0.634557 → 0.637804 |
| table / L2_rrf100 | 15/15 → 15/15 | 0.830556 → 0.950000 | 0.871822 → 0.962045 |
| table / L4_delivered8 | 15/15 → 15/15 | 0.830556 → 0.950000 | 0.871822 → 0.962045 |

执行错误：基线 0/60、候选 0/60。前后 guard 相等，共享数据库快照，Holdout 未读。L3 未成功重排，不能把 RRF 回落计为成功的模型重排。完整四路、融合候选、重排输入、实际交付和充分性均保留在逐题 JSON。

L4 的 MRR/nDCG 配对：正文 2 题改善、25 题持平、0 题退步；表格 4 题改善、11 题持平、0 题退步。两臂最终漏掉相同两题：`public160-diagnostic-jpm-2025-cfi_investing-2025-12-31`、`public160-narrative-jpm-2025-1`。覆盖没有新增，改善体现在已命中来源的排序。

两臂各 42 题降级、42 题 insufficient，另 18 道纯结构化题 sufficient。排名命中不能替代证据充分性；本轮未建立适用的混合分数校准，不能由 MRR 改善推导“能够可靠回答”。

该故障是“捕获输入后立即不可用”，向量读取使用缓存；耗时不能用于推断真实模型网络延迟、真实超时性能或生产速度收益。本轮候选/evaluator 有独立摘要，不能复用旧词法实测的候选身份或拼接最好成绩。

## 预算与正常链路

用户已授权总费用不超过 ¥1，最多 45 条 embedding、120 次 rerank、零重试。本轮实际发送免费 embedding 45 次、付费 rerank 0 次、重试 0 次，费用 ¥0。

失效实验捕获正常输入 84 份（60 个不同请求体），含 8329 篇文档输入、6686278 UTF-8 字节；最长单篇 3950 字节。字节数仅为输入清单，不能当作计费 token。

已核对[官方价格](https://www.siliconflow.cn/pricing)：BAAI/bge-m3 免费，Qwen/Qwen3-Reranker-8B 为 ¥0.28/百万 token。[官方重排接口](https://docs.siliconflow.cn/docs/api/rerank-post)未给出本型号覆盖模板、query 重复、长文处理及失败情形的完整计费硬上界；价格与本地估算不足以证明总费用 ≤¥1。因此正常链路尚未发送，缺口记录在[预算决定](../evaluation/p3/hybrid-lexical-followup-v1/normal-budget-decision.json)。

下一步接入已有供应商询证的正式答复或供应商可执行的硬费用上限，按已冻结请求逐项计算预留额；证明落在已批准预算后，运行正常链路并与失效链路分开报告。无需再次询问同一个预算。

## 验证与证据

本次定向测试 50 通过、0 失败、0 错误、0 跳过，含新增链路 18、分项工具 11、既有候选 21；1 条第三方 Starlette 弃用警告。链路入口和测试的 Ruff、格式、mypy 通过，未运行全量测试。

- [词法分项 JSON](../evaluation/p3/hybrid-lexical-followup-v1/stratified-report.json)、[失效分项 JSON](../evaluation/p3/hybrid-lexical-followup-v1/chain-stratified-report.json)。
- [失效总报告](../evaluation/p3/hybrid-lexical-followup-v1/rerank-failed/report.json)、[免费向量调用记录](../evaluation/p3/hybrid-lexical-followup-v1/embedding-capture/report.json)。
- [预算授权](../evaluation/p3/hybrid-lexical-followup-v1/approved-budget.json)、[定向 JUnit](../evaluation/p3/hybrid-lexical-followup-v1/checks/chain-targeted.xml)、[文件摘要清单](../evaluation/p3/hybrid-lexical-followup-v1/files.sha256.json)。

运行入口：scripts/p3_hybrid_followup.py summarize / prepare-chains；scripts/p3_hybrid_chain_run.py capture-embeddings / rerank-failed。归档包含具体冻结输入、候选摘要、guard、逐题原始结果及生成本报告的脚本。报告未关闭 P3 总验收、未晋级候选、未切换生产默认。
