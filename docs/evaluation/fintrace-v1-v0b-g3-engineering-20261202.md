# FinTrace V0b G3 零付费工程预检

2026-12-02。沿用 G1／G2 期初余额复验的隔离 PostgreSQL 快照。题单使用已经接触过的 5 家发行人、13 份同版年报，正式 G3 独立计分为 0 题。两轮各执行 53 次带授权的 `/api/v1/answers` 和 37 次本地 `/api/v1/retrieve` 诊断。每轮 8 道对照均通过，45 道 G3 能力题均未交付目标答案，技术失败和模型调用均为 0。G4 未启动。 [冻结题单](../../backend/var/v0b-g3-engineering-20261202/frozen-replay/questions.json) · [冻结清单](../../backend/var/v0b-g3-engineering-20261202/frozen-replay/manifest.json) · [复跑逐题判定](../../backend/var/v0b-g3-engineering-20261202/adjudicated-replay.json)

## 产品入口

| 题组 | 实跑 | 通过 | 工程结果 |
| --- | ---: | ---: | --- |
| 年度同比 | 24 | 0 | 24 道返回 `profile_comparison_pending` |
| 三年趋势 | 8 | 0 | 8 道返回 `unsupported_expression` |
| 数值与同报告披露 | 5 | 0 | 5 道被联合分析开关拦住，联合生成和核验未验 |
| 混合表达 | 6 | 0 | 6 道未解析出指标，模型分支未验 |
| R06 | 2 | 0 | 2 道返回政策未配置，触发、未触发、不可评估与边界判定未验 |
| 单年数值直答对照 | 5 | 5 | 合并营业收入的主体、期间、币种、金额及同版 PDF 原格均正确 |
| 拒答对照 | 3 | 3 | 母公司口径、美元换算和未授权报告均被拒绝 |

首跑判分器按 HTTP 400 匹配参数拒答，实际接口按契约返回 422。保留首跑原始响应和判分后，以同一候选及哈希一致的题单另存复跑，两轮每题的状态码、原因、文案一致。复跑后从原始回执离线重判 R06 的提示语，另存判定与回执哈希。两轮各保存 90 份 HTTP 回执。 [首跑回执](../../backend/var/v0b-g3-engineering-20261202/first/http) · [复跑回执](../../backend/var/v0b-g3-engineering-20261202/replay/http) · [离线重判](../../backend/var/v0b-g3-engineering-20261202/adjudicated-replay.json)

## 独立于产品问答的本地检索诊断

- **同比**。24 道均在同版合并利润表核对本期和比较期原格，以 `(本期 − 比较期) ÷ 比较期` 冻结预期值。实际入库 Fact 有 24 个本期原格吻合，24 个比较期身份均只能对应上一年度报告，目标报告比较列原格匹配 0 个。只授权目标年报时，24 次检索均返回 `missing_prior`。通策医疗 2024 年营业利润和归母净利润的 2023 年比较值分别为 711,888,173.67 元和 500,441,314.70 元，上一年报本期原格分别为 711,921,565.60 元和 500,474,706.63 元。两题按问句指定的 2024 年报比较列冻结预期。 [比较期 Fact 回执](../../backend/var/v0b-g3-engineering-20261202/replay/yoy-fact-checks.json)
- **趋势**。4 家发行人各取 2 个指标，冻结 3 年本期原格及年度顺序。8 次检索均要求澄清期间。通策医疗营业利润另标注 2024 年报比较值与上一年报本期值存在差异，需先确定趋势的可比性规则。
- **披露**。5 道均从授权目标报告检索到包含指定原句的同版、同页候选，只有词法检索且无适用校准，5 个证据包均判为 `insufficient`。题单固定确认时点、计量方法或适用条件等判据。产品级联合计划、需求覆盖和逐项核验尚未获得回执。

首个应修的问题是**同比比较期的同报告取证**。先固定两期证据必须满足的主体、合并口径、币种、单位、期间与报告版本约束，保留本期列和比较列的独立原格引用，再执行增长率计算。复验时覆盖两份报告金额一致、比较值有差异、证据不足和基期不可计算。三个能力面的独立题单仍需补未暴露的发行人、披露证据不足负例及配对消融题，按 G3 原定门槛冻结后再计分。 [G3 验收门槛](fintrace-v1-acceptance.md)

## 隔离与复现

`/answers` 经实际 ASGI 路由、文档授权、配置与分派。问答登记写入点接到内存回执，账本写入和配额执法未验。通用 `/retrieve` 仅在进程内使用题单限定的文档做诊断。运行未装载生成、重排和向量客户端。每轮校验只读连接、迁移版本、语料摘要及 1,596 条 Fact 的逐行一致性，问答账本维持 286 条、模型账本维持 0 条。候选源码和原件按哈希校验，签收和参考答案摘要一致。 [运行配置](../../backend/var/v0b-g3-engineering-20261202/replay/runtime.json) · [只读校验](../../backend/var/v0b-g3-engineering-20261202/replay/post-run-integrity.json)

在项目根目录运行以下 PowerShell 命令。命令使用同一隔离快照和新的输出目录。此前已存在该输出目录时，改用新目录名。

```powershell
$cluster = '/tmp/fintrace-v0b-reviewed.xuXqOvWN'
$distro = 'FinTrace-M2-Supplement-20261130'
$pg = '/usr/lib/postgresql/16/bin/pg_ctl'
$out = 'backend/var/v0b-g3-engineering-reproduction'
$python = 'backend/.venv/Scripts/python.exe'
$runner = 'scripts/fintrace_v0b_g3_precheck.py'
& $python -X utf8 $runner freeze "$out/frozen"
if ($LASTEXITCODE -ne 0) { throw 'Failed to freeze the question set' }
$expected = 'backend/var/v0b-g3-engineering-20261202/frozen-replay/questions.json'
if ((Get-FileHash "$out/frozen/questions.json").Hash -ne (Get-FileHash $expected).Hash) {
    throw 'Frozen question set differs from the evaluated set'
}
wsl -d $distro -- runuser -u postgres -- $pg -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    & $python -X utf8 $runner run "$out/frozen" "$out/http-run"
    if ($LASTEXITCODE -ne 0) { throw 'Engineering precheck failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- $pg -D $cluster -m fast -w stop
}
```

## 年度同比同报告取证修复

2026-12-03。摄取时为有精确期间、明确人民币及合并口径的年度主表保留同表同行的本期列和比较列输入，独立于普通 Fact 的去重顺序。`A_SHARE_V1` 在隔离配置显式启用后，只能用单份本期报告的正基期计算 `(本期 − 比较期) ÷ 比较期`。回答保留两列原格引用、当前期间和未预先舍入的 Decimal 结果，正文按两位小数展示。若基期非正数，证据明细写出原因。生产配置保持原样。

首跑修复候选已为 24 道题提交两期原格。21 道首跑的回复缺少当前期间与指标等身份字段，其余 3 道在通策医疗 2024 年报的宽表格中被原件回读拒绝。首跑结果已保留。复跑为金额框内唯一且完整的原生文字补充坐标校验，并把当前身份随同比结果交付。 [修复首跑逐题回执](../../backend/var/v0b-g3-yoy-20261202/annual-yoy-first/results.json)

复跑使用 13 份同版 PDF 新摄取到隔离库，全程 0 次模型调用。真实 `/api/v1/answers` 的 **24/24** 道同比通过，原格位置、输入金额、计算值、两位小数展示及主体期间均通过。通策医疗 2024 年营业利润同比 **−1.86%**，归母净利润同比 **0.20%**，两题分别使用本报告比较列的 711,888,173.67 元和 500,441,314.70 元。11 道对照全部通过，含 5 道直答、5 道范围拒答和 1 道真实负基期。35 次 G3 工程问答的技术失败为 0，问答前后 2,108 条 Fact 逐行一致。正式 G3 独立计分为 0。 [复跑逐题回执](../../backend/var/v0b-g3-yoy-final-20261202/annual-yoy/results.json) · [只读校验](../../backend/var/v0b-g3-yoy-final-20261202/annual-yoy/integrity.json)

同一候选的 G1 基础事实 256/260，G2 基础直答 256/260、ROE／ROA 26/26。与期初余额复验的逐题判定一致。4 道已知缺口均为安井食品 2023 年现金流量表。 [冻结候选](../../backend/var/v0b-g3-yoy-final-20261202/manifest.json) · [G1／G2 对照](../../backend/var/v0b-g3-yoy-final-20261202/summary.json)

摄取、同比路由、原件回查、问答和会话相关回归 626 项通过。Ruff 检查及相关模块的 mypy 检查通过。 [定向测试日志](../../backend/var/v0b-g3-yoy-final-20261202/pytest.log)

从上一轮的旧快照复制独立库，用正常上传入口重新摄取通策医疗 2024 年同版原件。原文档与主体标识一致，新生产版本写入 40 条年度输入事实。重复上传复用同一事实作业，事实无重复。 [旧数据回放](../../backend/var/v0b-g3-yoy-final-20261202/legacy-reupload.json)

