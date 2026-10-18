# P4 真实接入准备：供应商能力与 P3 只读入口核查

2026-10-17，承接 P4-A/OQ9 与 P4-B 代码交付。用户授权继续下一步，并要求自行查找现有 P3 配置。
本轮完成零模型调用核查、真实只读连接探测及不可执行的试跑草案；两项正式接入门继续开放。

## 核查结果

| 项目 | 本轮实际结果 | 结论 |
|---|---|---|
| 本地模型配置 | env＋config.yaml 的两路端点、模型与预期一致，凭据存在；未读取数据库动态覆盖 | 可准备这两个型号的试跑；不是运行时全部配置验收 |
| 官方公开资料 | 保存价格、embedding、rerank、账单说明四份原始页面及 SHA-256 | 可重放价格提取；没有调用模型 API |
| 真实公开 P3 只读入口 | 4/4 连接通过，实际数据库/角色/只读事务及迁移版本匹配登记 | 已有配置可复用为独立审计入口，不需要先新建账号 |
| 角色权限 | 四个库各检查 public 下 17 张表：可读、无表写权限、无 RLS；角色无管理特权、无建库/建 schema 权限 | 身份/权限前置检查通过；没有执行 DDL/DML 或读取评测正文 |
| P4 接线 | workflow 关闭；检索 manifest 和专用只读 DSN 均未配置 | 保持默认状态，不把评测库挂为 P4 检索源 |
| 新模型调用 | 0 | 只读元数据探测没有费用试跑 |

[机器汇总](2026-10-17-p4-supplier-audit-evidence-v2/summary.json)、
[公开资料与配置核查](2026-10-17-p4-supplier-audit-evidence-v2/audit.json)、
[P3 身份/权限结果](2026-10-17-p4-supplier-audit-evidence-v2/p3-readonly.json)。
首次资料采集另存于 `2026-10-17-p4-supplier-audit-evidence/`，正式结果采用 v2，不覆盖旧采集。

## 供应商能力：已知与未证实

| 能力 | 官方资料与本次观测 | P4 判定 |
|---|---|---|
| BAAI/bge-m3 价格 | 官网公开数据：输入/输出每百万 token 均为 ¥0 | 当前报价免费；token 预算仍需计量，不跳过账本 |
| Qwen/Qwen3-Reranker-8B 价格 | 官网公开数据：输入 ¥0.28/百万 token，输出 ¥0/百万 token | 单价已取得；执行前重新核对，不能借用海外站美元报价 |
| embedding 输入限制 | API 文档明确 BGE-M3 单输入最大 8,192 token | 可作为待实测能力资料；没有将字符或 UTF-8 字节数换算成 token |
| embedding 回执 | 文档列出 usage 的 prompt/completion/total 字段 | 与当前 `embedding-usage-v1` 对照；仍缺本轮真实回执 |
| rerank 回执 | 文档区分 meta.tokens 与 meta.billed_units | 当前按前者计 token；不能把两组计量或 search_units 混算 |
| rerank 总上界 | 价格页给出 32,768 上下文；未取得 query-document 对含模板、特殊 token、output 的**总计费硬上界** | 不直接填入已验证的 tokens_per_input；未生成 verified=true 的运行能力 |
| 追踪与恢复 | 文档说明 X-Trace-Id／响应追踪标识用于排障 | 不证明幂等或同步回执查询；不配置项目自定义 `/receipts` 适配器 |
| 失败收费与对账 | 本次已查资料未充分说明同步失败/超时的收费和逐请求对账保证；账单 FAQ 指向控制台 | 错误不记零；保持 unknown 和预留，不盲重发；控制台账单不等同机器查询协议 |

