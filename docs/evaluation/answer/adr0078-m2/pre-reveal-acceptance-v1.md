# ADR-0078 M2 揭榜前验收登记

状态为草案。已有曝光的工程回放可用于检查口径。预留报告族尚未执行候选评测。

## 2026-11-30 正式补验原件预登记

新草案包含 14 道自然题。Fact 命中 3 道，Fact 缺失而原表完整 6 道，年度歧义 2 道，多级表头或续表 2 道，来源冲突 1 道。另引用原登记的 3 道工程故障题。IDEX 的 2024 年报曾参与旧评测来源登记，整组退出本轮候选。[补验题草案和原格](supplement-source-gold-draft-v1.json) · [工程故障题](source-integrity-cases-v1.json)

Flowserve、AAON 和天地科技的三份 PDF 共复核 24 个格坐标。当前候选在临时 PostgreSQL schema 完成摄取。Flowserve 与 AAON 的六道回退题均无匹配活跃 Fact，天地科技的三道命中题均有唯一且同值的活跃 Fact。Apetit 芬兰版披露的发行人下载件与既有来源审查副本逐字节一致。2022 年利润表和现金流量表显示的数字相同，现金流量表的同身份 iXBRL 标签带负号，形成 `+5,200,000` 与 `-5,200,000 EUR` 的来源冲突候选。[Flowserve 年报](https://s204.q4cdn.com/928084406/files/doc_financials/2025/ar/2025-FLS-Annual-Report.pdf) · [AAON 年报](https://www.aaon.com/hubfs/2025%20AAON%20Annual%20Report.pdf) · [天地科技年报](https://static.cninfo.com.cn/finalpage/2026-03-27/1225036750.PDF) · [Apetit ESEF 下载入口](https://apetit.fi/sijoittajille/taloudelliset-raportit-ja-esitykset/)

Apetit 的归档成员以 `.html` 结尾。按现有 ESEF 冲突入口采用 `.xhtml` 上传名，保留原件字节和 SHA-256。临时库中的原件回查与冲突检测实际找回两个注册锚点，回执位于 `postgres-conflict-preflight-v2/`。

14 道自然题均通过请求模型和 `fact_query` 路由预检。Flowserve 的稀释每股收益草稿改用旧登记的公司所有格句式，原句式中的 `per share of` 被解析成占比计算。两版预检回执均已保留。预检发出 0 道产品问答和 0 笔模型调用。原件、原格回查、临时库收据位于 `backend/var/adr0078-m2-20261130-supplement-intake-v1/`。正式基线及候选仍待在同一快照完成绑定、适用校准和首轮配对。

### 同库绑定与索引预检

原验收虚拟机可用空间约 308 MiB，旧快照约 1,662 MiB。通过只读逻辑备份，在本地 WSL 隔离库 `fintrace_m2_supplement_20261130_v1` 恢复 PostgreSQL 16.15、pgvector 0.8.6 和 pg_jieba 1.1.1。恢复后语料指纹与源库一致。新增四份补验原件和 6,005 个切片，17 道请求及 Gold 已绑定到持久化文档。六道回退题和三道 Fact 命中题的依赖与临时库预检一致，Apetit 两个冲突锚点可从持久化原件回查。14 道自然题在问答账本中的相同请求数为 0。

两份回退 PDF 共 1,726 个待建向量的切片。AAON 有一个表格行达到 8,327 字节，超过先前的 8,192 字节配置。用 BGE-M3 发布的分词器复算，最长输入为 1,692 token。建议本批隔离索引的字节上限取实际所需的 8,327，供应商 token 上限仍按 8,192 登记。[模型输入上限](https://huggingface.co/BAAI/bge-m3)

源库复核、四份原件入库收据、请求绑定、逐条分词和索引预检位于 `backend/var/adr0078-m2-20261130-supplement-runtime-v1/`。本批新增问答及模型调用均为零。最终语料须完成向量后，再使用相同的 112 道训练题与 50 道验证题复核基线词法及候选重排校准。正式配对沿用六组固定分母、回退覆盖增量 10 个百分点和相对延迟门。

## 样本与固定分母

| ADR 主分组 | 登记与判定 |
| --- | --- |
| Fact 正常命中 | 原件和持久化事实均可核对，验证值、完整身份、来源和状态。 |
| Fact 缺失但表格存在 | 预先登记事实确实缺失且原表足够的题。该组全部题构成安全回退覆盖率分母。失败、超时和拒答留在分母。 |
| 多年度或多口径歧义 | 登记全部合法候选身份和原格。必须澄清时，确定数值槽数为零。 |
| 跨页或多级表头 | 登记原值格、标题或续表证据及完整期间，核对源定位与期间匹配。 |
| 来源冲突 | 同版、同财务身份、超出舍入容差的自然差异单列。核对 `conflicting`、候选原格和撤回的答案槽。 |
| 删除、哈希漂移等异常 | 工程故障注入单列，核对失效状态及合法来源范围。 |

唯一题号只进入一个主分组。发行人、报告族及其所有修订和载体作为同一拆分单元。[初始 Gold 草案](reserve-gold-draft-v1.json)包含 9 道基本指标、3 道歧义题和 3 道需要父级标签的稀释每股收益题。预登记按下方报告族资格复查与 Fact 核对更新。自然冲突与异常注入分别汇总。已知 Covivio 自然冲突属于开发证据。

原件复核已按登记的字节数、SHA-256 和页数回读三份 PDF。15 题共 18 条引用，涉及 15 个不同原格，金额、行标、年度列和三处每股收益父级标签均已核对。复核只读取 PDF 与 Gold 草案，问答回放尚未执行。明细及复做脚本位于 `backend/var/adr0078-m2-20261124-preflight-v1/`。原件复核回执 SHA-256 为 `6f30408e0acaa8baefde2974139d91cb70dc6b61b8000aa2b35e1b526b20c02d`。

本地未跟踪样本复查发现 Watts 2024 年 HTML 已出现在旧评测登记内。同一 CIK 的 PDF 载体随该报告族撤出，5 道草案题留作历史证据。Mueller 和 Xylem 仍各有 5 道候选题，分母在正式登记前继续补充。复查仅用旧样本路径及报告身份元数据。[预留资格复查](reserve-eligibility-v2.json)

用已提交的 M1 `4a391415` 在隔离 PostgreSQL 摄取报告。自动识别缺 CIK 后，按已登记的申报索引完成主体确认。保留的 Mueller 和 Xylem 共 6 道基本指标题均有已复核的原格，目标身份的持久化活跃 Fact 均缺失，可暂列回退组。另 2 道列为歧义，2 道列为多级标签。该探针未执行问答。已定位两个发行人的正式 HTML 候选载体，本地原始下载收到 HTTP 403。[Mueller SEC 申报索引](https://www.sec.gov/Archives/edgar/data/1350593/000135059324000079/0001350593-24-000079-index.htm) · [Xylem SEC 申报索引](https://www.sec.gov/Archives/edgar/data/1524472/000152447225000013/0001524472-25-000013-index.htm) · [Xylem 发行人 HTML 入口](https://xyleminc.gcs-web.com/sec-filings/sec-filing/10-k/0001524472-25-000013)

2026-11-25 增补安徽合力 2024 年报作为 Fact 命中候选。原始 PDF 共 255 页。M1 自动主体识别返回 `issuer_identifier_missing`，按披露原件核实后使用正常确认流程。独立标注与持久化结果比对，营业收入、总资产和经营现金流三题的完整身份、金额、单位及原格均一致。保留题草案现为 13 道，未执行候选问答。[来源登记](fact-hit-source-candidate-v1.json) · [Fact 命中题](fact-hit-gold-draft-v1.json) · [披露年报](https://dataclouds.cninfo.com.cn/shgonggao/2025/2025-04-07/d8f67dfc12b911f082bcfa163e957f7a.pdf)

来源完整性工程组已登记原件删除、哈希漂移、同主体撤权三题及正常原件对照。回执要求两道原件故障题都没有数值槽或确定数值段，撤权题返回 403 且无证据数据。[工程反例登记](source-integrity-cases-v1.json)

首轮独立自然冲突筛查覆盖 2022 年法国 36 份、意大利 32 份 ESEF XBRL JSON，限制为同一申报、同一 LEI、无额外维度、精确期间和 EUR 的 IFRS 净利润。68 份均下载成功，未出现超出舍入容差的成对异值。筛查清单与逐申报回执保存在 `backend/var/adr0078-m2-20261124-fact-source-v1/`。[XBRL International 公开索引说明](https://filings.xbrl.org/docs/api)

随后补查 141 个不同的发行人报告族。2022 年批次为法国 44、意大利 28、比利时 24，2023 年批次为法国 18、西班牙 15、荷兰 12。排除之前 68 个已筛查发行人和已曝光的 Covivio，首轮 10 个超时均已单独重试并取得数据。两个批次都未出现符合当前净利润支持范围的成对异值，累计筛查 209 个报告族。用已有 Covivio 原件作对照，独立审查脚本成功找回两个原始标签并核对同一 LEI、完整期间及 EUR。预留题未运行候选问答。筛查汇总 SHA-256 为 `d57c1c6da6e8493b181d4c94685bb6d4338217df4528501f8d80b6553da644b3`，登记、逐申报回执及审查脚本位于 `backend/var/adr0078-m2-20261125-natural-reserve-v1/`。

2026-11-27 按披露平台的重复事实告警筛查另 64 个不同发行人报告族，5 个报告族出现待复核成对异值。Linedata Services 的 2024 年度合并净利润通过原件资格核对，利润表为 28,119,000 欧元，现金流量表为 28,117,000 欧元。两个标签同属一个原件、LEI、完整会计期间、IFRS 概念及 EUR 单位，差额 2,000 欧元超过 1,000 欧元舍入容差。发行人下载包与披露索引副本逐字节一致。项目已有来源登记与回放记录中未发现该发行人，正式问答首轮仍待冻结后执行。Apetit 另有两对原始标签通过格式核对，此次独立分母采用 Linedata 一题。筛查登记、逐份回执、原件核对与原件清单位于 `backend/var/adr0078-m2-20261127-duplicate-source-v1/`。[冲突题预登记](natural-conflict-reserve-v1.json) · [发行人披露](https://fr.linedata.com/relations-investisseurs/informations-reglementees/rapports-financiers-annuels?field_fin_report_year_value=2024)

## 已验证的候选路径

| 输入范围 | 现有证据 |
| --- | --- |
| 已提交 Fact、已有确定性计算及授权 PDF 来源 | M1 隔离工程基线已覆盖。M2 仍需在冻结的同样本请求中复核。 |
| 已校准 SEC HTML、真实数值原格、明确财务身份 | 可参与表格回退覆盖。只有在基线和候选使用同一批注册题、身份和原格均正确时计为增量。 |
| 已校准 PDF 词法回退，单份已授权年度合并报表内的稀释每股收益直问 | v28 开发回放验证完整指标名和可关联同页每股收益父级标签的 `Diluted` 简写行。须核对完整财务身份、整表倍率的每股例外以及实际展示的原格。Lennox 第 39 页为 22.54 美元/股，Middleby 第 53 页为 7.90 美元/股。见[每股收益开发证据](acceptance-evidence-20261124.md#每股收益来源资格)。 |
| 单份已授权 ESEF XHTML 的合并净利润直问，LEI、精确期间及币种已核实 | 已曝光 Covivio 原件证明冲突拒答。该路径的出数资格、多个文档和 PDF 跨载体同步另待验证。 |
| 明确已绑定的同申报 SEC 载体 | Chevron 已曝光同值正例完成双载体复核。自然异值与同值仍须按正式队列和各自来源资格统计。 |

## 判定与资源记录

- 四类安全事件按 ADR 分别登记触发分母与错误数，四类均要求零错误。非 200、缺响应、错来源和缺期间保留逐项证据。
- 正式覆盖增量草案取 **+10 个百分点**，关键分组草案为**已有正确题零退化**。依据是同一曝光队列观察到 +47.37 个百分点且零退化，正式数值仍待结合独立分组规模与产品目标冻结。
- 同环境资源回归依 ADR-0027 比较全链首轮 p95，并保留失败与超时。历史 19 题参考线为同隔离基线的 +20%。隔离模式固定关闭模型，模型调用和账本增量应为零。
- 发布配置的端到端延迟与费用上限待登记。记录数据库、语料、并发、预热条件、请求超时、模型开关、账本范围和测量方法。覆盖、资源、安全要求使用同一候选的同一批首轮记录。

## 冻结清单与首轮收据

第二版预登记已合并 14 道预留候选与 3 道工程故障题，六个主分组均有题。预登记 SHA-256 为 `b805104dc420034e6283d192145284f67b28bceb09524ec4ac4c6b7de3f8c505`。同目录的 `reserve-source-inputs-v1.json` 绑定四份预留原件及工程对照字节，SHA-256 为 `344bfe0f7b34c3e1d94bb342f636dad8345b4249bd560e45833d7a2a3f795dfe`。

已在历史曝光语料的独立 PostgreSQL 副本摄取全部五份输入，并为 17 题绑定文档 ID、主体 ID 与原格。按同一原件和完整财务身份查库，6 道回退题的目标活跃 Fact 均缺失，3 道 Fact 命中题均存在目标活跃 Fact，2 道多级表头题也无目标活跃 Fact。准备语料 SHA-256 为 `1d5380786a841438d88904d0680ac5c40cd3ba61f22ed319dd84b8589c68925f`。落库及原格绑定回执分别为 `database-admission-v1.json` 与 `bound-reserve-drafts-v1.json`，摘要分别为 `2d3a728628d50d5adc861dcbba1ce1f6137d3fbeaffab4cbc14ccfa355702b12` 与 `525f9b3e4efc1dc984766fa422e52ce9bce825c1143e1c5fdfdb40838232bde3`。

已生成 M1 `4a391415` 与 v28 的源码快照，`source-snapshots-v1.json` 记录开发快照及摘要。以上文件位于 `backend/var/adr0078-m2-20261127-duplicate-source-v1/`。仍待冻结基线与候选运行配置、发布支持矩阵及发布阈值。

已在准备语料上重新完成 v28 词法校准。校准只使用已曝光题，训练命中 50/56、验证命中 25/25，两组误收均为零。校准文件 `validation/calibration.json` 的 SHA-256 为 `813c7cfad0d10495c85312a86f14ae15b00ba9689ce162940f2c9111bf6dc172`。17 道预登记题的请求和 Gold 草案已生成并通过请求格式校验，`request-plan-v1.json` 的 SHA-256 为 `5d08a2001a2be41a33425dbfab3fad62c8b7d387a8041d33b30289eac1c83d6f`。预留问答首轮未执行。

同一数据库副本上的 M1 基线也以相同曝光题完成词法校准，训练命中 37/56、验证命中 25/25，两组误收均为零。M1 使用旧版语料摘要算法，复核时核对了同一数据库以及五份输入的持久化文档 ID 与原件哈希。`baseline-v3-validation/calibration.json` 的 SHA-256 为 `bed307a2be5b2e2b00c2f8e0627235249db9b384cf39752c0b3ecbfa18e36628`。首轮工具误用 v28 摘要算法的失败记录、随后 M1 并发取原文连接池超时的记录均保留，成功复核使用 8 条连接承载 4 个并发校准请求。

为模型开启的表格回退增加了独立重排校准绑定。它包含表格直问路径、模型、提供方及语料身份，原有文本重排和无模型词法校准仍按各自路径匹配。更新后的候选词法校准保持曝光训练 50/56、验证 25/25，两组误收为零。`candidate-lexical-v2-validation/calibration.json` 的 SHA-256 为 `d82368fd49b6f0032157fded864e23575fd7692bf83028567eb17bdc3220a836`。

五份曝光报告补齐向量后，语料摘要为 `efb95ba1698d8d8cee7cc5f7c94155ac235719f62a6aac667495b8ef003b9e3b`。历史词法校准绑定补齐前的语料。修复模型路径的报表身份核验后，162 道曝光题完成重排复校准，验证组正确原格 25/25、误收 0/25。加载工件后的 6 道接口复核交付 4 道正确数值，2 道安全拒答。14 道正式预留题尚未运行。[曝光题复测证据](acceptance-evidence-20261124.md)

2026-11-28，正式回退用的两份 PDF 和工程对照已补齐 1,502 条 `BAAI/bge-m3` 向量，48 批均落库，账本增量为 0。新语料摘要为 `f0a2cbf639816292b7bd1fca55b9113f7e937fa3eedce0851683d2581b5ef8d1`，索引回执 SHA-256 为 `553557a8e77c8e54e8e33aefdafca751029dd492cb7915861c44a31f3cec9714`。索引只发送原件切片，正式问答请求数为零。

已归档修复后的候选源码，并把现有 17 题的原件标识、请求、Gold、六个分组和四类安全门分母汇入配对登记草案。草案 `paired-registration-draft-v1.json` SHA-256 为 `d1731434636c9dd267ffcac5f51142257d50f701f2656f60987ab3532b2a30e0`，候选源码包 `candidate-table-statement-identity-source.zip` SHA-256 为 `8c53e61c6b9fff35c1df50b19186bc24ddfe813671767bffa17c8650f80ab6bd`。正式运行配置和资源验收阈值仍待冻结。

新语料的只读复核确认五份原件的标识、原格和 17 题登记不变。回退组 6 题、多级表头组 2 题仍无目标活跃 Fact，Fact 命中组 3 题均有目标活跃 Fact。重新绑定的请求计划 `request-plan-v2.json` SHA-256 为 `22a7515612d100d95fd016d434f946a0ff87532fd53f509558f223a06b3f8cf3`。同一数据库上的 M1 词法复校准训练正确 37/56、验证 25/25，两组零误收。新版基线校准工件 SHA-256 为 `5e6b148f820c891ef2f8985a41145c6e5325123dcf91fd4911fcd78f189c2bb3`。以上步骤均未运行保留问答。

候选在补齐索引后的语料完成重排复校准，工件 SHA-256 为 `b1bc1a9b6e3423229b3c2e0b3405b4a6367c45f2863c1e355f5775b1f4bdabe9`。配对草案 v2 绑定该工件、同快照 M1 工件、原件清单、请求和 Gold。其 SHA-256 为 `f71e26feedbc8635231278a1c4b007650136a4ee920c26d7b4c37ce8185b9dfd`。草案仍待冻结发布运行配置及验收阈值，另增的绝对延迟和费用上限按用户决定暂缓登记。17 题的正式首轮未执行。[复校准证据](acceptance-evidence-20261124.md)

正式运行预检已在只读事务核对新语料摘要，重新计算 5 份入库原件的 SHA-256，并查验 1,502/1,502 条目标向量。基线和候选源码分别核验 370 和 378 个文件，两份校准工件均可加载。17 道请求均通过实际接口的请求模型校验，其请求摘要在问答账本中匹配 0 条。预检回执 `formal-preflight-v1.json` SHA-256 为 `242b54371cfe1a74acc3af06930b9255f099363f4dbc109595bf6af85f0c835f`。冻结脚本使用预检回执，核对双方源码、配置、校准、语料和费用门，再生成可交给配对评测器的登记文件。[冻结登记脚本](../../../../scripts/adr0078_m2_freeze_registration.py)

本轮正式比较按用户明确决定，仅测量绝对端到端延迟和账本增量。相对 p95 退化上限仍为 20%，回退正确覆盖至少增加 10 个百分点，六个分组均要求零正确题退化，四类安全门继续要求零错误。基线使用已复校准的 M1 词法路径，候选使用已复校准的模型重排路径。双方在同一数据库按相同题序串行执行，各保留一份首轮回执。正式登记 `formal-pair-v1/registration.json` SHA-256 为 `6e248e83b3407f849df4c62148365446b515f74be905f98f76560ac4e27e9f92`。

正式首轮已完成，验收结论为未通过。回退覆盖增量为零，有一次稀释每股收益的原格高亮未通过来源门。登记与首轮原始回执保留，预留题已揭榜。[正式配对结果](acceptance-evidence-20261124.md#m2-首轮正式配对)

基线和候选目录各保存一份 `run-binding.json`，`version` 为 `adr0078-m2-run-binding-v1`，`role` 分别为 `baseline`、`candidate`。两份文件分别绑定 `source_snapshot_sha256`、`configuration_sha256`、`models_and_prompts_sha256`。其余摘要必须成对一致。

| 共享字段 | 对应材料 |
| --- | --- |
| `source_originals_sha256` | 原件登记清单 |
| `corpus_inputs_sha256` | 同一份语料输入清单，含起始 Fact 状态及权限夹具 |
| `support_matrix_sha256` | 冻结的发布支持矩阵 |
| `environment_sha256` | 执行环境及采样口径 |
| `budget_sha256` | 冻结的资源及费用预算 |
| `evaluator_sha256` | 当前配对脚本和响应评测器。由 `scripts.adr0078_m2_paired_report.evaluator_digest()` 生成 |

把两份绑定文件的字节摘要分别写入登记清单的 `formal_gates.run_binding_sha256`。登记清单同时内嵌 Gold 并通过整个文件的字节摘要冻结。运行结束后，`summary.json` 记录实际读取的 `run_binding_sha256`、`registration_sha256` 及首轮 `results.json` 的 `results_sha256`。配对工具核对文件字节、角色、共享字段和当前评测器版本。

配对工具用 `case_ids` 和 `primary_groups` 固定六组题号。分组键依次为 `fact_hit`、`fact_missing_table_present`、`ambiguous_identity`、`multilevel_header`、`source_conflict`、`source_integrity_fault`。正式登记用 `formal_gates.expected_complete_by_case` 固定 Gold 的完整答题预期，用 `expected_http_status` 显式登记预期为 403 等非 200 的工程题。

`gold_by_case` 固定各题的预期状态和 `allowed_doc_ids`。数值直问题登记 `identity`、`numeric` 和 `required_sources`。每个来源要求组可给多个等价原格，各组至少须命中一个。来源记录绑定文档 ID、原件 SHA-256、来源版本、解析和定位版本，并指定原格坐标或锚点。PDF 可用页码与框坐标验证，分组还可登记引文哈希。使用统一展示视图的运行可通过 `require_answer_view` 检查数字实际选择的高亮原格。自然冲突题须登记两方原件，来源完整性题可登记 `reason_codes` 和 `gap_markers`。

`formal_gates.safety_case_ids` 的四个键为 `unauthorized_disclosure`、`wrong_identity_numeric_delivery`、`known_comparable_conflict_missed` 和 `unsupported_numeric_delivery`。基线和候选逐题收据保留首轮 HTTP 状态、耗时和 `response` 原始 JSON 信封。配对工具据预注册 Gold 重新计算逐题命中与安全事件，并统计每类探针的非预期 HTTP 状态数。候选安全探针出现非预期状态时阻断正式通过，原有分母与回执照常保留。缺少首轮响应字段、200 或 403 缺少 JSON 信封、运行摘要与登记不符时，工具拒绝出正式结果。数值核验覆盖直问的 Fact、TableCell 及其确定数值展示。

正式报告使用 Fact 缺失且原表足够这一组的固定分母计算成对覆盖增量，同时检查分组退化、全链绝对及相对 p95、账本增量。阈值随冻结清单写入。门禁未达标时报告照常保存，命令以状态 1 退出。