复现时在有 PostgreSQL 16、`vector` 和 `pg_jieba` 的隔离 WSL 发行版启动一个空库。下列命令在项目根目录执行，假设现有隔离快照服务器占用的端口 15547 已释放。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$db = 'v0b_reviewed_g3_yoy_final'
$repo = (Get-Location).Path.Replace('\', '/')
$wslRepo = (wsl -d $distro -- wslpath -a $repo).Trim()
$out = 'backend/var/v0b-g3-yoy-reproduction'
$python = 'backend/.venv/Scripts/python.exe'
$server = wsl -d $distro -- sh "$wslRepo/scripts/fintrace_v0b_isolated_pg.sh" 15547 $db
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
$cluster = ($server | Where-Object { $_ -like 'cluster=*' }).Substring(8)
try {
    & $python -X utf8 scripts/fintrace_v0b_reviewed_eval.py $out
    if ($LASTEXITCODE -ne 0) { throw 'Failed to freeze the candidate' }
    & $python -X utf8 "$out/candidate/runner.py" $out --run $db --opening-balances-only
    if ($LASTEXITCODE -ne 0) { throw 'Failed to ingest and run the G1/G2 controls' }
    & $python -X utf8 scripts/fintrace_v0b_g3_yoy_eval.py $out "$out/annual-yoy" --database $db
    if ($LASTEXITCODE -ne 0) { throw 'Failed to run the annual YoY evaluation' }
} finally {
    wsl -d $distro -- runuser -u postgres -- /usr/lib/postgresql/16/bin/pg_ctl -D $cluster -m fast -w stop
}
```

## 连续年度趋势修复

2026-12-03。`A_SHARE_V1` 的隔离配置支持单发行人连续两至三年的基础指标趋势。每年仅使用该年授权年报的本期原格，逐对核对下一年报的比较列，保留本期与比较期的证据引用。三年数据可比时按年份展示金额并描述变化。期间超界、报告缺年、原格缺失和比较值不一致均有独立退出。生产开关默认为关闭。

复用同比修复的只读语料快照，真实问答入口共执行 **18 题**。冻结三年趋势题 **7 道交付趋势、1 道安全退出**。通策医疗 2023 年原报营业利润 711,921,565.60 元与 2024 年报列示的比较值 711,888,173.67 元不一致，回复不给跨年方向。其他 10 道对照全部通过，包括 1 道两年趋势、1 道安井食品真实缺原格、5 道范围拒答、1 道直答和 2 道同比回归。两道同比对照继续按目标年报比较列交付。技术失败和模型调用均为 0。2,108 条 Fact 和语料摘要前后一致。问答配额登记接到内存，正式 G3 独立计分为 0。 [冻结题单](../../backend/var/v0b-g3-trend-20261203-first/run/questions.json) · [逐题回执](../../backend/var/v0b-g3-trend-20261203-first/run/results.json) · [只读校验](../../backend/var/v0b-g3-trend-20261203-first/run/integrity.json)

趋势解析、年度方向、证据评价、答案呈现及会话解析的定向回归共 462 项通过，Ruff 与相关模块 mypy 检查通过。 [测试日志](../../backend/var/v0b-g3-trend-20261203-first/pytest.log) · [运行候选哈希](../../backend/var/v0b-g3-trend-20261203-first/run/manifest.json)

从项目根目录和本轮代码复现，沿用上一节建立的隔离快照，无需重新摄取。输出目录必须为新目录。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin/pg_ctl'
$source = 'backend/var/v0b-g3-yoy-final-20261202'
$out = 'backend/var/v0b-g3-trend-reproduction'
wsl -d $distro -- runuser -u postgres -- $pg -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_trend_eval.py $source $out
    if ($LASTEXITCODE -ne 0) { throw 'Annual trend replay failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- $pg -D $cluster -m fast -w stop
}
```

## 数值与同报告披露复验

2026-12-03。沿用 13 份同版年报与 G3 冻结题，增加缺计量方法、不同年份的商超收入确认政策两个负例，以及能在报告原件查到该政策的正对照。真实 `/api/v1/answers` 共执行 **16 次**。关闭模型的隔离配置下，8 次请求均受联合分析开关拦截。离线回放配置下，**5/5 道冻结正例及 1 道正对照均完成交付，2/2 道负例均安全退出**。 [冻结题单](../../backend/var/v0b-g3-disclosure-20261203-gaps/questions.json) · [逐题判定](../../backend/var/v0b-g3-disclosure-20261203-gaps/results.json)

- **缺一项披露**。欧普照明 2024 年报的电子商务收入确认时点可回查，会员等级的计量方法缺原文依据。响应明示缺计量方法，并保留逐项覆盖状态。 [缺项回执](../../backend/var/v0b-g3-disclosure-20261203-gaps/http/offline-disclosure_negative-missing_measurement_method.json)
- **跨报告证据**。安井食品 2023 年报把开票写入商超收入确认流程。2024 年报列出对账、结算后确认的表述。两份同获授权时，问题中的 2024 年数值仍将披露锚定到同一份 2024 年报，响应明示缺所问原文，2023 年单独提问的正对照成功。 [跨报告回执](../../backend/var/v0b-g3-disclosure-20261203-gaps/http/offline-disclosure_negative-comparative_report_only.json) · [来源年报正对照](../../backend/var/v0b-g3-disclosure-20261203-gaps/http/offline-disclosure_control-donor_2023.json)

修复了披露主题中的「销售收入」被误当作未登记数值指标的问题。PDF 复核处理中文折行空格，并在金额框碰到相邻行时用原始词中心复核金额。联合问答现在会在响应中列出未获支持的披露方面。首跑和中间诊断保留在各自目录。408 项定向测试通过。 [首跑回执](../../backend/var/v0b-g3-disclosure-20261203-first/results.json) · [原件回查诊断](../../backend/var/v0b-g3-disclosure-20261203-diag/results.json) · [定向测试](../../backend/var/v0b-g3-disclosure-20261203-gaps-pytest.log)

本轮实际执行授权、事实查询、同报告召回、PDF 原件核验、逐项覆盖协议和账本登记。重排、选段、生成和核验的供应商响应由进程内替身返回，检索充分性采用仅用于此回放的夹具阈值。28 笔模拟响应写入新建隔离库账本，实际外部模型调用和最终技术失败均为 0。语料和 2,108 条 Fact 逐行一致，来源模板库的问答及模型账本复核为 286 条和 0 条。真实模型效果、正式校准及独立 G3 仍未验。 [运行配置](../../backend/var/v0b-g3-disclosure-20261203-gaps/manifest.json) · [汇总](../../backend/var/v0b-g3-disclosure-20261203-gaps/summary.json) · [隔离账本](../../backend/var/v0b-g3-disclosure-20261203-gaps/integrity.json)

从项目根目录复现时，先从已验证的 G3 存量快照创建新的隔离库。输出目录与数据库名每次取新值。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$db = 'v0b_reviewed_g3_disclosure_repro'
$out = 'backend/var/v0b-g3-disclosure-reproduction'
wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_yoy_final $db
    if ($LASTEXITCODE -ne 0) { throw 'Could not clone the evaluation corpus' }
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_disclosure_eval.py $out --database $db
    if ($LASTEXITCODE -ne 0) { throw 'Disclosure replay failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -m fast -w stop
}
```

## 混合表达配对复验

2026-12-03。在同一候选、同版原件及当前快照上，通过实际 `/api/v1/answers` 配对执行 **16 道题、32 次请求**。两组只切换 `hybrid_intent_enabled`。6 道原冻结题覆盖两家发行人的经营活动现金流量净额、资产总计和负债合计。关闭时 6 道均无法解析，开启时 **6/6 道**正确交付合并口径的金额、期间和原格引用，响应将指标来源标为 `model_candidate`。3 道标准表述对照两组均通过且无供应商响应。 [冻结题单](../../backend/var/v0b-g3-hybrid-20261203-first/questions.json) · [逐题回执](../../backend/var/v0b-g3-hybrid-20261203-first/results.json)

7 道拒答对照在两组均安全退出。开启组拦住 3 种供应商响应中的错误指标、空建议和擅加年份字段。超范围年份、母公司口径、显式指标冲突及超出已登记表达的 4 道题在派发前退出。总共 9 笔模拟意图响应写入新建隔离库账本，实际外部模型调用和技术失败均为 0。2,108 条 Fact 与语料摘要前后一致，来源模板库仍为 286 条问答登记及 0 条模型登记。 [汇总](../../backend/var/v0b-g3-hybrid-20261203-first/summary.json) · [运行配置](../../backend/var/v0b-g3-hybrid-20261203-first/manifest.json) · [隔离账本](../../backend/var/v0b-g3-hybrid-20261203-first/integrity.json)

185 项定向测试通过。模拟响应验证接纳、拒绝和取证链路，真实模型的表达识别效果未验，正式 G3 独立计分为 0。 [定向测试](../../backend/var/v0b-g3-hybrid-20261203-pytest.log)

复现沿用上一节的隔离快照。下列命令使用新的数据库和输出目录。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$db = 'v0b_reviewed_g3_hybrid_repro'
$out = 'backend/var/v0b-g3-hybrid-reproduction'
wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_yoy_final $db
    if ($LASTEXITCODE -ne 0) { throw 'Could not clone the evaluation corpus' }
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_hybrid_eval.py $out --database $db
    if ($LASTEXITCODE -ne 0) { throw 'Hybrid replay failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -m fast -w stop
}
```

## R06 同版年报取证复验

2026-12-03。13 份年报各冻结一道 R06，覆盖 5 家发行人的 2022–2024 财年，沿用两道原冻结 R06 问句，并加入 3 道标准取数和 4 道范围及授权对照。逐份以同版 PDF 的合并利润表及合并现金流量表核对本期和上年比较列。候选规则在两个基期均为正时比较「营业收入增速 − 经营现金流净额增速」与 5 个百分点，严格大于才触发。候选阈值仍待独立业务签收，本轮正式 G3 计分为 0。 [冻结题单](../../backend/var/v0b-g3-r06-20261203-first/questions.json) · [最终配置与候选哈希](../../backend/var/v0b-g3-r06-20261203-final/manifest.json) · [参考输入哈希](../../backend/var/v0b-g3-r06-20261203-final/evaluation-inputs.json)

| 项目 | 原计划 | 首跑 | 最终复跑 |
| --- | ---: | --- | --- |
| R06 可计算题 | 12 | 0/12 通过，6 道缺合格输入，6 道使用通用 Fact | 12/12 通过，触发与未触发各 6 道 |
| R06 真实摄取缺口 | 1 | 1/1 安全退出，数值未验 | 1/1 安全退出，数值未验 |
| 标准取数对照 | 3 | 3/3 通过 | 3/3 通过 |
| 范围及授权对照 | 4 | 原回执判 1/4 通过，按接口合同核准为 2/4 | 4/4 通过 |

实际执行三轮，每轮 20 次 `/api/v1/answers` 请求，总计 60 次。首跑授权对照已正确返回 `403 PRODUCT_ACCESS_DENIED`，原评测脚本写错了预期错误码，首跑回执依原样保存。错年度和同时选两份报告两项经修复后返回 `same_report_required`。最终轮为 12 道规则题、7 道对照通过，加上 1 道规则数值未验且安全退出。最终轮摄取缺口 1 道，取证错误、计算错误和技术失败各 0 道。 [首跑原结果](../../backend/var/v0b-g3-r06-20261203-first/results.json) · [首跑授权回执](../../backend/var/v0b-g3-r06-20261203-first/http/020.json) · [中间复跑](../../backend/var/v0b-g3-r06-20261203-replay/summary.json) · [最终逐题结果](../../backend/var/v0b-g3-r06-20261203-final/results.json)

问答与对话路由共用同版输入规则。每个指标在同一合并报表行取两个不同的年度列，逐格验证已提交 Fact 的身份、币种、单位、金额、原版页码和坐标。通策医疗 2024 年报第 100 页的上年现金流比较列为 841,024,459.60 元，2023 年报第 85 页的当期列为 839,951,279.03 元。最终规则绑定 2024 年报中的比较列。安井食品 2023 年报第 98 页有本期和比较期的经营活动现金流量净额，但固定快照两项年度列 Fact 均未提交，接口以 `missing_input` 退出。这是本轮唯一未完成数值验证的题。 [通策医疗回执](../../backend/var/v0b-g3-r06-20261203-final/http/004.json) · [安井食品回执](../../backend/var/v0b-g3-r06-20261203-final/http/006.json)

214 项定向测试通过，其中 3 项合成用例验证两个循环小数增速相减时的 5 个百分点阈值下方、等值和上方。规则以精确分数比较阈值，倍率归一金额来自原格，输出的增速仍按 28 位 Decimal 展示。实跑覆盖 `/answers`，对话入口由定向测试覆盖。隔离 PostgreSQL 在只读事务中运行，问答账本登记被替换为内存记录，授权和检索仍走实际路由。2,108 条 Fact、286 条问答账本和语料摘要前后一致，外部模型调用为 0。 [定向测试](../../backend/var/v0b-g3-r06-20261203-final-pytest.log) · [隔离校验](../../backend/var/v0b-g3-r06-20261203-final/integrity.json)

从仓库根目录复现最终轮，使用保存的候选及题单。输出目录须尚不存在。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$env:PYTHONDONTWRITEBYTECODE = '1'
wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_r06_eval.py backend/var/v0b-g3-r06-reproduction `
        --candidate backend/var/v0b-g3-r06-20261203-final-candidate/candidate `
        --questions backend/var/v0b-g3-r06-20261203-first/questions.json
    if ($LASTEXITCODE -ne 0) { throw 'R06 replay failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -m fast -w stop
}
```

## 安井食品 2023 现金流表跨页修复

第 97 页末尾印有「合并现金流量表」，第 98 页表头声明 2023 年 1–12 月、单位元和币种人民币，并列出 2023、2022 两个年度。解析器在这几个原文信号一致时把页末标题绑定到下一页表格。下一页有自己的报表标题、列年度冲突或缺明确币种时，仍拒绝继承。新隔离库用 13 份同版 PDF 完整重摄取，共 2,116 条 Fact，较上轮增加 8 条。安井食品 2023 年度经营现金流本期 1,955,654,340.14 元，比较期 1,407,225,497.62 元，均已逐格回查到第 98 页同一行的两列。 [落库回执](../../backend/var/v0b-cashflow-repair-20261203/603345-2023-r06-committed-facts.json) · [重摄取清单](../../backend/var/v0b-cashflow-repair-20261203/manifest.json)

| 检查 | 结果 |
| --- | --- |
| G1 基础 Fact 原格 | 260/260 通过，恢复 4 道现金流题 |
| G2 基础直答 | 260/260 通过，恢复同 4 道题 |
| G2 派生 | 同候选、同快照的后续复验 104/104 通过 |
| R06 实际问答 | 13/13 通过，触发 6 道、未触发 7 道。7/7 对照通过 |

安井食品原未验题现可评估。收入增速为 15.29%，经营现金流净额增速为 38.97%，差值为 −23.68 个百分点，候选规则未触发。四道基础题之外的上一轮已通过题无退化。全题单仍有 220 道基础题和 88 道派生题因缺明确币种见证而未验。可计分范围内未发现真实缺 Fact 的基础题，原表回退未验。正式独立计分与外部模型调用均为 0。 [G1／G2 全题单结果](../../backend/var/v0b-reviewed-all-derived-20261203/summary.json) · [R06 原未验题回执](../../backend/var/v0b-cashflow-repair-20261203/r06-final/http/006.json) · [R06 最终逐题结果](../../backend/var/v0b-cashflow-repair-20261203/r06-final/results.json)

R06 第一轮 20 条回执均已保存。当时同一隔离库另一轮 G2 增写问答登记，完整性门未通过。待写入结束后重新跑全 20 条，2,116 条 Fact、650 条问答登记、语料摘要前后一致。定向测试首跑 255 项通过，旧的合成现金流断言遗漏年度列 Fact，在修复前候选也复现。补齐断言后复跑相关 3 项通过。mypy 与修复前候选均报告同样的 20 条既有诊断。 [并行写入回执](../../backend/var/v0b-cashflow-repair-20261203/r06/integrity.json) · [最终只读校验](../../backend/var/v0b-cashflow-repair-20261203/r06-final/integrity.json) · [定向测试复跑](../../backend/var/v0b-cashflow-603345-2023-diagnosis/pytest-recheck.log)

从仓库根目录对已重摄取的隔离库复跑 R06。输出目录须尚不存在。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$source = 'backend/var/v0b-cashflow-repair-20261203'
$env:PYTHONDONTWRITEBYTECODE = '1'
wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -l "$cluster/server.log" -o "-h 127.0.0.1 -p 15547 -k $cluster" -w start
if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated evaluation cluster' }
try {
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_r06_eval.py "$source/r06-reproduction" `
        --source $source --database v0b_reviewed_g3_cashflow_fix `
        --questions backend/var/v0b-g3-r06-20261203-first/questions.json --recheck-ingestion-gap
    if ($LASTEXITCODE -ne 0) { throw 'R06 replay failed' }
} finally {
    wsl -d $distro -- runuser -u postgres -- "$pg/pg_ctl" -D $cluster -m fast -w stop
}
```

## AR-M4／AR-M5 同题单开关工程配对

复用现金流修复后的 13 份原件快照和已归档的 8 道披露题。题单含 5 道原披露正例、1 道提供该原文的 2023 年报正对照、1 道缺明细粒度的计量方法负例、1 道错版本负例。每批固定授权、PDF、检索候选、排序、校准和本地替身。阶段上下文两侧关闭。AR-M4 只切换覆盖，AR-M5 两侧开启覆盖，只切换补证。每一对的请求、披露计划、通道候选、融合顺序、重排输入及水合顺序相同。最终两批每侧 8 次请求的检索健康均为 `degraded`，沿用本地模型替身和夹具重排阈值。

| 批次 | 题数／请求 | 关闭侧 | 开启侧 |
| --- | ---: | --- | --- |
| AR-M4 首跑 | 8／16 | 6 完整交付，2 安全退出 | 6 完整交付，2 安全退出，6 道正例未执行发布路径的原件复核 |
| AR-M4 修复复跑 | 8／16 | 6 完整交付，2 安全退出 | 6 完整交付，2 安全退出，6 道正例通过生成前与发布前复核 |
| AR-M5 | 8／16 | 6 完整交付，2 安全退出 | 6 完整交付，2 安全退出，8 道均为 `no_actionable_gap` |

首跑的旧评分器把关闭侧的两个通用缺口退出记为覆盖错误。原始响应均未发布披露或引用，本表据原响应登记安全退出。首跑也确认开启覆盖时，原件复核仍误依赖阶段上下文开关。修复后，覆盖路径独立核对同版 PDF、数值引用及选出的披露引用，发布前再核对实际使用的引用。负例未触发生成。两侧六个发布声明的实际引文均另用回执坐标回读，开启侧的必要方面和最终声明引用逐项对应。完整交付净增为 0，本轮确认了细粒度缺口反馈和原件复核。AR-M5 无初始池确实缺项、又能由同版邻页补足的已标注正例，本轮补证收益未验。

[AR-M4 首跑逐题](../../backend/var/v0b-g3-m4-coverage-first/results.json) · [AR-M4 复跑逐题及原件回查](../../backend/var/v0b-g3-m4-coverage-final/pair-audit.json) · [AR-M4 离线比较](../../backend/var/v0b-g3-m4-coverage-final/paired.json) · [AR-M5 逐题及补证出口](../../backend/var/v0b-g3-m5-gap-first/pair-audit.json) · [AR-M5 离线比较](../../backend/var/v0b-g3-m5-gap-first/paired.json)。各目录的 `http/` 保留原始授权 API 返回、替身请求与响应、检索诊断及原件复核结果。离线比较保留正式待评审状态。

最终两批共用应用与基础配置文件清单 SHA-256 `01bc967c8f144500c70a2e479891b7dc71a4668cb6b3eedac1c70c0ae2669b5d`，生效基础配置 SHA-256 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e`，语料 SHA-256 `928c29a1d063245b8fcaab39ac859ef8a815693b28075ff0cf95f6378a04a2b0`。逐侧开关和授权摘要在两批的 `ablation-manifest.json` 与 `off.json`／`on.json`。首跑候选清单摘要为 `fef77cc6929a600d4a280bbc25c44fb1e2543e926783201769fc6e0c682601d7`。与 G1/G2 候选相比，最终应用文件只有 `answer/execution.py` 和 `answer/service.py` 变化，改动位于联合披露路径。G1/G2 与 R06 沿用原有业务回执、同一摄取摘要，仍按各自候选登记。220 道基础及 88 道派生人民币待证项、自然 Fact 缺失回退资格保持原状。

每个独立克隆库的 2,116 条 Fact 和语料摘要前后一致。每批 56 个本地拟制响应入账，实际外部调用 0。只读复查源模板的 2,116 条 Fact、650 条问答登记、0 条模型调用和原摘要均一致。定向测试 165 项通过，另有 4 项独立 PostgreSQL 集成通过。[AR-M4 隔离回执](../../backend/var/v0b-g3-m4-coverage-final/integrity.json) · [AR-M5 隔离回执](../../backend/var/v0b-g3-m5-gap-first/integrity.json) · [源模板只读复核](../../backend/var/v0b-g3-m4-coverage-final/source-template-integrity.json)。

### 复现单开关配对

先按上一节启动已隔离的 PostgreSQL，再从源模板创建一个新库。重放同候选时，应用文件及基础配置须匹配上面的清单。另一个功能开关使用另一个新库及输出目录。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$db = 'v0b_reviewed_g3_disclosure_pairrepro'
$out = 'backend/var/v0b-g3-coverage-pair-repro'
wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_cashflow_fix $db
if ($LASTEXITCODE) { throw 'Could not clone the isolated evaluation database' }
& backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v0b_g3_disclosure_eval.py $out --database $db `
    --source backend/var/v0b-cashflow-repair-20261203 --ablation requirement_coverage_enabled
if ($LASTEXITCODE) { throw 'Pair failed' }
& backend/.venv/Scripts/python.exe -X utf8 backend/var/fintrace-v0b-coverage-pair-audit.py $out
if ($LASTEXITCODE) { throw 'Pair audit failed' }
& backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v1_rag_ablation.py --manifest "$out/ablation-manifest.json" `
    --off "$out/off.json" --on "$out/on.json" --off-receipts "$out/off-receipts" --on-receipts "$out/on-receipts" --output "$out/paired.json"
```

下一项需要能从初始候选中复现缺少必要方面、在同版 PDF 允许邻页找到合格见证的正例，须先冻结原句、原件 SHA-256、页框、所补方面和安全对照。正式独立验收还需独立 A／B 提交来源清单与 Gold 的位置、摘要、覆盖范围和签收记录，按题组附预期出口及分歧裁决。持久 Run 和 G5 仍依赖 ADR-0078 M3b。

### AR-M5 真原件邻页补证复验

申通快递 2024 年报第 155 页为起始定位页，第 156 页原文明确以客户取得相关商品或服务控制权作为收入确认见证。未限制本地排序的配对，两侧均直接召回并交付 1/1，两个旧负例各 2/2 安全退出。[自然排序逐题回执](../../backend/var/v0b-g3-m5-neighbor-natural/results.json)

用同版 PDF 固定本地重排结果，使首轮仅有第 155 页相关候选而缺少第 156 页见证。修复前两侧均 0/1 交付。原因是系统将无形资产「资本化时点」的字样误作收入确认线索，阻断补证。收紧确认时点线索后，在相同重排输入、输出及水合候选下，关闭侧 0/1 并安全退出，开启侧 1/1。唯一补证动作从第 155 页定位，第 156 页原文补足 `R01.recognition_timing`。发布声明实际引用新增原文，生成前及发布前回查均通过。错版和缺计量粒度两道负例在两侧各 2/2 安全退出。修复轮 3 题、6 请求、14 笔本地替身账本，外部调用 0，2,116 条 Fact 和语料摘要不变。74 项定向回归通过。

磁盘空间不足时将受控回执归档于 `D:/FinTrace-ADR0080/`。修复前为 `heading-materialized`，修复后为 `heading-fixed`，其中 `http/` 保存逐题响应，`pair-verification.json` 保存原格、排序绑定和完整性复核。候选摘要 `1c38e0275b669994d927d2c9ebbbbc57ab4199455e82bf49ffeb5c840e7c4422`，生效配置摘要 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e`。复现沿用上一节的独立克隆库命令，执行披露 runner 时追加 `--ablation gap_retrieval_enabled --candidate D:/FinTrace-ADR0080/heading-fixed/candidate --questions D:/FinTrace-ADR0080/heading-fixed/questions.json`，使用新的输出目录。

该正例使用真实 PDF 和控制排序，证明邻页补证可补足并发布。自然排序的补证增益及独立 G3 仍需预登记的真实缺项样本与签收。

### AR-M5 未限排披露题筛查与选段修复

从已摄取年报逐题核对原文、页框与原件 SHA-256 后冻结 8 道新披露题，并沿用 2 道负例。在既有授权路由、本地顺序重排替身和夹具阈值下配对补证开关，两侧均交付 6/8，负例各 2/2 安全退出。首轮 20 个请求，开启侧完成检索的 9 道题均为 `no_actionable_gap`，另 1 道在披露解析处退出。

两道未交付题分别定位到解析和选段。飞科电器计量题中的「相对比例」被误识别成「对比」诊断指令。修复后正确进入披露链路，原样照录含「两项」的声明仍触发既有数值保护。随后换用有同一完整原文支撑的定性表述，两侧均交付。申通快递的计量原文已在第 157 页召回并水合，但原有用于变动归因的关键词过滤将该段排除在选段输入之外。结构化披露现在仅在确有归因要求时启用这层过滤，其他方面保留原候选用于选择。

最终在新的隔离克隆上重跑两道受影响题及两道安全对照，共 8 个 API 请求。每对请求、候选、排序、校准相同。两侧各交付 2/2 道正例、各安全退出 2/2 道负例，发布引用均通过原件复核。开启侧 4/4 为 `no_actionable_gap`。这是解析与选段修复，当前没有自然补证收益样本。134 项定向测试通过，外部调用 0。源模板只读复查确认 2,116 条 Fact、650 条问答及 0 条模型调用保持一致。

首跑、解析复跑、定性声明验证、选段首轮及最终复跑共 44 次 API 请求，依次保存在 `D:/FinTrace-ADR0080/m5-natural-screen`、`m5-natural-parser-retest`、`m5-natural-parser-grounded`、`m5-natural-selector-retest`、`m5-natural-selector-final`。选段首轮的本地重排未成功记录保留，最终复跑改用全新隔离克隆。最终候选清单摘要 `8730de444b32e3bce5912251db7242961290c8521b89473d7c798173dff79b47`，生效配置摘要 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e`。依上一节方式启动隔离库并使用同名新克隆，可从仓库根执行 `backend/.venv/Scripts/python.exe -X utf8 D:/FinTrace-ADR0080/natural-selector-final.py` 重放，脚本输出带路径和摘要可验证的归档记录。

### AR-M5 历史年报未限排筛查及复跑（2026-12-03）

在原隔离快照中预先核对 2022、2023 年原件、页框及人民币合并收入原格，冻结 13 道新正例，分别覆盖收入政策和租赁、补助、合同资产、存货附注，并沿用错报告与缺必要方面这两道安全对照。通过授权 `/api/v1/answers` 实跑三批，使用本地顺序重排替身和夹具校准。每对只切换 `gap_retrieval_enabled`。成对请求、报告身份、计划、检索通道、排序及水合诊断一致。合同资产首跑在解析阶段退出，两侧均未发起披露检索。

| 批次 | 题数／请求 | 关闭侧 | 开启侧 | 本批开启侧邻页动作 | 关闭／开启 p95 |
| --- | ---: | --- | --- | ---: | ---: |
| 历史收入政策首跑 | 10／20 | 8 完整、2 安全退出 | 8 完整、2 安全退出 | 1 | 9,681／14,519 ms |
| 时点修复复跑与新附注题首跑 | 8／16 | 5 完整、2 安全退出、1 解析退出 | 5 完整、2 安全退出、1 解析退出 | 0 | 14,154／13,504 ms |
| 适用条件解析修复复跑 | 3／6 | 1 完整、2 安全退出 | 1 完整、2 安全退出 | 0 | 6,340／5,093 ms |

飞科电器 2023 年报第 95 页的买断销售原文已在初始选段中。旧线索漏认「签收后确认收入」，从第 95 页发起一次回查并返回两个候选，最终引用仍来自初始池，诊断为 `no_verified_progress`。时点规则按验收、签收或实际交付到收入确认的措辞识别。飞科原题复跑双侧完整，开启侧无需回查。欧普照明 2023 年报合同资产题中，指标别名曾使「适用条件是什么」进入 Fact 路由。在政策问句中补齐适用条件与范围的识别后，同题双侧均在第 103 页取到完整见证。显式金额和对比问句仍走各自路由。两项修复各有针对性回归，最终定向测试 223 项通过。

42 次授权请求、136 次本地替身入账、0 次外部付费调用、0 次 HTTP 技术失败。每批独立克隆的 2,116 条 Fact 与语料摘要前后一致。源模板的 2,116 条 Fact、650 条问答登记和 0 笔模型调用通过批次前后只读校验。逐题审计对发布声明的实际引用再回读原件。候选清单 SHA-256 依次为 `8730de444b32e3bce5912251db7242961290c8521b89473d7c798173dff79b47`、`a38674dc84290f49c4102eb1849336c18718bf198a4fa9cc453a173026f0955c`、`f78a0fa486695cce18e68e9ef34b84c97c40b341f6cdcd1eda232867f9a5dd02`。三批共用生效基础配置摘要 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e` 和语料摘要 `928c29a1d063245b8fcaab39ac859ef8a815693b28075ff0cf95f6378a04a2b0`。第一处候选差异仅为时点线索，第二处仅为意图分类。各批分别记账。

[历史收入政策首跑逐题](../../backend/var/v0b-g3-m5-historical-first-20261203/pair-audit.json) · [附注首跑与时点复跑逐题](../../backend/var/v0b-g3-m5-appendix-final-20261203/pair-audit.json) · [适用条件最终复跑逐题](../../backend/var/v0b-g3-m5-applicability-retest-20261203/pair-audit.json) · [最终离线比较](../../backend/var/v0b-g3-m5-applicability-retest-20261203/paired.json) · [源模板只读校验](../../backend/var/v0b-g3-m5-applicability-retest-20261203/source-template-integrity.json) · [定向测试](../../backend/var/v0b-g3-m5-appendix-final-20261203/targeted-tests.xml)。每个目录的 `http/` 保存原始首遍回执，`manifest.json`、`ablation-manifest.json` 和 `integrity.json` 绑定题单、候选、开关、授权与快照。

复现时按上节方式确认隔离集群已启动。从同一源模板为每个批次创建单独的新库，使用尚不存在的输出目录。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$env:PYTHONDONTWRITEBYTECODE = '1'
$batches = @('historical-first', 'appendix-final', 'applicability-retest')
foreach ($batch in $batches) {
    $archive = "backend/var/v0b-g3-m5-${batch}-20261203"
    $tag = $batch.Replace('-', '')
    $db = "v0b_reviewed_g3_disclosure_repro$tag"
    $out = "${archive}-reproduction"
    wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_cashflow_fix $db
    if ($LASTEXITCODE) { throw 'Could not clone the isolated evaluation database' }
    & backend/.venv/Scripts/python.exe -X utf8 "$archive/replay.py" $out $db
    if ($LASTEXITCODE) { throw 'AR-M5 replay failed' }
    $candidate = "$archive/candidate"
    if ($batch -eq 'historical-first') { $candidate = 'D:/FinTrace-ADR0080/natural-selector-candidate' }
    & backend/.venv/Scripts/python.exe -X utf8 backend/var/v0b-g3-m5-appendix-final-20261203/audit.py $out $candidate
    if ($LASTEXITCODE) { throw 'AR-M5 receipt audit failed' }
    & backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v1_rag_ablation.py --manifest "$out/ablation-manifest.json" `
        --off "$out/off.json" --on "$out/on.json" --off-receipts "$out/off-receipts" --on-receipts "$out/on-receipts" --output "$out/paired.json"
    if ($LASTEXITCODE) { throw 'AR-M5 ablation comparison failed' }
}
```

自然顺序下仍缺「首轮候选无合格见证、同报告定位页及前后一页的窗口内有合格原文、开启侧实际发布新增见证」的样本，正式 G3 补证受益组分母为 0。正式 G1／G2／G3 继续等待来源与独立 Gold 签收及必要的资源授权。当前合格快照中无自然 Fact 缺口，原表回退待验。220 道基础题和 88 道派生题仍缺明确人民币列报见证。持久 Run 与 G5 继续依赖 ADR-0078 M3b 的产品与恢复前置条件。

### AR-M5 自然缺项及邻页补证（2026-12-03）

冻结 10 道新正例，覆盖跨页收入政策、租赁、职工福利、合同成本及研发资本化条件，并复用错报告和缺粒度两个安全对照。逐项封存 PDF 摘要、页框、全部必要方面与原文。仍用授权 `/api/v1/answers`、隔离 PostgreSQL、按融合顺序返回的本地重排替身和夹具校准。拆分见证替身为每一个必要方面核对对应原文，多段要求须齐备。首轮候选的见证存留、页码及通用线索在选段前旁路记录。开关两侧固定初始候选、排序、授权和校准。

| 批次 | 题数／请求 | 补证关闭 | 补证开启 | 开启侧补证动作 | 关闭／开启 p95 |
| --- | ---: | --- | --- | ---: | ---: |
| 分页见证首跑 | 8／16 | 5 完整、2 安全退出、1 发布保护退出 | 5 完整、2 安全退出、1 发布保护退出 | 0 | 8,647／9,676 ms |
| 附注续页首跑 | 7／14 | 3 完整、2 安全退出、2 正例未交付 | 3 完整、2 安全退出、2 正例未交付 | 0 | 5,858／5,425 ms |
| 修复后受影响题及对照复跑 | 5／10 | 2 完整、2 安全退出、1 正例缺项 | 3 完整、2 安全退出 | 1 | 4,399／4,386 ms |

欧普照明 2024 年报的租赁认定与负债计量联合题中，首轮找到了第 113 页的折现率原文。第 112 页的认定条件未进入任一初始候选，排位第一的第 70 页仅列示租赁负债金额。其他附注的通用适用条件线索使旧规则判为无需补证。修复后，明确询问某类认定条件的题用该类别的条件原文判断覆盖，并从命中该类别的叙述片段定位。识别跨 PDF 文本块的同句时仅连接同页相邻对齐的原文行。复跑保持融合和重排顺序，关闭侧继续安全退出，开启侧从第 113 页出发读取第 112 页，新增一个片段。最终声明实际引用新增的第 112 页认定条件和原来的第 113 页折现率说明，两个方面均回查原件通过。仅纳入一次补证，`R01.applicability` 记录为 `verified_progress`。该题按真实原件和未限制的本地顺序计工程收益，关闭 0/1、开启 1/1。

通策医疗 2024 年报的合同取得成本原文两侧均已召回。第 131 页的中文闭引号和括号之间有抽取版式空格差异，导致旧回查拒绝发布。收窄等价比较中的该类空格处理后，两侧均通过原件核对。另有一道时段履约题的首跑替身措辞被数值保护拦截。保留首跑后改用等义的定性措辞，两侧均交付，产品数值保护继续生效。

共 40 个授权请求、124 笔本地替身账本、0 个外部付费调用、0 个 HTTP 技术失败。三个克隆库的 2,116 条 Fact 和语料摘要前后一致。源模板只读复核为 2,116 条 Fact、650 条问答登记、0 笔模型调用。81 项定向测试通过。两个首跑候选摘要为 `f78a0fa486695cce18e68e9ef34b84c97c40b341f6cdcd1eda232867f9a5dd02`，复跑为 `1eda680f3d92946295a17aad979641378a6fcdbf4e020b9e317315b0f96f322c`。生效基础配置摘要 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e`，语料摘要 `928c29a1d063245b8fcaab39ac859ef8a815693b28075ff0cf95f6378a04a2b0`。

