# P3 公开四路校准实测结果与采样口径修复

四路完整测量 **856/856 执行，执行失败/评分错误 0/0**，但校准 **0/4 通过**。
本阶段修复评测采样器，未登记生产阈值，正式 P3 仍开放。
此前[启动与预检记录](./2026-10-14-p3-calibration-runtime.md)保留为阶段快照。

## 同版本完整实测

工程身份 `wyh\fintrace-engineering` 使用自身 SSH 密钥，
对 160 正例和 54 条独立批准负例逐条执行四路，每路 214 调用。
真实模型、HTTP 原件、原候选限额及生产应用保持；应用代码摘要为
`3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。
后三路按事先登记配置触发实际降级出口，不替代正式三轮性能或可靠性验收。

| 核验项 | 最终结果 |
| --- | --- |
| 正常 rerank 完整来源 | Train 100/100、Dev 60/60 |
| RRF 完整来源 | Train 93/100、Dev 58/60 |
| 词法完整来源 | Train 96/100、Dev 53/60 |
| 向量完整来源 | Train 89/100、Dev 54/60 |
| 数值答案槽 | 192/192 精确匹配（48 槽×四路） |
| 辅助事实 | 128/128 精确匹配（32 项×四路，另计） |
| 负例状态及无数值答案 | 216/216 状态符合预登记；216/216 无数值答案 |
| 原件范围与引文摘要 | 95,970 个交付片段完整性检查通过 |
| 配置/语料守卫 | 228 文件同源；13 表及 HTTP 原件库前后字节相同 |
| 完整封存 | 1,738 原始成员、20 分包、33,974,244 字节，逐项摘要复核通过 |

[独立审计](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-measurement-audit.json)、
[完整摘要](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-measurement-summary.json)及
[全部输出索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-measurement-results-index.json)
保留完整 856 份交付与 856 份评分记录、源码、协议、审批、日志、Train 冻结及 Dev 验证。
审计独立重算阈值与指标，核对冻结标签记录及片段；未重新访问数据库重算 Top10 覆盖或来源标签。

原采样器取包内最高相关性分值，得到下列 **原始分值代理指标**：

| 路径 | Dev TPR | Dev FPR | 校准结论 |
| --- | --- | --- | --- |
| rerank | 39/42 | 2/10 | 未通过 |
| RRF | 0/40 | 0/12 | Train 只能选择拒绝全部，未通过 |
| 词法 | 26/35 | 5/17 | 未通过 |
| 向量 | 18/36 | 2/16 | 未通过 |

这些分值代理误报不等于系统实际误答。rerank 的两条 Dev missing_fact
已有 `numeric_cell_ambiguous` 拒绝原因，均 insufficient 且无数值答案；
最高相关性分值仍被采样器纳入阈值判别，混淆了检索相关性与答案格资格。

## 修复与冻结原件重放

采样器现在按必需子需求取分：数值需求只使用具有答案值资格的 Table row，
计算回退原值不能充作计算结果；确定性事实/计算不产生概率分值。
每项概率需求取本路最佳分值，再取必需需求中的最弱分值；缺资格保持 `null`，不填零。
文本需求继续使用实际交付本路分值。该修复针对本批唯一答案格与计算前提，
不将离线重放声明为所有请求前提或完整生产验收。

对同一冻结批次重放：**24 个分值载体变化，涉及 Train 3/Dev 3 条查询×四路**，
均由原始分值变为 `null`；其余载体保持。
原批次未改写、新模型请求 0、Dev 不参与阈值选择。

| 路径 | Train 有分值正/负 | Dev 有分值正/负 | 修复口径的诊断结论 |
| --- | --- | --- | --- |
| rerank | 70/17 | 42/7 | 负例数量不足，未拟合；至少再需 Train 3、Dev 3 |
| RRF | 63/24 | 40/9 | Train 拒绝全部；Dev 负例数量不足 |
| 词法 | 66/21 | 35/14 | Dev TPR 26/35、FPR 5/17，未通过 |
| 向量 | 59/28 | 36/13 | Dev TPR 18/36、FPR 2/16，未通过 |

有效分值样本数与分类指标分母分开；`null` 不扩充有效样本数，也不删掉预登记分类分母。
rerank 未拟合时的拒绝全部指标不能解读为模型本身 TPR 为零。
[诊断重放](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-requirement-eligibility-replay-v2.json)
保留全部 Train/Dev 及变化；新工具核验原始文件清单后重放，与该记录的变化及 Train/Dev 逐项完全一致。
这属于离线诊断，**不是新的独立 Dev 验收**。

| 修复项 | 回归/实证 |
| --- | --- |
| 高相关性但答案格不唯一的样本不得进入校准 | 本轮 Dev missing_fact-2 的真实分值 0.9906291365623474 固化回归 |
| 数值需求只取有效表值，计算回退不得冒充答案 | 表格/文本竞争与 compute 拒绝回归通过 |
| 文本及确定性需求保持各自分值含义 | 文本保留与事实无概率分值回归通过 |
| 新负例固定公开范围、问句独立 | 私有/错 split/未来报告/重复摘要拒绝回归通过 |
| 两解释器相关回归 | Python 3.13、3.11 各 83 通过，失败/错误/跳过 0 |

原件校验与相关回归的[审计](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-eligibility-fix-audit.json)
及[完整质量索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-eligibility-fix-quality-index.json)
保留新工具、源码、测试 XML 和精确重放。
第三方 Starlette 弃用告警保留；未运行集成测试。

## 下一道门

新 [6 条文本负例复核册](../evaluation/p3/public-calibration-eligibility-negative-supplement-v1/review.md)
固定 Train 3/Dev 3，独立批准 **0/6**、新有效分值 **0/6**。
完整原件扫描 15,246 块、281,294 格，记录全部 36 条 2028 上下文；
包摘要 `1de7aafc254b81d02b4d1eb12af2a0cba5cb53ec2ee31a7ece6c8af4f39308f1`。
本包不展示候选响应。原件此前已用于公开评测，新问句仍属未来年度披露缺失主题，
不声称新文档或跨主题泛化。年份扫描不能代替负责人语义复核。
原 54 条批准不覆盖这 6 条新问句；批准后仍须真实采样，并按修复版本重新冻结 Train、验证 Dev。

补足数量只能解除样本门，不能保证四路分值可分或校准达标。
四路通过前不登记生产阈值；P2 810 兼容、八项实际绑定、正式性能及私有封存/一次消费仍开放。
本次未读 Holdout；Nacos 按既有授权继续暂时停止。

复跑入口：`scripts/p3_replay_calibration_eligibility.py --run <原完整批次> --output <新诊断文件>`；
新原件复核准备入口：`scripts/p3_prepare_calibration_eligibility_negatives.py --output <新目录>`。
输出拒绝覆盖；正式真实采样仍使用 `scripts/p3_run_public_calibration.ps1`，并需先接入新审批。
