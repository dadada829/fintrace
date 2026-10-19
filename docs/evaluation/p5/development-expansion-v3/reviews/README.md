# 独立开发复核进度

日期：2026-10-19。[P1～P6 补充独立复核](supplemental/round-001/README.md)已保存，当前共独立复核 **62 项**，可用规则 gold **58 条（20 正/38 负）**。R11 为 6 正/5 负，**1/12** 规则达到最低计数，按规则配额仍缺 46 正/34 负；不代表规则质量或阈值验收通过。

原 192 项仍为 56 项独立复核、52 条 gold，四项保留提醒意见/标签暂缓，136 项待独立复核、140 项待取得规则标签。新增六项在原池外单列；下方旧轮次的计数保留其原范围。当前合并结果由 `scripts/p5_record_positive_audit_review.py --verify-only` 核验，原 `verify.py` 继续重放原池历史标签。

另有 [I 批](assisted/round-001/README.md)、[J 批](../batches/r07-r08-turnover-v1/README.md)及 [K 批](../batches/r07-r08-history-v1/README.md)，按用户授权由助手核对、用户采用。原 192 项中共 78 项已有核对记录（56 独立/22 助手），114 项尚无任何核对。I/J/K 共十七条助手负例，另五项周转天数增加、风险标签暂缓；均不增加独立 gold。下方表格和 round-012 统计仅包含独立复核。

随后另列 [L1：Target 库存处置业务候选](../batches/r08-inventory-incident-v1/README.md)及 [M 批三个零售库存候选](../batches/r08-retailer-incidents-v1/README.md)。助手核对原件及当期库存问题披露，合计四个业务候选，其中两项周转增加、两项未增加；R08 规则 gold 标签均为空。四项不属于原 192 项，不改变上述分母或独立 gold 数量。

[N 批](../batches/r12-policy-events-v1/README.md)另整理三个实际会计估计变更业务候选、六个未来生效范围；后者不是整年报负例。L/M/N 共七个补充业务候选，独立标签仍为 14 正/38 负。逐条按原复核摘要重算，十二规则最低正负例计数门均未闭合，不将助手候选或范围对照计为新增 gold。

[O 批及业务口径后继](../../../../review/2026-10-18-p5-development-expansion/r12-timing-policy-v1/README.md)新增两个负例草案；用户采纳“当期及已宣布未来重大变更均提示”的政策仅是规则定义，不是逐案独立复核。O5 因而成为与 N1 同事件的未来正例来源视图，其余两项继续暂缓、Oracle 负例被原文反证否决。补充事件/期间候选累计九个，独立 gold 仍为 52，当前运行输入不增加。

| 卡片 | 案例 | 用户原始答复 | 开发标签 |
|---|---|---|---|
| A | AMZN FY2025 / R12 | 分别回复“一致”“值得提醒” | 正例 |
| B | ORCL FY2023 / R12 | 回复“一致 值得提醒” | 正例 |
| C1～C6 | AAPL/MSFT/ADBE 各两个时点 / R01 | 回复“六行原文均一致，均未发现不平衡” | 六条负例 |
| D1～D18 | 五份原件 / R02、R03、R04 | 回复“十八行原文及口径均一致，均未发现不平衡” | 十八条负例 |
| E1～E5 | 五份原件 / R11 | 回复“复核通过” | 五条负例 |
| F1～F9 | 三份原件 / R05 | 回复“F1～F9：原文与现金范围一致，组成项完整，均未发现不平衡” | 九条负例 |
| G1～G6 | 三份原件 / R06 | 回复“按照你的建议来 原文一致 值得提醒”，确认范围“全部” | 两条正例，四项保留提醒意见 |
| H1、H2 | MSFT 两个时点 / R09 | 回复“一致 值得提醒” | 两条正例 |
| H3、H4 | AMZN 两个时点 / R09 | 回复“一致 值得提醒” | 两条正例 |
| H5、H6 | ADBE 两个时点 / R09 | 回复“一致 值得提醒” | 两条正例 |
| H7、H8 | ORCL 两个时点 / R09 | 回复“一致 值得提醒” | 两条正例 |
| H9、H10 | WMT 两个时点 / R09 | 回复“一致 值得提醒” | 两条正例 |