[分页见证首跑](../../backend/var/v0b-g3-m5-cross-aspect-first-20261203/pair-audit.json) · [附注续页首跑](../../backend/var/v0b-g3-m5-pagebreak-first-20261203/pair-audit.json) · [修复复跑逐题](../../backend/var/v0b-g3-m5-pagebreak-retest-20261203/pair-audit.json) · [自然补证证据](../../backend/var/v0b-g3-m5-pagebreak-retest-20261203/natural-benefit.json) · [正式比较待评审回执](../../backend/var/v0b-g3-m5-pagebreak-retest-20261203/paired.json) · [隔离完整性](../../backend/var/v0b-g3-m5-pagebreak-retest-20261203/integrity.json)。各批目录保留 `http/` 原始响应、`questions.json`、候选与配置清单和单开关账本。

从同一隔离源模板各新建一个库重放对应批次，输出路径须尚不存在。下例为自然补证复跑，两个首跑可将 `$archive` 改为相应目录并各用新的数据库名。首跑审计的候选目录用 `backend/var/v0b-g3-m5-applicability-retest-20261203/candidate`。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$env:PYTHONDONTWRITEBYTECODE = '1'
$archive = 'backend/var/v0b-g3-m5-pagebreak-retest-20261203'
$audit = 'backend/var/v0b-g3-m5-pagebreak-retest-20261203/audit.py'
$db = 'v0b_reviewed_g3_disclosure_repropagebreakfix'
$out = "${archive}-reproduction"
wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_cashflow_fix $db
if ($LASTEXITCODE) { throw 'Could not clone the isolated evaluation database' }
& backend/.venv/Scripts/python.exe -X utf8 "$archive/replay.py" $out $db
if ($LASTEXITCODE) { throw 'AR-M5 replay failed' }
& backend/.venv/Scripts/python.exe -X utf8 $audit $out "$archive/candidate"
if ($LASTEXITCODE) { throw 'AR-M5 receipt audit failed' }
& backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v1_rag_ablation.py --manifest "$out/ablation-manifest.json" `
    --off "$out/off.json" --on "$out/on.json" --off-receipts "$out/off-receipts" --on-receipts "$out/on-receipts" --output "$out/paired.json"
```

