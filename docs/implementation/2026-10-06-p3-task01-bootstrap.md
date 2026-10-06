# P3 Task 0/1 与公开准备交付（2026-10-06）

**结果：协议策略提议、Gold 契约工具、公开生产试测、来源候选和 Train/Dev 权限已落地。**
Task 0 正式采纳/候选输入预检、200 条标注、私有隔离与业务验收未闭合。
本轮执行依据为用户“按照你的顺序来实现”；负责人明确由用户本人使用自己的 VM
承担独立 Holdout。没有 commit/push，没有改写 P2 退出成绩或消费历史。

## 1. 交付范围

| 工作 | 实施结果 | 仍需满足 |
|---|---|---|
| Task 0 | v0.3 protocol/gates/schema；19 个策略空缺已有提议；真实 pilot 预算；正式入口拒绝 pending | 新政策采纳及记录 hash；实际候选/数据/权限/消费绑定，Task 0 不能提前关闭 |
| Task 1 | 严格 Gold/access schema、语义 validator、5 条真实公开 HTML 样例、真实 PDF 三输入 ROA 样例、38 项契约回归 | 正式 200 条题集/63 条最低控制题、生产 binding；离线合法不证明 live corpus 正确 |
| 来源元数据 | 20 旧 P2 源字节核验，10 新来源候选，9 个官方元数据成功、1 个待核实 | 许可/暴露/家族与 owner 私有下载 hash；6 个 proposed Holdout 不能计为已合格 |
| Train/Dev 角色 | 非超级用户 ingest/readonly 实际建立，关闭 readonly 默认后写入仍被权限拒绝 | 摄入正式 Train/Dev、生产事实与独立真值逐条对账、冻结/恢复 |
| Holdout VM | owner 私有容器/卷/loopback 端口方案、134 源文件/16 依赖迁移包、Bash 语法验证通过 | SSH 密钥登录 Permission denied，VM 未执行；OS/DB/日志边界及持久消费 runner 待实现/核验 |

新增实现为 9 个 `scripts/p3_*.py` 与 1 个测试文件；此前实例探针另修正
3 项 lint 与格式问题，查询目标/检查项不变。生产 `backend/app`、历史迁移、
P2 Gold/approval/audit、既有评测结果均按原字节保留。
ROADMAP/TODO/ADR/实现索引与当前启动检查单已同步；原稿及历史报告不改写。

## 2. 协议与真实性能试测

[Task 0 v0.3](./2026-10-06-p3-task0-protocol-gates-draft.md)、
[protocol v2](../evaluation/p3/lexical-ab-protocol-v2.md)、
[gates](../evaluation/p3/lexical-ab-gates-v1.json)、
[ADR-0032 提议](../adr/0032-p3-eval-policy-proposal.md)。

提议补齐家族组 bootstrap、四实际路径校准、正负样本门、关键切片/控制题、
nDCG 理想分母/去重、P2 810 全分母 producer 兼容政策以及性能规则。
`draft-pending-adoption` 保留；协议 CLI 的四项阻断均为策略采纳/采纳记录 hash，
无剩余空白策略值。进一步 `--require-bindings` 仍拒绝空白实际数据绑定。

生产试测复用已见 Apple 原始 HTML，不从 Gold 注入事实。
单独数据库 `fintrace_p3_public_pilot` 与正式 `fintrace_eval` 分开；真实解析/事实流水线
生成 88 Facts、664 chunks，首次 BGE-M3 embedding 为 72196 tokens。
最终延迟轮复用相同模型的 664 条实际向量，query embedding/rerank 仍真实调用。
Facts 本次没有官方独立二次校验数据；88 条不等于已通过 P2 全集兼容或 P3 准确性验收。

| 轮次 | 请求数 | lexical p95（ms） | 整链 p95（ms） | failed | degraded |
|---|---:|---:|---:|---:|---:|
| 1 | 10 | 21.3744 | 8020.4409 | 0 | 0 |
| 2 | 10 | 32.5702 | 8615.8738 | 0 | 0 |
| 3 | 10 | 15.8830 | 1783.6492 | 0 | 0 |

并发 1、预热 10 次、nearest-rank ceil(0.95n)、包含模型等待、无响应缓存。
按预登记三轮最大 p95×1.5 向上取整得 **50 ms / 13000 ms** 预算建议，
正式 Dev 前采纳冻结；正式性能每轮至少 100 次与全库验收尚未运行。
每轮 query/rerank tokens 和费用未聚合，标 unknown，不能写 0。
初版仅预热整链导致 lexical 首调用冷启动的结果单独保留，不作最终测量。

## 3. Gold 与来源纪律

[Gold CLI](../../scripts/p3_validate_gold.py)、
[Gold 契约](../../scripts/p3_gold_contract.py)、
[真实公开样例](../../backend/tests/fixtures/p3/public-gold-v1.json)。

