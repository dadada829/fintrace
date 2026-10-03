# P2 当前候选的季度、港股与附注独立筛查

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | c89e1eb；生产71307d6481e6 | 扩展及PDF硬门完整阶段本地提交（UTC 10:29:08） | exit 0；原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 筛查前冻结七份既有扩展报告与九份辅助参考缓存（UTC 09:42:04） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 当前候选六份季度完整原文生产解析，仅扩展候选筛查（UTC 09:42:06） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 季度全部选定候选对冻结新浪辅助缓存，同口径缺失保留no_data（UTC 09:43:29） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 当前候选港交所2024年报原报表页解析，独立于年度核心（UTC 09:44:49） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 港股固定十条完整身份筛查，精确期间与HKD倍率门（UTC 09:48:03） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 港交所精度缺口原页日期声明与真实网格冻结诊断（UTC 09:54:50） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 冻结季度多个原金额及港股明确报表日期的真实回归输入（UTC 09:58:32） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 真实季度拼格、港股明确日期与旧PDF网格身份回归（UTC 10:07:35） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 扩展补修及PDF原网格复现Ruff整理（UTC 10:08:28） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 扩展补修及PDF原网格复现格式整理（UTC 10:08:30） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 修复后六份季度报告全原文复验（UTC 10:21:14） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 修复后季度全候选辅助参考裁决（UTC 10:22:50） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 港股原表完整日期继承后生产解析（UTC 10:22:51） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 港股十条固定完整身份复验保留未覆盖项（UTC 10:23:35） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 独立扩展原输入前后裁决在线响应及探针字节封存（UTC 10:24:24） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 按实际输出路径完成独立扩展无覆盖字节封存（UTC 10:25:11） | exit 0；完整原输出见同名节 |

本轮代码为 `20a8193`，生产摘要 `6a6510050bc8516c78802d6d2fa0ae70f8878dd4b007b48cdaf8241077ec4cc5`。
只运行早已消费的六份季度报告与港交所 2024 年报；原报告、参考缓存与输出分别留存摘要。
年度核心评测仍在独立进行，扩展报告不混入其 781 事实、官方双来源或未见报告分母。

季度按全部已支持且按生产权威顺序选定的候选，核对冻结新浪辅助缓存；该分母是候选辅助筛查，
不是人工事实金标准。参考缺失和未披露币种继续计 no_data，新浪不算官方核心来源。
港股只评分代码中原先已固定的十条完整身份，要求精确期间与 HKD/百万倍率。
附注没有冻结的事实标签集：返回项精确率、覆盖率、全分母 exact 的分母未建立，记未评测，
不能以空分母宣称通过或已覆盖附注明细。

## 筛查前冻结七份既有扩展报告与九份辅助参考缓存

- 开始时间（UTC）：`2026-10-03T09:42:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/freeze-extension-inputs.py`
- 退出码：`0`

