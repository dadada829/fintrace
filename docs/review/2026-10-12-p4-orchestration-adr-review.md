# ADR-0034 审查与修订记录

2026-10-12 审查 [ADR-0034](../adr/0034-p4-orchestration-kernel.md)，确认并修订下列文档问题。
基线 HEAD 为 `4d9b1ec771edd93dda1cc4c0068e2d5fac4a9cca`；
[原稿](2026-10-12-p4-orchestration-adr-review-evidence/original-0034.md) 和
[工作树/保护文件基线](2026-10-12-p4-orchestration-adr-review-evidence/baseline.json)已保存。
位置均指原稿行号。优先级 P1/P2 表示问题严重度，不是项目 Phase 1/2。

## 发现与修订

所有发现可通过下方同一静态探针复核；精确原句、真实源代码核对及修订检查结果在
[verification.json](2026-10-12-p4-orchestration-adr-review-evidence/verification.json)。
表中「实现回归」是补进 ADR 的未来验收用例，本轮没有 P4 实现可运行，不将文档检查当成运行测试通过。

| 编号 / 优先级 / 原位置 | 证据与影响 | 关键修订 | 实现回归要求 |
|---|---|---|---|
| F-01 / P1 / :118–127、:226 | 只有参数 hash，恢复不能还原调用；唯一键含 attempt，却又要求 step_seq 唯一；脚注仍称重试改序号 | 保存 canonical_args/规范化版本/回执；一逻辑动作一行，稳定唯一键不含 attempt；历史尝试写事件 | 重启后参数/hash 一致；重试不新增同动作行、不改 seq/幂等键，历史仍在 |
| F-02 / P1 / :161–167 | unknown 被写成「不阻断」，可能执行后续依赖步骤；failed 可重试却直接使 run 终态，取消无在途/预留规则 | unknown 阻断；有限重试在终态前调度；持久取消意图，对账与预留闭合后终结 | unknown 后续零调用；终态不复活；取消不释放未确认预留 |
| F-03 / P1 / :230–240 | 接管 SQL 无 NULL 初领/非终态限制；只比较 token 未定义子表写入与接管串行；无 heartbeat 续租条件 | 首领/接管统一 CAS；数据库实时钟；锁父行后校验 owner/token/有效期；独立续租及冻结配置 | NULL 初领、终态拒绝、过期续租拒绝、旧 owner 对步骤/账本/事件写入全拒及锁等待竞争 |
| F-04 / P1 / :102、:193–219 | 没有预算上限字段、预留对应身份、重复结算约束或余额公式；回执只能调用后获得 | 固定 limits；预生成 ref；每 ref/维度/op 唯一；明确 R/S/L、余额与多维原子协议、append-only 权限 | 并发不超支；重复 settle/release 不双扣/退；内容冲突拒绝；缺 usage/超预留不伪造结算 |
| F-05 / P1 / :198、:367 | 三类拆分适用于所有 tokens 行，reserve 前还没有实际 usage；三类恒相加会重复计算 reasoning | 按 op 分别记录上界/真实用量；保留供应商协议与缺失值；按字段包含关系去重 | reserve/release 不假造拆分；reasoning 已含在 completion 时不再次计入 |
| F-06 / P1 / :260–271 | ADR W2 为在途外调；ROADMAP 四窗口是领取后/外调前/成功后提交前/提交后；W3 无条件期待成功恢复，缺可持久未发送证据 | 对齐原四窗口；增加 dispatch_intent；在途/无协议/事务中断独立矩阵；无证据停 unknown；冻结业务 digest 字段 | 真实 PG + 独立进程 + 持久假供应商；补 intent 后发送前、无回执/usage 及事务中断变体 |
| F-07 / P1 / :183–187、:364、:392–394 | SSE 格式工具已在 observability/sse.py；原稿建议另抽 app/api/sse.py，漏总超时豁免；事件数相等不足以证明迁移同事务 | 复用真实工具；加入 timeout skip/断连清理/脱敏门；按动作迁移核对，保留事件连续性约束 | 长连接不被总超时切断；P1 SSE 回归；状态/预算/事件一起回滚；重连无漏事件 |
| F-08 / P2 / :69–79、:375–383 | resume 同时列在 P4-B 和 P4-A API 拍板项；ADR-0026 只是允许 saver 却被称为已定取舍；API 移门会改 ROADMAP | 明确最小 API 与扫描恢复，resume 留 B；saver 可选且事务关系待定；改退出门先改 ROADMAP | A/B 路径不混用；不跳过既有门；保持提议状态及 OQ2/OQ6 已登记决定 |
| F-09 / P2 / :127–145、:152–155 | 一次物化全部 pending，却声称 open 索引只有一两行且 O(1)；唯一约束已提供全序索引 | 先复用唯一索引；部分索引由真实 EXPLAIN 与实际参数 SQL 证明收益后加入 | 用真实长计划测执行计划/缓冲区，不用推算堆回表次数宣称性能 |
| F-10 / P1 / :34–36、:278–280 | EvidenceBundleModel 没有完整 usage；EmbeddingResult 聚合用量且缺字段落 0，rerank 只返回下标/分数；HTTP 请求把 parser_version 写在错误层级 | 明确计量接入前提，预算适配逐次发送/重试；保存 allowed_doc_ids 和 manifest.parser_version；新增 OQ9 | 内部 retries/fallback 每次受限记账；真实有费接入未完成不能算硬预算验收通过 |
| F-11 / P2 / :281–285、:305–307、:347、:369 | 端口代替数据库身份、固定 13 表、声称只共享数据库；校准冻结自动解除语义禁令而新 ADR 尚未采纳 | 登记 DSN/库/角色与全部表指纹；补配额/配置隔离；语义禁令持续到新 ADR 采纳 | 错目标拒绝、只读指纹核验；校准状态改变仍不自行消费 sufficiency |

