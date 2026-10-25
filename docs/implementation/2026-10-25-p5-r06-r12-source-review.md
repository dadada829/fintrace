# P5 R06／R12 追加来源复核与标签后继

本批取得四项新候选的本人共同答复：**“已核对原文 值得提醒”**。按现行规则资格新增 NVIDIA R06、Chevron R12 两条来源级正例；Alphabet、Meta 的正向提醒意见按 ADR-0056 保留，不投射为单向 R06 标签，也不改为负例。累计开发 Gold 为 **71 条（33 正／38 负）**。

依据工作树新版[推进方案工作包 A](2026-10-23-p2-p5-completion-plan.md)，承接 `736e2e2`。本批不重问历史 G1～G6，不复用 R09 判断作为新 R06/R12 意见。实际问题列示 C1～C4，本人作共同答复、未逐项区分，原话和范围解释分别绑定；没有补写本人理由。

## 最终有效结果

数字来自[精确摘要](../review/2026-10-25-p5-r06-r12-review-evidence/summary.json)、[标签摘要](../review/2026-10-25-p5-r06-r12-review-evidence/label-summary.json)、原件、实际答复及最终 JUnit 报告。

| 项目 | 结果 |
| --- | --- |
| 新复核候选／实际提醒意见 | 4／4；原文核对与值得提醒均为本人实际答复 |
| 本批来源 | 4 个既有开发家族，无新增原件或来源家族；全部排除保护主体后才读取正文 |
| R06 期间与金额 | 3 组连续完整年度，12 个源金额经独立原件 iXBRL 核对一致；10 个真实 P2 候选、2 个 Meta 来源级源格 |
| R12 原文 | Chevron 已采用 ASU 2023-09 及影响边界原文，精确 HTML 锚点和完整段落一致 |
| 新增来源级 Gold | 2 正／0 负；C2 R06 与 C4 R12 |
| 暂缓规则标签 | C1/C3 两项，理由为现行单向 R06 的方向约束；本人提醒意见完整保留 |
| 累计 Gold／配额缺口 | 71（33 正／38 负）；仍缺 40 正／34 负，仅 1/12 规则达到最低计数 |
| 定向检查 | 18 通过／0 失败／0 错误／0 跳过，JUnit 7.064 秒 |
| 新增运行准入／数据库写入／模型发送 | 0／0／0；业务阈值未选 |

本批三组 R06 金额均为百万 USD，展示百分比及百分点保留六位小数；精确值、期间、源格及原文见[复核卡](../review/2026-10-25-p5-r06-r12-review-evidence/review.md)和 `candidates.json`。

| 编号／案例 | 对照期间 | 营收增速 | 经营现金流增速 | 营收减现金流增速差（百分点） | 本次处置 |
| --- | --- | ---: | ---: | ---: | --- |
| C1 Alphabet FY2025 | 2024→2025，366／365 天 | 15.090081% | 31.455957% | -16.365876 | 保留正向提醒，暂缓单向规则标签 |
| C2 NVIDIA FY2026 | FY2025→FY2026，364／364 天 | 65.473536% | 60.273994% | 5.199542 | 新增来源级 R06 正例 |
| C3 Meta FY2025 | 2024→2025，366／365 天 | 22.167038% | 26.795725% | -4.628687 | 保留正向提醒；原生收入缺口另记 |

R06 的方向和非负阈值契约沿用 [ADR-0056](../adr/0056-p5-annual-period-comparability.md)。不能因为 CFO 增长更快就替本人写负例，也没有改为绝对差或使用负阈值。C2 的来源级标签不等于已选增速阈值或已运行规则。

## 来源、时点与运行资格

四份完整原件复用既有 Alphabet、NVIDIA、Meta、Chevron SEC 10-K，字节、摘要、CIK、开发曝光身份和正文来源均核验。没有读取未见正文或更新消费清单。R12 先扫描六份已曝光原件的准则段落；其他发行人同一 ASU 的采用或未来准则评估没有被当作负例，也未当作六个独立事件。

Meta 原表 26 的 Revenue 行在本期/前期有明确 `RevenueFromContractWithCustomerExcludingAssessedTax`、USD 和准确完整期间。当前概念同时映射 total_revenue/net_sales，裸 HTML Revenue 标签没有消歧，原生抽取器未产收入候选。两项收入只作为明确标注的来源级原格，未人工构造 FactCandidate；两项 CFO 是真实原生候选。该输入缺口不由本次来源标签或意见自动关闭。

Chevron C4 是 FY2025 已采用 ASU 2023-09、扩展税务披露的实际事件。发行人“对合并财务状况及经营结果无影响”的声明照录；没有扩张到现金流、全部披露或其他影响均为零。相邻 ASU 2024-03 属未来准则和预计影响，不混作本期已采用。本人对本次 R12 提问的正向判断形成来源级参考标签；尚未签发运行分类/重大性命题回执，精确披露日期仍待补证，没有生成 material=True 的 Disclosure/ReviewReceipt。

三组金额及精确 Fraction 算式独立重放。R06 引擎式分步 Decimal28 与精确分数一次转 Decimal28 的差额分别为 `1E-28`、`-8E-29`、`2E-29`，原样保存于 `verification.json`；没有伪称逐位相同，也没有据此设置业务容差。上述六位展示值不用于选阈值。

## 验证、后继与边界

18 项定向检查覆盖独立原件金额/期间/口径、预填标签拒绝、未来准则替换拒绝、Meta 来源格冒充原生候选拒绝、实际共同答复和范围绑定、方向投射、运行重大性命题不被提醒意见替代及累计 Gold 逐字重建。当前六个执行/验证脚本 Ruff 与格式检查通过；产品源码、迁移和依赖未变，未重复完整后端测试。`attempt001` 保留摘要生产器格式重组前的历史副本，不作为当前执行入口。

```powershell
# 只读独立核验；不连接数据库或调用模型
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-r12-review-evidence/verify.py
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-r12-review-evidence/record_review.py
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B -m pytest docs/review/2026-10-25-p5-r06-r12-review-evidence/test_evidence.py -q --override-ini addopts=''
```

最新累计标签基线为本批 `combined-development-gold.json`，旧 69 条及其收据逐条保持；原候选与空白复核模板保留准备时的快照，实际结果另见[复核后继](../review/2026-10-25-p5-r06-r12-review-evidence/review-outcome.md)。本批未补出负例、未校准阈值、未进入正式冻结 Gold 或未见验收。

后继继续另一类真实来源及独立判断，并按需处理 Meta 原生输入和 Chevron 时点/运行资格；R07/R08、R10 政策、B1 解冻及 P3/P4、M4/M5 条件保持现有边界。新版推进方案、P3 并行工作树和旧运行/封存均保留，不纳入本批改写。
