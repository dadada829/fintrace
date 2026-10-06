# P3 Task 0：评测 Protocol 与 Gates 冻结草案（2026-10-06，v0.3-draft）

- **状态**：**v0.3 草案（策略提议已补齐，待采纳）**。本轮已材料化
  [protocol v2](../evaluation/p3/lexical-ab-protocol-v2.md)、
  [gates v1](../evaluation/p3/lexical-ab-gates-v1.json) 和 schema，补齐原 19 个关键策略缺项，
  含真实公开 Train 试测产生的预算建议。新增实验门仍为 pending，正式入口拒绝草案。
  实例角色/工具准备已推进，但正式题集、roster、live binding、候选输入与私有隔离未齐，
  **Task 0 未闭合，P3 未验收**。
- **已采纳上游**：[P3 baseline v1.3](./2026-10-04-p3-retrieval-plan.md)、
  [ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)、[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)、
  [ADR-0031 D2/D3](../adr/0031-p3-eval-corpus-and-freeze-strategy.md)（2026-10-06 拍板）。
- **提议来源**：[词法 A/B 计划](./2026-10-05-p3-lexical-ab-plan.md)仍为待契约冻结的
  修订稿；D2/D3 的八项采纳不包含其 Ceiling、Dev 晋升门、BM25 公式/统计检验等。
- **本文职责**：把上游散落、标注"Task 0 冻结"的全部规则与数值收拢为单一版本化协议；
  区分**继承项**（上游已采纳）、**沿用提议**（来自待冻结计划）与**新增提议**。
  后两类均待拍板；实现已有默认值不等于正式协议已冻结。任何必填门缺字段 =
  `Protocol Incomplete`，不得以"人工认为可接受"补门。
- **v0.3 实施**：[Task 0/1 交付](./2026-10-06-p3-task01-bootstrap.md)、[ADR-0032 提议](../adr/0032-p3-eval-policy-proposal.md)；原稿逐字封存于本轮证据目录。
- **v0.2 审查**：[新文档审查记录](../review/2026-10-06-p3-new-docs-review.md)。

## 0. 工作依据与协议版本

| 编号 | 事项 | 决定 | 性质 |
|---|---|---|---|
| T0-00a | 旧 v1.1 协议正文 | 免补归档，按 ADR-0031 D5 原稿记载沿用；本协议的变更表即差异记录 | 继承（已采纳） |
| T0-00b | 协议版本与命名 | 已材料化草案，采纳后冻结 protocol=lexical-ab-protocol-v2.md、gates=lexical-ab-gates-v1.json（v1.1 无归档正文，故从 v2 起编）；〔新拍板〕 | 新拍板 |

## 1. 语料、split 与覆盖（D2/D3 采纳后口径）

| 编号 | 门 | 内容 | 性质 |
|---|---|---|---|
| T0-01 | 题型分配 | 200 条固定：Structured 60 / Table Single-hop 50 / Narrative Single-hop 50 / Diagnostic 40；每类及主要市场/语言须在 **Dev 与 Holdout 预登记覆盖**，空切片不通过 | 继承 |
| T0-02 | split 配额 | Train/Dev/Holdout **100/60/40 为可行性目标**；家族隔离优先，凑不齐补语料重算不拆家族；文档级 Holdout ≥20%（同一 source roster 计数，另报家族比例与交集）；重复格式/镜像不虚增分母；跨文档题整组同 split；近重复 query family 不跨 split；实际 Retrieval 题数记 `R_dev/R_holdout`，不用 60/40 冒充 | 继承（D2/D3 拍板） |
| T0-03 | split 登记 | `split-v1.json` 登记文档家族、query family、gold_id、seed 与稳定 split（Task 4 工具产出） | 继承 |
| T0-04 | 负例控制集 | 歧义/无证据/缺事实/未知指标/零分母/单位不明/跨期不可比**单独冻结**；不得把删掉的失败题搬进正例分母 | 继承 |
| T0-05 | A/B 配对集合 | BM25 配对只含非空 retrieval evidence groups 的题；Structured 另报；`CONFLICTING` 是 sufficiency 状态不是 route | 沿用提议；状态轴继承 ADR-0029 |

