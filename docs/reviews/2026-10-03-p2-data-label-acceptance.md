# P2 数据续验：原页事实与扩展待确认集

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03 | `97cbe03` | 继承原文盘点阶段，独立核对原 PDF 标签、金额、单位与期间 | 进行中；已使用报告继续保留 development，不伪造人工审批 |

## 范围与既有证据

用户授权继续验收数据并修复问题、完成可提交阶段及时本地 commit，不 push。
原文盘点阶段已提交 `97cbe03`，完整钩子通过；清单与失败原因见
[10 月 2 日数据验收](./2026-10-02-p2-data-acceptance.md)和[逐报告清单](./p2-data-v1/inventory.md)。
消费历史、来源 URL 和旧字节摘要缺口仍真实保留，不因为事实子集通过而改变归档完整性结论。

本轮验证既存 A股标签，不调用生产事实抽取器造金标准。金额和单位从原 PDF 核对；新浪为辅助来源。
冻结统一格式的扩展 pilot，随后实跑生产评测入口。结构网格确认不等于 P2 事实人工审批。

## 当前发现

- D-02 续验：平安银行、中国平安的金额列显示为百万元，旧标签保存的是换算后人民币金额。
  每股收益另为人民币元，不能跟随报表百万元倍率。
- D-06 续验：这两家公司旧标签缺少匹配的 P1 原格几何；按原页行名、表头年份及数值右边界补齐。
  不按期望金额搜索 PDF，不用生产输出选格；歧义或异值必须保留为失败。
- 待审批标签只代表机器逐项核对后的候选，不能代替真实人工确认、未见集或官方双来源 100 条门。
- D-07：独立审计最初用 `get_textbox` 按字形框相交裁剪，8 个银行格错误带入邻行数字。
  原页渲染及行名/期间/词中心核对表明旧标签值一致，差异来自核对脚本。
  修复为唯一词中心绑定，保留原始裁剪结果；跨行文本不能拼成金额，多个原词直接拒绝。

## 原页事实阶段结论

最终 `labels-v4` 核对 162/162 条旧标签：银行 42、茅台 70、保险 50。
直接核对原页合并主表、CNY、年度金额列、精确期间、单位倍率及原格数字；辅助新浪缓存逐项核对。
银行两组经营现金流等价来源合并为 40 个完整事实身份，茅台 70、保险 50；加既存 MSFT 6 条，
统一候审 pilot 为 4 份原报告、166 个事实身份，没有重写旧标签或历史审批。

全部原页记录及输入 hash 见 [审计 JSON](./p2-data-labels-v1/audit.json)，
[逐项人工核对清单](./p2-data-labels-v1/review.md)列出原格数字、页/框、单位倍率和辅助金额。
冻结 manifest：`backend/tests/fixtures/p2/p2-data-pilot-v2.json`，用途仍为 pilot、文档全部为 development。
对三家公司原页渲染抽查：银行 PDF 第 126 页，确认其他收益的 178/234 与上下相邻行不同；
保险第 159 页，确认每股收益人民币元；茅台第 58 页，确认合并表期间和人民币元声明。
图片存于 `backend/var/p2-data/geometry-review/`，完整事实人工审批尚未发生。

真实原页字形交叠及歧义回归 9 条通过；全量 Ruff 检查/格式及 mypy 165 个源文件通过。
统一入口 `--check-only` 验证新冻结输入，实际退出 2、状态 validated_only，不作为业务通过。
当前原页审计阶段完成，核心 400 事实、20 原报告、未见集和官方 100 条门仍开放。

后续逐次命令和真实输出追加于下。

## 盘点阶段提交复跑：冻结报告后完整钩子复验

- 开始时间（UTC）：`2026-10-02T14:20:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data-inventory-commit.txt`
- 退出码：`0`

```text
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
[main 97cbe03] 验收 P2 归档年报身份、来源、去重与消费历史
 9 files changed, 1781 insertions(+), 3 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/dei-identity-regression-v1.json
 create mode 100644 backend/tests/test_p2_data_acceptance.py
 create mode 100644 docs/reviews/2026-10-02-p2-data-acceptance.md
 create mode 100644 docs/reviews/p2-data-v1/inventory.json
 create mode 100644 docs/reviews/p2-data-v1/inventory.md
 create mode 100644 scripts/p2_data_acceptance.py

```

## 原格几何契约核对：独立原文词框与PDF库text网格框

- 开始时间（UTC）：`2026-10-03T04:02:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-native-text-geometry.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001 122 native text tables 1
MATCH 18 3 (482.2799987792969, 377.71761322021484, 526.6905517578125, 391.8773651123047) 9,814 '9,814'
601318 159 native text tables 1
MATCH 24 3 (517.04248046875, 357.0575866699219, 547.1046752929688, 366.42547607421875) 4.84 '4.84'

```

