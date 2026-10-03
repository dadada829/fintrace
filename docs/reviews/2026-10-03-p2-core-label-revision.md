# P2 核心候审标签修订 2 与开发集复验

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | 291b095 后标签修订 | 根据独立原生行身份和原词证明冻结候审修订2（UTC 09:27:58） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2完整781事实863来源独立原格回读（UTC 09:28:45） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2原生行、分母、旧审批失效与候审字节回归（UTC 09:32:06） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2统一入口绑定真实人工审批，仅检查格式与原文摘要（UTC 09:33:02） | exit 2；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2标注工具及新增回归Ruff自动整理（UTC 09:33:05） | exit 1；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2工具及回归Ruff格式修正（UTC 09:33:26） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 从修订2派生全部16开发报告644事实，不消费保留集（UTC 09:33:29） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2全项目静态检查复验（UTC 09:33:32） | exit 0；原输出见同名节 |
| 2026-10-03 | 291b095 后标签修订 | 修订2全项目mypy复验（UTC 09:33:35） | exit 0；原输出见同名节 |
| 2026-10-03 | 完整修订2 bbeed9de9386 | 用户回复“确认修订2”，SHA绑定 | 已保存独立审批；业务门尚待复验 |

## 修订原因与边界

完整开发验收及真实主表回归发现三一 2024/2023 两条原格“营业总收入”被标成
`total_revenue`。现有指标词典区分营业收入与营业总收入，原表两行金额也不同。
仅按原 PDF 同一原生行的行名词、金额词和来源框，将两条指标身份修订为
`total_operating_revenue`；保留 case_id、金额、期间、单位、币种、口径和全部来源。

原包与失败基线继续保留，20 报告、781 事实、四份未消费保留报告不改动。
新包重新冻结，并已获绑定新 SHA256 的完整人工确认，依据见下一节。开发验收不消费保留报告，
也不能代替首次完整核心评测或声明 P2 关闭。

## 人工确认记录

用户在本对话回复：**“确认修订2”**。
该回复承接明确列出的修订2完整清单、781 条事实以及主体/口径/期间/金额/单位倍率/
币种/可用性/所有来源的逐项确认问题；确认绑定摘要
`bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922`。
收到回复后，工具读取的 UTC 记录时间为 `2026-10-03T09:32:05+00:00`，晚于新包冻结。
已保存 [独立审批文件](./p2-core-labels-v2/approval.json)，仅对这份完整字节包有效。
审查工具生成时的 audit/human-review 待审状态仍保留为原时点快照，不改写为工具自批。

## 根据独立原生行身份和原词证明冻结候审修订2

