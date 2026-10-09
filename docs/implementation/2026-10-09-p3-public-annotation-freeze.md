# P3 公开 160 题复核与跨页补充冻结

负责人对绑定的“新增 110 题及跨页补充”问题实际回复“通过”。已登记独立复核收据：原 50 题审批保持，新 110 题审批绑定本次公开包；Train 100 / Dev 60 的标注复核完成。此次不关闭正式 Task 4，也不替代 corpus binding。

复核包摘要：`94532047cfc0a360742d13412eb06f57bce80a099557b5b16fb50b84b70165bf`。

| 冻结核验 | 最终结果 |
|---|---|
| 当前用户实际答复 | “通过”；完整请求及 question item ID 已记录 |
| 新题独立复核 / 原已复核题 | 110 / 50；合计 160 |
| 审批、来源、指南、冻结正文及状态检查 | 14 / 14，通过 |
| 规范正文变更 | 0；跨页补充仅更新标题和状态 |
| 旧 Gold、来源目录、指南及审批 | 保持原字节，不改写历史 pending 快照 |
| 当前运行 binding / 正式验收 | unbound / false |

[实际审批](../evaluation/p3/public-train-dev-160-reviewed-v1/owner-approval.json)、[独立复核收据](../evaluation/p3/public-train-dev-160-reviewed-v1/annotation-review-receipt.json)和[冻结清单](../evaluation/p3/public-train-dev-160-reviewed-v1/freeze-manifest.json)单独保存。[跨页原表规则](../evaluation/p3/public-train-dev-160-reviewed-v1/annotation-guide-continuation-v1.md)已冻结，原指南 v1 摘要保持 `1bc523b2492b386ab61b6469a013cb4331716ff0f95b03d151bef56030c9e837`。

新收据是公开题目标注审批记录，不冒充原 `p3-guideline-pilot-receipt-v1`，不把 160 题当作 200 题，也不批准负例。后续正式封存须绑定新增标注收据及跨页补充，并完成剩余私有题目、负例、协议与隔离收据。

源证据沿用[160 题工程核验](./2026-10-09-p3-public-train-dev.md)的 203/203 来源组和 2,397 单元测试；本次仅新增审批/冻结文档，未重跑业务评测或读取私有正文。冻结核验及历史保护的实际结果见[最终验证](./2026-10-09-p3-public-annotation-freeze-evidence/verification-final.json)。首次前向结果链接检查快照保留，最终检查已确认结果文件对应本次明确输出。

复跑入口（输出必须使用新路径）：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-public-annotation-freeze-evidence/verify.py backend/var/public160-freeze-check-new.json
```
