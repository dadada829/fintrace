# ADR-0069 B1：局部区域泛化与最终写入验收

状态：**B1 登记范围的独立泛化与写入专项通过，可按 ADR-0069 §8.1 进入 B2**。当前候选 `7b98e8f74fde5a5ba5100e8bf1d63d18885d981cb9a5b38da6d21b688077eba9`；[同候选汇总](2026-10-31-other-b1-regions-evidence/summary.json)已核对来源、资格、测试与最终数据库一致。C5 真实消费、自然补缺价值及生产生效仍开放，不能将 B1 通过当作 B/C 全部完成。

本批按 [ADR-0069](../adr/0069-first-batch-note-evidence-contract.md)推进 B1 的集团期末应收净额、商誉及无形资产。目标限已登记 FASB us-gaap 概念和 HTML/iXBRL 证据；有限寿命净额仍须全部无形资产边界证明，其他会计准则、维度、B2 指标和 PDF 附注未因此获得资格。所有产品规则按原始证据判断，没有公司、文件名或表序号准入白名单。

## 共性修复

- 表内重复日期和混合附注按局部区域取证，小型布局标题进入章节判断，新编号章节重置主题；历史余额保留原实际期末，行名中的准备说明日期不充当期间表头。
- 无标签应收、商誉及无形资产净额使用同区域、同 context/unit/scale 的原始金额勾稽；公司扩展概念只能作受约束的辅助金额，不按后缀映射为目标指标。保留有限寿命净额的原主表总额证明。
- 真库暴露了共享主表缺陷：附注编号 6/8 被当作金额、跨年 VIE 列被当集团列、第三方应收被当完整应收。期间扫描、列角色和范围判断已修复；原始列/行/context 限定持久化后由 Committer 在去重及冲突前重查。主表优先规则与 note 权威保持原契约。
- 源格审阅探针复用旧解析器的原始网格，另读当前原始 iXBRL 绑定；预期不由当前资格判断器生成。快照仍为 facts-source-v3 / inline-source-v3，生产器仍为 upload-facts-v2 加应用源码摘要。

## 样本角色与独立范围

前轮搜狐/微博 9 格缺失在调规则前已退出独立集；本批开发回归 37/37 正例、614/614 反例。腾讯音乐/爱奇艺/携程的失败及转开发记录完整保留，不把修复后的成绩重复计为独立泛化。腾讯音乐两格原预期漏看 IFRS 命名空间，另存[原预期纠正](2026-10-31-other-b1-regions-evidence/oracle-corrections.json)，不将纠正算成产品修复成功。

| 独立指标 | 正例正确 | 独立发行主体 |
| --- | ---: | --- |
| 应收净额 | 6/6 | 唯品会、虎牙、宝尊 |
| 商誉 | 5/5 | 虎牙、Alphabet |
| 无形资产 | 8/8 | 唯品会、哔哩哔哩、虎牙、宝尊 |
| 合计 | 19/19 | 各指标均满足至少 2 个发行主体 |

独立冻结反例 310/310 拒绝。哔哩哔哩两格原 iXBRL 年份与可见列年互换，在首次测量前即登记为冲突反例，见[原始冲突审阅](2026-10-31-other-b1-regions-evidence/next-independent/period-conflict-review.json)。宝尊未提供可用商誉正例，原分母仍保留；Alphabet 为此前仅研究应收缺失的既有公开原件，在商誉阅标前单独登记全篇商誉抽样范围，未用于本批规则修改。上述是独立于本批调参的公开研究来源，**不是正式未见集**；正式 P3 留出集未使用。

## 同候选结果与复现

非集成测试 2723/2723 通过（附注与消费回归 2477、共享事实路径 246），失败 0、错误 0、跳过 0；Ruff/格式检查 15 文件及 mypy 10 产品模块通过。既有 FastAPI/httpx 弃用警告保留。冻结凭据见 [shared-freeze.json](2026-10-31-other-b1-regions-evidence/shared-freeze.json)。

C4 同候选集成 3/3 通过，覆盖 11 个写入/冲突场景及失败恢复、响应丢失重放共 13 场景，失败 0、错误 0、跳过 0；输入为冻结原 A17 对照，不能冒充 B1 全部新增格的故障测试。[三项新增源格防线](2026-10-31-other-b1-regions-evidence/source-guards.json)将真实编号列、VIE 列和第三方应收格构造成错误集团候选，均在去重/冲突前按对应来源字段拒绝，写入/替换/重复/冲突均为 0；每例事务回滚，前后事实及缺口计数一致。

独立空库 `fintrace_pdf_73ff95a62f13` 完成 **12/12 原件真实 HTTP 摄取、80/80 持久正例、831/831 反例**，源格、资格和最终活跃值均匹配。重复上传不改变业务数据，受限只读身份核实通过；共 1210 表、243214 格、1334 条事实记录，其中 1334 条活跃；模型调用与向量写入均为 0。这些格数和总记录数不等于修复净新增或自然业务收益。见[持久逐格结果](2026-10-31-other-b1-regions-evidence/database-final/reference-cells.json)及[完整摄取与重放](2026-10-31-other-b1-regions-evidence/database-final/result.json)。

上一候选的 12 份 HTTP 上传虽成功，但活跃值核验失败，因此未通过 B1；[原失败审计](2026-10-31-other-b1-regions-evidence/database/active-value-audit.json)及原数据库保留。最终复验沿用原 80 正例、831 反例分母，修的是共性抽取和写入防线；没有删除主表，也未人工更改来源权威或活跃值。

入口：`scripts/other_table_registered_probe.py`（结果名 `final-shared-candidate.json`）、`scripts/other_table_generalization_database.py`（`database-final` 与对应 private 目录）、`backend/tests/test_other_facts_integration.py`（显式登记新库的 `contract-final` 随机 schema）、[原始列写入防线](2026-10-31-other-b1-regions-evidence/source_guard_probe.py)、[最终汇总器](2026-10-31-other-b1-regions-evidence/acceptance.py)。复跑须使用新结果名，不能覆盖旧冻结输出；数据库凭据仅在忽略的 private 目录。

总体路线仍是 A → B1 → B2…B5 → C。B1 的登记范围验收与自然补缺价值、C5 真实报告/浏览器、WR/F-03、正式资格及生产启用分别判断。未 commit 或 push。
