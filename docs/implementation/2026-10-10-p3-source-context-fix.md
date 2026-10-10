# P3 真实来源上下文与定位适配修复

公开真库同轮 `retrieval-v1` 的 202/202 请求执行成功，异常 0。已验证交付来源组 **77/203**，完整来源正例 **59/160**；相对前一候选增加 39 个来源组、34 条完整来源题，退步 0 条。**本阶段修复与质量门通过，P3 正式验收仍未通过。**

| 实际缺口 | 改动 | 回归证据 |
|---|---|---|
| Fact 只交付数字格，缺行标签与期间原文 | 同轮批量装载事实所属表的同行原格与真实表头；各格引用保留自身坐标、文档 UUID、原件 hash 和引文摘要 | 从 CentOS 公开只读库捕获 Apple、Microsoft、海螺 3 份报告、6 条事实，事实单独请求及表格同行请求两种装载路径回放 |
| Calc 输入及表格行丢失上下文 | Fact、Calc 全部输入、组合辅助事实、table row 均带实际上下文片段 | 计算输入依赖、序列化、真实 row 引用；删除原格后不从 label/header_path 补写引文；异表格与 hash 漂移拒绝 |
| 表合并后的逻辑行号与旧原格不同 | 对既有绑定的 3 处几何重定位，先读实库复核原件 hash、原页、完整 bbox、引文与当前坐标，才适配到独立来源目录 | 原引文、bbox、行号、文档 hash 任一漂移均拒绝；相邻同值格不能替代 |
| 计分把 header_path 中分类标题混入期间原文 | 仅从已交付、逐字及定位匹配的原标签/期间格建立来源描述；不消费题目期望值来构造候选 | Microsoft Dev 总资产真实输出：补真实引用后通过，移除引用后失败，即使元数据字段仍有值 |

原数字格引用保持，附加上下文逐格交付，quote 不使用检索问法模板。缺失的原格与原页字形仍保留缺口。本阶段未修改 quote-norm-v1、统一 evidence-match-v1 的覆盖规则或已批准 Gold。

| 最终同轮指标 | 结果 |
|---|---|
| 正例 / 负例执行 | 160/160；42/42；异常 0 |
| 意图 / 路由匹配 | 160/160；160/160 |
| 已验证来源组 / 完整来源正例 | 77/203；59/160 |
| Fact 槽完整身份与数值 | 62/69 |
| 计算值、单位、量级、币种精确匹配 | 9/11 |
| 负例期望状态 / 无数值答案 | 36/42；42/42；错误数值 0/42 |
| 交付来源作用域污染 | 0/4050；文档 UUID 与原件 hash 均核验 |
| 检索健康 | normal 199/202；degraded 3/202 |
| P50 / P95 | 2207.8215 ms / 5414.181 ms |
| 定向 / 单元测试 | 370/370；2720/2720；失败、错误、跳过均 0 |

| 题型 | 路由匹配 | 来源组 | 完整来源题 |
|---|---|---|---|
| diagnostic | 32/32 | 25/64 | 7/32 |
| narrative_single_hop | 40/40 | 25/40 | 25/40 |
| structured | 48/48 | 13/59 | 13/48 |
| table_single_hop | 40/40 | 14/40 | 14/40 |

| 公开切片 | 完整来源题 | 来源组 |
|---|---|---|
| train | 38/100 | 49/127 |
| dev | 21/60 | 28/76 |

真实回归夹具使用了 Microsoft Dev 报告；以上公开 Train/Dev 为工程复测，不宣称 Dev 是本次新增的未见评测。夹具三份报告之外的 17 份公开报告、132 条正例仍保留固定分母：来源组 62/166，完整来源 47/132；不能把此补充分组当作正式 Holdout。

本轮候选 app 文件摘要 `70786eb42050da323ebf1961724469831376ebb293a572c8bf5a403d563cdbd2`，检索脚本摘要 `d9b0b160f128165353d1db671ab24f3c5ef573d35b4fb6eb53c43a0574051a8a`。原生产 parser_version 保持 `p3-public-production-9f1ae095be44c80e`，未重新摄入、改写事实或复制向量。运行前后完整 corpus 均为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`；固定绑定 Gold 摘要 `c7e84a5c22e776e1cdb27921e6e5df1caaa011905c1114492ea52c76b8001b0f`。使用已运行的 CentOS 公开只读数据库；没有虚拟机启动或 SSH 权限修改。

最终只采用本轮 202 条完整输出，没有跨候选拼接成绩。[前轮记录](./2026-10-10-p3-routing-fix.md)保持原样。Ruff、382 文件格式及 239 源文件 mypy 通过；105 项 integration 按单元命令排除，真库查询另行执行。第三方 Starlette 弃用告警 1 条；六个既有用户改动文件保持原字节。

77/203 是从实际 Top-8 交付验证的来源覆盖，尚非正式 Recall@10。剩余缺口包括旧来源期间文字与生产格子差异、PDF 原页字形未按可验证形式交付、Calc 版本与具名输入的适配、组合题严格数值和文本双需求。来源齐备也不等于这些组合题已输出合法数值答案。美的货币资金与招商银行总资产两条计算仍被实际 year 精度阻断，六条不可比期间负例仍是 ambiguous 而非预期 insufficient。

公开生产绑定沿用 157/160 的原检查结论，它不代表行标签/期间表头已全部通过本轮严格来源检查。剩余 3 条绑定、5 个负例前提与独立复核、私有复核/资格/隔离/密封、协议、ceiling、对照、正式校准及性能门继续开放；没有运行私有 Holdout 验收。

证据：[同轮摘要](./2026-10-10-p3-source-context-fix-evidence/summary.json)、[逐请求结果](./2026-10-10-p3-source-context-fix-evidence/queries/)、[分析](./2026-10-10-p3-source-context-fix-evidence/analysis.json)、[真库原格快照](./2026-10-10-p3-source-context-fix-evidence/source-context-probe.json)、[质量门摘要](./2026-10-10-p3-source-context-fix-evidence/validation.json)、[原始质量门结果](./2026-10-10-p3-source-context-fix-evidence/quality-results.zip)、[归档核验探针](./2026-10-10-p3-source-context-fix-evidence/archive-probe.snapshot.txt)、[文件摘要](./2026-10-10-p3-source-context-fix-evidence/files.sha256.json)。

复跑使用新的输出目录：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_source_context_probe.py --output backend/var/p3-source-context-new/probe
backend/.venv/Scripts/python.exe scripts/p3_public_preaccept.py --binding docs/evaluation/p3/public-live-binding-v1 --output backend/var/p3-source-context-new/retrieval
cd backend
.venv/Scripts/python.exe -m pytest tests/test_rag_hydration.py tests/test_rag_evaluation.py tests/test_p3_source_context.py tests/test_p3_public_live.py tests/test_p3_public_routing.py
.venv/Scripts/python.exe -m pytest -m 'not integration'
```
