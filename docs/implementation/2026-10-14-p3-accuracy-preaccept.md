# P3：准确性优先协议采纳与公开预验收

2026-10-14，用户指示“采纳你的草案然后开始公开准确性预验收”。
[ADR-0047](../adr/0047-p3-accuracy-first-protocol.md)已采纳，
[协议 v2](../evaluation/p3/protocol-adopted-v2/protocol.md)及实际授权收据已生成。
原草案字节、v1 四文件和原 13s 失败均保留，旧轮不重判。

## 已完成的政策与准备核验

| 项目 | 最终准备结果 |
| --- | --- |
| 新政策 | 唯一变化是将全链 13,000ms 从阻断门改为必须报告的目标；未改质量、校准、50ms、可靠性、相对性能或模型/候选预算 |
| 原包 | v1 gates、收据、索引及文本与 `1a7b77b` 逐字一致 |
| 新协议就绪 | 政策缺项 0；正式实际产物绑定缺项仍为 8，不签正式通过 |
| 实际工程预检 | `wyh\fintrace-engineering` 自身 SSH 密钥、公开只读库；160 正例/42 负例草案，模型调用 0 |
| 负例实库前提 | 42/42；独立语义复核 5/42，待复核 37，不能把机器前提检查当作独立标注批准 |
| 守卫 | 13 表及原件库前后完全相等；共享只读快照；私有读取 0 |
| 相关回归 | Python 3.13 与 3.11 各 153 通过，失败/错误/跳过均为 0 |
| 全量单元 | 正常提交钩子 3,431 通过，失败/错误/跳过均为 0；集成按既有钩子选择不执行 |
| 静态检查 | 全范围 Ruff 通过，467 文件格式检查通过；5 个协议/评测脚本 Mypy 通过 |

实际准备证据见[核验摘要](./2026-10-14-p3-accuracy-preaccept-evidence/adoption-preflight-audit.json)、
[工程预检摘要](./2026-10-14-p3-accuracy-preaccept-evidence/preflight-summary.json)及
[原件索引](./2026-10-14-p3-accuracy-preaccept-evidence/preflight-results-index.json)。
预检源码版本独立封存；之后的测量入口补齐政策原件归档与运行后摘要校验，
因此预检不冒充最终测量版本的准确性成绩。Starlette/httpx 第三方弃用警告保留。
实现阶段提交为 `1140a11`，未 push；最终单元与正常钩子原件见
[质量封存索引](./2026-10-14-p3-accuracy-preaccept-evidence/final-quality-index.json)。

## 改动与回归

| 位置 | 改动、原因与验证 |
| --- | --- |
| `p3_protocol_contract.py` / `p3_adopted_protocol.py` | v2 使用独立契约及真实收据；只接受本次授权的政策差异，重签后降低质量、50ms、可靠性或伪造绑定仍拒绝；v1 不接受 v2 字段 |
| `p3_adopt_accuracy_first.py` | 只创建新版本，绑定已批准提案、父协议和政策摘要；不覆盖原包、不填假绑定 |
| `p3_public_fullchain_perf.py` | 新运行默认 v2，支持显式 `--gates` 重放 v1；13s 目标独立输出，原 13s 超标样例在 v1 仍失败，v2 只免除该目标的阻断；失败、原件错误、缺通道及超限降级仍拒绝 |
| `p3_public_accuracy_preaccept.py` | 固定全部 160/42 输入，当前真实模型/HTTP 原件、并发 1、配置原超时；同次 Top10/Top8、来源和切片评分在完整请求计时外进行；失败留分母/记零，空切片拒绝，未独立标注不拟合校准 |
| `p3_engineering_console_command.ps1` | Windows 读取函数不补 NUL，旧启动助手把封送缓冲尾字误判为用户输入；按实际读取数截取，并保存原长度。真实收据显示读取 264 字、封送 265 字，未清除用户输入；本机原生 PowerShell/C# 回归固定尾字 ⑰ 和越界拒绝 |

## 已启动的公开准确性测量

已自动从现有工程身份窗口启动：

```powershell
& 'D:\fintrace-engineering\scripts\p3_run_public_accuracy_preaccept.ps1' -OutputDirectory 'D:\fintrace-engineering\backend\var\p3-public-accuracy-measurement-v1'
```

注册范围为公开 Train/Dev，160 正例与 42 负例草案，使用已采纳 v2。
工程程序在新目录保存注册、源码、协议原件及索引、原始响应、分层评分和守卫。
本节记录的是已启动的批次，**准确性成绩仍须等该批次完整结束和核验**；
退出码 0 仅表示有效采样完成，不等于质量或 P3 正式通过。

四路原生分值仅作为校准观察数据：尚未产生独立充分性标签、Train 拟合阈值
及 Dev 验证产物，状态保持 `insufficient_score_uncalibrated`。
本轮没有三轮正式性能判定、P2 810 条兼容、私有生产/封存或候选消费。
Nacos 仍按先前授权暂时停止；不据此宣称并发或竞争负载能力。

## 剩余公开负例独立复核准备

已形成[37 条负责人复核册](../evaluation/p3/public-negative-semantic-remaining-v1/review.md)，
逐条绑定预登记问句、标签、冻结原件、批准财务输入及实库前提。
37/37 control ID 去重及条目数核验、3/3 原件摘要核验通过；新增批准仍为 **0/37**，
原 5 条已批准收据保持。包摘要和批准边界见
[复核请求](../evaluation/p3/public-negative-semantic-remaining-v1/review-request.json)。

