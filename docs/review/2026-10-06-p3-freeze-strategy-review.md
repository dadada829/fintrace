# ADR-0031 与 P3 冻结启动检查单审查（2026-10-06）

确认 **12 项问题，已直接修订两份目标文档及对应索引**：
[ADR-0031](../adr/0031-p3-eval-corpus-and-freeze-strategy.md)、
[启动检查单](../implementation/2026-10-06-p3-freeze-bootstrap.md)。
独立实例、30 份规模目标和 Facts 来自系统流水线的原则保留；原 Holdout 组合不再
作为未见验收依据。至少六份新报告及 Structured 新真值是补充提议，待采纳/冻结，
不能把本次文档修改写成已建库、已冻结或正式验收通过。**P2 已正式退出，保持不变。**

审查基线 HEAD `8886601f5c7b7add7d0ed11f014b8dfd2944859f`。
原稿和原工作树哈希已保存，表中 A/B 行号指原稿：

- A：[ADR 原稿](2026-10-06-p3-freeze-strategy-review-evidence/original-0031-p3-eval-corpus-and-freeze-strategy.md)。
- B：[检查单原稿](2026-10-06-p3-freeze-strategy-review-evidence/original-2026-10-06-p3-freeze-bootstrap.md)。

| 编号 | 原位置 | 证据、影响 | 本次优化 |
|---|---|---|---|
| FS-01 | A:15、35、51、66；B:11 | 消费历史已记录四份 v5 报告的正式 acceptance；未调参不等于未消费。“旧四份+新两份”最多 2/30＝6.67% 未见，纯 P2 回退的 4/20 也不成立 | 旧四份仅用于已见复验；补充提议至少六份合格新报告，按家族/暴露核验；来源受阻不恢复未见资格 |
| FS-02 | A:14、29～30、60；B:10 | Structured 全在旧 20 份，新报告不抽 Facts，则真正未见 Holdout 的 Structured/Calc 为零；与上游每类须有 Holdout 覆盖冲突 | 保留旧 810 真值复用，补新报告独立源格/Calc 输入真值与系统产物；60 条总量不变，先冻类型/切片分母 |
| FS-03 | A:45；B:46～60 | 先 ingest 全 30 份，再 split，工程方会先接触后来归入 Holdout 的正文与模型输出；与上游先分文档、正文/标签隔离冲突 | 元数据/家族/暴露审计后先 split；Train/Dev 与 Holdout 的摄入、访问日志及消费入口分开，不能以预摄入规避 |
| FS-04 | A:6、19；B:84 | 把 ignored 的本地 var 文件称为唯一权威路径，干净 checkout 不可复现；仓库中已有同 SHA256 的 manifest 和 approval | 权威由归档内容 hash/审批绑定定义，本地仅作核验副本；旧 781 fixture 不混入本轮 |
| FS-05 | A:45；B:32 | Task 0 标“已闭合”，但预算/分母/判定还等执行时核，机器 gate/protocol 未落盘；免补旧 v1.1 不免当前冻结门 | 保留原稿关于工作依据/旧正文的授权记录，明确只免旧归档；当前 protocol、全部数值门/切片/预算和预检仍未完成 |
| FS-06 | A:25；B:15～19 | migrations/env.py 默认读取 backend/.env；直接 upgrade head 可指向开发库，head 还随代码漂移；独立 compose 目标/卷未规定 | migration/runtime 显式连接且同目标，allowlist/身份只读预检；独立 profile/容器/端口/卷，钉 registry_digest 与明确 revision |
| FS-07 | A:25；B:22～23 | 空库到位即要求模型数据覆盖不可能通过；source_anchor 列存在也不证明 HTML 源锚点有效，迁移不回填旧源 | schema 就绪与摄入后的来源/模型数据覆盖分两道门；校验真实 anchor/binding、所用文档空间的 BGE-M3 覆盖 |
| FS-08 | A:16、41、61；B:49～50 | 旧候选指纹、当前 P3 schema/anchor、LLM 重跑输出和缺失 dump 的兼容路径未定义；旧 810/810 不能直接背书新运行输出 | 清点合格生产备份或重跑实际 producer；分别绑定 P2 参考与 P3 构建版本、模型/缓存/来源，并做已见回归和兼容核验 |
| FS-09 | A:41、67 | “抽完再校验 60 钥匙可达”容易只挑成功项；缺事实/抽取失败统一 unscored 会隐藏归因；>2% 不能豁免严重错误 | 独立选择并冻结 Gold/题集，不按输出选题；失败固定分母，缺事实/身份错/binding/源不可用分开；严重错误零容忍，容许范围预先冻结 |
| FS-10 | A:25、45；B:56～61 | 整个实例“不变”与后续 stats/calibration/log 生成冲突；单一 fingerprint getter 也不能证明活跃库未漂移 | 冻结 source/corpus/Facts/embedding 与配置，派生产物独立版本/角色；guard 检查实际只读 snapshot，统计参考仅 Train/Dev |
| FS-11 | A:39、41；B:50、83 | smoke 只说 wipe 未覆盖缓存/derived artifact；只有 dump 落盘没有恢复同源数据的 DoD，facts 不含全部 raw sources/模型数据 | smoke 用可丢弃实例且不复用任何产物；备份 DB+外部 source/字典/配置/cache，恢复后核验 canonical fingerprint/binding/model |
| FS-12 | B:28、41、70、75～78 | 现有 scripts 有 11 个 p3_*.py，非全 p1_/p2_；8 个所列 Phase A 入口未建，schema/指南/真值/隔离/producer 等不止名单和宿主两项 | 写实工具库存与 Task 0～7 状态，删除“唯一阻塞”；连接恢复后只读复跑当前库，不引用旧状态充当今日验证 |

