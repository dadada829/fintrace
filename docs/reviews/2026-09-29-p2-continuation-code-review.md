# 2026-09-29 P2 续做批次未提交代码审查

> 初审对象快照：工作树（HEAD = `594b6bd` + 当时未提交改动 21 文件 / +1,005 −110，另 5 个未跟踪新文件）。第七、八节记录随后修复和验收后的工作树。
> 审查方式：只读。逐文件精读 diff + 独立重跑质量门与探针，**未改任何生产代码**。
> 初审结论曾为“无阻断性缺陷”；本文件末尾的追加复核修正了这一判断：港股验证脚本把 YEAR 精度候选计为 exact-period match，
> 使已记录的 7 个 match 不可靠（C-09）。另有验证脚本静默跳过不支持样本（C-10），下载中断会遗留不完整 PDF（C-11）。
> 原初审的 C-01~C-08 与质量门运行记录保留为当时快照；本次追加复核没有重跑测试或探针。

## 运行记录

| 日期 | 代码版本 | 检查 / 探针 | 一句话结论 |
|---|---|---|---|
| 2026-09-29 | 工作树（594b6bd + 续做批次） | `dev.py check` 全量质量门 | 754 单测 + 67 集成通过；合并覆盖率 **90.109890%**；门通过 |
| 2026-09-29 | 同上 | `alembic check`（单独执行） | `No new upgrade operations detected.` |
| 2026-09-29 | 同上 | `scripts/p2_hk_validation_probe.py`（本地 JSON） | 7 match / 0 mismatch / 3 no_data，与续做记录逐条一致，exit=1（no_data 计失败） |
| 2026-09-29 | 同上 | `scripts/p2_a_share_mismatch_audit.py`（20 份年报） | 13 条 mismatch 源行全部回读，源格与抽取值逐字一致 |
| 2026-09-29 | 同上 | 目标回归 `pytest tests/test_ingest_pdf_context.py tests/test_p2_priority_probe.py` | **30 passed**（续做记录写 28，见 C-06） |
| 2026-09-29 | 同上 | `HK$m` 单位 / 混合表头布局 / normalize_label 三个定点探针 | 证实 C-01、C-02、C-03 |

## 一、声称数字的独立复核

续做记录（`2026-09-29-p2-code-continuation.md`）"工程质量门"表逐项复跑：

| 检查 | 记录声称 | 本轮实测 | 结论 |
|---|---|---|---|
| Ruff lint | `All checks passed!` | `All checks passed!` | 一致 |
| Ruff format | 184 files | 184 files already formatted | 一致 |
| mypy | 142 source files，0 errors | `Success: no issues found in 142 source files` | 一致 |
| 单元测试 | 754 passed（124.98 s） | **754 passed, 67 deselected**（224.51 s） | 计数一致；耗时为机器负载差异 |
| 集成测试 | 67 passed（133.69 s） | **67 passed, 754 deselected**（156.22 s） | 一致（真库可达，非 SKIP） |
| 合并覆盖率 | 90.109890%（5359/421/1648/160） | `coverage report --precision=6` → **90.109890%**（5359/421/1648/160） | 逐位一致 |
| Alembic | 无漂移 | `No new upgrade operations detected.` | 一致（但注意 C-05） |
| 港股金标准 | 7 match / 0 mismatch / 3 no_data | 7/0/3，no_data 恰为 3 条上年资产负债表值 | 逐条一致 |
| mismatch 回读 | 13 条（9 条重述 + 4 条未解释） | 13 条复现；三一重工源格（如 `0.7061`、`1,048,355`、`5,975,451`）与抽取值逐字吻合 | 一致；差异确系 PDF 与新浪参考的真实分歧，非抽取错位 |
| 目标回归 | 28 passed | **30 passed** | 漂移 +2，见 C-06 |

单测净增 40 条（714 → 754），与 diff 中新增用例规模相符（期间范围/年度列/右置年头、归母小节覆盖、
EPS 横拼、Q3 尾列拼接、`$m`、报告级币种、英文标题、探针 fail-closed 等，每个新行为至少一条用例钉住）。

## 二、确认有效的防线（抽查过的点）