```text
{"production_sha256": "6a6510050bc8516c78802d6d2fa0ae70f8878dd4b007b48cdaf8241077ec4cc5", "documents": [{"path": "backend/var/samples/a-share/quarterly/000001-q1-2024.pdf", "sha256": "9ed22f9d580364b36cac2b93b6cb1d22e5962e36d37833ee4b2b6d12e8a0bf88", "source_url": "https://static.cninfo.com.cn/finalpage/2024-04-20/1219692666.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/a-share/quarterly/000001-q3-2024.pdf", "sha256": "1edf66054bae9b26ce2cc2e0134d3b7bf2859743cd4bd40508071b4bcb7ecdfe", "source_url": "https://static.cninfo.com.cn/finalpage/2024-10-19/1221432574.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/a-share/quarterly/300750-q1-2024.pdf", "sha256": "7be8765c33298b96a1010e61a7bcac3212db7f58dc3d360888548cfd11424265", "source_url": "https://static.cninfo.com.cn/finalpage/2024-04-16/1219619642.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/a-share/quarterly/300750-q3-2024.pdf", "sha256": "a0134958d264a2a1630f4006208952f9498bafa8d74f3362b5d6c50a1cbce331", "source_url": "https://static.cninfo.com.cn/finalpage/2024-10-19/1221432744.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/a-share/quarterly/600519-q1-2024.pdf", "sha256": "b706e237e25ff54a0bde7070a13b019a5e1eec7f412eb9d0baf33e750a7c32e2", "source_url": "https://static.cninfo.com.cn/finalpage/2024-04-27/1219875828.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/a-share/quarterly/600519-q3-2024.pdf", "sha256": "ebeccbbe12b5b1a9dfa5ada16c956cba6fa30a6fb917f95856da16c1a719ce98", "source_url": "https://static.cninfo.com.cn/finalpage/2024-10-26/1221523519.PDF", "purpose": "consumed_extension_only"}, {"path": "backend/var/samples/hk-share/00388-2024-annual.pdf", "sha256": "de85cbd934a5365aaa1059901afcb1e357525cbf1e5fc4c91a9be89067eac41f", "source_url": "https://www.hkexnews.hk/listedco/listconews/sehk/2025/0317/2025031700225.pdf", "purpose": "consumed_extension_only"}], "references": [{"path": "backend/var/samples/a-share/sina-sz000001-资产负债表.json", "copy": "sina-sz000001-资产负债表.json", "sha256": "a06f1f23d1cdb6189fd31693b912c2f423ee6aa89a678bfccdd481131243054d", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sz000001-利润表.json", "copy": "sina-sz000001-利润表.json", "sha256": "1d2ea38184b45702d68ae5e1e67ab6d10ac12f250d198ad935735a2ea8c7f2a3", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sz000001-现金流量表.json", "copy": "sina-sz000001-现金流量表.json", "sha256": "95ba4c7c7c1111045a3418ac6d1ee5d2fdf3a469d6c12348839d1abfa74cd41c", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sh600519-资产负债表.json", "copy": "sina-sh600519-资产负债表.json", "sha256": "c16a1127b98a05b63910df2fd28c668114912f084806c9156f6ce39937d698fd", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sh600519-利润表.json", "copy": "sina-sh600519-利润表.json", "sha256": "dff70535da52379578aebf09e51b622857604445c856c88f55da531846b61dfc", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sh600519-现金流量表.json", "copy": "sina-sh600519-现金流量表.json", "sha256": "e57be255ed315d01886411d3217376a8b8b287b1ad8b09c93d2e414a41ce2707", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sz300750-资产负债表.json", "copy": "sina-sz300750-资产负债表.json", "sha256": "523b9e9efbc6c738deaba3aa6c6a18988e4e9337d1060cf82963b15bcae16368", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sz300750-利润表.json", "copy": "sina-sz300750-利润表.json", "sha256": "fcadaa15dd42a13809642d80262c94cd2b22d63699e0b0bc95283677b12282b3", "kind": "auxiliary_sina_only"}, {"path": "backend/var/samples/a-share/sina-sz300750-现金流量表.json", "copy": "sina-sz300750-现金流量表.json", "sha256": "6f232b85644f235957a902300b0f952665e9fc1f2b919d47e9035197359dfe93", "kind": "auxiliary_sina_only"}], "boundary": "早已消费扩展，只筛查；不混核心分母；输入先冻结，禁止读取新保留集"}

```

## 当前候选六份季度完整原文生产解析，仅扩展候选筛查

- 开始时间（UTC）：`2026-10-03T09:42:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_priority_probe.py --full --samples-dir backend/var/samples/a-share/quarterly --output backend/var/p2-current-quarters-priority.json`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001-q1-2024.pdf: candidates=120 gaps=303
000001-q3-2024.pdf: candidates=63 gaps=286
300750-q1-2024.pdf: candidates=74 gaps=109
300750-q3-2024.pdf: candidates=76 gaps=113
600519-q1-2024.pdf: candidates=90 gaps=114
600519-q3-2024.pdf: candidates=90 gaps=118
完整明细 JSON：backend\var\p2-current-quarters-priority.json

