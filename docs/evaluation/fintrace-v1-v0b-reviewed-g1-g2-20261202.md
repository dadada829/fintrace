# FinTrace V0b G1／G2 非独立数值评测

2026-12-02（Asia/Shanghai）。评测使用 Codex 编写、项目负责人复核的 V0b v1 数值答案。结果归入工程验证，正式独立成绩另行签收。原答案 JSON、可读答案及签收文件的 SHA-256 已核对，文件保留原样。

## 同版原件与题目资格

24 份 PDF 的 SHA-256 均与签收答案和来源清单一致。逐页重查 11 份待证报告，未找到明确覆盖相应合并主表的新增人民币列报声明。伟星新材三年的 PDF 第 80、82、81 页分别有「财务附注中报表的单位为：人民币元」，其适用范围按附注处理。申通快递 2023 年 PDF 第 237 页人民币列示限定于外汇风险敞口。其余线索包括主表单位「元」、记账本位币及外币折算政策。补查引文、页号、原件哈希和逐项未验名单见 [币种补查回执](../../backend/var/v0b-reviewed-parallel-20261202/currency-review.json)。

| 题组 | 原计划 | 可计分 | 缺币种见证，未验 |
|---|---:|---:|---:|
| G1 基础 Fact | 480 | 260 | 220 |
| G2 基础直答 | 480 | 260 | 220 |
| G2 派生 | 192 | 104 | 88 |

G1 和 G2 基础组复用同一批 480 个参考原格。实际可计分的 260 道基础和 104 道派生题来自 5 家发行人的 13 份年报。48 道期初原格是派生输入见证，未单独计为题目。

## G1 首跑

24 份 PDF 全部通过正常摄取和事实生产路径，保存 PostgreSQL 中 2,298 条 Fact 及原件回查信息。260 道可计分题通过 **203**，摄取错误 **57**，技术失败 **0**。207 道找到活跃的完整身份 Fact，其中 203 道同时通过同报告及原格检查。资产负债表 101/130、利润表 69/78、现金流量表 33/52。

13 道期末现金余额均未通过。其中 12 道已存在同额、同主体、同口径、同币种的发生额 Fact，另 1 道确实缺 Fact。其中有 1 道的发生额 Fact 来自同发行人另一年度的比较列。其他指标中有 4 道存在同额、同期间的活跃 Fact，但来源是其他年度报告，缺目标报告原格。全部判定见 [G1 首跑](../../backend/var/v0b-reviewed-parallel-20261202/g1.json)。

## G2 首跑

在 G1 同库同候选，通过带单报告授权的真实 `POST /api/v1/answers` 执行 364 道主试题。基础直答 **193/260**，取证错误 **67**。派生 **0/104**，全部以 `unsupported_profile` 在受理层退出，未进入公式执行。基础直答 p95 为 394.00 ms，技术失败 0。已返回 11 道金额正确但期间类型错误的期末现金直答。另有 13 道「所有者权益合计（含少数股东权益）」请求被判为不支持的表达。

首跑自动登记了 53 组回退配对，复核后从分母排除 12 道已有错期型 Fact 的诊断请求，保留真实自然缺口 **41**。自适应检索开关两侧均 **0/41** 发布正确回退答案。203 对有合格 Fact 的对照中，两侧均有 193 道直答通过，开关零退化。620 次 HTTP 含首遍题、回退和直答对照的附加请求。模型账本 0 次。原始 HTTP 与首次评分保留，排除清单单独归档。[G2 首跑](../../backend/var/v0b-reviewed-parallel-20261202/g2.json) · [回退资格复核](../../backend/var/v0b-reviewed-parallel-20261202/fallback-adjudication.json) · [原始响应目录](../../backend/var/v0b-reviewed-parallel-20261202/http)

## 修复复跑

修复候选将现金流量表期末现金余额绑定到所选列的期末时点，保留现金流量净额的发生期间。A 股入口可以显式登记八项派生指标。毛利率以营业收入和营业成本为输入，派生数值交付带主体、口径、期间、公式和输入引用。问答识别「所有者权益合计（含少数股东权益）」。修复候选使用全新隔离库重摄取同一批 PDF，同时在成对回退登记时排除有错误期间类型的现存 Fact。

