# P3 空表头候选与不可比期间负例完整闭环

本轮修复剩余 3 次空表头概况候选降级及 6 条不可比期间负例状态。在 CentOS7 `192.168.100.128` 的登记公开 v4 目标，完成同一候选的固定 160 正例 + 42 负例实测：202/202 执行、错误 0，normal 202、degraded 0；来源组 203/203、完整正例 160/160，负例预期状态 42/42 且数值答案 0。正式 P3 业务验收仍开放。

| 项目 | 最终实际结果 |
|---|---|
| 请求 / 执行错误 / 通道失败 | 202/202 / 0 / 0 |
| 检索健康 | normal 202，degraded 0，failed 0 |
| 正例意图 / 路由匹配 | 160/160 / 160/160 |
| 来源组 / 完整正例 | 203/203 / 160/160；较上一同来源候选退步 0 |
| 直接事实身份与数值 / 计算数值、单位、比例及币种 | 69/69 / 11/11 |
| 负例无数值 / 预期状态匹配 | 42/42 / 42/42；不可比期间 6/6 |
| 全部交付原文片段范围核验 | 17105/17105；范围污染 0 |
| p50 / p95 请求耗时 | 4466.6125 ms / 10748.4050 ms |
| 全部单元 / 定向回归 | 3047/3047 / 115/115；失败、错误及跳过均为 0，108 项 integration 未选择 |
| 静态质量 | Ruff 415 文件检查及格式通过，4 个相关文件 Mypy 通过；正常提交钩子通过 |

| 正例类型 | 题数 | 完整题 | 来源组 |
|---|---:|---:|---:|
| diagnostic | 32 | 32/32 | 64/64 |
| narrative_single_hop | 40 | 40/40 | 40/40 |
| structured | 48 | 48/48 | 59/59 |
| table_single_hop | 40 | 40/40 | 40/40 |

| 负例类型 | 题数 | 预期状态匹配 | 数值答案数 |
|---|---:|---:|---:|
| ambiguous | 6 | 6/6 | 0 |
| incomparable_period | 6 | 6/6 | 0 |
| missing_fact | 6 | 6/6 | 0 |
| no_evidence | 6 | 6/6 | 0 |
| unknown_metric | 6 | 6/6 | 0 |
| unknown_unit | 6 | 6/6 | 0 |
| zero_denominator | 6 | 6/6 | 0 |

| 原降级题 | 本轮真实健康 | 必需来源 |
|---|---|---|
| `public160-table_single_hop-ashare-600036-2024-total_liabilities-2024` | degraded → normal | 完整 |
| `public160-table_single_hop-ashare-600519-legacy-107` | degraded → normal | 完整 |
| `public160-table_single_hop-ashare-600585-2024-total_assets-2024-12-31` | degraded → normal | 完整 |

融合前按同一允许文档范围回查真实源格，仅排除有真实数据格而无可引用原文表头的 intro。逐路诊断保存排除前数量、排除数量、规则版本及短额原因，原格/块/页完整性校验继续执行。本轮三题均由实际新响应得到 normal；旧降级收据保留。六条基期替代请求由现有指标词典确认发生额与时点余额不可比，全部返回 `insufficient`、原因 `period_incomparable`，不产出数值；其余 36 条负例也保持预期状态匹配。新增 17 项回归及实际九条定向响应见[代码交付](./2026-10-12-p3-runtime-fixes-code.md)。

最后完整轮次没有发生检索降级或通道失败。同候选的另一完整轮次执行 202/202、错误 0，健康分布为 {"normal": 191, "degraded": 11}；11 次均为向量接口子预算超时，原始诊断保留，来源组仍为 203/203、完整正例 160/160、负例状态 42/42。两轮累计超时降级 11/404，均为并发 2、请求预算 45 秒，共 404 个真实请求分别封存；代码、配置、模型、语料、问句及批准来源保持，上表完全取自最后一轮，没有选择性重跑或逐题拼接。最终健康恢复不能替代正式固定窗口的接口稳定性验收。

本轮只改检索运行期，沿用已完成的 24 份报告、72,630/72,630 向量、160/160 来源绑定。生产源码摘要 `23c38e9caf2dd19a1e131eb401b54ffb659ec52959a825301f32454e0103fb3b`，本轮检索候选源码摘要 `cc12316d283c2dce65371e315659300c8e8b4bc6d62f0e8503c4527f5dfb5d24`；与生产的 app 差异仅为 retrieve、numeric_requests 及新 source_eligibility 三个文件，生产收据不改签。完整语料摘要 `f79cb7cd813349a7162dda9aa57877251e61053080982e5630a5ba2d88d0d762` 在检索前后保持；绑定 Gold 摘要 `d9a00b7b6ed164736446b90015ef34202215c2f55093106c66225526329edf3d` 及 Adobe 三题批准更正包保持。执行源码和全部 202 原始响应已冻结并逐字节核验，问句、范围及分母均未改变。代码阶段本地提交 `17db349`，结果另作阶段提交，不 push。

检索健康 normal 表示执行链正常。当前未冻结校准的充分性分布为 {"sufficient": 48, "insufficient": 148, "ambiguous": 6}；来源全覆盖不是已校准的充分性通过。完整 Top-10 Recall、正式协议采纳、校准、私有管理员/宿主机隔离及密封验收仍待完成。负例实库前提 42/42，独立语义审批仅绑定指定五题，不能代签其余 37 题。私有 Holdout 未读取，正式 P3 尚未通过。

证据：[整轮成绩](../review/2026-10-12-p3-runtime-closure-evidence/summary.json)、[逐类分析及三题/六题前后结果](../review/2026-10-12-p3-runtime-closure-evidence/analysis.json)、[候选与政策版本](../review/2026-10-12-p3-runtime-closure-evidence/candidate.json)、[全部原始响应及执行脚本无损拆包](../review/2026-10-12-p3-runtime-closure-evidence/raw-public-index.json)、[文件摘要](../review/2026-10-12-p3-runtime-closure-evidence/files.sha256.json)。上一轮[完整来源结果](./2026-10-12-p3-complete-source-closure.md)保持原样。

复跑：设置 `FINTRACE_P3_PUBLIC_RUNTIME=public-v4-complete-source-20261011`，用已有批准 v4 绑定执行 `python scripts/p3_public_preaccept.py --binding <v4-binding-dir> --output <new-output-dir>`。输出拒绝覆盖历史包，运行凭证从忽略目录读取。