## 162条旧事实原页首验：金额、单位、几何与新浪原缓存逐项核对

- 开始时间（UTC）：`2026-10-03T04:06:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v1`
- 退出码：`1`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 295, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 270, in main
    result, manifest = validate()
                       ^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 217, in validate
    auxiliary = sina_value(ticker, original, table)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 126, in sina_value
    statement = STATEMENTS[metric.statement_kind.value]
                           ^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'MetricDef' object has no attribute 'statement_kind'

```

## 162条旧事实原页二验：修正词典字段读取

- 开始时间（UTC）：`2026-10-03T04:06:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v2`
- 退出码：`1`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "failed", "total_legacy_labels": 162, "verified_labels": 154, "errors": [{"case_id": "ashare-000001-legacy-003", "ticker": "000001", "metric": "deferred_tax_assets", "reason": "原格不是唯一有限金额：'45,757\\n50,231'"}, {"case_id": "ashare-000001-legacy-011", "ticker": "000001", "metric": "fee_commission_income", "reason": "原格不是唯一有限金额：'35,042\\n(5,612)'"}, {"case_id": "ashare-000001-legacy-014", "ticker": "000001", "metric": "other_income", "reason": "原 PDF 数字、旧源格与换算标签不同"}, {"case_id": "ashare-000001-legacy-016", "ticker": "000001", "metric": "income_before_tax", "reason": "原格不是唯一有限金额：'57,718\\n(11,263)'"}, {"case_id": "ashare-000001-legacy-024", "ticker": "000001", "metric": "deferred_tax_assets", "reason": "原格不是唯一有限金额：'52,329\\n18,962'"}, {"case_id": "ashare-000001-legacy-032", "ticker": "000001", "metric": "fee_commission_income", "reason": "原格不是唯一有限金额：'27,844\\n(3,732)'"}, {"case_id": "ashare-000001-legacy-035", "ticker": "000001", "metric": "other_income", "reason": "原 PDF 数字、旧源格与换算标签不同"}, {"case_id": "ashare-000001-legacy-037", "ticker": "000001", "metric": "income_before_tax", "reason": "原格不是唯一有限金额：'54,738\\n(10,230)'"}], "per_company": {"000001": 34, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:07:00.841287+00:00", "script_sha256": "7518c3ca25ac0250cbd9f8f8a8e4ed4e08e1cbd45246fce79dad146861ff8ff6"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v2\report.md

```

## 标签验收脚本全量lint初验

- 开始时间（UTC）：`2026-10-03T04:07:01+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`1`

```text
S101 Use of `assert` detected
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:281:21
    |
279 |                         raise ValueError("新浪辅助金额差异超出 1e-6 容差")
280 |                     metric = by_code(original["metric"])
281 |                     assert metric is not None
    |                     ^^^^^^
282 |                     fact = {
283 |                         "case_id": case_id,
    |

E501 Line too long (107 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:305:77
    |
303 |                             }
304 |                         ],
305 |                         "annotation_origin": "旧标签经原 PDF 金额与单位、缓存新浪逐项核对；待人工事实确认",
    |                                                                                                      ^^^^^^
306 |                     }
307 |                     facts.append(fact)
    |

E501 Line too long (146 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:415:97
    |
413 | …
414 | …
415 | …ult['environment']['git_head']}` + 核对脚本 | 独立原页与辅助来源 | {result['status']} |",
    |                                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
416 | …
417 | …
    |

E501 Line too long (109 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:423:59
    |
421 |         "## 逐项人工核对清单",
422 |         "",
423 |         "金额为原格值；单位倍率独立核对。PDF 结构审批不等于此处事实审批。所有报告已被使用，无未见 holdout。",
    |                                                                                                     ^^^^^^^^^
424 |         "",
425 |         "| Case | 公司 | 指标 | 期间 | 原 PDF 页/框 | 原格数字 | 单位/倍率 | 换算 CNY | 辅助 CNY |",
    |

E501 Line too long (101 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:431:101
    |
429 |         lines.append(
430 |             f"| {row['case_id']} | {row['ticker']} | {row['metric']} | {row['period_end']} | "
431 |             f"{row['page']} / {row['bbox']} | {row['raw_value']} | {row['unit']} / {row['scale']} | "
    |                                                                                                     ^
432 |             f"{row['normalized_cny']} | {row['sina_cny']} |"
433 |         )
    |

Found 5 errors.

```

## 标签验收脚本与全量app/test类型初验

- 开始时间（UTC）：`2026-10-03T04:07:01+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests ../scripts/p2_validate_legacy_labels.py`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
..\scripts\p2_validate_legacy_labels.py:380: error: Argument "readiness" to "update" of "MutableMapping" has incompatible type "list[str]"; expected "dict[str, str] | dict[Any, Any] | list[dict[str, Any]] | int | str"  [arg-type]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 1 error in 1 file (checked 165 source files)

