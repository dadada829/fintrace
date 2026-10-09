# P3 Task 4：负责人复核通过及指南 v1 冻结

负责人在明确绑定 50 题与指南包摘要的复核请求中回复“通过”。
本阶段据此归档实际用户复核结论、生成项目要求的 reviewed 收据并冻结指南。
原 [草案交付](./2026-10-09-p3-guideline-pilot-50.md)及其 pending 状态保留为历史快照。

| 最终有效检查 | 结果 |
|---|---|
| 审批/收据/冻结一致性 | 9 通过，0 失败 |
| 复核题数 | Train 50、Dev 0，合计 50 |
| 批准包文件摘要 | 6/6 一致，原草案未改写 |
| 指南冻结变更 | 仅标题与状态；规范正文逐行一致 |
| 已批准原指南摘要 | `25b5f4ad2496df5ab1f0dcbde4b6e91b6b0a6ff95c5dfa26085da08e2471894d` |
| 冻结指南摘要 | `1bc523b2492b386ab61b6469a013cb4331716ff0f95b03d151bef56030c9e837` |

复核依据为负责人本会话中的明确结论；工程自动检查不充当人工复核。
审批绑定的包摘要为 `08e7b62b0925fa8b25da2f8cd06513c1f7d049183925a405038cab13ea9f0f25`，
审批范围为公开 50 题与指南，不包括正式评测协议、语料绑定或私有隔离。

当前采用 [annotation-guide-v1.md](../evaluation/p3/annotation-guide-v1.md)，
[负责人审批](../evaluation/p3/guideline-pilot-50-reviewed-v1/owner-approval.json)、
[GuidelineReceipt](../evaluation/p3/guideline-pilot-50-reviewed-v1/guideline-receipt.json)及
[冻结 manifest](../evaluation/p3/guideline-pilot-50-reviewed-v1/freeze-manifest.json)单独保存。
收据通过 `scripts/p3_seal_holdout.py` 的严格模型验证，供后续负责人密封入口使用。
它不会将已批准包中的 `binding=unbound` 变成实际语料绑定。

[复跑脚本](./2026-10-09-p3-guideline-freeze-evidence/verify.py)、
[一致性结果](./2026-10-09-p3-guideline-freeze-evidence/verification.json)、
[1405 项既有文件基线](./2026-10-09-p3-guideline-freeze-evidence/protected-baseline.json)及
[文档/摘要审计](./2026-10-09-p3-guideline-freeze-evidence/audit.py)归档。
本阶段只增审批/冻结文档与当前状态索引，没有改变工程代码；沿用前阶段同一代码候选的
2383 条单元测试通过结果，不重复业务测试。提交执行适用的文档/JSON/依赖锁钩子。

在项目根目录复跑，传入不存在的输出文件：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-guideline-freeze-evidence/verify.py backend/var/guideline-new-freeze-verification.json
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-guideline-freeze-evidence/audit.py backend/var/guideline-new-freeze-audit.json
```

50 题指南试点及其负责人复核门已完成。下一步按冻结指南扩充正式 200 条题集和负例，
完成至少六份未见报告资格、协议采纳以及正式隔离，再进行正式 split/seal。
保留用户要求的 root SSH，不消费正式 Holdout；当前工程管理员隔离和宿主机隔离仍未成立，
`corpus_binding_verified=false`、`formal_acceptance=false`、`task4_formal_ready=false`。
