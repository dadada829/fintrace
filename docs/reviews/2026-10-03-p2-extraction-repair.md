# P2 完整开发基线的确定性抽取修复

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 本地阶段提交：真实主表确定性修复与冻结回归（UTC 09:26:51） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 季度筛查新增真实异值的原PDF行格和词元诊断（UTC 09:45:00） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 人工PDF旧网格和已证明负数修复的原格身份诊断（UTC 10:06:08） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | PDF人工冻结网格两通道硬门：原格复现后完整40表复验（UTC 10:08:31） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | PDF27续表修复证据与人工旧网格差异诊断（UTC 10:11:22） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 跨页负数原证据丢失的真实合并前网格冻结（UTC 10:19:36） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 扩展真实失败和修订2及原主表回归（UTC 10:20:37） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 续页保留修复证据后重验真实40表PDF双通道硬门（UTC 10:20:42） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 3cecf5e 的生产基线 f47fb427 | 全开发统一入口、644 固定事实 | 418 match / 96 mismatch / 130 no_data，业务门失败；原始结果已封存 |
| 2026-10-03 | 当前修复工作树 | 封存首次失败原主表、原页字典、词元及币种声明回归输入（UTC 08:09:33） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 确定性抽取初次 Ruff 自动格式与类型检查（UTC 08:10:08） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 首次全真实原主表抽取回归（UTC 08:11:44） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 修复网格回归加载器元组及深复制后的原主表回归（UTC 08:12:34） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 补修附注格跨界括号并固定原表两个收入身份差异后复验（UTC 08:16:09） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 生产抽取与真实网格资产完整 Ruff 检查（UTC 08:16:12） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 捕获完整基线中实际采用的 SEC 摘要和附注来源（UTC 08:17:42） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 生产及资产 Ruff 自动导入与格式修正（UTC 08:17:48） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 全改动格式修正（UTC 08:17:48） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 来源回归网格去重封存，避免逐案例重复大表（UTC 08:19:07） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 真实主表与实际摘要抢先来源回归（UTC 08:19:13） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 完整生产模块与迁移类型检查（UTC 08:19:15） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 加入真实 SEC 章节标题证据，区分完整管理层复制表与正式主表（UTC 08:22:48） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 真实主表、实际源表排序、章节正文防误判回归复验（UTC 08:22:54） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 生产新增章节识别及回归资产导入和格式修正（UTC 08:24:20） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 新增章节识别及回归资产格式复核（UTC 08:24:20） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 项目既有完整类型检查（UTC 08:24:20） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 确定性抽取修复全量快速单测（UTC 08:24:22） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 静态门补齐线上探针注解及 PDF 测试替身 words 契约，格式修正（UTC 08:27:28） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 项目完整 Ruff 复验（UTC 08:27:29） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 项目完整类型门复验（UTC 08:27:29） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 修正 words 测试替身后全量快速单测复验（UTC 08:27:30） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 项目完整质量门：锁、全范围静态、类型、单元及严格集成合并覆盖率（UTC 08:31:10） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 完整已消费 SEC 原文规则候选排序诊断，不替代真库业务评分（UTC 08:32:51） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 导出排序修正后的项目完整质量门复验（UTC 08:31:33） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 沃尔玛一年内到期债务真实原表边界回归（UTC 09:15:20） | exit 1；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 独立原页检查两条收入指标身份修订证明（UTC 09:19:06） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 独立原生线表行名框与金额框确认修订证明（UTC 09:20:08） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 八份SEC完整原文候选排序复验：一年内到期债务不再抢先（UTC 09:20:38） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 封存候选排序前后证据和当前生产候选在线模型结果（UTC 09:22:55） | exit 0；原输出见同名节 |
| 2026-10-03 | 当前修复工作树 | 完整质量门复验：沃尔玛边界与全部确定性修复（UTC 09:15:59） | exit 0；原输出见同名节 |

## 实际失败与修复范围

失败原文、实际生产网格和候选见 [开发集完整基线](./2026-10-03-p2-development-acceptance.md)
及 [原始评测产物](./p2-development-v1/report.md)。本批只调已消费的开发报告，核心标签和新保留报告不变。

| 发现 | 原始证据与影响 | 修复方式 | 回归输入 |
|---|---|---|---|
| F-A01 | SEC Basic/Diluted、净现金流、债务与税费等原格有明确 XBRL 概念，但标签规则未返回 | 对唯一原格概念确定性映射；一对多仍用标签消歧；直接采用原格期间 | 八份 SEC 原主表网格及冻结事实 |
| F-A02 | 净现金流摘要被结构规则标为主表，早出现而抢先落库 | 主表结构须有独立活动小节，不能只包含三种活动词语 | 原始摘要与主表 |
| F-A03 | “七、1”“四(6),十八(1)”被误判为标签碎片 | 仅数值列前明确附注格式放行，保留其他碎片失败门 | 美的、恒瑞、三一原表 |
| F-A04 | 同表合并/公司两组列仅按期间去重，模型口径也套整表 | 显式列头分别确认 scope，按期间与口径去重，缺列头仍留缺口 | 美的合并及公司原表 |
| F-A05 | 比亚迪本财务报表货币声明未识别，合并主表币种缺失 | 只识别明确的财务报表列报货币声明，保留局部币种优先与未知边界 | 原页 158 声明；普通股与单纯本位币负例 |
| F-A06 | 招行原页括号完整，表格边界把括号切到相邻格 | 唯一原页完整金额词元且数字主体一致才恢复负数；保留原格、坐标与修复证据 | 原页词元与抽表碎格 |
| F-A07 | 沃尔玛“一年内到期的长期债务”与非流动长期债务撞身份，较早行抢先 | 长期债务排除明确 due within one year 标签，不把流动部分写入非流动指标 | 原表 51 的行 28 与行 33、两年度原格 |

候选层与选页诊断用于定位失败；正式业务分数仍由完整统一入口的真实事务、查询和来源审计生成。
以下保留每次命令与原输出。

本批最终候选生产摘要 `6a6510050bc8516c78802d6d2fa0ae70f8878dd4b007b48cdaf8241077ec4cc5`。
完整 `dev.py check` 退出 0：依赖锁、Ruff、173 个来源文件 mypy、单元与真实 PG 集成均通过，
合并分支覆盖率 91%。八份 SEC 完整原文的候选排序检查 352/352 匹配，
当前候选真实在线模型三表原格绑定 61 条、差异 0。候选排序和在线模型不作为核心业务评分。
两条标签身份问题仍需另版修订与确认；完整修复后开发业务评测和首次核心验收尚未完成。

## F-G01：候审标签的营业收入与营业总收入指标身份

原主表回归另外发现三一 2024/2023 两条候审事实把原格“营业总收入”标为 `total_revenue`。
现有词典区分 `total_operating_revenue`（营业总收入）与 `total_revenue`（营业收入）；
原表同页另有“其中：营业收入”行，金额确实不同。生产继续遵守原词典身份，
本批未改核心标签，也未改分母；回归钉住这两条已知标签问题，禁止通过改指标含义追分。
原页值与坐标仍正确。需要单独形成标签修订版本并重新确认，旧候审包不得直接用于最终关闭。

## 封存首次失败原主表、原页字典、词元及币种声明回归输入

- 开始时间（UTC）：`2026-10-03T08:09:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_freeze_development_regressions.py --baseline backend/var/p2-data/development-table-baseline-v1 --out-dir backend/tests/fixtures/p2/development-tables-v1`
- 退出码：`0`

```text
{"manifest_sha256": "6347593897d6f6533b0d7ac4bd66b429bfac299467367b9cf372ffef496d5365", "frozen": [{"file": "aapl-2025.json", "sha256": "6d1837d2e93b4ca6c40ce697b0d59ea819a86f9702ce5d4ae50c1391fae2fc83"}, {"file": "amzn-2025.json", "sha256": "a674fba05733c8cbad8aaa8e489799b28b02b562bbb2b77116f2592e0c1008bd"}, {"file": "ashare-000333-2024.json", "sha256": "d34d202ffe081e8fb879bf5e9228ce78e0aea19ca7ad8b3b2aa7d9d95e0a7b15"}, {"file": "ashare-002594-2024.json", "sha256": "303e8bb5e87de3ca4d65a605edc15df7c0354319c12d029b4884d39e6a08eff2"}, {"file": "ashare-600031-2024.json", "sha256": "fe0109ac8665c55c9386101b46baae119e48e8e8c93312f548f5954ededa0806"}, {"file": "ashare-600036-2024.json", "sha256": "c4c1d419f360c5948ba0cfdda6862884b7df98dfaf9f589136ccc146a93593ab"}, {"file": "ashare-600276-2024.json", "sha256": "59b7b44fd410efe0a33608c887ddce935b6eff57d0d87bd7c927bf373be49eca"}, {"file": "gs-2025.json", "sha256": "89ae116303eb2dfecbdbd70d5e3819713f0e53ebc22b3171b853d3b4de1e130b"}, {"file": "jpm-2025.json", "sha256": "cd83d2b628032197fe1ed1d8686b0ebeefe39be4ec8668cd20b78ec7cc215e04"}, {"file": "meta-2024.json", "sha256": "ba63db63408c67c7d1881c6697751e86d8d27e41d54514b34b9ea4ca51d5847e"}, {"file": "msft-2025.json", "sha256": "230f224045093dccd2e11029fae05b37c15e68c3388656e7fca29408615453d0"}, {"file": "tsla-2024.json", "sha256": "ab1259a942011e48a5002146ecc4c89d32038c04fb76d4d1782e41db07f71558"}, {"file": "wmt-2025.json", "sha256": "c4c033add97caf20d741ed2224e4ac08a8810a03106b14f48175cea40987f5bf"}]}

```

## 确定性抽取初次 Ruff 自动格式与类型检查

- 开始时间（UTC）：`2026-10-03T08:10:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/facts/extractor.py app/facts/authority.py app/facts/pdf_guard.py app/facts/llm_extractor.py app/facts/metric_dict.py app/ingest/normalize.py app/ingest/models.py app/ingest/pdf_numbers.py app/ingest/pdf_tables.py app/ingest/store.py ../scripts/p2_development_tables.py ../scripts/p2_freeze_development_regressions.py`
- 退出码：`0`

```text
4 files reformatted, 8 files left unchanged

```

## 首次全真实原主表抽取回归

- 开始时间（UTC）：`2026-10-03T08:11:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov`
- 退出码：`1`