## 2. 指标阶梯与 Primary

| 编号 | 门 | 内容 | 性质 |
|---|---|---|---|
| T0-06 | L0–L4 预算 | L0 Filter Ceiling（无 rank LIMIT，Narrative/Table/Overall 分列）；L1 Lexical Narrative 40 / Table 30；L2 **RRF Complete@100 = Primary**，另报 Evidence Recall@100；L3 同次重排 Top10（Recall/MRR@10、Table Recall@5、nDCG@8）；L4 hydration 后交付 Recall@8/Complete@8。`fanout.DEFAULT_LIMITS` 当前值（40/30/40/30、RRF k=60 Top100、rerank Top10→交付 Top8、effective_top≤10）为冻结起点；改预算=另立候选版本重跑，不得仍称只换 ranker | 现有预算为实现基线；实验阶梯/Primary 沿用提议 |
| T0-07 | 指标定义 | `Recall_q@K = 命中 required groups / 必需组数`（固定题集逐题宏平均）；MRR@10=首次命中**完整证据组**的 rank 倒数、未命中 0、分母含全部该类题；nDCG@8 的相关等级/gain/理想序/等价与重复 locator 去重随 evaluator 版本 golden 钉死；**Primary 不得事后从 Complete 切换**，变更须升协议版本 | 继承 |
| T0-08 | 配对统计 | 二元指标报 both hit / A only / B only / both miss + `net`；二元 exact McNemar；分数型 paired cluster percentile bootstrap 10000 次、seed=20261006、95% CI；CI 按文档/关联 query family 组采样并报告组数与小样本限制；显著性是附加证据，不代替业务门；少于 2 组不出 CI，少于 10 组限制泛化声明，详见版本化 gates | 沿用提议 |

## 3. 分母与失败归因

| 编号 | 门 | 内容 | 性质 |
|---|---|---|---|
| T0-09 | 固定分母 | 任一阶段故障、缺额、缺来源留在原分母；hydration 失败不算交付命中；无 retrieval 需求/合法无证据题按预登记适用性报告；不删题、不换题、不按成功项重选；缺口径/身份错/来源不可用**分别归因**，不混 `unscored` | 继承（FS-09） |
| T0-10 | 引文契约 | 复用 `hydration.normalize_quote`，版本 **quote-norm-v1**（不加 NFC）；Task 3 产出 `quote-normalization-v1.md`（真实实现版本、代码 hash、golden）；未来加 NFC 须单独升版本并迁移 Gold 与运行时 | 继承 |

## 4. Ceiling 门（只看 Train/Dev）

| 编号 | 门 | 内容 | 性质 |
|---|---|---|---|
| T0-11 | Ceiling ≥95% | Narrative/Table 各自 Evidence Recall **及** Complete ≥95%，分 split 报实际分母；空切片/错标未裁决/过期 binding 未迁移均不通过；FAIL → 暂停本轮排名晋升，另开 candidate-v2（保留失败快照，不能用 BM25 掩盖 filter miss） | 沿用提议（尚未转冻结） |

## 5. Dev 晋升门 A–F（BM25 vs baseline，一次完整配对判定）

| Gate | 判定 | 性质 |
|---|---|---|
| A 词法收益 | L1 预算内并集的 Complete 配对净胜 ≥3 题（MIN_NET_WIN=3 是预注册题数要求，不是比例规则） | 沿用提议 |
| B 端到端传导 | Primary Complete@100 配对净胜 ≥1 题；只在词法层胜出未传导 = 实验收益，不晋升 | 沿用提议 |
| C 最终交付 | L4 Complete 净胜 ≥0 且 Recall@8 宏平均不下降；hydrate 严重来源/范围/数值错误 = 0 | 增益沿用提议；零严重错误继承 |
| D 切片 | Narrative/Table/Composite 及预登记主要市场/语言的适用集 Complete 净降均 ≤1 题；任一退步审计；不允许事后豁免或空切片通过 | 沿用提议 |
| E 性能 | 同环境三轮同负载；lexical 与 whole-retrieval p95 比值均 ≤1.20；**另须满足预登记绝对预算与错误/降级上限**（见 T0-12）；缺预算配置不得正式裁决 | 相对预算沿用提议；绝对预算新增提议 |
| F 完整性 | 同版本数据/配置/来源、scope、完整金融 identity、数值载体与 Calc inputs 不变量通过；严重违规 = 0 | 继承 |

