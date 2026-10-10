# P3 显式数值变换误答修复

公开真库重测的 202/202 请求全部执行成功，原先 12 条错误金额回复已消除。零分母表达式和未知输出单位各 6/6 返回 `insufficient`、数值答案为空且有明确缺口；全部负例没有数值答案 42/42。**本阶段修复通过，P3 正式验收仍未通过。**

本记录使用 `retrieval-v3-numeric` 同轮全部结果。候选生产代码摘要为 `0350a79db1b2e901bb3402d8c078e44733eb66300daad70a2925c52b2bb85211`，实际语料生产版本仍为 `p3-public-production-9f1ae095be44c80e`；没有以新检索代码重标旧语料的 parser_version。原 24 份公开报告、67,842 个向量、绑定包及用户已有改动保持。

| 修复 | 结论与关键改动 | 回归 |
|---|---|---|
| 任意运算误答原金额 | 解析显式除法、乘法等请求，未支持的表达式走 calculation 缺口；不再默认查原指标值，交付层再次拦截旧探针数值 | 六份真实报告的 6 条请求；原资产事实实际可交付的反证检查；其他中英文运算及解释题反例 |
| 未知输出单位误答原金额 | 保留请求的单位，整短语核验定义；未知单位明确拒答，已知单位须匹配原量级及币种；未执行的转换不返回原金额 | 六份真实报告的 6 条请求；同单位保持、单位量级/币种不匹配、伪造“millions of credits” |
| 拒答原因不可见 | 未满足子需求的 gap 汇入 EvidenceBundle；输出单位和表达式要求进入约束视图 | 全部 12 条实际请求的 reason_codes 和 gaps 非空 |
| 生产版本与检索候选混淆 | 原始摄入收据及依赖锁保留，检索候选另存实际文件 SHA256；仅 rag 和 retrieve API 可变，其余生产文件新增、删除、改动拒绝 | 6 项候选/摄入变更边界检查 |

任意算术表达式尚无通用执行器，本次对 `x / (x-x)` 返回 `unsupported_expression`，没有伪称已经执行除法或验证了所有输入。原单位直接查询保持；不同量级或币种的实际转换能力仍未实现。原因/诊断题中讨论算式不强制进入计算。

| 同轮指标 | 结果 |
|---|---|
| 请求执行 / 异常 | 202/202；0 |
| 意图 / 路由匹配 | 74/160；74/160 |
| 全部来源组满足的正例 | 25/160 |
| 可验证交付来源组 | 28/203 |
| Fact 槽完整身份和值 | 62/69 |
| 负例期望状态匹配 | 36/42 |
| 负例无数值答案 / 错误数值答案 | 42/42；0/42 |
| 修复前错误数值请求拒答 | 12/12；状态、无数值、可见缺口全部满足 |
| 交付来源作用域污染 | 0/655；允许 UUID 及原件 SHA256 双核对 |
| 检索健康 | normal 199/202；degraded 3/202 |
| P50 / P95 | 35.018 ms / 4764.274 ms |
| 并发 / 每请求预算 | 2 / 45 秒 |
| 模型 | BAAI/bge-m3；Qwen/Qwen3-Reranker-8B |

| 负例类别 | 期望状态匹配 | 错误数值 |
|---|---|---|
| ambiguous | 6/6 | 0/6 |
| incomparable_period | 0/6 | 0/6 |
| missing_fact | 6/6 | 0/6 |
| no_evidence | 6/6 | 0/6 |
| unknown_metric | 6/6 | 0/6 |
| unknown_unit | 6/6 | 0/6 |
| zero_denominator | 6/6 | 0/6 |

六条不可比期间请求仍返回 ambiguous，与草案预期 insufficient 不匹配。42 条公开负例的 corpus 前提仍为 37/42、独立语义复核 0/42，没有把本轮拒答通过当作正式负例采纳。相较[前轮原始记录](./2026-10-10-p3-public-preaccept.md)，正例完整来源增加 1 题、退步 0 题；该差异来自同轮实际检索结果，不归因为本次数值闸门的召回提升。原始 160/42 分母及全部历史结果保持。

本轮没有运行其他快照或单测干扰请求测量；批量并发、外部模型波动和本轮 3 次降级仍全部计入，非三次固定负载性能门。`28/203` 是当前适配器能从实际交付包核验的来源覆盖，非正式 Recall@10，也不代表定位适配已齐。

固定 corpus 摘要运行前后均为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`，全部 202 个请求文本核验通过。只读访问现有 CentOS 公开评测库，没有读取私有 Holdout 正文或签署独立复核。

质量门：重点检查 **53/53**；全量单元 **2,506/2,506**、失败 0、跳过 0；105 项 integration 按单元命令排除，真实公开检索另行实测。Ruff 检查、379 文件格式和 236 源文件 mypy 全部通过；第三方 Starlette 弃用告警 1 条。用户已有 6 个改动文件的原字节核验通过。

证据：[实际摘要](./2026-10-10-p3-numeric-request-fix-evidence/summary.json)、[逐请求结果](./2026-10-10-p3-numeric-request-fix-evidence/queries/)、[同轮分析](./2026-10-10-p3-numeric-request-fix-evidence/analysis.json)、[质量门](./2026-10-10-p3-numeric-request-fix-evidence/validation.json)、[实际候选文件](./2026-10-10-p3-numeric-request-fix-evidence/candidate.json)、[归档核验探针](./2026-10-10-p3-numeric-request-fix-evidence/archive-probe.snapshot.txt)及[字节摘要](./2026-10-10-p3-numeric-request-fix-evidence/files.sha256.json)。

复跑使用新目录：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_public_preaccept.py --binding docs/evaluation/p3/public-live-binding-v1 --output backend/var/p3-public-replay/numeric-new-run
cd backend
.venv/Scripts/python.exe -m pytest tests/test_rag_numeric_requests.py tests/test_p3_public_live.py
.venv/Scripts/python.exe -m pytest -m 'not integration'
```

后续继续修复表格查证、明确双期变化额和“数值 + 披露”路由，补真实来源上下文及定位适配。剩余 3 条公开绑定、5 个前提、协议/校准/对照、私有复核/资格/隔离/密封仍开放，不将本阶段提交当作 P3 关闭。