记录均只针对上述具体案例，用户没有提供额外理由，均保留 `null`。
没有用此前对术语不清楚时的“触发”答复生成标签，也没有把两个变更案例的判断推广为统一重大性政策。

原始证据分别见 [A](round-001/review.json)、[B](round-002/review.json)。
机器标签分别见 [A](round-001/development-gold.json)、[B](round-002/development-gold.json)，均经现有 `RuleGold` 契约验证并绑定案例、原件摘要、完整原文块摘要和实际答复。
[批次 C 的原始记录和标签](round-003/README.md)绑定六个原案例及对应事实、源格和展示批次，六个案例来自三份原件。
[批次 D 的原始记录和标签](round-004/README.md)已绑定十八个案例，R04 另核对实际收入政策。
[批次 E 的原始记录和标签](round-005/README.md)绑定五份财报审计意见、覆盖签署段的报告邻域及实际切片。
[批次 F 的原始记录和标签](round-006/README.md)绑定九组现金源格、范围及完整组成项，实际答复完整保留。
[批次 G 的原始记录及标签适用范围](round-007/README.md)保存六项提醒意见；G2/G4 对应现有单向 R06，其他四项未强行投射为正负标签。
[H1、H2 的原始记录与标签](round-008/README.md)只覆盖本次明确提出的两项，未推及 H3～H10 或阈值。
[H3、H4 的原始记录与标签](round-009/README.md)绑定后续独立答复，仅覆盖该两项；累计约束已合并四条 R09 正例。
[H5、H6 的原始记录与标签](round-010/README.md)绑定本次两项答复，累计约束已合并六条 R09 正例；没有批准其余 H 项或业务阈值。
[H7、H8 的原始记录与标签](round-011/README.md)绑定当轮两项答复及八条正例的约束快照；H9/H10 随后已在下一轮完成。
[H9、H10 的原始记录与标签](round-012/README.md)完成 H 批全部十项归档，旧轮次的计数和当时状态保留为历史快照。
[累计逐规则进度](round-012/progress.json)为当前入口；早期轮次及原准备包中的计数保留为各自时间点快照。
R12、R06 各为 2 正/0 负，R09 为 10 正/0 负；R01～R05 分别为 0 正/6 负、0 正/4 负、0 正/2 负、0 正/12 负、0 正/9 负；R11 为 0 正/5 负，所有完整标签门均未关闭。

[批次 C](../batches/r01-equation-v1/README.md)中的准备时未复核状态保持原样，后续完成情况见 [STATUS.md](../batches/r01-equation-v1/STATUS.md)。
[批次 D](../batches/r02-r04-v1/STATUS.md)已完成独立复核并保存，无需重复；原展示文件仍保留准备时未复核状态。
[批次 E](../batches/r11-audit-v1/STATUS.md)已完成独立复核，无需重复；五条具体披露已完成[离线准入与重算](../../../../review/2026-10-18-p5-development-expansion/r11-admission-v1/README.md)，当前运行披露准入数为 5。各轮 progress.json 保留标签保存时的快照。
[批次 F](../batches/r05-cash-v1/STATUS.md)已完成独立复核及[九组现金输入准入](../../../../review/2026-10-18-p5-development-expansion/r05-admission-v1/README.md)。
[批次 G](../batches/r06-growth-v1/STATUS.md)六项已保存，无需重复；期间政策已落实，阈值尚未校准。[批次 H](../batches/r09-goodwill-v1/STATUS.md)十项已全部保存，无需重复。[I 批](../batches/r06-direction-v1/STATUS.md)三项已完成用户授权采用的助手复核，独立标签仍待满足资格。

R12 的两条开发标签不等于最终评测 gold 已冻结。[运行后继](../../../../review/2026-10-18-p5-development-expansion/r12-admission-v1/README.md)已完成五个段落金额、十八处数字分类及两条披露资格，两个 R12 从未评估转为触发。原离线报告与 round-001/002/012 的复核/统计快照保持原样；独立判断仍归 user，金额定位归 codex，未新增独立 gold。

round-012 的披露准入数 5 是保存标签时的历史值；当前 R11/R12 运行准入共 7 条，以后继完整输入及[当前覆盖](../../../../review/2026-10-18-p5-development-expansion/r12-coverage-v1/coverage.json)为准。

只核验新增复核记录、累计计数及来源身份：

```powershell
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/reviews/verify.py
```
