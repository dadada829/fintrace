# P2 Oracle 复数 Revenues 主表来源资格恢复

基线 `47db30a`。真实周转输入预检覆盖十份完整原件、948 表、26 次所需源格，初始只有 24 次合格。Oracle FY2024 收入主表以 `Revenues:` 为章节名：金额、期间和合并范围正确，但无独立标题，结构校验的收入标记漏了复数形式，导致两期收入仍为 `unknown`。

| 结论 | 修复 | 实际验证 |
| --- | --- | --- |
| 复数章节可恢复真实主表 | 在收入结构标记集合补入 `revenues`，与已有详细章节集合一致 | 有效修复前回归 1 失败／10 通过；修复后与 R09、Meta 合并 35 通过／0 失败／0 跳过 |
| 资格边界保留 | 仍要求正确报表类别、净利润及无金额详细章节；管理层／VIE 优先门不变 | 真实分部表仍 unknown，综合收益表保持原有 statement；缺章节、缺净利润、只有金额行和错误类别均不能提级 |
| 整报其他候选保持 | 不改值、期间、单位、坐标或抽取器 | 十原件共 1087 候选，新增／删除各 0；仅 Oracle FY2023 第 33 表及 FY2024 第 35 表各 33 候选 unknown→statement；其余八原件逐字段一致 |

本次所需 26 次源格全部具备原生候选资格。产品文件 Ruff／格式及 mypy 通过；提交执行既有后端全量单元测试门禁，日志保留于 `backend/var/p5-turnover-admission-20261025/commit-gate.log`。Starlette/httpx 既有弃用告警保留。夹具序列化及综合收益对照断言的准备错误已修正，不计作产品缺陷数量；最终有效基线为上述 1 失败／10 通过。

证据：[初始原生预检](../review/2026-10-25-p5-turnover-admission-evidence/native-preflight.json)、[完整修复后对照](../review/2026-10-25-p5-turnover-admission-evidence/oracle-after.json)、[源代码绑定](../review/2026-10-25-p5-turnover-admission-evidence/oracle-product-binding.json)。原件及完整候选私有缓存保留，正式摄取需另用新库、真实工程账户及独立 reader 验收，不能用预检替代。

本阶段数据库写入、模型调用、Gold 新增均为 0，Gold 仍 74。没有修改 B1 PDF 降权、语料、阈值、旧快照或并行工作；仅本地提交，不 push。
