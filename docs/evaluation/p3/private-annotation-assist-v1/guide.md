# VM 内私有辅助标注与复核入口

当前 **40/40 道正例、21/21 个负例草案**，均已写入 CentOS 的 `annotation-workspace-v2`。正例类型为 Structured 12、Table 10、Narrative 10、Diagnostic 8；七类负例各 3。独立复核仍为 0，完整 corpus 负例前提未验证，正式 Task 4 尚未关闭。

根目录：`/root/fintrace-p3-holdout`；当前草案版本为 `annotation-ai-draft-v19`。本轮使用你已授权的 IBM 官方财务附件补齐结构化、表格、诊断各 2 道题。附件保留独立文件摘要，与主文件同一次 SEC 申报；主文件的年度、期间及共享 XBRL 上下文均从原字节核验。数值和表格引用指向附件本身；诊断题的风险段落仍指向主文件，各自记录真实来源。

原 `annotation-workspace-v1`、原六份报告和原 55 个已有草案保持原字节。新工作区由原工作区复制建立，只填入 6 个空白项；它们的原空白字节及旧来源目录备份在 `annotation-ai-draft-v19/promotion-backup`。全部来源目录在新工作区 `sources.json`，附件关联证明在当前草案 `source-part-declarations.json`。预登记仍为六份 Holdout 报告，附件是同一报告的额外物理源文件，未扩大报告分母或修改公开 160 题。

负责人在 CentOS root 控制台查看：

```bash
less /root/fintrace-p3-holdout/annotation-ai-draft-v19/review.md
```

复核册包含实际问题、答案/单位、财务身份、必需组、原引用及定位。按冻结指南对照原件逐条核对；自动 DOM/PDF 字层回读已完成，独立语义/人工复核状态仍为 pending。每项实际独立复核后，才填写真实复核者及绑定 Case/NegativeControl 规范化内容的 `canonical_sha256`，将 `review.status` 改为 `reviewed`。

本次“你使用啊”的授权已登记为附件草案使用凭据；没有签署新增附件字节的历史未见资格声明。`source_parts.qualification_status` 保持 `owner_history_confirmation_pending`，来源部件仅进入私有草案；补充资格未齐时，工作区拒绝声明全部完成及组装。未来须将真实新增资格关联进正式来源计划后再推进正式封存。

负例的真实原件输入种子及零分母推导在 `negative-source-predicates.json`；完整允许文档和实际 corpus 的前提验证仍待执行，`live_corpus_predicate_verified=false`。所有问题的生产 binding 仍为 unbound。

核验入口已更新到同一工具版本：

```bash
bash /srv/fintrace-p3-annotation-assist-eae60a92e98c4fa7/owner-workspace check
```

当前返回退出码 2，报告 40 条正例、21 条负例、48/48 必需来源组通过、无效项 0、独立复核 0、负例实库收据 0。未复核组装返回退出码 1。这些退出码保留未完成的正式条件。

文件保持 root-owned 0600，目录 0700。正文、问题、答案、Gold、复核册及逐项错误留在 CentOS；仅回传聚合计数与摘要。本轮没有运行候选、seal 或评分，没有修改 SSH、账号、数据库权限或启动其他 VM。工程管理员与宿主机隔离缺口仍在。

实际结果见[IBM 六项补齐记录](../../../implementation/2026-10-10-p3-ibm-annotation-completion.md)。[前轮 18 项补标记录](../../../implementation/2026-10-10-p3-private-annotation-completion.md)保留当时状态。