**T0-12〔新拍板〕E 门绝对预算与错误/降级上限（建议值）**：

| 项 | 建议值 | 依据 |
|---|---|---|
| 请求总 deadline | 静态默认 **300 s**（`http.request_timeout_s`）；候选须登记实际生效值 | 已核验默认配置，尚非候选冻结值；不替代 p95 预算 |
| lexical / whole-retrieval p95 绝对上限 | **50 / 13000 ms（提议）**；公开 Train 三轮最大 p95×1.5，按 50/1000 ms 向上取整，正式 Dev 前采纳冻结 | 单文档 664 chunks、三轮各 10 次真实试测；不替代正式性能验收 |
| 外调子超时（embedding/rerank/LLM） | `backend/config.yaml` 三项静态默认均 **60 s**；登记实际生效 timeout、重试/退避与剩余 deadline 行为 | health.checks 的 2/3/5 s 是健康检查预算，不是模型调用预算 |
| 性能负载与 p95 算法 | 并发 1、正式每轮≥100 次、预热 10 次、无响应缓存、顺序 seed=20261006；nearest-rank ceil(0.95n)，包含外调/失败/超时；三轮逐轮全门通过 | 失败/超时/降级保留分母；故障注入独立报告，不从正常负载删失败样本 |
| 每轮 degraded 请求占比 | **≤10%**（degraded 请求数/该轮总请求数） | 无上游先例，保守设定；拍板可改 |
| failed 请求 | **= 0**（预登记的故障注入场景除外） | 零容忍惯例 |
| tokens/费用 | 逐轮记录，不可得标 `unknown`，不填 0 | 继承 §二十一 |

## 6. P3 绝对验收门（上游表原样沿用）

| Gate | Pass | 性质 |
|---|---|---|
| Evaluation Set | 200 条按类型完整冻结；文档级 holdout ≥20%；每类/主要市场语言预登记覆盖；跨格式/变体/改写不跨 split；一次候选实验批次揭榜 | 继承 |
| Structured Routing | ≥98%（60 条至少 59/60；**LLM 关闭结果不变**，回归测试钉死）；另报全分母 identity/数值 exact 与输入来源完整性 | 继承 |
| Numeric Structured Violation | **0**（gold 为 fact/calc 的题，答案数值未由 fact/calc item 承载即违规） | 继承 |
| 数值载体不变量 | 100%（fact / calc / cell-locator 三种合法载体，schema 强制） | 继承 |
| Single-hop Recall@10 | 100 条宏平均 ≥90%；同次重排 Top-10；失败/缺额/未返回保留分母 | 继承 |
| Single-hop MRR@10 | 同 100 条 ≥0.70 | 继承 |
| Table Recall@5 | 50 条宏平均 ≥85% | 继承 |
| Market/Language Slice | 各预登记切片 Single-hop Recall@10 ≥85%；空切片不通过 | 继承 |
| Scope 污染 | 跨文档/entity/financial scope 污染 = **0**（Facts、Calc 输入、四路候选、Top-10、Top-8 同核验） | 继承 |
| 来源/数值完整性 | 严重错误 = **0**；Calc 无伪造单格；所有有效交付可 hydration | 继承 |
| 三层排名记录 | Recall@100、MRR@10/nDCG@8、Recall@8 版本与分母完整；不擅自新增 Recall@8 绝对阈值 | 继承 |
| Embedding model mismatch | 显式失败，不降级伪装 | 继承 |
| 故障/控制流 | Embedding/Rerank/FTS/源缺失/缺额/无效响应/总超时显式 degraded 或受控错误；歧义/缺事实/未知指标/零分母/跨期不可比回归 | 继承 |
| 性能 | 三轮同负载基线（F-10）；同环境无解释退化 >20% 阻断；失败/降级不离开延迟/成本分母 | 继承 |
| Multi-hop（若实现） | 40 条 Diagnostic 同集配对 Recall@10 +5pp、≤3 hops、100% 终止、0 预算超支 | 继承 |
| Candidate/Dependencies | 全部成绩来自同一冻结 candidate/配置/数据/环境；P2 v5 退出归档提交为 `66537ed`，manifest SHA256=`a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7`；须同时绑定 approval、integrity 与消费记录，提交号不能代替运行候选指纹 | 继承 |

