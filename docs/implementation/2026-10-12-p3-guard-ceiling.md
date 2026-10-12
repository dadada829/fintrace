# P3 Phase A Task 6–7：共享校验与候选上限

公开 Task 5–7 工具、协议采纳、私有内容复核及新增附件资格已完成。
**Ceiling 的 Dev Narrative 未通过 95% 门槛；正式隔离与私有语料仍未齐，P3 未验收。**
本轮只使用已运行的 CentOS 7，没有启动或修改 VM、重摄入公开库或 push。

| 阶段 | 最终状态 |
|---|---|
| 协议采纳 | 既有 v0.3 原政策采纳；策略缺项 0，正式产物绑定仍缺 8 |
| Task 5 | [24 报告、13 表清单及 72,630 切片/向量快照完成](./2026-10-12-p3-corpus-manifest.md) |
| Task 6 | 实际重复读只读快照、共用上下文、前后数据/环境/代码/配置核验完成 |
| Task 7 | 全 160 公开正例登记分母；112 个适用检索组/题无排序上限测量完成，准入失败 |
| 私有独立复核 | 61/61，来源组 48/48，无效项 0；IBM 附件资格 1/1 |
| 私有生产与负例实库前提 | documents/chunks/facts 0/0/0；实库收据 0/21 |
| 管理员与宿主隔离 | 工程 root SSH 可用、CentOS VMX 可写；负责人执行脚本已准备，尚未执行 |

最终整轮结果如下。当前每个适用组对应一题，Recall 与 Complete 的分子/分母相同；
Overall 仅指这 112 个适用检索组/题，不冒充 160/200 题全业务验收。
48 条 Structured 不纳入词法上限；Diagnostic 的 Fact/Calc 组另属确定性数值门。
采用 gates 的 `registered_split_denominators`，逐 split/space 判定，汇总不能覆盖 Dev 未达标。

| 集合 / 证据类型 | Recall | Complete | 百分比 | 95% 门 |
|---|---:|---:|---:|---|
| Train Narrative | 45/45 | 45/45 | 100% | 通过 |
| Train Table | 25/25 | 25/25 | 100% | 通过 |
| Train 适用检索整体 | 70/70 | 70/70 | 100% | 汇总 |
| Dev Narrative | 25/27 | 25/27 | 92.5926% | **未通过** |
| Dev Table | 15/15 | 15/15 | 100% | 通过 |
| Dev 适用检索整体 | 40/42 | 40/42 | 95.2381% | 汇总 |
| Train/Dev Narrative 汇总 | 70/72 | 70/72 | 97.2222% | 汇总 |
| Train/Dev Table 汇总 | 40/40 | 40/40 | 100% | 汇总 |
| Train/Dev 适用检索整体 | 110/112 | 110/112 | 98.2143% | 汇总 |

两个 miss 均为 Dev 的招商银行同一披露来源：
`public160-narrative-ashare-600036-2024-1` 与
`public160-diagnostic-ashare-600036-2024-deferred_tax_assets-2024`。
原文和生产绑定有效；实际源切片严格查询不匹配、宽松查询匹配，但允许 Narrative
范围内有其他严格匹配，故线上“严格结果为空才回退”没有触发。
[逐项来源与实库过滤审计](../review/2026-10-12-p3-guard-ceiling-evidence/miss-audit.json)
记录 2/2 同一原因。未改问句、标签、来源、分母或门槛；没有采纳新的候选规则。
下一步应另立候选生成实验，再完整重跑；不能仅改 BM25 排序分数掩盖该过滤漏失。

共享校验只接受登记公开目标和只读角色，在实际前置校验完成后才发放上下文。
检索/来源装载复用 PostgreSQL 导出快照；退出时另开新快照校验，发生漂移则不发布有效报告。
清单、全部输入、来源定位、逐行内容、FTS、向量模型、候选代码、评测代码和配置均校验。
当前唯一候选上限入口强制此校验；未来正式排序/校准入口须接入同一上下文，不能传入一个
“已验证”布尔值替代实库检查。私有库尚无可核验语料，本项不宣称私有校验或 Phase A 正式退出。

