# VM 内私有辅助标注与复核入口

已实际执行原件辅助标注：当前为 **34/40 道正例、21/21 个负例草案**。它们已写入 VM 的 `annotation-workspace-v1`，所有复核保持 pending；独立复核为 0，完整 corpus 负例前提未验证。尚缺 IBM 的 6 道正例：结构化、表格、诊断各 2 道，不能宣称完整密封。

根目录：`/root/fintrace-p3-holdout`。当前版本为 `annotation-ai-draft-v15`。原报告仍位于 `incoming`；原工作项的完整字节备份在 `annotation-ai-draft-v15/promotion-backup`，新来源目录在工作区的 `sources.json`。前版草案保留，不覆盖；原 37 项保持原字节，本版只备份并填入 18 个原空白项，同时备份旧来源目录。

负责人在原 root 控制台执行：

```bash
less /root/fintrace-p3-holdout/annotation-ai-draft-v15/review.md
```

复核册包括实际问题、数值/单位、财务身份、必需组、原引用及定位。对照原报告逐条确认，歧义按冻结指南裁决。`unresolved.json` 是未找到可靠输入/段落的分配清单；自动定位失败不代表报告没有该项，不能猜数填空。补标时以原件真值和真实定位为依据，保留当前分配 ID/类型/文档范围。

每项实际独立复核后，才能将该项 `review.status` 改为 `reviewed`，填写实际复核者和经 Case/NegativeControl schema 规范化后的 `canonical_sha256`。自动逐格/逐段回读和 schema 自洽都不能代签独立复核。

负例另需完整允许文档和实际 corpus 的前提验证。本次真实输入种子及零分母推导留在 `negative-source-predicates.json`，字段 `live_corpus_predicate_verified=false`；不能将原件种子检查冒充实库前提通过。

完成补标与实际复核后，核验仍使用既有固定入口：

```bash
bash /srv/fintrace-p3-annotation-tools-3316586c26ffeb0b/owner-workspace check
```

当前应返回退出码 2。所有目录保持 root-owned 0700，文件 0600；不要把正文、问题、答案、复核册或逐项错误粘贴到工程聊天。只能回传聚合计数与绑定摘要。本轮没有运行候选、seal 或评分，没有修改 SSH；工程管理员及宿主机隔离缺口仍在。

2026-10-10 补标结果见[本轮记录](../../../implementation/2026-10-10-p3-private-annotation-completion.md)。IBM 官方财务附件已独立存放在 VM，未替换主文件，也未登记为已获未见资格；其历史使用、许可和家族声明待负责人确认。新的六项仍须补标、核验和独立复核。