- 开始时间（UTC）：`2026-10-03T09:27:58+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/p2_revise_core_labels.py --parent backend/tests/fixtures/p2/p2-gold-v1.json --corrections backend/tests/fixtures/p2/p2-core-label-corrections-v2.json --parent-audit docs/reviews/p2-core-labels-v1/audit.json --manifest-out backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --out-dir docs/reviews/p2-core-labels-v2`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"status": "pending_human_review", "manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922", "counts": {"documents": 20, "facts": 781, "changed_metric_identities": 2, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "pg-2024": 51, "pep-2024": 42, "ashare-000001-2024": 40, "ashare-600519-2024": 70, "ashare-601318-2024": 50, "ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26, "ashare-600887-2024": 24, "ashare-601088-2024": 20}, "per_market": {"SEC": 445, "A_SHARE": 336}, "official_original_audit": {"match": 445}}, "readiness": ["缺少绑定 manifest SHA256 的人工审批"]}

```

## 修订2完整781事实863来源独立原格回读

- 开始时间（UTC）：`2026-10-03T09:28:45+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_audit_core_labels.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --out docs/reviews/p2-core-labels-v2/original-cell-audit.json`
- 退出码：`0`

```text
{"schema_version": "p2-original-cell-audit-v1", "status": "original_cells_verified", "manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922", "auditor_sha256": "e2d94b6895276a0ab04097de5260a0b79a1b41274a2b76175143b982614b741e", "counts": {"facts": 781, "sources": 863, "per_market": {"SEC": 445, "A_SHARE": 336}, "mismatch": 0}, "boundary": "仅独立回读原格数值和 HTML 格坐标/PDF 原词几何；PDF 逻辑续表坐标须首次生产评测验证；不替代人工口径确认或业务评分"}

```

## 修订2原生行、分母、旧审批失效与候审字节回归

- 开始时间（UTC）：`2026-10-03T09:32:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_core_label_revision.py tests/test_p2_core_gold.py tests/test_p2_core_annotation.py tests/test_p2_development_eval.py tests/test_p2_extraction_regressions.py -q --no-cov`
- 退出码：`0`

```text
.......................................................                  [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 修订2统一入口绑定真实人工审批，仅检查格式与原文摘要

- 开始时间（UTC）：`2026-10-03T09:33:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --approval docs/reviews/p2-core-labels-v2/approval.json --check-only --out-dir docs/reviews/p2-core-labels-v2/check-only`
- 退出码：`2`

```text
{"status": "validated_only", "readiness": [], "documents": 20, "facts": 781}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\docs\reviews\p2-core-labels-v2\check-only\report.md

```

## 修订2标注工具及新增回归Ruff自动整理

- 开始时间（UTC）：`2026-10-03T09:33:05+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix ../scripts/p2_revise_core_labels.py tests/test_p2_core_label_revision.py`
- 退出码：`1`

```text
E501 Line too long (103 > 100)
   --> tests\test_p2_core_label_revision.py:113:101
    |
111 |     current, _ = load_manifest(CURRENT)
112 |     fixture = json.loads(
113 |         (ROOT / "backend/tests/fixtures/p2/development-tables-v1/ashare-600031-2024.json").read_bytes()
    |                                                                                                     ^^^
114 |     )
115 |     captured = next(r for r in fixture["tables"] if r["table"]["ordinal"] == 3)
    |

E501 Line too long (101 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_revise_core_labels.py:101:101
    |
 99 |                     if any(
100 |                         cell is not None
101 |                         and all(abs(a - b) < 0.01 for a, b in zip(cell, source["bbox"], strict=True))
    |                                                                                                     ^
102 |                         for cell in row.cells
103 |                     ):
    |

E501 Line too long (119 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_revise_core_labels.py:209:101
    |
207 |         old_audit["official_original_audit"],
208 |     )
209 |     print(json.dumps({k: result[k] for k in ("status", "manifest_sha256", "counts", "readiness")}, ensure_ascii=False))
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^
210 |     return 0
    |

Found 3 errors.

```

## 修订2工具及回归Ruff格式修正

- 开始时间（UTC）：`2026-10-03T09:33:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_revise_core_labels.py tests/test_p2_core_label_revision.py`
- 退出码：`0`

```text
2 files reformatted

```

## 从修订2派生全部16开发报告644事实，不消费保留集

- 开始时间（UTC）：`2026-10-03T09:33:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_development_eval.py --core backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --out-dir backend/var/p2-data/core-development-v2`
- 退出码：`0`

```text
{"schema_version": "p2-core-development-binding-v1", "core_manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922", "development_manifest_sha256": "638247a73631d19f667200b074057a79f4a8453eff1fff9d2edef6ec47752a39", "status": "development_only_no_human_approval", "documents": ["aapl-2025", "msft-2025", "jpm-2025", "tsla-2024", "amzn-2025", "gs-2025", "meta-2024", "wmt-2025", "ashare-000001-2024", "ashare-600519-2024", "ashare-601318-2024", "ashare-600036-2024", "ashare-000333-2024", "ashare-002594-2024", "ashare-600276-2024", "ashare-600031-2024"], "sealed_holdout": ["pg-2024", "pep-2024", "ashare-600887-2024", "ashare-601088-2024"], "facts": 644, "per_document": {"aapl-2025": 47, "msft-2025": 53, "jpm-2025": 30, "tsla-2024": 49, "amzn-2025": 44, "gs-2025": 32, "meta-2024": 46, "wmt-2025": 51, "ashare-000001-2024": 40, "ashare-600519-2024": 70, "ashare-601318-2024": 50, "ashare-600036-2024": 32, "ashare-000333-2024": 22, "ashare-002594-2024": 22, "ashare-600276-2024": 30, "ashare-600031-2024": 26}, "policy": "全部既有开发成员与标签原样派生；不运行新 holdout；不作为 P2 关闭证据"}

```

## 修订2全项目静态检查复验

- 开始时间（UTC）：`2026-10-03T09:33:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py lint`
- 退出码：`0`

```text
All checks passed!
260 files already formatted
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts

```

## 修订2全项目mypy复验

- 开始时间（UTC）：`2026-10-03T09:33:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py typecheck`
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
Success: no issues found in 174 source files
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy

```

## 封存修订2证明、人工审批与完整开发输入字节清单

- 开始时间（UTC）：`2026-10-03T09:36:56+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/finalize-label-revision-stage.py`
- 退出码：`0`

```text
{"core": "docs\\reviews\\p2-core-labels-v2", "development": "docs/reviews/p2-development-v2", "approval": "用户确认修订2", "readme": "仅暂存本批索引"}

```
