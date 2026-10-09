# P3 Task 4：六份私有报告实测与资格元数据补齐

负责人已在 VM 准备六份报告，未见声明及许可确认此前已登记。
本阶段核对实际私有文件，并依据负责人新回复“无其他关联，家族复核通过”，补齐六份资格收据。
**当前资格声明为 6/6；正式隔离与密封尚未完成。** 旧版 0/6 是收据未齐的历史状态，原记录不改写。

| 最终有效检查 | 结果 |
|---|---|
| 实际私有源文件 | 6/6 存在，共 25,266,679 字节 |
| 文件/来源登记/原 document plan 的 SHA-256 | 6/6 一致 |
| 既有负责人未见声明/许可确认 | 各 6/6 保留 |
| 普通角色读取 | engineer、runner、scorer 共 18/18 拒绝 |
| 30 份登记中的主体/报告/家族/字节/显式关联冲突 | 0 |
| 负责人家族复核 | 同一包摘要，实际回复“无其他关联，家族复核通过” |
| 完整资格声明 | 6；30 份去重报告的最低数量为 6，比例 6/30 = 20% |
| 三类声明收据引用 | 18/18 摘要核验通过 |
| 资格及边界验证 | 16 通过、0 失败，含三条错误资格拒绝检查 |
| 资格包重建 | 25/25 文件逐字一致 |
| 定向回归 | 49 通过，0 失败、0 错误、0 跳过；1 条既有 Starlette/httpx 弃用告警 |
| 正式 CLI 防线 | exit 2，继续拒绝；资格不足两项原因已移除，其余真实缺口保留 |

六份为 Salesforce 2024、IBM 2024、Visa 2024、兴业银行 2023、海康威视 2023、万华化学 2023。
原文件在 CentOS `192.168.100.128` 的 `/root/fintrace-p3-holdout/incoming`，目录 700；
未更改账号、密码、密钥、原文件权限及字节。本次远程程序只计算摘要/大小和检查可读权限，
没有输出正文、解析报告、读取 Gold/凭证、执行候选或新增消费。

## 当前采用的新元数据版本

[资格包](../evaluation/p3/holdout-qualification-v1/qualification-index.json)包含
各报告的来源/许可/暴露/家族收据引用以及已批准声明、实测元数据的完整快照。
声明来自负责人，元数据工具负责归档；不把工程脚本执行 UID 当成独立负责人声明。
[家族确认记录](../evaluation/p3/holdout-qualification-v1/owner-family-review.json)绑定
复核包摘要 `6237696b262115161efe5bf88af4348d08bdac711afea415f1bc0b21fbbbddd4`。

后续明确传入 [split-roster-v2](../evaluation/p3/holdout-qualification-v1/split-roster-v2.json)与
[document-split-v2](../evaluation/p3/holdout-qualification-v1/document-split-v2.json)，
新计划摘要为 `a01e59575122eb2b5ef0cfbaa73ef1aac82b7afdba51a9394e0d14cf97221f4a`。
仅补资格元数据：原来 14 Train / 10 Dev / 6 Holdout 的家族分组逐项相同，未在出题后换 split。
[split-v2 审计](../evaluation/p3/holdout-qualification-v1/split-v2.json)重新登记原有 50 条公开 Train 题，
没有读取或伪造私有题。原 `source-roster-draft-v1.json` 及用户其余工作区改动不原地改写、不纳入提交。

## 证据与复跑

[VM 元数据](./2026-10-09-p3-six-holdout-inventory-evidence/verified/live.json)、
[盘点计数](./2026-10-09-p3-six-holdout-inventory-evidence/verified/summary.json)、
[最终资格验证](./2026-10-09-p3-six-holdout-inventory-evidence/verification/verification.json)、
[正式入口拒绝](./2026-10-09-p3-six-holdout-inventory-evidence/verification/formal-refusal.json)、
[定向测试](./2026-10-09-p3-six-holdout-inventory-evidence/targeted.xml)、
[逐字重建](./2026-10-09-p3-six-holdout-inventory-evidence/replay.json)分别归档。
本阶段仅新增元数据及证据，没有改变工程代码，不重复全量业务测试；提交运行适用钩子。
1415 项既有文件基线及原工程源码摘要由
[audit.py](./2026-10-09-p3-six-holdout-inventory-evidence/audit.py)检查。

在项目根目录执行，使用不存在的新输出目录：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-six-holdout-inventory-evidence/capture.py --output-dir backend/var/six-new-metadata
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-six-holdout-inventory-evidence/verify.py --output-dir backend/var/six-new-qualification-verification
```

`capture.py` 只读实际 VM；`verify.py` 使用公开元数据快照，并测试来源错绑、工程冒充及缺失家族字段拒绝。
[materialize.py](./2026-10-09-p3-six-holdout-inventory-evidence/materialize.py)复建此已批准版本，不接受空白批准或覆盖既有输出。

下一步按冻结指南扩充正式 200 题与负例，补齐其余四个候选的 source hash、协议采纳和实际语料绑定。
Holdout 的独立真值与标注仍需在负责人环境完成；本次家族声明不代替正文近重复分析或独立 Gold。
root SSH 按用户要求保留，工程管理员与宿主机隔离仍未成立；
`qualified_holdout_documents_declared=6` 是来源资格声明计数，
`vm_engineering_isolation_verified=false`、`host_isolation_verified=false`、
`formal_acceptance=false`、`task4_formal_ready=false`。
