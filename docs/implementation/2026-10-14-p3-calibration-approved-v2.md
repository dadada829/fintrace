# P3 新六条批准接入与修复版本全量校准

负责人对[新 6 条公开复核册](../evaluation/p3/public-calibration-eligibility-negative-supplement-v1/review.md)
实际回复“通过”，已形成独立[批准收据](../evaluation/p3/public-calibration-eligibility-negative-supplement-reviewed-v1/owner-approval.json)。
当前独立批准负例 **60 条**（原 42、新 12、新 6），旧包及旧收据保持。
工程身份只读预检完整通过；修复版本完整 **220 输入×四路=880 调用**
于 **2026-10-14 22:30:49** 自动启动，尚未判定完成或通过。

## 批准与运行接入

新收据绑定实际回复、六条冻结问句、预登记标签、split 和原件摘要，
不包含系统响应、评分成绩或阈值批准。
新复核请求摘要为 `c167efe9854732879f1bf88b93da7c096e36a35f34ae699aa4d066494cf3bd5c`，
收据摘要为 `177e5c8aa425b7c336fb863446b1c33d6f1a5ed491d8371bdef0fe064b8ec7c2`。
运行加载分别核验旧 12 条与新 6 条固定收据；旧批准不能替代新批准。
来源校验也分别登记各收据摘要，不将新六条错误归到旧十二条收据下。

固定输入为 160 正例、60 负例，Train 135、Dev 85，每路全部执行。
概率适用范围为原 112 正例与 36 负例，共 148 条，
剩余 72 条确定性输入仍全部执行，另计且不扩充概率误报率分母。
有效分值计数仍取决于实际来源支持与分值资格；批准及计划数量不充当有效分值。

## 最终只读预检

| 项目 | 有效结果 |
| --- | --- |
| 身份/退出 | `wyh\fintrace-engineering`，自身 SSH 密钥，退出码 0 |
| 正例批准 | 160/160 及已批准 Adobe 三题来源更正核验 |
| 原负例 | 42/42 实库前提及独立收据核验 |
| 旧十二条补充 | 12/12 前提，107/107 原件上下文与实库一致 |
| 新六条补充 | 6/6 前提，36/36 原件上下文与实库一致 |
| 源码/配置及守卫 | 230 文件逐项同源，13 表及原件库前后字节相同 |
| 模型请求/阈值拟合 | 0/0，仅只读预检 |
| 相关回归 | Python 3.13、3.11 各 88 通过，失败/错误/跳过 0 |

[预检摘要](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-approved-v2-preflight-summary.json)、
[独立审计](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-approved-v2-preflight-audit.json)及
[原件/回归索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-approved-v2-preflight-index.json)
封存源码、协议、全部批准包、真实前后快照、原文重放、日志和两环境测试 XML。
第三方 Starlette 弃用告警保留。新复核扫描中的 6 条 PDF 期间歧义告警保留在上一阶段原始构建日志，
未用扫描告警代替负责人语义结论。集成测试未运行。

上一阶段采样器修复提交为 `a31686d`，常规提交质量门全量 **3,483 单元通过**，
失败/错误/跳过 0；[提交质量索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-results-stage-quality-index.json)
保存原始钩子日志及完整 XML。已本地提交，未推送。

## 当前真实测量边界

输出目录：`D:/fintrace-engineering/backend/var/p3-public-calibration-measurement-v2`。
本轮从头执行全部输入，使用 `production_requirement_eligible_scores_v2`，
不拼接旧轮成绩，不复用整次响应缓存。
模型、真实 HTTP 原件、候选上限和生产应用代码保持；
应用代码摘要仍为 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。
Train 全部完成后先摘要冻结阈值，再执行 Dev；Dev 不选阈值。
每路仍要求 Train 20 正/20 负、Dev 10 正/10 负，FPR≤5%、TPR≥80%；
缺值不填零，失败/未标注不删分母。

新问句在已使用的公开报告上新增，仍属未来年度披露缺失主题，
不能声称新文档、跨主题或私有泛化。
完整新批次尚未结束，不能声称正常重排有效样本已补齐或四路校准通过。
生产阈值未登记，受控降级配置不替代正式性能三轮与可靠性；
P2 810 兼容、八项实际绑定和私有封存/一次消费仍开放。本次不读取 Holdout。