复核册不展示候选响应或匹配成绩，避免用系统有没有答对选择标签。
日期字面扫描不能证明原件不存在事实，复核册明确要求核对精确审计身份和原文。
负责人批准前保持 pending，不用“42/42 实库前提成立”代签语义复核。

2026-10-14，负责人明确回复“已审阅，37 条语义复核通过”。
已生成[实际批准收据](../evaluation/p3/public-negative-semantic-remaining-reviewed-v1/owner-approval.json)，
绑定原包 `c215f216f9303d13213b9d48b58cf4120772a47d3bf698144fdf0ae7137e1f10`。
37/37 问句与控制项摘要再次核验；新 37 条与原 5 条无交集，合并正好覆盖
全部 **42/42** 预登记控制题，见[合并索引](../evaluation/p3/public-negative-semantic-remaining-reviewed-v1/combined-review-index.json)。
原 pending 复核册和原五条收据保持字节不变。

运行中的批次启动时仍只登记 5/42，不能改写它的原件或复核计数。
新收据的运行入口消费尚待接入；该批准不产生评分校准阈值，也不签正式 P3 通过。

## 完整公开批次结果

`p3-public-accuracy-measurement-v1` 已完整结束，工程窗口确认退出码 **0**。
202/202 原始输出和评分均保留，223 个源码/配置及协议原件同源，
13 表与原件库前后逐字相同。该退出码表示有效采样完成，质量整体验收仍未通过。

| 项目 | 精确结果 | 判定范围 |
| --- | --- | --- |
| 正常执行 | 202/202；执行失败 0、评分错误 0、降级 0 | 本批次可靠性通过 |
| 来源完整 | Train 100/100、Dev 60/60；必需来源组 203/203 | 公开来源观察通过 |
| Single-hop Recall@10 / MRR@10 | Train 50 题：1.0 / 0.9266666666666665；Dev 30 题：1.0 / 0.9055555555555554 | 两 split 观察门均通过 |
| Table Recall@5 | Train 25/25、Dev 15/15 | 两 split 观察门均通过 |
| 切片 Recall@10 | Train SEC/en 39/39、A_SHARE/zh 31/31；Dev SEC/en 22/22、A_SHARE/zh 20/20，均为 1.0 | 两市场语言切片观察门均通过 |
| Structured 路由 | Train 30/30、Dev 18/18 | 路由观察门通过 |
| 实际数值答案 | 48/48 值、单位、倍率、币种、身份及计算输入核验，错误 0 | 诊断题的辅助 facts 不充作数值答案槽 |
| 诊断题辅助事实 | 32/32 完整身份和 Decimal 值核验，错误 0 | 单独来源证据分母 |
| 负例行为 | 42/42 状态匹配、42/42 无数值答案 | 当前批次观察通过；批准收据时间边界保持 |
| 源片段完整性 | 14,805 次已交付片段的 scope、引文规范化与摘要检查，错误 0 | 不是独立来源单元计数 |
| 正例充分性 | 48/160 为 sufficient；112/160 为 insufficient，112 条均有 score_uncalibrated | 质量整体验收未通过 |
| 全链耗时观察 | p95 67,531.00000000268ms，最大 131,671.99999999866ms | 13s 目标未达；不是正式三轮性能 |
| 词法耗时观察 | Narrative p95 56.539400000474416ms、Table 58.681299997260794ms | 本轮观察超过 50ms；负载含 Train/负例且有评分间歇，不能替代正式三轮或与旧通过轮拼接 |

274 次模型 HTTP 尝试中 **14 次 ReadTimeout、0 次非 200 响应**；超时重试及其等待完整保留。
主要长尾仍在模型 HTTP 响应等待，不能称为供应商纯计算或纯排队。
本轮没有调整模型、候选数、超时、失败分母或生产 SQL。

独立审计重新核对固定分母、聚合公式、实际数值载体、已交付源片段和文件摘要，
没有重新调用模型。Top10 的覆盖判定沿用已封存来源评测器；本次没有再次按实库逐 chunk
重放覆盖。完整[批次摘要](./2026-10-14-p3-accuracy-preaccept-evidence/measurement-summary.json)、
[独立核验](./2026-10-14-p3-accuracy-preaccept-evidence/measurement-independent-audit.json)及
[430 份原件索引](./2026-10-14-p3-accuracy-preaccept-evidence/measurement-results-index.json)
已封存，ZIP 每卷低于 2MiB，没有筛掉失败、超时或不利样本。

## 校准与正式验收的剩余边界

当前四路分值观察均为 Train **70 正例/9 负例**、Dev **42 正例/9 负例**。
相对每路 20/20 与 10/10 最低样本门，带分值负例至少还缺 **Train 11、Dev 1**。
实际评分出口为 rerank 130 次、none 72 次；rrf/lexical/vector 当前只是通道分值观察，
不能冒充其独立实际出口验证。不能把未执行的分值填 0、重复已有题目充数量或拟合假阈值。
具体分母见[校准准备分析](./2026-10-14-p3-accuracy-preaccept-evidence/calibration-readiness-analysis.json)。

37 条新批准收据的接入校验原型在两个 Python 环境各 **6 项回归通过**，
改角色、改标签、改原件、改收据或重签副本均拒绝；原型尚未接入当前测量入口，
不会改写本轮注册时的 5/42。原型和测试原件随批次证据保存。
下一项是接入真实批准收据、补齐独立带分值样本并进行四路 Train 校准/Dev 验证。
FPR≤5% 与 TPR≥80% 的门不放宽；P2 810 条兼容、八项实际绑定及私有封存/一次消费仍开放。
