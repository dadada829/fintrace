# P3 单语句原生查询与评分输入实验

状态：单语句与范围物化候选均拒绝；服务器区间诊断完成，Table 等价过滤六组工程对照改善后接入。当前生产为 ADR-0041/0044，同版全链 50ms/13s 三轮均未通过；发现 Nacos 资源竞争，已获授权暂时停止，同版隔离及真实模型/HTTP 全链词法 50ms 均 6/6 通过；13s 仅 2/3，整体验收仍开放。

## 为什么继续优化

[上一候选同版全链](./2026-10-13-p3-lexical-scope.md)三轮 360/360 成功且来源完整，0 失败、0 降级，432 次真实 HTTP 原件读取无错误。全链 p95 为 10.140999999999622/9.2029999999977/12.592999999997119 秒，13s 三轮通过；两路词法 50ms 三轮未通过。实际源码、模型配置、语料与原件存储守卫通过，正式性能资格为 false。完整原始数据独立封存在上一记录，不与新实验拼接。

## 改动位置与实验边界

[单语句候选](../../scripts/p3_lexical_native_probe.py)在一个查询内物化原生 v3 过滤和独立评分输入。词项数组来自相同 public.jiebacfg、pg_catalog.simple 和 fts.ft_norm_numbers_v1，原生引号处理与去重后用于评分；原过滤完整保留。纯数字保留严格评分，特殊语法保留原评分。原范围、Top-K、ts_rank、UUID 同分顺序及完整通道诊断不变。

成功路径从生产两条语句变为一条，不设置或恢复 plan_cache_mode。代价是新增词项数组构造和聚合，以及不同计划选择；这些成本是否低于往返收益必须由工程对照决定。早期无评分压缩的 CTE 退化方案保留，不据此宣布本方案更快。[ADR-0042](../adr/0042-p3-native-query-materialization.md)记录提议、备选与撤回条件。

[对照工具](../../scripts/p3_lexical_session_probe.py)新增 native_once 阶段；两个池比较真实生产函数与候选，逐输入、逐轮轮转顺序。三轮各 84 输入，共 504 正式调用；每臂每轮预热 10 对两空间，共 120 预热调用。两路并行、没有模型调用；完整计时仍包含事务隔离、共享快照导入、检索及会话退出。逐次 SQL 阶段与失败保留，全部 84 输入核验有序结果。该诊断不能替代正式全链验收。

## 负责人只读实库预检

实际 Windows 身份为 WYH\\wyh30，公开只读角色与导出快照；没有计时或私有 Holdout 消费。两套 Python 环境各 **252/252** 有序候选、正文、分值精确相等，**6/6** 零候选设置保持检查通过；覆盖 auto、force_generic_plan、force_custom_plan，预备计划计数符合调用方模式。整理后的实际模块另外复核，避免用草案结果替代最终代码。

84 输入覆盖范围内 **132,168 行匹配值差异 0**，原匹配 **83,139 行原生分值差异 0**。全范围预检与 Top-K 分开，既检查命中也检查未命中。实验默认尚未接入生产。

## 回归与证据

两个 Python 环境各 **3,326 项全量单元通过、0 失败、0 错误、108 integration 未执行**；最终相关回归各 **280 通过、0 失败**。全局 Ruff、462 文件格式检查、两文件 Mypy、Windows PowerShell 5.1 完整解析与全部阶段路由通过；两目录候选源码/配置 **218 文件逐字节相等**。第三方 Starlette 弃用提示保留。

[独立核验](./2026-10-14-p3-lexical-native-evidence/preparation-audit.json)、[预检/回归与最终源码包](./2026-10-14-p3-lexical-native-evidence/preparation.zip)、[成员及归档摘要索引](./2026-10-14-p3-lexical-native-evidence/preparation-index.json)包含两环境 XML/日志、实际模块的两解释器预检、完整范围核验和可复跑预检源码。历史失败单独保留，不计入通过数；包中不含 .env、私钥或私有 Holdout 内容。

## 工程复跑入口

从保留的 fintrace-engineering PowerShell 执行，使用其自身 SSH 密钥与工程锁定环境：

```powershell
& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage native_once -KeepSession
```

输出为新的独占目录。收益、守卫与同源检查通过后才考虑生产接入及同版三轮全链；正式绑定、校准、P2 兼容、负例复核、Boundary 和私有密封验收独立开放。

## 工程身份三轮结果

