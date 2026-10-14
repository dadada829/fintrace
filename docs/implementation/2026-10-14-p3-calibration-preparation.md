# P3 公开复核收据接入与校准补充样本准备

当前结论：原 42 条公开负例的批准收据已接入，真实工程身份只读预检通过。
新增 12 条校准负例复核册已准备，独立批准和有效分值仍为 0，尚未拟合校准阈值。
本阶段不改模型、生产 SQL、50ms 门或准确性标准，也不重写前一批 202 条请求的原件。

## 收据消费与实库前提

旧五条加载器保持原逻辑；新 37 条由独立加载器核验负责人批准原件摘要、
问句、标签、原报告摘要与批准时的前提。新旧收据必须无交集并完整覆盖 42 条。
新收据与重新计算的实库语料摘要、谓词逐项比较，不能覆盖工程前提失败。
公开准确性入口默认消费新旧收据；旧 CLI 不传新参数时仍支持原五条历史范围。

| 核验 | 最终结果 |
| --- | --- |
| 实测身份 | wyh\fintrace-engineering，自身 SSH 密钥 |
| 公开预检 | 正例 160、原负例 42；模型请求 0；退出码 0 |
| 独立复核消费 | 42/42，原收据 5、新收据 37；七类各 6 条 |
| 当前语料前提 | 42/42 成立，待核验 0 |
| 来源/配置同源 | 实际归档 224 文件与本机文件摘要相同；协议原件保持 |
| 语料/原件库守卫 | 13 表前后原字节相同；原件库前后原字节相同 |
| 相关回归 | Python 3.13 与 3.11 各 46 通过，失败/跳过 0 |
| 全量单元 | Python 3.13：3,459 通过、108 集成项未选择；失败 0 |

相关回归覆盖：重签收据不能冒充新批准，问句/标签/原件/种子漂移拒绝，
重复 ID、旧收据缺失或重叠拒绝，七类当前语料摘要与谓词漂移拒绝。
FastAPI/Starlette 的已知第三方弃用告警保留。

本次预检的应用代码摘要仍为
`3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。
前一批摘要中的启动时 5/42 复核计数以及批准索引当时的
`runtime_loader_consumed_new_receipt=false` 保持历史快照，本次新消费收据单独封存。

完整[预检摘要](./2026-10-14-p3-accuracy-preaccept-evidence/reviewed-preflight-summary.json)、
[原件索引](./2026-10-14-p3-accuracy-preaccept-evidence/reviewed-preflight-index.json)、
[独立核验](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-preparation-audit.json)和
[回归原件索引](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-preparation-quality-index.json)已保存。

## 校准补充负例复核册

前一批每路带分值负例 Train 9、Dev 9，相对 20/10 的样本门至少缺 11/1。
本阶段预先固定 Train 11、Dev 1，选用 12 个不同公开报告，
与原 42 条负例所用报告无交集；所有报告均为 seen 且遵循原文档 Train/Dev 切分。
没有按照候选分值筛选、复制旧请求或读取 Holdout。

对 12 份原字节摘要核验后的报告重新解析，扫描 **26,637 块、624,756 格**，
保存全部 **107 条 2028 上下文**及其原表整行、表头、标题或文本定位。
解析器输出 4 条 `pdf_quarter_report_period_ambiguous` 告警已保存；
原件链接完整提供，年份扫描只作辅助，不代替语义缺失的独立复核。

[12 条公开校准负例复核册](../evaluation/p3/public-calibration-negative-supplement-v1/review.md)
及[问句与原文依据](../evaluation/p3/public-calibration-negative-supplement-v1/controls-and-original-contexts.json)
不展示系统响应；标签预登记为 insufficient。
包摘要：`bc975c125f5153866976194cb9dfcafbc05f5cc651e0ec992e44ba61b93c463f`。
原包字节保留，只排除这一个包的自动空白/换行改写；JSON、密钥、大小和业务质量门继续执行。

**待负责人批准 0/12；实际带分值新样本 0/12；校准拟合 0/4。**
原 37 条批准不覆盖新问句。新题均属未来年度缺证据主题，
不能据此宣称跨主题泛化；即使复核成立，仍需实测确认分值，空分值不能填零。

## 下一项与剩余边界

负责人完成新题独立复核后，登记真实批准收据，再执行四路实际评分出口采样，
核对全部必需需求与来源，按冻结协议在 Train 选阈值、在 Dev 独立验证。
不得把本轮的通道分值冒充 rrf/lexical/vector 的实际出口，
不得用 Dev 选阈值或放宽 FPR≤5%、TPR≥80%。
P2 810 条兼容、八项实际绑定、正式三轮性能及私有封存/一次消费仍开放。
本次无模型测量，不产生新的性能通过结论；Nacos 继续按既有授权暂时停止。

复跑入口：`scripts/p3_run_public_accuracy_preaccept.ps1 -PreflightOnly`。
补充包生成入口：`scripts/p3_prepare_calibration_negatives.py --output <新的公开复核目录>`。
所有生成入口均要求新输出目录，不能覆盖现有包。