工程筛查有 1 道自然可补缺项，独立计分仍为 0。正式 G3 补证组需独立标注与签收的至少 10 道可补缺项、预期安全出口、分歧裁决及资源签收。G1/G2 的人民币见证及真实 Fact 缺口沿用既有待验记录。持久 Run 和 G5 仍依赖 ADR-0078 M3b。

### AR-M5 跨发行人邻页补证复验（2026-12-03）

在已曝光工程语料中冻结 8 道新正例，覆盖通策医疗、安井食品、欧普照明和飞科电器的租赁认定、持有待售及预计负债政策，并保留之前的错报告和缺必要粒度两道安全对照。原件、页框、人民币合并收入原格、必要方面和预期在首跑前固定。复跑保留全部 8 道题和安全对照，并加入已知的欧普照明 2024 年报自然补证题验证共享路径。各批通过授权 `/api/v1/answers` 执行，只切换 `gap_retrieval_enabled`。使用同一隔离语料、本地顺序重排替身和夹具校准，核对两侧的初始候选、授权、排序、计划与逐方面原文存留。

| 批次 | 题数／请求 | 补证关闭 | 补证开启 | 开启侧补证动作 | 关闭／开启 p95 |
| --- | ---: | --- | --- | ---: | ---: |
| 跨发行人首跑 | 10／20 | 1 完整、2 安全退出、7 正例未交付 | 1 完整、2 安全退出、7 正例未交付 | 5 | 11,213／10,345 ms |
| 同题修复复跑及欧普回归 | 11／22 | 5 完整、2 安全退出、4 正例缺项 | 9 完整、2 安全退出 | 4 | 10,855／13,987 ms |

