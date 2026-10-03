# P2 数据验收：原始归档、旧标签与待确认评测集

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02 | `54e8ad0` + 本轮脚本 | 原文 inventory-v5；独立 DEI/PDF身份、原字节与消费台账 | 41 个归档文件中 38 个可核对，去重后 37 份报告；3 份缺来源 URL；当前未见集为 0 |
| 2026-10-02 | 同上 | 数据验收阶段最终复验：真实 SEC 片段回归及全量静态检查 | 6 条回归通过；Ruff、格式、mypy 通过；数据完整性仍 failed，准备度 incomplete |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档年报数据首验：真实字节、DEI主体期间、PDF封面、重复和消费历史（2026-10-02T13:59:46+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据首验复跑：使用已锁定的BeautifulSoup和PyMuPDF，无新增依赖（2026-10-02T14:00:35+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档数据有效首验：标准库独立读取SEC身份，原PDF封面与hash核对（2026-10-02T14:01:31+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 首验差异核对：原文DEI日期使用可读显示格式，先保留原始值（2026-10-02T14:03:02+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | DEI日期原文诊断：标签显示不含年度，读取标签绑定的XBRL期间上下文（2026-10-02T14:03:51+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据复验：修正独立探针的嵌套DEI标签深度与显式英文日期归一（2026-10-02T14:04:52+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收探针回归：真实嵌套DEI、字节篡改、跨主体和旧holdout标记（2026-10-02T14:07:33+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收静态门：项目全量Ruff与格式（2026-10-02T14:07:38+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收类型门：应用、测试及引用脚本（2026-10-02T14:07:39+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收脚本：修复行宽与类型后全量静态检查（2026-10-02T14:12:52+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收脚本：格式检查（2026-10-02T14:13:17+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 数据验收脚本：修复后全量类型检查（2026-10-02T14:13:18+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 旧标签预核对：PDF封面主体及原表几何可迁移性（2026-10-02T14:13:50+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档验收阶段：全量Ruff检查最终复验（2026-10-02T14:14:53+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档验收阶段：全量Ruff格式最终复验（2026-10-02T14:14:55+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档数据最终首验：增加PDF主体核对与P1消费台账hash绑定（2026-10-02T14:14:43+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档验收阶段：全量mypy最终复验（2026-10-02T14:14:54+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 归档验收阶段：6条真实回归测试最终复验（2026-10-02T14:14:54+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 银行保险原格独立定位预验：PDF库原生网格与页头单位期间（2026-10-02T14:17:52+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 银行保险92条旧标签：按原文行标签和年份表头独立定位原格初验（2026-10-02T14:19:54+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-02 | `54e8ad0` + 当时工作树 | 原文盘点阶段本地提交与完整提交钩子（2026-10-02T14:16:56+00:00） | 原始退出 1；结论见下方原始分节 |

## 本轮范围

沿用 ADR-0027 的 20 份年报、400 条人工确认事实、文档级未见保留集与官方双来源门。
先验证原文文件、来源、主体/报告期、重复报告、消费历史及既有标签单位；旧新浪快照只算辅助来源。
原 PDF 的页码和金额直接用 PDF 阅读库核对，不用待验事实抽取器生成金标准。
原始文件、旧标签与历史验收输出保留，分阶段本地提交，默认不 push。

## 初步发现

- D-01：`scripts/p2_eval_set.py` 将 `samples/holdout/*.htm` 纳入已运行评测；
  P1 新样本另有 `holdout-consumption-v1.json`。旧目录名或下载时的 `consumed=false` 不能证明当前未见。
- D-02：旧 `a-share-annual-goldens.json` 的 `pdf_value_cny` 是换算金额；
  `scripts/p2_a_share_pdf_e2e.py` 对照的是 `expected / table.scale`。迁移统一格式时必须还原原格值，保留倍率。
- D-03：JD、KO、NVDA 的旧 HTML 年报缺少可核对的官方原报告 URL，首验隔离；不编造来源。
- D-04：7 份通过身份核对的旧 SEC 报告没有下载时字节摘要。本次 SHA256 只能作为新冻结，不能倒推历史完整性。
- D-05：微软 2025 年报有两份字节不同的副本，但原文 DEI 主体/期末一致，只能算一份原报告。
- D-06：现存 162 条 A股事实标签中，银行和保险没有与原表匹配的既存 P1 人工网格坐标。
  继续直接核对 PDF 原页；不将运行时生产抽取结果当作事实标签证据。

## 原文盘点阶段验收

最终清单和机器可读数据见 `p2-data-v1/inventory.md` / `inventory.json`。
41 个归档年报文件全部纳入盘点，3 个缺来源 URL 的文件单列错误；38 个文件可核对为 37 份不同原报告
（SEC 17、A股 20）。已有历史评测或匹配原文 hash 的首次消费记录，当前未见报告为 0。
该阶段完成的是数据缺口审计，数据完整性结论是 **failed**，P2 核心准备度是 **incomplete**。
保留全部原报告、旧 metadata 和历史标签，没有重写旧标签或伪造人工审批。

下面逐次追加实际命令及结果；完整数据和可审阅包在验证后归档。

## 归档年报数据首验：真实字节、DEI主体期间、PDF封面、重复和消费历史

- 开始时间（UTC）：`2026-10-02T13:59:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_data_acceptance.py --out-dir backend/var/p2-data/inventory-v1`
- 退出码：`1`

```text
warning: The `fitz` API is deprecated and will be removed in future. Use `import pymupdf` instead.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py", line 19, in <module>
    from lxml import html
ModuleNotFoundError: No module named 'lxml'

```

## 数据首验复跑：使用已锁定的BeautifulSoup和PyMuPDF，无新增依赖

