# ADR-0032：P3 统计、校准、性能与 producer 兼容政策提议

- **状态**：已采纳（2026-10-12）。负责人明确指示“协议采纳”，按既有 v0.3
  原政策登记[独立采纳收据](../evaluation/p3/protocol-adopted-v1/adoption.json)；
  策略缺项为 0，正式产物的八项绑定仍待完成，尚未允许正式验收。
- **关联**：[ADR-0031](./0031-p3-eval-corpus-and-freeze-strategy.md)、
  [Protocol v2 草案](../evaluation/p3/lexical-ab-protocol-v2.md)、
  [本轮交付](../implementation/2026-10-06-p3-task01-bootstrap.md)。

## 背景

Task 0 v0.2 留有 19 个关键策略缺项：没有绝对性能预算、统计采样规则、
校准目标/最少样本/通过线、负例数量、nDCG 和 producer 兼容政策。
这些字段若继续空置，正式 A/B 无法作可复现裁决。

## 提议

| 项 | 选择 | 理由与代价 |
|---|---|---|
| 统计 | 家族关联连通分量 paired cluster percentile bootstrap，10000 次、seed=20261006、95% CI；<2 组不出 CI、<10 组限制泛化结论 | 同文档题目相关；按独立题 bootstrap 会低估不确定性，小样本限制如实保留 |
| 校准 | 四条实际评分路径独立 Train 阈值网格；FPR≤5% 下最大化 TPR；Dev FPR≤5%、TPR≥80% | 阈值可解释、可复算；不同评分方向不能共用阈值，增加每路正负例需求 |
| 最少样本 | 每路径 Train 20 正/20 负，Dev 10 正/10 负；七类控制题各 split 各≥3 | 这是最低工程样本门，不宣称统计保证；实际路径暴露不足时保持未校准 |
| 性能 | 公开 Train 三轮最大 p95×1.5 向上取整；当前建议 lexical 50 ms、整链 13000 ms | 已测实数替代任意 SLA；仅单文档 pilot，正式同负载三轮每轮≥100 次仍须验收 |
| nDCG | 0/1/2 等级、指数 gain、稳定覆盖单元去重、同 scope 全部合法来源的 IDCG | 两 arm 理想分母相同；匹配/golden 留待 Task 2，不提前产生分数 |
| producer | 810 旧参考不删；source/identity/value 相同，locator 迁移必须独立重放；未审/未评分=0 | 避免新 parser 输出自证为真值；需要单独来源核验及全量差异记录 |

CI 选择 percentile 而非逐题 permutation，原因是当前重心为组相关下的效应区间与
固定业务门，并未把 p-value 作为晋升条件。exact McNemar 仍报告，相关题目下只作描述。
校准选择经验阈值而非训练概率模型，减少新增模型与复现成本；路径无合法阈值时拒绝充分性。

## 生效与复议

历史机器字段位于 [gates v0.3](../evaluation/p3/lexical-ab-gates-v1.json)，原字节保留。
当前使用[已采纳 gates](../evaluation/p3/protocol-adopted-v1/gates.json)，
`status=adopted-frozen`，三项 adoption 均 adopted，record hash 绑定实际采纳收据。
采纳需明确记录政策版本/hash；不能只把 JSON status 改为 adopted 即声称其余前置满足。
如正式 corpus 的负载规模、模型、输出来源契约或评分表示变化，须新版本、保留旧结果，
在正式 Dev 前重新登记。Holdout 开封后不得调整这些政策继续调参。