```text
FFFFFFFFFFFFF..F.                                                        [100%]
================================== FAILURES ===================================
_ test_real_primary_tables_return_all_their_frozen_development_facts[aapl-2025] _

document = 'aapl-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3CDA2340>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[amzn-2025] _

document = 'amzn-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3D7E9530>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-000333-2024] _

document = 'ashare-000333-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
        candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]
        failed = []
        for fact in MANIFEST.facts:
            if fact.document_id != document:
                continue
            matches = []
            for candidate, table in candidates:
                if (
                    candidate.metric_code != fact.metric_code
                    or candidate.scope != fact.scope
                    or candidate.period_type != fact.period_type
                    or candidate.period_end.isoformat() != fact.period_end
                    or (candidate.period_start.isoformat() if candidate.period_start else None)
                    != fact.period_start
                    or candidate.unit != fact.unit
                    or candidate.scale != fact.scale
                    or candidate.currency != fact.currency
                    or candidate.value != Decimal(fact.value)
                ):
                    continue
                for source in fact.sources:
                    if candidate.source_cell != (source.row, source.col):
                        continue
                    if source.page is None:
                        located = table.ordinal == source.table_ordinal
                    else:
                        box = table.cell_bboxes.get(candidate.source_cell)
                        located = table.page_no == source.page and box is not None and all(
                            abs(a - b) <= 0.01
                            for a, b in zip((box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True)
                        )
                    if located:
                        matches.append(candidate)
            if not matches:
                failed.append(fact.case_id)
>       assert not failed, f"原主表仍未返回冻结事实：{failed}"
E       AssertionError: 原主表仍未返回冻结事实：['ashare-000333-2024-accounts_receivable_net-2024', 'ashare-000333-2024-accounts_receivable_net-2023']
E       assert not ['ashare-000333-2024-accounts_receivable_net-2024', 'ashare-000333-2024-accounts_receivable_net-2023']

tests\test_p2_extraction_regressions.py:93: AssertionError
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-002594-2024] _

document = 'ashare-002594-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
        candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]
        failed = []
        for fact in MANIFEST.facts:
            if fact.document_id != document:
                continue
            matches = []
            for candidate, table in candidates:
                if (
                    candidate.metric_code != fact.metric_code
                    or candidate.scope != fact.scope
                    or candidate.period_type != fact.period_type
                    or candidate.period_end.isoformat() != fact.period_end
                    or (candidate.period_start.isoformat() if candidate.period_start else None)
                    != fact.period_start
                    or candidate.unit != fact.unit
                    or candidate.scale != fact.scale
                    or candidate.currency != fact.currency
                    or candidate.value != Decimal(fact.value)
                ):
                    continue
                for source in fact.sources:
                    if candidate.source_cell != (source.row, source.col):
                        continue
                    if source.page is None:
                        located = table.ordinal == source.table_ordinal
                    else:
                        box = table.cell_bboxes.get(candidate.source_cell)
                        located = table.page_no == source.page and box is not None and all(
                            abs(a - b) <= 0.01
                            for a, b in zip((box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True)
                        )
                    if located:
                        matches.append(candidate)
            if not matches:
                failed.append(fact.case_id)
>       assert not failed, f"原主表仍未返回冻结事实：{failed}"
E       AssertionError: 原主表仍未返回冻结事实：['ashare-002594-2024-accounts_receivable_net-2024', 'ashare-002594-2024-accounts_receivable_net-2023']
E       assert not ['ashare-002594-2024-accounts_receivable_net-2024', 'ashare-002594-2024-accounts_receivable_net-2023']

tests\test_p2_extraction_regressions.py:93: AssertionError
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600031-2024] _

document = 'ashare-600031-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
        candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]
        failed = []
        for fact in MANIFEST.facts:
            if fact.document_id != document:
                continue
            matches = []
            for candidate, table in candidates:
                if (
                    candidate.metric_code != fact.metric_code
                    or candidate.scope != fact.scope
                    or candidate.period_type != fact.period_type
                    or candidate.period_end.isoformat() != fact.period_end
                    or (candidate.period_start.isoformat() if candidate.period_start else None)
                    != fact.period_start
                    or candidate.unit != fact.unit
                    or candidate.scale != fact.scale
                    or candidate.currency != fact.currency
                    or candidate.value != Decimal(fact.value)
                ):
                    continue
                for source in fact.sources:
                    if candidate.source_cell != (source.row, source.col):
                        continue
                    if source.page is None:
                        located = table.ordinal == source.table_ordinal
                    else:
                        box = table.cell_bboxes.get(candidate.source_cell)
                        located = table.page_no == source.page and box is not None and all(
                            abs(a - b) <= 0.01
                            for a, b in zip((box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True)
                        )
                    if located:
                        matches.append(candidate)
            if not matches:
                failed.append(fact.case_id)
>       assert not failed, f"原主表仍未返回冻结事实：{failed}"
E       AssertionError: 原主表仍未返回冻结事实：['ashare-600031-2024-accounts_receivable_net-2024', 'ashare-600031-2024-accounts_receivable_net-2023', 'ashare-600031-2024-total_revenue-2024', 'ashare-600031-2024-total_revenue-2023']
E       assert not ['ashare-600031-2024-accounts_receivable_net-2024', 'ashare-600031-2024-accounts_receivable_net-2023', 'ashare-600031-2024-total_revenue-2024', 'ashare-600031-2024-total_revenue-2023']

tests\test_p2_extraction_regressions.py:93: AssertionError
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600036-2024] _

document = 'ashare-600036-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
        candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]
        failed = []
        for fact in MANIFEST.facts:
            if fact.document_id != document:
                continue
            matches = []
            for candidate, table in candidates:
                if (
                    candidate.metric_code != fact.metric_code
                    or candidate.scope != fact.scope
                    or candidate.period_type != fact.period_type
                    or candidate.period_end.isoformat() != fact.period_end
                    or (candidate.period_start.isoformat() if candidate.period_start else None)
                    != fact.period_start
                    or candidate.unit != fact.unit
                    or candidate.scale != fact.scale
                    or candidate.currency != fact.currency
                    or candidate.value != Decimal(fact.value)
                ):
                    continue
                for source in fact.sources:
                    if candidate.source_cell != (source.row, source.col):
                        continue
                    if source.page is None:
                        located = table.ordinal == source.table_ordinal
                    else:
                        box = table.cell_bboxes.get(candidate.source_cell)
                        located = table.page_no == source.page and box is not None and all(
                            abs(a - b) <= 0.01
                            for a, b in zip((box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True)
                        )
                    if located:
                        matches.append(candidate)
            if not matches:
                failed.append(fact.case_id)
>       assert not failed, f"原主表仍未返回冻结事实：{failed}"
E       AssertionError: 原主表仍未返回冻结事实：['ashare-600036-2024-interest_expense-2024', 'ashare-600036-2024-interest_expense-2023']
E       assert not ['ashare-600036-2024-interest_expense-2024', 'ashare-600036-2024-interest_expense-2023']

tests\test_p2_extraction_regressions.py:93: AssertionError
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600276-2024] _

document = 'ashare-600276-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
        candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]
        failed = []
        for fact in MANIFEST.facts:
            if fact.document_id != document:
                continue
            matches = []
            for candidate, table in candidates:
                if (
                    candidate.metric_code != fact.metric_code
                    or candidate.scope != fact.scope
                    or candidate.period_type != fact.period_type
                    or candidate.period_end.isoformat() != fact.period_end
                    or (candidate.period_start.isoformat() if candidate.period_start else None)
                    != fact.period_start
                    or candidate.unit != fact.unit
                    or candidate.scale != fact.scale
                    or candidate.currency != fact.currency
                    or candidate.value != Decimal(fact.value)
                ):
                    continue
                for source in fact.sources:
                    if candidate.source_cell != (source.row, source.col):
                        continue
                    if source.page is None:
                        located = table.ordinal == source.table_ordinal
                    else:
                        box = table.cell_bboxes.get(candidate.source_cell)
                        located = table.page_no == source.page and box is not None and all(
                            abs(a - b) <= 0.01
                            for a, b in zip((box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True)
                        )
                    if located:
                        matches.append(candidate)
            if not matches:
                failed.append(fact.case_id)
>       assert not failed, f"原主表仍未返回冻结事实：{failed}"
E       AssertionError: 原主表仍未返回冻结事实：['ashare-600276-2024-accounts_receivable_net-2024', 'ashare-600276-2024-accounts_receivable_net-2023']
E       assert not ['ashare-600276-2024-accounts_receivable_net-2024', 'ashare-600276-2024-accounts_receivable_net-2023']

tests\test_p2_extraction_regressions.py:93: AssertionError
_ test_real_primary_tables_return_all_their_frozen_development_facts[gs-2025] _

document = 'gs-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3D899800>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[jpm-2025] _

document = 'jpm-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3DC5F240>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[meta-2024] _

document = 'meta-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3DA8B790>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[msft-2025] _

document = 'msft-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3DA5A250>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[tsla-2024] _

document = 'tsla-2024'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3DD1D710>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_real_primary_tables_return_all_their_frozen_development_facts[wmt-2025] _

document = 'wmt-2025'

    @pytest.mark.parametrize("document", DOCUMENTS)
    def test_real_primary_tables_return_all_their_frozen_development_facts(document):
        record = fixture(document)
        tables = tables_for(record)
>       candidates = [
            (candidate, table)
            for table, scope in tables
            for candidate in extract_table(table, scope=scope).candidates
        ]

tests\test_p2_extraction_regressions.py:54: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_p2_extraction_regressions.py:57: in <listcomp>
    for candidate in extract_table(table, scope=scope).candidates
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\extractor.py:435: in extract_table
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\periods.py:578: in detect_period_columns
    contexts = {
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

.0 = <dict_itemiterator object at 0x000001BC3DA8B790>

    contexts = {
        context
        for (row, column), context in table.cell_periods.items()
        if column == col
        and context[0][:4] == str(period.period_end.year)
>       and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    }
E   TypeError: unhashable type: 'list'

app\ingest\periods.py:583: TypeError
_ test_negative_cell_repair_requires_unique_complete_original_word_and_records_proof _

    def test_negative_cell_repair_requires_unique_complete_original_word_and_records_proof():
        record = fixture("ashare-600036-2024")
        table = restored_table(record["tables"][1]["table"])
        cell = (14, 2)
        original = table.grid[cell[0]][cell[1]]
        box = table.cell_bboxes[cell]
        repair_pdf_numeric_cells(table, [])
        assert table.grid[cell[0]][cell[1]] == original
        words = record["original_pages"][str(table.page_no)]["words"]
        repair_pdf_numeric_cells(table, words)
        assert table.grid[cell[0]][cell[1]] == "(162,994)"
        assert table.raw_text_at(*cell) == original and table.cell_bboxes[cell] == box
        assert table.numeric_cell_repairs
        import uuid
    
        stored = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        assert stored["extract_quality"]["numeric_cell_repairs"] == table.numeric_cell_repairs
        table = restored_table(record["tables"][1]["table"])
        repair_pdf_numeric_cells(table, words + words)
>       assert table.grid[cell[0]][cell[1]] == original
E       AssertionError: assert '(162,994)' == '162,994) ('
E         
E         - 162,994) (
E         ?         --
E         + (162,994)
E         ? +

tests\test_p2_extraction_regressions.py:140: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[aapl-2025]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[amzn-2025]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-000333-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-002594-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600031-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600036-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600276-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[gs-2025]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[jpm-2025]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[meta-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[msft-2025]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[tsla-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[wmt-2025]
FAILED tests/test_p2_extraction_regressions.py::test_negative_cell_repair_requires_unique_complete_original_word_and_records_proof

```

## 修复网格回归加载器元组及深复制后的原主表回归

- 开始时间（UTC）：`2026-10-03T08:12:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov --tb=short`
- 退出码：`1`

```text
....FF...........                                                        [100%]
================================== FAILURES ===================================
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600031-2024] _
tests\test_p2_extraction_regressions.py:93: in test_real_primary_tables_return_all_their_frozen_development_facts
    assert not failed, f"原主表仍未返回冻结事实：{failed}"
E   AssertionError: 原主表仍未返回冻结事实：['ashare-600031-2024-total_revenue-2024', 'ashare-600031-2024-total_revenue-2023']
E   assert not ['ashare-600031-2024-total_revenue-2024', 'ashare-600031-2024-total_revenue-2023']
_ test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600036-2024] _
tests\test_p2_extraction_regressions.py:93: in test_real_primary_tables_return_all_their_frozen_development_facts
    assert not failed, f"原主表仍未返回冻结事实：{failed}"
E   AssertionError: 原主表仍未返回冻结事实：['ashare-600036-2024-interest_expense-2024', 'ashare-600036-2024-interest_expense-2023']
E   assert not ['ashare-600036-2024-interest_expense-2024', 'ashare-600036-2024-interest_expense-2023']
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600031-2024]
FAILED tests/test_p2_extraction_regressions.py::test_real_primary_tables_return_all_their_frozen_development_facts[ashare-600036-2024]

```

## 补修附注格跨界括号并固定原表两个收入身份差异后复验

- 开始时间（UTC）：`2026-10-03T08:16:09+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov --tb=short`
- 退出码：`0`

```text
..................                                                       [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 生产抽取与真实网格资产完整 Ruff 检查

- 开始时间（UTC）：`2026-10-03T08:16:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`1`

```text
I001 [*] Import block is un-sorted or un-formatted
  --> app\facts\authority.py:3:1
   |
 1 |   """写侧与读侧共用的事实权威度定义。"""
 2 |
 3 | / from __future__ import annotations
 4 | |
 5 | | import re
 6 | |
 7 | | from app.facts.models import FactCandidate
 8 | | from app.ingest.models import StatementKind, TableData
 9 | | from app.ingest.statements import STATEMENT_TITLE as _STATEMENT
10 | | from app.ingest.normalize import parse_number
   | |_____________________________________________^
11 |
12 |   AUTHORITY_RANK = {"official": 4, "statement": 3, "note": 2, "mda": 1, "unknown": 0}
   |
help: Organize imports
   |
8  | from app.ingest.models import StatementKind, TableData
9  + from app.ingest.normalize import parse_number
10 | from app.ingest.statements import STATEMENT_TITLE as _STATEMENT
   - from app.ingest.normalize import parse_number
11 |
   |

E501 Line too long (117 > 100)
   --> tests\test_p2_extraction_regressions.py:104:101
    |
102 | def test_mixed_consolidated_and_parent_columns_ground_separately_for_both_channels():
103 |     table, scope = tables_for(fixture("ashare-000333-2024"))[0]
104 |     candidates = [c for c in extract_table(table, scope=scope).candidates if c.metric_code == "cash_and_equivalents"]
    |                                                                                                     ^^^^^^^^^^^^^^^^^
105 |     assert {(c.scope, c.period_end.year, c.value) for c in candidates} == {
106 |         (Scope.CONSOLIDATED, 2024, Decimal("140410308")),
    |

E501 Line too long (103 > 100)
   --> tests\test_p2_extraction_regressions.py:134:101
    |
132 |     gold = next(f for f in MANIFEST.facts if f.case_id == "ashare-600031-2024-total_revenue-2024")
133 |     assert current["total_operating_revenue"].value == Decimal(gold.value)
134 |     assert current["total_operating_revenue"].source_cell == (gold.sources[0].row, gold.sources[0].col)
    |                                                                                                     ^^^
135 |     assert current["total_revenue"].value == Decimal("77773391")
136 |     assert current["total_revenue"].value != Decimal(gold.value)
    |

E501 Line too long (103 > 100)
   --> tests\test_p2_extraction_regressions.py:163:101
    |
161 | def test_real_regression_input_bytes_remain_frozen():
162 |     for record in json.loads((FIXTURES / "ledger.json").read_bytes()):
163 |         assert hashlib.sha256((FIXTURES / record["file"]).read_bytes()).hexdigest() == record["sha256"]
    |                                                                                                     ^^^

Found 4 errors.
[*] 1 fixable with the `--fix` option.

```

## 捕获完整基线中实际采用的 SEC 摘要和附注来源

- 开始时间（UTC）：`2026-10-03T08:17:42+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_capture_authority_regressions.py --out-dir backend/tests/fixtures/p2/development-tables-v1`
- 退出码：`0`

```text
{"captured_cases": 41, "artifact": "backend/tests/fixtures/p2/development-tables-v1/authority-comparisons.json", "manifest_sha256": "6347593897d6f6533b0d7ac4bd66b429bfac299467367b9cf372ffef496d5365"}

```

## 生产及资产 Ruff 自动导入与格式修正

- 开始时间（UTC）：`2026-10-03T08:17:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix app/facts/authority.py tests/test_p2_extraction_regressions.py ../scripts/p2_capture_authority_regressions.py`
- 退出码：`1`

```text
E501 Line too long (117 > 100)
   --> tests\test_p2_extraction_regressions.py:104:101
    |
102 | def test_mixed_consolidated_and_parent_columns_ground_separately_for_both_channels():
103 |     table, scope = tables_for(fixture("ashare-000333-2024"))[0]
104 |     candidates = [c for c in extract_table(table, scope=scope).candidates if c.metric_code == "cash_and_equivalents"]
    |                                                                                                     ^^^^^^^^^^^^^^^^^
105 |     assert {(c.scope, c.period_end.year, c.value) for c in candidates} == {
106 |         (Scope.CONSOLIDATED, 2024, Decimal("140410308")),
    |

E501 Line too long (103 > 100)
   --> tests\test_p2_extraction_regressions.py:134:101
    |
132 |     gold = next(f for f in MANIFEST.facts if f.case_id == "ashare-600031-2024-total_revenue-2024")
133 |     assert current["total_operating_revenue"].value == Decimal(gold.value)
134 |     assert current["total_operating_revenue"].source_cell == (gold.sources[0].row, gold.sources[0].col)
    |                                                                                                     ^^^
135 |     assert current["total_revenue"].value == Decimal("77773391")
136 |     assert current["total_revenue"].value != Decimal(gold.value)
    |

E501 Line too long (103 > 100)
   --> tests\test_p2_extraction_regressions.py:163:101
    |
161 | def test_real_regression_input_bytes_remain_frozen():
162 |     for record in json.loads((FIXTURES / "ledger.json").read_bytes()):
163 |         assert hashlib.sha256((FIXTURES / record["file"]).read_bytes()).hexdigest() == record["sha256"]
    |                                                                                                     ^^^

E501 Line too long (105 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:34:101
   |
32 |         if not document.previously_consumed or document.split != "development":
33 |             raise ValueError("不得消费未见保留报告")
34 |         parsed = parse_document(document.artifact.read(ROOT), filename=Path(document.artifact.path).name)
   |                                                                                                     ^^^^^
35 |         tables = {t.ordinal: t for t in parsed.tables}
36 |         for gold in manifest.facts:
   |

E501 Line too long (103 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:37:101
   |
35 |         tables = {t.ordinal: t for t in parsed.tables}
36 |         for gold in manifest.facts:
37 |             if gold.document_id != document.document_id or cases[gold.case_id]["status"] != "mismatch":
   |                                                                                                     ^^^
38 |                 continue
39 |             expected = gold.model_dump()
   |

E501 Line too long (110 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:48:101
   |
46 |                 None,
47 |             )
48 |             if actual is None or actual["source"]["table_ordinal"] in {s.table_ordinal for s in gold.sources}:
   |                                                                                                     ^^^^^^^^^^
49 |                 continue
50 |             primary = tables[gold.sources[0].table_ordinal]
   |

E501 Line too long (116 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:61:101
   |
59 |     target = args.out_dir / "authority-comparisons.json"
60 |     with target.open("x", encoding="utf-8", newline="\n") as stream:
61 |         stream.write(json.dumps({"manifest_sha256": digest, "cases": records}, ensure_ascii=False, indent=2) + "\n")
   |                                                                                                     ^^^^^^^^^^^^^^^^
62 |     ledger = args.out_dir / "ledger.json"
63 |     records_hash = json.loads(ledger.read_bytes())
   |

E501 Line too long (105 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:64:101
   |
62 |     ledger = args.out_dir / "ledger.json"
63 |     records_hash = json.loads(ledger.read_bytes())
64 |     records_hash.append({"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
   |                                                                                                     ^^^^^
65 |     ledger.write_text(json.dumps(records_hash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
66 |     print(json.dumps({"captured_cases":len(records), "artifact":target.as_posix(), "manifest_sha256":digest},ensure_ascii=False))
   |

E501 Line too long (116 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:65:101
   |
63 |     records_hash = json.loads(ledger.read_bytes())
64 |     records_hash.append({"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
65 |     ledger.write_text(json.dumps(records_hash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
   |                                                                                                     ^^^^^^^^^^^^^^^^
66 |     print(json.dumps({"captured_cases":len(records), "artifact":target.as_posix(), "manifest_sha256":digest},ensure_ascii=False))
67 |     return 0
   |

E501 Line too long (129 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:66:101
   |
64 |     records_hash.append({"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
65 |     ledger.write_text(json.dumps(records_hash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
66 |     print(json.dumps({"captured_cases":len(records), "artifact":target.as_posix(), "manifest_sha256":digest},ensure_ascii=False))
   |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
67 |     return 0
   |

Found 11 errors (1 fixed, 10 remaining).

```

## 全改动格式修正

- 开始时间（UTC）：`2026-10-03T08:17:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/facts/extractor.py app/facts/authority.py app/facts/pdf_guard.py app/facts/llm_extractor.py app/facts/metric_dict.py app/ingest/normalize.py app/ingest/models.py app/ingest/pdf_numbers.py app/ingest/pdf_tables.py app/ingest/store.py tests/test_p2_extraction_regressions.py ../scripts/p2_development_tables.py ../scripts/p2_freeze_development_regressions.py ../scripts/p2_capture_authority_regressions.py`
- 退出码：`0`

```text
2 files reformatted, 12 files left unchanged

```

