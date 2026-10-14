# P3 公开四路校准采样与独立验证

当前阶段：负责人批准新增 12 条负例已接入，工程身份预检通过；
完整四路测量已于 2026-10-14 21:10:42 启动，结果尚未判定。
不改写上一阶段的待复核快照，当前阈值仍未登记到生产。

## 批准收据与预检

负责人针对[12 条补充复核册](../evaluation/p3/public-calibration-negative-supplement-v1/review.md)
实际回复“通过”，[批准收据](../evaluation/p3/public-calibration-negative-supplement-reviewed-v1/owner-approval.json)
绑定原问句、标签、原报告摘要及包摘要，不包含候选成绩或阈值批准。
原 42 条收据保持，当前独立批准负例共 54 条。

| 预检项目 | 实际结果 |
| --- | --- |
| 身份 | wyh\fintrace-engineering，自身 SSH 密钥 |
| 正例来源审批 | 160/160 原批准及已批准 Adobe 三题更正核验 |
| 原负例 | 42/42 当前前提与独立收据消费 |
| 补充负例 | 12/12 原件前提核验，全部 107 条年份原文上下文与实库一致 |
| 模型调用/阈值拟合 | 0/0，仅只读预检 |
| 源码/配置原件 | 228 个文件逐项摘要一致，协议与批准包归档一致 |
| 前后守卫 | 13 表及原件库前后原始字节相同，退出码 0 |
| 相关回归 | Python 3.13 和 3.11 各 61 项通过，失败/跳过 0 |
| 全量单元 | 常规提交质量门 3,474 项通过，失败/跳过 0；集成测试未运行 |

应用代码摘要仍为 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。
FastAPI/Starlette 已知第三方弃用告警保留。
另用上一批全部 202 份冻结输出核对新工具的交付范围、引文摘要和分值载体，
202/202 通过；该检查不重算旧批次质量、不充作本次新评分出口实测。

[预检摘要](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-runtime-preflight-summary.json)、
[独立审计](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-runtime-preflight-audit.json)及
[完整原件/回归索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-runtime-preflight-index.json)单独封存。
实现及预检提交为 `abae912`，未推送；[提交质量原件索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-runtime-final-quality-index.json)
保留常规提交钩子结果及完整单元 XML。

## 事先固定的测量与阈值规则

完整输入为 160 正例、原 42 负例与新增 12 负例，共 **214 条**。
每条均执行四种配置，共 **856 调用**；不删失败，不缓存整次模型响应，
使用真实模型及生产 HTTP 原件读取。正常每路候选限额、RRF Top100、Rerank Top10、交付 Top8 保持。

| 配置 | 如何触发实际评分出口 |
| --- | --- |
| rerank | 正常生产依赖与四路检索 |
| rrf | 仅评测进程不配置 rerank，走生产 rerank_unconfigured 分支 |
| lexical | 不配置 rerank 与 embedding，向量路明确 skipped |
| vector | 不配置 rerank，在评测进程对词法入口注入登记异常，走生产通道隔离分支；向量仍实际调用 |

禁用与故障注入均限定本次评测进程，恢复上下文后不影响默认配置。
这些受控降级不作为正式可靠性或性能验收。
若最终实际路径不是目标路径，不能用贡献通道分值冒充该目标出口。

概率校准预登记 112 条带检索来源组正例及 30 条负例；
原负例中的 no_evidence、missing_fact、unknown_metric 18 条及新增 12 条参与。
其余 72 条确定性正/负例仍全部执行并保存，单独记录，不用来扩大评分误报率分母。
所有类别与适用范围在第一次调用前写入输入清单，不按测量成败筛题。

正例的标签按真实交付是否满足全部已批准必需来源组独立核验，
负例按已批准语义前提标记；不将系统的 sufficient/score_uncalibrated 作为训练标签。
范围、原件、引文摘要失败属于评分失败，保持原分母，不填标签。

所有四路 Train 完成后，先写入并摘要冻结阈值，再发第一条 Dev 请求。
逐路遍历 Train 实际分值及 reject_all，最大化 TPR 且 FPR≤5%；并列优先低 FPR、严格阈值。
Vector 使用距离越低越好，其余三路越高越好；Dev 不参与选阈值。
每路有效带分值样本仍要求 Train 20 正/20 负、Dev 10 正/10 负。
缺分值不填零，失败/未标注保留原分母且不得判通过；Dev 仍要求 FPR≤5%、TPR≥80%。

## 当前剩余边界

完整测量输出目录：`D:/fintrace-engineering/backend/var/p3-public-calibration-measurement-v1`。
目前只确认启动，不将此状态写成完成或通过。
四路验证通过前不登记生产阈值，不用本次受控配置替代正式三轮性能。
P2 810 条兼容、八项实际绑定及私有封存/一次消费仍开放；本次不读取 Holdout。
Nacos 继续按既有授权暂时停止。

复跑使用新输出目录：`scripts/p3_run_public_calibration.ps1`；
只读预检添加 `-PreflightOnly`。所有输出均拒绝覆盖。
