# R12 后继的当前开发覆盖

日期：2026-10-19。实际回放六份现行完整输入与报告，未绑定财务数字均为零。

| 范围 | 报告数 | 表格事实 | 段落金额 | clear | triggered | unassessed |
|---|---:|---:|---:|---:|---:|---:|
| 三份目标 | 3 | 290 | 4 | 26 | 1 | 69 |
| 六份报告 | 6 | 575 | 5 | 38 | 2 | 152 |

当前 R11/R12 披露准入共七条。表格快照与历史报告保持原样；新段落金额只进入包含它们的后继完整输入。详细路径、身份及逐份结果见 [coverage.json](coverage.json)，接线与验证见 [R12 准入记录](../r12-admission-v1/README.md)。本地消费清单仍为 33 文件/32 家族，未新增独立 gold、同业或未见材料，模型发送零。

```powershell
backend/.venv/Scripts/python.exe scripts/p5_verify_policy_admission.py --verify-only
```