- **币种赋值顺序健全**：`annotate_pdf_context` 在 `extract_pages` 页循环内先跑（提示区显式币种优先于裸 `$`），
  报告级币种收尾赋值在全部页之后、`_enrich_table`（已改为 `table.currency or …` 不再覆盖）之前——
  报告级 HKD 最终能落到无显式币种的表，不会被提示区裸 `$` 的 USD 回退冲掉。
  见 `backend/app/ingest/pdf_tables.py:151-218`、`backend/app/ingest/parser.py:146-150`。
- **验证层 fail-closed**：`validation.py` 舍入容差改为按候选**显示精度**（`Decimal.as_tuple().exponent`）
  推半单位，`0.7061` vs `0.7038`（差 0.0023）仍判 MISMATCH，`0.70` vs `0.7038` 才是 ROUNDING_DIFF；
  非有限 Decimal（exponent 为 `'n'/'F'`）返回 no_data 不崩。
- **下载器 fail-closed**：orgId 非唯一即抛错、标题正则锁定 `{年份}年年度报告` 全串、排除摘要/修订/英文/H股/说明会，
  sidecar 记 URL + SHA256（`scripts/p2_fetch_a_share.py`）；4 条专项测试钉住。
- **mismatch 审计 fail-loud**：源值对应表数量 ≠ 1 直接 `RuntimeError`，不猜（`scripts/p2_a_share_mismatch_audit.py:65-69`）。
- **探针缺标题 fail-closed**：`StatementPagesNotFoundError` + `selection_error` 落 JSON + 非零退出
  （`scripts/p2_priority_probe.py`），不再"选不出页就静默全量/空跑"。
- **比对脚本与 Committer 同身份去重**：`_identity` 8 字段与 `committer.py:334` 逐字段一致，
  比对的是"Committer 会先写的那条"，不是随手一条候选。

## 三、发现清单（只报告，未动手）

### C-01（低）`HK$m` 复合表头拿不到数量级

- 位置：`backend/app/ingest/normalize.py:71`（`(?<![A-Za-z])\$m\b`）。
- 复现：
  ```text
  detect_unit_scale("HK$m")       == (None, None)      ← 前面是字母 K，lookbehind 拦截
  detect_unit_scale("RMB$m")      == (None, None)      ← 同理
  detect_unit_scale("$m")         == ("million", 1000000)
  detect_currency("HK$m")         == "HKD"             ← 币种本身正常
  ```
- 影响：币种对、unit/scale 缺 → 候选不完整 → 验证层 no_data（**不会算错数**，但港股覆盖打折）。
  本轮 HKEX 样本用裸 `$m`，未实际触发；港式报告 `HK$m` / `RMB$m` 是常见形态。
- 建议：模式放宽为 `\$m\b`（去掉 lookbehind；`US$m`/`HK$m` 中的 `$m` 仍应算 million），
  并补 `HK$m` / `RMB$m` / `US$m` 三条单测。

### C-02（低）左右表头投票平局时静默回退旧映射

- 位置：`backend/app/facts/calendar.py:353-380`（`_expand_to_column_groups` 新增段）。
- 复现（构造探针）：表头 col1=`2023年度`、col4=`2024年度`，数值在 col2（同时处于 col1 右侧 1 列、
  col4 左侧 2 列）→ left 计 1、right 计 1，`>` 不成立 → 不做左置映射 → col2 沿用列组扩展，判为 2023：
  ```text
  列->期间: {1: ('2023-12-31', 'exact'), 2: ('2023-12-31', 'exact'),
             3: ('2024-12-31', 'exact'), 4: ('2024-12-31', 'exact')}
  ```
- 影响：均匀的"年头在金额列右侧"（五粮液形态）有单测钉住、工作正常；混合布局的真实表本轮样本中
  未出现。若未来出现，会**静默**沿用旧映射，无任何痕迹。
- 建议：逐 header 独立判定左右证据（而非全表一次投票），或至少在投票平局/不触发时留 warning。

### C-03（信息）pdf_guard 碎片白名单是子串判断

- 位置：`backend/app/facts/pdf_guard.py:66`（`parse_number(cell) is None and cell.strip() not in normalize_label(raw_label)`）。
- 复现：`normalize_label` 返回 **str**（`metric_dict.py:919-933`），`in` 是子串包含；
  单字碎片（如"的"）几乎必然是某标签的子串。