F-03 的时间/锁依据为 [PostgreSQL 16 时间函数](https://www.postgresql.org/docs/16/functions-datetime.html)
及 [行锁](https://www.postgresql.org/docs/16/explicit-locking.html)：now() 固定为事务开始时间，
父行锁持有至事务结束。F-05 的包含关系依据为
[DeepSeek 官方 usage 定义](https://api-docs.deepseek.com/api/create-chat-completion/)：
total 为 prompt + completion，reasoning 位于 completion 的拆分中。
F-09 的谓词匹配条件见 [PostgreSQL 部分索引](https://www.postgresql.org/docs/16/indexes-partial.html)。
这些依据用于设计约束，不代表本轮运行了数据库并发或供应商测试。

## 验证与复跑

运行仓库根目录的静态探针：

```powershell
& backend/.venv/Scripts/python.exe docs/review/2026-10-12-p4-orchestration-adr-review-evidence/verify.py
```

最终静态核对：原稿发现 11/11 复现，修订契约 11/11 通过；本地链接 30 个、断链 0 个，围栏/空白问题 0 个；439 份保护文件哈希不变，原稿哈希保持。
证据脚本 Ruff lint 与 format 检查均退出 0。上述是文档/源代码静态检查，不是 P4 运行验收成绩。
本轮只修改 ADR 与本审查记录/索引，新增原稿快照和复核证据；不修改后端实现、旧 ADR、ROADMAP/TODO
或既有验收快照。未运行数据库迁移、P4 状态机/并发/kill/SSE 验收、P3 业务评测或真实模型调用。
ADR 仍为提议，P4-A/B 未实施；没有 commit/push。

> 2026-10-12 拍板后续：ADR-0034 状态改为「已采纳（2026-10-12 拍板）」，
> OQ3/OQ4/OQ5/OQ7/OQ8 及 OQ9 方向已登记为决定，`docs/adr/README.md` 索引同步。
> 拍板不改变上述任何结论：P4-A/B 仍未实施，验证计划所列测试依旧待执行。
>
> 拍板后复跑静态探针：原稿发现 11/11 复现，修订契约 11/11 通过（F-08 的状态断言由
> 「提议（待拍板）」同步改为「已采纳（2026-10-12 拍板）」），本地链接 30 个、断链 0 个。
> 保护文件差异仅三类，均为预期：ROADMAP.md 状态表一行（P4 已采纳）、
> docs/adr/README.md 决策索引一行；TODO.md 与 ROADMAP.md 的其余差异来自其后的
> P3 封存提交 `e94432c`，非本轮改动。探针 `passed=false` 仅因该基线早于 `e94432c`。