| 检查 | 实跑 | 通过 | 失败 | 缺证未验 |
|---|---:|---:|---:|---:|
| G1 基础 Fact | 260 | 214 | 46 摄取错误 | 220 |
| G2 基础直答 | 260 | 214 | 46 取证错误 | 220 |
| G2 派生 | 104 | 68 | 36 输入取证错误 | 88 |
| G2 原表回退 | 41 对 | 开 0／关 0 | 开 41／关 41 | 0 |

G1 期末现金由 0/13 提升到 11/13。资产负债表 101/130、利润表 69/78、现金流量表 44/52。G1 仍有 41 道真实缺 Fact，另外 5 道同额 Fact 来自其他年报的比较列。同一批基础题经 G2 直答得到相同的 214 道通过，p95 为 448.94 ms。派生题中，资产负债率 11/13、毛利率 9/13、营业利润率 9/13、合并净利率 9/13、ROE 5/13、ROA 4/13、流动比率 11/13、产权比率 10/13。36 道派生题因缺少合格或可唯一绑定的输入而退出，已交付的 68 道派生数值、期间、口径、公式输入及原格均通过。已观察到计算错误 0、技术失败 0。[G1 复跑](../../backend/var/v0b-reviewed-fixed-20261202/g1.json) · [G2 复跑](../../backend/var/v0b-reviewed-fixed-20261202/g2.json)

复跑的 41 个自然缺口与首跑复核后完全一致。开启侧 33 道因数值格不明确退出，8 道因评分未校准退出。两侧 214 道 Fact 直答对照全部通过，开关净增 0 个百分点。复跑共 619 次 HTTP，模型账本 0 次。两轮均在 G2 后回读完整 Fact 快照，逐行与 G1 一致。冻结题单、币种复核和配置 YAML 摘要一致。[复跑配对](../../backend/var/v0b-reviewed-fixed-20261202/fallback.json) · [首跑数据库回执](../../backend/var/v0b-reviewed-parallel-20261202/post-run-integrity.json) · [复跑数据库回执](../../backend/var/v0b-reviewed-fixed-20261202/post-run-integrity.json)

**优先修摄取的主表期间列和原格定位。** 申通快递 2024 年报有 18 道摄取失败，飞科电器三份年报合计 23 道，占复跑 46 道 G1 失败中的 41 道。落库诊断显示申通有期间列未识别及相邻列文字碎片，飞科有同类碎片、标签不完整和期间归属失败。ROE／ROA 另外依赖同报告可回查的期初余额，应与原格修复一起验证。原表回退另需消歧和匹配本候选的评分校准。[落库诊断](../../backend/var/v0b-reviewed-parallel-20261202/g1-focused-db-diagnostics.json)

复跑仍低于工程验收阈值。定向回归 468 项通过、7 项历史真件测试在该次定向命令中排除。兼容性回归也覆盖已有现金组成计算读取同一期间末日的时点 Fact。该兼容补丁位于本轮 G1／G2 不经过的规则和尽调快照路径，另行通过定向用例验证。

## 复现

以下命令从仓库根目录运行。使用已装 PostgreSQL 16、`vector` 和 `pg_jieba` 的 WSL 发行版。创建专用的本地评测服务器，迁移目标为 `20261201_2030_question_control`。首次评测前的串行启动保留了两份摄取回执，当时尚未产生评分。计分首跑的冻结目录为 `v0b-reviewed-parallel-20261202`。

