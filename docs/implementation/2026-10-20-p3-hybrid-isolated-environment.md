# P3 混合词法候选：隔离环境与运行资格

日期：2026-10-20（Asia/Shanghai）。后续于[候选实现交付](./2026-10-20-p3-hybrid-rank-candidate.md)，依据 [ADR-0060](../adr/0060-p3-hybrid-lexical-candidate.md)。

**授权工程身份下的隔离词法运行已完成：远端固定快照助手返回成功，42 个适用 Dev 问题的正文/表格分项结果已通过前后语料 guard。表格 BM25 的排名指标改善但完整率不变；正常/失效最终交付链仍未测，默认不变。**

隔离副本以生产收据中的旧应用文件和依赖锁为底，再覆盖当前 P3 检索模块；未修改主工作树。准备记录显示 118 个生产应用源文件和 `uv.lock` 匹配，24 份公开 Train/Dev 原件共 130,172,664 字节逐项核验通过，未建符号链接、未读取 Holdout。工程运行副本共 467 个文件、187,308,506 字节，与原隔离副本逐文件 SHA-256 一致；运行时只保留 reader 数据库配置。工程目录锁文件与隔离副本相同，工程 Python 为 3.11.16，满足项目最低版本。该候选摘要 SHA-256 为 `ef8402a7114c21049c77a733d4889e74455451cabb53a321fa335cb1e4718737`，与主工作树候选摘要不同，按两个隔离代码集合分别记录。

历史尝试 v3 曾在固定公开容器助手调用中超时 30 秒；该轮没有 before/after 快照，原记录保留在 v1 证据目录。11:08（Asia/Shanghai）工程身份重试时助手返回退出码 0、schema 为 p3-public-container-evidence-v1，目标为 192.168.100.128:15432 的 fintrace-eval-postgres，SHA-256 与候选绑定一致。随后隔离词法运行完成，详细证据归档于 [v2 运行摘要](../evaluation/p3/hybrid-lexical-isolated-environment-v2/run-summary.json)及[校验清单](../evaluation/p3/hybrid-lexical-isolated-environment-v2/files.sha256.json)。

| 验证项 | 状态 | 证据 |
|---|---|---|
| 生产应用与依赖锁隔离 | 通过 | [隔离准备摘要](../evaluation/p3/hybrid-lexical-isolated-environment-v1/isolation-preparation-v1.json) |
| 公开绑定、Train/Dev 原件与运行模型身份 | 离线通过 | [离线资格记录](../evaluation/p3/hybrid-lexical-isolated-environment-v1/offline-qualification-v1.json) |
| 注册公开库 reader 身份 | 通过；事务只读 | [运行前检查](../evaluation/p3/hybrid-lexical-isolated-environment-v1/live-preflight-v1.json) |
| SSH 连接与固定助手哈希 | 通过 | 工程身份下 no-op 成功；远端助手 SHA-256 匹配 |
| 完整语料 guard | **通过** | before_after_equal=true、database_snapshot_shared=true；前后快照见 v2 证据 |
| Narrative ts_rank | **已测，42 题** | 与两通道 ts_rank 基线的 complete、Recall、MRR、nDCG 完全相同 |
| Table BM25 | **已测，42 题** | complete/Recall 不变；MRR 0.3024→0.4286，nDCG 0.3343→0.4286 |
| 正常 / rerank 失效最终交付 | 未运行 | 需 guard 通过，并具备冻结的四路候选与适用 rerank 输入/预算 |
| 模型调用 / 私有 Holdout / 默认变更 | 0 / 未读取 / 未变更 | 零模型只读排名；正式候选未晋级 |

v1 证据和 v3 超时记录保持不变；v4 成功运行的 49 个文件已另存于 v2 目录并生成 SHA-256 清单。整个重试沿用已验证的工程身份和既有 guard，没有读取工程用户私钥或放宽权限。

下一步仍需冻结四路候选、重排输入及调用预算，再分别实测正常与 rerank 失效的最终交付质量；本轮中间排名改善本身不构成晋级依据。