```

## 季度全部选定候选对冻结新浪辅助缓存，同口径缺失保留no_data

- 开始时间（UTC）：`2026-10-03T09:43:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_a_share_validation_probe.py --probe backend/var/p2-current-quarters-priority.json`
- 退出码：`1`

```text
000001-q1-2024.pdf (sz000001): 候选=60，源候选=116，新浪规范化观察值=3635，裁决={'match': 50, 'no_data': 10}，no_data原因={'独立来源没有相同口径的数据': 10}，no_data范围分类={'无该指标同期间观察值': 10}
000001-q3-2024.pdf (sz000001): 候选=33，源候选=63，新浪规范化观察值=3635，裁决={'match': 28, 'no_data': 4, 'mismatch': 1}，no_data原因={'独立来源没有相同口径的数据': 4}，no_data范围分类={'无该指标同期间观察值': 4}
数值差异: other_income cell= [20, 4] 抽取= 133211000000 参考= 211000000.0
300750-q1-2024.pdf (sz300750): 候选=72，源候选=74，新浪规范化观察值=1801，裁决={'no_data': 72}，no_data原因={'缺少完整口径、币种或精确日期': 72}，no_data范围分类={}
300750-q3-2024.pdf (sz300750): 候选=74，源候选=76，新浪规范化观察值=1801，裁决={'no_data': 74}，no_data原因={'缺少完整口径、币种或精确日期': 74}，no_data范围分类={}
600519-q1-2024.pdf (sh600519): 候选=86，源候选=90，新浪规范化观察值=3980，裁决={'match': 73, 'no_data': 13}，no_data原因={'独立来源没有相同口径的数据': 13}，no_data范围分类={'无该指标同期间观察值': 13}
600519-q3-2024.pdf (sh600519): 候选=86，源候选=90，新浪规范化观察值=3980，裁决={'match': 73, 'no_data': 13}，no_data原因={'独立来源没有相同口径的数据': 13}，no_data范围分类={'无该指标同期间观察值': 13}
验证明细写入 Git 忽略文件：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-current-quarters-validation.json
总计：报告=6，已比较候选=411，新浪规范化观察值=18832，裁决={'match': 224, 'no_data': 186, 'mismatch': 1}，不完整报告=0，no_data原因={'独立来源没有相同口径的数据': 40, '缺少完整口径、币种或精确日期': 146}，no_data范围分类={'无该指标同期间观察值': 40}

```

## 当前候选港交所2024年报原报表页解析，独立于年度核心

- 开始时间（UTC）：`2026-10-03T09:44:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_priority_probe.py --samples-dir backend/var/samples/hk-share --output backend/var/p2-current-hk-priority.json`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
00388-2024-annual.pdf: candidates=7 gaps=148
完整明细 JSON：backend\var\p2-current-hk-priority.json

```

## 港股固定十条完整身份筛查，精确期间与HKD倍率门

- 开始时间（UTC）：`2026-10-03T09:48:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_hk_validation_probe.py --probe backend/var/p2-current-hk-priority.json`
- 退出码：`1`

```text
investment_income 2024-12-31 expected=10755 no_data
investment_income 2023-12-31 expected=10972 no_data
operating_income 2024-12-31 expected=14879 no_data
operating_income 2023-12-31 expected=13385 no_data
retained_earnings 2024-12-31 expected=21890 no_data
retained_earnings 2023-12-31 expected=19723 no_data
total_equity 2024-12-31 expected=54407 no_data
total_equity 2023-12-31 expected=51796 no_data
total_liabilities_and_equity 2024-12-31 expected=381629 no_data
total_liabilities_and_equity 2023-12-31 expected=341179 no_data
gold=10 facts=7 match=0 mismatch=0 no_data=10

```