实际身份 WYH\\fintrace-engineering，运行目录 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-native_once-20261014-004851`。504/504 正式调用、120/120 预热成功，84/84 输入有序候选、正文及分值摘要一致；1,764 条 SQL 阶段无错误。218 文件源码逐字节核验、语料前后守卫通过。

| 轮次 | 空间 | 当前生产完整 p95（ms） | 单语句完整 p95（ms） | 结论 |
| --- | --- | --- | --- | --- |
| 1 | narrative | 81.34219999919878 | 423.4495000055176 | 退化，超 50ms |
| 1 | table | 81.7139999999199 | 394.7734000030323 | 退化，超 50ms |
| 2 | narrative | 80.77510000293842 | 572.0539999965695 | 退化，超 50ms |
| 2 | table | 93.59600000607315 | 684.1855000020587 | 退化，超 50ms |
| 3 | narrative | 81.7867000005208 | 406.5543999968213 | 退化，超 50ms |
| 3 | table | 79.30409999971744 | 389.6776999972644 | 退化，超 50ms |

改善 0/6，候选达 50ms 为 0/6。减少客户端语句未产生收益，拒绝接入生产；继续独立执行计划诊断。该两路并行、不调用模型的对照不能替代正式全链。

[精确汇总](./2026-10-14-p3-lexical-native-evidence/native-summary.json)、[独立重算](./2026-10-14-p3-lexical-native-evidence/native-audit.json)、[原始结果](./2026-10-14-p3-lexical-native-evidence/native-results.zip)、[当时源码](./2026-10-14-p3-lexical-native-evidence/native-source.zip)独立保留，不覆盖准备或上一版本全链包。

## 为什么直接单语句变慢，下一候选改哪里

在完成工程测量和不可覆盖归档后，负责人 WYH\wyh30 另做公开只读执行计划诊断。选题在执行前固定为每空间历史最慢的两题，共四个输入；不是按新测量挑出有利样本，也没有用负责人诊断替代工程计时。

直接单语句在 auto/custom/generic 的 12/12 份计划中都先走 `ix_chunks_content_tsv`，各扫描 67,117 个全局候选，再与文档范围求交。代表输入 Narrative 的 auto 计划全文索引节点为 216.294ms；原生评分词项构造只做一次，不是该输入主要耗时所在。当前生产的对应计划从文档/空间范围开始。这个复现支持“未知查询选择率使索引选择退化”，不能倒签上一轮每次计时请求的实际计划。[独立计划汇总](./2026-10-14-p3-lexical-native-evidence/plan-diagnosis.json)保留节点行数、耗时和全部计划结果。

新增实验 `scoped_native_statement` 先将允许文档与空间的 chunk_id/text/content_tsv 物化为 `scoped_chunks`；随后在这个完整范围内使用原过滤与独立评分输入，再排序取 Top-K。物化层不含匹配或 LIMIT，避免提前截断；原数字、候选、分值和同分顺序不变。它与既有 OFFSET 0 扫描实验不同：此次固定物化完整文档/空间范围，同时共用单语句评分构造。额外成本是范围物化、内存及潜在临时文件，是否稳定获益仍需测量。[ADR-0043](../adr/0043-p3-native-scoped-materialization.md)记录候选及拒绝条件。

新候选同四个输入、三种设置的 12/12 份只读计划均不再走全局全文索引；这仅证明扫描路径改变，没有宣称工程完整调用达到 50ms。两套 Python 环境各 252/252 有序候选/正文/分值精确相等，6/6 零结果设置保持检查通过；默认生产未替换。

新候选相关回归两环境各 **294 通过、0 失败、0 错误、0 跳过**；全局 Ruff、462 文件格式、两文件 Mypy、PowerShell 5.1 完整解析与阶段路由通过，218 个源码/配置文件同源，三个改动测试文件也逐字节核验。本次实验改动未重跑全量单元，前述 3,326 是直接单语句准备版本的历史结果。完整调用口径仍含事务快照、检索与会话退出。

[范围候选预检及回归包](./2026-10-14-p3-lexical-native-evidence/scoped-preparation.zip)、[成员索引](./2026-10-14-p3-lexical-native-evidence/scoped-preparation-index.json)、[独立核验](./2026-10-14-p3-lexical-native-evidence/scoped-preparation-audit.json)包含两环境 XML/日志、可复跑只读诊断源码、旧/新原始计划和最终 218 文件源码包；不覆盖旧单语句测量包。

工程身份下一轮入口，三轮 504 正式调用、120 预热，全部 84 输入严格有序比对，两路并行但不调用模型：

```powershell
& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage native_scope -KeepSession
```

工程窗口已关闭时，从自己的 PowerShell 启动真实工程用户，仅在本机输入该 Windows 用户密码：

```powershell
runas /profile /user:WYH\fintrace-engineering "powershell.exe -NoProfile -NoExit -ExecutionPolicy RemoteSigned -File D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1 -Stage native_scope -KeepSession"
```

只有工程对照稳定改善且契约保持，才接入生产并进行同版本真实模型/HTTP 原件的三轮全链。两路 50ms、正式性能资格及整项 P3 均继续开放。

## 范围物化工程最终结果

工程身份 WYH\\fintrace-engineering，实际目录 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-native_scope-20261014-092310`。504/504 正式调用、120/120 预热成功，84/84 输入有序候选/正文/分值摘要一致；1,764 条 SQL 观测无错误，218 文件同源与语料前后守卫通过。