无 rank LIMIT 的成员枚举结合原格绑定、文档/原页成对定位及真实块跨度，
每个成员从实际库装载来源并经过线上 hydration 与统一 `covers`。
正文和表格物理通道各自执行相同 scope/space/tsquery 及严格→宽松裁决；
线上纯文字 table row 转为 Narrative 的规则由 `_retrieval_items` 直接复用，
最终按真实交付证据类型计分。没有插入 Gold 引文或期望数值作为检索候选。

| 验证 | 最终精确结果 |
|---|---|
| 完整单元测试 | 3,069 通过；失败/错误/跳过 0/0/0 |
| 本轮定向测试 | 22 通过；失败/错误/跳过 0/0/0 |
| Ruff / 格式 | 检查通过；425 文件格式通过 |
| Mypy | 4 个工具文件通过 |
| 同数量内容变化实库探针 | text、content_tsv 各 1 项，共 2/2 触发拒绝；正式业务表写入 0 |
| 工程元数据权限实测 | 公开元数据与冻结容器相同；额外参数、任意 sudo、助手写权限 3/3 拒绝 |
| Windows 负责人脚本 | PowerShell 语法错误 0；实际执行 0 次，隔离未证明 |
| 用户既有/P4 保护文件 | 19/19 字节保持 |

元数据入口使用 guest 工程身份和 root-owned 固定助手，仅允许查询公开容器白名单字段；
不开放任意 Docker、参数、Env 或私有容器，不要求工程侧持有 root SSH。
助手源码摘要在每次校验中检查，并进入评测代码指纹。
原负责人 root SSH 保留；[独立 Windows 工程身份安排](../evaluation/p3/owner-host-isolation-v1.md)
及具体脚本已准备，但当前工程进程的管理员旁路仍需实际关闭并重新审计。

实际公开语料摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`，
检索候选摘要 `cc12316d283c2dce65371e315659300c8e8b4bc6d62f0e8503c4527f5dfb5d24`，
最终评测源码摘要 `3e0c0f2a5b0154ae0fcf20c2257d1bb06d0ddf7da03a59fcbc59d5b155609694`。
最终整轮使用工程只读元数据入口，前后指纹相同。工具对齐前遗漏合法成员/转换的两份
结果及负责人元数据入口整轮均独立保留，均不拼接进最终成绩。
旧完整检索 160/160 来源覆盖包含向量及排名，仍保留在[原记录](./2026-10-12-p3-runtime-closure.md)，
不替代本轮词法候选上限或正式 Top-10 指标。已有 Starlette/httpx 弃用提示保留，未改依赖锁。

证据：[最终报告](../review/2026-10-12-p3-guard-ceiling-evidence/report.json)、
[共享校验收据](../review/2026-10-12-p3-guard-ceiling-evidence/guard-receipt.json)、
[真实负向探针](../review/2026-10-12-p3-guard-ceiling-evidence/negative-probes.json)、
[权限审计](../review/2026-10-12-p3-guard-ceiling-evidence/isolation-audit.json)、
[宿主实际访问](../review/2026-10-12-p3-guard-ceiling-evidence/host-vm-audit.json)、
[执行工具无损归档](../review/2026-10-12-p3-guard-ceiling-evidence/executed-tools-index.json)、
[质量结果](../review/2026-10-12-p3-guard-ceiling-evidence/quality.json)。

复跑：显式选择 `FINTRACE_P3_PUBLIC_RUNTIME=public-v4-complete-source-20261011`，
使用工程账户自己的 `~/.ssh/fintrace_engineer`；当前准备环境需显式设置
`FINTRACE_P3_PUBLIC_METADATA_SSH_KEY` 为现有授权工程密钥路径，不回落 root。
执行 `scripts/p3_filter_ceiling.py --manifest <Task5 manifest.json> --binding <v4 binding>
--gates docs/evaluation/p3/protocol-adopted-v1/gates.json --output <新目录>`。
Task 5 清单目录须包含按归档偏移逐字节恢复的 chunks.jsonl 及原 files.sha256.json；
完整性不符、旧输出目录或环境/源码漂移均拒绝发布。
