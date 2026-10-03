# P2 扩展及跨页证据修复后的完整质量门

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 修复扩展边界及跨页证据后完整质量门（UTC 10:21:25） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 补齐PDF入口输出流类型后完整质量门复验（UTC 10:22:12） | exit 0；完整原输出见同名节 |

## 修复扩展边界及跨页证据后完整质量门

- 开始时间（UTC）：`2026-10-03T10:21:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`

```text
Resolved 104 packages in 1ms
All checks passed!
261 files already formatted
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
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_pdf_acceptance_probe.py:165: error: Item "TextIO" of "TextIO | Any" has no attribute "reconfigure"  [union-attr]
Found 1 error in 1 file (checked 175 source files)

任务 typecheck 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy

```

## 补齐PDF入口输出流类型后完整质量门复验

- 开始时间（UTC）：`2026-10-03T10:22:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`

```text
Resolved 104 packages in 1ms
All checks passed!
261 files already formatted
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
Success: no issues found in 175 source files
........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 41%]
........................................................................ [ 48%]
........................................................................ [ 55%]
........................................................................ [ 61%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 82%]
........................................................................ [ 89%]
........................................................................ [ 96%]
.......................................                                  [100%]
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
app\facts\extractor.py                288      5    152      4    98%   261, 295, 420, 562-567
app\facts\llm_extractor.py             76      9     32     11    81%   54, 56, 66, 68, 69->82, 81, 88, 121, 123, 127, 163->165
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 52      0     26      0   100%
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
app\ingest\continuations.py           126     22     76     16    78%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 102-112, 126-129, 164, 166, 170, 174, 177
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
app\ingest\periods.py                 313     25    158     17    90%   175->182, 183, 215, 219, 234->223, 242, 266-274, 278, 280, 311->309, 356-358, 371, 383-389, 471, 476-479, 497, 500, 554->553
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
TOTAL                                6486    904   2054    207    84%
1047 passed, 83 deselected, 1 warning in 150.38s (0:02:30)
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
app\facts\extractor.py                288      4    152      3    98%   295, 420, 562-567
app\facts\llm_extractor.py             76      9     32     11    81%   54, 56, 66, 68, 69->82, 81, 88, 121, 123, 127, 163->165
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 52      0     26      0   100%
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
app\ingest\continuations.py           126     19     76     15    81%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 126-129, 164, 166, 170, 174, 177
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
app\ingest\periods.py                 313     25    158     17    90%   175->182, 183, 215, 219, 234->223, 242, 266-274, 278, 280, 311->309, 356-358, 371, 383-389, 471, 476-479, 497, 500, 554->553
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
TOTAL                                6486    457   2054    231    91%
83 passed, 1047 deselected, 1 warning in 180.49s (0:03:00)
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
app\facts\extractor.py                288      4    152      3    98%   295, 420, 562-567
app\facts\llm_extractor.py             76      9     32     11    81%   54, 56, 66, 68, 69->82, 81, 88, 121, 123, 127, 163->165
app\facts\metric_dict.py               50      3     22      3    92%   894, 955, 966
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 52      0     26      0   100%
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
app\ingest\continuations.py           126     19     76     15    81%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 126-129, 164, 166, 170, 174, 177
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
app\ingest\periods.py                 313     25    158     17    90%   175->182, 183, 215, 219, 234->223, 242, 266-274, 278, 280, 311->309, 356-358, 371, 383-389, 471, 476-479, 497, 500, 554->553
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
TOTAL                                6486    457   2054    231    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 最终工程结论

生产摘要71307d6481e6a74c912ad9ebdd1ef5972bbf75098cf2e1985e324af07e14afc8；完整质量门退出0，Ruff 261文件、mypy 175源文件；1047单元及83真库集成通过，合并分支覆盖率91%。单元单独84%不是最终覆盖率，合并真库覆盖后按项目门槛判定；完整原输出保留。
