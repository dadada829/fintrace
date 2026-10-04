# P2 金标准格式 v1

状态：v5核心首次完整正式验收通过，年度主表核心退出已关闭；已审批810条，4/20新未见报告，810 match、0 mismatch、0 no_data，官方442/446，严重错误0，运行硬门2/2，实际passed/退出0。见[最终结果](../reviews/2026-10-04-p2-core-v5-first-run.md)。历史失败及消费保留，季度/港股/附注扩展独立跟踪。

## 数据文件

`scripts/p2_gold_contract.py` 是格式唯一实现；[JSON Schema](p2-gold-v1.schema.json) 与
[审批 Schema](p2-gold-approval-v1.schema.json) 由逐字 golden 测试约束。
真实格式示例为 `backend/tests/fixtures/p2/p2-pilot-v1.json`。

manifest 固定版本、数据集名、用途、带时区冻结时间、文档和事实。文档记录原报告 ID、主体、市场、行业、
年度、文档级集合、是否已被生产解析器消费、来源类型、路径、原文 SHA256 和 URL。路径限仓库内相对 POSIX
路径，所有文件在运行前后验 hash；相同 hash 或相同市场/主体/年度/报告类型的原报告不能拆作多个文档。
HTML/PDF 两种文件格式仍属于同一原报告。已消费样本不能追认为未见 holdout。

每条事实填写完整身份：文档、指标、主体口径、期间类型、起止日期、单位、正整数倍率、币种，以及使用
十进制字符串表达的原格真值。金额真值保留格内值，实际金额为 `value × scale`。相同身份的等价来源并入
`sources`，不能增加分母。来源用零基表 ordinal/行/列；PDF 另须一基页码和四坐标 bbox。人工标签应直接
对照原报告；计算指标、未知指标、非有限数和缺失期间不进入直接事实 gold。

`source_unavailable` 只允许在冻结前填写明确理由；该条必须没有真值和来源。生产没有返回、服务断开、
解析失败等情形保持 `no_data` 或运行失败，不能由评测器临时改为排除。

`references` 当前支持归档 SEC companyfacts 和带明确币种/口径的新浪缓存，均须 URL 与字节 hash。
SEC 数据算官方第二来源；新浪只算辅助来源。季度、港股、附注，以及新的官方适配器须另建扩展/版本，
不得修改旧核心集分母或把辅助来源计入官方达标数。

## 人工确认与核心门

审批单独保存，填写整个 manifest 的 SHA256、审阅人、确认时间及实际确认依据；必须在冻结后、运行前确认。
修改任一标签、来源、可用性或集合都会使审批失效。工具核对绑定关系，审阅人仍须真实检查全部标签。
本会话 P1 的表结构确认不能作为 P2 的事实标签审批。

核心集须为 `purpose=core`、`dataset_id=p2-gold-v1`，SEC/A 股年报各 10 份，至少 3 行业、2 报告期，
每份至少 20 个可评分事实、合计至少 400，按原报告冻结至少 20% 未见 holdout。`pilot` 永远不能关闭 P2。

同时输出带分子的三个分母：返回项精确率 `match/(match+mismatch)` ≥99%，覆盖率
`(match+mismatch)/全部可评分 gold` ≥96%，全分母 exact `match/全部可评分 gold` ≥95%；SEC/A 股分别 ≥93%。
空分母不能通过。`no_data` 留在后两项分母。已排除条数和逐条理由仍公开。

阶段关闭另须同次候选通过来源完整性/严重错误零容忍、PDF 质量、官方双来源至少 100 条且 ≥99% 在容差内，
以及重跑/并发/冲突账目等硬门。格式校验、pilot 高分或旧探针单项通过均不能替代整体关闭。

## 迁移规则

`scripts/p2_migrate_gold_pilot.py --out <新文件>` 从既有 MSFT 源表合计行、茅台年报独立金标准值及已存
原格几何迁移示例，不使用待测解析输出制造真值，不覆盖已有文件，不创建人工审批，不更改旧标签。
旧样本均标为已消费的开发集。完整迁移输出和失败原文见本轮验收记录。