5 条题覆盖 Fact、两期间独立输入 Calc、Table、Narrative、Diagnostic，
都为 seen/train/pilot。原始 Apple 营业利润源格 133050 与 123216 的差为 9834，
Quote、表头、行标签及原始 source hash 固定；HTML 不编造 PDF 坐标。
另外 [PDF ROA](../../backend/tests/fixtures/p3/real-roa-v1.json)来自已批准旧 P2
平安银行源格：2024 净利润、2023 期末资产、2024 期末资产，完整具名三输入，
平均余额不能偷换成两个输入或遗漏期初。

契约拒绝浮点金额、bool scale、未知字段、空单位、重复/跨 split 家族、seen Holdout、
source/hash/几何漂移、载体与 payload 错配、Calc 角色/币种/期间/公式/结果不一致、
漏掉必需输入，以及把多个输入并成 OR 替代项。
`retrieval_ready/acceptance_ready` 分开，Source 真值与当前数据库 UUID binding 分开；
正式检查要求题型/切片/负例与 ≥20% 未见文档，但当前 pilot 明确不能通过。
访问 sidecar 在读取 Gold 前拒绝工程角色读取 sealed 文件，并绑定文件字节 hash；
操作系统私有权限仍需负责人建立，CLI 角色参数本身不是身份认证。

[候选来源清单](../evaluation/p3/source-roster-draft-v1.json)当前为 owner-review-pending。
20 旧报告仅作 seen Train/Dev；新 NVIDIA/Oracle 已因先前工程阅读/搜索摘要登记 seen。
6 个 proposed Holdout 均待 owner 历史审计/许可/私有 source hash/标注，
**当前合格未见为 0**；隆基 2023 来源接口元数据未找到，仍 pending，未造 URL。
本轮没有下载任何新候选报告正文，没有消费或开启 Holdout。

## 4. 实库与私有包

| 数据库 | documents | Facts | chunks | embeddings | 状态 |
|---|---:|---:|---:|---:|---|
| fintrace_eval | 0 | 0 | 0 | 0 | 正式准备主库，revision `20261005_1200_p3_blocks_anchor` |
| fintrace_p3_public_pilot | 1 | 88 | 664 | 664 | 公开 seen 试测库，相同 revision |
| fintrace_p3_holdout | — | — | — | — | VM 私有启动包尚未执行 |

主库 readonly G1 10/10；运行角色无 super/createDB/createRole、无 schema CREATE、
无 migration UPDATE；reader 无 source INSERT，禁用只读事务默认后 INSERT 仍被拒绝。
凭证在被 Git 忽略的 `backend/var/p3-eval/runtime.env`，未写入文档、日志或仓库。

私有包使用项目锁定 PG registry digest、在线明确 revision 迁移；
owner/runner 凭证只生成并留 VM。离线 `alembic --sql` 原试验因 FTS 环境探针需要连接
失败，原输出保留，改用在线迁移包，历史 migration 不变。
当前只证明源码包完整与 Bash 语法合法，不能声称已经完成私有部署/隔离。
负责人操作步骤见 [P3 评测准备 README](../evaluation/p3/README.md#你的-vm私有空库启动)。

## 5. 验证结果与证据

| 检查 | 结果 |
|---|---|
| Gold 契约定向回归 | **38 passed** |
| 后端默认完整单元测试 | **2036 passed / 105 deselected**（integration 默认未执行） |
| Ruff check / format | 通过；范围 app/tests/scripts/手写 migrations |
| mypy | 通过，219 个文件；遵循现有测试注解规则 |
| 公开 Gold CLI | exit 0，annotation_valid；formal_acceptance=false/corpus_verified=false |
| pilot 正式入口 / 草案协议入口 | 均按预期 exit 2，拒绝正式运行 |
| readonly 主库 G1 | 10/10，exit 0 |
| 私有启动包 | SHA 文件完整性、Bash 语法检查；未执行 VM 部署 |

测试有 1 条既有 Starlette/httpx 弃用告警；不属于失败。
首次全量回归在运行中刷新了 schema，出现 1 个 schema 字节不一致；
固定 schema 后完整重跑上述 2036 项通过，失败输出保留。
首次 lint/type 失败与最终成功输出分别保存，没有用后一次结果覆盖旧失败记录。

原始输出均在
[本轮 evidence](./2026-10-06-p3-task01-bootstrap-evidence/README.md)：
生产测量/角色/DB 状态、工具拒绝记录、质量检查、原稿 SHA 快照及保护核验。
报告不粘贴完整日志；历史 P2/P3 review 和首次验收文件保持原字节。
最终交付核验通过：1074 个受保护既有文件及 10 份原稿快照均无字节漂移，
3 份生成 schema 精确一致、134 个私有包源文件与原稿一致、12 个相关 Markdown
无失效本地链接，HEAD 不变，Git 忽略凭证检查通过。

## 6. 下一项

继续 Task 2 evidence-match 与真实 source golden，再做 Task 3 quote 契约；
与负责人 VM 私有部署/来源审计并行准备。
其后依次为 split/seal、corpus manifest、live fingerprint guard、candidate ceiling、
正式题集与数据冻结、Train/Dev A/B 和校准；全部满足后才进入一次 sealed 验收。