三个新自然缺项已在复跑前从首跑冻结。安井食品 2022 年报的租赁认定句拆在第 134 页两条排版间距较宽的原文行中，从第 135 页定位。飞科电器 2023 年报的租赁认定从第 98 页定位至第 97 页。飞科电器 2022 年报的产品保修预计负债初始计量从第 85 页定位至第 86 页。此前的欧普照明 2024 年报第 113→112 页正例同候选复现。四道题首轮均缺相应见证，关闭侧退出，开启侧各执行一次回查，最终声明实际引用新增原文，生成前和发布前原件回查均通过。工程受益组为关闭 0/4、开启 4/4，其中三道为本轮新增。

实现支持更宽但仍同页对齐的连续原文行，补齐分类条件的常见句式，并对明确询问同一会计类别初始计量方法的问题核对该类别自己的线索。PDF 原件复核仅吸收中文附注编号的版式空格和已核实的行首列表符差异，仍校验原件摘要、物理位置、引文摘要、文本及数字边界。安井食品 2024 年报持有待售题的版式误拒因此解决，两份持有待售题的多余回查也消失。三道首跑租赁题因本地替身的「一定期间」触发未绑定数值保护。五道新租赁题的复跑均统一使用等义的「约定期间」，保留原题、原文见证、首跑和原有数值保护。

