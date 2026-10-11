# P3 五条公开负例语义复核与前提补齐

原有五条 FY2028 待定负例已完成负责人独立语义复核。重新核验 42 条公开负例的实库前提，42/42 通过，待定 0；其中独立语义复核为 5/42，其余 37 条不借用本次审批。正式 P3 验收仍开放。

| 本阶段实际结果 | 分子 / 分母 |
|---|---:|
| 五题原文核验与负责人结论 | 5/5 |
| 含 2028 的实库记录逐条回读冻结原件 | 36/36 |
| 七类负例实库前提 | 42/42，每类 6/6 |
| 独立语义复核 | 5/42 |
| 新增摘要、范围和授权拒绝回归 | 9/9 |
| 当前工作树单元测试 | 2905/2905；失败/错误/跳过均 0 |

五份冻结报告的所有存储记录均扫描，含 2028 的记录分布为 Apple 9、Amazon 9、平安 1、Microsoft 7、JPMorgan 10。每条记录按原 HTML 段落锚点或原表行列回读核对，表格提供整行与表头。2028 出现在未来准则生效/采用、债务及付款安排、税项结转、激励期限或监管目标中；负责人在实际复核请求中回复“通过”，结论绑定原问句、原件 SHA 和复核包 `bfc3a3360db595f707d684cacdc2b22cb6767eb1471bf17e47bcaeae715075d0`。

校验入口只接受负责人 `reviewed` 结论，逐文件摘要、五题范围、控制摘要、原件及年份记录数量漂移均拒绝。未提供复核包时仍保留原 37/42 行为，不把自动年份扫描代签为独立复核。后续换运行 UUID 或事实产物时须重新扫描当前来源前提；原问句/原件/复核字节变更必须重新复核。

CentOS 新版公开语料前后指纹保持 `6a394c0d112ddbbb1cf6eeb1e90d9b1f71c05b210d98156caffbbf82bda4661f`，题目分母 160+42 和原批准 Gold 不变。没有读取私有 Holdout，未改 root SSH 或 VM 权限。引用与三题绑定继续执行，本阶段没有新检索成绩。

证据：[负责人原文复核包](../review/2026-10-11-p3-five-negative-semantic-evidence/review.md)、[实际审批收据](../review/2026-10-11-p3-five-negative-semantic-evidence/review-receipt.json)、[42 条最终实库核验](./2026-10-11-p3-five-negative-review-evidence/validation.json)、[逐项前提与复核绑定](./2026-10-11-p3-five-negative-review-evidence/predicate-receipts.json)、[9 条回归](./2026-10-11-p3-five-negative-review-evidence/negative-focused.xml)、[文件摘要](./2026-10-11-p3-five-negative-review-evidence/files.sha256.json)。

复跑：选择 `FINTRACE_P3_PUBLIC_RUNTIME=public-v2-20261011` 后，执行 `scripts/p3_public_negatives.py --output <新目录> --semantic-review docs/review/2026-10-11-p3-five-negative-semantic-evidence`。