- 开始时间（UTC）：`2026-10-02T14:00:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_data_acceptance.py --out-dir backend/var/p2-data/inventory-v2`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py", line 21, in <module>
    from bs4 import BeautifulSoup
ModuleNotFoundError: No module named 'bs4'

```

## 归档数据有效首验：标准库独立读取SEC身份，原PDF封面与hash核对

- 开始时间（UTC）：`2026-10-02T14:01:31+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_data_acceptance.py --out-dir backend/var/p2-data/inventory-v3`
- 退出码：`1`

```text
{"schema_version": "p2-data-inventory-v1", "duplicates": [], "errors": [{"path": "backend/var/samples/html-new/jd-20f.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/ko-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/nvda-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/holdout/aapl-2022-09-24.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/aapl-2023-09-30.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/aapl-2024-09-28.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/jpm-2023-12-31.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/jpm-2024-12-31.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/msft-2023-06-30.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/msft-2024-06-30.htm", "reason": "sidecar 期末与原文不一致"}, {"path": "backend/var/samples/holdout/msft-2025-06-30.htm", "reason": "sidecar 期末与原文不一致"}], "counts": {"source_files": 30, "unique_reports": 30, "markets": {"SEC": 10, "A_SHARE": 20}, "unseen_holdout": 0, "without_prior_byte_hash": 0}, "scope": "现有 SEC HTML 年报与 A股 PDF 年报；季度、港股、PDF 孪生件单列扩展，不凑核心原报告数", "human_approval": "未制作 P2 事实人工审批", "data_readiness": "incomplete", "integrity_status": "failed"}
逐报告记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\inventory-v3\report.md

```

## 首验差异核对：原文DEI日期使用可读显示格式，先保留原始值

- 开始时间（UTC）：`2026-10-02T14:03:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-dei-probe.py`
- 退出码：`0`

```text
aapl-2024-09-28 {'entity_key': '320193', 'report_end': 'September\xa028', 'report_type': '10-K'}
msft-2024-06-30 {'entity_key': '789019', 'report_end': 'June 30, 2024', 'report_type': '10-K'}
jpm-2024-12-31 {'entity_key': '19617', 'report_end': 'December 31', 'report_type': '10-K'}

```

## DEI日期原文诊断：标签显示不含年度，读取标签绑定的XBRL期间上下文

- 开始时间（UTC）：`2026-10-02T14:03:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-dei-excerpt.py`
- 退出码：`0`

```text
aapl-2024-09-28 a',sans-serif;font-size:9pt;font-weight:400;line-height:120%">For the fiscal year ended <ix:nonNumeric contextRef="c-1" name="dei:DocumentPeriodEndDate" format="ixt:date-monthname-day-year-en" id="f-4"><ix:nonNumeric contextRef="c-1" name="dei:CurrentFiscalYearEndDate" format="ixt:date-monthname-day-en" id="f-3">September&#160;28</ix:nonNumeric>, 2024</ix:nonNumeric></span></div><div style="margin-top:2pt;text-align:center"><span style="color:#000000;font-family:'Helvetica',sans-serif;font-size:9pt;font-weight:400;line-height:120%">or</span></div><div style="margin-top:2pt;text-align
jpm-2024-12-31 #000000;font-family:'Sons',sans-serif;font-size:7.7pt;font-weight:700;line-height:100%"><ix:nonNumeric contextRef="c-1" name="dei:DocumentPeriodEndDate" format="ixt:date-monthname-day-year-en" id="f-3"><ix:nonNumeric contextRef="c-1" name="dei:CurrentFiscalYearEndDate" format="ixt:date-monthname-day-en" id="f-2">December 31</ix:nonNumeric>, 2024</ix:nonNumeric></span></td><td colspan="3" style="padding:0 1pt"/><td colspan="3" style="padding:2px 1pt;text-align:right;vertical-align:top"><span style="color:#000000;font-family:'Sons',sans-serif;font-size:7.7pt;font-weight:700;line-height