## 来源回归网格去重封存，避免逐案例重复大表

- 开始时间（UTC）：`2026-10-03T08:19:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_capture_authority_regressions.py --out-dir backend/var/p2-data/authority-regressions-v2`
- 退出码：`0`

```text
{"captured_cases": 41, "artifact": "backend/var/p2-data/authority-regressions-v2/authority-comparisons.json", "manifest_sha256": "6347593897d6f6533b0d7ac4bd66b429bfac299467367b9cf372ffef496d5365"}

```

## 真实主表与实际摘要抢先来源回归

- 开始时间（UTC）：`2026-10-03T08:19:13+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov --tb=short`
- 退出码：`1`

```text
..................F                                                      [100%]
================================== FAILURES ===================================
__ test_actual_summary_and_note_winners_no_longer_outrank_primary_statements __
tests\test_p2_extraction_regressions.py:199: in test_actual_summary_and_note_winners_no_longer_outrank_primary_statements
    assert not failed, failed
E   AssertionError: [('meta-2024-operating_income-2024-12-31', 'meta-2024:9'), ('meta-2024-operating_income-2023-12-31', 'meta-2024:9'), (...('meta-2024-income_tax_expense-2023-12-31', 'meta-2024:9'), ('meta-2024-income_tax_expense-2022-12-31', 'meta-2024:9')]
E   assert not [('meta-2024-operating_income-2024-12-31', 'meta-2024:9'), ('meta-2024-operating_income-2023-12-31', 'meta-2024:9'), (...('meta-2024-income_tax_expense-2023-12-31', 'meta-2024:9'), ('meta-2024-income_tax_expense-2022-12-31', 'meta-2024:9')]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p2_extraction_regressions.py::test_actual_summary_and_note_winners_no_longer_outrank_primary_statements

```

## 完整生产模块与迁移类型检查

- 开始时间（UTC）：`2026-10-03T08:19:15+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app migrations`
- 退出码：`0`

```text
pyproject.toml: note: unused section(s): module = ['tests', 'tests.*']
Success: no issues found in 116 source files

```

## 加入真实 SEC 章节标题证据，区分完整管理层复制表与正式主表

- 开始时间（UTC）：`2026-10-03T08:22:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_capture_authority_regressions.py --out-dir backend/var/p2-data/authority-regressions-v3`
- 退出码：`0`

```text
{"captured_cases": 41, "artifact": "backend/var/p2-data/authority-regressions-v3/authority-comparisons.json", "manifest_sha256": "6347593897d6f6533b0d7ac4bd66b429bfac299467367b9cf372ffef496d5365"}

```

## 真实主表、实际源表排序、章节正文防误判回归复验

- 开始时间（UTC）：`2026-10-03T08:22:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov --tb=short`
- 退出码：`0`

```text
....................                                                     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 生产新增章节识别及回归资产导入和格式修正

- 开始时间（UTC）：`2026-10-03T08:24:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix app/ingest/parser.py tests/test_p2_extraction_regressions.py ../scripts/p2_capture_authority_regressions.py`
- 退出码：`1`

```text
E501 Line too long (106 > 100)
  --> tests\test_p2_extraction_regressions.py:30:101
   |
28 | FIXTURES = ROOT / "backend/tests/fixtures/p2/development-tables-v1"
29 | MANIFEST = load_manifest(ROOT / "docs/reviews/p2-development-v1/manifest.json")[0]
30 | DOCUMENTS = [p.stem for p in FIXTURES.glob("*.json") if p.stem not in {"ledger", "authority-comparisons"}]
   |                                                                                                     ^^^^^^

E501 Line too long (117 > 100)
   --> tests\test_p2_extraction_regressions.py:207:101
    |
205 |     actual_heading = captured["section_contexts"]["meta-2024:9"]
206 |     assert section_authority(actual_heading) == "mda"
207 |     assert section_authority('See Note 13 in Part II, Item 8, "Financial Statements and Supplementary Data"') is None
    |                                                                                                     ^^^^^^^^^^^^^^^^^
208 |     assert section_authority("Item 8. Financial Statements and Supplementary Data") == "unknown"
    |

E501 Line too long (101 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:81:101
   |
79 |             )
80 |             other_tables[f"{document.document_id}:{other.ordinal}"] = encoded(asdict(other))
81 |             section_contexts[f"{document.document_id}:{other.ordinal}"] = contexts.get(other.ordinal)
   |                                                                                                     ^
82 |     target = args.out_dir / "authority-comparisons.json"
83 |     with target.open("x", encoding="utf-8", newline="\n") as stream:
   |