零容忍门独立裁决，统计增益不可抵消。

**T0-13〔新拍板〕Holdout 独立绝对通过口径与 rounding（建议）**：

1. **零容忍门**（污染 0、严重错误 0、structured violation 0、载体 100%）：直接适用于
   Holdout 实际分母，数值不变。
2. **比例门**（Routing ≥98%、Recall@10 ≥90%、MRR@10 ≥0.70、Table Recall@5 ≥85%、
   市场/语言 ≥85%）：按 Holdout **实际登记分母**计算未舍入宏平均，点估计 ≥ 阈值方通过；
   同时按文档/家族组 bootstrap 报告 95% CI；空切片不通过。二元整数门（如 Routing）
   换算用 **ceil 从严**：需正确数 = ceil(阈值 × d_holdout)（d=20 时需 20/20）。
3. **BM25 配对不回归（仅当 Dev 已晋升 BM25）**：Primary Complete@100 与最终
   Complete@8 配对净胜均 ≥0、最终 Recall@8 宏平均不下降、L1 Complete 净胜 ≥0；
   切片沿用预登记净降 ≤1 的提议。不得在 Holdout 再要求 Dev 的净胜 ≥3/≥1 来重选
   参数。若 Dev 未晋升 BM25，正式候选可以是冻结 baseline，照常通过全部绝对业务门；
   BM25 晋升结论为“不晋升”，不能因此把 baseline 的 P3 验收判失败或换候选试跑。
4. **rounding**：判定一律用未舍入 Decimal；报告比例四舍五入 4 位、计数用整数；ceil
   换算仅用于二元整数门，组 Recall（非二元）不做整数化。
5. 若 Holdout 子集过小致 CI 过宽，报告证据局限并按 §十.4 处理，不放宽阈值、不从
   Holdout 错误继续调参。

## 7. BM25 表示假设、公式与统计范围（Phase C 前冻结）

| 编号 | 事项 | 内容 | 性质 |
|---|---|---|---|
| T0-14 | 表示假设 | BM25 计算在**已存 FTS 表示**上：数字辅助流 DISTINCT、每 lexeme positions ≤256、position>16383 压缩、同词位置去重；不重新分词"补齐 TF"（否则暂停 lexical-v2，不称 rank-only）；启用 stats 前 probe 全过（positions 缺失阻断、capped 表示损失单列分析） | 沿用提议 |
| T0-15 | 公式冻结 | §4.2 公式原文（Q=tsquery 正向 lexeme；tf=distinct positions；dl=Σtf；df=参考语料 chunk 数；N/avgdl 同参考；idf=ln(1+(N-df+0.5)/(df+0.5))）；实验期不得改式 | 沿用提议 |
| T0-16 | 统计范围 | **归纳式验收**：N/df/avgdl 只来自冻结 Train/Dev 参考语料；请求匹配严格限 `allowed_doc_ids`，参考统计不随 query scope 重算；隔离验收器只读 Holdout 已存 tsvector 的局部 TF/dl；未见词 df=0；N=0/avgdl=0/tf 或 df 异常显式失败 | 参考范围继承 ADR-0031；BM25 细则沿用提议 |
| T0-17 | Train 网格预注册 | Narrative k1={0.8,1.2,1.6,2.0} × b={0.4,0.6,0.75,0.9}；Table k1={0.6,1.0,1.4} × b={0,0.25,0.5}；按 space 独立择优：Complete@预算 → Recall@预算 → MRR@预算，同分按参数顺序裁决；不看 Dev 选组合 | 沿用提议 |
| T0-18 | A/B 变量控制 | 固定 `@@`+scope/space 过滤后 LIMIT 前的完整匹配关系；两 ranker 各自评分排序取 Top-K（成员可不同）；禁止先 ts_rank Top-K 再重排、禁止统计 JOIN 丢匹配；每路 `score DESC, chunk_id ASC`；词典/归一化/query 构造/向量/ANN/RRF/reranker/hydration/覆盖函数全部同冻结版本 | 沿用提议 |
| T0-19 | fingerprint | corpus fingerprint 输入含逐文档源字节 hash、逐 chunk text hash 与已存 content_tsv hash、locator、source_anchor、parser/chunker/normalizer 版本、FTS 表达式/词典与镜像 digest；canonical 序列化，不含 `generated_at`；guard 校验实际只读 snapshot，"数量不变内容变"也拒绝，漂移 = `Evaluation Invalid` | 冻结/guard 原则继承；具体序列化随 Task 5/6 契约冻结 |