| 轮次 | 空间 | 当前生产完整 p95（ms） | 范围物化完整 p95（ms） | 是否改善 |
| --- | --- | --- | --- | --- |
| 1 | narrative | 115.50160000001597 | 110.77059999990979 | 是 |
| 1 | table | 124.38329999997677 | 122.01179999999567 | 是 |
| 2 | narrative | 42.54050000008647 | 56.13710000000083 | 否 |
| 2 | table | 57.32660000001033 | 63.527499999963766 | 否 |
| 3 | narrative | 78.57810000007248 | 90.52189999999882 | 否 |
| 3 | table | 78.73539999991408 | 85.6403999999884 | 否 |

改善 2/6，范围候选 50ms 达标 0/6，拒绝接入；生产不变。范围物化解决上一实验的全局全文索引退化，但没有稳定优于当前生产；不能用两组微小改善掩盖其余四组退化。当前生产本轮 50ms 为 1/6，不能代替三轮全链或拼接前轮最好值。

[精确汇总](./2026-10-14-p3-lexical-native-evidence/scoped-summary.json)、[独立重算](./2026-10-14-p3-lexical-native-evidence/scoped-audit.json)、[原始数据](./2026-10-14-p3-lexical-native-evidence/scoped-results.zip)、[实际源码](./2026-10-14-p3-lexical-native-evidence/scoped-source.zip)独立封存。

## 下一步：生产服务器区间诊断

为区分 SQL 内部与完整往返的成本，新增 [服务器计时适配器](../../scripts/p3_lexical_server_probe.py)。生产原恢复/Top-K 语句先物化至最多 40/30 个结果及零命中恢复凭据，最外层添加 `server_observed_ms`；调用原生产函数，依旧两条 execute、原 custom 设置与调用方恢复、同一有序结果。不向生产默认接入，不缩短事务/快照/会话退出计时。