扩展候审集见 `backend/tests/fixtures/p2/p2-data-pilot-v2.json`；使用
`scripts/p2_validate_legacy_labels.py --out-dir <新目录>` 独立回读旧 A股标签的原页与新浪缓存。
原格数值和倍率分别验证，每股收益保留 per_share / 1；同一完整身份的等价来源合并。
输入字节摘要、逐项原页核对和仍缺少的核心门见
[数据续验记录](../reviews/2026-10-03-p2-data-label-acceptance.md)。该包不含人工审批或未见保留集。

核心报告成员已独立冻结为 `backend/tests/fixtures/p2/p2-core-roster-v1.json`，选样依据及下载前
原文基线保存在 `p2-core-selection-v1.json`。该 roster 只冻结原报告、字节和集合，不是含事实标签的
gold manifest，也不包含人工审批。使用 `scripts/p2_prepare_core_data.py --check-roster <roster>`
复验原文、成员绑定和下载时间顺序；实际准备与验证见
[核心报告准备记录](../reviews/2026-10-03-p2-core-data-preparation.md)。保留集在后续首次生产评测前继续封存，
事实标签只从原文独立建立；首次消费及之后的开发使用必须另行留痕，不能重新宣称未见。

完整核心候审包已保存为 `backend/tests/fixtures/p2/p2-gold-v1.json`：20 份年报、781 个唯一事实，
SEC/A 股各 10 份、至少每份 20 条，4 份未见保留报告。清单及输入 hash 见
[完整人工候审清单](../reviews/p2-core-labels-v1/human-review.md)，独立原格回读、官方参考归档、
真实标注失败与修复见[核心标签准备记录](../reviews/2026-10-03-p2-core-gold-annotation.md)。
该包目前没有人工审批；445 条 SEC 官方原始行核对属于参考准备，781 条事实原格核对属于数据核对，
均不是生产评测成绩。仅格式检查返回 `validated_only`、退出 2，保留集继续封存。

当前验收使用 `backend/tests/fixtures/p2/p2-gold-v1-revision-2.json`，仅更正三一两条
营业总收入的指标身份，保留旧包及全部金额、来源、集合和事实分母。
[完整修订清单](../reviews/p2-core-labels-v2/human-review.md)已获用户确认，
[审批](../reviews/p2-core-labels-v2/approval.json)绑定新包摘要；独立原格回读全部通过。
修订证明、原生行验证及人工确认依据见[修订记录](../reviews/2026-10-03-p2-core-label-revision.md)。
修订2仅检查格式时 readiness 为空，仍返回 `validated_only`，不能据此关闭 P2。

## 统一评测入口

2026-10-04 F-02 修正：上述 v1/v2/v3 的保留集字段均为冻结时的历史声明。
v3 的 4 份报告已经首次消费并参与修复；806/806 结果保留为固定集回归证据，
不能继续证明未见泛化。当前 P2 退出门仍需新的未见报告及同一候选完整验收。

入口固定读取 `p2-consumption-baseline-v1.json` 和 `p2-consumption-v1.json`，
按主体、年度、报告类型和原文 SHA256 核查实际消费。已提交的登记只允许追加；
缺失、损坏或锁占用时拒绝解析。没有可选的空历史路径或绕过未见门的参数。
正式核心运行先验证全部前置条件，再原子登记所有原报告；登记独立于业务数据库，
解析失败、事务回滚和中断不恢复未见资格。`--check-only` 只核查，不登记。
直接调用评测函数的 pilot 探针也会登记；核心函数缺少登记证明时拒绝执行。

`--mode acceptance` 是默认正式用途；保留报告已消费时在生产解析和数据库初始化前拒绝。
`--mode regression` 可以重跑既有数据，但结果最多为 `incomplete`，不能关闭 P2。
首次验收失败后用于调参的报告转为开发数据；下一次正式验收必须另冻未见报告。
新金标准仍须独立标注并经人工审批，消费历史不能代替审批。

v4 包为 `docs/reviews/p2-core-labels-v4/manifest.json`：805 条事实，644 条旧开发标签原样沿用，161 条保留事实已获绑定审批。
[首次正式验收](../reviews/2026-10-04-p2-core-v4-first-run.md)为771 match、0 mismatch、34 no_data；全部缺失属于青岛啤酒。
4份报告已消费，修复后只能作固定集回归，下一次正式验收须另冻未见报告。原候审说明及原格回读快照原样保留。