- 影响：这是横向拆行标签拼接的**配套放行**，且数值格先经 `parse_number` 判定、超出所选末列直接 break，
  放行面有界（本行标签之内）；本轮未观察到错误放行案例。记录为**明知行为**，不需要立即改。
- 建议（若将来收紧）：要求碎片格与标签列相邻 1-2 列以内才可走子串白名单。

### C-04（信息/文档）"顶部 20%" 约束只对英文标题生效，记录未区分

- 位置：`scripts/p2_priority_probe.py:99-104`（`_has_statement_title_at_top` 的 `or` 条件）。
- 证据：新增测试自己就钉住了中文标题在 y0=220/842 仍选中（`test_statement_page_selection_ignores_english_titles…`）。
- 影响：续做记录写"标题必须出现在页面顶部 20% 区域"，实际只约束英文；中文保留全页匹配是刻意兼容
  （A 股版式），TOC 行多带页码/点线，fullmatch 能拦住。表述与代码不一致，代码无问题。
- 建议：下轮更新记录时把表述改准（"英文顶部 20%，中文全页"）。

### C-05（信息/文档）`alembic check` 不在 `dev.py check` 自动范围内

- 位置：`scripts/dev.py:292`（check = lint + typecheck + cov 三步）。
- 证据：本轮单独执行 `backend/.venv/Scripts/python.exe -m alembic check` → 无漂移（数字真实）。
- 影响：续做记录把 alembic 列进"工程质量门"表格，但换环境只跑 `dev.py check` 时迁移漂移**不会被拦截**。
- 建议：把 `alembic check` 并入 check 任务（注意需要库可达、CI 语义），或在记录中注明"单独执行"。

### C-06（信息/文档）目标回归数字漂移：记录 28，当前 30

- 复现：`pytest tests/test_ingest_pdf_context.py tests/test_p2_priority_probe.py` → `30 passed, 1 warning in 0.37s`。
- 影响：纯快照过时（记录落笔后又有测试追加），无正确性问题；按"现场快照不改写"原则，历史记录不动，
  下轮引用数字时以新命令输出为准。

### C-07（信息）报告级币种收尾覆盖"提示区显式币种"的窄缝隙

- 位置：`backend/app/ingest/pdf_tables.py:198-218`（收尾循环的 explicit 集合只查 grid 前 8 行）。
- 推演：当"报告级声明唯一（如 HKD）+ 某表提示区有显式不同币种（如 USD）但该表 grid 前 8 行无显式币种格"时，
  收尾赋值会用报告级 HKD 覆盖 annotate 阶段从提示区拿到的 USD。触发需要币种散文只出现在表外提示区、
  且报告级声明可被 `_REPORT_CURRENCY_RE` 唯一命中——本轮样本未出现（显式币种通常就在网格表头里）。
- 建议：收尾的 explicit 集合可并入表标题/提示行的 `detect_explicit_currency` 结果。

### C-08（整理）仓库根 `tmp/` 未忽略

- 现状：`tmp/pdfs/*.png`（2.4 MB，000333/600031 审查用页面渲染），`git status` 长期出现 `?? tmp/`。
- 建议：`.gitignore` 增加 `tmp/`，或把这类临时渲染移入已忽略的 `backend/var/`。

## 四、复跑方法

从仓库根（Git Bash；PowerShell 把路径分隔符换成 `\`）：

```bash
# 完整质量门（lint + 类型 + 单测/集成合并覆盖率；约 8 分钟）
PYTHONIOENCODING=utf-8 backend/.venv/Scripts/python.exe -u scripts/dev.py check

# 迁移漂移（check 不含此项，见 C-05）
cd backend && ./.venv/Scripts/python.exe -m alembic check && cd ..

# 覆盖率精确值（依赖上一步留下的 .coverage）
cd backend && ./.venv/Scripts/python.exe -m coverage report --precision=6 | tail -2 && cd ..

# 港股金标准（本地 JSON，无网络；no_data 计失败故 exit=1 属预期）
backend/.venv/Scripts/python.exe scripts/p2_hk_validation_probe.py

# 20 份年报 mismatch 源行回读（本地 PDF，无网络）
backend/.venv/Scripts/python.exe scripts/p2_a_share_mismatch_audit.py \
  --priority backend/var/p2-a-share-20-annual-priority.json \
  --validation backend/var/p2-a-share-20-annual-validation.json

