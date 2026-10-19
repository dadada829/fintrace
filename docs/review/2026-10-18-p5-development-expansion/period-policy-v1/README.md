# 完整年度期间政策的离线验证

2026-10-18，依据用户已采纳的 [ADR-0056](../../../adr/0056-p5-annual-period-comparability.md)，为三个目标生成独立后继输入及报告。

| 验证项 | 实际结果 |
|---|---:|
| 接受的已核验完整年度比较 | 5/6 |
| G1 的 53/52 周差异拒绝直接比较 | 1/1 |
| 三份后继报告原有规则结果保持一致 | 3/3 |
| 规则评估 | 26 clear/70 unassessed，共 96 项 |
| 当前目标事实 | 290 |
| 未绑定财务数字 | 0 |
| 模型发送 | 0 |
| 新增定向测试 | 14/14 通过 |

运行输入仅将 `max_period_day_difference` 冻结为 1，适用范围保持本批已核验的连续完整年度。
快照、金额及其余阈值未改动；R06 增速阈值仍为 null。新增输入、报告与身份见 [manifest.json](manifest.json)。
期间明细见 [comparisons.json](comparisons.json)：G2～G6 接受；G1 明确拒绝，未对全年金额年化。

## 阈值约束的实际结果

[独立复核记录](../../../evaluation/p5/development-expansion-v3/reviews/round-007/README.md)保留六项“值得提醒”。
[边界诊断](calibration-constraints.json)另行在禁止网络条件下，以非负阈值的最宽松边界 0 测试当前 R06：G2/G4 触发，G3/G5/G6 为 clear，G1 因期间差异未评估。
该零阈值只存在于单独诊断，不进入任何后继运行输入。
因此，仅调节现有单向规则的非负阈值不能表达六项提醒；不能据此声称校准通过，也不将这些输出直接记为机器正确或错误的质量分数。

可直接用于当前规则的开发标签为 G2/G4 两正例，零负例；四项提醒意见暂未投射为规则 gold。
所有意见均保留，下一步需继续补充独立规则标签及明确业务适用范围，不用修改计算方向来凑标签。

本次 14 项定向测试覆盖六组真实期间、原始意见完整保留、期间/方向不符时拒绝生成标签，以及诊断阈值不进入运行输入。
旧审计/现金测试结果继续复用，没有重跑全量测试。既有环境仍有一条 Starlette/httpx 弃用提示。

```powershell
backend/.venv/Scripts/python.exe scripts/p5_apply_period_policy.py
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/reviews/verify.py
```
