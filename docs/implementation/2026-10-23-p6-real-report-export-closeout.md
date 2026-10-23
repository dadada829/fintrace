# P6 真实报告本地导出阶段收口（2026-10-23）

本人已对同一 Amazon FY2025 冻结报告分别完成内容签核与 L2 动作批准；实际工程账户下完成一次本机受管导出，**104,835 字节下载与已签核字节一致，独立审计 26 事件 complete，零在途/unknown/未结预算**。这满足 P2～P5 新方案的 T0 阶段记录条件；P6/WP06、其他真实资源和生产生命周期仍开放，生产 false。

## 绑定及最终结果

| 项目 | 实际结论 |
| --- | --- |
| 来源 run / artifact | `57f24b79-4160-47db-9f3c-61352ef7b436` / `5fd7524d-7857-5e88-b5be-3a9b6894b094` |
| 内容签核 | 本人 approve，版本 1；`316e3da7-436d-4be1-a7ab-e8dea762a122` |
| 本次有效动作审批 | `10d0e6c6-0683-42f0-a5f6-f4a0183cedeb`；本人批准，决定/理由摘要已保存 |
| 成功动作 run / call | `58167d8f-9a1b-4de4-b2b4-6575e9f5427e` / `24725235-7a5b-4efd-aaa8-c49a88c864ff` |
| 本机受管逻辑目标 | `exports/amzn-fy2025-internal-review-v1.json`；JSON；无收件人 |
| 规范字节 SHA-256 | `02d881dec6a84a4ee06feaa674f7a3bad0064709a233d7ea972413436b56fc64` |
| 实际副作用 / 回执 | 业务发送 1；created 104,835 字节；SQLite 一份产物、一份不可变逐调用终态 |
| 受保护 HTTP 下载 | 200，同字节/摘要；未认证 401、其他主体 404；no-store/nosniff/attachment |
| 预算 | tool_calls settle=1；tokens settle=0；所有维度 outstanding=0；模型调用 0 |
| 审计 | 独立签名 complete；26 事件、无错误、可信外部锚点；head `da76070e04910b751902485c7e7bc1b73d3712b7dfffcc47885e8bb1a015fd6b` |

报告仍为 degraded，4 clear/1 triggered/27 unassessed；本次导出不取消缺口，不视为全面财务质量或在线尽调验收。内容记录见[上一阶段](2026-10-23-p6-human-report-review.md)，其当时 internal_only 证据不改写。

## 首次失败及最小修正

首次本人动作批准 `ccbabf53-98f6-43bc-9b62-9baa22e916f2` 的调用在预算 INSERT 预留时被 PG 拒绝：本轮部署遗漏 budget_ledger_entry_id_seq 的 USAGE。实际 dispatched_at=NULL、预算流水 0、SQLite 产物/回执均 0，旧 call 保持 failed，未人工改终态或重发。

只对本轮执行角色补该序列 USAGE，以真实角色完成 INSERT RETURNING 后回滚；账本仍 0，序列 ID 的正常非事务消耗单列。另撤销所有表 DELETE 和三类追加记录的 UPDATE。随后新建独立请求，由本人再次批准；不移植旧决定。最终 PG 共两份调用、一份实际 dispatch，pending/unknown 0。该故障是本轮部署权限遗漏，不更改已冻结产品源码或把首轮失败并入成功成绩。

## 实际身份、部署及停止状态

新目录 `D:\fintrace-p6-isolation-8919c5f578594676aaad4159e727e9f0`；实际工程账户为 fintrace-engineering，API/worker 与 MCP 子进程均查询实际 SID/创建时间，不从父进程推定。7 项私钥/锚定凭据、公开锚点及源码/客户端配置写入限制实际拒绝（Windows 5）；SQLite 所有者是工程 SID，继承受保护父目录 ACL。原有 216 源码与候选摘要一致，加操作服务脚本共 217 项。当前候选工程资格按原记录复用，不重跑 755 用例。

内容主体权限未变；另设动作主体（read/export 与 submit/decide/view/verify，无内容签核权限）。数据库执行角色只在本轮原有报告 schema 操作，未获其他业务表写权限、无角色成员关系或超级权限；独立锚定角色只读审计并写签名状态。签名账户与工程账户分离，私钥不进入应用/MCP。

发送方已干净退出 0，实际 API 与 MCP 均不再存活。停止后以 SQLite 原生 backup API 保存一致性私有备份，integrity_check=ok，一份产物/一份回执，字节摘要一致；保留完整 PG 当前 schema 与四个角色、原签核、两份动作决定及失败记录。本轮不删除历史，不声称做了完整 PG 备份或生产恢复演练。独立签名进程在最后完整校验后停止，后续恢复须读取实际状态与冻结清单。

## 交接与证据

T0 已具备可核对结论，可切回 P5 数据/标签与 P3 离线质量主线，不等待 P6 其他工具或生产全部关闭。接续使用新方案的 D1 台账；付费检索、未见集消费和生产仍遵守各自前提。

[结果与边界](../review/2026-10-23-p6-real-export-evidence/README.md)、[实际业务证明](../review/2026-10-23-p6-real-export-evidence/export-proof.json)、[停止/备份证明](../review/2026-10-23-p6-real-export-evidence/closeout-proof.json)、[序列权限回归](../review/2026-10-23-p6-real-export-evidence/sequence-privilege-proof.json)、[逐文件摘要](../review/2026-10-23-p6-real-export-evidence/SHA256SUMS.json)。公开 42 文件；凭据、正文、数据库和 Chrome profile 不归档。原有 P3 工作区仍保持原 12 行文档增量及未跟踪内容。
