# P3 剩余负例与负责人私有标注准备

已交付七类公开负例请求草案 42 个，以及六份私有报告的 40 个正例、21 个负例标注分配。公开负例待语义复核及实库前提核验，已验证正式负例为 0；私有分配只有元数据，实际已标注私有问题为 0。该准备阶段不关闭 Task 4。

| 最终准备/核验 | 结果 |
|---|---:|
| Train / Dev 公开负例草案 | 21 / 21；各七类、每类 3 |
| 公开批准输入引用核对 | 126 / 126 |
| 同一真实输入减自身的零分母推导 | 6 / 6；没有报告零值格声明 |
| 私有来源资格元数据及分配 | 6 / 6 |
| 私有正例 Structured / Table / Narrative / Diagnostic | 12 / 10 / 10 / 8；合计 40 |
| 私有正例 SEC/en / A_SHARE/zh | 20 / 20 |
| 私有负例分配 | 21；七类、每类 3 |
| 篡改/假完成状态拒绝检查 | 10 / 10 |
| 实际私有正文、问题、答案读取 | 0 |

源准备包绑定资格版文档计划、公开 160 题真实审批收据和已冻结跨页补充。正例与负例不混计；P2 集合缺项不证明整份报告缺项，零分母推导不证明报告有零格。42 个请求草案未加入已经复核的 160 条 Gold，没有自动签发新语义复核或实库确认。

[公开负例复核册](../evaluation/p3/remaining-annotation-plan-v1/public-review.md)、[逐条来源前提](../evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json)、[负责人分配表](../evaluation/p3/remaining-annotation-plan-v1/owner-assignment-plan.json)及[负责人操作指南](../evaluation/p3/remaining-annotation-plan-v1/owner-runbook.md)可直接核对。负责人实际完成私有标注后，仅返回匿名计数与摘要，私有正文及标签留在 VM。

同时加强现有来源隔离回归：直接从真实 `owner_certified_unseen` 资格字段取得六份私有文档，先断言分母为 6，再验证公开 20 份不与之相交；避免使用 Gold 的 `unseen` 名称过滤另一种 roster schema 导致空集合断言。

当前完整单元测试 2,397 通过，失败/错误/跳过为 0，105 条集成由既有配置排除。Ruff、362 文件格式、229 文件 mypy 和锁检查通过；保留既有 Starlette/httpx 弃用警告。此轮没有新检索成绩，公开来源 203/203 核验仍通过。

精确来源与拒绝检查见[verification.json](./2026-10-09-p3-remaining-annotation-evidence/verification.json)，质量门见[quality.json](./2026-10-09-p3-remaining-annotation-evidence/quality/quality.json)。复跑使用新输出路径：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-remaining-annotation-evidence/prepare.py backend/var/remaining-annotation-rebuild-new
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-remaining-annotation-evidence/verify.py backend/var/remaining-annotation-verify-new.json
```

下一步是公开负例的语义/完整 corpus 前提确认，以及负责人在私有环境中的独立 40 题和 21 负例标注。完整数据、来源摘要、协议与隔离齐全后，再完成 binding、guard、密封和 ceiling；当前 root SSH 按用户要求保持，正式隔离仍开放。