E501 Line too long (130 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_capture_authority_regressions.py:86:101
   |
84 |         stream.write(
85 |             json.dumps(
86 |                 {"manifest_sha256": digest, "cases": records, "other_tables": other_tables, "section_contexts": section_contexts},
   |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
87 |                 ensure_ascii=False,
88 |                 indent=2,
   |

Found 7 errors (3 fixed, 4 remaining).

```

## 新增章节识别及回归资产格式复核

- 开始时间（UTC）：`2026-10-03T08:24:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/ingest/parser.py app/ingest/html_authority.py tests/test_p2_extraction_regressions.py ../scripts/p2_capture_authority_regressions.py`
- 退出码：`0`

```text
2 files reformatted, 2 files left unchanged

```

## 项目既有完整类型检查

- 开始时间（UTC）：`2026-10-03T08:24:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:27: error: Function is missing a type annotation  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:31: error: Function is missing a type annotation  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:55: error: Function is missing a type annotation  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:68: error: Function is missing a return type annotation  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:97: error: Function is missing a type annotation  [no-untyped-def]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 5 errors in 1 file (checked 173 source files)

```

## 确定性抽取修复全量快速单测

- 开始时间（UTC）：`2026-10-03T08:24:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest -m 'not integration' -q --no-cov --tb=short`
- 退出码：`1`

```text
........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 21%]
........................................................................ [ 28%]
........................................................................ [ 35%]
........................................................................ [ 42%]
........................................................................ [ 49%]
................................FFF.FF.................................. [ 56%]
...............................F........................................ [ 63%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 84%]
........................................................................ [ 91%]
........................................................................ [ 98%]
....................                                                     [100%]
================================== FAILURES ===================================
_______ TestOrdinalIsDocumentScoped.test_ordinals_continue_across_pages _______
tests\test_ingest_pdf_tables.py:101: in test_ordinals_continue_across_pages
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
_____ TestOrdinalIsDocumentScoped.test_page_no_and_extractor_are_recorded _____
tests\test_ingest_pdf_tables.py:108: in test_page_no_and_extractor_are_recorded
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
________ TestOrdinalIsDocumentScoped.test_pages_carry_text_layer_flag _________
tests\test_ingest_pdf_tables.py:121: in test_pages_carry_text_layer_flag
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
_ test_report_currency_preserves_nearer_local_currency_hint[Amounts in US dollars-USD] _
tests\test_ingest_pdf_tables.py:212: in test_report_currency_preserves_nearer_local_currency_hint
    result = extract_pages(b"%PDF-1.7", filename="currency-context.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
_____ test_report_currency_preserves_nearer_local_currency_hint[None-HKD] _____
tests\test_ingest_pdf_tables.py:212: in test_report_currency_preserves_nearer_local_currency_hint
    result = extract_pages(b"%PDF-1.7", filename="currency-context.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
__________ TestWiringInParser.test_pdf_path_inherits_from_page_text ___________
tests\test_ingest_unit_inherit.py:391: in test_pdf_path_inherits_from_page_text
    result = parse_pdf(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\parser.py:266: in parse_pdf
    else extract_pages(data, filename=filename)
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:223: in extract_pages
    repair_pdf_numeric_cells(table, words)
app\ingest\pdf_numbers.py:17: in repair_pdf_numeric_cells
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_numbers.py:17: in <listcomp>
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
                                                                            ^^^^^^^
E   IndexError: string index out of range
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_ordinals_continue_across_pages
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_page_no_and_extractor_are_recorded
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_pages_carry_text_layer_flag
FAILED tests/test_ingest_pdf_tables.py::test_report_currency_preserves_nearer_local_currency_hint[Amounts in US dollars-USD]
FAILED tests/test_ingest_pdf_tables.py::test_report_currency_preserves_nearer_local_currency_hint[None-HKD]
FAILED tests/test_ingest_unit_inherit.py::TestWiringInParser::test_pdf_path_inherits_from_page_text

```

## 静态门补齐线上探针注解及 PDF 测试替身 words 契约，格式修正

- 开始时间（UTC）：`2026-10-03T08:27:28+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_llm_live_acceptance.py app/ingest/pdf_numbers.py tests/test_ingest_pdf_tables.py tests/test_ingest_unit_inherit.py`
- 退出码：`0`

```text
4 files left unchanged

```

## 项目完整 Ruff 复验

- 开始时间（UTC）：`2026-10-03T08:27:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 项目完整类型门复验

- 开始时间（UTC）：`2026-10-03T08:27:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`0`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 173 source files

```

## 修正 words 测试替身后全量快速单测复验

- 开始时间（UTC）：`2026-10-03T08:27:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest -m 'not integration' -q --no-cov --tb=short`
- 退出码：`0`

```text
........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 21%]
........................................................................ [ 28%]
........................................................................ [ 35%]
........................................................................ [ 42%]
........................................................................ [ 49%]
........................................................................ [ 56%]
........................................................................ [ 63%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 84%]
........................................................................ [ 91%]
........................................................................ [ 98%]
....................                                                     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 项目完整质量门：锁、全范围静态、类型、单元及严格集成合并覆盖率

- 开始时间（UTC）：`2026-10-03T08:31:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`

```text
Resolved 104 packages in 1ms
RUF022 [*] `__all__` is not sorted
   --> app\facts\extractor.py:719:11
    |
719 |   __all__ = [
    |  ___________^
720 | |     "ExtractionResult",
721 | |     "detect_document_scope",
722 | |     "detect_scope",
723 | |     "extract_facts",
724 | |     "extract_table",
725 | |     "resolve_scopes",
726 | |     "resolve_column_scopes",
727 | | ]
    | |_^
help: Apply an isort-style sorting to `__all__`
    |
724 |     "extract_table",
725 +     "resolve_column_scopes",
726 |     "resolve_scopes",
    -     "resolve_column_scopes",
727 | ]
    |

Found 1 error.
[*] 1 fixable with the `--fix` option.

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts

```

## 完整已消费 SEC 原文规则候选排序诊断，不替代真库业务评分

- 开始时间（UTC）：`2026-10-03T08:32:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/check-sec-candidate-order.py`
- 退出码：`0`

```text
{"document": "aapl-2025", "candidate_layer": {"match": 47}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "msft-2025", "candidate_layer": {"match": 53}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "jpm-2025", "candidate_layer": {"match": 30}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "tsla-2024", "candidate_layer": {"match": 49}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "amzn-2025", "candidate_layer": {"match": 44}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "gs-2025", "candidate_layer": {"match": 32}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "meta-2024", "candidate_layer": {"match": 46}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "wmt-2025", "candidate_layer": {"match": 49, "mismatch": 2}, "failed": [{"case_id": "wmt-2025-long_term_debt-2025-01-31", "status": "mismatch", "expected": {"case_id": "wmt-2025-long_term_debt-2025-01-31", "document_id": "wmt-2025", "metric_code": "long_term_debt", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2025-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "value": "33401", "availability": "available", "unavailable_reason": null, "sources": [{"table_ordinal": 51, "row": 33, "col": 6, "page": null, "bbox": null}], "annotation_origin": "独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认"}, "actual_first": {"metric_code": "long_term_debt", "value": "2598", "source_table_ordinal": 51, "source_cell": [28, 6], "label": "Long-term debt due within one year", "header_path": [], "period_end": "2025-01-31", "period_start": null, "period_type": "point_in_time", "scope": "consolidated", "unit": "million", "scale": 1000000, "currency": "USD", "extractor": "rule", "period_precision": "exact", "unit_source": "table", "confidence": "0.9", "xbrl_agreement": "no_data", "source_authority": "statement", "source_format": "html_table", "source_concept": "LongTermDebtCurrent"}, "other": [{"metric_code": "long_term_debt", "value": "33401", "source_table_ordinal": 51, "source_cell": [33, 6], "label": "Long-term debt", "header_path": [], "period_end": "2025-01-31", "period_start": null, "period_type": "point_in_time", "scope": "consolidated", "unit": "million", "scale": 1000000, "currency": "USD", "extractor": "rule", "period_precision": "exact", "unit_source": "table", "confidence": "0.9", "xbrl_agreement": "no_data", "source_authority": "statement", "source_format": "html_table", "source_concept": "LongTermDebtNoncurrent"}]}, {"case_id": "wmt-2025-long_term_debt-2024-01-31", "status": "mismatch", "expected": {"case_id": "wmt-2025-long_term_debt-2024-01-31", "document_id": "wmt-2025", "metric_code": "long_term_debt", "scope": "consolidated", "period_type": "point_in_time", "period_start": null, "period_end": "2024-01-31", "unit": "million", "scale": 1000000, "currency": "USD", "value": "36132", "availability": "available", "unavailable_reason": null, "sources": [{"table_ordinal": 51, "row": 33, "col": 12, "page": null, "bbox": null}], "annotation_origin": "独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认"}, "actual_first": {"metric_code": "long_term_debt", "value": "3447", "source_table_ordinal": 51, "source_cell": [28, 12], "label": "Long-term debt due within one year", "header_path": [], "period_end": "2024-01-31", "period_start": null, "period_type": "point_in_time", "scope": "consolidated", "unit": "million", "scale": 1000000, "currency": "USD", "extractor": "rule", "period_precision": "exact", "unit_source": "table", "confidence": "0.9", "xbrl_agreement": "no_data", "source_authority": "statement", "source_format": "html_table", "source_concept": "LongTermDebtCurrent"}, "other": [{"metric_code": "long_term_debt", "value": "36132", "source_table_ordinal": 51, "source_cell": [33, 12], "label": "Long-term debt", "header_path": [], "period_end": "2024-01-31", "period_start": null, "period_type": "point_in_time", "scope": "consolidated", "unit": "million", "scale": 1000000, "currency": "USD", "extractor": "rule", "period_precision": "exact", "unit_source": "table", "confidence": "0.9", "xbrl_agreement": "no_data", "source_authority": "statement", "source_format": "html_table", "source_concept": "LongTermDebtNoncurrent"}]}], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}

```

## 导出排序修正后的项目完整质量门复验

- 开始时间（UTC）：`2026-10-03T08:31:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`

```text
Resolved 104 packages in 1ms
All checks passed!
258 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 173 source files
........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 21%]
........................................................................ [ 28%]
........................................................................ [ 35%]
........................................................................ [ 42%]
........................................................................ [ 49%]
........................................................................ [ 56%]
........................................................................ [ 63%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 84%]
........................................................................ [ 91%]
........................................................................ [ 98%]
....................                                                     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150    115     54      0    17%   100, 108-130, 137-151, 169-182, 202-447, 460-514, 536-550
app\facts\extractor.py                284      5    150      4    98%   261, 295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     21     26      2    60%   67-77, 90, 94, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-334, 337-345, 348-416
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      4     58      2    96%   247, 299-301
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              131     24     46      7    80%   47-53, 100, 175, 178-204, 240, 253, 262, 268, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   130, 275-389, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    906   2038    211    84%
1028 passed, 83 deselected, 1 warning in 126.33s (0:02:06)
........................................................................ [ 86%]
...........                                                              [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                284      4    150      3    98%   295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      2     58      2    98%   247, 300
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              131     19     46      5    84%   100, 178-204, 240, 253, 262, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   130, 321-333, 370->373, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    459   2038    234    91%
83 passed, 1028 deselected, 1 warning in 167.80s (0:02:47)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                284      4    150      3    98%   295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      2     58      2    98%   247, 300
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              131     19     46      5    84%   100, 178-204, 240, 253, 262, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   130, 321-333, 370->373, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    459   2038    234    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 沃尔玛一年内到期债务真实原表边界回归

- 开始时间（UTC）：`2026-10-03T09:15:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extraction_regressions.py -q --no-cov`
- 退出码：`1`

```text
...............F.....                                                    [100%]
================================== FAILURES ===================================
_ test_walmart_current_maturities_do_not_compete_with_noncurrent_long_term_debt _

    def test_walmart_current_maturities_do_not_compete_with_noncurrent_long_term_debt():
        table, scope = next((t, s) for t, s in tables_for(fixture("wmt-2025")) if t.ordinal == 51)
        assert "due within one year" in table.grid[28][0].lower()
        candidates = [
            c for c in extract_table(table, scope=scope).candidates if c.metric_code == "long_term_debt"
        ]
>       assert {(c.period_end.year, c.value, c.source_cell) for c in candidates} == {
            (2025, Decimal("33401"), (33, 3)),
            (2024, Decimal("36132"), (33, 5)),
        }
E       AssertionError: assert {(2024, Decim...1'), (33, 6))} == {(2024, Decim...1'), (33, 3))}
E         
E         Extra items in the left set:
E         (2024, Decimal('36132'), (33, 12))
E         (2025, Decimal('33401'), (33, 6))
E         Extra items in the right set:
E         (2024, Decimal('36132'), (33, 5))
E         (2025, Decimal('33401'), (33, 3))
E         Use -v to get more diff

tests\test_p2_extraction_regressions.py:151: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p2_extraction_regressions.py::test_walmart_current_maturities_do_not_compete_with_noncurrent_long_term_debt

```

## 独立原页检查两条收入指标身份修订证明

- 开始时间（UTC）：`2026-10-03T09:19:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/prepare-label-correction-proof.py`
- 退出码：`0`

```text
{"case_id": "ashare-600031-2024-total_revenue-2024", "label": "营业总收入", "source": {"table_ordinal": 170, "row": 1, "col": 2, "page": 94, "bbox": [359.34999084472656, 497.46998596191406, 444.3399963378906, 511.62998962402344]}, "original_word": "78,383,379", "native_cell_text": "78,383,379", "strategy": "lines", "header_words": [[379.2699890136719, 485.158935546875, 400.3899841308594, 495.71893310546875, "2024", 9, 4, 0], [465.3399963378906, 485.158935546875, 486.4599914550781, 495.71893310546875, "2023", 9, 5, 0]], "scope_region_y_min": 437.0389404296875, "statement_opening": "合并利润表 \n2024 年1—12 月 \n单位：千元  币种：人民币 \n项目 \n附注 \n2024 年度 \n2023 年度 \n一、营业总收入 \n \n78,383,379 \n74,018,936 \n其中：营业收入 \n七、54 \n77,773,391 \n73,221,725 \n利息收入 \n \n609,988 \n797,211 \n已赚保费 \n \n \n \n手续费及佣金收入 \n \n \n \n二、营业总成本 \n \n71,954,609 \n68,020,998 \n其中：营业成本 \n七、54 \n57,216,959 \n54,051,053 \n利息支出 \n \n256,435 \n377,252 \n手续费及佣金支出 \n \n6,996 \n14,421 \n退保金 \n \n \n \n赔付支出净额 \n \n \n \n提取保险责任准备金净额 \n \n \n \n保单红利支出 \n \n \n \n分保费用 \n \n \n \n税金及附加 \n七、55 \n431,159 \n423,706 \n销售费用 \n七、56 \n5,464,214 \n5,101,926 \n管理费用 \n七、57 \n2,996,449 \n2,650,981 \n研发费用 \n七、58 \n5,380,621 \n5,864,595 \n财务费用 \n七、59 \n201,776 \n-462,936 \n", "unit": "千", "scale": 1000, "currency_evidence": "原页明确人民币单位声明"}
{"case_id": "ashare-600031-2024-total_revenue-2023", "label": "营业总收入", "source": {"table_ordinal": 170, "row": 1, "col": 3, "page": 94, "bbox": [444.3399963378906, 497.46998596191406, 531.0542791457403, 511.62998962402344]}, "original_word": "74,018,936", "native_cell_text": "74,018,936", "strategy": "lines", "header_words": [[379.2699890136719, 485.158935546875, 400.3899841308594, 495.71893310546875, "2024", 9, 4, 0], [465.3399963378906, 485.158935546875, 486.4599914550781, 495.71893310546875, "2023", 9, 5, 0]], "scope_region_y_min": 437.0389404296875, "statement_opening": "合并利润表 \n2024 年1—12 月 \n单位：千元  币种：人民币 \n项目 \n附注 \n2024 年度 \n2023 年度 \n一、营业总收入 \n \n78,383,379 \n74,018,936 \n其中：营业收入 \n七、54 \n77,773,391 \n73,221,725 \n利息收入 \n \n609,988 \n797,211 \n已赚保费 \n \n \n \n手续费及佣金收入 \n \n \n \n二、营业总成本 \n \n71,954,609 \n68,020,998 \n其中：营业成本 \n七、54 \n57,216,959 \n54,051,053 \n利息支出 \n \n256,435 \n377,252 \n手续费及佣金支出 \n \n6,996 \n14,421 \n退保金 \n \n \n \n赔付支出净额 \n \n \n \n提取保险责任准备金净额 \n \n \n \n保单红利支出 \n \n \n \n分保费用 \n \n \n \n税金及附加 \n七、55 \n431,159 \n423,706 \n销售费用 \n七、56 \n5,464,214 \n5,101,926 \n管理费用 \n七、57 \n2,996,449 \n2,650,981 \n研发费用 \n七、58 \n5,380,621 \n5,864,595 \n财务费用 \n七、59 \n201,776 \n-462,936 \n", "unit": "千", "scale": 1000, "currency_evidence": "原页明确人民币单位声明"}
{"file": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p2-data\\core-label-corrections-draft-v2.json", "sha256": "76588c39f4e7484e8931cfe7688a65c8c0759df2d38107778fbe33c5dbf146d4", "corrections": 2}

```

## 独立原生线表行名框与金额框确认修订证明

- 开始时间（UTC）：`2026-10-03T09:20:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/prepare-label-correction-proof.py`
- 退出码：`0`

```text
{"case_id": "ashare-600031-2024-total_revenue-2024", "label": "营业总收入", "source": {"table_ordinal": 170, "row": 1, "col": 2, "page": 94, "bbox": [359.34999084472656, 497.46998596191406, 444.3399963378906, 511.62998962402344]}, "original_word": "78,383,379", "native_cell_text": "78,383,379", "strategy": "lines", "header_words": [[379.2699890136719, 485.158935546875, 400.3899841308594, 495.71893310546875, "2024", 9, 4, 0], [465.3399963378906, 485.158935546875, 486.4599914550781, 495.71893310546875, "2023", 9, 5, 0]], "scope_region_y_min": 437.0389404296875, "statement_opening": "合并利润表 \n2024 年1—12 月 \n单位：千元  币种：人民币 \n项目 \n附注 \n2024 年度 \n2023 年度 \n一、营业总收入 \n \n78,383,379 \n74,018,936 \n其中：营业收入 \n七、54 \n77,773,391 \n73,221,725 \n利息收入 \n \n609,988 \n797,211 \n已赚保费 \n \n \n \n手续费及佣金收入 \n \n \n \n二、营业总成本 \n \n71,954,609 \n68,020,998 \n其中：营业成本 \n七、54 \n57,216,959 \n54,051,053 \n利息支出 \n \n256,435 \n377,252 \n手续费及佣金支出 \n \n6,996 \n14,421 \n退保金 \n \n \n \n赔付支出净额 \n \n \n \n提取保险责任准备金净额 \n \n \n \n保单红利支出 \n \n \n \n分保费用 \n \n \n \n税金及附加 \n七、55 \n431,159 \n423,706 \n销售费用 \n七、56 \n5,464,214 \n5,101,926 \n管理费用 \n七、57 \n2,996,449 \n2,650,981 \n研发费用 \n七、58 \n5,380,621 \n5,864,595 \n财务费用 \n七、59 \n201,776 \n-462,936 \n", "unit": "千", "scale": 1000, "currency_evidence": "原页明确人民币单位声明"}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case_id": "ashare-600031-2024-total_revenue-2023", "label": "营业总收入", "source": {"table_ordinal": 170, "row": 1, "col": 3, "page": 94, "bbox": [444.3399963378906, 497.46998596191406, 531.0542791457403, 511.62998962402344]}, "original_word": "74,018,936", "native_cell_text": "74,018,936", "strategy": "lines", "header_words": [[379.2699890136719, 485.158935546875, 400.3899841308594, 495.71893310546875, "2024", 9, 4, 0], [465.3399963378906, 485.158935546875, 486.4599914550781, 495.71893310546875, "2023", 9, 5, 0]], "scope_region_y_min": 437.0389404296875, "statement_opening": "合并利润表 \n2024 年1—12 月 \n单位：千元  币种：人民币 \n项目 \n附注 \n2024 年度 \n2023 年度 \n一、营业总收入 \n \n78,383,379 \n74,018,936 \n其中：营业收入 \n七、54 \n77,773,391 \n73,221,725 \n利息收入 \n \n609,988 \n797,211 \n已赚保费 \n \n \n \n手续费及佣金收入 \n \n \n \n二、营业总成本 \n \n71,954,609 \n68,020,998 \n其中：营业成本 \n七、54 \n57,216,959 \n54,051,053 \n利息支出 \n \n256,435 \n377,252 \n手续费及佣金支出 \n \n6,996 \n14,421 \n退保金 \n \n \n \n赔付支出净额 \n \n \n \n提取保险责任准备金净额 \n \n \n \n保单红利支出 \n \n \n \n分保费用 \n \n \n \n税金及附加 \n七、55 \n431,159 \n423,706 \n销售费用 \n七、56 \n5,464,214 \n5,101,926 \n管理费用 \n七、57 \n2,996,449 \n2,650,981 \n研发费用 \n七、58 \n5,380,621 \n5,864,595 \n财务费用 \n七、59 \n201,776 \n-462,936 \n", "unit": "千", "scale": 1000, "currency_evidence": "原页明确人民币单位声明"}
{"file": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p2-data\\core-label-corrections-verified-v2.json", "sha256": "a27d74dbc7b57ec958e0f6714d99b290b5ed50eafcc942070083eb9ad2fdb4ca", "corrections": 2}

```

## 八份SEC完整原文候选排序复验：一年内到期债务不再抢先

- 开始时间（UTC）：`2026-10-03T09:20:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/check-sec-candidate-order-v2.py`
- 退出码：`0`

```text
{"document": "aapl-2025", "candidate_layer": {"match": 47}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "msft-2025", "candidate_layer": {"match": 53}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "jpm-2025", "candidate_layer": {"match": 30}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "tsla-2024", "candidate_layer": {"match": 49}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "amzn-2025", "candidate_layer": {"match": 44}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "gs-2025", "candidate_layer": {"match": 32}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "meta-2024", "candidate_layer": {"match": 46}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}
{"document": "wmt-2025", "candidate_layer": {"match": 51}, "failed": [], "boundary": "仅完整原文规则候选排序，未落库/查询或计入正式业务分数"}

```

## 封存候选排序前后证据和当前生产候选在线模型结果

- 开始时间（UTC）：`2026-10-03T09:22:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/seal-extraction-evidence.py`
- 退出码：`0`

```text
{"extraction": [{"file": "sec-candidate-order-before.json", "original": "backend/var/p2-data/sec-candidate-order-v1.json", "sha256": "20464cdcec556edf98bc14e6c398e9c34b31acbfaeb246489142bae3db0c487c"}, {"file": "sec-candidate-order-after.json", "original": "backend/var/p2-data/sec-candidate-order-v2.json", "sha256": "95af1ed7d910c62b766625c950cdc9a4c011479f9a2306f9f47f40b73d9bf442"}, {"file": "sec-candidate-order-probe.py.txt", "original": "backend/var/p2-data/check-sec-candidate-order-v2.py", "sha256": "2be89a931253e51367a160a8a3ff8b07f3797deb5d53ab2bdbd9b22d8447a7a4"}], "llm": [{"file": "coordinates-failure.json", "sha256": "65c722ccd818bb43a1a80c68da3ddf9817c67ec327aef07a7021eb18d0aa8cd5"}, {"file": "indexed-success.json", "sha256": "9ff9904a13018d0cd2fab7924154871069d554e2efcb559ae3059e9212d1544b"}, {"file": "extraction-final-success.json", "sha256": "ec636fa83311d1a5e16702307305e04462658e367034352c9ace64b621c6dbc4"}]}

```

## 完整质量门复验：沃尔玛边界与全部确定性修复

- 开始时间（UTC）：`2026-10-03T09:15:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`

```text
Resolved 104 packages in 2ms
All checks passed!
258 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 173 source files
........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 41%]
........................................................................ [ 48%]
........................................................................ [ 55%]
........................................................................ [ 62%]
........................................................................ [ 69%]
........................................................................ [ 76%]
........................................................................ [ 83%]
........................................................................ [ 90%]
........................................................................ [ 97%]
.....................                                                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150    115     54      0    17%   100, 108-130, 137-151, 169-182, 202-447, 460-514, 536-550
app\facts\extractor.py                284      5    150      4    98%   261, 295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     21     26      2    60%   67-77, 90, 94, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-334, 337-345, 348-416
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      4     58      2    96%   247, 299-301
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              131     24     46      7    80%   47-53, 100, 175, 178-204, 240, 253, 262, 268, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   130, 275-389, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    906   2038    211    84%
1029 passed, 83 deselected, 1 warning in 226.27s (0:03:46)
........................................................................ [ 86%]
...........                                                              [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                284      4    150      3    98%   295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      2     58      2    98%   247, 300
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              131     19     46      5    84%   100, 178-204, 240, 253, 262, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   130, 321-333, 370->373, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    459   2038    234    91%
83 passed, 1029 deselected, 1 warning in 212.45s (0:03:32)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 48      2     18      2    94%   53, 97
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                284      4    150      3    98%   295, 420, 558-563
app\facts\llm_extractor.py             76      9     32     12    81%   54, 56, 66, 68, 69->80, 71->80, 79, 86, 119, 121, 125, 161->163
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 48      0     24      0   100%
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_authority.py           11      0      4      0   100%
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  184      3     28      2    98%   131, 354->353, 359, 414
app\ingest\normalize.py               142      2     70      2    98%   289, 300
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  139      2     58      2    98%   247, 300
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_numbers.py              28      1     10      1    95%   36
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              131     19     46      5    84%   100, 178-204, 240, 253, 262, 295-302
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   130, 321-333, 370->373, 403-406
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      91     11     24      4    83%   55, 67, 114-115, 116->136, 146, 166-170, 195
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      0      8      1    97%   59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6452    459   2038    234    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 本地阶段提交：真实主表确定性修复与冻结回归

- 开始时间（UTC）：`2026-10-03T09:26:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data/extraction-commit-message.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791019613-5184.
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791019613-5184.
[main 291b095] fix(p2): 修复真实主表身份、口径、来源排序与PDF负数边界
 46 files changed, 242142 insertions(+), 51 deletions(-)
 create mode 100644 backend/app/ingest/html_authority.py
 create mode 100644 backend/app/ingest/pdf_numbers.py
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/aapl-2025.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/amzn-2025.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ashare-000333-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ashare-002594-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ashare-600031-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ashare-600036-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ashare-600276-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/authority-comparisons.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/gs-2025.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/jpm-2025.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/ledger.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/meta-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/msft-2025.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/tsla-2024.json
 create mode 100644 backend/tests/fixtures/p2/development-tables-v1/wmt-2025.json
 create mode 100644 backend/tests/test_p2_extraction_regressions.py
 create mode 100644 docs/reviews/2026-10-03-p2-extraction-repair.md
 create mode 100644 docs/reviews/p2-extraction-v1/ledger.json
 create mode 100644 docs/reviews/p2-extraction-v1/sec-candidate-order-after.json
 create mode 100644 docs/reviews/p2-extraction-v1/sec-candidate-order-before.json
 create mode 100644 docs/reviews/p2-extraction-v1/sec-candidate-order-probe.py.txt
 create mode 100644 docs/reviews/p2-llm-v1/extraction-final-success.json
 create mode 100644 scripts/p2_capture_authority_regressions.py
 create mode 100644 scripts/p2_development_tables.py
 create mode 100644 scripts/p2_freeze_development_regressions.py

```

## 季度筛查新增真实异值的原PDF行格和词元诊断

- 开始时间（UTC）：`2026-10-03T09:45:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-quarterly-source-error.py`
- 退出码：`0`

```text
{"sample": "000001-q3-2024.pdf", "metric": "other_income", "cell": [20, 4], "table": 66, "period": "2023-09-30", "period_start": "2023-01-01", "scope": "consolidated", "currency": "CNY", "scale": 1000000, "agreement": "mismatch", "extracted_value": "133211000000", "reference_value": "211000000.0", "difference": "133000000000.0", "reason": null, "source_urls": ["https://vip.stock.finance.sina.com.cn/corp/go.php/vFD_FinanceSummary/stockid/000001/displaytype/4.phtml"]}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"page": 31, "grid_row": ["其", "他收益", "18", "17", "133 211"], "raw": "133 211", "bbox": {"x0": 458.8599853515625, "y0": 300.161865234375, "x1": 552.9002685546875, "y1": 311.2018737792969}, "original_words_in_source_bbox": [[476.1400146484375, 300.85870361328125, 488.9115295410156, 310.29034423828125, "133", 6, 33, 0], [540.1199951171875, 300.85870361328125, 552.8915405273438, 310.29034423828125, "211", 6, 34, 0]], "context": " \n30 \n平安银行股份有限公司 \n2024 年第三季度报告 \n平安银行股份有限公司 \n合并利润表 \n2024 年1-9 月 \n \n \n \n \n货币单位：人民币百万元 \n项  目 \n \n \n2024 年7-9 月 \n2023 年7-9 月 \n2024年1-9月 \n2023 年1-9 月 \n \n \n \n \n一、营业收入 \n \n \n34,450 \n39,024 \n111,582 \n127,634 \n    利息净收入 \n \n \n23,450 \n28,721 \n72,536 \n91,355 \n        利息收入 \n \n \n49,174  \n56,488 \n153,303 \n172,955 \n        利息支出 \n \n \n(25,724) \n(27,767) \n(80,767) \n(81,600) \n    手续费及佣金净收入 \n \n \n5,714 \n6,576 \n18,711 \n22,950 \n        手续费及佣金收入 \n \n \n6,617 \n7,866 \n21,549  \n27,148 \n        手续费及佣金支出 \n \n \n(903) \n(1,290) \n(2,838) \n(4,198) \n    投资收益 \n \n \n6,133 \n3,979 \n18,372 \n11,266 \n其中：以摊余成本计量的金融资产终止确认\n产生的收益 \n \n \n1 \n- \n721 \n1 \n    公允价值变动损益 \n \n \n(993) \n(450) \n1,431 \n565 \n    汇兑损益 \n \n \n55 \n82 \n111 \n782 \n    其他业务收入 \n \n \n97 \n103 \n289 \n442 \n    资产处置损益 \n \n \n(24) \n(4) \n(1) \n63 \n    其他收益 \n \n \n18 \n17 \n133 \n211 \n二、营业支出 \n \n \n(9,807) \n(10,861) \n(31,699) \n(35,173) \n    税金及附加 \n \n \n(340) \n(411) \n(1,123) \n(1,285) \n    业务及管理费 \n \n \n(9,467) \n(10,450) \n(30,576) \n(33,888) \n三、减值损失前营业利润 \n \n \n24,643 \n28,163 \n79,883 \n92,461 \n    信用减值损失 \n \n \n(8,862) \n(11,004) \n(32,013) \n(43,326) \n    其他资产减值损失 \n \n \n1 \n(49) \n(1) \n(88) \n四、营业利润 \n \n \n15,782 \n17,110 \n47,869 \n49,047 \n    加：营业外收入 \n \n \n6 \n9 \n26 \n31 \n    减：营业外支出 \n \n \n(21) \n(59) \n(151) \n(85) \n五、利润总额 \n \n \n15,767 \n17,060 \n47,744 \n48,993 \n    减：所得税费用 \n \n \n(1,917) \n(2,812) \n(8,015) \n(9,358) \n六、净利润 \n \n \n13,850 \n14,248 \n39,729 \n39,635 \n持续经营净利润 \n \n \n13,850 \n14,248 \n39,729 \n39,635 \n终止经营净利润 \n \n \n- \n- \n- \n- \n七、其他综合收益的税后净额 \n \n \n(430) \n(463) \n(786) \n(838) \n(一)不能重分类进损益的其他综合收益 \n \n \n65 \n(13) \n(17) \n(186) \n其他权益工具投资公允价值变动 \n \n \n65 \n(13) \n(17) \n(186) \n(二)将重分类进损益的其他综合收益 \n \n \n(495) \n(450) \n(769) \n(652) \n1.以公允价值计量且其变动计入其他综合\n收益的金融资产的公允价值变动  \n \n \n(212) \n(163) \n127 \n217 \n2.以公允价值计量且其变动计入其他综合\n收益的金融资产的信用损失准备 \n \n \n(280) \n(283) \n(896) \n(863) \n3.外币财务报表折算差额 \n \n \n(3) \n(4) \n- \n(6) \n八、综合收益总额 \n \n \n13,420 \n13,785 \n38,943 \n38,797 \n九、每股收益 \n \n \n \n \n \n \n（一）基本每股收益(元/股) \n \n \n0.71 \n0.73 \n1.94 \n1.94 \n（二）稀释每股收益(元/股) \n \n \n0.71 \n0.73 \n1.94 \n1.94 \n \n \n \n \n \n \n \n \n \n \n法定代表人 \n \n行长 \n \n副行长兼 \n首席财务官 \n \n会计机构负责人 \n \n \n谢永林 \n \n冀光恒 \n \n项有志 \n \n郁辰 \n \n \n \n"}

```

## 人工PDF旧网格和已证明负数修复的原格身份诊断

- 开始时间（UTC）：`2026-10-03T10:06:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-pdf-review-repair.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": "pdf-24", "pages": [35], "label": "fragmented", "current": [{"ordinal": 4, "differences": [{"cell": [47, 6], "frozen": "(565", "current": "(565)"}], "repairs": [{"row": 47, "col": 6, "raw_fragment": "(565", "original_word": "(565)", "original_word_bbox": [523.0507202148438, 497.77484130859375, 544.0568237304688, 510.1408386230469], "rule": "同原格范围内唯一完整括号词元，数字主体相同；保留原格 bbox"}]}]}

```

## PDF人工冻结网格两通道硬门：原格复现后完整40表复验

- 开始时间（UTC）：`2026-10-03T10:08:31+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_pdf_acceptance_probe.py`
- 退出码：`1`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_pdf_acceptance_probe.py", line 166, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_pdf_acceptance_probe.py", line 109, in main
    for case_id, label, table, scope in load_cases():
                                        ^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_pdf_acceptance_probe.py", line 63, in load_cases
    raise ValueError(f"{case['case_id']} 不能唯一重现已确认的真实网格")
ValueError: pdf-27 不能唯一重现已确认的真实网格

```

## PDF27续表修复证据与人工旧网格差异诊断

- 开始时间（UTC）：`2026-10-03T10:11:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-pdf-review-repair.py --case pdf-27 --out pdf-reviewed-negative-repair-v2.json`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": {"case_id": "pdf-27", "candidate_label": "fragmented", "human_reviewed": false, "source_path": "backend/var/samples/pdf/aapl-10k.pdf", "source_sha256": "7b8da4a2faadab9027dfed5de9b6df54b6f8e1a761f2ffcaf7791afaf64f5b99", "source_url": "本地真实 HTML 的 PyMuPDF Story 版式派生，见 scripts/p1_probe_tables.py", "page": 39, "pages": [39, 40], "row_pages": [[39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [39], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40], [40]], "row_bboxes": [[[64.0, 77.58251953125, 119.52098846435547, 87.45851135253906], [119.52098846435547, 77.58251953125, 164.07919311523438, 87.45851135253906], [164.07919311523438, 77.58251953125, 236.97608947753906, 87.45851135253906], [236.97608947753906, 77.58251953125, 285.4979553222656, 87.45851135253906], [285.4979553222656, 77.58251953125, 421.86859130859375, 87.45851135253906], [421.86859130859375, 77.58251953125, 494.76544189453125, 87.45851135253906], [494.76544189453125, 77.58251953125, 527.2916259765625, 87.45851135253906]], [[64.0, 87.45851135253906, 119.52098846435547, 102.58358764648438], [119.52098846435547, 87.45851135253906, 164.07919311523438, 102.58358764648438], [164.07919311523438, 87.45851135253906, 236.97608947753906, 102.58358764648438], [236.97608947753906, 87.45851135253906, 285.4979553222656, 102.58358764648438], [285.4979553222656, 87.45851135253906, 421.86859130859375, 102.58358764648438], [421.86859130859375, 87.45851135253906, 494.76544189453125, 102.58358764648438], [494.76544189453125, 87.45851135253906, 527.2916259765625, 102.58358764648438]], [[64.0, 102.58358764648438, 119.52098846435547, 110.98358917236328], [119.52098846435547, 102.58358764648438, 164.07919311523438, 110.98358917236328], [164.07919311523438, 102.58358764648438, 236.97608947753906, 110.98358917236328], [236.97608947753906, 102.58358764648438, 285.4979553222656, 110.98358917236328], [285.4979553222656, 102.58358764648438, 421.86859130859375, 110.98358917236328], [421.86859130859375, 102.58358764648438, 494.76544189453125, 110.98358917236328], [494.76544189453125, 102.58358764648438, 527.2916259765625, 110.98358917236328]], [[64.0, 110.98358917236328, 119.52098846435547, 119.38359069824219], [119.52098846435547, 110.98358917236328, 164.07919311523438, 119.38359069824219], [164.07919311523438, 110.98358917236328, 236.97608947753906, 119.38359069824219], [236.97608947753906, 110.98358917236328, 285.4979553222656, 119.38359069824219], [285.4979553222656, 110.98358917236328, 421.86859130859375, 119.38359069824219], [421.86859130859375, 110.98358917236328, 494.76544189453125, 119.38359069824219], [494.76544189453125, 110.98358917236328, 527.2916259765625, 119.38359069824219]], [[64.0, 119.38359069824219, 119.52098846435547, 124.25653839111328], [119.52098846435547, 119.38359069824219, 164.07919311523438, 124.25653839111328], [164.07919311523438, 119.38359069824219, 236.97608947753906, 124.25653839111328], [236.97608947753906, 119.38359069824219, 285.4979553222656, 124.25653839111328], [285.4979553222656, 119.38359069824219, 421.86859130859375, 124.25653839111328], [421.86859130859375, 119.38359069824219, 494.76544189453125, 124.25653839111328], [494.76544189453125, 119.38359069824219, 527.2916259765625, 124.25653839111328]], [[64.0, 124.25653839111328, 119.52098846435547, 133.25653076171875], [119.52098846435547, 124.25653839111328, 164.07919311523438, 133.25653076171875], [164.07919311523438, 124.25653839111328, 236.97608947753906, 133.25653076171875], [236.97608947753906, 124.25653839111328, 285.4979553222656, 133.25653076171875], [285.4979553222656, 124.25653839111328, 421.86859130859375, 133.25653076171875], [421.86859130859375, 124.25653839111328, 494.76544189453125, 133.25653076171875], [494.76544189453125, 124.25653839111328, 527.2916259765625, 133.25653076171875]], [[64.0, 133.25653076171875, 119.52098846435547, 138.10850524902344], [119.52098846435547, 133.25653076171875, 164.07919311523438, 138.10850524902344], [164.07919311523438, 133.25653076171875, 236.97608947753906, 138.10850524902344], [236.97608947753906, 133.25653076171875, 285.4979553222656, 138.10850524902344], [285.4979553222656, 133.25653076171875, 421.86859130859375, 138.10850524902344], [421.86859130859375, 133.25653076171875, 494.76544189453125, 138.10850524902344], [494.76544189453125, 133.25653076171875, 527.2916259765625, 138.10850524902344]], [[64.0, 138.10850524902344, 119.52098846435547, 147.10850524902344], [119.52098846435547, 138.10850524902344, 164.07919311523438, 147.10850524902344], [164.07919311523438, 138.10850524902344, 236.97608947753906, 147.10850524902344], [236.97608947753906, 138.10850524902344, 285.4979553222656, 147.10850524902344], [285.4979553222656, 138.10850524902344, 421.86859130859375, 147.10850524902344], [421.86859130859375, 138.10850524902344, 494.76544189453125, 147.10850524902344], [494.76544189453125, 138.10850524902344, 527.2916259765625, 147.10850524902344]], [[64.0, 147.10850524902344, 119.52098846435547, 152.0084991455078], [119.52098846435547, 147.10850524902344, 164.07919311523438, 152.0084991455078], [164.07919311523438, 147.10850524902344, 236.97608947753906, 152.0084991455078], [236.97608947753906, 147.10850524902344, 285.4979553222656, 152.0084991455078], [285.4979553222656, 147.10850524902344, 421.86859130859375, 152.0084991455078], [421.86859130859375, 147.10850524902344, 494.76544189453125, 152.0084991455078], [494.76544189453125, 147.10850524902344, 527.2916259765625, 152.0084991455078]], [[64.0, 152.0084991455078, 119.52098846435547, 161.45849609375], [119.52098846435547, 152.0084991455078, 164.07919311523438, 161.45849609375], [164.07919311523438, 152.0084991455078, 236.97608947753906, 161.45849609375], [236.97608947753906, 152.0084991455078, 285.4979553222656, 161.45849609375], [285.4979553222656, 152.0084991455078, 421.86859130859375, 161.45849609375], [421.86859130859375, 152.0084991455078, 494.76544189453125, 161.45849609375], [494.76544189453125, 152.0084991455078, 527.2916259765625, 161.45849609375]], [[64.0, 161.45849609375, 119.52098846435547, 170.9084930419922], [119.52098846435547, 161.45849609375, 164.07919311523438, 170.9084930419922], [164.07919311523438, 161.45849609375, 236.97608947753906, 170.9084930419922], [236.97608947753906, 161.45849609375, 285.4979553222656, 170.9084930419922], [285.4979553222656, 161.45849609375, 421.86859130859375, 170.9084930419922], [421.86859130859375, 161.45849609375, 494.76544189453125, 170.9084930419922], [494.76544189453125, 161.45849609375, 527.2916259765625, 170.9084930419922]], [[64.0, 170.9084930419922, 119.52098846435547, 175.80848693847656], [119.52098846435547, 170.9084930419922, 164.07919311523438, 175.80848693847656], [164.07919311523438, 170.9084930419922, 236.97608947753906, 175.80848693847656], [236.97608947753906, 170.9084930419922, 285.4979553222656, 175.80848693847656], [285.4979553222656, 170.9084930419922, 421.86859130859375, 175.80848693847656], [421.86859130859375, 170.9084930419922, 494.76544189453125, 175.80848693847656], [494.76544189453125, 170.9084930419922, 527.2916259765625, 175.80848693847656]], [[64.0, 175.80848693847656, 119.52098846435547, 184.80848693847656], [119.52098846435547, 175.80848693847656, 164.07919311523438, 184.80848693847656], [164.07919311523438, 175.80848693847656, 236.97608947753906, 184.80848693847656], [236.97608947753906, 175.80848693847656, 285.4979553222656, 184.80848693847656], [285.4979553222656, 175.80848693847656, 421.86859130859375, 184.80848693847656], [421.86859130859375, 175.80848693847656, 494.76544189453125, 184.80848693847656], [494.76544189453125, 175.80848693847656, 527.2916259765625, 184.80848693847656]], [[64.0, 184.80848693847656, 119.52098846435547, 189.70848083496094], [119.52098846435547, 184.80848693847656, 164.07919311523438, 189.70848083496094], [164.07919311523438, 184.80848693847656, 236.97608947753906, 189.70848083496094], [236.97608947753906, 184.80848693847656, 285.4979553222656, 189.70848083496094], [285.4979553222656, 184.80848693847656, 421.86859130859375, 189.70848083496094], [421.86859130859375, 184.80848693847656, 494.76544189453125, 189.70848083496094], [494.76544189453125, 184.80848693847656, 527.2916259765625, 189.70848083496094]], [[64.0, 189.70848083496094, 119.52098846435547, 198.70848083496094], [119.52098846435547, 189.70848083496094, 164.07919311523438, 198.70848083496094], [164.07919311523438, 189.70848083496094, 236.97608947753906, 198.70848083496094], [236.97608947753906, 189.70848083496094, 285.4979553222656, 198.70848083496094], [285.4979553222656, 189.70848083496094, 421.86859130859375, 198.70848083496094], [421.86859130859375, 189.70848083496094, 494.76544189453125, 198.70848083496094], [494.76544189453125, 189.70848083496094, 527.2916259765625, 198.70848083496094]], [[64.0, 198.70848083496094, 119.52098846435547, 203.6084747314453], [119.52098846435547, 198.70848083496094, 164.07919311523438, 203.6084747314453], [164.07919311523438, 198.70848083496094, 236.97608947753906, 203.6084747314453], [236.97608947753906, 198.70848083496094, 285.4979553222656, 203.6084747314453], [285.4979553222656, 198.70848083496094, 421.86859130859375, 203.6084747314453], [421.86859130859375, 198.70848083496094, 494.76544189453125, 203.6084747314453], [494.76544189453125, 198.70848083496094, 527.2916259765625, 203.6084747314453]], [[64.0, 203.6084747314453, 119.52098846435547, 213.0584716796875], [119.52098846435547, 203.6084747314453, 164.07919311523438, 213.0584716796875], [164.07919311523438, 203.6084747314453, 236.97608947753906, 213.0584716796875], [236.97608947753906, 203.6084747314453, 285.4979553222656, 213.0584716796875], [285.4979553222656, 203.6084747314453, 421.86859130859375, 213.0584716796875], [421.86859130859375, 203.6084747314453, 494.76544189453125, 213.0584716796875], [494.76544189453125, 203.6084747314453, 527.2916259765625, 213.0584716796875]], [[64.0, 213.0584716796875, 119.52098846435547, 222.5084686279297], [119.52098846435547, 213.0584716796875, 164.07919311523438, 222.5084686279297], [164.07919311523438, 213.0584716796875, 236.97608947753906, 222.5084686279297], [236.97608947753906, 213.0584716796875, 285.4979553222656, 222.5084686279297], [285.4979553222656, 213.0584716796875, 421.86859130859375, 222.5084686279297], [421.86859130859375, 213.0584716796875, 494.76544189453125, 222.5084686279297], [494.76544189453125, 213.0584716796875, 527.2916259765625, 222.5084686279297]], [[64.0, 222.5084686279297, 119.52098846435547, 227.40846252441406], [119.52098846435547, 222.5084686279297, 164.07919311523438, 227.40846252441406], [164.07919311523438, 222.5084686279297, 236.97608947753906, 227.40846252441406], [236.97608947753906, 222.5084686279297, 285.4979553222656, 227.40846252441406], [285.4979553222656, 222.5084686279297, 421.86859130859375, 227.40846252441406], [421.86859130859375, 222.5084686279297, 494.76544189453125, 227.40846252441406], [494.76544189453125, 222.5084686279297, 527.2916259765625, 227.40846252441406]], [[64.0, 227.40846252441406, 119.52098846435547, 236.40846252441406], [119.52098846435547, 227.40846252441406, 164.07919311523438, 236.40846252441406], [164.07919311523438, 227.40846252441406, 236.97608947753906, 236.40846252441406], [236.97608947753906, 227.40846252441406, 285.4979553222656, 236.40846252441406], [285.4979553222656, 227.40846252441406, 421.86859130859375, 236.40846252441406], [421.86859130859375, 227.40846252441406, 494.76544189453125, 236.40846252441406], [494.76544189453125, 227.40846252441406, 527.2916259765625, 236.40846252441406]], [[64.0, 236.40846252441406, 119.52098846435547, 241.30845642089844], [119.52098846435547, 236.40846252441406, 164.07919311523438, 241.30845642089844], [164.07919311523438, 236.40846252441406, 236.97608947753906, 241.30845642089844], [236.97608947753906, 236.40846252441406, 285.4979553222656, 241.30845642089844], [285.4979553222656, 236.40846252441406, 421.86859130859375, 241.30845642089844], [421.86859130859375, 236.40846252441406, 494.76544189453125, 241.30845642089844], [494.76544189453125, 236.40846252441406, 527.2916259765625, 241.30845642089844]], [[64.0, 241.30845642089844, 119.52098846435547, 250.30845642089844], [119.52098846435547, 241.30845642089844, 164.07919311523438, 250.30845642089844], [164.07919311523438, 241.30845642089844, 236.97608947753906, 250.30845642089844], [236.97608947753906, 241.30845642089844, 285.4979553222656, 250.30845642089844], [285.4979553222656, 241.30845642089844, 421.86859130859375, 250.30845642089844], [421.86859130859375, 241.30845642089844, 494.76544189453125, 250.30845642089844], [494.76544189453125, 241.30845642089844, 527.2916259765625, 250.30845642089844]], [[64.0, 250.30845642089844, 119.52098846435547, 256.2084655761719], [119.52098846435547, 250.30845642089844, 164.07919311523438, 256.2084655761719], [164.07919311523438, 250.30845642089844, 236.97608947753906, 256.2084655761719], [236.97608947753906, 250.30845642089844, 285.4979553222656, 256.2084655761719], [285.4979553222656, 250.30845642089844, 421.86859130859375, 256.2084655761719], [421.86859130859375, 250.30845642089844, 494.76544189453125, 256.2084655761719], [494.76544189453125, 250.30845642089844, 527.2916259765625, 256.2084655761719]], [[64.0, 256.2084655761719, 119.52098846435547, 265.2084655761719], [119.52098846435547, 256.2084655761719, 164.07919311523438, 265.2084655761719], [164.07919311523438, 256.2084655761719, 236.97608947753906, 265.2084655761719], [236.97608947753906, 256.2084655761719, 285.4979553222656, 265.2084655761719], [285.4979553222656, 256.2084655761719, 421.86859130859375, 265.2084655761719], [421.86859130859375, 256.2084655761719, 494.76544189453125, 265.2084655761719], [494.76544189453125, 256.2084655761719, 527.2916259765625, 265.2084655761719]], [[64.0, 265.2084655761719, 119.52098846435547, 284.10845947265625], [119.52098846435547, 265.2084655761719, 164.07919311523438, 284.10845947265625], [164.07919311523438, 265.2084655761719, 236.97608947753906, 284.10845947265625], [236.97608947753906, 265.2084655761719, 285.4979553222656, 284.10845947265625], [285.4979553222656, 265.2084655761719, 421.86859130859375, 284.10845947265625], [421.86859130859375, 265.2084655761719, 494.76544189453125, 284.10845947265625], [494.76544189453125, 265.2084655761719, 527.2916259765625, 284.10845947265625]], [[64.0, 284.10845947265625, 119.52098846435547, 293.10845947265625], [119.52098846435547, 284.10845947265625, 164.07919311523438, 293.10845947265625], [164.07919311523438, 284.10845947265625, 236.97608947753906, 293.10845947265625], [236.97608947753906, 284.10845947265625, 285.4979553222656, 293.10845947265625], [285.4979553222656, 284.10845947265625, 421.86859130859375, 293.10845947265625], [421.86859130859375, 284.10845947265625, 494.76544189453125, 293.10845947265625], [494.76544189453125, 284.10845947265625, 527.2916259765625, 293.10845947265625]], [[64.0, 293.10845947265625, 119.52098846435547, 298.0084533691406], [119.52098846435547, 293.10845947265625, 164.07919311523438, 298.0084533691406], [164.07919311523438, 293.10845947265625, 236.97608947753906, 298.0084533691406], [236.97608947753906, 293.10845947265625, 285.4979553222656, 298.0084533691406], [285.4979553222656, 293.10845947265625, 421.86859130859375, 298.0084533691406], [421.86859130859375, 293.10845947265625, 494.76544189453125, 298.0084533691406], [494.76544189453125, 293.10845947265625, 527.2916259765625, 298.0084533691406]], [[64.0, 298.0084533691406, 119.52098846435547, 307.0084533691406], [119.52098846435547, 298.0084533691406, 164.07919311523438, 307.0084533691406], [164.07919311523438, 298.0084533691406, 236.97608947753906, 307.0084533691406], [236.97608947753906, 298.0084533691406, 285.4979553222656, 307.0084533691406], [285.4979553222656, 298.0084533691406, 421.86859130859375, 307.0084533691406], [421.86859130859375, 298.0084533691406, 494.76544189453125, 307.0084533691406], [494.76544189453125, 298.0084533691406, 527.2916259765625, 307.0084533691406]], [[64.0, 307.0084533691406, 119.52098846435547, 311.908447265625], [119.52098846435547, 307.0084533691406, 164.07919311523438, 311.908447265625], [164.07919311523438, 307.0084533691406, 236.97608947753906, 311.908447265625], [236.97608947753906, 307.0084533691406, 285.4979553222656, 311.908447265625], [285.4979553222656, 307.0084533691406, 421.86859130859375, 311.908447265625], [421.86859130859375, 307.0084533691406, 494.76544189453125, 311.908447265625], [494.76544189453125, 307.0084533691406, 527.2916259765625, 311.908447265625]], [[64.0, 311.908447265625, 119.52098846435547, 321.3584442138672], [119.52098846435547, 311.908447265625, 164.07919311523438, 321.3584442138672], [164.07919311523438, 311.908447265625, 236.97608947753906, 321.3584442138672], [236.97608947753906, 311.908447265625, 285.4979553222656, 321.3584442138672], [285.4979553222656, 311.908447265625, 421.86859130859375, 321.3584442138672], [421.86859130859375, 311.908447265625, 494.76544189453125, 321.3584442138672], [494.76544189453125, 311.908447265625, 527.2916259765625, 321.3584442138672]], [[64.0, 321.3584442138672, 119.52098846435547, 330.8084411621094], [119.52098846435547, 321.3584442138672, 164.07919311523438, 330.8084411621094], [164.07919311523438, 321.3584442138672, 236.97608947753906, 330.8084411621094], [236.97608947753906, 321.3584442138672, 285.4979553222656, 330.8084411621094], [285.4979553222656, 321.3584442138672, 421.86859130859375, 330.8084411621094], [421.86859130859375, 321.3584442138672, 494.76544189453125, 330.8084411621094], [494.76544189453125, 321.3584442138672, 527.2916259765625, 330.8084411621094]], [[64.0, 330.8084411621094, 119.52098846435547, 335.70843505859375], [119.52098846435547, 330.8084411621094, 164.07919311523438, 335.70843505859375], [164.07919311523438, 330.8084411621094, 236.97608947753906, 335.70843505859375], [236.97608947753906, 330.8084411621094, 285.4979553222656, 335.70843505859375], [285.4979553222656, 330.8084411621094, 421.86859130859375, 335.70843505859375], [421.86859130859375, 330.8084411621094, 494.76544189453125, 335.70843505859375], [494.76544189453125, 330.8084411621094, 527.2916259765625, 335.70843505859375]], [[64.0, 335.70843505859375, 119.52098846435547, 345.15843200683594], [119.52098846435547, 335.70843505859375, 164.07919311523438, 345.15843200683594], [164.07919311523438, 335.70843505859375, 236.97608947753906, 345.15843200683594], [236.97608947753906, 335.70843505859375, 285.4979553222656, 345.15843200683594], [285.4979553222656, 335.70843505859375, 421.86859130859375, 345.15843200683594], [421.86859130859375, 335.70843505859375, 494.76544189453125, 345.15843200683594], [494.76544189453125, 335.70843505859375, 527.2916259765625, 345.15843200683594]], [[64.0, 345.15843200683594, 119.52098846435547, 354.6084289550781], [119.52098846435547, 345.15843200683594, 164.07919311523438, 354.6084289550781], [164.07919311523438, 345.15843200683594, 236.97608947753906, 354.6084289550781], [236.97608947753906, 345.15843200683594, 285.4979553222656, 354.6084289550781], [285.4979553222656, 345.15843200683594, 421.86859130859375, 354.6084289550781], [421.86859130859375, 345.15843200683594, 494.76544189453125, 354.6084289550781], [494.76544189453125, 345.15843200683594, 527.2916259765625, 354.6084289550781]], [[64.0, 354.6084289550781, 119.52098846435547, 360.5084228515625], [119.52098846435547, 354.6084289550781, 164.07919311523438, 360.5084228515625], [164.07919311523438, 354.6084289550781, 236.97608947753906, 360.5084228515625], [236.97608947753906, 354.6084289550781, 285.4979553222656, 360.5084228515625], [285.4979553222656, 354.6084289550781, 421.86859130859375, 360.5084228515625], [421.86859130859375, 354.6084289550781, 494.76544189453125, 360.5084228515625], [494.76544189453125, 354.6084289550781, 527.2916259765625, 360.5084228515625]], [[64.0, 360.5084228515625, 119.52098846435547, 369.9584197998047], [119.52098846435547, 360.5084228515625, 164.07919311523438, 369.9584197998047], [164.07919311523438, 360.5084228515625, 236.97608947753906, 369.9584197998047], [236.97608947753906, 360.5084228515625, 285.4979553222656, 369.9584197998047], [285.4979553222656, 360.5084228515625, 421.86859130859375, 369.9584197998047], [421.86859130859375, 360.5084228515625, 494.76544189453125, 369.9584197998047], [494.76544189453125, 360.5084228515625, 527.2916259765625, 369.9584197998047]], [[64.0, 369.9584197998047, 119.52098846435547, 379.4084167480469], [119.52098846435547, 369.9584197998047, 164.07919311523438, 379.4084167480469], [164.07919311523438, 369.9584197998047, 236.97608947753906, 379.4084167480469], [236.97608947753906, 369.9584197998047, 285.4979553222656, 379.4084167480469], [285.4979553222656, 369.9584197998047, 421.86859130859375, 379.4084167480469], [421.86859130859375, 369.9584197998047, 494.76544189453125, 379.4084167480469], [494.76544189453125, 369.9584197998047, 527.2916259765625, 379.4084167480469]], [[64.0, 379.4084167480469, 119.52098846435547, 385.30841064453125], [119.52098846435547, 379.4084167480469, 164.07919311523438, 385.30841064453125], [164.07919311523438, 379.4084167480469, 236.97608947753906, 385.30841064453125], [236.97608947753906, 379.4084167480469, 285.4979553222656, 385.30841064453125], [285.4979553222656, 379.4084167480469, 421.86859130859375, 385.30841064453125], [421.86859130859375, 379.4084167480469, 494.76544189453125, 385.30841064453125], [494.76544189453125, 379.4084167480469, 527.2916259765625, 385.30841064453125]], [[64.0, 385.30841064453125, 119.52098846435547, 394.30841064453125], [119.52098846435547, 385.30841064453125, 164.07919311523438, 394.30841064453125], [164.07919311523438, 385.30841064453125, 236.97608947753906, 394.30841064453125], [236.97608947753906, 385.30841064453125, 285.4979553222656, 394.30841064453125], [285.4979553222656, 385.30841064453125, 421.86859130859375, 394.30841064453125], [421.86859130859375, 385.30841064453125, 494.76544189453125, 394.30841064453125], [494.76544189453125, 385.30841064453125, 527.2916259765625, 394.30841064453125]], [[64.0, 394.30841064453125, 119.52098846435547, 416.25640869140625], [119.52098846435547, 394.30841064453125, 164.07919311523438, 416.25640869140625], [164.07919311523438, 394.30841064453125, 236.97608947753906, 416.25640869140625], [236.97608947753906, 394.30841064453125, 285.4979553222656, 416.25640869140625], [285.4979553222656, 394.30841064453125, 421.86859130859375, 416.25640869140625], [421.86859130859375, 394.30841064453125, 494.76544189453125, 416.25640869140625], [494.76544189453125, 394.30841064453125, 527.2916259765625, 416.25640869140625]], [[64.0, 416.25640869140625, 119.52098846435547, 425.25640869140625], [119.52098846435547, 416.25640869140625, 164.07919311523438, 425.25640869140625], [164.07919311523438, 416.25640869140625, 236.97608947753906, 425.25640869140625], [236.97608947753906, 416.25640869140625, 285.4979553222656, 425.25640869140625], [285.4979553222656, 416.25640869140625, 421.86859130859375, 425.25640869140625], [421.86859130859375, 416.25640869140625, 494.76544189453125, 425.25640869140625], [494.76544189453125, 416.25640869140625, 527.2916259765625, 425.25640869140625]], [[64.0, 425.25640869140625, 119.52098846435547, 430.1083984375], [119.52098846435547, 425.25640869140625, 164.07919311523438, 430.1083984375], [164.07919311523438, 425.25640869140625, 236.97608947753906, 430.1083984375], [236.97608947753906, 425.25640869140625, 285.4979553222656, 430.1083984375], [285.4979553222656, 425.25640869140625, 421.86859130859375, 430.1083984375], [421.86859130859375, 425.25640869140625, 494.76544189453125, 430.1083984375], [494.76544189453125, 425.25640869140625, 527.2916259765625, 430.1083984375]], [[64.0, 430.1083984375, 119.52098846435547, 439.1083984375], [119.52098846435547, 430.1083984375, 164.07919311523438, 439.1083984375], [164.07919311523438, 430.1083984375, 236.97608947753906, 439.1083984375], [236.97608947753906, 430.1083984375, 285.4979553222656, 439.1083984375], [285.4979553222656, 430.1083984375, 421.86859130859375, 439.1083984375], [421.86859130859375, 430.1083984375, 494.76544189453125, 439.1083984375], [494.76544189453125, 430.1083984375, 527.2916259765625, 439.1083984375]], [[64.0, 439.1083984375, 119.52098846435547, 444.0083923339844], [119.52098846435547, 439.1083984375, 164.07919311523438, 444.0083923339844], [164.07919311523438, 439.1083984375, 236.97608947753906, 444.0083923339844], [236.97608947753906, 439.1083984375, 285.4979553222656, 444.0083923339844], [285.4979553222656, 439.1083984375, 421.86859130859375, 444.0083923339844], [421.86859130859375, 439.1083984375, 494.76544189453125, 444.0083923339844], [494.76544189453125, 439.1083984375, 527.2916259765625, 444.0083923339844]], [[64.0, 444.0083923339844, 119.52098846435547, 453.0083923339844], [119.52098846435547, 444.0083923339844, 164.07919311523438, 453.0083923339844], [164.07919311523438, 444.0083923339844, 236.97608947753906, 453.0083923339844], [236.97608947753906, 444.0083923339844, 285.4979553222656, 453.0083923339844], [285.4979553222656, 444.0083923339844, 421.86859130859375, 453.0083923339844], [421.86859130859375, 444.0083923339844, 494.76544189453125, 453.0083923339844], [494.76544189453125, 444.0083923339844, 527.2916259765625, 453.0083923339844]], [[64.0, 453.0083923339844, 119.52098846435547, 457.90838623046875], [119.52098846435547, 453.0083923339844, 164.07919311523438, 457.90838623046875], [164.07919311523438, 453.0083923339844, 236.97608947753906, 457.90838623046875], [236.97608947753906, 453.0083923339844, 285.4979553222656, 457.90838623046875], [285.4979553222656, 453.0083923339844, 421.86859130859375, 457.90838623046875], [421.86859130859375, 453.0083923339844, 494.76544189453125, 457.90838623046875], [494.76544189453125, 453.0083923339844, 527.2916259765625, 457.90838623046875]], [[64.0, 457.90838623046875, 119.52098846435547, 466.90838623046875], [119.52098846435547, 457.90838623046875, 164.07919311523438, 466.90838623046875], [164.07919311523438, 457.90838623046875, 236.97608947753906, 466.90838623046875], [236.97608947753906, 457.90838623046875, 285.4979553222656, 466.90838623046875], [285.4979553222656, 457.90838623046875, 421.86859130859375, 466.90838623046875], [421.86859130859375, 457.90838623046875, 494.76544189453125, 466.90838623046875], [494.76544189453125, 457.90838623046875, 527.2916259765625, 466.90838623046875]], [[64.0, 466.90838623046875, 119.52098846435547, 471.8083801269531], [119.52098846435547, 466.90838623046875, 164.07919311523438, 471.8083801269531], [164.07919311523438, 466.90838623046875, 236.97608947753906, 471.8083801269531], [236.97608947753906, 466.90838623046875, 285.4979553222656, 471.8083801269531], [285.4979553222656, 466.90838623046875, 421.86859130859375, 471.8083801269531], [421.86859130859375, 466.90838623046875, 494.76544189453125, 471.8083801269531], [494.76544189453125, 466.90838623046875, 527.2916259765625, 471.8083801269531]], [[64.0, 471.8083801269531, 119.52098846435547, 480.8083801269531], [119.52098846435547, 471.8083801269531, 164.07919311523438, 480.8083801269531], [164.07919311523438, 471.8083801269531, 236.97608947753906, 480.8083801269531], [236.97608947753906, 471.8083801269531, 285.4979553222656, 480.8083801269531], [285.4979553222656, 471.8083801269531, 421.86859130859375, 480.8083801269531], [421.86859130859375, 471.8083801269531, 494.76544189453125, 480.8083801269531], [494.76544189453125, 471.8083801269531, 527.2916259765625, 480.8083801269531]], [[64.0, 480.8083801269531, 119.52098846435547, 485.7083740234375], [119.52098846435547, 480.8083801269531, 164.07919311523438, 485.7083740234375], [164.07919311523438, 480.8083801269531, 236.97608947753906, 485.7083740234375], [236.97608947753906, 480.8083801269531, 285.4979553222656, 485.7083740234375], [285.4979553222656, 480.8083801269531, 421.86859130859375, 485.7083740234375], [421.86859130859375, 480.8083801269531, 494.76544189453125, 485.7083740234375], [494.76544189453125, 480.8083801269531, 527.2916259765625, 485.7083740234375]], [[64.0, 485.7083740234375, 119.52098846435547, 494.7083740234375], [119.52098846435547, 485.7083740234375, 164.07919311523438, 494.7083740234375], [164.07919311523438, 485.7083740234375, 236.97608947753906, 494.7083740234375], [236.97608947753906, 485.7083740234375, 285.4979553222656, 494.7083740234375], [285.4979553222656, 485.7083740234375, 421.86859130859375, 494.7083740234375], [421.86859130859375, 485.7083740234375, 494.76544189453125, 494.7083740234375], [494.76544189453125, 485.7083740234375, 527.2916259765625, 494.7083740234375]], [[64.0, 494.7083740234375, 119.52098846435547, 499.6083679199219], [119.52098846435547, 494.7083740234375, 164.07919311523438, 499.6083679199219], [164.07919311523438, 494.7083740234375, 236.97608947753906, 499.6083679199219], [236.97608947753906, 494.7083740234375, 285.4979553222656, 499.6083679199219], [285.4979553222656, 494.7083740234375, 421.86859130859375, 499.6083679199219], [421.86859130859375, 494.7083740234375, 494.76544189453125, 499.6083679199219], [494.76544189453125, 494.7083740234375, 527.2916259765625, 499.6083679199219]], [[64.0, 499.6083679199219, 119.52098846435547, 508.6083679199219], [119.52098846435547, 499.6083679199219, 164.07919311523438, 508.6083679199219], [164.07919311523438, 499.6083679199219, 236.97608947753906, 508.6083679199219], [236.97608947753906, 499.6083679199219, 285.4979553222656, 508.6083679199219], [285.4979553222656, 499.6083679199219, 421.86859130859375, 508.6083679199219], [421.86859130859375, 499.6083679199219, 494.76544189453125, 508.6083679199219], [494.76544189453125, 499.6083679199219, 527.2916259765625, 508.6083679199219]], [[64.0, 508.6083679199219, 119.52098846435547, 514.5083618164062], [119.52098846435547, 508.6083679199219, 164.07919311523438, 514.5083618164062], [164.07919311523438, 508.6083679199219, 236.97608947753906, 514.5083618164062], [236.97608947753906, 508.6083679199219, 285.4979553222656, 514.5083618164062], [285.4979553222656, 508.6083679199219, 421.86859130859375, 514.5083618164062], [421.86859130859375, 508.6083679199219, 494.76544189453125, 514.5083618164062], [494.76544189453125, 508.6083679199219, 527.2916259765625, 514.5083618164062]], [[64.0, 514.5083618164062, 119.52098846435547, 523.9583740234375], [119.52098846435547, 514.5083618164062, 164.07919311523438, 523.9583740234375], [164.07919311523438, 514.5083618164062, 236.97608947753906, 523.9583740234375], [236.97608947753906, 514.5083618164062, 285.4979553222656, 523.9583740234375], [285.4979553222656, 514.5083618164062, 421.86859130859375, 523.9583740234375], [421.86859130859375, 514.5083618164062, 494.76544189453125, 523.9583740234375], [494.76544189453125, 514.5083618164062, 527.2916259765625, 523.9583740234375]], [[64.0, 523.9583740234375, 119.52098846435547, 533.4083862304688], [119.52098846435547, 523.9583740234375, 164.07919311523438, 533.4083862304688], [164.07919311523438, 523.9583740234375, 236.97608947753906, 533.4083862304688], [236.97608947753906, 523.9583740234375, 285.4979553222656, 533.4083862304688], [285.4979553222656, 523.9583740234375, 421.86859130859375, 533.4083862304688], [421.86859130859375, 523.9583740234375, 494.76544189453125, 533.4083862304688], [494.76544189453125, 523.9583740234375, 527.2916259765625, 533.4083862304688]], [[64.0, 533.4083862304688, 119.52098846435547, 552.3084106445312], [119.52098846435547, 533.4083862304688, 164.07919311523438, 552.3084106445312], [164.07919311523438, 533.4083862304688, 236.97608947753906, 552.3084106445312], [236.97608947753906, 533.4083862304688, 285.4979553222656, 552.3084106445312], [285.4979553222656, 533.4083862304688, 421.86859130859375, 552.3084106445312], [421.86859130859375, 533.4083862304688, 494.76544189453125, 552.3084106445312], [494.76544189453125, 533.4083862304688, 527.2916259765625, 552.3084106445312]], [[64.0, 552.3084106445312, 119.52098846435547, 561.3084106445312], [119.52098846435547, 552.3084106445312, 164.07919311523438, 561.3084106445312], [164.07919311523438, 552.3084106445312, 236.97608947753906, 561.3084106445312], [236.97608947753906, 552.3084106445312, 285.4979553222656, 561.3084106445312], [285.4979553222656, 552.3084106445312, 421.86859130859375, 561.3084106445312], [421.86859130859375, 552.3084106445312, 494.76544189453125, 561.3084106445312], [494.76544189453125, 552.3084106445312, 527.2916259765625, 561.3084106445312]], [[64.0, 561.3084106445312, 119.52098846435547, 566.2084350585938], [119.52098846435547, 561.3084106445312, 164.07919311523438, 566.2084350585938], [164.07919311523438, 561.3084106445312, 236.97608947753906, 566.2084350585938], [236.97608947753906, 561.3084106445312, 285.4979553222656, 566.2084350585938], [285.4979553222656, 561.3084106445312, 421.86859130859375, 566.2084350585938], [421.86859130859375, 561.3084106445312, 494.76544189453125, 566.2084350585938], [494.76544189453125, 561.3084106445312, 527.2916259765625, 566.2084350585938]], [[64.0, 566.2084350585938, 119.52098846435547, 575.2084350585938], [119.52098846435547, 566.2084350585938, 164.07919311523438, 575.2084350585938], [164.07919311523438, 566.2084350585938, 236.97608947753906, 575.2084350585938], [236.97608947753906, 566.2084350585938, 285.4979553222656, 575.2084350585938], [285.4979553222656, 566.2084350585938, 421.86859130859375, 575.2084350585938], [421.86859130859375, 566.2084350585938, 494.76544189453125, 575.2084350585938], [494.76544189453125, 566.2084350585938, 527.2916259765625, 575.2084350585938]], [[64.0, 575.2084350585938, 119.52098846435547, 580.1084594726562], [119.52098846435547, 575.2084350585938, 164.07919311523438, 580.1084594726562], [164.07919311523438, 575.2084350585938, 236.97608947753906, 580.1084594726562], [236.97608947753906, 575.2084350585938, 285.4979553222656, 580.1084594726562], [285.4979553222656, 575.2084350585938, 421.86859130859375, 580.1084594726562], [421.86859130859375, 575.2084350585938, 494.76544189453125, 580.1084594726562], [494.76544189453125, 575.2084350585938, 527.2916259765625, 580.1084594726562]], [[64.0, 580.1084594726562, 119.52098846435547, 589.5584716796875], [119.52098846435547, 580.1084594726562, 164.07919311523438, 589.5584716796875], [164.07919311523438, 580.1084594726562, 236.97608947753906, 589.5584716796875], [236.97608947753906, 580.1084594726562, 285.4979553222656, 589.5584716796875], [285.4979553222656, 580.1084594726562, 421.86859130859375, 589.5584716796875], [421.86859130859375, 580.1084594726562, 494.76544189453125, 589.5584716796875], [494.76544189453125, 580.1084594726562, 527.2916259765625, 589.5584716796875]], [[64.0, 589.5584716796875, 119.52098846435547, 599.0084838867188], [119.52098846435547, 589.5584716796875, 164.07919311523438, 599.0084838867188], [164.07919311523438, 589.5584716796875, 236.97608947753906, 599.0084838867188], [236.97608947753906, 589.5584716796875, 285.4979553222656, 599.0084838867188], [285.4979553222656, 589.5584716796875, 421.86859130859375, 599.0084838867188], [421.86859130859375, 589.5584716796875, 494.76544189453125, 599.0084838867188], [494.76544189453125, 589.5584716796875, 527.2916259765625, 599.0084838867188]], [[64.0, 599.0084838867188, 119.52098846435547, 604.9085083007812], [119.52098846435547, 599.0084838867188, 164.07919311523438, 604.9085083007812], [164.07919311523438, 599.0084838867188, 236.97608947753906, 604.9085083007812], [236.97608947753906, 599.0084838867188, 285.4979553222656, 604.9085083007812], [285.4979553222656, 599.0084838867188, 421.86859130859375, 604.9085083007812], [421.86859130859375, 599.0084838867188, 494.76544189453125, 604.9085083007812], [494.76544189453125, 599.0084838867188, 527.2916259765625, 604.9085083007812]], [[64.0, 604.9085083007812, 119.52098846435547, 614.3585205078125], [119.52098846435547, 604.9085083007812, 164.07919311523438, 614.3585205078125], [164.07919311523438, 604.9085083007812, 236.97608947753906, 614.3585205078125], [236.97608947753906, 604.9085083007812, 285.4979553222656, 614.3585205078125], [285.4979553222656, 604.9085083007812, 421.86859130859375, 614.3585205078125], [421.86859130859375, 604.9085083007812, 494.76544189453125, 614.3585205078125], [494.76544189453125, 604.9085083007812, 527.2916259765625, 614.3585205078125]], [[64.0, 614.3585205078125, 119.52098846435547, 623.8085327148438], [119.52098846435547, 614.3585205078125, 164.07919311523438, 623.8085327148438], [164.07919311523438, 614.3585205078125, 236.97608947753906, 623.8085327148438], [236.97608947753906, 614.3585205078125, 285.4979553222656, 623.8085327148438], [285.4979553222656, 614.3585205078125, 421.86859130859375, 623.8085327148438], [421.86859130859375, 614.3585205078125, 494.76544189453125, 623.8085327148438], [494.76544189453125, 614.3585205078125, 527.2916259765625, 623.8085327148438]], [[64.0, 623.8085327148438, 119.52098846435547, 629.7085571289062], [119.52098846435547, 623.8085327148438, 164.07919311523438, 629.7085571289062], [164.07919311523438, 623.8085327148438, 236.97608947753906, 629.7085571289062], [236.97608947753906, 623.8085327148438, 285.4979553222656, 629.7085571289062], [285.4979553222656, 623.8085327148438, 421.86859130859375, 629.7085571289062], [421.86859130859375, 623.8085327148438, 494.76544189453125, 629.7085571289062], [494.76544189453125, 623.8085327148438, 527.2916259765625, 629.7085571289062]], [[64.0, 629.7085571289062, 119.52098846435547, 638.7085571289062], [119.52098846435547, 629.7085571289062, 164.07919311523438, 638.7085571289062], [164.07919311523438, 629.7085571289062, 236.97608947753906, 638.7085571289062], [236.97608947753906, 629.7085571289062, 285.4979553222656, 638.7085571289062], [285.4979553222656, 629.7085571289062, 421.86859130859375, 638.7085571289062], [421.86859130859375, 629.7085571289062, 494.76544189453125, 638.7085571289062], [494.76544189453125, 629.7085571289062, 527.2916259765625, 638.7085571289062]], [[73.0, 48.05851745605469, 109.0, 57.958518981933594], [109.0, 48.05851745605469, 236.97608947753906, 57.958518981933594], null, [236.97608947753906, 48.05851745605469, 494.76544189453125, 57.958518981933594], null, null, [494.76544189453125, 48.05851745605469, 527.2916259765625, 57.958518981933594]], [[73.0, 57.958518981933594, 109.0, 67.8585205078125], [109.0, 57.958518981933594, 236.97608947753906, 67.8585205078125], null, [236.97608947753906, 57.958518981933594, 494.76544189453125, 67.8585205078125], null, null, [494.76544189453125, 57.958518981933594, 527.2916259765625, 67.8585205078125]], [[73.0, 67.8585205078125, 109.0, 77.75851821899414], [109.0, 67.8585205078125, 236.97608947753906, 77.75851821899414], null, [236.97608947753906, 67.8585205078125, 494.76544189453125, 77.75851821899414], null, null, [494.76544189453125, 67.8585205078125, 527.2916259765625, 77.75851821899414]], [[73.0, 77.75851821899414, 109.0, 87.65852355957031], [109.0, 77.75851821899414, 236.97608947753906, 87.65852355957031], null, [236.97608947753906, 77.75851821899414, 494.76544189453125, 87.65852355957031], null, null, [494.76544189453125, 77.75851821899414, 527.2916259765625, 87.65852355957031]], [[73.0, 87.65852355957031, 109.0, 97.55852127075195], [109.0, 87.65852355957031, 236.97608947753906, 97.55852127075195], null, [236.97608947753906, 87.65852355957031, 494.76544189453125, 97.55852127075195], null, null, [494.76544189453125, 87.65852355957031, 527.2916259765625, 97.55852127075195]], [[73.0, 97.55852127075195, 109.0, 107.45852661132812], [109.0, 97.55852127075195, 236.97608947753906, 107.45852661132812], null, [236.97608947753906, 97.55852127075195, 494.76544189453125, 107.45852661132812], null, null, [494.76544189453125, 97.55852127075195, 527.2916259765625, 107.45852661132812]], [[73.0, 107.45852661132812, 109.0, 117.35852432250977], [109.0, 107.45852661132812, 236.97608947753906, 117.35852432250977], null, [236.97608947753906, 107.45852661132812, 494.76544189453125, 117.35852432250977], null, null, [494.76544189453125, 107.45852661132812, 527.2916259765625, 117.35852432250977]], [[73.0, 117.35852432250977, 109.0, 127.25852966308594], [109.0, 117.35852432250977, 236.97608947753906, 127.25852966308594], null, [236.97608947753906, 117.35852432250977, 494.76544189453125, 127.25852966308594], null, null, [494.76544189453125, 117.35852432250977, 527.2916259765625, 127.25852966308594]], [[73.0, 127.25852966308594, 109.0, 136.70852661132812], [109.0, 127.25852966308594, 236.97608947753906, 136.70852661132812], null, [236.97608947753906, 127.25852966308594, 494.76544189453125, 136.70852661132812], null, null, [494.76544189453125, 127.25852966308594, 527.2916259765625, 136.70852661132812]], [[73.0, 136.70852661132812, 109.0, 141.6085205078125], [109.0, 136.70852661132812, 236.97608947753906, 141.6085205078125], null, [236.97608947753906, 136.70852661132812, 494.76544189453125, 141.6085205078125], null, null, [494.76544189453125, 136.70852661132812, 527.2916259765625, 141.6085205078125]], [[73.0, 141.6085205078125, 109.0, 150.6085205078125], [109.0, 141.6085205078125, 236.97608947753906, 150.6085205078125], null, [236.97608947753906, 141.6085205078125, 494.76544189453125, 150.6085205078125], null, null, [494.76544189453125, 141.6085205078125, 527.2916259765625, 150.6085205078125]], [[73.0, 150.6085205078125, 109.0, 155.50851440429688], [109.0, 150.6085205078125, 236.97608947753906, 155.50851440429688], null, [236.97608947753906, 150.6085205078125, 494.76544189453125, 155.50851440429688], null, null, [494.76544189453125, 150.6085205078125, 527.2916259765625, 155.50851440429688]], [[73.0, 155.50851440429688, 109.0, 164.95851135253906], [109.0, 155.50851440429688, 236.97608947753906, 164.95851135253906], null, [236.97608947753906, 155.50851440429688, 494.76544189453125, 164.95851135253906], null, null, [494.76544189453125, 155.50851440429688, 527.2916259765625, 164.95851135253906]], [[73.0, 164.95851135253906, 109.0, 174.40850830078125], [109.0, 164.95851135253906, 236.97608947753906, 174.40850830078125], null, [236.97608947753906, 164.95851135253906, 494.76544189453125, 174.40850830078125], null, null, [494.76544189453125, 164.95851135253906, 527.2916259765625, 174.40850830078125]], [[73.0, 174.40850830078125, 109.0, 180.30850219726562], [109.0, 174.40850830078125, 236.97608947753906, 180.30850219726562], null, [236.97608947753906, 174.40850830078125, 494.76544189453125, 180.30850219726562], null, null, [494.76544189453125, 174.40850830078125, 527.2916259765625, 180.30850219726562]], [[73.0, 180.30850219726562, 109.0, 189.7584991455078], [109.0, 180.30850219726562, 236.97608947753906, 189.7584991455078], null, [236.97608947753906, 180.30850219726562, 494.76544189453125, 189.7584991455078], null, null, [494.76544189453125, 180.30850219726562, 527.2916259765625, 189.7584991455078]], [[73.0, 189.7584991455078, 109.0, 199.20849609375], [109.0, 189.7584991455078, 236.97608947753906, 199.20849609375], null, [236.97608947753906, 189.7584991455078, 494.76544189453125, 199.20849609375], null, null, [494.76544189453125, 189.7584991455078, 527.2916259765625, 199.20849609375]], [[73.0, 199.20849609375, 109.0, 205.10848999023438], [109.0, 199.20849609375, 236.97608947753906, 205.10848999023438], null, [236.97608947753906, 199.20849609375, 494.76544189453125, 205.10848999023438], null, null, [494.76544189453125, 199.20849609375, 527.2916259765625, 205.10848999023438]], [[73.0, 205.10848999023438, 109.0, 214.55848693847656], [109.0, 205.10848999023438, 236.97608947753906, 214.55848693847656], null, [236.97608947753906, 205.10848999023438, 494.76544189453125, 214.55848693847656], null, null, [494.76544189453125, 205.10848999023438, 527.2916259765625, 214.55848693847656]], [[73.0, 214.55848693847656, 109.0, 224.45848083496094], [109.0, 214.55848693847656, 236.97608947753906, 224.45848083496094], null, [236.97608947753906, 214.55848693847656, 494.76544189453125, 224.45848083496094], null, null, [494.76544189453125, 214.55848693847656, 527.2916259765625, 224.45848083496094]], [[73.0, 224.45848083496094, 109.0, 234.3584747314453], [109.0, 224.45848083496094, 236.97608947753906, 234.3584747314453], null, [236.97608947753906, 224.45848083496094, 494.76544189453125, 234.3584747314453], null, null, [494.76544189453125, 224.45848083496094, 527.2916259765625, 234.3584747314453]], [[73.0, 234.3584747314453, 109.0, 243.8084716796875], [109.0, 234.3584747314453, 236.97608947753906, 243.8084716796875], null, [236.97608947753906, 234.3584747314453, 494.76544189453125, 243.8084716796875], null, null, [494.76544189453125, 234.3584747314453, 527.2916259765625, 243.8084716796875]], [[73.0, 243.8084716796875, 109.0, 260.65850830078125], [109.0, 243.8084716796875, 236.97608947753906, 260.65850830078125], null, [236.97608947753906, 243.8084716796875, 494.76544189453125, 260.65850830078125], null, null, [494.76544189453125, 243.8084716796875, 527.2916259765625, 260.65850830078125]], [[73.0, 260.65850830078125, 109.0, 269.65850830078125], [109.0, 260.65850830078125, 236.97608947753906, 269.65850830078125], null, [236.97608947753906, 260.65850830078125, 494.76544189453125, 269.65850830078125], null, null, [494.76544189453125, 260.65850830078125, 527.2916259765625, 269.65850830078125]], [[73.0, 269.65850830078125, 109.0, 304.4908752441406], [109.0, 269.65850830078125, 236.97608947753906, 304.4908752441406], null, [236.97608947753906, 269.65850830078125, 494.76544189453125, 304.4908752441406], null, null, [494.76544189453125, 269.65850830078125, 527.2916259765625, 304.4908752441406]], [[73.0, 304.4908752441406, 109.0, 312.4908752441406], [109.0, 304.4908752441406, 236.97608947753906, 312.4908752441406], null, [236.97608947753906, 304.4908752441406, 494.76544189453125, 312.4908752441406], null, null, [494.76544189453125, 304.4908752441406, 527.2916259765625, 312.4908752441406]]], "ordinal_in_selected_parse": 131, "extractor": "pdf_text", "bbox": [73.0, 48.05851745605469, 527.2916259765625, 312.4908752441406], "raw_overrides": [[40, 4, "SHAREHOLDERS’ EQUITY:"], [83, 1, "hareholders’"], [88, 1, "shareholders’"]], "spans": [], "image_path": "backend/var/p1-review/pdf-27.png", "image_paths": ["backend/var/p1-review/pdf-27.png", "backend/var/p1-review/pdf-27-p40.png"], "annotation_reason": "待人核对原页：text 策略疑似拆行、切词或边界缺失；可以改标签"}, "label": "fragmented", "current": [{"ordinal": 130, "pages": [39, 40], "differences": [{"cell": [78, 6], "frozen": "(19,154", "current": "(19,154)"}, {"cell": [81, 6], "frozen": "(7,172", "current": "(7,172)"}], "repairs": [], "raw_overrides": {"40,4": "SHAREHOLDERS’ EQUITY:", "78,6": "(19,154", "81,6": "(7,172", "83,1": "hareholders’", "88,1": "shareholders’"}}], "nearby": [{"ordinal": 128, "pages": [39], "rows": 66, "columns": 34}, {"ordinal": 129, "pages": [39], "rows": 1, "columns": 2}, {"ordinal": 130, "pages": [39, 40], "rows": 94, "columns": 7}, {"ordinal": 131, "pages": [40], "rows": 10, "columns": 28}, {"ordinal": 132, "pages": [40], "rows": 1, "columns": 3}, {"ordinal": 133, "pages": [40], "rows": 2, "columns": 7}]}

```

## 跨页负数原证据丢失的真实合并前网格冻结

- 开始时间（UTC）：`2026-10-03T10:19:36+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/capture-pdf-continuation-proof.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case_id": "pdf-27", "pairs": 1, "right_repairs": [[{"row": 10, "col": 3, "raw_fragment": "(19,154", "original_word": "(19,154)", "original_word_bbox": [496.27752685546875, 138.97500610351562, 529.7936401367188, 151.34100341796875], "rule": "同原格范围内唯一完整括号词元，数字主体相同；保留原格 bbox"}, {"row": 13, "col": 3, "raw_fragment": "(7,172", "original_word": "(7,172)", "original_word_bbox": [501.2815246582031, 162.77499389648438, 529.7936401367188, 175.1409912109375], "rule": "同原格范围内唯一完整括号词元，数字主体相同；保留原格 bbox"}]], "output": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\tests\\fixtures\\p2\\extension-regressions-v1\\pdf-continuation-negative-proof.json"}

```

## 扩展真实失败和修订2及原主表回归

- 开始时间（UTC）：`2026-10-03T10:20:37+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extension_regressions.py tests/test_p2_extraction_regressions.py tests/test_p2_core_label_revision.py -q`
- 退出码：`0`

```text
.......................................                                  [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 续页保留修复证据后重验真实40表PDF双通道硬门

- 开始时间（UTC）：`2026-10-03T10:20:42+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_pdf_acceptance_probe.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 46, "llm_candidates": 44, "independent_suggestions": 136, "rejected_suggestions": 92, "example": [{"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "69070136376.12", "source_cell": [2, 3]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 42, "llm_candidates": 40, "independent_suggestions": 79, "rejected_suggestions": 39, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
{"case": "pdf-03", "human_label": "healthy", "needs_review": false, "rule_candidates": 32, "llm_candidates": 32, "independent_suggestions": 93, "rejected_suggestions": 61, "example": [{"metric": "total_operating_revenue", "value": "174144069958.25", "source_cell": [1, 2]}, {"metric": "total_operating_revenue", "value": "150560330316.45", "source_cell": [1, 3]}]}
{"case": "pdf-04", "human_label": "healthy", "needs_review": false, "rule_candidates": 22, "llm_candidates": 22, "independent_suggestions": 51, "rejected_suggestions": 29, "example": [{"metric": "total_revenue", "value": "94526736836.41", "source_cell": [1, 2]}, {"metric": "total_revenue", "value": "81415570788.59", "source_cell": [1, 3]}]}
{"case": "pdf-05", "human_label": "healthy", "needs_review": false, "rule_candidates": 10, "llm_candidates": 6, "independent_suggestions": 61, "rejected_suggestions": 55, "example": [{"metric": "cfo_operating", "value": "92463692168.43", "source_cell": [27, 2]}, {"metric": "cfo_operating", "value": "66593247721.09", "source_cell": [27, 3]}]}
{"case": "pdf-06", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-07", "human_label": "healthy", "needs_review": false, "rule_candidates": 14, "llm_candidates": 10, "independent_suggestions": 50, "rejected_suggestions": 40, "example": [{"metric": "cfo_operating", "value": "36826593268.70", "source_cell": [11, 2]}, {"metric": "cfo_operating", "value": "28896651387.31", "source_cell": [11, 3]}]}
{"case": "pdf-08", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-09", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 5, "rejected_suggestions": 5, "example": []}
{"case": "pdf-10", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 9, "rejected_suggestions": 9, "example": []}
{"case": "pdf-11", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-12", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-13", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-14", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 7, "rejected_suggestions": 7, "example": []}
{"case": "pdf-15", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-16", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-17", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-18", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 4, "rejected_suggestions": 4, "example": []}
{"case": "pdf-19", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 16, "rejected_suggestions": 16, "example": []}
{"case": "pdf-20", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-21", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-22", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 11, "rejected_suggestions": 11, "example": []}
{"case": "pdf-23", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-24", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 60, "rejected_suggestions": 60, "example": []}
{"case": "pdf-25", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-26", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-27", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 58, "rejected_suggestions": 58, "example": []}
{"case": "pdf-28", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 36, "rejected_suggestions": 36, "example": []}
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 15, "rejected_suggestions": 15, "example": []}
{"case": "pdf-30", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 45, "rejected_suggestions": 45, "example": []}
{"case": "pdf-31", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 44, "rejected_suggestions": 44, "example": []}
{"case": "pdf-32", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-33", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-34", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 59, "rejected_suggestions": 59, "example": []}
{"case": "pdf-35", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 54, "rejected_suggestions": 54, "example": []}
{"case": "pdf-36", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-37", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-38", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 56, "rejected_suggestions": 56, "example": []}
{"case": "pdf-39", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-40", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 33, "rejected_suggestions": 33, "example": []}
{"counts": {"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0, "healthy_rejected_by_gate": 0, "fragmented_received_suggestions": 20}, "fragment_leaks": [], "status": "passed"}

```