## 8. Calibration 登记规则

| 编号 | 事项 | 内容 | 性质 |
|---|---|---|---|
| T0-20 | 拟合与目标 | 按实际 scoring path 分别校准：正常 rerank / RRF 降级 / lexical-only / vector-only 各自一套；Train 拟合、Dev 验证；raw Recall/Complete 排名比较不依赖充分性阈值，充分性验收必须用合法校准 | 继承 |
| T0-21 | 负例分母 | 校准样例必须含不相关/无证据题，负例分母单独登记；无适用校准 → `score_uncalibrated` → `insufficient`；不拿 rerank 阈值套 RRF/PG rank/BM25 | 继承 |

v0.3 提议按实际路径 `rerank/rrf/lexical/vector` 独立使用 Train 经验阈值网格，
在 FPR≤5% 下最大化 TPR，同分优先低 FPR 再取严格阈值，vector 越小越好。
每路径 Train 至少 20 正/20 负，Dev 至少 10 正/10 负；Dev FPR≤5%、TPR≥80%。
标签要求全部预登记需求/来源完整，歧义/冲突不作正例；无合法校准仍 insufficient。
七类独立负例各 split 各至少 3 条。规则详见 protocol §4 / gates；**尚未拟合校准产物**。
Task 1/4 后绑定实际计数及数据 hash，Task 10 产物绑定候选/路径/config hash。

## 9. 消费口径与隔离（D3-3 落地）

| 编号 | 规则 | 内容 |
|---|---|---|
| T0-22 | 不消费动作 | 工程方只做来源元数据/许可/由独立入口提供的 sha256/家族/暴露盘点、split 登记、公开 Train/Dev 工具调试；不得为了计算 hash 自行下载拟保留的 Holdout 正文 |
| T0-23 | 消费事件 | 候选矩阵、处理程序/配置、私有输入快照及预检已冻结后，**正式候选 runner 首次读取 Holdout 题目/正文前**，由消费入口持久化不可逆事件；执行失败不恢复资格。评分器只在候选输出封存后读 Gold；消费写入失败即中止，不以日志打印代替持久化 |
| T0-24 | 准备访问 | split 与角色边界先冻结；独立标注者可为制作 Gold 读取源文档，独立准备入口可按预登记生产程序构建私有 corpus/Facts/embedding；它们不是候选 runner，访问单独记账，不执行待选 ranker 或反馈正文/标签/错误给调参者。正式候选读取前再做不含题目/正文/Gold 的元数据预检；工程方越界或无法证明隔离即丧失本批未见资格 |
| T0-25 | P2 历史绑定 | P3 run manifest 绑定明确 P2 候选/来源快照与正式退出证据；`consumption-at-freeze.json` 冻结快照字节校验，不覆写 audit hash、不重置消费历史 |

