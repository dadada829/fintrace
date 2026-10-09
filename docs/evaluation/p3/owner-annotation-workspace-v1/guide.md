# 负责人私有标注工作区 v1

此入口已在 CentOS VM 初始化 40 个正例和 21 个负例空白项。它们不是已完成的问题。工具只返回聚合计数，实际标注、来源目录及复核内容保留在 `/root/fintrace-p3-holdout/annotation-workspace-v1`，工程环境不读取。

在 VM 原有 root 控制台打开该目录：`workspace.json` 保存已冻结的六份文档身份、题型分配及完整 `case_schema`、`control_schema`、`source_catalog_schema`。另外 61 个 JSON 文件各是一项分配，初始 `case`、`control` 均为空，复核为 pending。

1. 按冻结指南和跨页补充，独立阅读 `/root/fintrace-p3-holdout/incoming` 的原文件。正例填当前项的 `case`，负例填 `control`；保留分配 ID、题型、文档及类别。正例必须是该分配文档的 Holdout，阶段为 `acceptance_ready`，运行 binding 为 `unbound`。不要用生产输出充当数值真值。
2. 创建同目录的 `sources.json`，采用工作区中的来源目录 schema，文档顺序与身份和 `workspace.json` 一致。来源单元须由原报告独立核对，保留原 DOM/PDF 定位及引用。目录自洽检查不能证明来源真实性，实际原件复核仍须完成。
3. 七类负例各三条；逐条核验完整允许语料中的前提。核验材料留在私有目录，将真实核验收据摘要填入 `corpus_predicate_receipt_sha256`。仅填写摘要不是 corpus 核验通过。
4. 独立复核者核对每项实际内容后，填 `review.status=reviewed`、实际 `reviewer_id` 和该 Case/Control 经 schema 规范化后的 `canonical_sha256`。不要填文件字节摘要，也不要签空白模板。未解决的歧义保持 pending。
5. 编辑工具保存的文件须仍为 root-owned 0600，所有目录为 0700；不要使用指向其他路径的链接。工具拒绝覆盖原工作区和已组装版本。

负责人执行以下命令核验，退出码 2 代表标注仍未齐；只返回聚合状态。工具目录由本次包摘要唯一命名，精确路径记录在同阶段 `build.json`，可在控制台查看，不需要密码或重新配置 SSH。

```bash
# 在本次 /srv/fintrace-p3-annotation-tools-<包摘要前16位> 目录执行
bash ./owner-workspace check
# 完成 40 题、21 负例、61 项实际复核及来源目录后，组装仅用于后续校验的私有草稿
bash ./owner-workspace assemble --version v1
```

组装输出仅在私有目录 `drafts/v1`，`purpose=pilot`，访问清单为 `sealed_holdout/project_owner`。工具不会运行 seal、candidate、score 或写入数据库/账本；也不会自动复核或证明负例 corpus 前提。输出始终保留 `formal_acceptance=false` 和 `engineering_privileged_isolation_verified=false`。目前 root SSH 按用户要求保留，宿主机旁路仍在；这些事实不能通过工作区初始化消除。

工程聊天只能接收聚合计数和摘要，不能发送私有正文、问题、引文、答案或逐项报错。正式密封还需要完整 200 题与负例、运行 binding、协议采纳及实际隔离收据。公共 42 个负例也仍是待核验草案。
