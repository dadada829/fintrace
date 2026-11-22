# P3 正常链路条件复核与失效漏题定位

日期：2026-10-20（Asia/Shanghai）。承接[分项与失效链路实测](./2026-10-20-p3-hybrid-chain-followup.md)。本次新增模型调用 0、数据库调用 0、费用 ¥0；原生产默认、冻结语料、评分校准均未修改。

## 正常重排尚缺什么

已回读原供应商询证线程，并搜索最近 14 天 SiliconFlow 相关邮件：线程 1 封、发信 1 封、正式回函 0 封；搜索结果 1 条，无下一页。本次没有发送邮件。脱敏记录见[询证复核](../evaluation/p3/hybrid-next-step-v1/supplier-check.json)。

本次复核[官方重排接口](https://docs.siliconflow.cn/docs/api/rerank-post)：长文切分控制字段的适用型号仍未包含当前 Qwen3-Reranker-8B，响应中的用量示例不能证明发送前的总计费上界。[速率限制](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)说明账户级 RPM/TPM 约束，未据此取得人民币总费用硬限额；[平台协议第 6.2 条](https://docs.siliconflow.cn/docs/legals/terms-of-service)也提示服务先于计费、可能欠费，不能以低余额代替费用硬界。

结论是**本次仍未取得可证明 ≤¥1 的执行依据**，不是认定供应商绝不存在此能力。已批准预算继续有效，84 份正常重排输入继续保留；本次付费重排发送 0。供应商答复或正式可执行费用上限闭合后，继续在原预算内完成正常链路对照。

## F-01：两道漏题发生在融合后的失效截断

复放通过原始文件摘要核验的归档，基线 42/42、候选 42/42 的四路 → RRF 融合结果及实际重排请求完全复现。使用的四个生产模块摘要均与候选登记相符；这是离线复放，不是新增 live 成绩。

两道题为 `public160-diagnostic-jpm-2025-cfi_investing-2025-12-31` 和 `public160-narrative-jpm-2025-1`。前者包含数值和正文子需求，后者为纯正文；二者的正文检索查询、目标来源相同，归为 **1 个检索来源问题家族**，注册题目分母仍保持 42。

| 观察项 | 两通道 ts_rank 基线 | 表格 BM25 / 正文 ts_rank 候选 |
|---|---|---|
| 目标正文 chunk | `e30b5109-abad-4ed7-864f-ead43ede4849` | 同左 |
| 正文词法名次 | 6 | 6 |
| 其他三路中是否出现这个 chunk | 否 | 否 |
| RRF 分 | 1/66 = 0.015151515151515152 | 相同 |
| 融合名次 | 33 | 36 |
| 失效链路送入原文核验 | 不在前十，未进入 | 不在前十，未进入 |
| 正常重排已冻结输入是否包含目标 | 是，下标 32 | 是，下标 35 |
| 最终交付中该正文来源 | 未命中 | 未命中 |

RRF（按各通道名次融合）采用四路等权相加，单路命中的目标缺少跨路累加优势。混合候选改变其他表格候选的顺序，目标自己的分数虽不变，相对名次从 33 降到 36。失效回落保留 RRF 顺序，只核验前十，再取有效前八，目标在原文核验之前已经被截断。来源评分器能核验并命中目标，所以现有证据不支持将本次漏题归因于原文来源校验失败。

对应生产位置：`backend/app/rag/rrf.py:fuse_channels`、`backend/app/rag/rerank_stage.py:RankingChain.effective_top`、`backend/app/rag/hydration.py:hydrate_ranking_chain`。逐臂证据见[漏题诊断 JSON](../evaluation/p3/hybrid-next-step-v1/miss-diagnosis.json)。

影响：最终命中两臂仍为 40/42；候选在这两题的 L2 排名有退步，不能用整体 MRR 提升掩盖。完整正文切片的 L2 配对为 2 题改善、2 题退步、23 题持平；L4 配对仍为 2 题改善、0 题退步、25 题持平。

建议另立失效回落候选，先在 Train 设计单路高位来源的保留或通道配额，再验证未参与选择的公开切片及原文核验和交付预算。本次不根据已暴露的两题调整权重或限额。仅扩大核验到前 20 仍不会包含这两个目标；前 40 包含目标也不等于最终前八会命中，尚无该策略交付实测。正常重排已经收到目标，能否将其提升到前十仍待真实模型对照，不提前推断。

## F-02：42 题 insufficient 的直接原因已确定

两臂各 42/42 道排名题均记录 `score_uncalibrated`，且 `calibration_ref=null`，实际评分路径为 `rrf`。直接原因是该路径没有适用校准，不是“42 道都没有召回”——每臂 L2 命中 42/42，最终命中 40/42。

对应生产位置：`backend/app/rag/evaluation.py:_check_text_support`，没有适用校准时明确返回 insufficient。下一轮校准须绑定候选、语料、评分路径与独立标注，并只用合格 Train 选择阈值，再验 Dev；不能手填阈值或套旧 ts_rank 校准来关闭充分性门。校准通过与最终证据是否完整仍须分别验收。

## 验证与复现

本次新增定向测试 **4 通过、0 失败、0 错误、0 跳过**，覆盖真实四路复放、伪造融合顺序、修改请求/删通道、after guard 失败拒绝发布。Ruff、格式和 mypy 通过；1 条已有第三方 Starlette 弃用警告。既有 50 项结果未受生产修改影响，本次未重跑，不能表述为本次全量通过。

从仓库根运行：

```powershell
& backend/.venv/Scripts/python.exe scripts/p3_hybrid_miss_diagnosis.py --evidence docs/evaluation/p3/hybrid-lexical-followup-v1 --output <不存在的结果文件.json>
```

测试在 backend 目录设置 `$env:PYTHONPATH=Split-Path (Get-Location) -Parent` 后运行 `python -m pytest tests/test_p3_hybrid_miss_diagnosis.py`。本次[JUnit](../evaluation/p3/hybrid-next-step-v1/checks/targeted.xml)、[检查摘要](../evaluation/p3/hybrid-next-step-v1/checks/checks.json)、[文件摘要](../evaluation/p3/hybrid-next-step-v1/files.sha256.json)独立保存；旧 197 文件证据包未覆盖。

本阶段完成费用条件复核和漏题定位。正常链路、适用评分校准、失效回落新策略及 P3 总验收仍开放；独立混合候选未晋级。