数据访问分为**独立准备 → 候选执行 → 隔离评分**三个阶段；Gold 不注入事实生产或
检索请求。Train/Dev 非超级用户 ingest/readonly 角色已实际建立并验证拒写；
负责人使用自己的 VM 负责 Holdout，私有空库启动包已准备但尚未部署。
私有访问/消费日志及持久化消费入口仍未实现。
共享 DSN 或单一超级用户不构成 Holdout 隔离证明；这些前置缺项时不启动上述正式流程。

## 10. 错标处理与失效

| 编号 | 规则 | 内容 |
|---|---|---|
| T0-26 | Train/Dev 错标 | 全部 filter miss 来源盲审（裁决者不看 A/B 排名与候选标识）；歧义双人裁决并留字段差异与依据；确认 `gold_labeling_error` → 升 Gold 版本、保留原分母/旧结果、两 arm 同修订版完整重跑；纯来源纠错保留 split；改变问题语义/query family/文档归属 → 重审隔离与 Dev 资格 |
| T0-27 | Holdout 错标 | 开封后错标 → 该批次 `Evaluation Invalid`；消费记录保留不回滚；后续验收用新 sealed 集 |

## 11. 机器可读 gates v0.3 草案

当前文件：[gates](../evaluation/p3/lexical-ab-gates-v1.json)、
[schema](../evaluation/p3/lexical-ab-gates-v1.schema.json)、
[校验工具](../../scripts/p3_protocol_contract.py)。策略数值集中于 JSON；
可读规则见 [protocol v2](../evaluation/p3/lexical-ab-protocol-v2.md)，避免本文复制 JSON 后漂移。
`status=draft-pending-adoption`，新实验/政策 adoption 均 pending、record hash=null。

```powershell
backend/.venv/Scripts/python.exe scripts/p3_protocol_contract.py docs/evaluation/p3/lexical-ab-gates-v1.json
```

当前返回 **2**：策略尚未采纳、两个 adoption pending、采纳记录 hash 缺失，
没有剩余空白策略值。`--require-bindings` 还会拒绝未绑定数据；这些 null 是真实未完成项，
不能填伪造 hash，也不能为了预检去读 Holdout。

## 12. Task 0 闭合条件与当前状态

原 19 个策略缺项已形成提议：SEC/en 与 A_SHARE/zh 切片、负例每类每 split≥3、
nDCG 等级/去重/理想分母、统计组采样/seed/次数/小样本、校准方法/目标/样本/门、
性能负载/算法/绝对预算、P2 810 全分母 producer 兼容政策。
这些不是已采纳新门，须先登记采纳与版本 hash。

| DoD 项 | 当前状态 |
|---|---|
| protocol/gates/schema 版本化与校验 | 草案已材料化；语义校验拒绝 pending；正式采纳/冻结未完成 |
| 预算/统计/校准/切片/兼容政策 | 策略提议已补齐，待采纳；性能仅公开小试测，不作为业务验收 |
| 实例/角色 | G1 已就绪且本轮 readonly 复核 10/10；Train/Dev 两个运行角色已验证；Holdout 私有部署及访问边界待核验 |
| 候选输入预检 | 真实 BGE-M3/rerank 已在公开 pilot 调用；正式 roster/全库模型覆盖/producer/缓存/binding 未齐 |
| Task 1 | Gold/access schema、validator、真实公开样例与契约回归已交付；200 条标注/生产绑定未完成 |
| Task 2～7 | match/quote/split-seal/manifest/live guard/ceiling 正式工具仍待实现 |

全部数据/产物 hash、题型/切片与查询 ID、Gold/负例、corpus、模型、候选矩阵、
隔离访问/消费及 P2 退出证据在后续 Tasks 冻结；缺项为 Input Incomplete，不消费 Holdout。
Protocol Ready 只代表策略已采纳并完整；Task 0 全部 DoD 满足才可闭合。
本轮做了公开工具、角色、元数据与生产试测，没有执行正式 A/B、校准或 Holdout 验收。