[青岛啤酒修复回归](../reviews/2026-10-04-p2-v4-extraction-repair.md)恢复34/34，原包与首跑失败成绩不变。PDF两种抽表坐标不一致时，仅可用冻结原文件SHA、同一物理页和各框唯一命中的同一原始数值单词证明等价；同金额、矩形相交或邻格不足为证。完整身份、金额和生产来源审计照常独立核验，错绑仍属严重错误。逐事实来源证明写入评测JSON的 `source_equivalence`。

[修复后完整固定集回归](../reviews/2026-10-04-p2-v4-full-regression.md)为805/805，SEC449/449、A股356/356，官方445/449；全部2172条返回事实来源错误0，20报告重放、账目及回滚一致，两项硬门通过。业务门通过，因无新的未见保留报告而保持 `incomplete`、退出2；不把旧保留子集161/161称作未见泛化成绩。

安装冻结的开发与 OCR 依赖，完成数据库迁移；按 manifest 归档原报告和参考缓存。这些原文在
`backend/var/`，未随 Git 分发。入口只读取已归档且 hash 一致的文件，不自动抓取或生成金标准。

```powershell
# 仓库根目录，Windows 默认项目虚拟环境
uv sync --project backend --frozen --extra dev --extra ocr
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py

# 只核对格式、冻结时间和输入 hash，不执行业务验收
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --check-only

# 已消费的v4核心包：只核对格式与当前消费状态，不执行业务验收
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v4/manifest.json --approval docs/reviews/p2-core-labels-v4/approval.json --check-only

# v4首跑失败后的固定集回归，不能关闭P2
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v4/manifest.json --approval docs/reviews/p2-core-labels-v4/approval.json --mode regression

# 已消费的 v3 完整核心集，只作固定集回归
backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v3/manifest.json --approval docs/reviews/p2-core-labels-v3/approval.json --mode regression
```

Linux/macOS 使用 `backend/.venv/bin/python`。已有独立环境则使用该环境的解释器；不能用系统 Python
替代项目依赖。默认 manifest 是待确认的双市场 pilot，默认输出位于 `backend/var/p2-eval/` 的唯一运行目录；
可用 `--out-dir <新目录>` 指定，已有目录拒绝覆盖。

每次完整运行依次执行生产解析、真实数据库摄取、事实流水线、查询与全量返回事实来源审计；
再重放同一输入并核对冲突缺口计数。事务最终回滚，公开运行前后行数。另执行人工确认的 PDF 网格
两通道探针和 `run_integration.py --require -- -k facts`，包括两条独立数据库事务的并发回归。
未执行、失败、超时或跳过的硬门不能通过。坐标接地探针使用独立原格建议，不调用线上 LLM；
本次配置的事实流水线也不启用 LLM，输出中明确记录该范围。

输出包含 `summary.json`、`details.json`、`cases.csv`、`report.md`。Markdown 只汇总最终精确指标、
必要版本与用途边界；完整依赖、命令、消费证明、逐事实结果、来源审计、真库重放与硬门原始输出
分别保存在 JSON/CSV。摘要中分子和分母均为整数，金额为十进制字符串。格式由逐字 golden 回归固定。

| 退出码 | 状态 | 含义 |
|---|---|---|
| 0 | `passed` | 人工确认核心集及所有业务、来源和运行硬门同时通过 |
| 2 | `incomplete` | 已执行指标/硬门通过，但核心样本、人工审批、holdout 或官方来源数量尚不满足关闭门 |
| 2 | `validated_only` | 仅验证输入契约，不构成业务验收 |
| 1 | `failed` | 指标、硬门、输入/代码一致性或运行失败；保存失败及已完成的部分结果 |

结果必须逐条覆盖冻结 case，不允许遗漏、重复、移动切片或将运行失败改成 `unscored`。
官方比对分母在抽取前由冻结参考中的同口径存在性决定，来源异值和查询未返回仍留在分母。
新浪不计入官方数量；同口径异值归来源冲突，不能在未核对原报告前自动归为重述。
本轮真实失败、修复与运行结果见 [代码验收记录](../reviews/2026-10-02-p2-code-acceptance.md)。
