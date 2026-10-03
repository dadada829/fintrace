# P2 完整开发基线的确定性抽取修复

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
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