```powershell
$pgDistro = 'FinTrace-M2-Supplement-20261130'
wsl -d $pgDistro -- sh scripts/fintrace_v0b_isolated_pg.sh 15547 v0b_reviewed_replay_first
wsl -d $pgDistro -- /usr/lib/postgresql/16/bin/createdb -h 127.0.0.1 -p 15547 -U postgres v0b_reviewed_replay_fixed

$rounds = @{
    v0b_reviewed_replay_first = 'v0b-reviewed-parallel-20261202'
    v0b_reviewed_replay_fixed = 'v0b-reviewed-fixed-20261202'
}
foreach ($round in $rounds.GetEnumerator()) {
    $frozenRun = "backend/var/$($round.Value)"
    $replayRun = "backend/var/$($round.Key)"
    New-Item -ItemType Directory -Path $replayRun -ErrorAction Stop | Out-Null
    Copy-Item -LiteralPath "$frozenRun/candidate" -Destination $replayRun -Recurse
    foreach ($file in 'manifest.json', 'questions.json', 'currency-review.json') {
        Copy-Item -LiteralPath "$frozenRun/$file" -Destination $replayRun
    }
    & backend/.venv/Scripts/python.exe -X utf8 "$replayRun/candidate/runner.py" $replayRun --run $round.Key
    if ($LASTEXITCODE -ne 0) { throw "Evaluation failed for $($round.Key)" }
}
```

冻结清单记录应用源码逐文件哈希、依赖、原件、题单、迁移和配置覆盖。两个计分批次使用仅本地监听的独立 PostgreSQL 库，G1 直接读取该批实际入库记录，G2 以 ASGI 方式进入真实授权 API。模型、向量化和重排客户端未装载，费用账本可复查。G3、G4 和生产配置未启动。[首跑冻结清单](../../backend/var/v0b-reviewed-parallel-20261202/manifest.json) · [复跑冻结清单](../../backend/var/v0b-reviewed-fixed-20261202/manifest.json)

## 主表布局修复复验

另起隔离库，用相同题单和 24 份同版年报完成实际摄取与 364 次授权问答。处理抽取网格外的原生期间表头、经列头证明的附注号，以及标题和币种印在上一页页尾的资产负债表。问答回读上一页标题和币种声明，并保持金额格页码与坐标。申通快递 2024 年和飞科电器三份年报的 80 道基础题全部通过 G1 与 G2，其中 41 道为本次恢复。上一候选已通过的题全部保持通过。[本轮冻结清单](../../backend/var/v0b-reviewed-layout-20261202/manifest.json) · [逐题差异](../../backend/var/v0b-reviewed-layout-20261202/delta-vs-period-fix.json)

| 检查 | 可计分 | 上一候选通过 | 本轮通过 | 失败 | 缺证未验 |
|---|---:|---:|---:|---:|---:|
| G1 基础 Fact | 260 | 214 | 255 | 5 | 220 |
| G2 基础直答 | 260 | 214 | 255 | 5 | 220 |
| G2 派生计算 | 104 | 68 | 86 | 18 | 88 |

G1 资产负债表 129/130、利润表 78/78、现金流量表 48/52。G2 基础直答 p95 为 379.40 ms。18 道派生失败均为输入取证不足，其中 17 道为 ROE／ROA，另有 1 道产权比率缺同报告权益输入。余下 5 道基础题的活跃 Fact 仍来自另一年报的比较列，涉及安井食品 2023 年现金流量表 4 道和欧普照明 2023 年权益合计 1 道。冻结快照的自然缺 Fact 题从 41 道降至 0 道，回退本轮标为未验。技术失败、观察到的计算错误及模型调用均为 0。G2 后回读验证 2,481 条事实与 G1 快照逐行一致。[G1 逐题回执](../../backend/var/v0b-reviewed-layout-20261202/g1.json) · [G2 逐题回执](../../backend/var/v0b-reviewed-layout-20261202/g2.json) · [数据库复核](../../backend/var/v0b-reviewed-layout-20261202/post-run-integrity.json)

PDF 抽取、期间、行守卫及原件回查相关定向测试 307 项通过，7 项历史真件测试排除。仓库同名京东方案例为纯文本，相关真实版面用例以本地存档的有效 PDF 运行，工作区夹具保持原样。[测试日志](../../backend/var/v0b-layout-expanded-tests.log)

