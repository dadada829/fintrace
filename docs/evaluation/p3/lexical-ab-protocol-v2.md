# P3 词法 A/B Protocol v2（v0.3 草案，2026-10-06）

**状态：draft-pending-adoption。** 用户授权实现协议提案、校验工具与准备工作；
本次没有把新增统计、校准、性能及排序实验规则登记为已采纳。
[机器配置](./lexical-ab-gates-v1.json)是唯一策略数值载体，
[schema](./lexical-ab-gates-v1.schema.json)与语义校验共同使用。
正式入口拒绝草案，补齐策略不等于关闭 Task 0 或 P3 验收。

上游已采纳规则及 T0-00～27 门见
[Task 0 冻结草案](../../implementation/2026-10-06-p3-task0-protocol-gates-draft.md)。
本轮新增选择及取舍见 [ADR-0032](../../adr/0032-p3-eval-policy-proposal.md)。
实施和原始证据见 [交付记录](../../implementation/2026-10-06-p3-task01-bootstrap.md)。

## 1. 数据与固定分母

- 正式集为 200 条：Structured 60、Table 50、Narrative 50、Diagnostic 40。
  100/60/40 是 split 可行性目标，文档与 query 家族隔离优先。
- Dev/Holdout 各自覆盖四类题型及 SEC/en、A_SHARE/zh 两个市场语言切片。
  空切片不通过。未见文档至少 `ceil(0.20 × 去重 roster 总文档数)`。
- 20 份旧 P2 报告均已见，不恢复未见资格；v5 20/810 正式退出保持有效。
  P2 manifest SHA256 为
  `a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7`，
  归档提交为 `66537ededf29a355149aebde4814a1cb914b8389`。
- 负例单独登记，不挤占 200 条正例分母。七类为 ambiguous、no_evidence、
  missing_fact、unknown_metric、zero_denominator、unknown_unit、incomparable_period；
  提议每类在 Train/Dev/Holdout 各至少 3 条，即最低 63 条。
- 故障、缺额、缺来源不移出原分母，不能按成功结果重新选题。

## 2. 指标与排序实验

Primary 为 RRF Complete@100；同时报告 L0 无 rank LIMIT 的 Filter Ceiling、
L1 Narrative 40/Table 30、L3 同次重排 Top10、L4 hydration 后 Top8。
现有向量预算为 Narrative 40/Table 30，RRF k=60/Top100。
`Recall_q = 命中必需组数 / 必需组数`，按预登记适用题逐题宏平均；
Complete 为所有必需组均命中的二元值。MRR 使用首个完整证据组的命中 rank；
多组题另报全组完成 rank。失败记 0。

nDCG-v1 提议相关等级 0/1/2 分别表示未覆盖、部分覆盖、全部覆盖必需组，
gain=`2**rel-1`，discount=`log2(rank+1)`。同稳定来源覆盖单元去重并保留首个 rank；
IDCG 从同一冻结 scope 的全部合法来源单元取理想排序，不从某 arm 的 TopK 构造。
IDCG=0 时分数为 0 并显式报标注/覆盖问题。**Task 2 尚须实现匹配与 golden，
目前不能据此出具评测成绩。**

BM25 仅使用已存 FTS 表示；归纳式 N/df/avgdl 来自 Train/Dev 参考库，
不读取 Holdout 正文建立参考统计。scope、`@@`、预算、向量、RRF、rerank、hydration
均固定，仅换词法排序。Train 网格与 Dev 净胜、切片、相对性能及绝对验收门
保持 Task 0 表中待采纳/已采纳区分，不能事后改 Primary 或豁免失败切片。

## 3. 配对统计提议

使用文档家族与 query 家族关联图的连通分量作采样组；每次同时抽取 A/B 的同组结果，
组内保留所有原题。paired cluster percentile bootstrap 10,000 次，seed=20261006，
报告 95% CI、组数及实际题量。少于 2 组不报告 CI/显著性；少于 10 组声明泛化证据有限。
二元指标同时报告 both hit/A only/B only/both miss 与净胜，exact McNemar 在题目相关时
仅作描述。统计显著性不替代业务门，小样本不放宽通过线。

