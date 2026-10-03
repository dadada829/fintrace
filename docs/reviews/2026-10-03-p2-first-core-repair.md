
## 首次核心失败三报告全原文主表及实际错误来源冻结

- 开始时间（UTC）：`2026-10-03T11:00:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/capture-first-core-failures.py`
- 退出码：`0`

```text
{"document": "pg-2024", "ordinal": 19, "title": null, "pages": [], "kind": "cash_flow", "scope": "consolidated", "candidates": 6, "gap_reasons": {"标签未匹配到指标": 3}}
{"document": "pg-2024", "ordinal": 29, "title": "Consolidated Statements of Earnings", "pages": [], "kind": "other", "scope": "consolidated", "candidates": 0, "gap_reasons": {"other 表不抽：期间形态未验证": 1}}
{"document": "pg-2024", "ordinal": 31, "title": "Consolidated Balance Sheets", "pages": [], "kind": "balance_sheet", "scope": "consolidated", "candidates": 36, "gap_reasons": {"标签未匹配到指标": 11, "同表同指标多行，合计行优先：保留 'Total inventories' 所在行": 3}}
{"document": "pg-2024", "ordinal": 33, "title": "Consolidated Statements of Cash Flows", "pages": [], "kind": "cash_flow", "scope": "consolidated", "candidates": 15, "gap_reasons": {"标签未匹配到指标": 23, "指标与报表类型不符：表是 cash_flow，指标属于 income_statement": 1, "指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet": 4}}
{"document": "pep-2024", "ordinal": 20, "title": null, "pages": [], "kind": "cash_flow", "scope": "consolidated", "candidates": 2, "gap_reasons": {"标签未匹配到指标": 2}}
{"document": "pep-2024", "ordinal": 27, "title": "Consolidated Statement of Income", "pages": [], "kind": "income_statement", "scope": "consolidated", "candidates": 30, "gap_reasons": {"标签未匹配到指标": 6, "指标与报表类型不符：表是 income_statement，指标属于 balance_sheet": 2}}
{"document": "pep-2024", "ordinal": 31, "title": "Consolidated Statement of Cash Flows", "pages": [], "kind": "cash_flow", "scope": "consolidated", "candidates": 9, "gap_reasons": {"指标与报表类型不符：表是 cash_flow，指标属于 income_statement": 1, "标签未匹配到指标": 25, "指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet": 5}}
{"document": "pep-2024", "ordinal": 35, "title": "Consolidated Balance Sheet", "pages": [], "kind": "balance_sheet", "scope": "consolidated", "candidates": 44, "gap_reasons": {"标签未匹配到指标": 9, "同表同指标多行，合计行优先：保留 'Total Equity' 所在行": 1}}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"document": "ashare-600887-2024", "ordinal": 149, "title": "合并资产负债表", "pages": [87, 88], "kind": "balance_sheet", "scope": "consolidated", "candidates": 16, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "PDF 行含相邻列文字碎片": 21, "标签未匹配到指标": 31, "PDF 标签不完整或含未验证的限定词": 1}}
{"document": "ashare-600887-2024", "ordinal": 150, "title": "合并资产负债表", "pages": [87], "kind": "balance_sheet", "scope": "consolidated", "candidates": 0, "gap_reasons": {"未识别出期间列": 1}}
{"document": "ashare-600887-2024", "ordinal": 153, "title": "母公司资产负债表", "pages": [89, 90], "kind": "balance_sheet", "scope": "parent", "candidates": 46, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "标签未匹配到指标": 20, "PDF 行含相邻列文字碎片": 2, "PDF 标签不完整或含未验证的限定词": 2}}
{"document": "ashare-600887-2024", "ordinal": 157, "title": "合并利润表", "pages": [91, 92], "kind": "income_statement", "scope": "consolidated", "candidates": 18, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "PDF 行含相邻列文字碎片": 6, "PDF 标签不完整或含未验证的限定词": 6, "标签未匹配到指标": 16, "指标与报表类型不符：表是 income_statement，指标属于 balance_sheet": 7}}
{"document": "ashare-600887-2024", "ordinal": 161, "title": "母公司利润表", "pages": [93], "kind": "income_statement", "scope": "parent", "candidates": 16, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "PDF 行含相邻列文字碎片": 1, "PDF 标签不完整或含未验证的限定词": 6, "标签未匹配到指标": 9, "指标与报表类型不符：表是 income_statement，指标属于 balance_sheet": 3}}
{"document": "ashare-600887-2024", "ordinal": 162, "title": "母公司利润表", "pages": [93], "kind": "income_statement", "scope": "parent", "candidates": 18, "gap_reasons": {"PDF 标签不完整或含未验证的限定词": 6, "标签未匹配到指标": 9, "指标与报表类型不符：表是 income_statement，指标属于 balance_sheet": 3}}
{"document": "ashare-600887-2024", "ordinal": 163, "title": "合并现金流量表", "pages": [94, 95], "kind": "cash_flow", "scope": "consolidated", "candidates": 16, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "标签未匹配到指标": 26, "指标与报表类型不符：表是 cash_flow，指标属于 income_statement": 1, "指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet": 1, "PDF 标签不完整或含未验证的限定词": 1}}
{"document": "ashare-600887-2024", "ordinal": 167, "title": "母公司现金流量表", "pages": [96], "kind": "cash_flow", "scope": "parent", "candidates": 16, "gap_reasons": {"行内没有可解析且能归属期间的数值": 1, "标签未匹配到指标": 19, "指标与报表类型不符：表是 cash_flow，指标属于 income_statement": 1, "指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet": 1, "PDF 标签不完整或含未验证的限定词": 1}}

```

## 封存首次核心真实失败主表与新成员冻结

- 开始时间（UTC）：`2026-10-03T11:18:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/freeze-first-core-regressions.py`
- 退出码：`0`

```text
{"regressions": [{"file": "pg-2024.json", "sha256": "4c887075b7dead9b8fe9df022a90f1e0c3a0ba42cc09af8443a87991a4953a4e", "bytes": 100943}, {"file": "pep-2024.json", "sha256": "96fc521f922d0bff4d672459db7571506672eacecdd7813fce08a00de978236a", "bytes": 141356}, {"file": "ashare-600887-2024.json", "sha256": "c8ce43cfb74ed8a55a13d5020133c5791d221147abfb5e0a6d68f91c33d32fc8", "bytes": 443243}], "new_roster_sha256": "1b727516c4d64798574338cf5420b12f1d24d1eb5175af3b3e28af5175e1c9d2"}

```

## 首次核心四项真实缺陷与既有开发验收回归

- 开始时间（UTC）：`2026-10-03T11:21:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_first_core_regressions.py tests/test_p2_gold_eval.py tests/test_p2_extraction_regressions.py tests/test_p2_extension_regressions.py tests/test_p2_core_label_revision.py -q --no-cov`
- 退出码：`0`

```text
........................................................................ [ 98%]
.                                                                        [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```
