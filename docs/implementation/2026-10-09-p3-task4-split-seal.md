# P3 Task 4：家族切分、私有访问与持久化账本

Task 4 的工具与公开验证已交付；**正式 split/seal 退出条件未关闭**。
真实公开输入已生成 [文档计划](../evaluation/p3/document-split-v1.json)与
[split 草案](../evaluation/p3/split-v1.json)，其状态为 `draft_inputs_pending`。
当前合格未见为 0/6，正式题集/控制集、协议采纳及私有隔离证明未齐；本记录不把
软件实现完成等同于正式密封完成。契约与负责人执行流程见
[split-v1.md](../evaluation/p3/split-v1.md)。

| 项目 | 结论 | 关键改动与验证 |
|---|---|---|
| 文档先分 | 实现与公开重放通过 | 30 份真实来源元数据，整组分配 14/10/6；同报告格式/镜像去重、关联报告并组、冲突拒绝、seed/canonical hash 固定 |
| 出题登记/交集/分母 | 工具通过，正式数据未齐 | 公开 7 题、11 必需组；近重复 query family、跨文档预关联及 scope 审计；未知边/失败不删除；31 份时比例下限重算为 7 |
| 源/家族错标与覆盖 | 拒绝路径通过 | 同字节不同主体/年份、Gold 与旧 plan 不符、篡改审计/incomplete/ready 即拒绝；空 Dev/Holdout 切片保持失败 |
| 私有入口 | 实现与工程拒绝通过；VM 未验证 | POSIX 独立 UID/mode/路径预检，工程不能用角色字符串冒充；runner 输入排除 Gold 标签，score 只读取同批封存输出；本机 Windows 在打开私有 Gold 前拒绝 |
| 消费与分账 | 持久化/并发实测通过 | SQLite FULL/IMMEDIATE、append-only trigger/hash chain、共用全局账本；先提交再读，换 batch/config/snapshot 不重用已消费报告；失败不恢复；历史链头允许合法追加但拒绝删尾 |
| 准备/协议/binding | 正式条件未齐，保持拒绝 | 完整资格/50 条指南试点/200 题与控制集/已采纳协议才封存；正式访问还须冻结矩阵/程序/Task 6 guard 收据；政策与数据 binding 分 hash，避免自引用 |

## 最终精确结果

结果来自 [质量汇总](./2026-10-09-p3-task4-split-seal-evidence/verification.json)与
[最终公开探针](./2026-10-09-p3-task4-split-seal-evidence/quality-probe/summary.json)：

| 检查 | 最终结果 |
|---|---|
| 元数据文档/家族 | 30 份去重文档、30 个家族；Train/Dev/Holdout = 14/10/6 |
| 已登记公开题 | 7 题、11 必需组；实际 Retrieval Train/Dev/Holdout = 4/0/0；正式控制集尚未登记 |
| 家族交集 | 文档家族 3/3 对 split 交集为空；已登记 query family 3/3 对交集为空，不代表未登记题已经隔离 |
| 未见比例 | 合格未见 0；下限 ceil(30/5)=6；预留六份不等于资格通过 |
| 公开 CLI | plan 返回 0；formal audit 返回 2（Input Incomplete）；Windows 私有入口返回 1（PermissionError），均符合预期 |
| 真实 SQLite pilot | 16 次并发首次访问仅 1 次消费提交；5 个 pilot 事件：准备/消费/评分各 1；正式 Holdout 消费为 0 |
| Task 4 新回归 | 60 通过、0 失败、0 跳过 |
| split/seal/quote/match/Gold/protocol 相关测试 | 345 通过、0 失败、0 跳过；1 条既有 Starlette/httpx 弃用告警 |
| 全量离线单元测试 | 2343 通过、0 失败、0 跳过；105 个 integration 用例按配置排除；1 条同类既有告警 |
| Ruff 检查/格式 | 通过；347 文件格式一致 |
| mypy | 通过；224 源文件无类型错误 |
| 依赖锁 | 通过；未更新锁或增加依赖 |
| 保护基线 | 695/695 原始字节未变：历史验收/证据、Task 2/3 固定样例与生产规范、协议及用户原有改动 |
| Task 2/3 兼容 | 同一公开来源重放保持 7/7 题、11/11 必需组命中 |

公开 roster 快照只提取当前工作树来源元数据，绑定上游 raw SHA256；没有打开新
报告正文，没有把未见声明/许可文字升格为 qualification，没有改变用户原来的
source roster/owner 包文件。规范与 schema 均固定版本，9 个 schema 逐字冻结。

SQLite 探针和 broker 顺序测试使用已见公开数据、临时账本及受控配置变体，
**不证明真实私有 Linux UID、sudo/Docker/宿主机、DB 或角色部署通过**。
Windows 上发现的 SQLite 连接只 commit/rollback 而不 close 的资源锁定，已以明确
close 修复并加入“成功/拒绝后可移动账本”的回归。最终证据只引用同一次通过的
quality-probe；早期公开探针材料单独保留，不混合为最终成绩。

## 复跑与剩余前置

项目根目录使用 `backend/.venv/Scripts/python.exe` 运行本阶段 evidence/verify.py。
探针输出使用新目录；已提交快照须在独立检出复跑，不能覆盖旧文件恢复资格。
真实命令/退出码/JUnit/日志/代码摘要保留在 evidence 目录，Markdown 不转录流水。

正式 Task 4 仍需独立负责人完成：来源与家族资格收据及实际未见比例；真实私有
权限/特权访问隔离核验；50 条指南试点、完整正式 Gold/控制与切片登记；协议采纳。
只向工程侧回传公开匿名收据与计数，不回传正文、题目、标签、逐题输出或凭证。
Task 5/6 生产 manifest/实库 guard 与冻结候选就绪后，才开放正式候选数据访问。
当前代码阶段可独立提交，`task4_formal_ready=false`、`formal_acceptance=false`。
本次没有写库、下载新报告、拟合校准、执行 BM25 或增加真实消费。