## 真实核验与边界

[仓库/历史产物核验](2026-10-06-p3-freeze-strategy-review-evidence/probe-static-result.json)
确认：P2 正式状态 passed、p2_core_closed=true；20 份/810 条；本地与归档 manifest
逐字节一致；四份 v5 保留报告全部已消费，事件摘要链有效，共 5 个事件。
正式消费事件为 `d2f4823827fa4778bd902f41f7a905f5`，开始于
`2026-10-04T15:11:21.564696+00:00`，用途 acceptance。

静态目录核验：17 个 migration，单 head `20261005_1200_p3_blocks_anchor`；
11 个 p3_*.py；核验的 8 个正式 Phase A 文件入口均未建。数量仅表示本次目录状态，
不表示迁移已应用或工具已完成。

[数据库只读核验最终结果](2026-10-06-p3-freeze-strategy-review-evidence/probe-result.json)
在用户告知连接恢复后复跑完成，退出 0：事务 READ ONLY，共享库 revision 为
`20260930_1600_p1_ingest_events`，文档 **6**、Facts **0**，content_tsv/source_anchor
均不存在。当前共享库不能直接跑正式 ceiling，不代表 P2 的历史正式退出失效。
[首次超时快照](2026-10-06-p3-freeze-strategy-review-evidence/probe-database-timeout.json)
保留 TimeoutError/退出 1 对应输出；静态核验与连接恢复后的结果分开保存，没有掩盖失败。

本轮仅修改计划和索引，未修改生产/测试代码、ROADMAP/TODO 的用户改动或任何 P2
产物。未执行建库、迁移、下载新报告、ingest、LLM/embedding、正式 A/B 或 Holdout
消费。没有新建正式 Phase A 工具，也没有将纯文档核验宣称为业务验收。

文档/本地链接、原稿保留、变更范围与证据脚本质量检查的最终结果见
[verification.json](2026-10-06-p3-freeze-strategy-review-evidence/verification.json)。
最终核验通过：6 份 Markdown 的 99 个本地链接有效，两份原稿字节保留；1,045 个
初始文件仅两份目标文档和三个索引变化，其余 1,040 个未变，包括用户的 ROADMAP/TODO
改动和 P2 产物。两个证据脚本的 Ruff lint/format 检查均通过。
本轮不重跑全量业务测试，不引用前轮测试数作为本轮成绩；未 commit/push。

复跑入口（项目根，PowerShell）：

```powershell
& 'backend/.venv/Scripts/python.exe' 'docs/review/2026-10-06-p3-freeze-strategy-review-evidence/probe.py' --skip-database
& 'backend/.venv/Scripts/python.exe' 'docs/review/2026-10-06-p3-freeze-strategy-review-evidence/verify.py'
```

## 执行前仍需冻结的输入

至少六份合格新报告的补充方案、Structured 新真值与生产准备成本、家族/题型/切片
分配、当前 protocol/gates、隔离入口与消费时点、部署目标与模型/producer 快照及备份
恢复，均属于后续执行输入。公开 Train/Dev 的基础工具可先准备；这些输入未齐不能
把已见复验宣称为未见验收，不能提前关闭 Task 0 或 P3 Acceptance。