## 4. 充分性校准提议

使用实际评分路径 `rerank`、`rrf`、`lexical`、`vector`，每路独立产物。
正例标签要求所有预登记需求与来源均完整；歧义、冲突和七类控制题不能充作正例。
只用 Train 的不同观测分数与 reject-all 边界作为阈值网格，在 FPR≤5% 约束下
最大化 TPR；同分优先低 FPR，再取更严格阈值，vector 的方向为越小越好。
不使用 Dev 选择阈值。

每路径 Train 至少 20 正/20 负，Dev 至少 10 正/10 负；Dev 要求 FPR≤5%、TPR≥80%。
失败保留预登记分母，未标注不能判为验证通过。无适用合法校准则
`score_uncalibrated`/`insufficient`。**本轮没有拟合校准产物。**

## 5. 性能预算提议及实测

预登记换算：公开 Train 小试测三轮 p95 的最大值 ×1.5，词法按 50 ms、
整链按 1000 ms 向上取整。测量为单文档、664 chunks、5 类实际请求循环、
并发 1、预热 10 次、每轮 10 次，真实 BGE-M3 与 reranker，数据库预热且无响应缓存。

| 轮次 | lexical p95（ms） | whole-retrieval p95（ms） | failed/degraded |
|---|---:|---:|---|
| 1 | 21.3744 | 8020.4409 | 0/0 |
| 2 | 32.5702 | 8615.8738 | 0/0 |
| 3 | 15.8830 | 1783.6492 | 0/0 |

因此建议绝对预算 **50 ms / 13000 ms**。这不是 30 份正式 corpus 的性能验收，
也不能据它承诺并发负载能力。成本与未返回的 query/rerank token 用量记 unknown，
初次文档 embedding 的 72196 tokens 与本次延迟试测分开记录。
原始数据见
[public-pilot-perf.json](../../implementation/2026-10-06-p3-task01-bootstrap-evidence/public-pilot-perf.json)。

正式性能轮每轮至少 100 次，对全部预登记 Dev 适用题循环，并发 1、
预热 10 次、顺序 seed=20261006、三轮各自满足全部门。p95 使用
`sorted_samples[ceil(0.95*n)-1]`；计时包含外部模型等待与受控超时退出，
失败/降级留在分母。正常请求 failed=0、degraded≤10%；故障注入使用独立冻结套件。
同时满足相对 p95≤1.20，不能只用绝对预算抵消回退。实际 producer/model/config
与重试行为在正式前重新绑定并冻结，变更负载或预算须保留新版本，不看 Dev 后改门。

## 6. P2 producer 兼容提议

810 条旧参考全部保留；原始 source 字节、完整金融 identity 与 Decimal 值必须一致。
仅允许正式运行前登记、经独立原文重放证明的 locator 迁移。
未审差异=0、未评分=0、严重错误=0；新增事实与缺口全部报告，不能仅取成功项。
P2 原候选和 P3 新 producer 指纹分开；旧 810/810 不替代 P3 系统事实生成和引用核验。

## 7. 访问、消费与启动条件

项目负责人使用自己的 VM 负责独立 Holdout；工程侧只持有来源元数据与公开 Train/Dev。
Train/Dev ingest 与 readonly 角色已实际建立。私有实例启动包已准备，尚未部署；
同宿主上独立 owner 容器/卷、loopback 端口及 owner 凭证只是部署方案，
最终仍需核验工程账号和日志通路无法读到私有内容。

流程为独立准备/标注并记账 → 冻结候选程序与矩阵/元数据预检 →
**首次候选读取前持久化不可逆消费事件** → 执行并封存输出 → 隔离评分 → 一次揭榜。
准备入口不跑候选，不反馈正文、Gold 或错误；消费后失败不恢复资格。
该消费/评分 runner、split seal、corpus fingerprint guard 尚未实现。

正式启动必须同时满足策略采纳 hash、实际题型/切片/负例、source/split/Gold/corpus、
模型配置/候选矩阵/P2 退出证据、权限日志与消费入口的全部冻结绑定。
schema 校验或离线 UUID 声明不能证明 live corpus binding 已正确。