`statement_timestamp()` 是服务器最近命令收到的时间，`clock_timestamp()` 是取值时实际时钟，含服务器等待而非纯 CPU 时间；定义见 [PostgreSQL 16 官方说明](https://www.postgresql.org/docs/16/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT)。取最后结果行最大区间；客户端 execute 与该区间逐调用相减后再取分位数，命名 `unobserved_remainder_p95_ms`，不能称为纯网络耗时，也不能将两个 p95 相减。更早的准备/规划、返回编码/传输、驱动和事件循环处理可能位于未观测区间内。增加物化层及时钟字段本身会改变 SQL/产生开销，必须与原生产逐输入交替对照，不能把诊断版宣称为生产计时。

stage=`server` 比较 production/server 两臂，三轮 504 正式调用、120 预热；仍保留全部 84 输入的严格有序摘要、失败分母、逐 SQL 和完整调用时间。每臂成功路径每次四个已观测 SQL 阶段（隔离、快照、进入 custom、恢复/检索），预计 2,016 条正式观测；诊断检索字段附着同一 SQL 事件，不伪造额外查询。守卫和源码检查不变，不调用模型，不替代全链。

两套 Python 环境各 **326 项相关回归通过、0 失败、0 错误、0 跳过**；负责人公开只读预检各 **252/252** 完整结果精确相等与 **6/6** 零结果设置恢复检查通过，均保留生产 custom 计划行为。另 6/6 真实数据库 SQLAlchemy 事件契约检查证明计时字段可被实际事件观测并保留结果/调用方设置，没有将负责人检查用作工程性能成绩。全局 Ruff、464 文件格式、两文件 Mypy、PowerShell 5.1 完整解析和阶段路由通过；219 源码/配置及三个改动测试文件逐字节同源。本诊断改动未重跑全量单元。

[服务器诊断准备包](./2026-10-14-p3-lexical-native-evidence/server-preparation.zip)、[成员索引](./2026-10-14-p3-lexical-native-evidence/server-preparation-index.json)、[核验摘要](./2026-10-14-p3-lexical-native-evidence/server-preparation-audit.json)独立保留最终源码、两环境 XML/日志、实际事件预检和只读服务器元数据。首次环境检查漏设 runtime，读取旧公开库默认配置，已明确排除；原输出和拒绝理由保留。后续显式锁定 v4，并在读取元数据前核验数据库/角色/只读身份。v4 元数据是测量结束后的累计状态，不能据其累计临时文件或缓存命中计数认定某个正式请求的慢因，未改服务器设置、资源或迁移。

从自己的 PowerShell 启动工程身份下一轮，密码只在本机输入：

```powershell
runas /profile /user:WYH\fintrace-engineering "powershell.exe -NoProfile -NoExit -ExecutionPolicy RemoteSigned -File D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1 -Stage server -KeepSession"
```

已有工程窗口可直接运行 `& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage server -KeepSession`。本轮只定位成本；正式两路 50ms 与同版全链继续开放，不新增性能通过或阶段提交。

## 服务器区间工程诊断最终结果

工程身份 `WYH\fintrace-engineering`，目录 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-server-20261014-094215`。504/504 正式调用及 120/120 预热成功，84/84 有序候选/正文/分值一致；2,016 条正式 SQL 观测、252/252 服务器字段检查通过，219 文件同源、语料前后守卫通过。当前生产六组 50ms 均未通过。

| 轮次 | 空间 | 原生产完整 p95 ms | 诊断版完整 p95 ms | 诊断服务器区间 p95 ms | 逐调用未观测余量 p95 ms |
| --- | --- | --- | --- | --- | --- |
| 1 | narrative | 74.57309999995232 | 73.28329999995731 | 46.47 | 12.375900000107256 |
| 1 | table | 84.6976000000268 | 85.77549999995426 | 50.017 | 10.600200000010547 |
| 2 | narrative | 81.68860000000677 | 68.3761999998751 | 52.794 | 9.505999999845532 |
| 2 | table | 91.29910000001473 | 98.5705999999027 | 74.588 | 14.2320999998631 |
| 3 | narrative | 76.58080000010159 | 86.41800000009425 | 59.762 | 9.307300000030502 |
| 3 | table | 102.25900000000365 | 96.16170000003876 | 65.338 | 11.283499999982894 |

服务器观测区间已占明显成本，不能仅将剩余问题归因于客户端往返。诊断版与原生产的尾延迟有正负差异，本身不是零开销观测；不得倒签为原生产同次服务器区间，也不能把各阶段 p95 相加。继续检查同一批 84 输入的当前生产形状独立执行计划，定位扫描、评分、缓存读取与临时文件；不调整门槛或服务器配置。

[精确汇总](./2026-10-14-p3-lexical-native-evidence/server-summary.json)、[独立重算](./2026-10-14-p3-lexical-native-evidence/server-audit.json)、[原始数据](./2026-10-14-p3-lexical-native-evidence/server-results.zip)、[当时源码](./2026-10-14-p3-lexical-native-evidence/server-source.zip)保持独立封存。

## 全范围计划与 Table 过滤限定重测

负责人公开只读按同一批 84 输入逐一执行当前生产恢复/检索 SQL 的独立 EXPLAIN ANALYZE，84/84 计划完整；23/42 Narrative 计划扫描全局空间索引 `uq_chunks_table_id_chunk_type_row_idx`，其中扫描记录数为 9,087。84/84 计划未出现临时文件读写。Table 重输入在文档范围内匹配/评分约 3,400–3,600 切片，扫描/评分而非客户端语句条数仍需优化。[计划核验](./2026-10-14-p3-lexical-native-evidence/production-all-plan-audit.json)与准备包保留全部 84 计划和复跑代码。这些是负责人独立计划，不能倒签为工程计时请求的实际计划；登记 VM 的当前资源为 2 vCPU/4GiB，并未据此认定 CPU 饱和或改变资源。

本轮下一限定候选复用既有 `absorbed_or_filter`：在当前生产合并恢复调用中，只把 Table 的 `prepared_tsquery` 绑定值做集合等价分支吸收。评分绑定和全部其他参数保持原值，Narrative 原调用不变，生产函数仍负责 custom、恢复、零候选凭据、失败和候选适配。使用参数副本，不修改调用方字典。此前旧版本 Table 吸收对照收益不稳定而保留原过滤；本次是当前两 execute/合并恢复版本的独立复核，不改写以前拒绝结论。详见 [ADR-0044](../adr/0044-p3-table-filter-restored-comparison.md)。

额外独立计划比较覆盖两臂共 168 计划，顺序固定为生产后候选；其中 Narrative SQL 完全相同，也有显著耗时差异，明确不能据此证明 Table 性能改善。必须工程三轮逐输入轮转顺序，504 正式调用、120 预热，核验全部 84 有序结果；成功路径预期共 2,016 正式 SQL 事件。该诊断无模型，不替代正式全链。

两环境相关回归各 **357 通过、0 失败、0 错误、0 跳过**，公开只读预检各 **252/252** 完整有序候选/正文/分值精确相等，**6/6** 零候选设置恢复通过，保留生产 custom 行为；全局 Ruff、464 文件格式、两文件 Mypy、Windows PowerShell 5.1 完整解析与阶段路由通过；219 源码/配置及三个改动测试文件逐字节同源。本次实验未重跑全量单元，默认生产未替换。

[本候选准备包](./2026-10-14-p3-lexical-native-evidence/table-filter-preparation.zip)、[索引](./2026-10-14-p3-lexical-native-evidence/table-filter-preparation-index.json)、[核验](./2026-10-14-p3-lexical-native-evidence/table-filter-preparation-audit.json)保留两环境 XML/日志、预检代码及原始计划、最终源码；初始 Mypy 类型错误输出单独保留，最终修复后通过，未隐藏历史失败。

工程窗口命令：

```powershell
& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage table_filter -KeepSession
```

从自己的 PowerShell 启动真实工程身份：

```powershell
runas /profile /user:WYH\fintrace-engineering "powershell.exe -NoProfile -NoExit -ExecutionPolicy RemoteSigned -File D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1 -Stage table_filter -KeepSession"
```

本次尚无工程对照结果，不宣布性能通过、生产推广或阶段提交；全链 50ms/13s 和正式 P3 仍按原协议核验。

## Table 工程最终结果与生产接入

实际工程身份 `WYH\fintrace-engineering`，目录 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-table_filter-20261014-100641`。504/504 正式调用、120/120 预热成功，84/84 有序候选/正文/分值摘要一致，2,016 SQL 事件无错误，219 文件同源与前后语料守卫通过。计时生产版本为 `4d0904b602797884e1fc60d085542c4177d191719da185c982483f1aac53d7c9`，保留当时原始源码。

| 轮次 | 空间 | 接入前完整 p95 ms | Table 过滤候选完整 p95 ms | 结论 |
| --- | --- | --- | --- | --- |
| 1 | narrative | 74.26200000008976 | 70.29230000034659 | 改善，仍超 50ms |
| 1 | table | 79.59140000002662 | 77.64899999983754 | 改善，仍超 50ms |
| 2 | narrative | 67.72609999961787 | 66.46619999992254 | 改善，仍超 50ms |
| 2 | table | 83.50560000008045 | 70.10920000038823 | 改善，仍超 50ms |
| 3 | narrative | 90.10169999965001 | 85.29230000021926 | 改善，仍超 50ms |
| 3 | table | 113.31040000004577 | 80.61300000008487 | 改善，仍超 50ms |

改善 6/6，Table 本身 3/3 改善，候选 50ms 达标 0/6。Narrative 算法未改，配对调用的共享状态可能影响其耗时，不把 Narrative 的改善单独归因于过滤改动。按 ADR-0044 将 Table 等价过滤接入生产验证，未宣布 50ms 关闭。[精确汇总](./2026-10-14-p3-lexical-native-evidence/table-filter-summary.json)、[独立重算](./2026-10-14-p3-lexical-native-evidence/table-filter-audit.json)、[原始数据](./2026-10-14-p3-lexical-native-evidence/table-filter-results.zip)、[当时源码](./2026-10-14-p3-lexical-native-evidence/table-filter-source.zip)独立封存。

正式函数仅将两空间过滤统一为已核验的保守吸收，独立原始评分、范围、Top-K、同分序和恢复契约保持；去掉恢复 helper 不再需要的空间参数。为后续复跑保留接入前两 execute 控制实现，防止生产升级后两臂变成相同实现；该变化发生在本轮归档之后，不篡改当时计时函数。

新生产版本两环境各 **3,395 全量单元通过、0 失败、0 错误、0 跳过，108 integration 未执行**；全量中实际覆盖 **358 相关用例**。两解释器各 **252/252** 与接入前控制的有序结果精确相等及 **6/6** 零结果设置恢复通过。另从当前实际生产 execute 捕获真实过滤/评分绑定，在全部 **132,168** 范围行核验匹配差异 **0**，在 **83,139** 原匹配行核验原生分值差异 **0**，避免只证明实验参数。全局 Ruff、464 文件格式、三文件 Mypy、PowerShell 5.1 解析/路由通过，219 源码/配置及三个改动测试文件同源；第三方 Starlette 弃用提示保留。

当前应用候选摘要为 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。[生产质量包](./2026-10-14-p3-lexical-native-evidence/table-filter-production-quality.zip)、[索引](./2026-10-14-p3-lexical-native-evidence/table-filter-production-quality-index.json)、[核验](./2026-10-14-p3-lexical-native-evidence/table-filter-production-quality-audit.json)保存两环境全量 XML、当前生产全范围预检和最终源码。

下一步为接入后同版本真实模型、HTTP 原件的三轮全链，仍是每轮 120 请求、10 预热、并发 1、完整计时和失败分母；不将旧版本通过的 13s 或本轮隔离词法成绩拼接。工程窗口执行 `& 'D:\fintrace-engineering\scripts\p3_run_lexical_cost_probe.ps1' -Stage fullchain -KeepSession`。正式八项绑定和 P3 其他退出门仍开放，当前未新增阶段提交。

## 接入后同版全链最终结果与资源干扰核验

工程运行 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-fullchain-20261014-102547`，实际身份 `WYH\fintrace-engineering`，原件提供器 `http`；应用摘要 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`。三轮所有原始输出、评分、预热、日志和源码已独立重算、逐成员校验并封存。

| 轮次 | 正式请求 | 失败/降级 | Narrative p95 ms | Table p95 ms | 全链 p95 ms | 预算结论 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 120 | 0/1 | 89.06729999944218 | 89.64689999993425 | 73265.00000000032 | 50ms/13s 均未通过 |
| 2 | 120 | 0/0 | 84.7687000004953 | 86.49829999922076 | 51639.99999999942 | 50ms/13s 均未通过 |
| 3 | 120 | 0/0 | 81.50899999964167 | 80.3950999998051 | 16968.99999999914 | 50ms/13s 均未通过 |

360/360 请求执行完成、来源完整；0 请求失败、1 次重排超时降级，30/30 预热成功，432 次实际 HTTP 原件读取无错误。两路每轮各 84 调用，失败及缺失均为 0；50ms 0/6、13s 0/3。219 源码/配置逐字节同源，13 张业务表及原件存储前后守卫完全一致。正式八项绑定仍缺失，正式性能资格及 P3 验收为 false。

重排阶段三轮 p95 为 86865.11129999963/69295.70110000076/17226.700599998367 ms。降级请求重排耗时 149741.24279999977 ms，原因码 `rerank_timeout`；该请求两路词法为 22.950700000365032/22.154300000693183 ms。现有日志仅输出 `rerank_retry`，不能凭此确定网络异常或 HTTP 状态；也不能把上一版本 13s 通过成绩移用于本版本。

[独立核验](./2026-10-14-p3-lexical-native-evidence/fullchain-table-filter-audit.json)、[完整汇总](./2026-10-14-p3-lexical-native-evidence/fullchain-table-filter-summary.json)、[原始数据清单](./2026-10-14-p3-lexical-native-evidence/fullchain-table-filter-results-index.json)、[源码清单](./2026-10-14-p3-lexical-native-evidence/fullchain-table-filter-source-index.json)保留所有轮次。

全链归档后在唯一登记 VM `192.168.100.128` 只读核验资源：2 vCPU；公开 PostgreSQL 容器无 CPU/内存配额，停测采样 CPU 为 0%。发现其他服务 `nacos` 反复退出、自动启动，采样 Java 占 160% CPU、重启计数 246。该快照证明当前存在资源竞争，不能倒签为此前每个请求的 CPU 记录或认定全部历史性能问题均由此导致。

用户明确授权暂时停止 Nacos 后，实际执行 `docker stop --time 30 nacos`，退出 0；容器 `3a2bc23c4b76763163f88585e5a80f5ba61e4e8adc9ffe6eac7b86b36e28fa03` 状态 `exited`、重启计数 249、原 `always` 策略保持。停止后 9 个区间 CPU 空闲率 85%–100%。容器及数据保留，可 `docker start nacos` 恢复。当前只改变环境竞争，未改源码、数据库、模型配置或预算口径；需工程身份复测当前生产三轮词法，不能直接宣布 50ms 达标。

[资源与循环重启原始输出](./2026-10-14-p3-lexical-native-evidence/vm-nacos-resource-diagnosis-20261014.txt)、[授权停止及后续资源原始输出](./2026-10-14-p3-lexical-native-evidence/vm-nacos-stop-20261014.txt)。资源检查由负责人管理身份执行，未读取私有 Holdout 内容，不冒充工程性能结果。

## 排除 Nacos 竞争后的同版词法结果

实际工程身份 `WYH\fintrace-engineering`，运行 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-session-20261014-121130`；252/252 正式调用、60/60 预热成功、0 失败、84/84 输入三轮有序摘要一致，且与既有封存 Table 过滤候选 84/84 严格一致。1,008 SQL 事件无错误，219 源码/配置和前后语料守卫通过。应用摘要保持 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`，本轮无模型及向量调用。

| 轮次 | Narrative 完整 p95 ms | Table 完整 p95 ms | 50ms 隔离词法门 |
| --- | --- | --- | --- |
| 1 | 27.05210000021907 | 29.276699999172706 | 两路通过 |
| 2 | 28.957900000023074 | 28.557800000271527 | 两路通过 |
| 3 | 33.738300000550225 | 36.45230000074662 | 两路通过 |

三轮六组完整词法 50ms **6/6 通过**，计时包含事务隔离、共享快照导入、检索及会话退出。停止 Nacos 后当前生产具备该隔离预算能力；不同负载的旧全链不构成严格前后配对因果试验，不能将所有历史差异单独归因于 Nacos。下一步保持生产函数、参数和模型策略，复核真实模型/HTTP 原件的同版全链 50ms/13s，正式门仍开放。

[精确汇总](./2026-10-14-p3-lexical-native-evidence/nacos-session-summary.json)、[独立重算及跨历史结果核验](./2026-10-14-p3-lexical-native-evidence/nacos-session-audit.json)、[原始数据](./2026-10-14-p3-lexical-native-evidence/nacos-session-results.zip)、[当时源码](./2026-10-14-p3-lexical-native-evidence/nacos-session-source.zip)独立封存。Nacos 准备期间及结束后均为 exited、重启计数 249，结束后 StartedAt/FinishedAt 保持停止收据值。[准备期间资源](./2026-10-14-p3-lexical-native-evidence/vm-nacos-session-resource-20261014.txt)、[结束后状态](./2026-10-14-p3-lexical-native-evidence/vm-nacos-session-after-20261014.txt)为负责人管理身份资源记录，不替代工程计时。

全链工具此前将真实客户端 `fintrace.rerank` 重试日志退化为无字段的 `rerank_retry`，无法识别网络异常、HTTP 状态和次数。本次仅在 `scripts/p3_public_fullchain_perf.py` 增加有界重试元数据日志：时间、已知网络异常/HTTP 分类、次数和退避时间；不采集查询/正文/请求头/响应内容，未知原因显式标记，其他警告保持可见，退出恢复 logger。请求内容、候选数量、模型、超时、重试及排序策略保持。

最终两个解释器各 **39 项回归通过、0 失败/错误/跳过**；用真实 RerankClient 配合 HTTP MockTransport 核验 ReadTimeout/429/503 的重试原因、请求不变和结果不变，以及未知附加字段不泄漏、异常退出恢复和其他警告可见。全局 Ruff、464 文件格式检查、全链工具 Mypy 通过；219 文件及改动测试同源。此前生产两环境各 3,395 全量单元通过，当前应用文件逐字节保持，此次评测日志改动未重跑全量单元。初始导入排序/类型收窄检查问题已修正，质量包保留早期 XML、最终 XML 和实际质量门输出。

[本轮观测质量包](./2026-10-14-p3-lexical-native-evidence/fullchain-retry-quality.zip)、[索引](./2026-10-14-p3-lexical-native-evidence/fullchain-retry-quality-index.json)、[核验](./2026-10-14-p3-lexical-native-evidence/fullchain-retry-quality-audit.json)保存最终评测源码；应用候选摘要未变，评测器摘要将在下一轮 guard 中重新绑定。正式八项绑定与 P3 其他退出门继续开放，Nacos 维持授权的暂时停止，仍可 `docker start nacos` 恢复。

## 同版真实全链 50ms 最终达标与剩余 13s 门

运行 `D:/fintrace-engineering/backend/var/p3-lexical-cost-probe-fullchain-20261014-142515`，实际身份 `WYH\fintrace-engineering`。本轮由负责人依用户新授权直接向已登录的工程 PowerShell 会话提交命令：先验证 whoami、空闲提示符，再执行既有启动器；新注册记录和 guard 再次核验实际工程身份及自身受限 SSH helper。未复制工程或 root 私钥，未保存密码。

实际应用摘要 `3f8d732c597fad3e1438688b067d08b8fc79e823740137f6d2bca6a5adfb6720`，评测器摘要 `89f22f43f988652b73b5050c0c57d6806af9a6fd44b7f5522987a0da1d71817e`；219 源码/配置同源，模型配置和协议生效配置匹配，13 张业务表及原件存储前后守卫完全一致。360/360 请求完成且来源完整、0 失败、0 降级、30/30 预热成功、432 次实际 HTTP 原件读取无错误。两路每轮各 84 次调用，失败/缺失均为 0。所有原始结果独立重算并逐归档成员校验，未筛选轮次。

| 轮次 | Narrative p95 ms | Table p95 ms | 全链 p95 ms | 50ms | 13s |
| --- | --- | --- | --- | --- | --- |
| 1 | 44.61230000015348 | 44.35110000122222 | 14421.999999998661 | 两路通过 | 未通过 |
| 2 | 48.33659999712836 | 44.442499998694984 | 12936.99999999808 | 两路通过 | 通过 |
| 3 | 44.08069999772124 | 46.699800001078984 | 7765.999999999622 | 两路通过 | 通过 |

**公开同版全链两路词法 p95 50ms 为 6/6 通过**；最高 p95 为 48.33659999712836 ms。这是当前生产 SQL 与排除 Nacos 竞争的环境共同验证结果，不是每个调用或冷启动都小于 50ms。协议要求的预热原始数据全部保留；此前资源竞争版本的失败结果保持原样。

**全链 13s 为 2/3 通过，仍未关闭**；第一轮 14421.999999998661 ms 超限。重排 p95 三轮为 13829.56650000051/18140.40810000006/6551.751300001342 ms，嵌入最慢一次 61400.20569999979 ms，对应一条 embedding_retry；该日志仍无具体错误类别，不猜测网络或 HTTP 状态。重排未记录重试事件，不能把重排正常长尾叫作重试。各嵌套/并行阶段 p95 不相加。首次冷查询较慢的具体机制未在本轮独立证明，不能归因于并行原件处理：代码核验原件回查在检索链之后。

performance_gates_passed、formal_performance_qualified、formal_acceptance 均为 false；正式八项绑定、校准、P2 兼容、负例独立复核、Boundary 与 Holdout 仍开放。本阶段完成词法 50ms 修复与本版本完整验收测量，后续重点为全链剩余长尾；没有切换模型、减少候选、缓存响应、排除失败或更改计时/门槛。

[最终精确汇总](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-isolated-summary.json)、[独立核验](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-isolated-audit.json)、[所有原始请求/预热/日志清单](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-isolated-results-index.json)、[实际源码清单](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-isolated-source-index.json)。

Nacos 在运行前后均为 exited、重启计数 249，StartedAt/FinishedAt 保持停止收据值，原 always 策略保持。两段只读 VM 资源采样与前后状态、自动执行入口和实际控制台收据封存在[运维证据包](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-operations.zip)及[成员索引](./2026-10-14-p3-lexical-native-evidence/fullchain-nacos-operations-index.json)。第一版只读探针因 PowerShell 将 null 转为空字符串而意外提交空回车，未触发业务命令；已改显式 ProbeOnly 布尔量，最终探针 EventsWritten=0、空闲及工程身份验证通过，失败收据保持原样。工程会话自动执行入口仅借用现有登录会话，账号权限和 Linux helper 权限未扩展。

本轮 Nacos 停止属于用户授权的暂时运维措施；恢复命令 `docker start nacos`。恢复共享双核竞争后的 50ms 未在此证明，部署和复跑应记录相同资源边界。来源正确性与排序保持、生产质量和拒绝实验全部见本记录及相邻原始证据。

## 阶段提交质量与原始证据保护

工程 Python 3.11 当前版本全量单元 **3,401 通过、0 失败/错误/跳过，108 integration 未执行**；负责人 Python 3.13 的正常提交钩子完整 backend 快速单元检查通过。首次提交因一个测试文件和一份 ADR 的混合行尾被正常钩子修正而退出 1，未生成提交；已同步测试文件，不改写失败日志，随后重走正常钩子。

`.gitattributes` 与 `.pre-commit-config.yaml` 为两个新证据目录延续项目原始字节规则，仅排除自动尾空白/末尾换行/混合行尾三项改写；JSON、私钥、大小、冲突、离线锁、Ruff、格式和单元测试继续执行。暂存区 148 个证据文件逐一与工作区原始字节相等，ZIP/成员摘要也独立校验。[提交准备质量包](./2026-10-14-p3-lexical-native-evidence/phase50-commit-quality-preparation.zip)、[索引](./2026-10-14-p3-lexical-native-evidence/phase50-commit-quality-preparation-index.json)、[核验](./2026-10-14-p3-lexical-native-evidence/phase50-commit-quality-preparation-audit.json)保留完整 XML、原始日志和首次钩子失败；最终正常提交结果以 Git 记录为准。只提交本地阶段成果，13s 与正式 P3 仍开放。
