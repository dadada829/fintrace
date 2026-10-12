# VM 内私有辅助标注与复核入口

当前 **40/40 道正例、21/21 个负例草案、61/61 独立内容复核**，当前工作区为 CentOS 的 `annotation-workspace-v4`。正例类型为 Structured 12、Table 10、Narrative 10、Diagnostic 8；七类负例各 3。IBM 附件资格 1/1 已确认；负例实库收据仍为 0/21，隔离条件未齐，正式 Task 4 尚未关闭。

根目录：`/root/fintrace-p3-holdout`；当前草案版本为 `annotation-ai-draft-v19`。本轮使用你已授权的 IBM 官方财务附件补齐结构化、表格、诊断各 2 道题。附件保留独立文件摘要，与主文件同一次 SEC 申报；主文件的年度、期间及共享 XBRL 上下文均从原字节核验。数值和表格引用指向附件本身；诊断题的风险段落仍指向主文件，各自记录真实来源。

原 `annotation-workspace-v1`、原六份报告和原 55 个已有草案保持原字节。新工作区由原工作区复制建立，只填入 6 个空白项；它们的原空白字节及旧来源目录备份在 `annotation-ai-draft-v19/promotion-backup`。全部来源目录在新工作区 `sources.json`，附件关联证明在当前草案 `source-part-declarations.json`。预登记仍为六份 Holdout 报告，附件是同一报告的额外物理源文件，未扩大报告分母或修改公开 160 题。

负责人在 CentOS root 控制台查看：

```bash
less /root/fintrace-p3-holdout/annotation-ai-draft-v19/review.md
```

复核册包含实际问题、答案/单位、财务身份、必需组、原引用及定位。负责人已回复“通过”，绑定册摘要 `e9db731808c32f21346bcf5cdbeb51deb01d5e40d918dbbf0f85703cb8dc1d2a`。v3 将各项 `review.status` 登记为 `reviewed`，并绑定实际 Case/NegativeControl 的规范化内容摘要；v2 的 pending 历史字节保留。

负责人另已回复“通过”，确认新增附件在辅助标注前的历史未见、项目许可和同一家族资格，绑定附件摘要 `141b66f3a6580cd937f0f104dd9f47394ef9c0d38fd68a6908cc6fd1bc1571b9`。v4 使用独立 `source-part-qualification.json` 校验，原冻结元数据中的 pending 声明保留。正式封存还需将该收据关联进正式来源计划。

负例的真实原件输入种子及零分母推导在 `negative-source-predicates.json`；完整允许文档和实际 corpus 的前提验证仍待执行，`live_corpus_predicate_verified=false`。所有问题的生产 binding 仍为 unbound。

核验入口已更新到同一工具版本：

```bash
bash /srv/fintrace-p3-annotation-assist-eae60a92e98c4fa7/owner-workspace check --workspace annotation-workspace-v4
```

当前检查仍返回退出码 2：40 条正例、21 条负例、48/48 来源组、无效项 0、独立复核 61、附件资格已齐，但负例实库收据为 0，因此仍拒绝组装与正式完成。

文件保持 root-owned 0600，目录 0700。正文、问题、答案、Gold、复核册及逐项错误留在 CentOS；仅回传聚合计数与摘要。本轮没有运行候选、seal 或评分，没有修改 SSH、账号、数据库权限或启动其他 VM。工程管理员与宿主机隔离缺口仍在。

本次收据及精确结果见[协议采纳与私有复核登记](../../../implementation/2026-10-12-p3-policy-private-review.md)。[IBM 六项补齐记录](../../../implementation/2026-10-10-p3-ibm-annotation-completion.md)与[前轮 18 项补标记录](../../../implementation/2026-10-10-p3-private-annotation-completion.md)保留当时状态。