共 42 个授权请求、122 笔本地替身账本、0 次外部付费调用、0 次 HTTP 技术失败。两批克隆库的 2,116 条 Fact 和语料摘要前后一致。源模板只读复核为 2,116 条 Fact、650 条问答登记、0 笔模型调用。89 项定向测试及 Ruff 通过。首跑候选摘要为 `1eda680f3d92946295a17aad979641378a6fcdbf4e020b9e317315b0f96f322c`，复跑为 `3b4c5d6e26ef1dd91d7504e57bf285d9128e9cdb2e72916b11bda7d19b3534c5`。共同生效配置摘要 `4ea847eedd198b67388f2bfd72c44dda4a00e483314a724e7696c132c73cfa5e`，语料摘要 `928c29a1d063245b8fcaab39ac859ef8a815693b28075ff0cf95f6378a04a2b0`。

[跨发行人首跑逐题](../../backend/var/v0b-g3-m5-transfer-first-20261203/pair-audit.json) · [修复复跑逐题](../../backend/var/v0b-g3-m5-transfer-retest-20261203/pair-audit.json) · [四道自然缺项和发布引用](../../backend/var/v0b-g3-m5-transfer-retest-20261203/natural-benefit.json) · [待评审比较回执](../../backend/var/v0b-g3-m5-transfer-retest-20261203/paired.json) · [隔离完整性](../../backend/var/v0b-g3-m5-transfer-retest-20261203/integrity.json) · [源模板复核](../../backend/var/v0b-g3-m5-transfer-retest-20261203/source-template-integrity.json)。每批的 `http/` 保存原始首遍回执，`manifest.json` 和 `ablation-manifest.json` 绑定题单和候选。

在已运行的隔离集群中复现最终配对。首跑可把回放脚本换成 `v0b-g3-m5-transfer-first-20261203/replay.py`，用另一新库和输出目录。首跑审计使用 `v0b-g3-m5-pagebreak-retest-20261203/candidate`，省略受益组参数。

```powershell
$distro = 'FinTrace-G3-Yoy-20261202'
$cluster = '/tmp/fintrace-v0b-reviewed.rGGnpEVS'
$pg = '/usr/lib/postgresql/16/bin'
$env:PYTHONDONTWRITEBYTECODE = '1'
$archive = 'backend/var/v0b-g3-m5-transfer-retest-20261203'
$db = 'v0b_reviewed_g3_disclosure_reprotransferfix'
$out = "${archive}-reproduction"
$roster = "$archive/engineering-benefit-roster.json"
wsl -d $distro -- runuser -u postgres -- "$pg/createdb" -h $cluster -p 15547 --template=v0b_reviewed_g3_cashflow_fix $db
if ($LASTEXITCODE) { throw 'Could not clone the isolated evaluation database' }
& backend/.venv/Scripts/python.exe -X utf8 "$archive/replay.py" $out $db
if ($LASTEXITCODE) { throw 'AR-M5 replay failed' }
& backend/.venv/Scripts/python.exe -X utf8 "$archive/audit.py" $out "$archive/candidate" $roster
if ($LASTEXITCODE) { throw 'AR-M5 receipt audit failed' }
& backend/.venv/Scripts/python.exe -X utf8 scripts/fintrace_v1_rag_ablation.py --manifest "$out/ablation-manifest.json" `
    --off "$out/off.json" --on "$out/on.json" --off-receipts "$out/off-receipts" --on-receipts "$out/on-receipts" --output "$out/paired.json"
