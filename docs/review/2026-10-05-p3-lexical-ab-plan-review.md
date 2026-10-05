# P3 词法 A/B 计划审查与优化（2026-10-05）

确认原计划存在 **12 项执行或方法问题**，已直接优化
[目标计划](../implementation/2026-10-05-p3-lexical-ab-plan.md)。修订稿可作为 Phase A 的
工作依据；原 Protocol v1.1 来源尚未归档，新协议、预算与新增门槛仍待正式冻结。
本轮没有实施 BM25、迁移共享库、访问业务 Gold/Holdout、调用模型或提交代码。

审查基于 HEAD `651b7ce93ce29bca1fd6505da476052fa5f992fe` 及现有工作树。
[原稿快照](2026-10-05-p3-lexical-ab-plan-review-evidence/original-plan.md)
SHA256 为 `392f1b6b69353ee7b8b3a5b03f2661057faafe71ae0a7e9492d7e7640eaba88b`；
下表行号均指该快照，原记录未覆写。

| 编号 | 原稿位置 | 核验证据、影响 | 本次优化 |
|---|---|---|---|
| F-01 | 第 5、12、154 行 | Protocol v1.1 和整个 P3 evaluation 目录均不存在；“已冻结、无 blocker”在仓库无可核验依据，§51/§77 无对应正文 | 改为审查修订稿；Task 0 归档原版本/来源，另升协议版本并记录差异，不伪造批准状态 |
| F-02 | 第 38、65、242～249 行 | 只按 query family 切分，先标注再 seal；与上游第 527/531 行“先分文档、题目/gold/反馈隔离”冲突，跨格式同报告会泄漏 | 文档家族先分，query family 二次审计；100/60/40 为盘点后确认的目标配额；声明工程暴露历史，隔离 Holdout 正文与题目 |
| F-03 | 第 29、75、93、121、269～273 行 | 原稿统一 Top40；实际 fanout 是 N Lex40/T Lex30/N Vec40/T Vec30。固定“候选池”还可能被误读为先取 ts_rank Top40 再重排 | 按实际预算冻结；固定 LIMIT 前匹配关系，两 arm 各自评分后限额；Table@40 仅可作额外离线诊断，其他通道先冻结 |
| F-04 | 第 55、177～181 行 | Task 3 加 NFC，与 hydration 的 quote-norm-v1 不同；真实运行 `Cafe + combining acute` 得到不同规范化字符串 | 复用 normalize_quote 与版本/golden；如加 NFC，必须另升版本、迁移两边和 Gold，不能只改评测器 |
| F-05 | 第 44～55、170～172 行 | 要求显式同时登记 cell/row 才等价，未区分“引用覆盖”与“出处等价”；仅 Fact→source cell，未完整定义金融身份/Calc 输入。上游第 565～568 行要求源覆盖和消歧 | 统一 covers 函数；Narrative 子引文覆盖、Table 目标 cell+上下文、Fact 完整 identity、Calc 具名全输入；不放宽 row_idx |
| F-06 | 第 105～113 行 | 将 16383 clamp 称为通常无害，256 上限只告警却又要求全部通过。PG16 实测 4 个位置存为 2 个，260 个存为 256 个；数字辅助流还有 DISTINCT | 明确是已存表示上的 BM25；记录 capped TF/dl、导入异常和未知损失范围，先采纳表示政策；strip/损坏阻断，禁止重分词或删异常题掩盖 |
| F-07 | 第 84～102、265～270 行 | 只有 N/avgdl/df 表，没有局部 dl/TF SQL 来源；统计是否读取 Holdout 不明确；C4 实现后 C5 才冻结公式 | 补局部 chunk stats/TF 路径，SQL 评分后 LIMIT；参考 N/df/avgdl 默认仅 Train/Dev，隔离读取 Holdout 局部表示；完整公式先冻结，缺统计不静默删候选 |
| F-08 | 第 190～207 行 | 仅源 hash+chunk counts 不能发现同数量 chunk 文本/tsvector 改变；时间戳可能让 fingerprint 不稳定；单一 getter 不能证明实际 DB 快照一致 | canonical 逐条内容/FTS/来源 hash，生成时间不进 hash；数据与 arm 配置分开，强制 validated context，增加同数量内容漂移反向探针 |
| F-09 | 第 128～139、288～290 行 | Lexical “净胜 3 题”未指定二元覆盖指标；组 Recall 不是 hit/miss；Primary 不下降即使收益未传导也可晋升，切片审计与 latency 无可执行门 | 以实际 R_dev 的 Complete 配对；分数型另做配对统计/家族采样；提议 Primary 净胜≥1、切片硬界和 p95 比值≤1.20；绝对预算缺失阻断，新增条件待协议冻结 |
| F-10 | 第 66～70、140～141、286～290 行 | Dev FAIL 禁止开封与“ts_rank 胜出同样成功”矛盾；只跑 winner 无法做相对 baseline 的 Holdout 无回归验证；缺不可逆消费时点 | BM25 拒绝仍可冻结合格 baseline；一次预登记 batch 运行 baseline+Dev winner，首次读取前记消费，统一揭榜；不能看 Holdout 后重选 winner |
| F-11 | 第 143～145、160～164、242～245 行 | schema 全字段必填与先行部分标注冲突；充分性校准缺独立负例/目标；仅 scoring path 不能保证不会复用 ts_rank 的旧 calibration | 分 retrieval_ready/acceptance_ready；补控制流负例，Train 拟合/Dev 验证；校准绑定实际 arm/ranker/stats/config，质量指标与充分性验收分开 |
| F-12 | 第 286～290、309～313 行 | 相对无回归直接进入 P3 Accepted，遗漏上游绝对阈值、P2 关闭与实际评测库能力；不能用 unit tests 或词法 A/B 代替业务验收 | 恢复 Structured/Single-hop/Table/切片/来源/故障/性能全门；保留 MRR@10≥0.70；M5 词法实验完成与 M6 P3 Acceptance 分开；缺环境或 P2 gate 则保持未完成 |