## 港交所精度缺口原页日期声明与真实网格冻结诊断

- 开始时间（UTC）：`2026-10-03T09:54:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/capture-hk-original-date.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"file": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p2-data\\hk-original-date-v1.json", "original_headers": [{"ordinal": 0, "page": 142, "grid_head": [["Consolidated Income Statement", "", "", ""], ["", "", "", ""], ["For the year ended 31 December 2024", "", "", ""], ["", "", "", ""], ["", "", "2024", "2023"], ["", "Note", "$m", "$m"], ["", "", "", ""], ["Trading fees and trading tariffs", "5(a)", "7,189", "6,081"]], "period_labels": {"2": "2024", "3": "2023"}}, {"ordinal": 3, "page": 144, "grid_head": [["Consolidated S", "tateme", "nt of F", "inancial", "Position", "", "", ""], ["", "", "", "", "", "", "", ""], ["At 31 December 2024", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", ""], ["", "", "", "At 31 De", "c 2024", "A", "t 31 Dec 2023", ""], ["", "", "", "", "", "", "", ""], ["", "", "", "Current Non-cu", "rrent Total", "Current", "Non-current", "Total"], ["", "", "Note", "$m", "$m $m", "$m", "$m", "$m"]], "period_labels": {"4": "2024", "6": "2023"}}]}

```

## 冻结季度多个原金额及港股明确报表日期的真实回归输入

- 开始时间（UTC）：`2026-10-03T09:58:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/freeze-extension-regressions.py`
- 退出码：`0`

```text
[{"file": "quarterly-multiple-amounts.json", "original": "backend/var/p2-data/quarterly-source-error-v1.json", "sha256": "dcd9d0ec42dfaef11856c6e8d123dae5080095bcb9dd89e1684e1268382e840c"}, {"file": "hk-explicit-statement-date.json", "original": "backend/var/p2-data/hk-original-date-v1.json", "sha256": "17c32fbb0a102c4ad04e0b7f27e20f96757d5728c5676ff3e0dc2f35d06cdb59"}]

```

## 真实季度拼格、港股明确日期与旧PDF网格身份回归

- 开始时间（UTC）：`2026-10-03T10:07:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_extension_regressions.py tests/test_p2_extraction_regressions.py tests/test_p2_core_label_revision.py -q --no-cov`
- 退出码：`0`

```text
......................................                                   [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 扩展补修及PDF原网格复现Ruff整理

- 开始时间（UTC）：`2026-10-03T10:08:28+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix app/ingest/periods.py app/facts/pdf_guard.py app/facts/extractor.py app/facts/llm_extractor.py ../scripts/p2_pdf_acceptance_probe.py tests/test_p2_extension_regressions.py`
- 退出码：`1`

```text
E501 Line too long (101 > 100)
  --> tests\test_p2_extension_regressions.py:88:101
   |