来源：[官方价格页](https://www.siliconflow.cn/pricing)、
[embedding API](https://docs.siliconflow.cn/docs/api/embeddings-post)、
[rerank API](https://docs.siliconflow.cn/docs/api/rerank-post)、
[账单 FAQ](https://api-docs.siliconflow.cn/docs/userguide/faqs/misc_finance)。
价格来自 HTML 内公开 Flight JSON 中的准确型号、币种、单位和明细价格；脚本不执行网页 JS。
模型缺失、重复、币种/单位/状态变化、引用缺失/成环或明细与展示价冲突都会拒绝提取。
本轮没有联系供应商，也没有把官方示例当成真实服务回执。

继续采用现有型号准备验收；没有因 BGE reranker 免费而替换现有 Qwen 排序模型。
当前缺口是计量证据，不能通过换框架解决。

## 可审阅的试跑草案

[完整请求与 body 摘要](2026-10-17-p4-supplier-audit-evidence-v2/trial-proposal.json)已生成，
schema 为 `p4-supplier-trial-proposal-v1`；它不是可加载的 RetrievalManifest，也没有发送入口。

| 请求 | 输入 | 物理发送上限 |
|---|---|---|
| embedding-single | 一句合成普通文本 | 1 |
| embedding-batch | 两句合成普通文本 | 1 |
| rerank-single | 一条 query＋一篇合成文档 | 1 |
| rerank-pair | 一条 query＋两篇合成文档 | 1 |

总上限 4 次，串行、零重试、每请求超时 30 秒；每段文本最多 256 UTF-8 字节，不截断文本。
不加载真实语料、Train/Dev 或 Holdout。任意 HTTP 错误、用量缺失、未知或越界立即停止。
当前通用客户端配置有 3 次重试，不能直接用通用探活命令执行这份零重试草案。

拟申请费用上限 **¥0.05**，目前未经申请或批准。
只有假定 embedding 每输入总用量不超过 8,192，rerank 每对总用量不超过 32,768，
且没有其他收费项/最低收费时，按较高的输入/输出单价计算为 **¥0.02752512**。
这是条件演算，**不是已验证的最坏费用**；机器字段 `verified_worst_case_cost_cny=null`。

执行前须补齐总量硬上界及计价口径的官方依据，再冻结真实能力和费用并取得付费授权。
四个小样本只能检验字段、批次计量与关联标识，不能凭少量正常响应证明所有输入的硬上界，
也不替代 P4 端到端、错误收费或 P3 质量验收。无查询能力时保守挂起是明确可选行为，
不为通过验收虚构供应商查询接口。

可交由供应商确认的具体问题：

1. Qwen3-Reranker-8B 对 N 个文档的计费 token 如何包含每次重复的 query、默认指令、特殊符号和输出？能否提供按文档对限制总用量的服务端硬上界？
2. 400/429/5xx、连接中断和客户端超时分别如何计费？是否支持按 trace ID 获取不可变的逐次 usage 回执；若支持，接口、保存期和查询收费是什么？

## 找到的 P3 入口及剩余工作

登记来自 [p3_public_runtime.py](../../scripts/p3_public_runtime.py)，只读取各文件中的
`FINTRACE_P3_READ_DATABASE_URL`，没有使用 ingest 写账号或主库 postgres 账号。

| 登记 | 本地凭据文件 | 实际只读核查 |
|---|---|---|
| legacy-v1 | `backend/var/p3-eval/runtime.env` | 通过 |
| public-v2-20261011 | `backend/var/p3-eval-v2/runtime.env` | 通过 |
| public-v3-sourcefix-20261011 | `backend/var/p3-eval-v3/runtime.env` | 通过 |
| public-v4-complete-source-20261011 | `backend/var/p3-eval-v4/runtime.env` | 通过 |

P3 的 CorpusManifest 与 P4 的 EnvironmentBinding 是两种协议，不能直接改名互换。
本轮未生成新的全表冻结基线，未验证历史全表内容未变，未签署隔离门通过。
后续应为已登记的保护目标分别准备 `purpose=p3-protected-audit` 的 EnvironmentBinding，
并用现有 [独立审计工具](../../scripts/p4_oq9_protected_snapshot.py)在实际 P4 验收前后比较。
还需登记 schema 外部的 FTS 函数、扩展和部署依赖；不能只比较 public 表摘要。
私有 Holdout 不在这四个公开入口内，本轮未读取其内容，也不扩大这些角色权限。

这些评测库只作为**被保护目标**，P4 检索读取源仍应是另行登记的业务/验收副本。
默认接线禁止检索动作连接 eval/frozen 库；不会把已找到的 DSN 自动写进运行配置。

## 工具与验证

新增 [公开能力核查工具](../../scripts/p4_oq9_supplier_audit.py) 与
[P3 只读入口探针](../../scripts/p4_oq9_p3_readonly_probe.py)，输出均独占创建，不覆盖历史。
前者只 GET 四个固定公开页面，后者只连接四个登记的公开读角色；均不输出凭据。
后者在连接前校验完整目标和读角色，错误只记类型/SQLSTATE。

本次 56 项聚焦单元测试通过、0 失败/跳过，包括新增 15 项核查用例及原 OQ9 usage/wiring 回归；
覆盖价格单位/币种/重复模型、循环引用、条件费用精确计算、凭据不外传、无模型 POST、
错误角色/目标在连接前拒绝。Ruff 通过，3 文件格式通过，2 个工具 mypy 通过。
运行源码仍与上轮 188 份清单逐项一致；不将历史全项目/崩溃矩阵成绩重记为本轮重跑。

从 backend 目录复跑，使用不存在的新目录/文件：

```powershell
$env:PYTHONPATH = (Resolve-Path ..).Path
$env:PYTHONIOENCODING = 'utf-8'
& .venv/Scripts/python.exe ../scripts/p4_oq9_supplier_audit.py --out ../docs/implementation/p4-supplier-audit-rerun
& .venv/Scripts/python.exe ../scripts/p4_oq9_p3_readonly_probe.py --out ../docs/implementation/p4-supplier-audit-rerun/p3-readonly.json
& .venv/Scripts/python.exe -m pytest tests/test_p4_oq9_supplier_audit.py tests/test_p4_oq9_usage.py tests/test_p4_oq9_wiring.py -o addopts='' -q
```

未 commit、未 push；没有启用付费试跑、P4 检索或生产工作流。