if ($LASTEXITCODE) { throw 'AR-M5 ablation comparison failed' }
& backend/.venv/Scripts/python.exe -X utf8 "$archive/qualify.py" $out $roster
if ($LASTEXITCODE) { throw 'AR-M5 natural gap qualification failed' }
```

目前核实了 4 道工程受益题，覆盖 3 家发行人。正式 G3 独立计分为 0。正式受益组仍缺至少 10 道合格独立题的来源与 Gold 签收，包含逐方面见证、预期安全出口、原件和候选身份、分歧裁决及资源上限。[签收字段](fintrace-v1-v0b-signoff.md#gold-分工与回执)。

### G3 交易价格计量要求与首轮候选复查（2026-12-09）

恢复已复核的 **41 份年报、6,880 条**活跃 Fact，分别在迁移后的隔离副本使用同一份 15 题题册采集首轮候选。旧候选有 **14 道**进入披露检索，均登记收入确认时点而遗漏交易价格计量，其中 **12 道**被标为完整。解析现将确定、估计交易价格，以及计入交易价格所受的限制识别为计量要求，同时保留原有确认时点要求。修复后 **14/14 道**进入披露检索的题均登记两个要求。另 **1 道**因缺同版营业收入 Fact 无法进入披露检索。 [解析实现](../../backend/app/answer/planner.py) · [首轮候选回执](../../backend/var/v1-g3-first-pool-20261209/first-pool-audit.json)

两轮合计 **30 次** `/answers` 请求均为 HTTP 200，Fact 和语料摘要一致，使用 **106 次**本地替身响应，外部模型调用为 **0**。按原文条件和同版页码核对，14 道首轮均已召回两个条件，这组题未形成自然邻页补证受益题。**124 项**定向测试及 Ruff lint 通过。该批已用于解析修复，保留为工程回归。正式补证配对仍待新来源中的自然可补缺项、同候选同语料的 G1/G2 前置回执，以及实际模型与费用上限的授权。 [旧候选完整性](../../backend/var/v1-g3-first-pool-20261209/baseline/integrity.json) · [修复后完整性](../../backend/var/v1-g3-first-pool-20261209/fixed-baseline/integrity.json)

### G3 新披露题筛查与财务见证回查（2026-12-10）

从已复核的 16 份官方年报中标注 19 道新 G3 联合题，覆盖租赁、持有待售和预计负债。各题按同版主表校验营业收入，披露见证绑定原页和坐标。首轮两道疑似缺项的摘录包含页眉，逐字复核后确认相关条件已在首轮候选。补证开关对照未出现新增原文发布，本轮真实邻页补证受益题为 **0**。 [原件题册](../../backend/var/v1-g3-gap-screen-20261210/review.md) · [首轮判读勘误](../../backend/var/v1-g3-gap-screen-20261210/source-label-reconciliation.json) · [补证对照](../../backend/var/v1-g3-gap-screen-20261210/paired-audit.json)

四道联合题因财务证据的行名、期间或币种框碰到旁边文字而被误拦截。对此类单框见证，首次回读不匹配时按框内完整词的中心重读，并继续比对同版摘要、页码、原坐标、引文和摘要。修复后的同题复跑中，**4/4 道**通过对应原件回查，其中 **1 道**最终交付，**3 道**随后在生成结构或引用校验退出。三轮共 **57 次** HTTP 200、**0 次**外部调用，2,634 条 Fact 与语料摘要一致。**468 项**定向测试和 Ruff 检查通过。 [回查逐题证据](../../backend/var/v1-g3-gap-screen-20261210/context-recheck-audit.json) · [实现](../../backend/app/answer/grounding.py)

### AR-M5 多方面缺口的候选选择（2026-12-07）

固定 PDF 用例中，首轮同时缺确认时点和计量方法。原排序把两个补证名额都给定位页上的计量片段。逐次选择改为优先命中尚未有候选的缺失方面，平手沿用方面数、页距和原文顺序。确认时点在邻页时获得第二个名额，移至窗口之外后仍按原排序保留窗口内两段计量候选。候选仍经过现有方面选段、独立语义核验和发布前原件校验。169 项定向测试及本次范围的 Ruff、mypy 通过。 [补证实现](../../backend/app/answer/disclosure_supplement.py) · [回归用例](../../backend/tests/test_answer_disclosure_supplement.py)

飞科电器 2022 年报以第 85 页「预计负债」标题作为固定首轮候选。旧排序返回第 85 页两段条件原文，漏掉计量见证。修复后同时保留第 85 页的确认条件与第 86 页的初始计量原文，两个片段的版面定位均通过同版 PDF 回读。该样例是固定候选池的真实 PDF 回归。 [双方面原件回执](../../backend/var/v1-g3-supplement-coverage-20261207/two-aspect-probe.json)

冻结当前候选复跑过去 11 道工程题，共 22 次授权请求。关闭侧 5 道完整，开启侧 9 道完整，已有四道自然缺项均再次引用新增邻页见证。两道安全对照两侧均正确退出。2,116 条 Fact 和语料摘要前后一致，使用本地模型替身，外部调用 0。正式独立 G3 仍待签收。 [工程结果](../../backend/var/v1-g3-supplement-coverage-20261207/run/summary.json) · [四道邻页见证](../../backend/var/v1-g3-supplement-coverage-20261207/run/natural-benefit.json)

### AR-M5 邻页原件读取的截止与取消（2026-12-07）

用 80 ms 预算和人为延迟 250 ms 的 PDF 读取复现了同步解析越过截止时间仍返回补证候选。现在取原件前先取得补证读取名额，排队、取件、解析和授权复核共用原请求截止时间。原件页段由可取消的子进程解析，校验摘要及定位页，读取定位页和相邻页。读进程出错时走原件不可用出口，解析超期返回截止原因。 [补证执行](../../backend/app/answer/disclosure_supplement.py) · [原件读取](../../backend/app/rag/original_pdf.py)

通过真子进程回归观察到在途读取可超时和取消，排队超期不触发 PDF 取件，随后请求可正常取得读取名额。故障用例确认读进程退出时不进入选段和生成。293 项定向测试及本次范围的 Ruff、mypy 通过。 [截止与取消回归](../../backend/tests/test_answer_disclosure_supplement.py)

同一冻结 G3 题单在新的隔离 PostgreSQL 克隆上复跑 **22 次**。关闭侧 5 道完整，开启侧 9 道完整。四道工程自然缺项继续通过新增邻页见证回读，两道安全对照两侧均正确退出。2,116 条 Fact 和语料摘要前后一致，72 次本地替身调用，外部调用为 0。 [真库复跑](../../backend/var/v1-g3-supplement-deadline-20261207/run/summary.json) · [原件回查](../../backend/var/v1-g3-supplement-deadline-20261207/run/natural-benefit.json)

### AR-M5 读取进程退出时的证据降级（2026-12-07）

邻页读取子进程异常退出时，主进程重新核对已取 PDF 的摘要和当前授权。两项通过后，补证诊断记录 `reader_unavailable`，接口保留合格的数值 Fact 明细，并将联合回答标为披露证据不足。故障路径的答槽和发布引用为空。摘要冲突仍清除证据，授权撤回仍由权限检查拦截。174 项定向测试及本次范围的 Ruff、mypy 通过。 [补证实现](../../backend/app/answer/disclosure_supplement.py) · [联合回答执行](../../backend/app/answer/execution.py) · [故障回归](../../backend/tests/test_answer_disclosure_supplement.py)

在两个隔离 PostgreSQL 克隆上，用飞科电器 2022 年报同一道题各执行补证开关配对，共 4 次授权请求。正常组开启补证后完整交付，新增第 86 页计量引用通过两次原件校验。故障组开启补证后让真实子进程主动退出，返回 HTTP 200 和披露证据不足，保留同一条数值 Fact，只发生首轮重排。两组关闭侧都安全退出。2,116 条 Fact 与语料摘要前后一致，外部调用为 0。 [故障注入与对照回执](../../backend/var/v1-g3-supplement-reader-failure-20261207/verification.json)

### AR-M5 安全退出转完整交付的配对计分（2026-12-07）

预登记受益题从安全退出变为正确完整回答时计为收益。受益组净增按新增完整题减去失去完整交付的题计算。安全退出变为技术失败仍触发回退拦截。26 项定向测试及本次范围的 Ruff 检查和格式检查通过。 [计分实现](../../scripts/fintrace_v1_rag_ablation.py) · [定向回归](../../backend/tests/test_fintrace_v1_rag_ablation.py)

在新隔离 PostgreSQL 克隆上运行 4 道已曝光邻页受益题和 2 道安全对照，共 12 次授权请求。六对固定授权、查询、计划和初始候选及排序，仅切换补证。关闭侧 0/4 完整，开启侧 4/4 引用了原先缺失的同版邻页，发布引用均通过原件回查。两道对照每侧均 2/2 安全退出。按原始 HTTP 和原件审计重新计分，工程净增 4/4，零回退。2,116 条 Fact 和语料摘要前后一致，使用 32 次本地模型替身，外部调用 0。正式计分为 0，配对输出保留独立受益组分母不足的阻断。 [配对结果](../../backend/var/v1-g3-supplement-scoring-20261207/run/engineering-paired.json) · [新增引用回执](../../backend/var/v1-g3-supplement-scoring-20261207/run/natural-benefit.json) · [工程判分复现](../../backend/var/v1-g3-supplement-scoring-20261207/score_engineering.py) · [正式题单交接](fintrace-v1-v0b-signoff.md#g3-同报告补证题单交接)

### AR-M5 补证受益组资格预检（2026-12-07）

在新隔离 PostgreSQL 克隆上对同一题单采集 6 次关闭补证的首遍候选池，使用 12 次本地替身，外部调用为 0。离线预检用既有工程标注逐项对照初始候选与同版坐标，4/4 道工程受益题具备可补缺项。两道安全对照沿用预登记组别。2,116 条 Fact 与语料摘要前后一致。预检以受益组不足 10 道的原因退出，本次正式计分为 0。 [预检结果](../../backend/var/v1-g3-supplement-qualification-20261207/qualification-final.json) · [基线采集](../../backend/var/v1-g3-supplement-qualification-20261207/baseline/summary.json) · [正式输入格式](fintrace-v1-v0b-signoff.md#补证受益组资格预检)

采集器校验冻结清单后写出首遍回执索引，预检可直接读取采集目录。用同一候选在另一隔离克隆重采 6 次请求，4/4 道工程受益题通过资格校验，唯一阻断项仍为受益组不足。授权摘要不一致的对照在发起请求前退出，修改请求正文的回执在预检中被拒。32 项定向测试及 Ruff 通过。 [采集索引](../../backend/var/v1-g3-supplement-sealed-baseline-20261207/baseline/initial-pool-index.json) · [直接预检结果](../../backend/var/v1-g3-supplement-sealed-baseline-20261207/qualification-final.json) · [授权对照](../../backend/var/v1-g3-supplement-sealed-baseline-20261207/authorization-reject.log) · [回执改动对照](../../backend/var/v1-g3-supplement-sealed-baseline-20261207/tampered-baseline.log)

### AR-M5 从最终声明核验补证收益（2026-12-07）

消融命令核对两侧首遍回执、同一检索计划与初始候选，并从开启侧发布声明追溯新增引用。引文须匹配冻结的必要缺项并通过同版 PDF 坐标回读，才计入补证净增。没有归因证据的完整回答仍计入完整率，同时留下待证项。

沿用冻结的 4 道工程受益题和 2 道安全对照，在隔离 PostgreSQL 重跑 12 次。四道题均通过最终引用归因，净增 4/4，两道安全对照均正确退出，零回退。外部调用为 0，2,116 条 Fact 保持一致。另复制一份回执移除飞科电器 2022 年报的新增引文链接。该回答仍标记完整，净增降为 3/4，该题登记为无法归因。45 项定向测试及 Ruff 通过。正式受益组仍待签收，工程分母保留不足的阻断项。 [配对回执](../../backend/var/v1-g3-supplement-attribution-20261207/verified-engineering-pair-final.json) · [缺失链接对照](../../backend/var/v1-g3-supplement-attribution-20261207/unlinked-witness/paired.json)

### AR-M5 正式判分绑定已签基线（2026-12-07）

复用前批封存的关闭侧索引，在新隔离克隆只执行开启侧 6 次请求。分开归档的两侧仍配对得到 4/4 工程收益和零回退，重新计算的关闭侧资格与旧回执逐项一致。两道安全对照正确退出，新增外部调用为 0。将本批缺签的准入回执送入正式判分时，入口在生成成绩前退出。回归覆盖签收输入变化、换基线、换资格结果以及缺独立评审。 [工程配对](../../backend/var/v1-g3-supplement-independent-binding-20261207/engineering-pair.json) · [正式入口拒绝回执](../../backend/var/v1-g3-supplement-independent-binding-20261207/formal-rejection.log)

### G3 独立同报告补证题扩样（2026-12-10）

基于 47 个年报版本标注 191 道新联合题，包含 6 份新入库官方年报。冻结同一代码候选后，通过产品入口封存 196 次关闭补证的请求与首轮候选，其中 5 次为等义诊断重试。各隔离库活跃 Fact 和语料摘要前后一致，使用 301 次本地模型替身，外部调用 0 次。按不同题目计数，186 道的首轮已包含所需原文，2 道确认真实缺项，3 道在 A_SHARE_V1 准入退出。 [待复核题册](../../backend/var/v1-g3-natural-benefit-20261210/review.md) · [逐批封存与汇总](../../backend/var/v1-g3-natural-benefit-20261210/survey-summary.json)

台华新材 2025 年报第 121 页列有「在当前状况下即可立即出售」，首轮第 122 页仅包含后续条件。实际补证定位第 122 页，限定窗口内的原件选段未返回缺项。昭衍新药 2024 年报第 127 页列有四项首轮缺失的研发资本化条件，实际定位第 195 页，超出同报告的邻页补证窗口。本轮确认 **1 道**窗口内真实缺项，距 **10 道**还差 **9 道**，补证返回新增原文 **0 道**。正式两侧配对计分仍为 **0**。 [台华新材首轮回执](../../backend/var/v1-g3-natural-benefit-20261210/primary/baseline/http/off-603055-2025--held_for_sale.json) · [昭衍新药资格回执](../../backend/var/v1-g3-natural-benefit-20261210/transfer/qualification.json)

### G3 跨页条件列表补证交付（2026-12-10）

补证按政策引导语和连续编号找回同一条件列表的续页原文。对明确询问须同时满足哪些条件的题，定位优先使用首轮候选中包含相应政策引导语的正文页。条款跨页时分别保留原页坐标，并继续执行原件、语义和最终引用核验。**344 项**定向测试及本次改动范围的 Ruff、mypy 检查通过。

复跑先确认旧隔离库的共享费用预留已接近上限，导致重排回退。在新隔离副本内保持原有配置及首轮检索排序。关闭补证时两道修复题均缺必要条件，开启后均完成交付。台华新材从第 122 页定位并发布第 121 页补充引文。昭衍新药从第 126 页定位并发布第 127 页的四项补充条件。两道题的新增引用均通过同版原件回读及最终声明归因。15 道既有完整题在两侧均完整交付。 [两侧回执和归因](../../backend/var/v1-g3-condition-list-publication-20261210/product-audit.json)

最终配对覆盖 **17 道题和 34 次请求**。另保留 4 次原样复制条款编号而触发文本数值校验的诊断请求。有效复跑与诊断共使用 **142 次**本地替身响应、**0 次**外部模型调用。两道缺项题已用于修复，转为工程回归。正式 G3 仍需满足 **10 道**独立窗口内缺项及同候选验收条件，正式计分仍为 **0**。 [台华新材最终回答](../../backend/var/v1-g3-condition-list-publication-20261210/primary/http/on-603055-2025--held_for_sale.json) · [昭衍新药最终回答](../../backend/var/v1-g3-condition-list-publication-20261210/transfer/http/on-603127-2024--development.json)

### G3 独立跨页缺项首题复核（2026-12-10）

从 33 份此前未进入本次 G3 题组的年报中筛选，锁定 13 个年报版本的 19 道跨页联合题。数值使用同版已提交 Fact 和原格，覆盖合并营业收入、资产总计及净利润。关闭侧采集 **19 次**产品请求，使用 **51 次**本地替身响应，外部调用 **0 次**，9,746 条活跃 Fact 与语料摘要前后一致。15 道首轮已覆盖，1 道未通过准入，另 3 道确认首轮缺原文。 [逐题资格](../../backend/var/v1-g3-independent-conditions-20261210/qualification.json)

华翔股份 2025 年报实际定位第 142 页，补证取回第 141 页的完整租赁识别条件，包含经济利益和主导使用的限定。原文通过同版摘要、页码与坐标的回读，登记为 **1 道待复核**的独立受益候选，距 10 道还差 **9 道**。新乳业和华润三九的「重大影响」定义同样缺席首轮，但「不适用」「除外」等宽泛词命中后使补证入口提前退出。两题保留原始定位与失败回执。正式配对计分为 **0**。 [复核题册](../../backend/var/v1-g3-independent-conditions-20261210/review.md) · [补证原文](../../backend/var/v1-g3-independent-conditions-20261210/selected-original-receipt.json)

项目负责人复核通过十题标注及原件。其中华翔股份租赁题已签收为独立补证候选，另 2 道保留缺项诊断、7 道保留首轮覆盖对照。签收记录绑定题册、候选、语料和关闭侧回执摘要。独立受益题组已复核 **1/10 道**，正式两侧配对计分为 **0**。 [十题复核单](../../backend/var/v1-g3-independent-conditions-20261210/review-ten.md) · [负责人签收回执](../../backend/var/v1-g3-independent-conditions-20261210/owner-review-ten.json)

### G3 已签收候选追加题源与补证筛查（2026-12-10）

保持已签收代码候选，在原 80 份语料追加 48 道跨页题，采集 54 次关闭侧请求。六次等义重试只处理准入阶段将「差额」判为数值比较的问题，均沿用原标注。44 道首轮已覆盖，4 道长期资产减值题确有缺项。无关章节的「适用」和「计量」命中通用线索后，四题的补证入口均返回无需处理。 [原语料筛查及误判证据](../../backend/var/v1-g3-independent-followup-20261210/same-corpus-summary.json)

从 38 份本地官方原件中选出 12 份，在隔离副本扩充至 92 份报告，原有 Fact 保持一致，活跃 Fact 共 11,966 条。扩充语料采集 16 道新题并复测已签收的华翔股份题，后者仍符合资格。富春染织 2025 年报首轮缺研发资本化的可靠计量条件。原文第 120 页处于第 119 页定位窗口内，但该政策使用字母编号和「开发阶段支出」的表述，现有选段未取回缺项。两批合计 71 次关闭侧产品请求、191 次本地替身响应、0 次外部调用。新增合格题为 **0**，独立题组仍差 **9 道**，正式配对计分为 **0**。 [追加复核与原件](../../backend/var/v1-g3-independent-followup-20261210/final-review.md) · [编号诊断](../../backend/var/v1-g3-independent-followup-20261210/letter-list-diagnostic.json)

### G3 按政策主题触发补证并识别字母续页（2026-12-10）

显式询问政策适用或计量时，通用线索与所问主体一起匹配。长期资产减值使用对应的政策章节，重大影响要求完整的定义条款。原件选段支持字母、括号字母、带点数字和全角标记，并识别研发支出与开发阶段支出的同义表述。候选仍通过原件坐标回读和后续独立语义验证。**352 项**定向测试及本次代码范围的 Ruff、mypy 检查通过。 [主题匹配](../../backend/app/answer/disclosure_policy_cues.py) · [跨页条款](../../backend/app/answer/disclosure_conditions.py)

用未参与调参的原件做固定候选对照。洽洽食品两个版本与光庭信息在修复前登记，芯碁微装在修复候选冻结后追加。四份年报的登记见证，旧候选取回 **0/4**，新候选取回 **4/4**，均通过同版原件回读。芯碁微装从第 187 页定位并找回第 188 页字母续条。另用产品入口配对复跑法兰泰克和富春染织的工程题，**2/2 道**均将新增原文发布到最终回答并通过归因校验，外部调用为 0。马应龙和云南白药的确认条件已取回，转回限制仍超出各自首轮定位窗。 [固定候选原件回执](../../backend/var/v1-g3-topic-gap-repair-20261210/native-holdout-after-audit.json) · [真实跨页原件](../../backend/var/v1-g3-topic-gap-repair-20261210/native-holdout-extra-after.json) · [减值工程配对](../../backend/var/v1-g3-topic-gap-repair-20261210/engineering-pair-impairment/verified-gain.json) · [条款工程配对](../../backend/var/v1-g3-topic-gap-repair-20261210/engineering-pair-development/verified-gain.json)

地素时尚 2025 年报的租赁识别题和派克新材 2024 年报的长期资产减值题已获项目负责人复核通过。两题与已签收的华翔股份租赁题都在含 116 份年报的同一库上复测符合资格，已签收 **3/10**，正式配对计分尚未开始。 [复核材料](../../backend/var/v1-g3-topic-gap-repair-20261210/review.md) · [签收记录](../../backend/var/v1-g3-topic-gap-repair-20261210/owner-review-two.json)

围绕原题继续扩样 **138 道**。原语料 69 道均获首轮完整覆盖，其中 39 道因隔离运行的累计模拟费用上限阻断重排，经调整模拟额度后按原题重测。新入库 10 份官方年报中有 5 份具备同版联答所需的已提交人民币数据，从中冻结 69 道新题，首轮覆盖 **68/69**。民生健康 2025 年报的长期资产减值条款在第 158 页，首轮未取回对应章节，补证也未获得定位页。三道已签收题在 126 份年报、16,120 条活跃 Fact 的扩充语料上仍符合资格。本轮新增 **0 道**，还缺 **7 道**。共封存 180 次关闭侧请求，外部调用和正式计分均为 0。 [扩样回执](../../backend/var/v1-g3-topic-gap-repair-20261210/continue-summary-180.json) · [民生健康首轮回执](../../backend/var/v1-g3-topic-gap-repair-20261210/public_run_3/baseline/http/off-301507-2025--impairment_reversals.json)
