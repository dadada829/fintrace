# other 表修复方案复审与修订版 2

- 日期：2026-10-30（Asia/Shanghai）。用户授权审查并优化项目方案。
- 结论：七类方案缺口已补齐，范围为文档。产品修复、数据库补建、语料重建和模型调用未执行，P3 冻结解除状态未由本轮推定。
- 当前方案：[修订版 2](../plans/2026-10-28-other-table-facts-repair-proposal.md)。[交接第8节](../implementation/2026-10-27-p5-upload-index-facts-handoff.md#8-新提案整合other表财务事实抽取修复)新增当前入口，旧整合哈希及阶段描述保留。
- 原稿：[方案快照](2026-10-30-other-table-plan-review-evidence/before/2026-10-28-other-table-facts-repair-proposal.md)、[交接快照](2026-10-30-other-table-plan-review-evidence/before/2026-10-27-p5-upload-index-facts-handoff.md)。ADR-0059 和 A 阶段历史记录未改写。

## 审查发现与修改

以下证据为静态代码/归档核对，不声称复现了数据库运行故障。原稿与代码行号、真实匹配文本、归档重算结果见 [verification.json](2026-10-30-other-table-plan-review-evidence/verification.json)。

| 编号 | 位置与证据 | 影响/建议 | 已完成的方案修改 |
| --- | --- | --- | --- |
| F-01 / 高 | 原方案 §1/§6 仍称待盘点并优先查 NVIDIA 主表；A 阶段记录已识别九主表，归档重算三文档259表、17参考且17均有同值候选 | 会重复盘点并以错误的主表恢复假设安排工作；应接续实际清单 | 新增 §1.1 三类支持表，冻结类型/指标/格式；记录当前版本需增量核对，后继Nokia/Ericsson缺口单列 |
| F-02 / 中 | 原方案 §2/§6 将 PDF 正文修复串为 HTML 附注前置；ADR-0059 限定 PDF 路径 | 无关代码依赖会扩大首批范围；离线A也不应排在解冻之后 | 改为已完成A后的差异核对，HTML/PDF分支分别验证；两支保持冻结窗口，含PDF重建继续满足ADR前置 |
| F-03 / 高 | `extractor.py` 有 `other` 早退、主表类型门及 `default_period_type`；Committer 从 Table 元数据读取 `inline_scope_contexts`、`source_metric_contexts`；`table_authority`可优先使用已声明权威 | 只新增抽取分支不足以证明写入端完整期间、口径及权威；候选自报可能形成旁路 | 新增 §4.4 抽取/持久化/写入共用证据链，明确note分支与指标期间、权威升级拒绝、同原件iXBRL不算独立第二来源 |
| F-04 / 高 | `production.py` 按 document/producer_version 返回 existing；producer_digest覆盖app源码；`source_snapshot.py` 严格校验字段且仅兼容特定旧形态 | 只改源码可能复用旧成功作业，新增字段也可能破坏旧快照 | 新增 §5.1 显式新生产版本与文档补建清单、旧作业不追认、快照接受/拒绝矩阵及上传去重验收 |
| F-05 / 高 | 17参考均有主表同值候选；Committer先来源检查后去重，同值低权威走duplicates | 只验活跃事实或重复数无法覆盖首次附注写入与权威冲突路径 | 新增 §7.1 固定17格资格目标、独立裁决计数；真实来源在隔离空库验证插入/顺序/冲突，明确属于工程路径而非自然业务收益 |
| F-06 / 高 | `chunk_lifecycle.py`拒绝改变已存源格、删除被Fact引用行片，文本变化会删向量；原方案 §8 只概括补建/重建 | 不明确新旧身份与历史引用，会把“复用向量”误认为无下游影响 | 补充P3 facts/P5/P7影响矩阵、新版本来源与定位映射、原报告回放、备份/回退及停止条件 |
| F-07 / 中 | 原方案 §7 仅提出泛化和反例，无分类型准入、覆盖不足处理和首次写入/恢复分母 | 容易以开发样本通过宣布整体支持，或用来源恢复数充当新增事实 | 固定开发正例与零容忍错误口径；泛化事前登记真实分母，未覆盖类型不算通过；明确事务、并发、响应丢失和版本恢复验证 |

本轮选择首批 HTML/iXBRL 三类附注，依据已有真实参考范围；该范围仍为方案提议。无 iXBRL/PDF 附注、跨文件context/unit支持不足以及更多小计类型分别列出缺口，不能因文档修订视为已实现。P5已有复核源格政策继续独立成立。

## 验证与复跑

在仓库根运行：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-30-other-table-plan-review-evidence/verify_review.py
git diff --check
```

核对脚本只读方案、源码与归档 inventory，写入本审查目录的结果与差异。它重算既有归档的分母、保存源码匹配行和摘要、验证文档链接及修改约束，不访问数据库/网络，也不运行完整摄取。静态检查不能代替未来产品回归。

结果以 verification.json 为准；差异保存在同目录 proposal.diff 和 handoff.diff。后续实现仍须实际验证每条来源准入、版本/恢复及语料边界。本轮未 commit 或 push。

本次最终结果：文档修订约束 7/7 通过，14 个本地链接检查错误 0，格式/围栏检查通过，`git diff --check` 退出 0。既有归档重算为3文档/259表/17参考，17参考均有主表同值候选；不计为本轮摄取或事实写入成绩。