# 目标回归
cd backend && ./.venv/Scripts/python.exe -m pytest tests/test_ingest_pdf_context.py tests/test_p2_priority_probe.py && cd ..
```

## 五、P2 进度位置（截至本轮审查）

- **已接入**（有测试 + 真实样本证据）：facts 层 schema/迁移/版本链、规则通道、LLM 通道 B、XBRL 适配、
  勾稽校验、权威度裁决、`query_facts`、中文期间（含 `M-M月` 范围与 `年度` 列）、跨页合并回读、
  PDF 结构校验、A 股 3 家 162 条源格金标准（162 match / 数据库回读 160/160）、
  20 份年报采集 + 新浪辅助比对（495/13/1,115）、平安 Q1/Q3（78 match / 40 no_data）、
  港股 1 份有限交叉核对（7 match / 3 no_data）。
- **未关闭**（续做记录自述 + 本轮确认）：① 20 份年报逐报告独立金标准与 1,115 条 no_data 审阅
  （主要科目 192 身份：88 match / 4 mismatch / 100 no_data；可比子集 95.65%，重述复核后 98.91%，
  均不构成 ≥97% 验收）；② A 股官方/交易所结构化来源（CNINFO 公开快照只覆盖 2008–2017）；
  ③ 港股样本扩展；④ 季度报告样本扩展。
- **初审质量门快照**：754 单测 + 67 集成 + 90.109890% 覆盖率 + 迁移无漂移；该组数字是初审时复现的结果，修复后的验收数字见第八节。

## 六、追加复核（2026-09-29，只读）

本次追加检查自定义港股验证器与共享 `validate_candidate` 契约的一致性，并检查现有忽略目录中的探针 JSON。没有运行测试或重新执行验证脚本；下列结论来自代码路径和已保存探针输出。初审“无阻断性缺陷”的概括不适用于本节新增发现。

### C-09（中）港股验证器把 YEAR 精度候选计为 exact-period match

- **位置**：`scripts/p2_hk_validation_probe.py:37-44,58-75`；共享校验在 `backend/app/facts/validation.py:62-70`。
- **证据**：港股验证器的 `_base_identity` 包含指标、日期、期间起点、期间类型和主体范围，但不包含 `precision`。随后只检查币种、单位、数量级和值是否相等。现有 `backend/var/p2-hk-2024-priority.json` 中该报告的 7 个事实候选全部标记 `precision=year`；共享 `validate_candidate` 明确要求 `PeriodPrecision.EXACT`，否则返回 `NO_DATA`。
- **影响**：续做记录里的 `7 match / 0 mismatch / 3 no_data` 把 YEAR 精度的 7 条候选算作精确期间匹配，与事实层比较契约不一致。按共享校验逻辑，这 7 条不能算 exact match；因此目前的港股交叉核验结果不能支持“7 条精确匹配”的结论。
- **建议**：港股脚本复用共享候选构造与 `validate_candidate`，或在自定义比较前强制精度为 exact；加入 year-only 候选不得判 match 的回归用例。修正后重跑并另记结果，不覆盖旧快照。
- **复核方式**：读取缓存 JSON 中该样本的 `metric/value/period/period_start/period_type/precision` 字段，并对照上述共享校验分支；本次未运行脚本。可用以下 PowerShell 命令复核缓存字段：

  ```powershell
  $r = Get-Content backend/var/p2-hk-2024-priority.json -Raw | ConvertFrom-Json
  ($r | Where-Object sample -eq '00388-2024-annual.pdf').facts |
    Select-Object metric,value,period,period_start,period_type,precision,currency,unit,scale,scope
  ```

### C-10（中）A 股验证器遇到未映射样本会静默跳过并可能返回成功

- **位置**：`scripts/p2_a_share_validation_probe.py:200-204,226-228,264`。
- **证据**：ticker 无法从固定 `TICKERS` / `ticker_for_sample` 解析时直接 `continue`；退出码只由已处理结果中的 `mismatch` 数决定。若输入探针只含不支持的证券代码，结果文件会是空列表，脚本仍以 0 退出；混合输入则会漏掉未映射样本而不把漏项纳入失败数。另一方面，探针生成器支持用户指定 `--samples-dir`，所以输入集合不必局限于内置 10 家公司。
- **影响**：调用方可能把“没有比较结果”误认为“没有差异”；输出总分母小于输入报告数，且没有不支持样本清单。
- **建议**：汇总输入报告数、成功映射数与跳过清单；只要有未映射报告或零可比候选，就返回非零或显式标为 incomplete，并在输出 JSON 中为每份输入保留状态。
- **状态**：这是脚本输入超出内置证券映射时的静态可达路径；本次没有为其构造并执行探针。

### C-11（低）下载中断可能在样本目录留下半截 PDF

- **位置**：`scripts/p2_fetch_a_share.py:177-190,240-254`。
- **证据**：年度与季度下载都直接以最终文件名 `open("wb")` 并逐块写入；下载异常会被 `main()` 捕获，但没有删除该文件。SHA256 sidecar 只在流完整结束后写入，也没有验证响应内容确为 PDF。
- **影响**：超时或传输中断会遗留无 sidecar 的部分文件；后续 `*.pdf` 探针可能把它当作正式样本读取并失败。HTTP 200 返回错误页时也可能落成 `.pdf`。
- **建议**：先写临时文件，验证 PDF 签名/可解析性后再原子替换目标文件，并只为已验证文件写 sidecar；失败时清理临时文件。
- **状态**：代码路径确认；本次没有模拟网络中断。

## 七、按审查结论修复（2026-09-29）

以下改动是在上述审查完成后落地；第一至六节的复跑数字仍是修复前快照。修复后执行的测试、数据探针、下载器回归和数据库质量门结果记录在第八节。

| 发现 | 修复 |
|---|---|
| C-01 | 放宽 `$m` 数量级识别，允许 `HK$m`、`RMB$m`、`US$m` 等复合写法命中 million。 |
| C-02 | 左右布局投票平局且同一数值列被两侧标题争用时，记录结构化 warning（表序号、列号与投票数），避免无痕沿用默认映射。 |
| C-04 | 续做记录改为准确说明：英文标题限页面顶部 20%，中文标题全页精确匹配。 |
| C-05 | 续做记录注明 Alembic 检查单独运行，不属于 `dev.py check`。 |
| C-07 | PDF 页级提示只继承显式币种；唯一报告级币种只填充尚无本地显式币种的表。 |
| C-08 | 根 `.gitignore` 增加 `tmp/`；未移动或删除已有临时文件。 |
| C-09 | 港股验证器仅允许 `precision=exact` 的候选计为 match；YEAR 精度候选计为 `no_data`。 |
| C-10 | 未映射证券和无受支持候选的报告写入 `incomplete` 记录并使脚本非零退出；摘要分别报告输入报告数与实际比较候选数。 |
| C-11 | 年报与季报下载先写同目录 `.part` 文件，检查 PDF 头和 EOF 标记后以 `os.replace` 发布；下载或校验失败会清理临时文件，sidecar 只在发布成功后写入。 |

C-03 经审查确认是有界的拆行标签兼容逻辑，保留现状。C-06 的 28 项数字是续做记录当时的历史快照，未改写；本次审查实测的 30 项记录仍见上表。修复后的目标测试和探针结果见下节。

## 八、测试验收（2026-09-29）

修复验收增加了 `$m` 复合币种、期间布局投票平局日志、报告币种与表级币种优先级、港股精确期间、A 股探针 incomplete、下载中断/非 PDF 清理等回归用例。

| 验收项 | 命令 / 数据 | 结果 |
|---|---|---|
| 修复目标测试 | `pytest tests/test_ingest_normalize.py tests/test_facts_extractor.py tests/test_ingest_pdf_context.py tests/test_ingest_pdf_tables.py tests/test_p2_fetch_a_share.py tests/test_p2_validation_probes.py` | **167 passed**，1 条既有 Starlette/httpx deprecation warning，79.69 秒 |
| Ruff lint / format | `scripts/dev.py check` | lint 通过；**185 files already formatted** |
| mypy | 同上 | **143 source files，0 errors** |
| 单元测试 | 同上 | **770 passed、67 deselected**，122.54 秒 |
| PostgreSQL 集成测试 | 同上 | **67 passed、770 deselected**，156.84 秒；真实 PostgreSQL 可达 |
| 合并分支覆盖率 | 同上及 `coverage report --precision=6` | **90.330390%**；5,370 statements / 413 missed / 1,652 branches / 160 partial，高于 89% 门槛 |
| Alembic | `python -m alembic check`（单独执行） | `No new upgrade operations detected.` |
| 港股实际样本 | 重新解析本地 HKEX PDF，并用新 priority JSON 执行港股验证器 | 7 facts / 148 gaps；**0 match、0 mismatch、10 no_data**；exit=1，符合 no_data 不通过契约 |
| 20 份 A 股年报比对 | 既有 priority JSON 的副本 + 本地 30 份新浪缓存 | 20 reports / 1,623 compared candidates / 69,574 reference observations：**495 match、13 mismatch、1,115 no_data、0 incomplete**；exit=1（13 mismatch） |

完整 `scripts/dev.py check` exit=0。首次验收中，目标测试导入脚本路径错误与 2 个期间列回归断言失败均已修正；最终目标组 167 项全通过。完整门初跑发现 4 项 Ruff、1 项 mypy 和 1 项格式问题，修复后完整门通过。`git diff --check` 通过。

**代码测试门通过，P2 数据验收仍未通过。** A 股 20 报告的 13 个 mismatch 与 1,115 条 no_data 仍待审；港股 exact match 当前为 0，需改善期间精度/覆盖后再评。

## 九、季度主表标题与 no_data 验收契约补修（2026-09-29）

本节记录上述审查之后继续处理 P2 季报路径的改动与复验，不改写前文的历史快照。

### 修复内容

- 识别巨潮正式标题 `合并年初到报告期末利润表`、`合并年初到报告期末现金流量表`，并支持“年初至”变体。解析器现在能标注宁德时代 Q3 主报表标题与合并口径；默认标题选页也命中这些页面。
- 现金流摘要表可能同时出现“经营活动产生的现金流量”“变动率”“重大变化说明”。无明确主表标题时，这种比较说明表现在拒绝按现金流量表锚点分类；有明确正式标题的主表仍按标题分类。
- 续表的标准“本期发生额/上期发生额”列没有显式日期时，使用报告标题给出的季度期末映射续页，并要求同列期间一致。
- 按已确认的验收语义修正 A 股验证器退出码：有 `no_data` 时返回非零，不再出现“零 mismatch 但不完整对照退出成功”。补充无参考观察值的回归测试。
- 按用户明确选择，报告币种缺失仍保留 `None`，不得因“国内 A 股”而默认写入 CNY。此处是刻意保留的证据边界，相关记录继续算 `no_data`。

### 测试与工程质量门

| 验收项 | 命令 | 结果 |
|---|---|---|
| 目标回归 | `pytest -o addopts='' -q tests/test_ingest_pdf_context.py tests/test_p2_priority_probe.py tests/test_ingest_quality.py tests/test_facts_validation.py tests/test_p2_validation_probes.py` | **67 passed**，1 条既有 Starlette/httpx deprecation warning，0.47 秒 |
| Ruff lint / format | `scripts/dev.py check` | lint 通过；**185 files already formatted** |
| mypy | 同上 | **143 source files，0 errors** |
| 单元测试 | 同上 | **788 passed、67 deselected**，156.60 秒 |
| PostgreSQL 集成测试 | 同上；另以 `pytest --collect-only -q -m integration` 核对分组 | **67 passed**；真实 PostgreSQL 可达 |
| 合并覆盖率 | `coverage report --precision=6` | **91.241994%**；5,474 statements / 375 missed / 1,708 branches / 182 partial，高于 89% 门槛 |
| Alembic | `python -m alembic check`（单独运行） | `No new upgrade operations detected.` |
| 补丁空白 | `git diff --check` | 通过 |
| 全量工程门 | `backend/.venv/Scripts/python.exe -u scripts/dev.py check` | **exit=0** |

首次目标组发现 3 个标题分类回归失败，原因是标题抽取已识别新形式、分类器尚未匹配；补齐标题分类器后目标组通过。完整门的初跑还暴露续表条件的 Ruff SIM102、测试行过长及格式不一致，修正后完整门通过。

### 六份季度报告实测

探针均使用本地正式 PDF 与已有新浪缓存，不请求网络。命令：

```powershell
backend/.venv/Scripts/python.exe -u scripts/p2_priority_probe.py --full --samples-dir backend/var/samples/a-share/quarterly --output backend/var/p2-a-share-quarters-ytd-title-full-priority.json
backend/.venv/Scripts/python.exe -u scripts/p2_priority_probe.py --samples-dir backend/var/samples/a-share/quarterly --output backend/var/p2-a-share-quarters-ytd-title-selected-priority.json
backend/.venv/Scripts/python.exe -u scripts/p2_a_share_validation_probe.py --probe backend/var/p2-a-share-quarters-ytd-title-full-priority.json
backend/.venv/Scripts/python.exe -u scripts/p2_a_share_validation_probe.py --probe backend/var/p2-a-share-quarters-ytd-title-selected-priority.json
```

| 报告 | full 候选/缺口 | 标题选页候选/缺口 | 比较身份 | match / no_data |
|---|---:|---:|---:|---:|
| 平安银行 Q1 | 120 / 303 | 116 / 211 | 60 | 50 / 10 |
| 平安银行 Q3 | 88 / 273 | 88 / 183 | 58 | 28 / 30 |
| 宁德时代 Q1 | 26 / 89 | 26 / 76 | 26 | 0 / 26 |
| 宁德时代 Q3 | 74 / 114 | 74 / 100 | 72 | 0 / 72 |
| 贵州茅台 Q1 | 88 / 115 | 88 / 85 | 84 | 73 / 11 |
| 贵州茅台 Q3 | 88 / 119 | 88 / 86 | 84 | 73 / 11 |
| **合计** | **484 / 1,013** | **480 / 741** | **384** | **224 / 160** |

full 与标题选页对照结果一致：**18,832 条新浪规范化观察值，224 match、160 no_data、0 mismatch、0 incomplete；两种验证命令现均 exit=1**，因为 no_data 不构成验收通过。160 条 no_data 中，62 条没有同指标同期间观察值；另 98 条来自宁德时代报告，币种字段缺失。宁德时代的 98 个候选均为精确期间、合并范围、currency=`None`；其中 48 个是时点事实，`period_start=None` 符合时点期间语义，另外 50 个为带年初起点的发生额事实。币种未知是这 98 条不能比较的直接阻塞项；没有以推测填充 CNY。

默认标题选页取到六份报告的主报表页面；宁德时代 Q3 报表标题解析为 `合并年初到报告期末利润表` 与 `合并年初到报告期末现金流量表`，利润表跨页合并后 72 个候选参与验证，EPS 已能抽取。此次修复关闭“贵州茅台期间精度退化”和“宁德时代零候选”两个技术问题，但不关闭季度数据验收本身。

**P2 整体仍未达到退出标准。** 本轮只通过工程质量门和季度解析回归；160 条季度 no_data 不算匹配通过。20 份年报主要科目 exact match ≥97% 的独立金标准、1,115 条年报 no_data 审阅、13 个年报 mismatch、官方/交易所结构化来源、港股扩样及附注覆盖仍未关闭。

## 十、上交所 XBRL 官方来源有限交叉核验（2026-09-29）

本节记录新增的只读交叉核验适配器和在线数据探针。它验证候选，不将官方值写回 PDF 抽取事实；候选币种缺失仍由共享校验器判为 `no_data`。

### 来源确认与代码范围

- 上交所[公司 XBRL 页面](https://english.sse.com.cn/markets/dataservice/xbrl/companyinfo/)说明：页面数据来自上市公司以 XBRL 格式提交的报告；数据仅供参考，PDF 版本为准；为便于比较，金额由百万元等披露单位换算为基本单位（如元）。
- 页面前端请求上交所 `query.sse.com.cn/commonQuery.do`，本轮在无登录态下实测可访问。`COMMON_MAP_MAXYEAR_L` 可查询每个证券/报表类型的最新年份，三大表通过 `COMMON_MAP_INCOMESTATEMENT_C`、`COMMON_MAP_BALANCESHEET_C`、`COMMON_MAP_CASHFLOW_C` 返回。后缀 `_C` 当前只映射合并口径。
- 新增 [SSE XBRL 适配器](../../backend/app/facts/sse_xbrl.py)：显式映射 8 个主表科目（营业收入、营业总收入、净利润、基本/稀释 EPS、资产总计、负债合计、经营活动现金流），按报告类型构造精确期末和发生额年初起点，复用 `validate_candidate`。先查接口最新年份；该年度无报告数据时记录 `incomplete`，不当作 0 值，也不当作通过。
- 上交所金额用基本单位返回，适配器只把已确认的官方观察值标成 CNY / scale=1。PDF 候选的币种仍完全由原文上下文决定；候选 `currency=None` 时共享校验仍返回 `no_data`，不会用官方币种反向填表。

### 真实请求结果

命令均访问上交所官方接口；输入优先级 JSON 来自本地正式 PDF 生产解析结果。

```powershell
backend/.venv/Scripts/python.exe scripts/p2_sse_xbrl_probe.py `
  --priority backend/var/p2-a-share-quarters-ytd-title-selected-priority.json `
  --output backend/var/p2-sse-xbrl-600519-q1-q3-validation.json `
  --sample 600519-q1-2024.pdf --sample 600519-q3-2024.pdf

backend/.venv/Scripts/python.exe scripts/p2_sse_xbrl_probe.py `
  --priority backend/var/p2-a-share-20-annual-priority.json `
  --output backend/var/p2-sse-xbrl-2023-2024-annual-validation.json `
  --sample 600519-2023-annual.pdf --sample 600519-annual.pdf `
  --sample 601318-2023-annual.pdf --sample 601318-annual.pdf `
  --sample 600036-2023-annual.pdf --sample 600036-annual.pdf `
  --sample 600276-2023-annual.pdf --sample 600276-annual.pdf `
  --sample 600031-2023-annual.pdf --sample 600031-annual.pdf