复现本轮可沿用上一节方法，将冻结目录设为 `v0b-reviewed-layout-20261202`，将新建数据库及输出目录设为 `v0b_reviewed_replay_layout`。运行冻结目录中的 `candidate/runner.py`，使用同一份 `manifest.json`、`questions.json` 和 `currency-review.json`。

## ROE／ROA 期初余额定向复验

上一轮 17 道失败题的期初金额均在目标年报的合并资产负债表比较列。常规余额去重只保留了另一年度年报的同口径 Fact。有 3 道题的目标年报比较列金额与上一年度已入库的期末金额不同。摄取现在从同表同行、期间精确的年度比较列保存期初资产和权益事实。公式优先使用目标报告的期初事实，并在交付时回查净利润、期初余额及期末余额的三个原格。欧普照明 2023 年权益合计换行的等价行标签也已补齐。

新建隔离 PostgreSQL 复摄取 13 份具有可计分 ROE／ROA 题目的原年报。实际问答 **17/17** 原失败题通过，**9/9** 原通过题继续通过。ROE 从 5/13 提升到 13/13，ROA 从 4/13 提升到 13/13。另跑 260 道基础直答对照，通过 256 道，较上一轮增加欧普照明 2023 年权益合计 1 道，原通过题零退化。剩余 4 道基础题均为安井食品 2023 年现金流量表同报告原格缺失。本轮派生范围为 ROE／ROA 两项。286 次 HTTP，模型调用 0；问答后回读确认 1,596 条 Fact 与 G1 快照逐行一致。[逐题复核与期初原格](../../backend/var/v0b-reviewed-opening-20261202/opening-audit.json) · [G2 原始评分](../../backend/var/v0b-reviewed-opening-20261202/g2.json) · [冻结清单](../../backend/var/v0b-reviewed-opening-20261202/manifest.json)

定向回归 369 项通过，7 项历史真件测试排除。上一轮题单、币种复核、原件清单及签收摘要一致。旧数据通过正常重摄取产生本次新增的期初事实，现有数据库保持原样。复现时沿用上节的冻结目录复制方法，用 `v0b-reviewed-opening-20261202` 为来源，运行冻结的 `candidate/runner.py <新输出目录> --run v0b_reviewed_replay_opening --opening-balances-only`。[定向测试日志](../../backend/var/v0b-opening-tests.log)

## 2026-12-03 现金流修复与八项派生同候选复验

复用现金流修复候选重摄取得到的 13 份年报和同一 PostgreSQL 快照。补跑冻结的全部基础及派生题，通过真实授权接口执行 364 次问答。其余报告的未满足人民币见证题继续留在登记分母。复用入口会校验题单、语料及事实，并在缺少任何可计分报告时退出。

| 检查 | 可计分通过 | 币种待证 |
|---|---:|---:|
| G1 基础 Fact | 260/260 | 220 |
| G2 基础直答 | 260/260 | 220 |
| G2 八项派生 | 104/104，各项 13/13 | 88 |

与上一轮全指标主表布局评测逐题比较，恢复 5 道基础、18 道派生，原通过题退化 0。直答 p95 为 295.35 ms。模型调用 0，结束后只读对比确认 2,116 条 Fact 与摄取完成时逐行一致、语料摘要一致。本快照自然缺 Fact 题为 0，原表回退没有发生，历史 41 道原表回退结果保留。独立 G2 仍待封存和执行。[本次逐题结果](../../backend/var/v0b-reviewed-all-derived-20261203/g2.json) · [差异、摘要及数据库回执](../../backend/var/v0b-reviewed-all-derived-20261203/comparison-and-integrity.json)

复用时将本批冻结候选及三个 JSON 清单复制到新输出目录，执行冻结的 `candidate/runner.py <新输出目录> --run v0b_reviewed_g3_cashflow_fix --reuse backend/var/v0b-cashflow-repair-20261203`。摄取库来自现金流修复批次，问答复验沿用其业务源码，评测运行器哈希单独登记。[摄取回执](../../backend/var/v0b-cashflow-repair-20261203/ingestion.json) · [复验冻结清单](../../backend/var/v0b-reviewed-all-derived-20261203/manifest.json)
