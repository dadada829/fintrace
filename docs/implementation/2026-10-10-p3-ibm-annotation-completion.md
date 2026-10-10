# P3 IBM 六项补齐：私有 40 正例与 21 负例草案内容齐全

按用户“你使用啊”的授权，在真实 CentOS 7 内使用 IBM 同次 SEC 申报的官方财务附件，新增结构化、表格、诊断各 2 道正例。此前剩余 24 项已全部补齐：前轮 11 正例/7 负例，本轮 6 正例。当前私有正例 **40/40**、负例 **21/21**；加上既有公开 160 条正例，200 条正例内容已齐。私有独立复核仍为 **0**，正式 Task 4 尚未关闭。

| 最终有效核验 | 实际结果 |
|---|---:|
| Structured / Table / Narrative / Diagnostic | 12 / 10 / 10 / 8 |
| 七类私有负例 | 每类 3，合计 21 |
| 本轮新填入 / 原有工作项原字节保持 | 6 / 55 |
| 原工作区文件原字节保持 / 原报告摘要一致 | 63/63 / 6/6 |
| 原件及附件摘要核对 | 7/7 |
| 原件单元回读 / 不一致 | 405/405 / 0 |
| 必需来源组 / 无效工作项 | 48/48 通过 / 0 |
| 独立复核 / 负例实库前提收据 | 0 / 0 |
| root-owned 0600 工作区文件 / 目录权限 | 63/63 / 0700 |
| UID 1000、1001、1002 普通读取拒绝 / 执行错误 | 189/189 / 0 |
| 原六份及附件 root-owned 0600 | 7/7 |
| 定向回归 / 全部单元测试 | 45 / 2,453 通过，失败/错误/跳过均 0 |
| 私有库 documents / tables / chunks / facts | 0 / 0 / 0 / 0 |
| 正式 namespace / 候选、seal、评分启动 | 0 / 未启动 |

IBM 的主文件和[财务附件](https://www.sec.gov/Archives/edgar/data/51143/000005114325000015/ibm-20241231_d2.htm)构成同一次 Inline XBRL 申报。附件没有独立 DEI 年度声明及 XBRL 资源；核对原始主文件链接、双方摘要、同一主体/申报/家族后，读取主文件原年度、期间、单位和上下文。附件的 1,124 个数值上下文引用及 14 个单位引用均在主文件中解析；缺失引用、上下文冲突、错误主体/期间/家族/申报或摘要都拒绝。数值真值及行/列出处仍来自附件原格，原附件字节未改，也未注入合成声明。

新增附件使用独立 document ID 和真实 SHA256，源格引用绑定附件；诊断题同时引用附件财务格和主文件风险段落。它是同一报告的源部件，六份 Holdout 报告、原 14/10/6 报告计划及公开 160 题不变。附件资格状态为 `owner_history_confirmation_pending`；本次使用授权已经登记，没有代签其历史未见资格或独立复核。含待资格部件的工作区保留未完成状态并阻止组装。

新工作区为 `/root/fintrace-p3-holdout/annotation-workspace-v2`，由 v1 复制建立。原 v1 的 63 个文件及原六份报告保持；已有 55 项内容逐字保留，仅填入六个空白项，备份旧来源目录及六份原空白字节。原 344 个来源单元和上下文须在新目录中原样保留，增量来源不覆盖原出处。私有源核验显示 48/48 必需组通过，未复核 check 退出 2、assemble 退出 1，保持正式条件未齐的拒绝路径。

当前私有草案为 `annotation-ai-draft-v19`。Gold SHA256：`382c4ee48829b4629e7a735b942388e51f0db10048e9b439061dc4be885c7845`；工作区来源目录 SHA256：`3999f16f9602040ebfbfe563b02ec1a9f27800dc0191413baa73b0a352215606`。复核册、逐题内容、源部件父声明证明、Gold、错误及备份均留 CentOS；工程环境仅保存聚合证据。[负责人复核入口](../evaluation/p3/private-annotation-assist-v1/guide.md)已更新到同一代码工具版本。

Ruff、371 文件格式、232 源文件 mypy 及依赖锁检查通过。11 条新增回归基于真实公开 NVIDIA 原件变异复现缺 DEI/共享资源形态，并明确标明测试链接变异；没有编造财务数值，也没有把测试链接当作真实下载/资格证据。公开原件回归和 v2 部件元数据 golden 通过；完整单元测试有 105 条实库集成测试未选择，本阶段没有重跑它们。保留既有 Starlette/httpx 弃用告警。

实际证据：[生成](./2026-10-10-p3-ibm-annotation-completion-evidence/annotation-ai-draft-v19-execution.json)、[增量填入](./2026-10-10-p3-ibm-annotation-completion-evidence/annotation-ai-draft-v19-promotion.json)、[VM 核验与保留证明](./2026-10-10-p3-ibm-annotation-completion-evidence/audit-v1/audit.json)、[质量门](./2026-10-10-p3-ibm-annotation-completion-evidence/quality-v3/quality.json)、[固定公开工具包](./2026-10-10-p3-ibm-annotation-completion-evidence/build-eae60a92e98c4fa7.json)。此前失败或旧版本快照保留，最终数字只采用 v19 已填入结果。

下一步是新增附件的真实来源资格、61 项私有内容独立复核、21 项负例完整 corpus 前提核验及生产 binding；协议采纳和正式隔离仍开放。本轮仅连接 `192.168.100.128` 的 CentOS，没有启动其他 VM，也没有改 SSH、账号或数据库权限。本阶段本地 commit，不 push。
