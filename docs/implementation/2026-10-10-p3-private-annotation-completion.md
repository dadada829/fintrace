# P3 私有补标：已填入 18 项，IBM 六项仍待补充来源资格

已在真实 CentOS 7 的原工作区新增 **11 道正例、7 个负例，共 18/24 项**。当前正例 **34/40**、负例 **21/21**，独立复核仍为 **0**。剩余六项均为 IBM：Structured 2、Table 2、Diagnostic 2；本次不把额外财务附件自动登记为已获负责人未见资格，正式 Task 4 保持开放。

| 最终有效核验 | 结果 |
|---|---:|
| 正例类型 Structured / Table / Narrative / Diagnostic | 10 / 8 / 10 / 6 |
| 七类负例 | 每类 3；合计 21 |
| 新填入 / 原有工作项原字节保持 | 18 / 37 |
| 本轮原空白项备份 / 原来源目录备份 | 18 / 1 |
| 冻结原件字节核对 | 6/6 |
| 原件单元独立回读 / 不一致 | 344/344 / 0 |
| 必需来源组 / 无效工作项 | 40/40 通过 / 0 |
| 独立复核 / 实库负例前提收据 | 0 / 0 |
| root-owned 0600 工作区文件 / 目录权限 | 63/63 / 0700 |
| UID 1000、1001、1002 普通读取拒绝 / 执行错误 | 189/189 / 0 |
| 定向回归 / 完整单元测试 | 19 / 2,442 通过；失败、错误、跳过均 0 |
| 私有库 documents / tables / chunks / facts | 0 / 0 / 0 / 0 |
| 正式 namespace / 候选与评分启动 | 0 / 未启动 |

新定位规则从原页字形取得无边框报表金额、行标签和期间，区分合并与公司/银行列；相对“本年/上年”列仅在同一报表原页声明报告年份时解释，原引文保持列的实际文字。出处、单位或列上下文不符时拒绝，未定位项继续保留。公开工商银行原件裁页及固定数值 golden 验证集团口径和原件回读；没有用私有正文建立公开测试。

增量填入只接受空白项，原题、原复核声明及原来源单元必须保留；替换失败回滚。原 37 项已逐字核对未变。七个新负例使用真实资产与收入输入；新增歧义例明确未选择财务指标，真实同一输入减自身构成零分母，未把空白源格当零。原 14 项负例种子证明保留，新版包含全部 21 项证明；它们仍是草案，完整 corpus 前提没有验证。

当前私有版本为 `/root/fintrace-p3-holdout/annotation-ai-draft-v15`；工作区保持 `annotation-workspace-v1`。复核册、原始备份、Gold 和来源目录均留在 VM，见[当前复核入口](../evaluation/p3/private-annotation-assist-v1/guide.md)。Gold 摘要为 `2260309e06129df7ba1524526200183f28af46786c67ae5666a1ee6787dc668f`，工作区来源目录摘要为 `637d7e32dc364a928adbc46d5137a3bc0e6c874a3b8ec707c95243fe3b209fce`。

IBM 原主文件把财务报表引用到同一 SEC 提交的[官方财务附件](https://www.sec.gov/Archives/edgar/data/51143/000005114325000015/ibm-20241231_d2.htm)。附件已下载到 VM 私有目录 `annotation-source-supplements-v1`，原主文件未替换；字节数 **4,853,153**，SHA256 为 `141b66f3a6580cd937f0f104dd9f47394ef9c0d38fd68a6908cc6fd1bc1571b9`，原生 XBRL 包含四类受支持财务概念。该附件未自带主文件的期间/年度声明，后续须验证并记录同一 filing 的父声明关联；历史使用、许可和家族确认仍待负责人真实答复。`Qualification` 绑定来源摘要，旧主文件的收据不能自动替代新附件资格。尚未改写来源 roster、分配、资格或任何审批记录。

`192.168.100.128` 的实际系统已核实为 CentOS Linux 7，原报告、v4 草案与本轮结果均在该 VM。宿主机当前运行的是 `D:\VMimages\CentOS7-1\CentOS 7 64 位.vmx`。此前误发 Ubuntu VM 启动命令已向用户说明，此后仅通过既有 SSH 地址工作，没有继续启动其他 VM。root SSH、账号和数据库权限未改，工程管理员及宿主机隔离缺口仍在。

实际证据：[执行](./2026-10-10-p3-private-annotation-completion-evidence/annotation-ai-draft-v15-execution.json)、[填入](./2026-10-10-p3-private-annotation-completion-evidence/annotation-ai-draft-v15-promotion.json)、[VM 核验](./2026-10-10-p3-private-annotation-completion-evidence/audit-v1/audit.json)、[质量门](./2026-10-10-p3-private-annotation-completion-evidence/quality-v5/quality.json)、[财务附件准备](./2026-10-10-p3-private-annotation-completion-evidence/ibm-supplement-preparation-v2.json)、[附件声明缺口](./2026-10-10-p3-private-annotation-completion-evidence/supplement-profile-v1.json)。早期失败和未完成试跑保留，正文仅采用最终已填入版本。没有运行 seal、候选或评分，没有回传私有正文、问题、答案或逐题错误；本阶段本地提交，不 push。