```

| 数据范围 | reports / candidates | match | mismatch | no_data | incomplete | 退出 |
|---|---:|---:|---:|---:|---:|---:|
| 贵州茅台 2024 Q1/Q3 当前报告期 | 2 / 14 | **14** | 0 | 0 | 0 | 0 |
| 5 家沪市目标公司的 2023/2024 年报 | 10 / 49 | **32** | 0 | **17** | **4** | 1 |

年报 `no_data` 可复核为 15 条母公司精确期间（该接口当前仅提供 `_C` 合并映射）和 2 条仅 YEAR 精度；均没有计入 match。4 份年报级 `incomplete` 是 600519、600036、600276、600031 的 2024 年报告：上交所该证券年度类型最新年份均为 2023。中国平安 601318 的 2024 年报接口可用，6/6 候选 match。`incomplete` 和 `no_data` 使年报命令 exit=1，符合 fail-closed 契约。

最新年度查询实测（`COMMON_MAP_MAXYEAR_L`，报告类型 5000）：

| 证券 | 600519 贵州茅台 | 601318 中国平安 | 600036 招商银行 | 600276 恒瑞医药 | 600031 三一重工 |
|---|---:|---:|---:|---:|---:|
| SSE 年报最新年份 | 2023 | 2024 | 2023 | 2023 | 2023 |

### 新增回归与质量门

- 新增 [适配器回归测试](../../backend/tests/test_facts_sse_xbrl.py)：用 `httpx.MockTransport` 固定请求证券/报告期、字段映射、期间边界、错误证券响应和官方报告年份缺口；另验证已知官方 CNY 观察值不会填充缺币种 PDF 候选。
- 专项测试：`pytest -o addopts='' -q tests/test_facts_sse_xbrl.py` → **8 passed**，1 条既有 Starlette/httpx deprecation warning，0.25 秒。
- 完整 `backend/.venv/Scripts/python.exe -u scripts/dev.py check` → **exit=0**；Ruff 通过，**188 文件**格式检查通过，mypy **145 source files / 0 errors**，**796 passed + 67 PostgreSQL integration passed**，各 1 条既有 Starlette/httpx warning；合并覆盖率 **91.007391%**（5,562 statements / 391 missed / 1,744 branches / 194 partial），高于 89% 门槛。
- `backend/.venv/Scripts/python.exe -m alembic check` → `No new upgrade operations detected.`；`git diff --check` 通过。

**结论：已确认可以从上交所官方 XBRL 页面取到一部分沪市结构化数据，早先“没有官方结构化数据入口”的说法需要收窄；但它不是覆盖完整 A 股的通用数据集。** 本轮只有 5 家沪市样本、49 个年报候选（32 match / 17 no_data / 4 份 2024 年报不可用）和茅台两个季度的 14 条精确 match；尚无深交所同等级来源，也未覆盖母公司报表、20 份年报全体主要科目或附注。因此不关闭 A 股官方来源和 P2 总验收项。
