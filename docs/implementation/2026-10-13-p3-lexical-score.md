# P3 评分词项压缩与正式检索对照

状态：Table 限定优化实现及普通工程身份三轮实测完成，阶段交付通过；Narrative 保留原 SQL。50 ms 和正式全链验收仍开放。

## 为什么慢与改了哪里

[前阶段成本对照](./2026-10-13-p3-lexical-cost.md)中的绑定词项与延后正文读取未稳定改善混合尾延迟，均未推广。[PostgreSQL 16 评分实现](https://raw.githubusercontent.com/postgres/postgres/REL_16_STABLE/src/backend/utils/adt/tsrank.c)的 OR 路径每次评分先调用 `SortAndUniqItems()`，收集、排序、去重查询词项；v3 的严格查询与正文 OR 并集含重复词项，准备动作发生在每个候选切片内。源码说明了重复工作的位置，实测用于确认收益；本轮不声称已分离其服务器耗时占比。

[lexical_score.py](../../backend/app/rag/lexical_score.py)保守压缩数据库生成的无修饰 OR 根 tsquery 文本。保留所有唯一词项及原引号、转义，仍由数据库原生 `ts_rank` 评分。AND 根、前缀、权重、NOT、短语或未知语法原样保留。84 个公开输入均落入可压缩范围：原词项 6–52 个、唯一词项 3–16 个，总数 2,300 → 772；空白、数字和全部词项均保留。

[lexical.py](../../backend/app/rag/lexical.py)仅在 Table 使用原 v3 tsquery 过滤，用独立参数传入等分值评分查询；Narrative 保留 ADR-0037 原 SQL；文档、空间、Top-K、分值降序及 chunk_id 升序不变，`LEXICAL_RULE_VERSION` 保持 v3。词项构造合并到已有 LOCAL custom plan 设置 SELECT，每次仍为三次往返：设置及构造 → 检索 → 恢复。无额外事务提交/回滚，取消、数据库失败和恢复错误按原契约传播。[ADR-0039](../adr/0039-p3-lexical-score-operands.md)说明选择、替代方案与重新评估条件。

## 已完成的评分实验

[p3_lexical_score_probe.py](../../scripts/p3_lexical_score_probe.py)在相同 84 个公开输入上比较旧生产 baseline、绑定但不压缩 bound_custom、绑定并压缩 bound_unique_custom。每轮各空间固定六题各重复八次（48），再执行全部混合输入（42）；三个独立池依次调用，按输入和轮次轮转顺序，缓冲不清空。三轮共 1,620 次；计时包含词项构造、Python 压缩、设置及恢复，失败保留在完整分母。84 个全匹配集合分值审计在计时结束后单独执行。

有效工程运行 `D:\fintrace-engineering\backend\var\p3-lexical-cost-probe-score_unique-20261013-113806`：**1,620/1,620 成功、0 失败，84/84 严格候选/文本/分值/顺序相等；84 个集合的全部 83,139 行评分逐位相等，差异 0。** 计划恢复、检索预备计划 custom 增加且 generic 不增加、before/after guard 与实际源码校验均通过。基线 `4c93e49` 叠加原实验源码；原始包保存该版本，不能用后来重构后的脚本替代它。

混合场景各轮每空间每臂 42 请求，以下 p95 按原始值四舍五入到小数点后九位；完整精度、p50、重复场景和逐次请求另存原始证据。

| 轮次 | 方案 | Narrative p95 ms | Table p95 ms |
| --- | --- | ---: | ---: |
| 1 | baseline | 42.206600000 | 60.035500001 |
| 1 | bound_custom | 42.390099999 | 65.779699999 |
| 1 | bound_unique_custom | 39.798199999 | 44.114300000 |
| 2 | baseline | 55.868700000 | 73.268600000 |
| 2 | bound_custom | 52.208399999 | 69.876600000 |
| 2 | bound_unique_custom | 40.501700000 | 51.169400000 |
| 3 | baseline | 54.790800000 | 76.965200000 |
| 3 | bound_custom | 74.066300000 | 77.058800000 |
| 3 | bound_unique_custom | 50.263300000 | 59.887400000 |

压缩臂对旧生产在全部 12 个“轮次×阶段×空间” p95 中改善，但未全部通过 50 ms。它对绑定控制臂并非每项都胜出（第 3 轮重复 Narrative 66.068100000 > 64.971800000 ms），不拼接各臂最好值作为验收成绩。

## 正式函数对照

探针 `score_production` 显式保留 ADR-0037 旧 SQL 作为 legacy，production 直接调用实际 `retrieve_lexical_channel()`，避免生产更新后基线也跟着变。三个轮次、同一输入与重复/混合安排，双臂依次交替，共 1,080 次；再次核验原生全匹配分值、严格结果、范围、三次往返及恢复。工程目录保持源码不变直至 after guard 完成。

通用实现有效轮 `D:\fintrace-engineering\backend\var\p3-lexical-cost-probe-score_production-20261013-120229`：**1,080/1,080 成功、84/84 严格结果相等、83,139 匹配行分值差异 0、完整 guard 通过**。Table 的全部六项每轮/阶段 p95 均改善；Narrative 第三轮混合 53.980300000 → 57.486700000 ms、重复 58.220900000 → 61.363100001 ms，两个尾延迟指标退步，拒绝同时推广两空间。该轮有效诊断照常封存，不改签失败，也不拼接最好值。

最终限定版本只在 Table 接入压缩，Narrative SQL 与参数及三次往返保持原实现，由回归直接钉死；不是按 gold_id 或具体问句特判。接受条件是在独立新轮保持全部精确等价和 guard，Table 的三轮重复/混合 p95 均优于旧 SQL。Narrative 的计时波动仍记录，不作为本轮改进声明。

最终限定版本有效轮 `D:\fintrace-engineering\backend\var\p3-lexical-cost-probe-score_production-20261013-121252`：**1,080/1,080 成功，0 失败；84/84 严格候选/文本/分值/顺序相等；37,740 次候选范围核验无越界；84 个集合共 83,139 匹配行分值差异 0。** 检索预备计划 custom 增加且 generic 不增加 1,080/1,080，调用方设置恢复 1,080/1,080；before/after 原始 JSON 逐字相同，211 份实际源码/配置逐项摘要校验通过。

Table 三轮重复与混合 p95 **6/6 改善**，其中 **1/6 ≤50 ms**；正式 50 ms 门仍未关闭。Narrative 原 SQL 不变，但不同池调用仍有时延波动，全部数字照录，不声称 Narrative 优化或退步原因已确定。以下为最终单一候选，未拼接旧轮最好值：

| 轮次 | 阶段 | 方案 | Narrative p50 / p95 ms | Table p50 / p95 ms | 每空间请求 |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | repeated | legacy | 22.725700000 / 49.671400000 | 22.915800000 / 76.352500000 | 48 |
| 1 | repeated | production | 23.829100001 / 55.202700000 | 20.336500000 / 59.193900001 | 48 |
| 1 | mixed | legacy | 34.209599999 / 55.343800000 | 26.597700000 / 106.820800000 | 42 |
| 1 | mixed | production | 33.098299999 / 88.831800000 | 25.073800000 / 59.418600000 | 42 |
| 2 | repeated | legacy | 33.027600000 / 60.710700001 | 19.953500000 / 120.546700000 | 48 |
| 2 | repeated | production | 32.907200000 / 63.883399999 | 15.694600001 / 69.077200001 | 48 |
| 2 | mixed | legacy | 31.592600000 / 62.977000001 | 28.148000000 / 76.318699999 | 42 |
| 2 | mixed | production | 32.496600000 / 58.014000000 | 23.931500000 / 54.724200000 | 42 |
| 3 | repeated | legacy | 33.838500000 / 70.425899999 | 27.861000000 / 97.646100000 | 48 |
| 3 | repeated | production | 31.695900000 / 69.794300000 | 22.380100000 / 67.937600000 | 48 |
| 3 | mixed | legacy | 24.034700000 / 40.422900000 | 18.521100000 / 65.315100000 | 42 |
| 3 | mixed | production | 22.816600001 / 48.438899999 | 17.132400000 / 40.446800000 | 42 |

## 回归与边界

两个解释器相关回归各 **124 通过、0 失败**，含 18 项保守语法范围、评分/过滤绑定隔离、旧基线 SQL 保持、轮转顺序、失败分母、三次往返、数据库返回类型错误后恢复，以及 Windows PowerShell 5.1 实际路由。最终限定版本两个解释器全量单元各 **3,161 通过、0 失败、108 integration 未执行**；包括 Narrative 原 SQL 与 Table 各 caller 模式、失败/取消/恢复回归。全局 Ruff、447 文件格式、四个源文件 Mypy、PowerShell 5.1 解析通过。第三方 Starlette 弃用提示保留。

提交钩子的首次执行遇到 uv 跨盘缓存写入错误；将本次检查的 UV 缓存与解释器安装目录放在 D:/fintrace-owner-quality 后，真实离线锁检查及 8 项依赖锁回归通过。钩子统一换行后，211 份源码/配置忽略 CRLF/LF 差异与测量归档逐项相同，没有修改测量逻辑。[重查证据](./2026-10-13-p3-lexical-score-evidence/commit-recheck.zip)保留初次拒绝、恢复命令结果与字节核验；正常提交钩子继续完整执行。

启动器阶段选择条件的错误曾导致 CLI 拒绝参数，未生成性能样本；已修复并用真实 PS 5.1 路由回归钉住，不计为有效性能轮。既存旧失败包保持原状。

所有有效性能运行均为普通 `wyh\fintrace-engineering`、自身 SSH 密钥及登记公开只读库 `192.168.100.128:15432/fintrace_eval_20261011_v4`，没有读取私有内容。公开 Dev 已参与优化，不声称未见泛化；没有真实模型或原件加载，不能替代正式三轮全链性能。正式 50 ms/13 s 门与后续校准、私有绑定及 Boundary 封存继续开放。

复跑：在工程身份 PowerShell 执行 `& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage score_production -KeepSession`，结果目录及日志独占新建，不覆盖历史包。

## 证据与版本

[独立核验](./2026-10-13-p3-lexical-score-evidence/audit.json)从原始样本重新校验分母、失败、各题有序结果摘要、计划计数、恢复、范围、全部匹配分值、源码归档、分位数和 Table 六项改善。三种有效运行均保留，统一输入摘要 `2d0c0169b50c603110695f5503ef0f8653f4e2a0f7ddd9cb8a0f519e8842339a`，没有改签或覆盖拒绝推广的通用实现。

| 包 | 内容 |
| --- | --- |
| [experiment-results.zip](./2026-10-13-p3-lexical-score-evidence/experiment-results.zip) / [源码](./2026-10-13-p3-lexical-score-evidence/experiment-source.zip) | 1,620 个原实验样本、84 全匹配核验、guard、日志及原脚本版本 |
| [combined-rejected-results.zip](./2026-10-13-p3-lexical-score-evidence/combined-rejected-results.zip) / [源码](./2026-10-13-p3-lexical-score-evidence/combined-rejected-source.zip) | 1,080 个通用实现有效诊断，Narrative 未推广原因保留 |
| [production-results.zip](./2026-10-13-p3-lexical-score-evidence/production-results.zip) / [源码](./2026-10-13-p3-lexical-score-evidence/production-source.zip) | 最终 Table 限定版本 1,080 个样本、84 全匹配核验与完整 guard |
| [quality.zip](./2026-10-13-p3-lexical-score-evidence/quality.zip) | 双解释器 XML/原始日志、静态检查、PS 5.1 路由、启动器 CLI 拒绝日志与独立核验脚本 |

每个 ZIP 都有同名 `-index.json`，记录包与全部成员大小、SHA-256；完整精度指标分别为 experiment/combined-rejected/production-summary.json。源码白名单只含代码、锁和公开配置，不含 .env、密钥、backend/var 或私有数据。

最终语料摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`；候选代码摘要 `e9fd7d40ae39d708b26136686c57f83ead08e078d59933dbd595fd8feac23769`；评测代码摘要 `d00ecae66501b93b0d1cd45b11607f65cd8b3c491c5add1dc1433024c93c9dcf`。测量对应基线 4c93e49 加本次源码归档所列修改；源码归档保留测量时的实际字节，不用后来 Git 换行规范化后的文件倒签运行。