```

## 原格异值诊断：银行原生表框纳入邻行字形，原词框核对与渲染

- 开始时间（UTC）：`2026-10-03T04:09:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-native-box-spill.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
3 {'page': 122, 'bbox': [482.2799987792969, 434.29762268066406, 526.6905517578125, 448.33712005615234], 'word_bbox': [496.20001220703125, 434.5519714355469, 526.6901245117188, 448.1138000488281], 'label': '递延所得税资产', 'header': '2023年12月31日', 'raw_text': '45,757', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '45,757\n50,231' word clip '45,757'
11 {'page': 126, 'bbox': [484.20001220703125, 239.0026092529297, 527.2684326171875, 251.05735397338867], 'word_bbox': [496.3190002441406, 237.15196228027344, 526.8091430664062, 250.71380615234375], 'label': '手续费及佣金收入', 'header': '2023年度', 'raw_text': '35,042', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '35,042\n(5,612)' word clip '35,042\n(5,612)'
14 {'page': 126, 'bbox': [484.20001220703125, 389.1747538248698, 527.2684326171875, 401.6552429199219], 'word_bbox': [510.239990234375, 388.95196533203125, 526.811279296875, 402.5137939453125], 'label': '其他收益', 'header': '2023年度', 'raw_text': '234', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '144\n234' word clip '144\n234'
16 {'page': 126, 'bbox': [484.20001220703125, 618.68212890625, 527.2684326171875, 630.7373809814453], 'word_bbox': [496.3190002441406, 616.8309326171875, 526.8091430664062, 630.392822265625], 'label': '五、利润总额', 'header': '2023年度', 'raw_text': '57,718', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '57,718\n(11,263)' word clip '57,718\n11,263)'
render 601318 159
render 600519 58

```

## 162条旧事实原页三验：词中心唯一绑定原格，拒绝拼接邻行金额

- 开始时间（UTC）：`2026-10-03T04:11:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v3`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "validated_pending_human_approval", "total_legacy_labels": 162, "verified_labels": 162, "errors": [], "per_company": {"000001": 42, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "documents": 4, "facts": 166, "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:11:14.715327+00:00", "script_sha256": "8db8f82d34e6380a75711fece641f583820c27e71f9ba9289b64eec0889e953e"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v3\report.md

```

## 捕获原页邻行字形交叠回归，保留完整出处hash

- 开始时间（UTC）：`2026-10-03T04:12:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-capture-cell-regression.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
captured 4 C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\tests\fixtures\p2\pdf-cell-word-regression-v1.json

```

## 原页验收阶段全量lint复验

- 开始时间（UTC）：`2026-10-03T04:12:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 原页验收阶段全量格式复验

- 开始时间（UTC）：`2026-10-03T04:12:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`0`

```text
237 files already formatted

```

## 原页验收阶段全量类型复验

- 开始时间（UTC）：`2026-10-03T04:12:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
- 退出码：`1`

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
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:74: error: Returning Any from function declared to return "str"  [no-any-return]
Found 1 error in 1 file (checked 165 source files)

```

## 原页核对回归：9条真实字形交叠与歧义防线

- 开始时间（UTC）：`2026-10-03T04:12:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_legacy_labels.py -o addopts= -q`
- 退出码：`0`

```text
.........                                                                [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 1 warning in 0.37s

```

## 最终源页审计脚本：全量lint

- 开始时间（UTC）：`2026-10-03T04:13:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 最终源页审计脚本：全量格式

- 开始时间（UTC）：`2026-10-03T04:13:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`0`

```text
237 files already formatted

```

## 最终源页审计脚本：类型防线复验

- 开始时间（UTC）：`2026-10-03T04:13:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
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
Success: no issues found in 165 source files

```

## 最终源页审计脚本：9条实际原格回归复验

- 开始时间（UTC）：`2026-10-03T04:13:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_legacy_labels.py -o addopts= -q`
- 退出码：`0`

```text
.........                                                                [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 1 warning in 0.19s

```

## 原页标签最终验收与冻结：162条原标签，合并后扩展pilot166条

- 开始时间（UTC）：`2026-10-03T04:13:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v4`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "validated_pending_human_approval", "total_legacy_labels": 162, "verified_labels": 162, "errors": [], "per_company": {"000001": 42, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "documents": 4, "facts": 166, "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:13:57.974295+00:00", "finished_at": "2026-10-03T04:14:06.981625+00:00", "script_sha256": "4c7f278b58f42537114441dc2aef65b58e160fef11f7be97644294da76d22c57"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v4\report.md

```

## 冻结后的扩展pilot统一入口格式、期间与来源hash验收

- 开始时间（UTC）：`2026-10-03T04:15:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --check-only --out-dir backend/var/p2-data/expanded-check-v1`
- 退出码：`2`

```text
{"status": "validated_only", "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "documents": 4, "facts": 166}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\expanded-check-v1\report.md

```
