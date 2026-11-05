# ADR-0071：发布事务内登记报告身份并授予创建者 read

- 日期：2026-11-04（Asia/Shanghai）
- 状态：已采纳；P7 F2 创建者阅读闭环，F3 审批/回放复用该读取状态
- 关联：[ADR-0061](0061-p6-published-report-local-export.md)、[P7 前端实施方案](../plans/2026-11-02-p7-frontend-implementation-plan.md) §6.2、[F3 实施记录](../implementation/2026-11-04-p7-frontend-f3.md)

## 背景

ADR-0061 D2 规定报告首次登记与授权变更只由受信任运维 CLI 完成，避免浏览器或模型自报所有者。该约束在“报告内容签核/导出”路径上是正确的，但给 P7 的使用流程留下一个缺口：

- 当前主体通过服务端已登记输入创建尽调 run；
- 发布事务写入 `diligence_publications`；
- 但 `report_authorities` / `report_grants` 仍要人工脚本登记，创建者打开列表时只看到“已发布，尚未登记读取授权”，无法进入自己刚生成的报告。

这不是权限模型想要的“最小权限”，而是把“登记发布身份”和“授予其他人权限”混成了同一个人工步骤。需要区分：

1. 发布事实：报告已由真实发布流程生成并通过确定性核验；
2. 创建者身份：服务端在创建事务中已冻结 `runs.principal_id` 或 `execution_config.run_creator_id`；
3. 读取授权：创建者是否可读该报告；
4. 签核/导出/审批：其他能力，不能由读取授权推导。

## 决策

### 1. 发布事务内登记身份并授予创建者 read

`publish_locked` 在同一写事务内、写入 `diligence_publications` 之后：

- 按 `(run_id, artifact_id)` 登记 `report_authorities`（`report_key = run_id/artifact_id`）；
- 从**服务端记录**读取创建者（`runs.principal_id`，否则 `execution_config.run_creator_id`），不接受请求体自报；
- 若该创建者尚无 `report_grants` 行，则插入 `rights=["read"]`、`version=1`；
- 任一步失败随发布事务回滚，不留下“已发布但永久无授权”的窗口。

### 2. 幂等且不恢复显式撤权

`report_grants` 行存在时**绝不改写**。显式撤权保留同一行并把 `rights` 置空，因此：

- 重试发布处理、重复读取、刷新页面都不会把 `read` 写回；
- 授权版本只在显式授权变更时推进；
- 自动授权只发生在“没有授权行”的首次发布路径，不覆盖任何既有决定。

### 3. 自动授权只给 read

不自动增加 `signoff` / `export`，不改变主体全局权限，不推导审批、工具执行或 `read_source`。报告内容签核仍要求显式 `signoff` 授权；来源原件仍遵循独立 `read_source` 与报告引用成员校验。

### 4. 历史回填只处理可证明创建者的记录

新增受信任脚本 `scripts/p7_creator_report_grant_backfill.py`：

- 默认只输出计划，`--apply` 才写入；
- 无 `runs.principal_id` 且无 `execution_config.run_creator_id` 的记录标记 `creator_unknown`，不猜测；
- 已有授权行（含 `rights=[]`）标记 `already_granted` / `revoked`，不恢复；
- 只对 `never_granted` 复用 `set_report_grant` 写 `read`，保留版本与审计链。

### 5. 读取状态对前端可见

`RunSummary` / `ReportRef` 增加 `report_readable`、`report_read_access`（`not_published` / `unregistered` / `never_granted` / `revoked` / `granted`）和授权版本。前端据此：

- 只有 `granted` 显示“阅读报告”；
- 未发布、未登记、从未授权、已撤权分别显示不同说明；
- 报告端点仍对无权/不存在统一返回 404，不泄露存在性。

## 备选方案

| 方案 | 为什么不选 |
| --- | --- |
| 保持只由运维 CLI 授权 | 创建者无法完成“创建→执行→阅读”的基本闭环；每次演示/验收都要人工脚本，容易把授权缺口当正常状态 |
| 打开报告时自动补授权 | 把读取副作用写进 GET，刷新/重试会恢复已撤权权限，且无法与发布原子提交 |
| 创建时立即授权 | 此时报告还不存在，无法绑定 artifact/发布哈希；发布失败会留下无对象授权 |
| 扩大创建者全局权限 | 把“读这一份报告”扩大为跨报告、来源、审批或导出能力，违反最小权限 |
| 批量回填所有历史报告 | 无法证明创建者的记录会被误授权；ADR 要求不猜测、不批量扩大 |

## 代价与边界

- `report_authorities` 现在可能由发布流程自动创建，不再只由 CLI 创建；运维 CLI 仍可登记其他主体、签核与导出，语义不变。无数据库结构变更，无需迁移。
- 创建者若缺少全局 `view_report_content`，授权行存在但仍不能读正文；这是主体政策，不由自动授权绕过。
- 历史 `creator_unknown` 记录保持未授权，需人工核对后显式登记。
- 本轮真实验收使用隔离 schema 与零模型尽调；不构成生产授权、正式引用矩阵或 holdout 验收。