上述问题来自文档、当前代码和只读边界核验，不是对正式 Gold 的性能结论。
修订保留 rank-only、SQL 算分、同一词项入口、Train 调参和一次隔离揭榜的原目标。

## 真实核验结果

[只读探针结果](2026-10-05-p3-lexical-ab-plan-review-evidence/probe-result.json)
确认：协议/目录缺失；实际四路预算为 40/30/40/30；quote 规范化版本是 quote-norm-v1，
NFC 对照不相等。两项 PG 位置限制探针均完成，分别保存 **2/4** 和 **256/260** 个
位置。后两项是明确构造的 PostgreSQL 类型边界演示，不是对真实 corpus 丢失率的测量。

数据库事务为 `READ ONLY`，PG `16.15`；共享库 revision 为
`20260930_1600_p1_ingest_events`，没有 `chunks.content_tsv` 或 `blocks.source_anchor`。
因此尚未在该库测量 ceiling、TF 异常率或 BM25 收益，后续须准备具备迁移的冻结评测库。

P2 审计输入绑定再次按实际文件核验：历史 audit 中 consumption 预期 hash 为
`687481ae3ee6397998e7fee7a027cf7778fd6b8de1367f6834272f792a90d21e`，当前为
`7dbb8123702adf29a7c01574ce091e549412de09609d58d16227f51d94cbdad8`，仍不一致。
本轮未重跑 P2 测试或修复其审计链；计划将此项列为独立依赖，不覆写旧 hash 或消费历史。

最终文档核验通过：4 份 Markdown 的 51 个本地链接有效，原稿 hash 保留；初始快照的
920 个文件仅目标计划和两个索引改变，其余 917 个未变。另有 18 个被 Git 路径转义遗漏
的中文文件按 HEAD 原始字节补查，全部一致，未将事后读取冒充初始快照。
[verification.json](2026-10-05-p3-lexical-ab-plan-review-evidence/verification.json)
保存精确范围。两个证据脚本的 Ruff check / format check 均通过，见
[质量检查输出](2026-10-05-p3-lexical-ab-plan-review-evidence/quality-checks.json)。
本轮为计划文档修改，未重跑全量业务单测或正式 A/B；没有将前轮测试数当作本轮结果。

复跑入口（项目根，PowerShell）：

```powershell
& 'backend/.venv/Scripts/python.exe' 'docs/review/2026-10-05-p3-lexical-ab-plan-review-evidence/probe.py'
& 'backend/.venv/Scripts/python.exe' 'docs/review/2026-10-05-p3-lexical-ab-plan-review-evidence/verify.py'
```

## 依据与剩余工作

关键依据：上游方案的 [固定分母与来源覆盖](../implementation/2026-10-04-p3-retrieval-plan.md)、
[真实 fanout 预算](../../backend/app/rag/fanout.py)、
[quote 实现](../../backend/app/rag/hydration.py)、
[FTS 数字 DISTINCT](../../backend/migrations/versions/20261004_1500_p3_chunk_fts.py)、
[calibration config 匹配](../../backend/app/rag/evaluation.py)。
PG 行为还对照了官方 [tsvector 类型说明](https://www.postgresql.org/docs/16/datatype-textsearch.html#DATATYPE-TSVECTOR)
和 [FTS 容量限制](https://www.postgresql.org/docs/16/textsearch-limitations.html)。

后续执行先完成 Task 0：原协议归档、新协议采纳、机器可读门与预算、Gold/split/隔离和
实际评测环境。统计参考范围、capped 表示、Primary 正收益等本稿提议应在 Dev 前冻结。
这属于计划的后续执行，不属于本次优化已完成的工作。

## 提交前状态澄清（2026-10-05）

用户明确 P2 已正式退出。进一步核验显示，`66537ed` 完成 v5 正式验收并合法将消费
记录从 4 条追加为 5 条；不是冻结快照被篡改。既有 `consumption-at-freeze.json` 与
audit 的预期 hash 完全一致，正式验收 summary/integrity 均为 passed。
计划已纠正 P2 状态；原审查与验证结果保留为当时快照。提交前将错误比较活跃日志的
回归改为验证冻结快照和当前日志的不可变历史前缀，未修改原审计或消费记录。