86 | def test_extension_regression_source_bytes_remain_frozen():
87 |     for entry in record("ledger.json"):
88 |         assert hashlib.sha256((FIXTURES / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
   |                                                                                                     ^

Found 1 error.

```

## 扩展补修及PDF原网格复现格式整理

- 开始时间（UTC）：`2026-10-03T10:08:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/ingest/periods.py app/facts/pdf_guard.py app/facts/extractor.py app/facts/llm_extractor.py ../scripts/p2_pdf_acceptance_probe.py tests/test_p2_extension_regressions.py`
- 退出码：`0`

```text
1 file reformatted, 5 files left unchanged

```

## 修复后六份季度报告全原文复验

- 开始时间（UTC）：`2026-10-03T10:21:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_priority_probe.py --full --samples-dir backend/var/samples/a-share/quarterly --output backend/var/p2-current-quarters-priority-v2.json`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001-q1-2024.pdf: candidates=120 gaps=303
000001-q3-2024.pdf: candidates=62 gaps=287
300750-q1-2024.pdf: candidates=74 gaps=109
300750-q3-2024.pdf: candidates=76 gaps=113
600519-q1-2024.pdf: candidates=90 gaps=114
600519-q3-2024.pdf: candidates=90 gaps=118
完整明细 JSON：backend\var\p2-current-quarters-priority-v2.json

```

## 修复后季度全候选辅助参考裁决

- 开始时间（UTC）：`2026-10-03T10:22:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_a_share_validation_probe.py --probe backend/var/p2-current-quarters-priority-v2.json`
- 退出码：`1`

```text
000001-q1-2024.pdf (sz000001): 候选=60，源候选=116，新浪规范化观察值=3635，裁决={'match': 50, 'no_data': 10}，no_data原因={'独立来源没有相同口径的数据': 10}，no_data范围分类={'无该指标同期间观察值': 10}
000001-q3-2024.pdf (sz000001): 候选=32，源候选=62，新浪规范化观察值=3635，裁决={'match': 28, 'no_data': 4}，no_data原因={'独立来源没有相同口径的数据': 4}，no_data范围分类={'无该指标同期间观察值': 4}
300750-q1-2024.pdf (sz300750): 候选=72，源候选=74，新浪规范化观察值=1801，裁决={'no_data': 72}，no_data原因={'缺少完整口径、币种或精确日期': 72}，no_data范围分类={}
300750-q3-2024.pdf (sz300750): 候选=74，源候选=76，新浪规范化观察值=1801，裁决={'no_data': 74}，no_data原因={'缺少完整口径、币种或精确日期': 74}，no_data范围分类={}
600519-q1-2024.pdf (sh600519): 候选=86，源候选=90，新浪规范化观察值=3980，裁决={'match': 73, 'no_data': 13}，no_data原因={'独立来源没有相同口径的数据': 13}，no_data范围分类={'无该指标同期间观察值': 13}
600519-q3-2024.pdf (sh600519): 候选=86，源候选=90，新浪规范化观察值=3980，裁决={'match': 73, 'no_data': 13}，no_data原因={'独立来源没有相同口径的数据': 13}，no_data范围分类={'无该指标同期间观察值': 13}
验证明细写入 Git 忽略文件：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-current-quarters-priority-v2-validation.json
总计：报告=6，已比较候选=410，新浪规范化观察值=18832，裁决={'match': 224, 'no_data': 186}，不完整报告=0，no_data原因={'独立来源没有相同口径的数据': 40, '缺少完整口径、币种或精确日期': 146}，no_data范围分类={'无该指标同期间观察值': 40}

```

## 港股原表完整日期继承后生产解析

- 开始时间（UTC）：`2026-10-03T10:22:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_priority_probe.py --samples-dir backend/var/samples/hk-share --output backend/var/p2-current-hk-priority-v2.json`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
00388-2024-annual.pdf: candidates=7 gaps=148
完整明细 JSON：backend\var\p2-current-hk-priority-v2.json

```

## 港股十条固定完整身份复验保留未覆盖项

- 开始时间（UTC）：`2026-10-03T10:23:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_hk_validation_probe.py --probe backend/var/p2-current-hk-priority-v2.json`
- 退出码：`1`

```text
investment_income 2024-12-31 expected=10755 match
investment_income 2023-12-31 expected=10972 match
operating_income 2024-12-31 expected=14879 match
operating_income 2023-12-31 expected=13385 match
retained_earnings 2024-12-31 expected=21890 match
retained_earnings 2023-12-31 expected=19723 no_data
total_equity 2024-12-31 expected=54407 match
total_equity 2023-12-31 expected=51796 no_data
total_liabilities_and_equity 2024-12-31 expected=381629 match
total_liabilities_and_equity 2023-12-31 expected=341179 no_data
gold=10 facts=7 match=7 mismatch=0 no_data=3

```

## 独立扩展原输入前后裁决在线响应及探针字节封存

- 开始时间（UTC）：`2026-10-03T10:24:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/seal-extension-stage.py`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\seal-extension-stage.py", line 28, in <module>
    raw=(root/source).read_bytes()
        ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\pathlib.py", line 1050, in read_bytes
    with self.open(mode='rb') as f:
         ^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\pathlib.py", line 1044, in open
    return io.open(self, mode, buffering, encoding, errors, newline)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p2-current-quarters-priority-validation.json'

```

## 按实际输出路径完成独立扩展无覆盖字节封存

- 开始时间（UTC）：`2026-10-03T10:25:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/seal-extension-stage.py`
- 退出码：`0`

```text
{"files": 25, "bytes": 5682383, "ledger": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\docs\\reviews\\p2-extensions-v1\\ledger.json", "online_production": "71307d6481e6a74c912ad9ebdd1ef5972bbf75098cf2e1985e324af07e14afc8"}

```

## 修复与独立分母结论

| 发现 | 真实原证据 | 修复及回归 | 实测结果 |
|---|---|---|---|
| F-E01 季度两个期间金额粘进一格 | 平安 Q3 原页31，`133`、`211` 是两个独立词，原格为 `133 211` | PDF 单格出现多段数字，两条事实路径拒收该格；同一行其他期间仍保留；真实网格回归 | 辅助筛查从 411 候选/224 match/1 mismatch/186 no_data 变为 410/224/0/186，仍 exit 1 |
| F-E02 港股明示完整日期被位置年份提示遮蔽 | 港交所原页142的完整年度截止声明及页144完整时点声明 | 只继承同一原表明确、有效且不矛盾的月日；裸年份、矛盾和无效日期仍 YEAR；真实两表及负向回归 | 固定10条从 0 match/0 mismatch/10 no_data 变为 7/0/3，仍 exit 1 |
| F-E03 跨页合并丢失修复前原格证据 | AAPL PDF 原页39–40续表，原 `(19,154`、`(7,172` 与唯一完整原词证明 | 原格修复记录随逻辑行列投影，保留原词框；人工旧网格匹配使用可验证的修复前格，实际抽取仍使用当前生产格；真实合并前双表回归 | 40表人工硬门通过；碎表20/20双通道拒收、健康误拒0/20 |

年度开发集的644事实全部精确匹配，SEC官方参考350/352（99.4318%）；该运行因PDF硬门失败，
整体状态仍 `failed`，原始输出在 `p2-development-v2/complete-first-run` 字节封存。两条官方
未匹配均为 WMT 总权益概念的来源冲突/no_data，保留分类，未按已知答案改映射。
最终生产摘要为 `71307d6481e6a74c912ad9ebdd1ef5972bbf75098cf2e1985e324af07e14afc8`。

季度当前辅助参考分母410，匹配224、缺数据186、不匹配0；参考没有同口径值40，缺完整口径/币种/日期146。
该分母由当前支持候选产生，拼格被拒收后减少1并留缺口，不是被冻结的核心事实分母。
港股固定完整身份分母10，匹配7、缺数据3、不匹配0。两项扩展均未全覆盖，不宣称通过。
附注未建立独立事实金标准，三个业务指标及其分母记未评测；阶段核心退出契约不含附注全量覆盖。

扩展原输入、九份辅助缓存、前后生产输出、实际错误网格、在线响应与诊断脚本在
`p2-extensions-v1/ledger.json` 中绑定原字节摘要。大文件按顺序拼接 `.part-NN` 后应匹配整文件摘要。
最后真实在线模型为三批完整、59条原格绑定、原格差异0、每表非空；保留JSON Schema
400响应及JSON Object fallback的200响应，不把降级隐藏。该专项独立于规则核心评分。

## 扩展及PDF硬门完整阶段本地提交

- 开始时间（UTC）：`2026-10-03T10:29:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-data/extension-stage-commit.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791023349-33916.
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
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791023349-33916.
[main c89e1eb] fix(p2): 修复季度拼格、港股日期及跨页原证据并完成硬门复验
 53 files changed, 316771 insertions(+), 9 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/extension-regressions-v1/hk-explicit-statement-date.json
 create mode 100644 backend/tests/fixtures/p2/extension-regressions-v1/ledger.json
 create mode 100644 backend/tests/fixtures/p2/extension-regressions-v1/pdf-continuation-negative-proof.json
 create mode 100644 backend/tests/fixtures/p2/extension-regressions-v1/pdf-reviewed-negative-repair.json
 create mode 100644 backend/tests/fixtures/p2/extension-regressions-v1/quarterly-multiple-amounts.json
 create mode 100644 backend/tests/test_p2_extension_regressions.py
 create mode 100644 docs/reviews/2026-10-03-p2-extension-status.md
 create mode 100644 docs/reviews/2026-10-03-p2-extraction-quality-final.md
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/cases.csv
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/details.json.part-01
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/details.json.part-02
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/details.json.part-03
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/ledger.json
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/report.md
 create mode 100644 docs/reviews/p2-development-v2/complete-first-run/summary.json
 create mode 100644 docs/reviews/p2-extensions-v1/freeze-inputs.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/hk-after.json
 create mode 100644 docs/reviews/p2-extensions-v1/hk-before.json
 create mode 100644 docs/reviews/p2-extensions-v1/hk-original-date.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/inputs.json
 create mode 100644 docs/reviews/p2-extensions-v1/ledger.json
 create mode 100644 docs/reviews/p2-extensions-v1/online-final.json
 create mode 100644 docs/reviews/p2-extensions-v1/pdf-continuation-before.json
 create mode 100644 docs/reviews/p2-extensions-v1/pdf-continuation-capture.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/pdf-original-grid.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/quarterly-after-validation.json
 create mode 100644 docs/reviews/p2-extensions-v1/quarterly-after.json
 create mode 100644 docs/reviews/p2-extensions-v1/quarterly-before-validation.json
 create mode 100644 docs/reviews/p2-extensions-v1/quarterly-before.json
 create mode 100644 docs/reviews/p2-extensions-v1/quarterly-original-error.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/seal-evaluation.py.txt
 create mode 100644 docs/reviews/p2-extensions-v1/seal-extension.py.txt
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sh600519-\345\210\251\346\266\246\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sh600519-\347\216\260\351\207\221\346\265\201\351\207\217\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sh600519-\350\265\204\344\272\247\350\264\237\345\200\272\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz000001-\345\210\251\346\266\246\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz000001-\347\216\260\351\207\221\346\265\201\351\207\217\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz000001-\350\265\204\344\272\247\350\264\237\345\200\272\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz300750-\345\210\251\346\266\246\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz300750-\347\216\260\351\207\221\346\265\201\351\207\217\350\241\250.json"
 create mode 100644 "docs/reviews/p2-extensions-v1/sina-sz300750-\350\265\204\344\272\247\350\264\237\345\200\272\350\241\250.json"

```

## 独立扩展三指标及分母

| 范围 | 匹配/返回/全部 | 返回项精确率 | 覆盖率 | 全分母 exact |
|---|---|---|---|---|
| 季度候选辅助筛查 | 224/224/410 | 100.000000% | 54.634146% | 54.634146% |
| 港股固定完整身份 | 7/7/10 | 100.000000% | 70.000000% | 70.000000% |
| 附注明细 | 分母未建立 | 未评测 | 未评测 | 未评测 |

季度是所支持候选对辅助缓存的覆盖，港股是原来固定十条完整身份的覆盖；二者不代表全部报告/指标的独立金标准覆盖，缺数据照计失败。
