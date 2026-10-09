# P3 私有原件辅助标注与自动来源复核

已按用户要求在 CentOS VM 实际执行辅助标注。当前 **23/40 道正例和 14/21 个负例草案**已填入原工作区，独立复核声明仍为 0；余下 17 道正例、7 个负例尚未可靠标注。本阶段交付实际草案、原件回读、空白项安全填入及 VM 内复核册，未完成完整标注或独立人工复核，正式 Task 4 仍开放。

| 最终实测 | 结果 |
|---|---:|
| 冻结原件字节核对 | 6/6 |
| 草案正例 / 负例 | 23/40；14/21 |
| 正例类型 Structured / Table / Narrative / Diagnostic | 6 / 4 / 10 / 3 |
| 实际工作项填入 / 原空白字节备份 | 37 / 37 |
| 原件单元二次回读 | 321/321；不一致 0 |
| 工作区必需来源组 | 26/26 |
| 工作区无效项 / 独立复核声明 | 0 / 0 |
| 工作区 root-owned 0600 文件 / 目录 0700 | 63/63；通过 |
| UID 1000/1001/1002 普通读取拒绝 | 各 63/63，共 189/189；执行错误 0 |
| 六份输入文件 root-owned 0600 | 6/6；原字节保持 |
| 工作区完整性检查 / 未复核组装 | 退出 2 / 1，符合未完成状态 |
| 私有库 documents / tables / chunks / facts | 0 / 0 / 0 / 0 |
| 正式 namespace / 候选或评分启动 | 0 / 未启动 |
| 定向回归 / 完整单元测试 | 12 通过 / 2,435 通过；失败/错误/跳过均 0；105 集成排除 |
| Ruff / 格式 / mypy / 依赖锁 | 通过 / 369 文件 / 232 源文件通过 / 通过 |
| 历史及用户文件保护 / 文档链接 | 1,636 文件无漂移 / 238 个链接无缺失 |

[辅助标注程序](../../scripts/p3_private_annotation_assist.py)仅在真实 POSIX root 私有目录执行，数值来自原 DOM 源格或 PDF 原生字层 clip，不从生产财务抽取结果产生真值；生产 HTML 解析只取得可重放正文锚点。逐项保存期间、单位/倍率、币种、原行标签、原期间表头及真实坐标。原件摘要、日期、数值、定位不符时拒绝，不将空白、横线或解析失败标成零。PDF 的同页相邻文本块只作为待复核草案，跨块语义和完整性仍需人工确认。

[填入程序](../../scripts/p3_promote_annotation_draft.py)核对 Gold 字节摘要、sealed_holdout 访问清单、文档身份和分配字段，只填空白项，保留原始字节备份；已有人工内容、复核字段、版本或来源目录会被拒绝。文件替换失败会回滚。它不签 reviewed，所有内容仅为 pilot/unbound。生成的复核册留在 `/root/fintrace-p3-holdout/annotation-ai-draft-v4/review.md`，[操作入口](../evaluation/p3/private-annotation-assist-v1/guide.md)给出负责人核对与补标步骤。

最终标注包摘要 `56afdceafd68a77f5c02a7a6dac161bdbb40f8a7962b7a65be4d78b353eabc46`，来源目录摘要 `bddf18899047cd729e100c5ec3f6b9051dafa1a7edfb56e19dcf0ea64baa3e1c`。固定公开工具包摘要 `756b88791a99fedd1f3a0147dd0f9916a828c193a40821df7d02a63fb3089fa1`。PDF wheel 采用 uv.lock 的 PyMuPDF 1.28.2，下载与部署均验证锁中 SHA-256，离线安装，处理私有原件时容器无网络且系统盘只读。

自动未定位主要涉及 IBM 的受支持财务源格，以及部分 PDF 的原格/单位/期间上下文。未定位不等于原件没有相应披露；不能换用猜测值或静默改来源家族。负例只准备原件真实输入及请求：每类已有 2 个，共 14 个，完整 corpus 前提仍待验证。来源自洽不是语义充分性、实库 binding、检索成绩或独立人工复核。

此前输入虽在 0700 私有目录内，六份文件本身为 0644，严格私有入口拒绝读取；已核对冻结字节后收紧到 0600。早期拒绝与前版草案保留。用户原有未提交文件、既有来源/家族资格、指南审批和历史验收没有覆盖，root SSH 不变；没有回传私有正文、逐题问题、答案或错误，也没有消费 Holdout。

精确结果见[当前执行收据](./2026-10-09-p3-private-annotation-assist-evidence/annotation-ai-draft-v4-execution.json)、[工作项填入收据](./2026-10-09-p3-private-annotation-assist-evidence/annotation-ai-draft-v4-promotion.json)、[VM 最终聚合核验](./2026-10-09-p3-private-annotation-assist-evidence/audit-final/audit.json)、[质量门](./2026-10-09-p3-private-annotation-assist-evidence/quality-final/quality.json)与[执行源码/数字/历史保护](./2026-10-09-p3-private-annotation-assist-evidence/verified/final/verification.json)。Windows 单元测试的角色/文件权限为显式 stub，不充当 Linux 权限证据；权限结论来自 VM 真实账号。完整标注、独立语义复核、负例 corpus、运行 binding、协议采纳和实际隔离均未被自动豁免。