```

## 数据复验：修正独立探针的嵌套DEI标签深度与显式英文日期归一

- 开始时间（UTC）：`2026-10-02T14:04:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_data_acceptance.py --out-dir backend/var/p2-data/inventory-v4`
- 退出码：`1`

```text
{"schema_version": "p2-data-inventory-v1", "duplicates": [{"identity": ["SEC", "789019", "2025-06-30"], "paths": ["backend/var/samples/html/msft-10k.htm", "backend/var/samples/holdout/msft-2025-06-30.htm"], "same_bytes": false}], "errors": [{"path": "backend/var/samples/html-new/jd-20f.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/ko-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/nvda-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}], "counts": {"source_files": 38, "unique_reports": 37, "markets": {"SEC": 17, "A_SHARE": 20}, "unseen_holdout": 0, "without_prior_byte_hash": 7}, "scope": "现有 SEC HTML 年报与 A股 PDF 年报；季度、港股、PDF 孪生件单列扩展，不凑核心原报告数", "human_approval": "未制作 P2 事实人工审批", "data_readiness": "incomplete", "integrity_status": "failed"}
逐报告记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\inventory-v4\report.md

```

## 数据验收探针回归：真实嵌套DEI、字节篡改、跨主体和旧holdout标记

- 开始时间（UTC）：`2026-10-02T14:07:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_data_acceptance.py -o addopts= -q`
- 退出码：`0`

```text
......                                                                   [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
6 passed, 1 warning in 0.27s

```

## 数据验收静态门：项目全量Ruff与格式

- 开始时间（UTC）：`2026-10-02T14:07:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`1`

```text
E501 Line too long (103 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:223:71
    |
221 |             "without_prior_byte_hash": sum(not r["declared_hash_present"] for r in unique),
222 |         },
223 |         "scope": "现有 SEC HTML 年报与 A股 PDF 年报；季度、港股、PDF 孪生件单列扩展，不凑核心原报告数",
    |                                                                                                      ^^
224 |         "human_approval": "未制作 P2 事实人工审批",
225 |         "data_readiness": "incomplete",
    |

E501 Line too long (141 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:241:82
    |
239 | …,
240 | …
241 | … 、metadata与消费历史 | 完整性 {result['integrity_status']}；核心准备度 incomplete |",
    |                                               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
242 | …
243 | …
    |

E501 Line too long (105 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:276:74
    |
274 |             "",
275 |             "没有既存 hash 的旧 sidecar 只能核对本次原文身份，不能倒推下载当时字节未变。",
276 |             "P1 holdout 已有消费记录；旧 samples/holdout 已进入 P2 评测。两者均不能作为当前未见保留集。",
    |                                                                                                      ^^^^
277 |             "",
278 |         ]
    |

Found 3 errors.

```

## 数据验收类型门：应用、测试及引用脚本

- 开始时间（UTC）：`2026-10-02T14:07:39+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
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
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:197: error: Need type annotation for "grouped" (hint: "grouped: dict[<type>, <type>] = ...")  [var-annotated]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:302: error: Item "TextIO" of "TextIO | Any" has no attribute "reconfigure"  [union-attr]
Found 2 errors in 1 file (checked 164 source files)

```

## 数据验收脚本：修复行宽与类型后全量静态检查

- 开始时间（UTC）：`2026-10-02T14:12:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 数据验收脚本：格式检查

- 开始时间（UTC）：`2026-10-02T14:13:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`1`

```text
unformatted: File would be reformatted
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_data_acceptance.py:225:40
    |
224 |         "scope": (
    -             "现有 SEC HTML 年报与 A股 PDF 年报；"
    -             "季度、港股、PDF 孪生件单列扩展，不凑核心原报告数"
225 +             "现有 SEC HTML 年报与 A股 PDF 年报；季度、港股、PDF 孪生件单列扩展，不凑核心原报告数"
226 |         ),
    |

1 file would be reformatted, 234 files already formatted

```

## 数据验收脚本：修复后全量类型检查

- 开始时间（UTC）：`2026-10-02T14:13:18+00:00`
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
Success: no issues found in 164 source files

```

## 旧标签预核对：PDF封面主体及原表几何可迁移性

- 开始时间（UTC）：`2026-10-02T14:13:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-inspect.py`
- 退出码：`1`

```text
cover 000001-2023-annual.pdf 平安银行 True True
cover 000001-annual.pdf 平安银行 True True
cover 000333-2023-annual.pdf 美的集团 True True
cover 000333-annual.pdf 美的集团 True True
cover 000858-2023-annual.pdf 五粮液 True True
cover 000858-annual.pdf 五粮液 True True
cover 002594-2023-annual.pdf 比亚迪 True True
cover 002594-annual.pdf 比亚迪 True True
cover 300750-2023-annual.pdf 宁德时代 True True
cover 300750-annual.pdf 宁德时代 True True
cover 600031-2023-annual.pdf 三一重工 True True
cover 600031-annual.pdf 三一重工 True True
cover 600036-2023-annual.pdf 招商银行 True True
cover 600036-annual.pdf 招商银行 True True
cover 600276-2023-annual.pdf 恒瑞医药 True True
cover 600276-annual.pdf 恒瑞医药 True True
cover 600519-2023-annual.pdf 贵州茅台 True True
cover 600519-annual.pdf 贵州茅台 True True
cover 601318-2023-annual.pdf 中国平安 True True
cover 601318-annual.pdf 中国平安 True True
gold 162 Counter({'600519': 70, '601318': 50, '000001': 42}) Counter({'cfo_operating': 8, 'property_plant_equipment': 6, 'intangible_assets': 6, 'deferred_tax_assets': 6, 'total_assets': 6, 'total_liabilities': 6, 'additional_paid_in_capital': 6, 'retained_earnings': 6, 'operating_income': 6, 'income_before_tax': 6, 'net_income': 6, 'goodwill': 4, 'deposits': 4, 'accumulated_other_comprehensive': 4, 'investment_income': 4, 'other_income': 4, 'fx_effect_on_cash': 4, 'cash_and_equivalents': 4, 'accounts_payable': 4, 'deferred_tax_liabilities': 4, 'minority_interest': 4, 'total_equity': 4, 'other_assets': 2, 'fee_commission_income': 2, 'net_fee_commission_income': 2, 'other_receivables': 2, 'inventories': 2, 'other_current_assets': 2, 'total_current_assets': 2, 'total_noncurrent_assets': 2, 'contract_liabilities': 2, 'other_payables': 2, 'total_current_liabilities': 2, 'total_noncurrent_liabilities': 2, 'total_operating_revenue': 2, 'total_revenue': 2, 'cost_of_revenue': 2, 'marketing': 2, 'general_and_administrative': 2, 'research_and_development': 2, 'cfi_investing': 2, 'cash_dividends_paid': 2, 'cff_financing': 2, 'short_term_borrowings': 2, 'net_income_attributable_parent': 2, 'basic_eps': 2, 'diluted_eps': 2})
000001 table count 3 keys dict_keys(['ticker', 'source', 'source_sha256', 'ordinal', 'pages', 'title', 'statement_kind', 'grid', 'header_rows', 'label_column', 'period_labels', 'unit', 'scale', 'currency'])
table 264 合并资产负债表 百万 1000000 geometry matches 0
table 268 合并利润表 百万 1000000 geometry matches 0
table 276 合并现金流量表 百万 1000000 geometry matches 0
first gold {'ticker': '000001', 'sample': '000001-annual.pdf', 'metric': 'property_plant_equipment', 'table': 264, 'cell': [18, 3], 'period_end': '2023-12-31', 'period_start': None, 'scope': 'consolidated', 'currency': 'CNY', 'pdf_value_cny': '9814000000', 'sina_value_cny': '9814000000.0'}
600519 table count 3 keys dict_keys(['ticker', 'source', 'source_sha256', 'ordinal', 'pages', 'title', 'statement_kind', 'grid', 'header_rows', 'label_column', 'period_labels', 'unit', 'scale', 'currency'])
table 123 合并资产负债表 元 1 geometry matches 1
case pdf-01 dict_keys(['case_id', 'candidate_label', 'human_reviewed', 'source_path', 'source_sha256', 'source_url', 'page', 'pages', 'row_pages', 'row_bboxes', 'ordinal_in_selected_parse', 'extractor', 'bbox', 'grid', 'raw_overrides', 'cell_bboxes', 'spans', 'source_fragments', 'image_path', 'image_paths', 'annotation_reason'])
table 134 合并利润表 元 1 geometry matches 1
case pdf-03 dict_keys(['case_id', 'candidate_label', 'human_reviewed', 'source_path', 'source_sha256', 'source_url', 'page', 'pages', 'row_pages', 'row_bboxes', 'ordinal_in_selected_parse', 'extractor', 'bbox', 'grid', 'raw_overrides', 'cell_bboxes', 'spans', 'source_fragments', 'image_path', 'image_paths', 'annotation_reason'])
table 142 合并现金流量表 元 1 geometry matches 1
case pdf-05 dict_keys(['case_id', 'candidate_label', 'human_reviewed', 'source_path', 'source_sha256', 'source_url', 'page', 'pages', 'row_pages', 'row_bboxes', 'ordinal_in_selected_parse', 'extractor', 'bbox', 'grid', 'raw_overrides', 'cell_bboxes', 'spans', 'source_fragments', 'image_path', 'image_paths', 'annotation_reason'])
first gold {'ticker': '600519', 'sample': '600519-annual.pdf', 'metric': 'cash_and_equivalents', 'table': 123, 'cell': [2, 3], 'period_end': '2023-12-31', 'period_start': None, 'scope': 'consolidated', 'currency': 'CNY', 'pdf_value_cny': '69070136376.12', 'sina_value_cny': '69070136376.12'}
601318 table count 3 keys dict_keys(['ticker', 'source', 'source_sha256', 'ordinal', 'pages', 'title', 'statement_kind', 'grid', 'header_rows', 'label_column', 'period_labels', 'unit', 'scale', 'currency'])
table 79 合并资产负债表 百万 1000000 geometry matches 0
table 82 合并利润表 百万 1000000 geometry matches 0
table 86 合并现金流量表 百万 1000000 geometry matches 0
first gold {'ticker': '601318', 'sample': '601318-annual.pdf', 'metric': 'cash_and_equivalents', 'table': 79, 'cell': [9, 4], 'period_end': '2023-12-31', 'period_start': None, 'scope': 'consolidated', 'currency': 'CNY', 'pdf_value_cny': '577212000000', 'sina_value_cny': '577212000000.0'}
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data-inspect.py", line 27, in <module>
    print('sina first', json.loads((fixtures / 'p2/sina-000001-资产负债表.json').read_bytes()).keys())
                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'list' object has no attribute 'keys'

```

## 归档验收阶段：全量Ruff检查最终复验

- 开始时间（UTC）：`2026-10-02T14:14:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 归档验收阶段：全量Ruff格式最终复验

- 开始时间（UTC）：`2026-10-02T14:14:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`0`

```text
235 files already formatted

```

## 归档数据最终首验：增加PDF主体核对与P1消费台账hash绑定

- 开始时间（UTC）：`2026-10-02T14:14:43+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_data_acceptance.py --out-dir backend/var/p2-data/inventory-v5`
- 退出码：`1`

```text
{"schema_version": "p2-data-inventory-v1", "duplicates": [{"identity": ["SEC", "789019", "2025-06-30"], "paths": ["backend/var/samples/html/msft-10k.htm", "backend/var/samples/holdout/msft-2025-06-30.htm"], "same_bytes": false}], "errors": [{"path": "backend/var/samples/html-new/jd-20f.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/ko-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}, {"path": "backend/var/samples/html-new/nvda-10k.htm", "reason": "缺少官方 SEC 原报告 URL"}], "counts": {"archived_source_files": 41, "source_files": 38, "unique_reports": 37, "markets": {"SEC": 17, "A_SHARE": 20}, "unseen_holdout": 0, "without_prior_byte_hash": 7}, "scope": "SEC HTML/A股 PDF 年报；季度、港股与 PDF 孪生件单列，不凑核心原报告数", "human_approval": "未制作 P2 事实人工审批", "data_readiness": "incomplete", "integrity_status": "failed"}
逐报告记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\inventory-v5\report.md

```

## 归档验收阶段：全量mypy最终复验

- 开始时间（UTC）：`2026-10-02T14:14:54+00:00`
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
Success: no issues found in 164 source files

```

## 归档验收阶段：6条真实回归测试最终复验

- 开始时间（UTC）：`2026-10-02T14:14:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_data_acceptance.py -o addopts= -q`
- 退出码：`0`

```text
......                                                                   [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
6 passed, 1 warning in 0.24s

```

## 银行保险原格独立定位预验：PDF库原生网格与页头单位期间

- 开始时间（UTC）：`2026-10-02T14:17:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-geometry-probe.py`
- 退出码：`0`

```text
TABLE 000001 264 [122, 123] {'2': '2024年12月31日', '3': '2023年12月31日'} 0
GRID first rows [['', '附注四 2024年', '12月31日 2023年', '12月31日'], ['', '', '', ''], ['资产', '', '', ''], ['', '', '', ''], ['现金及存放中央银行款项', '1', '268,973', '274,663'], ['存放同业款项', '2', '132,090', '93,597'], ['贵金属', '', '12,620', '9,680'], ['拆出资金', '3', '267,252', '220,707']]
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
PAGE 122 tables 0
headers [(260.3999938964844, 82.3519515991211, 334.7900085449219, 95.91380310058594, '2024年12月31日'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (355.9200134277344, 136.11195373535156, 430.30902099609375, 149.67379760742188, '2024年12月31日'), (453.7200012207031, 136.11195373535156, 528.1090087890625, 149.67379760742188, '2023年12月31日')]
rawhead 平安银行股份有限公司|合并资产负债表|2024年12月31日|(除特别注明外，金额单位均为人民币百万元)|7|本集团|附注四|2024年12月31日|2023年12月31日|资产|现金及存放中央银行款项|1|268,973|274,663|存放同业款项|2|132,090|93,597|贵金属|12,620|9,680|拆出资金|3|267,252|220,707|衍生金融资产|4|65,412|40,521|买入返售金融资产|5|32,719|110,830|发放贷款和垫款|6|3,294,053|3,320,110|金融投资：|交易性金融资产|7|629,571|450,293|债权投资|8|785,075|772,467|其他债权投资|9|176,655|161,931|其他权益工具投资|10|5,773|6,214|投资性房地产|12|298|335|固定资产|13|8,634|9,814|使用权资产|14|5,048|5,776|无形资产|15|6,238|6,622|商誉|1
PAGE 123 tables 0
headers [(260.3999938964844, 82.3519515991211, 334.7900085449219, 95.91380310058594, '2024年12月31日'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (354.6000061035156, 136.11195373535156, 428.9900207519531, 149.67379760742188, '2024年12月31日'), (452.3999938964844, 136.11195373535156, 526.7900390625, 149.67379760742188, '2023年12月31日')]
rawhead 平安银行股份有限公司|合并资产负债表(续)|2024年12月31日|(除特别注明外，金额单位均为人民币百万元)|8|本集团|附注四|2024年12月31日|2023年12月31日|负债|向中央银行借款|20|86,110|208,783|同业及其他金融机构存放款项|21|447,877|467,791|拆入资金|22|55,641|49,059|交易性金融负债|23|137,356|31,614|衍生金融负债|4|64,553|42,220|卖出回购金融资产款|24|131,181|58,152|吸收存款|25|3,592,313|3,458,287|应付职工薪酬|26|16,163|17,189|应交税费|27|14,172|9,380|已发行债务证券|28|695,200|728,328|租赁负债|14|5,410|6,210|预计负债|29|5,828|13,498|其他负债|30|22,624|24,277|负债合计|5,274,428|5,114,788|股东权益|股本|31|
TABLE 000001 268 [126, 127] {'2': '2024年度', '3': '2023年度'} 0
GRID first rows [['', '附注四', '2024年度', '2023年度'], ['', '', '', ''], ['营业收入', '', '', ''], ['', '', '', ''], ['利息收入', '37', '198,381', '227,617'], ['利息支出', '37', '(104,954)', '(109,626)'], ['利息净收入', '37', '93,427', '117,991'], ['', '', '', '']]
PAGE 126 tables 0
headers [(276.6000061035156, 82.3519515991211, 318.70941162109375, 95.91380310058594, '2024年度'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (387.3590087890625, 135.751953125, 429.4684143066406, 149.3137969970703, '2024年度'), (485.15899658203125, 135.751953125, 527.2684326171875, 149.3137969970703, '2023年度')]
rawhead 平安银行股份有限公司|合并利润表|2024年度|(除特别注明外，金额单位均为人民币百万元)|11|本集团|附注四|2024年度|2023年度|一、营业收入|利息收入|37|198,381|227,617|利息支出|37|(104,954)|(109,626)|利息净收入|37|93,427|117,991|手续费及佣金收入|38|27,844|35,042|手续费及佣金支出|38|(3,732)|(5,612)|手续费及佣金净收入|38|24,112|29,430|投资收益|39|24,604|16,054|其中：以摊余成本计量的金融资产终止确认产|生的收益|759|1|公允价值变动损益|40|3,104|(354)|汇兑损益|41|880|662|其他业务收入|42|382|538|资产处置损益|8|144|其他收益|178|234|营业收入合计|146,695|164,699|二、营业支出|税金及附加|43|(1,479)|(1,718)|业务及管理费|44|(40,582)|(45
PAGE 127 tables 0
headers [(276.6000061035156, 82.3519515991211, 318.70941162109375, 95.91380310058594, '2024年度'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (387.3590087890625, 135.751953125, 429.4684143066406, 149.3137969970703, '2024年度'), (485.15899658203125, 135.751953125, 527.2684326171875, 149.3137969970703, '2023年度')]
rawhead 平安银行股份有限公司|合并利润表(续)|2024年度|(除特别注明外，金额单位均为人民币百万元)|12|本集团|附注四|2024年度|2023年度|七、其他综合收益的税后净额|47|(一) 不能重分类进损益的其他综合收益|其他权益工具投资公允价值变动|403|(181)|(二) 将重分类进损益的其他综合收益|1.以公允价值计量且其变动计入其他综合收益|的金融资产的公允价值变动|694|682|2.以公允价值计量且其变动计入其他综合收益|的金融资产的信用损失准备|(1,508)|(879)|3.外币财务报表折算差额|37|6|小计|(777)|(191)|其他综合收益合计|(374)|(372)|八、综合收益总额|44,134|46,083|九、每股收益|基本每股收益(人民币元)|48|2.15|2.25|稀释每股收益(人民币元)|48|2.15|2.25|后附财务报表附注为本财务报表的组成部分。|
TABLE 000001 276 [134, 135, 136] {'2': '2024年度', '3': '2023年度'} 0
GRID first rows [['', '附注四', '2024年度', '2023年度'], ['', '', '', ''], ['经营活动产生的现金流量', '', '', ''], ['', '', '', ''], ['存放中央银行和同业款项净减少额', '', '10,686', '4,198'], ['向中央银行借款净增加额', '', '-', '16,665'], ['吸收存款和同业存放款项净增加额', '', '94,486', '142,603'], ['拆入资金净增加额', '', '6,602', '-']]
PAGE 134 tables 0
headers [(276.6000061035156, 82.3519515991211, 318.70941162109375, 95.91380310058594, '2024年度'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (385.20001220703125, 135.751953125, 427.3094177246094, 149.3137969970703, '2024年度'), (482.7590026855469, 135.751953125, 524.868408203125, 149.3137969970703, '2023年度')]
rawhead 平安银行股份有限公司|合并现金流量表|2024年度|(除特别注明外，金额单位均为人民币百万元)|19|本集团|附注四|2024年度|2023年度|一、经营活动产生的现金流量|存放中央银行和同业款项净减少额|10,686|4,198|向中央银行借款净增加额|-|16,665|吸收存款和同业存放款项净增加额|94,486|142,603|拆入资金净增加额|6,602|-|卖出回购金融资产款净增加额|72,924|44,673|买入返售金融资产净减少额|4,024|-|收取利息、手续费及佣金的现金|218,979|251,564|为交易目的而持有的金融资产净减少额|-|44,363|收到其他与经营活动有关的现金|50|123,106|24,969|经营活动现金流入小计|530,807|529,035|向中央银行借款净减少额|(121,484)|-|发放贷款和垫款净增加额|(56,129)|(163,664)|拆出资金净增加额|(62,516)|(62,701)|拆入资金净减少额|-|(8,12
PAGE 135 tables 0
headers [(276.6000061035156, 82.3519515991211, 318.70941162109375, 95.91380310058594, '2024年度'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (384.7200012207031, 135.751953125, 426.95001220703125, 149.3137969970703, '2024年度'), (482.3999938964844, 135.751953125, 524.509033203125, 149.3137969970703, '2023年度')]
rawhead 平安银行股份有限公司|合并现金流量表(续)|2024年度|(除特别注明外，金额单位均为人民币百万元)|20|本集团|附注四|2024年度|2023年度|二、投资活动产生的现金流量|收回投资收到的现金|609,720|402,105|取得投资收益收到的现金|36,812|38,401|处置固定资产、无形资产及其他长期资产收回|的现金|345|219|投资活动现金流入小计|646,877|440,725|投资支付的现金|(676,348)|(463,771)|购建固定资产、无形资产及其他长期资产支付|的现金|(2,388)|(3,096)|投资活动现金流出小计|(678,736)|(466,867)|投资活动使用的现金流量净额|(31,859)|(26,142)|三、筹资活动产生的现金流量|发行债务证券及其他权益工具收到的现金|733,997|933,416|筹资活动现金流入小计|733,997|933,416|偿还债务证券本金支付的现金|(778,465)|(908,807)|偿付债务证券
PAGE 136 tables 0
headers [(276.6000061035156, 82.3519515991211, 318.70941162109375, 95.91380310058594, '2024年度'), (199.44000244140625, 95.31195068359375, 395.953369140625, 108.8738021850586, '(除特别注明外，金额单位均为人民币百万元)'), (386.0400085449219, 135.751953125, 428.1494140625, 149.3137969970703, '2024年度'), (483.8399963378906, 135.751953125, 525.9494018554688, 149.3137969970703, '2023年度')]
rawhead 平安银行股份有限公司|合并现金流量表(续)|2024年度|(除特别注明外，金额单位均为人民币百万元)|21|本集团|附注四|2024年度|2023年度|补充资料|1. 将净利润调节为经营活动的现金流量|净利润|44,508|46,455|调整：|信用减值损失|45|48,939|59,017|其他资产减值损失|489|77|已发生减值的金融资产产生的利息收入|(112)|(83)|投资性房地产折旧|15|18|固定资产折旧|44|1,591|1,879|使用权资产折旧|44|2,247|2,491|无形资产摊销|44|814|789|长期待摊费用摊销|609|746|处置固定资产和其他长期资产的净损益|32|(7)|金融工具公允价值变动损益|(3,385)|(4,051)|外汇衍生金融工具公允价值变动损益|(2,799)|(6,678)|投资利息收入及投资收益|(36,707)|(37,302)|递延所得税资产的增加|46|(6,507)|(1,536)|租赁负债的利息费用|186|20
TABLE 601318 79 [155, 156, 157] {'3': '2024年12月31日', '4': '2023年12月31日'} 1
GRID first rows [['', '合并资产负债表', '', '', ''], ['20', '24年12月31日', '', '', ''], ['', '', '', '', ''], ['（除', '特别注明外，金额单位为人民币百万元）', '', '', ''], ['', '', '', '', ''], ['', '', '附注八', '2024年12月31日', '2023年12月31日'], ['', '', '', '', ''], ['资', '产', '', '', '']]
PAGE 155 tables 0
headers [(42.51969909667969, 54.636505126953125, 109.2457046508789, 64.968505859375, '2024年12月31日'), (38.01970291137695, 69.13552856445312, 223.05972290039062, 79.43152618408203, '（除特别注明外，金额单位为人民币百万元）'), (406.40087890625, 144.50192260742188, 462.0509338378906, 153.36392211914062, '2024年12月31日'), (495.1959228515625, 145.2299346923828, 547.0938720703125, 153.26593017578125, '2023年12月31日')]
rawhead 财务报表|二零二四年年报|中国平安保险（集团）股份有限公司151|合并资产负债表|2024年12月31日|（除特别注明外，金额单位为人民币百万元）|附注八|2024年12月31日|2023年12月31日| |资产| 货币资金|1|683,433|577,212| 结算备付金|2|33,982|19,387| 拆出资金|3|266,938|220,707| 买入返售金融资产|4|91,840|167,660| 应收账款|36,006|35,636| 衍生金融资产|5|68,698|44,978| 保险合同资产|31|–|3| 分出再保险合同资产|26,084|22,215| 长期应收款|6|210,176|180,674| 发放贷款及垫款|7|3,391,837|3,318,122| 定期存款|8|280,954|239,598| 金融投资：|  以公允价值计量且其变动计入当期损益的金融资产|9|2,377,074|1,803,047|  债权投资|10|1,232,450|1,243,3
PAGE 156 tables 0
headers [(42.51969909667969, 54.636505126953125, 109.2457046508789, 64.968505859375, '2024年12月31日'), (38.01970291137695, 69.13552856445312, 223.05972290039062, 79.43152618408203, '（除特别注明外，金额单位为人民币百万元）'), (406.40087890625, 144.50192260742188, 462.0509338378906, 153.36392211914062, '2024年12月31日'), (495.1959228515625, 145.2299346923828, 547.0938720703125, 153.26593017578125, '2023年12月31日')]
rawhead 二零二四年年报|中国平安保险（集团）股份有限公司|152|合并资产负债表|2024年12月31日|（除特别注明外，金额单位为人民币百万元）|附注八|2024年12月31日|2023年12月31日| |负债及股东权益|负债| 短期借款|23|95,662|93,322| 向中央银行借款|86,110|208,783| 银行同业及其他金融机构存放款项|24|418,445|449,850| 拆入资金|25|115,926|76,602| 以公允价值计量且其变动计入当期损益的金融负债|172,768|48,619| 衍生金融负债|5|74,937|44,531| 卖出回购金融资产款|26|462,292|241,803| 代理买卖证券款|27|168,719|116,384| 应付账款|6,871|8,858| 预收保费|19,426|16,854| 应付职工薪酬|28|56,564|49,771| 应交税费|29|23,770|15,688| 吸收存款|30|3,541,448|3,418,
PAGE 157 tables 0
headers [(406.40087890625, 144.50192260742188, 462.0509338378906, 153.36392211914062, '2024年12月31日'), (495.1959228515625, 145.2299346923828, 547.0938720703125, 153.26593017578125, '2023年12月31日')]
rawhead 财务报表|二零二四年年报|中国平安保险（集团）股份有限公司153|附注八|2024年12月31日|2023年12月31日| |负债及股东权益|股东权益| 股本|35|18,210|18,210| 资本公积|36|121,204|134,606| 减：库存股|37|(5,001)|(5,001)| 其他综合收益|58|(55,761)|(13,044)| 盈余公积|38|12,164|12,164| 一般风险准备|39|144,314|130,353| 未分配利润|40|693,470|621,723| 归属于母公司股东权益合计|928,600|899,011| 少数股东权益|41|376,112|329,953| 股东权益合计|1,304,712|1,228,964| 负债和股东权益总计|12,957,827|11,583,417|后附财务报表附注为财务报表的组成部分。|财务报表由以下人员签署：|马明哲|张智淳|李佩锋|公司负责人|主管会计工作负责人|会计机构负责人|
TABLE 601318 82 [158, 159] {'2': '2024年度', '3': '2023年度'} 0
GRID first rows [['', '附注八', '2024年度', '2023年度'], ['', '', '', ''], ['营业收入', '', '', ''], ['', '', '', ''], ['保险服务收入', '42', '551,186', '536,440'], ['', '', '', ''], ['银行业务利息净收入', '43', '93,913', '118,947'], ['', '', '', '']]
PAGE 158 tables 0
headers [(42.51969909667969, 54.636505126953125, 79.8876953125, 64.968505859375, '2024年度'), (38.01969909667969, 69.13552856445312, 223.05972290039062, 79.43152618408203, '（除特别注明外，金额单位为人民币百万元）'), (431.11090087890625, 144.50192260742188, 462.0509033203125, 153.36392211914062, '2024年度'), (518.0299072265625, 145.2299346923828, 547.0939331054688, 153.26593017578125, '2023年度')]
rawhead 二零二四年年报|中国平安保险（集团）股份有限公司|154|合并利润表|2024年度|（除特别注明外，金额单位为人民币百万元）|附注八|2024年度|2023年度|一、营业收入|保险服务收入|42|551,186|536,440|银行业务利息净收入|43|93,913|118,947|银行业务利息收入|43|197,961|227,552|银行业务利息支出|43|(104,048)|(108,605)|非保险业务手续费及佣金净收入|44|37,945|37,033|非保险业务手续费及佣金收入|44|45,786|45,806|非保险业务手续费及佣金支出|44|(7,841)|(8,773)|非银行业务利息收入|45|123,627|118,503|投资收益|46|83,613|36,891|其中：对联营企业和合营企业的投资损益|(3,479)|1,434|以摊余成本计量的金融资产终止确认产生的损益|693|(506)|公允价值变动损益|47|66,504|(9,039)|汇兑损益|380|
PAGE 159 tables 0
headers [(431.11090087890625, 144.50192260742188, 462.0509033203125, 153.36392211914062, '2024年度'), (518.0299072265625, 145.2299346923828, 547.0939331054688, 153.26593017578125, '2023年度')]
rawhead 财务报表|二零二四年年报|中国平安保险（集团）股份有限公司155|附注八|2024年度|2023年度|三、营业利润|171,649|120,853|加：营业外收入|54|912|816|减：营业外支出|55|(2,066)|(1,552)|四、利润总额|170,495|120,117|减：所得税费用|56|(23,762)|(10,843)|五、净利润|146,733|109,274|归属于母公司股东的净利润|126,607|85,665|少数股东损益|20,126|23,609|持续经营净利润|146,733|109,274|终止经营净利润|–|–|六、每股收益（人民币元）|基本每股收益|57(1)|7.16|4.84|稀释每股收益|57(2)|6.99|4.74|七、其他综合收益的税后净额|58|归属于母公司股东的其他综合收益的税后净额|将重分类进损益的其他综合收益|以公允价值计量且其变动计入其他综合收益的 |债务工具公允价值变动|240,577|90,299|以公允价值计量且其变动
TABLE 601318 86 [162, 163] {'2': '2024年度', '3': '2023年度'} 0
GRID first rows [['', '附注八', '2024年度', '2023年度'], ['', '', '', ''], ['经营活动产生的现金流量', '', '', ''], ['', '', '', ''], ['收到签发保险合同保费取得的现金', '', '948,969', '948,232'], ['', '', '', ''], ['收到分入再保险合同的现金净额', '', '174', '124'], ['', '', '', '']]
PAGE 162 tables 0
headers [(42.51969909667969, 54.636505126953125, 79.8876953125, 64.968505859375, '2024年度'), (38.01969909667969, 69.13552856445312, 223.05972290039062, 79.43152618408203, '（除特别注明外，金额单位为人民币百万元）'), (431.11090087890625, 144.50192260742188, 462.0509033203125, 153.36392211914062, '2024年度'), (518.0299072265625, 145.2299346923828, 547.0939331054688, 153.26593017578125, '2023年度')]
rawhead 二零二四年年报|中国平安保险（集团）股份有限公司|158|合并现金流量表|2024年度|（除特别注明外，金额单位为人民币百万元）|附注八|2024年度|2023年度| |一、经营活动产生的现金流量|收到签发保险合同保费取得的现金|948,969|948,232|收到分入再保险合同的现金净额|174|124|保单质押贷款净减少额|2,486|2,740|客户存款和银行同业存放款项净增加额|84,021|144,082|存放中央银行和银行同业款项净减少额|10,686|4,198|向中央银行借款净增加额|–|16,665|收取利息、手续费及佣金取得的现金|267,078|289,156|银行业务及证券业务买入返售资金净减少额|4,968|–|银行业务及证券业务卖出回购资金净增加额|74,541|51,034|融资租赁业务长期应收款净减少额|–|2,120|银行业务及证券业务为交易目的持有的金融资产净减少额|–|26,780|融资租赁业务借款净增加额|26,423|–|收到的其他与经营活动有关
PAGE 163 tables 0
headers [(431.11090087890625, 144.50192260742188, 462.0509033203125, 153.36392211914062, '2024年度'), (518.0299072265625, 145.2299346923828, 547.0939331054688, 153.26593017578125, '2023年度')]
rawhead 财务报表|二零二四年年报|中国平安保险（集团）股份有限公司159|附注八|2024年度|2023年度| |二、投资活动产生的现金流量|收回投资收到的现金|1,995,887|1,745,888|取得投资收益收到的现金|207,477|212,923|处置固定资产、无形资产和其他长期资产收回的现金净额|409|1,068|处置子公司收到的现金净额|–|65|收到的其他与投资活动有关的现金|11,385|10,784|投资活动现金流入小计|2,215,158|1,970,728|投资支付的现金|(2,624,731)|(2,066,919)|购建固定资产、无形资产和其他长期资产支付的现金|(6,678)|(7,810)|投资活动现金流出小计|(2,631,409)|(2,074,729)|投资活动使用的现金流量净额|(416,251)|(104,001)|三、筹资活动产生的现金流量|吸收投资收到的现金|38,252|2,999|其中：子公司吸收少数股东投资收到的现金|38,252|2,999

```

## 银行保险92条旧标签：按原文行标签和年份表头独立定位原格初验

- 开始时间（UTC）：`2026-10-02T14:19:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-cell-location-probe.py`
- 退出码：`0`

```text
cell 0 property_plant_equipment 122 (501.7200012207031, 377.9119567871094, 526.6905517578125, 391.4737854003906) 9,814 1000000
cell 1 intangible_assets 122 (501.7200012207031, 406.23095703125, 526.6905517578125, 419.79278564453125) 6,622 1000000
cell 133 basic_eps 159 (531.0396728515625, 355.2416076660156, 547.095703125, 366.6896057128906) 4.84 1
cell 134 diluted_eps 159 (531.0486450195312, 371.51361083984375, 547.1046752929688, 382.96160888671875) 4.74 1
cell 158 basic_eps 159 (443.6856689453125, 354.53961181640625, 462.0546875, 366.99560546875) 7.16 1
cell 159 diluted_eps 159 (443.69464111328125, 370.8116149902344, 462.06365966796875, 383.2676086425781) 6.99 1
result 92 0
[]

```

## 原文盘点阶段本地提交与完整提交钩子

- 开始时间（UTC）：`2026-10-02T14:16:56+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data-inventory-commit.txt`
- 退出码：`1`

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
backend 快速测试（仅单元测试，不连外部依赖）.............................Failed
- hook id: backend-pytest-fast
- files were modified by this hook

........................................................................ [  7%]
........................................................................ [ 15%]
........................................................................ [ 22%]
........................................................................ [ 30%]
........................................................................ [ 37%]
........................................................................ [ 45%]
........................................................................ [ 52%]
........................................................................ [ 60%]
........................................................................ [ 67%]
........................................................................ [ 75%]
........................................................................ [ 82%]
........................................................................ [ 90%]
........................................................................ [ 98%]
...................                                                      [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html


```
