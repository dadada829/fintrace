# 2026-09-29 全量审查与重构实测记录

**运行记录**

| 日期 | 代码版本 | 策略 / 配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-29 | 以本次开始时工作区及未提交改动为基线，HEAD 见下方检查 | 先审查、复现，再按用户全量修改授权修复；不改写历史记录 | 已完成：852 单元 + 68 真库集成通过，合并分支覆盖率 91%；最终结论见根目录 review.md |

本文件按执行顺序追加真实命令、退出码和原始输出。失败和跳过也保留，不覆盖旧结果。
本地基线代码备份：`backend/var/backups/full-review-2026-09-29/workspace/`。
复跑入口：`backend/.venv/Scripts/python.exe scripts/record_check.py --report docs/reviews/2026-09-29-full-review-checks.md --label <名称> --cwd <目录> -- <命令及参数>`。

## 检查记录工具首次调用失败

命令：`backend/.venv/Scripts/python.exe scripts/record_check.py --report docs/reviews/2026-09-29-full-review-checks.md --label 新增失败样例复现 --cwd backend -- .venv/Scripts/python.exe -m pytest tests/test_review_regressions.py --tb=short`。
退出码 1；Windows `CreateProcess` 未按指定工作目录解析相对可执行文件路径，抛出 `FileNotFoundError: [WinError 2] 系统找不到指定的文件`；没有执行测试。
记录工具已改为按 `--cwd` 解析带路径的可执行文件，并将后续启动错误也保存到 Markdown。

## 新增失败样例复现

- 开始时间（UTC）：`2026-09-29T11:18:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest tests/test_review_regressions.py --tb=short`
- 退出码：`1`

```text
FFFFFFFFFFFFFFFFFFFFFFFFFFFF                                             [100%]
================================== FAILURES ===================================
______________ test_embedding_rejects_invalid_indices[indices0] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices1] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices2] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices3] _______________
tests\test_review_regressions.py:31: in test_embedding_rejects_invalid_indices
    client._parse_vectors(payload, expected=2)
app\embed\client.py:345: in _parse_vectors
    ordered = sorted(
E   TypeError: '<' not supported between instances of 'int' and 'str'
______________ test_embedding_rejects_invalid_indices[indices4] _______________
tests\test_review_regressions.py:31: in test_embedding_rejects_invalid_indices
    client._parse_vectors(payload, expected=2)
app\embed\client.py:345: in _parse_vectors
    ordered = sorted(
E   TypeError: '<' not supported between instances of 'int' and 'NoneType'
__________________ test_embedding_requires_explicit_indices ___________________
tests\test_review_regressions.py:36: in test_embedding_requires_explicit_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector0] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector1] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector2] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector3] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
___________________ test_rerank_requires_finite_scores[inf] ___________________
tests\test_review_regressions.py:49: in test_rerank_requires_finite_scores
    with pytest.raises(RerankError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE RerankError
__________________ test_rerank_requires_finite_scores[-inf] ___________________
tests\test_review_regressions.py:49: in test_rerank_requires_finite_scores
    with pytest.raises(RerankError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE RerankError
_____________ test_rerank_rejects_invalid_top_n_before_network[0] _____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
____________ test_rerank_rejects_invalid_top_n_before_network[-1] _____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
___________ test_rerank_rejects_invalid_top_n_before_network[True] ____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
____________ test_rerank_rejects_invalid_top_n_before_network[1.5] ____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
___________ test_invalid_dynamic_override_keeps_last_good_snapshot ____________
tests\test_review_regressions.py:67: in test_invalid_dynamic_override_keeps_last_good_snapshot
    assert manager.log_level == "DEBUG"
E   AssertionError: assert 'WARNING' == 'DEBUG'
E
E     - DEBUG
E     + WARNING
------------------------------ Captured log call ------------------------------
ERROR    fintrace.config:manager.py:265 config_override_rejected
____________ test_refresh_without_database_still_applies_new_file _____________
tests\test_review_regressions.py:83: in test_refresh_without_database_still_applies_new_file
    assert manager.file.http.request_timeout_s == 17
E   AssertionError: assert 300.0 == 17
E    +  where 300.0 = HttpSection(cors_origins=[], trace_header='X-Trace-Id', access_log=True, access_log_skip_paths=['/healthz', '/readyz'], request_timeout_s=300.0, request_timeout_skip_paths=[]).request_timeout_s
E    +    where HttpSection(cors_origins=[], trace_header='X-Trace-Id', access_log=True, access_log_skip_paths=['/healthz', '/readyz'], request_timeout_s=300.0, request_timeout_skip_paths=[]) = ConfigFile(app=AppSection(name='FinTrace', api_prefix='/api/v1'), logging=LoggingSection(level='DEBUG', format='json')...onflow.cn/v1', model='Qwen/Qwen3-Reranker-8B', timeout_s=60.0, max_retries=3, max_documents=100, probe_on_ready=False)).http
E    +      where ConfigFile(app=AppSection(name='FinTrace', api_prefix='/api/v1'), logging=LoggingSection(level='DEBUG', format='json')...onflow.cn/v1', model='Qwen/Qwen3-Reranker-8B', timeout_s=60.0, max_retries=3, max_documents=100, probe_on_ready=False)) = <app.config.manager.ConfigManager object at 0x000002A825CC0910>.file
------------------------------ Captured log call ------------------------------
WARNING  fintrace.config:manager.py:302 dynamic_config_refresh_skipped
_______________ test_html_end_of_input_preserves_unwrapped_text _______________
tests\test_review_regressions.py:90: in test_html_end_of_input_preserves_unwrapped_text
    assert blocks[-1].text == "末尾未包在段落中的披露"
E   AssertionError: assert '财务报表' == '末尾未包在段落中的披露'
E
E     - 末尾未包在段落中的披露
E     + 财务报表
__________ test_nested_table_ordinals_match_opening_order_and_scope ___________
tests\test_review_regressions.py:100: in test_nested_table_ordinals_match_opening_order_and_scope
    assert [table.ordinal for table in parsed.tables] == [1]
E   assert [0] == [1]
E
E     At index 0 diff: 0 != 1
E     Use -v to get more diff
___________ test_average_balance_reuses_full_validation[override0] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.09203759421818294612115760414') is None)
E    +  where Decimal('0.09203759421818294612115760414') = CalculationResult(metric_code='roe', value=Decimal('0.09203759421818294612115760414'), formula='net_income / average_e...de72afe32b'), UUID('233e0c5f-2313-404d-b4c4-4ddb94cc1e53'), UUID('c09ff3a2-141e-488a-9569-7dee84d188ca')), reason=None).value
___________ test_average_balance_reuses_full_validation[override1] ____________
tests\test_review_regressions.py:111: in test_average_balance_reuses_full_validation
    opening = fact("total_equity", "472328", period_end=date(2023, 12, 31), **override)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   TypeError: fact() got multiple values for argument 'value'
___________ test_average_balance_reuses_full_validation[override2] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.1798877217374434668035453741') is None)
E    +  where Decimal('0.1798877217374434668035453741') = CalculationResult(metric_code='roe', value=Decimal('0.1798877217374434668035453741'), formula='net_income / average_eq...3f5821f538'), UUID('19569b95-a407-47e8-b2cb-e329a8d2deaa'), UUID('10a560d4-97ba-422e-8c80-317452b45f10')), reason=None).value
___________ test_average_balance_reuses_full_validation[override3] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.1798878934409143386377626396') is None)
E    +  where Decimal('0.1798878934409143386377626396') = CalculationResult(metric_code='roe', value=Decimal('0.1798878934409143386377626396'), formula='net_income / average_eq...5ccef9f3a5'), UUID('f5ec455a-2c22-442a-9b19-dcec5bb31fcb'), UUID('34c18e7d-8b15-43f9-9f5d-b8ec60aa7577')), reason=None).value
___________ test_average_balance_reuses_full_validation[override4] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.09203759421818294612115760414') is None)
E    +  where Decimal('0.09203759421818294612115760414') = CalculationResult(metric_code='roe', value=Decimal('0.09203759421818294612115760414'), formula='net_income / average_e...0eb929f692'), UUID('f4bcaf8d-2683-49e2-a6ed-9de93e1b35d4'), UUID('03f12d58-6ca9-4d5c-b47e-643a688311c0')), reason=None).value
________ test_total_row_preference_keeps_distinct_duration_identities _________
tests\test_review_regressions.py:126: in test_total_row_preference_keeps_distinct_duration_identities
    assert {candidate.period_start for candidate in retained} == {fy.period_start, q4.period_start}
E   assert {datetime.date(2024, 1, 1)} == {datetime.dat...(2024, 10, 1)}
E
E     Extra items in the right set:
E     datetime.date(2024, 10, 1)
E     Use -v to get more diff
___________ test_invalid_header_date_is_diagnosed_without_crashing ____________
tests\test_review_regressions.py:134: in test_invalid_header_date_is_diagnosed_without_crashing
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:557: in detect_period_columns
    periods = _detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:545: in _detect_period_columns
    raw = _scan_column_periods(table)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:369: in _scan_column_periods
    periods[col] = ColumnPeriod(_period_end(year, md[0], md[1]), PRECISION_EXACT)
                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:137: in _period_end
    return date(year, month, day if day is not None else monthrange(year, month)[1])
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   ValueError: month must be in 1..12
__________ test_generator_scope_input_can_be_consumed_more_than_once __________
tests\test_review_regressions.py:145: in test_generator_scope_input_can_be_consumed_more_than_once
    assert resolve_scopes([table], iter(blocks)) == {0: Scope.PARENT}
E   AssertionError: assert {} == {0: <Scope.PARENT: 'parent'>}
E
E     Right contains 1 more item:
E     {0: <Scope.PARENT: 'parent'>}
E     Use -v to get more diff
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices0]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices1]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices2]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices3]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices4]
FAILED tests/test_review_regressions.py::test_embedding_requires_explicit_indices
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector0]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector1]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector2]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector3]
FAILED tests/test_review_regressions.py::test_rerank_requires_finite_scores[inf]
FAILED tests/test_review_regressions.py::test_rerank_requires_finite_scores[-inf]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[0]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[-1]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[True]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[1.5]
FAILED tests/test_review_regressions.py::test_invalid_dynamic_override_keeps_last_good_snapshot
FAILED tests/test_review_regressions.py::test_refresh_without_database_still_applies_new_file
FAILED tests/test_review_regressions.py::test_html_end_of_input_preserves_unwrapped_text
FAILED tests/test_review_regressions.py::test_nested_table_ordinals_match_opening_order_and_scope
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override0]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override1]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override2]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override3]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override4]
FAILED tests/test_review_regressions.py::test_total_row_preference_keeps_distinct_duration_identities
FAILED tests/test_review_regressions.py::test_invalid_header_date_is_diagnosed_without_crashing
FAILED tests/test_review_regressions.py::test_generator_scope_input_can_be_consumed_more_than_once
28 failed, 1 warning in 0.79s

```

## 基线质量门

- 开始时间（UTC）：`2026-09-29T11:13:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`backend/.venv/Scripts/python.exe scripts/dev.py check`
- 退出码：`0`

```text
All checks passed!
192 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:176: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 147 source files
........................................................................ [  8%]
........................................................................ [ 17%]
........................................................................ [ 26%]
........................................................................ [ 35%]
........................................................................ [ 44%]
........................................................................ [ 53%]
........................................................................ [ 62%]
........................................................................ [ 71%]
........................................................................ [ 80%]
........................................................................ [ 89%]
........................................................................ [ 98%]
.........                                                                [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           76      4     12      3    92%   75-76, 107->111, 196, 208
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            73      2     18      1    97%   58-59, 116->119
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      5    52%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 164->166, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 169     11     30      2    93%   107-108, 281-283, 289, 312-315, 393-394
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                86      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      50      5      6      2    88%   93, 100->103, 113-115, 125
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   180     11     52      6    93%   73, 108, 112, 116, 120, 159->154, 199-202, 208, 251, 307->309, 328, 353
app\embed\store.py                     92     12     24      4    86%   170-173, 210-222, 233-240, 341, 343
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   59, 85
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             110     10     46     10    87%   45, 47, 49, 61, 71, 86, 101, 110, 131, 147
app\facts\calendar.py                 277     20    148     18    90%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 330, 341-347, 424, 428, 446, 449, 503->502
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                144    114     52      0    15%   89, 97-118, 129-140, 160-173, 196-209, 229-466, 479-524, 546-560
app\facts\extractor.py                250      3    134      3    98%   259, 289, 376
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                    94      5     16      5    91%   128, 200, 202, 204, 212
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                   98     25     22      2    72%   49, 62-73, 82-92, 110-116, 158-160, 181
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                26      0      6      0   100%
app\ingest\html_tables.py             120      1     52      4    97%   117->119, 119->121, 121->exit, 180
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  130      1     60      1    99%   207
app\ingest\models.py                  164      3     22      2    97%   129, 325->324, 330, 384
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  125      1     46      1    99%   256
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              104     11     36      5    89%   46-52, 99, 169, 209, 218, 224, 248-255
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\store.py                   119     46     38      1    57%   128, 272-386, 400-403
app\ingest\unit_inherit.py             33      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      80     19     20      3    70%   49, 61, 89-98, 126, 146-150, 173-175
app\main.py                           108     10     22      4    89%   102, 109, 131-132, 137, 210-211, 297-298, 329
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           78     19     30      5    72%   112, 122, 156->158, 159, 173, 178-196
app\observability\redaction.py         59      1     26      2    96%   266->264, 268
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  180     25     66     10    83%   85, 89, 93, 163, 168-169, 173-175, 188, 212, 228-235, 259-260, 274-275, 280, 308, 314, 350, 355
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 23      0      6      1    97%   54->58
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5628    653   1766    195    86%
801 passed, 67 deselected, 1 warning in 139.70s (0:02:19)
...................................................................      [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           76      4     12      3    92%   75-76, 107->111, 196, 208
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            73      2     18      1    97%   58-59, 116->119
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      5    52%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 164->166, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 169     11     30      2    93%   107-108, 281-283, 289, 312-315, 393-394
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                86      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      50      5      6      2    88%   93, 100->103, 113-115, 125
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   180     11     52      6    93%   73, 108, 112, 116, 120, 159->154, 199-202, 208, 251, 307->309, 328, 353
app\embed\store.py                     92      2     24      1    97%   233-240
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   59, 85
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             110      9     46      9    88%   45, 47, 49, 61, 71, 86, 110, 131, 147
app\facts\calendar.py                 277     20    148     18    90%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 330, 341-347, 424, 428, 446, 449, 503->502
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                144      5     52      7    94%   139, 172, 207->209, 272->281, 300->309, 318->327, 377-386
app\facts\extractor.py                250      2    134      2    99%   289, 376
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                    94      5     16      5    91%   128, 200, 202, 204, 212
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                   98     25     22      2    72%   49, 62-73, 82-92, 110-116, 158-160, 181
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                26      0      6      0   100%
app\ingest\html_tables.py             120      1     52      4    97%   117->119, 119->121, 121->exit, 180
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  130      1     60      1    99%   207
app\ingest\models.py                  164      3     22      2    97%   129, 325->324, 330, 384
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  125      0     46      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              104      7     36      4    92%   99, 169, 209, 218, 248-255
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\store.py                   119      9     38      2    92%   128, 318-330, 367->370, 400-403
app\ingest\unit_inherit.py             33      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      80     19     20      3    70%   49, 61, 89-98, 126, 146-150, 173-175
app\main.py                           108     10     22      4    89%   102, 109, 131-132, 137, 210-211, 297-298, 329
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           78     19     30      5    72%   112, 122, 156->158, 159, 173, 178-196
app\observability\redaction.py         59      1     26      2    96%   266->264, 268
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  180     25     66     10    83%   85, 89, 93, 163, 168-169, 173-175, 188, 212, 228-235, 259-260, 274-275, 280, 308, 314, 350, 355
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 23      0      6      1    97%   54->58
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5628    400   1766    201    91%
67 passed, 801 deselected, 1 warning in 141.93s (0:02:21)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           76      4     12      3    92%   75-76, 107->111, 196, 208
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            73      2     18      1    97%   58-59, 116->119
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      5    52%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 164->166, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 169     11     30      2    93%   107-108, 281-283, 289, 312-315, 393-394
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                86      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      50      5      6      2    88%   93, 100->103, 113-115, 125
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   180     11     52      6    93%   73, 108, 112, 116, 120, 159->154, 199-202, 208, 251, 307->309, 328, 353
app\embed\store.py                     92      2     24      1    97%   233-240
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   59, 85
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             110      9     46      9    88%   45, 47, 49, 61, 71, 86, 110, 131, 147
app\facts\calendar.py                 277     20    148     18    90%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 330, 341-347, 424, 428, 446, 449, 503->502
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                144      5     52      7    94%   139, 172, 207->209, 272->281, 300->309, 318->327, 377-386
app\facts\extractor.py                250      2    134      2    99%   289, 376
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                    94      5     16      5    91%   128, 200, 202, 204, 212
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                   98     25     22      2    72%   49, 62-73, 82-92, 110-116, 158-160, 181
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                26      0      6      0   100%
app\ingest\html_tables.py             120      1     52      4    97%   117->119, 119->121, 121->exit, 180
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  130      1     60      1    99%   207
app\ingest\models.py                  164      3     22      2    97%   129, 325->324, 330, 384
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  125      0     46      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              104      7     36      4    92%   99, 169, 209, 218, 248-255
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\store.py                   119      9     38      2    92%   128, 318-330, 367->370, 400-403
app\ingest\unit_inherit.py             33      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      80     19     20      3    70%   49, 61, 89-98, 126, 146-150, 173-175
app\main.py                           108     10     22      4    89%   102, 109, 131-132, 137, 210-211, 297-298, 329
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           78     19     30      5    72%   112, 122, 156->158, 159, 173, 178-196
app\observability\redaction.py         59      1     26      2    96%   266->264, 268
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  180     25     66     10    83%   85, 89, 93, 163, 168-169, 173-175, 188, 212, 228-235, 259-260, 274-275, 280, 308, 314, 350, 355
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 23      0      6      1    97%   54->58
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5628    400   1766    201    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 修正用例夹具后复现

- 开始时间（UTC）：`2026-09-29T11:20:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest tests/test_review_regressions.py --tb=short`
- 退出码：`1`

```text
FFFFFFFFFFFFFFFFFFFFFFFFFFFF                                             [100%]
================================== FAILURES ===================================
______________ test_embedding_rejects_invalid_indices[indices0] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices1] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices2] _______________
tests\test_review_regressions.py:30: in test_embedding_rejects_invalid_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
______________ test_embedding_rejects_invalid_indices[indices3] _______________
tests\test_review_regressions.py:31: in test_embedding_rejects_invalid_indices
    client._parse_vectors(payload, expected=2)
app\embed\client.py:345: in _parse_vectors
    ordered = sorted(
E   TypeError: '<' not supported between instances of 'int' and 'str'
______________ test_embedding_rejects_invalid_indices[indices4] _______________
tests\test_review_regressions.py:31: in test_embedding_rejects_invalid_indices
    client._parse_vectors(payload, expected=2)
app\embed\client.py:345: in _parse_vectors
    ordered = sorted(
E   TypeError: '<' not supported between instances of 'int' and 'NoneType'
__________________ test_embedding_requires_explicit_indices ___________________
tests\test_review_regressions.py:36: in test_embedding_requires_explicit_indices
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector0] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector1] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector2] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
_______________ test_embedding_rejects_unusable_values[vector3] _______________
tests\test_review_regressions.py:43: in test_embedding_rejects_unusable_values
    with pytest.raises(EmbeddingError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE EmbeddingError
___________________ test_rerank_requires_finite_scores[inf] ___________________
tests\test_review_regressions.py:49: in test_rerank_requires_finite_scores
    with pytest.raises(RerankError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE RerankError
__________________ test_rerank_requires_finite_scores[-inf] ___________________
tests\test_review_regressions.py:49: in test_rerank_requires_finite_scores
    with pytest.raises(RerankError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE RerankError
_____________ test_rerank_rejects_invalid_top_n_before_network[0] _____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
____________ test_rerank_rejects_invalid_top_n_before_network[-1] _____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
___________ test_rerank_rejects_invalid_top_n_before_network[True] ____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
____________ test_rerank_rejects_invalid_top_n_before_network[1.5] ____________
tests\test_review_regressions.py:58: in test_rerank_rejects_invalid_top_n_before_network
    await client.rerank("资产", ["资产总计"], top_n=top_n)
app\rerank\client.py:138: in rerank
    payload = await self._request(client, body)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\rerank\client.py:220: in _request
    headers = self._headers()
              ^^^^^^^^^^^^^^^
app\rerank\client.py:188: in _headers
    raise RuntimeError("重排未配置 api_key，无法构造鉴权头")
E   RuntimeError: 重排未配置 api_key，无法构造鉴权头
___________ test_invalid_dynamic_override_keeps_last_good_snapshot ____________
tests\test_review_regressions.py:67: in test_invalid_dynamic_override_keeps_last_good_snapshot
    assert manager.log_level == "DEBUG"
E   AssertionError: assert 'INFO' == 'DEBUG'
E
E     - DEBUG
E     + INFO
------------------------------ Captured log call ------------------------------
ERROR    fintrace.config:manager.py:265 config_override_rejected
____________ test_refresh_without_database_still_applies_new_file _____________
tests\test_review_regressions.py:83: in test_refresh_without_database_still_applies_new_file
    assert manager.file.http.request_timeout_s == 17
E   AssertionError: assert 300.0 == 17
E    +  where 300.0 = HttpSection(cors_origins=[], trace_header='X-Trace-Id', access_log=True, access_log_skip_paths=['/healthz', '/readyz'], request_timeout_s=300.0, request_timeout_skip_paths=[]).request_timeout_s
E    +    where HttpSection(cors_origins=[], trace_header='X-Trace-Id', access_log=True, access_log_skip_paths=['/healthz', '/readyz'], request_timeout_s=300.0, request_timeout_skip_paths=[]) = ConfigFile(app=AppSection(name='FinTrace', api_prefix='/api/v1'), logging=LoggingSection(level='DEBUG', format='json')...onflow.cn/v1', model='Qwen/Qwen3-Reranker-8B', timeout_s=60.0, max_retries=3, max_documents=100, probe_on_ready=False)).http
E    +      where ConfigFile(app=AppSection(name='FinTrace', api_prefix='/api/v1'), logging=LoggingSection(level='DEBUG', format='json')...onflow.cn/v1', model='Qwen/Qwen3-Reranker-8B', timeout_s=60.0, max_retries=3, max_documents=100, probe_on_ready=False)) = <app.config.manager.ConfigManager object at 0x0000028DD0238910>.file
------------------------------ Captured log call ------------------------------
WARNING  fintrace.config:manager.py:302 dynamic_config_refresh_skipped
_______________ test_html_end_of_input_preserves_unwrapped_text _______________
tests\test_review_regressions.py:90: in test_html_end_of_input_preserves_unwrapped_text
    assert blocks[-1].text == "末尾未包在段落中的披露"
E   AssertionError: assert '财务报表' == '末尾未包在段落中的披露'
E
E     - 末尾未包在段落中的披露
E     + 财务报表
__________ test_nested_table_ordinals_match_opening_order_and_scope ___________
tests\test_review_regressions.py:100: in test_nested_table_ordinals_match_opening_order_and_scope
    assert [table.ordinal for table in parsed.tables] == [1]
E   assert [0] == [1]
E
E     At index 0 diff: 0 != 1
E     Use -v to get more diff
___________ test_average_balance_reuses_full_validation[override0] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.09203759421818294612115760414') is None)
E    +  where Decimal('0.09203759421818294612115760414') = CalculationResult(metric_code='roe', value=Decimal('0.09203759421818294612115760414'), formula='net_income / average_e...e358e6fadb'), UUID('4c05530a-a7f0-45e7-b93d-b82a6fb931f2'), UUID('55452fb8-c543-4af5-961f-7efaa6a78ace')), reason=None).value
___________ test_average_balance_reuses_full_validation[override1] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('NaN') is None)
E    +  where Decimal('NaN') = CalculationResult(metric_code='roe', value=Decimal('NaN'), formula='net_income / average_equity', input_fact_ids=(UUID...de7a9f4b25'), UUID('f648abc1-48f3-45a7-acdf-523b1e1b19f5'), UUID('b5352612-419e-4c40-a370-32adf9381ef0')), reason=None).value
___________ test_average_balance_reuses_full_validation[override2] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.1798877217374434668035453741') is None)
E    +  where Decimal('0.1798877217374434668035453741') = CalculationResult(metric_code='roe', value=Decimal('0.1798877217374434668035453741'), formula='net_income / average_eq...2156f815fb'), UUID('6dcbfc25-ffb4-4d53-a4bd-d8956a848f22'), UUID('8bf7ff48-5d0d-46c3-9b9c-d87aeb4ceff0')), reason=None).value
___________ test_average_balance_reuses_full_validation[override3] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.1798878934409143386377626396') is None)
E    +  where Decimal('0.1798878934409143386377626396') = CalculationResult(metric_code='roe', value=Decimal('0.1798878934409143386377626396'), formula='net_income / average_eq...5340cc5c15'), UUID('b476b9cb-f60d-47a4-ad4d-5552c3637f5b'), UUID('529505bd-6a97-46c3-b5c2-b8cf6b237c87')), reason=None).value
___________ test_average_balance_reuses_full_validation[override4] ____________
tests\test_review_regressions.py:113: in test_average_balance_reuses_full_validation
    assert result.value is None and result.reason
E   AssertionError: assert (Decimal('0.09203759421818294612115760414') is None)
E    +  where Decimal('0.09203759421818294612115760414') = CalculationResult(metric_code='roe', value=Decimal('0.09203759421818294612115760414'), formula='net_income / average_e...03b820a39b'), UUID('0aed3a03-1f1a-4de0-bb8d-a69a8c9a41d8'), UUID('1725de70-5c48-43a5-b5c4-bbbbbe2de381')), reason=None).value
________ test_total_row_preference_keeps_distinct_duration_identities _________
tests\test_review_regressions.py:126: in test_total_row_preference_keeps_distinct_duration_identities
    assert {candidate.period_start for candidate in retained} == {fy.period_start, q4.period_start}
E   assert {datetime.date(2024, 1, 1)} == {datetime.dat...(2024, 10, 1)}
E
E     Extra items in the right set:
E     datetime.date(2024, 10, 1)
E     Use -v to get more diff
___________ test_invalid_header_date_is_diagnosed_without_crashing ____________
tests\test_review_regressions.py:134: in test_invalid_header_date_is_diagnosed_without_crashing
    periods = detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:557: in detect_period_columns
    periods = _detect_period_columns(table)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:545: in _detect_period_columns
    raw = _scan_column_periods(table)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:369: in _scan_column_periods
    periods[col] = ColumnPeriod(_period_end(year, md[0], md[1]), PRECISION_EXACT)
                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\facts\calendar.py:137: in _period_end
    return date(year, month, day if day is not None else monthrange(year, month)[1])
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   ValueError: month must be in 1..12
__________ test_generator_scope_input_can_be_consumed_more_than_once __________
tests\test_review_regressions.py:145: in test_generator_scope_input_can_be_consumed_more_than_once
    assert resolve_scopes([table], iter(blocks)) == {0: Scope.PARENT}
E   AssertionError: assert {} == {0: <Scope.PARENT: 'parent'>}
E
E     Right contains 1 more item:
E     {0: <Scope.PARENT: 'parent'>}
E     Use -v to get more diff
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices0]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices1]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices2]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices3]
FAILED tests/test_review_regressions.py::test_embedding_rejects_invalid_indices[indices4]
FAILED tests/test_review_regressions.py::test_embedding_requires_explicit_indices
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector0]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector1]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector2]
FAILED tests/test_review_regressions.py::test_embedding_rejects_unusable_values[vector3]
FAILED tests/test_review_regressions.py::test_rerank_requires_finite_scores[inf]
FAILED tests/test_review_regressions.py::test_rerank_requires_finite_scores[-inf]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[0]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[-1]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[True]
FAILED tests/test_review_regressions.py::test_rerank_rejects_invalid_top_n_before_network[1.5]
FAILED tests/test_review_regressions.py::test_invalid_dynamic_override_keeps_last_good_snapshot
FAILED tests/test_review_regressions.py::test_refresh_without_database_still_applies_new_file
FAILED tests/test_review_regressions.py::test_html_end_of_input_preserves_unwrapped_text
FAILED tests/test_review_regressions.py::test_nested_table_ordinals_match_opening_order_and_scope
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override0]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override1]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override2]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override3]
FAILED tests/test_review_regressions.py::test_average_balance_reuses_full_validation[override4]
FAILED tests/test_review_regressions.py::test_total_row_preference_keeps_distinct_duration_identities
FAILED tests/test_review_regressions.py::test_invalid_header_date_is_diagnosed_without_crashing
FAILED tests/test_review_regressions.py::test_generator_scope_input_can_be_consumed_more_than_once
28 failed, 1 warning in 0.64s

```

## 第一批修复回归

- 开始时间（UTC）：`2026-09-29T11:23:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest tests/test_review_regressions.py tests/test_ingest_html_tables.py tests/test_config.py tests/test_embed.py tests/test_rerank.py --tb=short`
- 退出码：`4`

```text
ERROR: file or directory not found: tests/test_embed.py


============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 warning in 0.00s

```

## 第一批修复回归完整用例

- 开始时间（UTC）：`2026-09-29T11:23:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest tests/test_review_regressions.py tests/test_ingest_html_tables.py tests/test_config.py --tb=short`
- 退出码：`1`

```text
..........................F..............F.....................F........ [ 92%]
......                                                                   [100%]
================================== FAILURES ===================================
___________ test_invalid_header_date_is_diagnosed_without_crashing ____________
tests\test_review_regressions.py:135: in test_invalid_header_date_is_diagnosed_without_crashing
    assert 1 not in periods
E   AssertionError: assert 1 not in {2: ColumnPeriod(period_end=datetime.date(2023, 12, 31), precision='exact', period_start=None), 1: ColumnPeriod(period_end=datetime.date(2023, 12, 31), precision='exact', period_start=None)}
------------------------------ Captured log call ------------------------------
WARNING  app.ingest.periods:periods.py:375 invalid_period_header
_ TestNestedTablesKnownLimitation.test_nested_table_drops_host_row_and_pending _
tests\test_ingest_html_tables.py:211: in test_nested_table_drops_host_row_and_pending
    assert inner.grid == [["i1", "1"], ["i2", "2"]]
E   AssertionError: assert [['Segment', ...'APAC', '10']] == [['i1', '1'], ['i2', '2']]
E
E     At index 0 diff: ['Segment', '2024'] != ['i1', '1']
E     Left contains one more item: ['APAC', '10']
E     Use -v to get more diff
___ TestConfigManager.test_rejects_invalid_value_and_keeps_previous_config ____
tests\test_config.py:239: in test_rejects_invalid_value_and_keeps_previous_config
    assert manager.file.logging.level == "INFO", "非法覆盖后应回落到静态配置"
E   AssertionError: 非法覆盖后应回落到静态配置
E   assert 'DEBUG' == 'INFO'
E
E     - INFO
E     + DEBUG
------------------------------ Captured log call ------------------------------
ERROR    fintrace.config:manager.py:273 config_override_rejected
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_review_regressions.py::test_invalid_header_date_is_diagnosed_without_crashing
FAILED tests/test_ingest_html_tables.py::TestNestedTablesKnownLimitation::test_nested_table_drops_host_row_and_pending
FAILED tests/test_config.py::TestConfigManager::test_rejects_invalid_value_and_keeps_previous_config
3 failed, 75 passed, 1 warning in 0.60s

```

## 单元回归发现兼容影响

- 开始时间（UTC）：`2026-09-29T11:25:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest --tb=short`
- 退出码：`2`

```text

=================================== ERRORS ====================================
_______________ ERROR collecting tests/test_facts_extractor.py ________________
ImportError while importing test module 'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\tests\test_facts_extractor.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
D:\develop\Miniconda3\Lib\importlib\__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\test_facts_extractor.py:35: in <module>
    from app.facts.calendar import _month_day_of, detect_period_columns
E   ImportError: cannot import name '_month_day_of' from 'app.facts.calendar' (C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\facts\calendar.py)
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
ERROR tests/test_facts_extractor.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
67 deselected, 1 warning, 1 error in 0.99s

```

## 真实源格值篡改复现

- 开始时间（UTC）：`2026-09-29T11:26:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -m integration tests/test_facts_pipeline_integration.py -k candidate_value_must --tb=short`
- 退出码：`1`

```text
F                                                                        [100%]
================================== FAILURES ===================================
____________ test_candidate_value_must_equal_its_real_source_cell _____________
tests\test_facts_pipeline_integration.py:78: in test_candidate_value_must_equal_its_real_source_cell
    candidates, _ = extract_table(table, scope_override=Scope.CONSOLIDATED)
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   TypeError: extract_table() got an unexpected keyword argument 'scope_override'
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_facts_pipeline_integration.py::test_candidate_value_must_equal_its_real_source_cell
1 failed, 3 deselected, 1 warning in 1.18s

```

## 真实源格篡改有效复现

- 开始时间（UTC）：`2026-09-29T11:26:29+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -m integration tests/test_facts_pipeline_integration.py -k candidate_value_must --tb=short`
- 退出码：`1`

```text
F                                                                        [100%]
================================== FAILURES ===================================
____________ test_candidate_value_must_equal_its_real_source_cell _____________
tests\test_facts_pipeline_integration.py:83: in test_candidate_value_must_equal_its_real_source_cell
    assert report.written == 0
E   assert 1 == 0
E    +  where 1 = CommitReport(written=1, superseded=0, rejected_conflicts=0, duplicates=0, gaps=0, unresolved_cells=0, conflict_details=[], duplicate_details=[]).written
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_facts_pipeline_integration.py::test_candidate_value_must_equal_its_real_source_cell
1 failed, 3 deselected, 1 warning in 0.96s

```

## 当前单元回归

- 开始时间（UTC）：`2026-09-29T11:26:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest --tb=short`
- 退出码：`1`

```text
........................................................................ [  8%]
........................................................................ [ 17%]
......................................................................F. [ 26%]
........................................................................ [ 34%]
........................................................................ [ 43%]
........................................................................ [ 52%]
........................................................................ [ 60%]
.........FFF.FF......................................................... [ 69%]
........F....F.......................................................... [ 78%]
........................................................................ [ 86%]
........................................................................ [ 95%]
.....................................                                    [100%]
================================== FAILURES ===================================
_ TestMonthYearSwallowing.test_month_only_uses_real_month_end_not_thirty_first _
tests\test_facts_extractor.py:302: in test_month_only_uses_real_month_end_not_thirty_first
    from app.facts.calendar import _period_end
E   ImportError: cannot import name '_period_end' from 'app.facts.calendar' (C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\facts\calendar.py)
_______ TestOrdinalIsDocumentScoped.test_ordinals_continue_across_pages _______
tests\test_ingest_pdf_tables.py:101: in test_ordinals_continue_across_pages
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
_____ TestOrdinalIsDocumentScoped.test_page_no_and_extractor_are_recorded _____
tests\test_ingest_pdf_tables.py:108: in test_page_no_and_extractor_are_recorded
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
________ TestOrdinalIsDocumentScoped.test_pages_carry_text_layer_flag _________
tests\test_ingest_pdf_tables.py:121: in test_pages_carry_text_layer_flag
    result = extract_pages(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
_ test_report_currency_preserves_nearer_local_currency_hint[Amounts in US dollars-USD] _
tests\test_ingest_pdf_tables.py:212: in test_report_currency_preserves_nearer_local_currency_hint
    result = extract_pages(b"%PDF-1.7", filename="currency-context.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
_____ test_report_currency_preserves_nearer_local_currency_hint[None-HKD] _____
tests\test_ingest_pdf_tables.py:212: in test_report_currency_preserves_nearer_local_currency_hint
    result = extract_pages(b"%PDF-1.7", filename="currency-context.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
__________ TestWiringInParser.test_pdf_path_inherits_from_page_text ___________
tests\test_ingest_unit_inherit.py:391: in test_pdf_path_inherits_from_page_text
    result = parse_pdf(b"%PDF-1.7", filename="stub.pdf")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\parser.py:232: in parse_pdf
    else extract_pages(data, filename=filename)
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\pdf_tables.py:193: in extract_pages
    table_ordinals=[table.ordinal for table in tables if table.bbox is not None],
                                                         ^^^^^^^^^^
E   AttributeError: 'TableData' object has no attribute 'bbox'
_________ test_dynamic_llm_override_is_applied_before_dependency_init _________
tests\test_lifecycle.py:128: in test_dynamic_llm_override_is_applied_before_dependency_init
    assert captured and captured[0].model == "dynamic-startup-model"
E   AssertionError: assert ([<app.llm.client.LLMClient object at 0x00000261EC7496A0>] and 'gpt-4o-mini' == 'dynamic-startup-model'
E
E     - dynamic-startup-model
E     + gpt-4o-mini)
------------------------------ Captured log call ------------------------------
ERROR    fintrace.config:manager.py:283 config_refresh_rejected
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_facts_extractor.py::TestMonthYearSwallowing::test_month_only_uses_real_month_end_not_thirty_first
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_ordinals_continue_across_pages
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_page_no_and_extractor_are_recorded
FAILED tests/test_ingest_pdf_tables.py::TestOrdinalIsDocumentScoped::test_pages_carry_text_layer_flag
FAILED tests/test_ingest_pdf_tables.py::test_report_currency_preserves_nearer_local_currency_hint[Amounts in US dollars-USD]
FAILED tests/test_ingest_pdf_tables.py::test_report_currency_preserves_nearer_local_currency_hint[None-HKD]
FAILED tests/test_ingest_unit_inherit.py::TestWiringInParser::test_pdf_path_inherits_from_page_text
FAILED tests/test_lifecycle.py::test_dynamic_llm_override_is_applied_before_dependency_init
8 failed, 821 passed, 68 deselected, 1 warning in 53.02s

```

## 来源约束与事实写入回归

- 开始时间（UTC）：`2026-09-29T11:27:36+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -m integration tests/test_facts_committer_integration.py tests/test_facts_pipeline_integration.py --tb=short`
- 退出码：`0`

```text
.........................                                                [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
25 passed, 1 warning in 9.58s

```

## 来源约束迁移隔离验证及开发库升级

- 开始时间（UTC）：`2026-09-29T11:29:01+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' scripts/check_review_migration.py --apply`
- 退出码：`1`

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade eaf5d156c274 -> d9f4c045b163, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
INFO  [alembic.autogenerate.compare.comments] Detected column comment 'blocks.source_table_ordinal'
开发库预检查：{'duplicate_table_ordinals': 0, 'duplicate_block_orders': 0, 'duplicate_intro_chunks': 0, 'invalid_facts': 0}
隔离 schema：完整升级、最后迁移降级、再次升级通过
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py", line 75, in <module>
    raise SystemExit(main())
                     ~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py", line 67, in main
    command.check(config)
    ~~~~~~~~~~~~~^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\alembic\command.py", line 370, in check
    raise util.AutogenerateDiffsDetected(
    ...<3 lines>...
    )
alembic.util.exc.AutogenerateDiffsDetected: New upgrade operations detected: [[('modify_comment', None, 'blocks', 'source_table_ordinal', {'existing_nullable': True, 'existing_type': INTEGER(), 'existing_server_default': False}, None, 'TABLE 块对应的源表序号；不依赖阅读顺序计数推断')]]

```

## 静态检查定位

- 开始时间（UTC）：`2026-09-29T11:29:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`1`

```text
E501 Line too long (126 > 100)
   --> app\config\manager.py:282:101
    |
280 |             return None
281 |
282 |         if self._static_snapshot is not None and _static_settings(effective.model_dump(mode="json")) != self._static_snapshot:
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^
283 |             _logger.error("config_refresh_rejected", extra={"reason": "结构参数变化，需要重启"})
284 |             return None
    |

E501 Line too long (110 > 100)
   --> app\config\manager.py:319:101
    |
318 |     async def _refresh(self, *, with_db: bool, reload_file: bool) -> None:
319 |         base = _anchor_relative_paths(load_config_file(self._config_path)) if reload_file else self._base_file
    |                                                                                                     ^^^^^^^^^^
320 |         overrides = self._overrides
321 |         if with_db:
    |

E501 Line too long (137 > 100)
   --> app\db\models\facts.py:168:101
    |
166 | …s_positive_scale"),
167 | …dence <= 1", name="ck_facts_confidence"),
168 | …numeric, 'Infinity'::numeric, '-Infinity'::numeric)", name="ck_facts_finite_value"),
    |                                                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
169 | …period_start <= period_end AND period_type <> 'point_in_time')", name="ck_facts_period_start"),
170 | …*当前有效**的值（ADR-0021 §3）。
    |

E501 Line too long (148 > 100)
   --> app\db\models\facts.py:169:101
    |
167 | … <= 1", name="ck_facts_confidence"),
168 | …ic, 'Infinity'::numeric, '-Infinity'::numeric)", name="ck_facts_finite_value"),
169 | …d_start <= period_end AND period_type <> 'point_in_time')", name="ck_facts_period_start"),
    |                                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
170 | … 效**的值（ADR-0021 §3）。
171 | …-09-23 F-03）：被更正公告
    |

I001 [*] Import block is un-sorted or un-formatted
  --> app\embed\client.py:21:1
   |
19 |   """
20 |
21 | / from __future__ import annotations
22 | |
23 | | import asyncio
24 | | import math
25 | | import time
26 | | from collections.abc import Mapping, Sequence
27 | | from dataclasses import dataclass
28 | | from typing import TYPE_CHECKING, Any
29 | |
30 | | from app.errors import EmbeddingError, EmbeddingUnavailableError, RateLimitedError
31 | | from app.embed.constants import EMBEDDING_DIM
32 | | from app.observability.logging import get_logger
33 | | from app.observability.redaction import redact_text
34 | | from app.utils.http_pool import SharedHttpClient
   | |________________________________________________^
35 |
36 |   if TYPE_CHECKING:  # pragma: no cover - 仅类型检查期需要
   |
help: Organize imports
   |
29 |
30 + from app.embed.constants import EMBEDDING_DIM
31 | from app.errors import EmbeddingError, EmbeddingUnavailableError, RateLimitedError
   - from app.embed.constants import EMBEDDING_DIM
32 | from app.observability.logging import get_logger
   |

E501 Line too long (102 > 100)
   --> app\embed\client.py:111:101
    |
109 |         return self._model
110 |
111 |     def reconfigure(self, *, model: str, timeout_s: float, batch_size: int, max_retries: int) -> None:
    |                                                                                                     ^^
112 |         self._model = model
113 |         self._timeout_s = timeout_s
    |

E501 Line too long (107 > 100)
   --> app\facts\calculations.py:98:101
    |
 96 |     average_codes = {"average_equity": "total_equity", "average_assets": "total_assets"}
 97 |     direct_names = names - average_codes.keys()
 98 |     target_end = max((fact.period_end for fact in facts if fact.metric_code in direct_names), default=None)
    |                                                                                                     ^^^^^^^
 99 |     inputs: list[FactView] = []
100 |     values: dict[str, Decimal] = {}
    |

I001 [*] Import block is un-sorted or un-formatted
  --> app\facts\committer.py:41:1
   |
39 |   """
40 |
41 | / from __future__ import annotations
42 | |
43 | | import uuid
44 | | from collections.abc import Callable, Sequence
45 | | from dataclasses import dataclass, field
46 | | from decimal import Decimal
47 | |
48 | | from sqlalchemy import Select, select
49 | | from sqlalchemy.dialects.postgresql import insert as pg_insert
50 | | from sqlalchemy.ext.asyncio import AsyncSession
51 | |
52 | | from app.db.models.chunks import Chunk
53 | | from app.db.models.facts import Entity, Fact, FactGap, MetricDict
54 | | from app.db.models.ingest import Table, TableCell
55 | | from app.ingest.normalize import parse_number
56 | | from app.facts.authority import (
57 | |     AUTHORITY_RANK,
58 | |     EXTRACTOR_RANK,
59 | |     FORMAT_RANK,
60 | |     candidate_order_key,
61 | |     candidate_rank,
62 | | )
63 | | from app.facts.models import ExtractionGap, ExtractorKind, FactCandidate, PeriodType, Scope
   | |___________________________________________________________________________________________^
64 |
65 |   # 冲突消解优先级（ARCHITECTURE §5.3）：XBRL / 官方数据 > 审计后报表 > 附注明细 > MD&A。
   |
help: Organize imports
   |
54 | from app.db.models.ingest import Table, TableCell
   - from app.ingest.normalize import parse_number
55 | from app.facts.authority import (
--------------------------------------------------------------------------------
62 | from app.facts.models import ExtractionGap, ExtractorKind, FactCandidate, PeriodType, Scope
63 + from app.ingest.normalize import parse_number
64 |
   |

C408 Unnecessary `dict()` call (rewrite as a literal)
   --> app\facts\committer.py:106:13
    |
104 |       for metric in all_metrics():
105 |           rows.append(
106 | /             dict(
107 | |                 code=metric.code,
108 | |                 name_cn=metric.name_cn,
109 | |                 name_en=metric.name_en,
110 | |                 statement=metric.statement.value,
111 | |                 period_type=metric.period_type.value,
112 | |                 aliases=list(metric.aliases),
113 | |                 is_computed=metric.is_computed,
114 | |                 calc_formula=metric.calc_formula,
115 | |             )
    | |_____________^
116 |           )
117 |       result = await session.execute(pg_insert(MetricDict).values(rows).on_conflict_do_nothing(
    |
help: Rewrite as a literal

E501 Line too long (106 > 100)
   --> app\facts\committer.py:432:101
    |
430 |     await session.flush()
431 |     # 同主体的事实与缺口裁决串行，防止并发先查后写撞唯一索引或重复记缺口。
432 |     await session.execute(select(Entity.entity_id).where(Entity.entity_id == entity_id).with_for_update())
    |                                                                                                     ^^^^^^
433 |     existing = {
434 |         tuple(row)
    |

I001 [*] Import block is un-sorted or un-formatted
  --> app\facts\extractor.py:55:1
   |
53 |   """
54 |
55 | / from __future__ import annotations
56 | |
57 | | import re
58 | | from collections.abc import Iterable
59 | | from dataclasses import dataclass
60 | | from decimal import Decimal
61 | |
62 | | from app.facts.authority import table_authority
63 | | from app.ingest.periods import PRECISION_EXACT, ColumnPeriod, detect_period_columns
64 | | from app.facts.metric_dict import MetricDef, match_metric, normalize_label
65 | | from app.facts.models import (
66 | |     ExtractionGap,
67 | |     FactCandidate,
68 | |     PeriodPrecision,
69 | |     Scope,
70 | |     UnitSource,
71 | |     default_period_type,
72 | | )
73 | | from app.facts.pdf_guard import canonical_label, pdf_row_error
74 | | from app.ingest.models import BlockData, BlockKind, Extractor, TableData
75 | | from app.ingest.normalize import is_blank, parse_number
   | |_______________________________________________________^
76 |
77 |   # TableData.unit_source 的字面量 → 领域枚举。只认这两个值，别的（含未来的新
   |
help: Organize imports
   |
62 | from app.facts.authority import table_authority
   - from app.ingest.periods import PRECISION_EXACT, ColumnPeriod, detect_period_columns
63 | from app.facts.metric_dict import MetricDef, match_metric, normalize_label
--------------------------------------------------------------------------------
74 | from app.ingest.normalize import is_blank, parse_number
75 + from app.ingest.periods import PRECISION_EXACT, ColumnPeriod, detect_period_columns
76 |
   |

E501 Line too long (113 > 100)
   --> app\facts\extractor.py:285:101
    |
283 |     for block in blocks:
284 |         if block.block_type is BlockKind.TABLE:
285 |             ordinal = block.source_table_ordinal if block.source_table_ordinal is not None else table_block_index
    |                                                                                                     ^^^^^^^^^^^^^
286 |             table_block_index += 1
287 |             if ordinal not in by_ordinal or ordinal in resolved:
    |

I001 [*] Import block is un-sorted or un-formatted
  --> app\facts\llm_extractor.py:3:1
   |
 1 |   """通道 B：模型只能建议指标与原表坐标，事实值从原格读取。"""
 2 |
 3 | / from __future__ import annotations
 4 | |
 5 | | import json
 6 | | from decimal import Decimal
 7 | |
 8 | | from pydantic import BaseModel, ConfigDict, Field
 9 | |
10 | | from app.facts.authority import table_authority
11 | | from app.ingest.periods import detect_period_columns
12 | | from app.facts.metric_dict import all_metrics, by_code, match_metric
13 | | from app.facts.models import (
14 | |     ExtractionGap,
15 | |     ExtractorKind,
16 | |     FactCandidate,
17 | |     PeriodPrecision,
18 | |     Scope,
19 | |     UnitSource,
20 | | )
21 | | from app.facts.pdf_guard import pdf_row_error
22 | | from app.ingest.models import Extractor, TableData
23 | | from app.ingest.normalize import parse_number
24 | | from app.llm.client import LLMClient
   | |____________________________________^
help: Organize imports
   |
10 | from app.facts.authority import table_authority
   - from app.ingest.periods import detect_period_columns
11 | from app.facts.metric_dict import all_metrics, by_code, match_metric
--------------------------------------------------------------------------------
22 | from app.ingest.normalize import parse_number
23 + from app.ingest.periods import detect_period_columns
24 | from app.llm.client import LLMClient
   |

I001 [*] Import block is un-sorted or un-formatted
  --> app\ingest\continuations.py:3:1
   |
 1 |   """保守合并 PDF 续表：页连续、同来源、位置/期间/列对齐均满足才合并。"""
 2 |
 3 | / from __future__ import annotations
 4 | |
 5 | | from copy import deepcopy
 6 | |
 7 | | from app.ingest.periods import detect_period_columns
 8 | | from app.ingest.models import BBox, ParseResult, StatementKind, TableData
 9 | | from app.ingest.pdf_context import column_edges
10 | | from app.ingest.quality import compute_quality
   | |______________________________________________^
help: Organize imports
   |
6  |
   - from app.ingest.periods import detect_period_columns
7  | from app.ingest.models import BBox, ParseResult, StatementKind, TableData
8  | from app.ingest.pdf_context import column_edges
9  + from app.ingest.periods import detect_period_columns
10 | from app.ingest.quality import compute_quality
   |

E501 Line too long (107 > 100)
   --> app\ingest\parser.py:191:101
    |
189 |     for block in blocks:
190 |         if block.block_type.value == "table":
191 |             ordinal = block.source_table_ordinal if block.source_table_ordinal is not None else table_index
    |                                                                                                     ^^^^^^^
192 |             context_table = by_ordinal.get(ordinal)
193 |             if context_table is not None and nearby_title:
    |

E501 Line too long (103 > 100)
   --> app\ingest\pdf_tables.py:193:101
    |
191 |                     page_no=page_no,
192 |                     page_height=float(page.rect.height),
193 |                     table_ordinals=[table.ordinal for table in tables if table.table_bbox is not None],
    |                                                                                                     ^^^
194 |                 )
195 |             for block in page_blocks:
    |

E501 Line too long (111 > 100)
   --> app\ingest\periods.py:323:101
    |
321 |             except (ValueError, OverflowError):
322 |                 table.invalid_period_columns.add(col)
323 |                 _logger.warning("invalid_period_header", extra={"table_ordinal": table.ordinal, "column": col})
    |                                                                                                     ^^^^^^^^^^^
324 |         return labeled_periods
325 |     for row in table.grid[:_MAX_HEADER_SCAN_ROWS]:
    |

E501 Line too long (107 > 100)
   --> app\ingest\periods.py:377:101
    |
375 |         except (ValueError, OverflowError):
376 |             table.invalid_period_columns.add(col)
377 |             _logger.warning("invalid_period_header", extra={"table_ordinal": table.ordinal, "column": col})
    |                                                                                                     ^^^^^^^
378 |     return periods
    |

E501 Line too long (113 > 100)
  --> app\ingest\unit_inherit.py:79:101
   |
77 |             # 取不到说明那张表被 MIN_ROWS/MIN_COLS 过滤掉了：它不是声明来源，
78 |             # 也**不重置** current（它只是没内容，不是"单位声明到此结束"）。
79 |             ordinal = block.source_table_ordinal if block.source_table_ordinal is not None else table_block_index
   |                                                                                                     ^^^^^^^^^^^^^
80 |             table = by_ordinal.get(ordinal)
81 |             table_block_index += 1
   |

F401 [*] `app.db.session.get_engine_or_none` imported but unused
  --> app\main.py:52:44
   |
50 | )
51 | from app.config.settings import EnvSettings
52 | from app.db.session import dispose_engine, get_engine_or_none, init_engine
   |                                            ^^^^^^^^^^^^^^^^^^
53 | from app.embed.client import (
54 |     EmbeddingClient,
   |
help: Remove unused import: `app.db.session.get_engine_or_none`
   |
51 | from app.config.settings import EnvSettings
   - from app.db.session import dispose_engine, get_engine_or_none, init_engine
52 + from app.db.session import dispose_engine, init_engine
53 | from app.embed.client import (
   |

E501 Line too long (125 > 100)
   --> app\observability\redaction.py:247:101
    |
245 |             if is_sensitive_key(key_str) and not isinstance(item, Mapping):
246 |                 # 敏感键 + 叶子值 → 整值替换
247 |                 result[key_str] = ([REDACTED for _ in item] if isinstance(item, (list, tuple, set, frozenset)) else REDACTED)
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^
248 |             else:
249 |                 # 其余情况一律递归：
    |

E501 Line too long (105 > 100)
  --> app\rerank\client.py:88:101
   |
86 |         return self._model
87 |
88 |     def reconfigure(self, *, model: str, timeout_s: float, max_documents: int, max_retries: int) -> None:
   |                                                                                                     ^^^^^
89 |         self._model = model
90 |         self._timeout_s = timeout_s
   |

E501 Line too long (104 > 100)
   --> tests\test_facts_committer_integration.py:115:101
    |
115 | async def _seed(session, values=("4424900", "4424900")) -> tuple[uuid.UUID, uuid.UUID, list[TableCell]]:
    |                                                                                                     ^^^^
116 |     """metric_dict + entity + document + table + 两个 table_cells。"""
117 |     await seed_metric_dict(session)
    |

E501 Line too long (136 > 100)
   --> tests\test_facts_committer_integration.py:129:101
    |
127 | …
128 | …=True):
129 | …w_idx=row_idx, col_idx=1, raw_text=value, norm_text=value, value_num=Decimal(value))
    |                                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
130 | …
131 | …
    |

E501 Line too long (121 > 100)
   --> tests\test_facts_committer_integration.py:271:101
    |
269 |         entity_id, doc_id, cells = await _seed(session)
270 |         table_id = cells[0].table_id
271 |         session.add(TableCell(table_id=table_id, row_idx=4, col_idx=1, raw_text="4424900", value_num=Decimal("4424900")))
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^
272 |         await session.flush()
273 |         report = await commit_facts(
    |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_facts_extractor.py:27:1
   |
25 |   """
26 |
27 | / from __future__ import annotations
28 | |
29 | | import logging
30 | | from datetime import date
31 | | from decimal import Decimal
32 | |
33 | | import pytest
34 | |
35 | | from app.ingest.periods import _month_day_of, detect_period_columns
36 | | from app.facts.extractor import extract_facts, extract_table, resolve_scopes
37 | | from app.facts.metric_dict import all_metrics, match_metric, normalize_label
38 | | from app.facts.models import PeriodPrecision, PeriodType, Scope, UnitSource
39 | | from app.ingest.models import BlockData, BlockKind, StatementKind, TableData
40 | | from app.ingest.parser import parse_html_filing
   | |_______________________________________________^
help: Organize imports
   |
34 |
   - from app.ingest.periods import _month_day_of, detect_period_columns
35 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes
--------------------------------------------------------------------------------
39 | from app.ingest.parser import parse_html_filing
40 + from app.ingest.periods import _month_day_of, detect_period_columns
41 |
   |

E501 Line too long (106 > 100)
  --> tests\test_facts_pipeline_integration.py:82:101
   |
80 |     assert assets.value is not None
81 |     forged = replace(assets, value=assets.value + 1)
82 |     report = await commit_facts(session, entity_id=entity.entity_id, document_id=doc, candidates=[forged])
   |                                                                                                     ^^^^^^
83 |     assert report.written == 0
84 |     assert report.gaps == 1
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_review_regressions.py:3:1
   |
 1 |   """全量审查发现的失败样例；真实报表值与最小边界机制分别验证。"""
 2 |
 3 | / from dataclasses import replace
 4 | | from datetime import date
 5 | | from decimal import Decimal
 6 | |
 7 | | import pytest
 8 | |
 9 | | from app.config.manager import ConfigManager
10 | | from app.config.store import DynamicConfigUnavailableError
11 | | from app.embed.client import EmbeddingClient
12 | | from app.errors import EmbeddingError, RerankError
13 | | from app.facts.calculations import calculate_metric
14 | | from app.facts.extractor import _prefer_own_total_rows
15 | | from app.facts.metric_dict import by_code
16 | | from app.facts.models import FactCandidate, PeriodType, Scope
17 | | from app.ingest.html_pass import extract_tables_and_blocks
18 | | from app.ingest.models import BlockKind, StatementKind, TableData
19 | | from app.facts.calendar import detect_period_columns
20 | | from app.ingest.parser import parse_html_filing
21 | | from app.rerank.client import RerankClient
22 | | from tests.conftest import make_config_file, make_env
23 | | from tests.test_facts_calculations import fact
   | |______________________________________________^
help: Organize imports
   |
13 | from app.facts.calculations import calculate_metric
14 + from app.facts.calendar import detect_period_columns
15 | from app.facts.extractor import _prefer_own_total_rows
--------------------------------------------------------------------------------
19 | from app.ingest.models import BlockKind, StatementKind, TableData
   - from app.facts.calendar import detect_period_columns
20 | from app.ingest.parser import parse_html_filing
   |

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:13:1
   |
11 | sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | from alembic import command
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:14:1
   |
13 | from alembic import command
14 | from alembic.config import Config
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
15 | from sqlalchemy import create_engine, text
16 | from sqlalchemy.engine import make_url
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:15:1
   |
13 | from alembic import command
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
16 | from sqlalchemy.engine import make_url
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:16:1
   |
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
16 | from sqlalchemy.engine import make_url
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
17 |
18 | from app.config.settings import EnvSettings
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:18:1
   |
16 | from sqlalchemy.engine import make_url
17 |
18 | from app.config.settings import EnvSettings
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
19 |
20 | QUERIES = {
   |
help: Move module level imports to top of file

E501 Line too long (139 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:21:101
   |
20 | …
21 | … (SELECT doc_id, ordinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
   |                                                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
22 | …SELECT doc_id, order_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …SELECT table_id FROM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
   |

E501 Line too long (145 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:22:101
   |
20 | …
21 | …ELECT doc_id, ordinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
22 | …ECT doc_id, order_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
   |                                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
23 | …ECT table_id FROM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
24 | …cale <= 0 OR confidence < 0 OR confidence > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_st…
   |

E501 Line too long (175 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:23:101
   |
21 | …rdinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
22 | …er_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …OM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
   |                               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
24 | …nfidence < 0 OR confidence > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_start IS NOT NULL…
25 | …
   |

E501 Line too long (272 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:24:101
   |
22 | …UP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …pe = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
24 | …ce > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_start IS NOT NULL AND (period_start > period_end OR period_type = 'point_in_time'))",
   |       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
25 | …
   |

E501 Line too long (115 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\precommit_backend.py:11:101
   |
10 | COMMANDS = {
11 |     "lint": ["-m", "ruff", "check", "--fix", "--exit-non-zero-on-fix", "app", "tests", "migrations", "../scripts"],
   |                                                                                                     ^^^^^^^^^^^^^^^
12 |     "format": ["-m", "ruff", "format", "app", "tests", "migrations", "../scripts"],
13 |     "test": ["-m", "pytest", "-q", "-x", "--no-header", "-m", "not integration"],
   |

Found 38 errors.
[*] 8 fixable with the `--fix` option (1 hidden fix can be enabled with the `--unsafe-fixes` option).

```

迁移探针修正：首次运行因 search_path 回退到 public.alembic_version，仅验证了最后一笔迁移往返，不能称为空 schema 全链验证。所有操作在事务中回滚；开发库升级也因列注释不一致回滚。现已显式指定隔离 version_table_schema 并核对隔离 documents 表，补齐列注释后重跑。

## 真正隔离的迁移全链验证及升级

- 开始时间（UTC）：`2026-09-29T11:29:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' scripts/check_review_migration.py --apply`
- 退出码：`0`

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade eaf5d156c274 -> d9f4c045b163, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
开发库预检查：{'duplicate_table_ordinals': 0, 'duplicate_block_orders': 0, 'duplicate_intro_chunks': 0, 'invalid_facts': 0}
隔离 schema：完整升级、最后迁移降级、再次升级通过
No new upgrade operations detected.
开发库：升级与模型一致性检查通过

```

## 格式化本轮改动

- 开始时间（UTC）：`2026-09-29T11:29:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m ruff format app tests migrations ../scripts`
- 退出码：`0`

```text
24 files reformatted, 174 files left unchanged

```

## 自动整理导入

- 开始时间（UTC）：`2026-09-29T11:29:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m ruff check --fix app tests migrations ../scripts`
- 退出码：`1`

```text
E501 Line too long (102 > 100)
   --> app\db\models\facts.py:173:101
    |
171 |         ),
172 |         sa.CheckConstraint(
173 |             "period_start IS NULL OR (period_start <= period_end AND period_type <> 'point_in_time')",
    |                                                                                                     ^^
174 |             name="ck_facts_period_start",
175 |         ),
    |

C408 Unnecessary `dict()` call (rewrite as a literal)
   --> app\facts\committer.py:106:13
    |
104 |       for metric in all_metrics():
105 |           rows.append(
106 | /             dict(
107 | |                 code=metric.code,
108 | |                 name_cn=metric.name_cn,
109 | |                 name_en=metric.name_en,
110 | |                 statement=metric.statement.value,
111 | |                 period_type=metric.period_type.value,
112 | |                 aliases=list(metric.aliases),
113 | |                 is_computed=metric.is_computed,
114 | |                 calc_formula=metric.calc_formula,
115 | |             )
    | |_____________^
116 |           )
117 |       result = await session.execute(
    |
help: Rewrite as a literal

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:13:1
   |
11 | sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | from alembic import command
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:14:1
   |
13 | from alembic import command
14 | from alembic.config import Config
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
15 | from sqlalchemy import create_engine, text
16 | from sqlalchemy.engine import make_url
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:15:1
   |
13 | from alembic import command
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
16 | from sqlalchemy.engine import make_url
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:16:1
   |
14 | from alembic.config import Config
15 | from sqlalchemy import create_engine, text
16 | from sqlalchemy.engine import make_url
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
17 |
18 | from app.config.settings import EnvSettings
   |
help: Move module level imports to top of file

E402 Module level import not at top of file
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:18:1
   |
16 | from sqlalchemy.engine import make_url
17 |
18 | from app.config.settings import EnvSettings
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
19 |
20 | QUERIES = {
   |
help: Move module level imports to top of file

E501 Line too long (139 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:21:101
   |
20 | …
21 | … (SELECT doc_id, ordinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
   |                                                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
22 | …SELECT doc_id, order_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …SELECT table_id FROM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
   |

E501 Line too long (145 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:22:101
   |
20 | …
21 | …ELECT doc_id, ordinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
22 | …ECT doc_id, order_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
   |                                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
23 | …ECT table_id FROM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
24 | …cale <= 0 OR confidence < 0 OR confidence > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_st…
   |

E501 Line too long (175 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:23:101
   |
21 | …rdinal FROM tables GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
22 | …er_index FROM blocks GROUP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …OM chunks WHERE chunk_type = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
   |                               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
24 | …nfidence < 0 OR confidence > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_start IS NOT NULL…
25 | …
   |

E501 Line too long (272 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\check_review_migration.py:24:101
   |
22 | …UP BY doc_id, order_index HAVING count(*) > 1) q",
23 | …pe = 'intro' AND table_id IS NOT NULL GROUP BY table_id HAVING count(*) > 1) q",
24 | …ce > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR (period_start IS NOT NULL AND (period_start > period_end OR period_type = 'point_in_time'))",
   |       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
25 | …
   |

Found 19 errors (8 fixed, 11 remaining).
No fixes available (1 hidden fix can be enabled with the `--unsafe-fixes` option).

```

## 当前类型检查

- 开始时间（UTC）：`2026-09-29T11:30:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m mypy`
- 退出码：`0`

```text
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:176: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 151 source files

```

## 当前全量单元测试

- 开始时间（UTC）：`2026-09-29T11:30:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest --tb=short`
- 退出码：`0`

```text
........................................................................ [  8%]
........................................................................ [ 17%]
........................................................................ [ 26%]
........................................................................ [ 34%]
........................................................................ [ 43%]
........................................................................ [ 52%]
........................................................................ [ 60%]
........................................................................ [ 69%]
........................................................................ [ 78%]
........................................................................ [ 86%]
........................................................................ [ 95%]
.....................................                                    [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
829 passed, 68 deselected, 1 warning in 65.98s (0:01:05)

```

## 生命周期来源安全回归

- 开始时间（UTC）：`2026-09-29T12:40:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest tests/test_lifecycle.py tests/test_health.py tests/test_review_regressions.py tests/test_redaction.py tests/test_envelope.py --tb=short`
- 退出码：`0`

```text
........................................................................ [ 59%]
..................................................                       [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
122 passed, 1 warning in 7.10s

```

## 全量 Python 范围 Ruff（修复前，预期失败）

- 开始时间（UTC）：`2026-09-29T12:42:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m ruff check backend/app backend/tests backend/migrations scripts`
- 退出码：`1`

```text
I001 [*] Import block is un-sorted or un-formatted
   --> backend\tests\test_review_regressions.py:171:5
    |
170 |   def test_console_logging_redacts_keyed_secrets():
171 | /     import logging
172 | |     from app.observability.logging import ConsoleFormatter
    | |__________________________________________________________^
173 |
174 |       record = logging.makeLogRecord({"msg": "configuration", "password": "plain-password-value"})
    |
help: Organize imports
    |
171 |     import logging
172 +
173 |     from app.observability.logging import ConsoleFormatter
    |

I001 [*] Import block is un-sorted or un-formatted
   --> backend\tests\test_review_regressions.py:188:5
    |
187 |   async def test_http_exception_keeps_authentication_headers():
188 | /     from starlette.exceptions import HTTPException
189 | |     from starlette.requests import Request
190 | |     from app.api.middleware.errors import handle_http_exception
    | |_______________________________________________________________^
191 |
192 |       response = await handle_http_exception(
    |
help: Organize imports
    |
189 |     from starlette.requests import Request
190 +
191 |     from app.api.middleware.errors import handle_http_exception
    |

BLE001 Do not catch blind exception: `Exception`
  --> scripts\check_embedding.py:97:12
   |
95 |     try:
96 |         response = httpx.get(f"{base_url}/models", headers=headers, timeout=20)
97 |     except Exception as exc:
   |            ^^^^^^^^^
98 |         check("模型列表请求可达", False, f"{type(exc).__name__}: {exc}")
99 |         return
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\check_embedding.py:131:12
    |
129 |     try:
130 |         result = asyncio.run(client.embed_texts(texts))
131 |     except Exception as exc:
    |            ^^^^^^^^^
132 |         check("批量编码请求成功", False, f"{type(exc).__name__}: {exc}")
133 |         return
    |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\check_embedding.py:187:12
    |
185 |     try:
186 |         dsn = EnvSettings().database_url
187 |     except Exception as exc:
    |            ^^^^^^^^^
188 |         check("读取 FINTRACE_DATABASE_URL", False, f"{type(exc).__name__}: {exc}")
189 |         return
    |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\check_llm.py:40:5
   |
39 |   def main() -> int:
40 | /     import httpx
41 | |
42 | |     from app.config.settings import EnvSettings
   | |_______________________________________________^
43 |
44 |       settings = EnvSettings()
   |
help: Organize imports
   |
40 |     import httpx
   -
41 |     from app.config.settings import EnvSettings
   |

BLE001 Do not catch blind exception: `Exception`
  --> scripts\check_llm.py:67:12
   |
65 |     try:
66 |         resp = httpx.get(f"{settings.llm_base_url}/models", headers=headers, timeout=20)
67 |     except Exception as exc:
   |            ^^^^^^^^^
68 |         check("模型列表请求可达", False, f"{type(exc).__name__}: {exc}")
69 |         return _report()
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\check_llm.py:102:12
    |
100 |             timeout=60,
101 |         )
102 |     except Exception as exc:
    |            ^^^^^^^^^
103 |         check("补全请求可达", False, f"{type(exc).__name__}: {exc}")
104 |         return _report()
    |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\check_review_migration.py:18:46
   |
16 | sys.path.insert(0, str(ROOT / "backend"))
17 |
18 | from app.config.settings import EnvSettings  # noqa: E402
   |                                              ^^^^^^^^^^^^
19 |
20 | QUERIES = {
   |
help: Remove unused `noqa` directive
   |
17 |
   - from app.config.settings import EnvSettings  # noqa: E402
18 + from app.config.settings import EnvSettings
19 |
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_compare_extractors.py:168:12
    |
166 |                     _record(stats, table.extract())
167 |                 stats.tables += len(finder.tables)
168 |     except Exception as exc:
    |            ^^^^^^^^^
169 |         stats.error = f"{type(exc).__name__}: {str(exc)[:120]}"
170 |     stats.elapsed_s = time.perf_counter() - started
    |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_compare_extractors.py:287:12
    |
285 |     try:
286 |         parser.feed(raw)
287 |     except Exception as exc:
    |            ^^^^^^^^^
288 |         stats.error = f"{type(exc).__name__}: {str(exc)[:120]}"
289 |     for rows in parser.tables:
    |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_fetch_samples.py:113:12
    |
111 |             "url": sample.url,
112 |         }
113 |     except Exception as exc:
    |            ^^^^^^^^^
114 |         return {
115 |             "key": sample.key,
    |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_ingest_probe.py:106:12
    |
104 |     try:
105 |         result = parse_document(data, filename=filename)
106 |     except Exception as exc:  # 探针的目的就是暴露"跑不起来"，不能吞
    |            ^^^^^^^^^
107 |         report.error = f"{type(exc).__name__}: {exc}"
108 |         if track_memory:
    |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p1_pdf_truncation_eval.py:43:61
   |
41 | sys.path.insert(0, str(BACKEND))
42 |
43 | from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
   |                                                             ^^^^^^^^^^^^
44 |
45 | MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")
   |
help: Remove unused `noqa` directive
   |
42 |
   - from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
43 + from app.ingest.parser import parse_html_filing, parse_pdf
44 |
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_probe_tables.py:213:20
    |
211 |             try:
212 |                 pages, convert_s = html_to_pdf(src, pdf_path)
213 |             except Exception as exc:
    |                    ^^^^^^^^^
214 |                 print(f"  [转换失败] {type(exc).__name__}: {str(exc)[:160]}")
215 |                 continue
    |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p1_probe_tables.py:221:16
    |
219 |         try:
220 |             result = probe_pdf(pdf_path, key)
221 |         except Exception as exc:
    |                ^^^^^^^^^
222 |             print(f"  [解析失败] {type(exc).__name__}: {str(exc)[:160]}")
223 |             continue
    |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p1_unit_inherit_probe.py:38:42
   |
36 | sys.path.insert(0, str(BACKEND))
37 |
38 | from app.ingest.models import BlockKind  # noqa: E402
   |                                          ^^^^^^^^^^^^
39 | from app.ingest.normalize import (  # noqa: E402
40 |     _UNIT_PATTERNS,
   |
help: Remove unused `noqa` directive
   |
37 |
   - from app.ingest.models import BlockKind  # noqa: E402
38 + from app.ingest.models import BlockKind
39 | from app.ingest.normalize import (  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p1_unit_inherit_probe.py:39:37
   |
38 | from app.ingest.models import BlockKind  # noqa: E402
39 | from app.ingest.normalize import (  # noqa: E402
   |                                     ^^^^^^^^^^^^
40 |     _UNIT_PATTERNS,
41 |     detect_unit_scale,
   |
help: Remove unused `noqa` directive
   |
38 | from app.ingest.models import BlockKind  # noqa: E402
   - from app.ingest.normalize import (  # noqa: E402
39 + from app.ingest.normalize import (
40 |     _UNIT_PATTERNS,
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p1_unit_inherit_probe.py:44:50
   |
42 |     normalize_text,
43 | )
44 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
45 |
46 | MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")
   |
help: Remove unused `noqa` directive
   |
43 | )
   - from app.ingest.parser import parse_html_filing  # noqa: E402
44 + from app.ingest.parser import parse_html_filing
45 |
   |

FURB167 [*] Use of regular expression alias `re.I`
  --> scripts\p1_unit_inherit_probe.py:47:77
   |
46 | MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")
47 | _GUIDE_RE = re.compile(r"(?:\bin|\bdollars\s+in|\bper|\busd|\brmb|\$)\s*$", re.I)
   |                                                                             ^^^^
help: Replace with `re.IGNORECASE`
   |
46 | MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")
   - _GUIDE_RE = re.compile(r"(?:\bin|\bdollars\s+in|\bper|\busd|\brmb|\$)\s*$", re.I)
47 + _GUIDE_RE = re.compile(r"(?:\bin|\bdollars\s+in|\bper|\busd|\brmb|\$)\s*$", re.IGNORECASE)
48 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p1_unit_inherit_verify.py:22:50
   |
20 | sys.path.insert(0, str(BACKEND))
21 |
22 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
23 |
24 | MAJOR = ("balance_sheet", "income_statement", "cash_flow")
   |
help: Remove unused `noqa` directive
   |
21 |
   - from app.ingest.parser import parse_html_filing  # noqa: E402
22 + from app.ingest.parser import parse_html_filing
23 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_conflict_probe.py:29:48
   |
27 | sys.path.insert(0, str(BACKEND))
28 |
29 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
30 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
28 |
   - from app.facts.extractor import extract_facts  # noqa: E402
29 + from app.facts.extractor import extract_facts
30 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_conflict_probe.py:30:50
   |
29 | from app.facts.extractor import extract_facts  # noqa: E402
30 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
31 |
32 | # 2026-09-22 e2e 实测点名的四个指标（A 类冲突）。
   |
help: Remove unused `noqa` directive
   |
29 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
30 + from app.ingest.parser import parse_html_filing
31 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_fixture_capture.py:14:44
   |
12 | sys.path.insert(0, str(ROOT / "backend"))
13 |
14 | from app.facts.a_share import SINA_FIELDS  # noqa: E402
   |                                            ^^^^^^^^^^^^
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
13 |
   - from app.facts.a_share import SINA_FIELDS  # noqa: E402
14 + from app.facts.a_share import SINA_FIELDS
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_fixture_capture.py:15:42
   |
14 | from app.facts.a_share import SINA_FIELDS  # noqa: E402
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
16 |
17 | SAMPLES = {
   |
help: Remove unused `noqa` directive
   |
14 | from app.facts.a_share import SINA_FIELDS  # noqa: E402
   - from app.ingest.parser import parse_pdf  # noqa: E402
15 + from app.ingest.parser import parse_pdf
16 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_mismatch_audit.py:21:48
   |
19 | sys.path.insert(0, str(BACKEND))
20 |
21 | from app.ingest.normalize import parse_number  # noqa: E402
   |                                                ^^^^^^^^^^^^
22 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
20 |
   - from app.ingest.normalize import parse_number  # noqa: E402
21 + from app.ingest.normalize import parse_number
22 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_mismatch_audit.py:22:42
   |
21 | from app.ingest.normalize import parse_number  # noqa: E402
22 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
21 | from app.ingest.normalize import parse_number  # noqa: E402
   - from app.ingest.parser import parse_pdf  # noqa: E402
22 + from app.ingest.parser import parse_pdf
23 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_a_share_pdf_e2e.py:29:1
   |
27 |   sys.path.insert(0, str(BACKEND))
28 |
29 | / from app.chunking.tables import ChunkType  # noqa: E402
30 | | from app.config.settings import EnvSettings  # noqa: E402
31 | | from app.db.models.chunks import Chunk  # noqa: E402
32 | | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
33 | | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
34 | | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
35 | | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | | from app.facts.extractor import extract_facts  # noqa: E402
37 | | from app.facts.metric_dict import by_code  # noqa: E402
38 | | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
39 | | from app.facts.query import query_facts  # noqa: E402
40 | | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
41 | | from app.ingest.header import header_path_levels  # noqa: E402
42 | | from app.ingest.models import ParseResult, TableData  # noqa: E402
43 | | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
44 | | from app.ingest.parser import parse_pdf  # noqa: E402
45 | | from app.ingest.store import StoreOutcome, store_document  # noqa: E402
   | |_________________________________________________________^
46 |
47 |   SAMPLES = {
   |
help: Organize imports
   |
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
   - from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   - from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
34 + from app.db.session import (  # noqa: E402
35 +     dispose_engine,
36 +     get_session_factory,
37 +     init_engine,
38 + )
39 + from app.facts.committer import (  # noqa: E402
40 +     commit_facts,
41 +     record_extraction_gaps,
42 +     seed_metric_dict,
43 + )
44 | from app.facts.extractor import extract_facts  # noqa: E402
45 | from app.facts.metric_dict import by_code  # noqa: E402
   - from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
46 + from app.facts.models import (  # noqa: E402
47 +     Agreement,
48 +     FactCandidate,
49 +     PeriodPrecision,
50 +     Scope,
51 + )
52 | from app.facts.query import query_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:29:44
   |
27 | sys.path.insert(0, str(BACKEND))
28 |
29 | from app.chunking.tables import ChunkType  # noqa: E402
   |                                            ^^^^^^^^^^^^
30 | from app.config.settings import EnvSettings  # noqa: E402
31 | from app.db.models.chunks import Chunk  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
28 |
   - from app.chunking.tables import ChunkType  # noqa: E402
29 + from app.chunking.tables import ChunkType
30 | from app.config.settings import EnvSettings  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:30:46
   |
29 | from app.chunking.tables import ChunkType  # noqa: E402
30 | from app.config.settings import EnvSettings  # noqa: E402
   |                                              ^^^^^^^^^^^^
31 | from app.db.models.chunks import Chunk  # noqa: E402
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
29 | from app.chunking.tables import ChunkType  # noqa: E402
   - from app.config.settings import EnvSettings  # noqa: E402
30 + from app.config.settings import EnvSettings
31 | from app.db.models.chunks import Chunk  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:31:41
   |
29 | from app.chunking.tables import ChunkType  # noqa: E402
30 | from app.config.settings import EnvSettings  # noqa: E402
31 | from app.db.models.chunks import Chunk  # noqa: E402
   |                                         ^^^^^^^^^^^^
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
30 | from app.config.settings import EnvSettings  # noqa: E402
   - from app.db.models.chunks import Chunk  # noqa: E402
31 + from app.db.models.chunks import Chunk
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:32:68
   |
30 | from app.config.settings import EnvSettings  # noqa: E402
31 | from app.db.models.chunks import Chunk  # noqa: E402
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
   |                                                                    ^^^^^^^^^^^^
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
31 | from app.db.models.chunks import Chunk  # noqa: E402
   - from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
32 + from app.db.models.facts import Entity, Fact, FactGap, MetricDict
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:33:75
   |
31 | from app.db.models.chunks import Chunk  # noqa: E402
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
   |                                                                           ^^^^^^^^^^^^
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
   - from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
33 + from app.db.models.ingest import Block, Document, Page, Table, TableCell
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:34:78
   |
32 | from app.db.models.facts import Entity, Fact, FactGap, MetricDict  # noqa: E402
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |                                                                              ^^^^^^^^^^^^
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | from app.facts.extractor import extract_facts  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
   - from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
34 + from app.db.session import dispose_engine, get_session_factory, init_engine
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:35:89
   |
33 | from app.db.models.ingest import Block, Document, Page, Table, TableCell  # noqa: E402
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   |                                                                                         ^^^^^^^^^^^^
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.metric_dict import by_code  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   - from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
35 + from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict
36 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:36:48
   |
34 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
37 | from app.facts.metric_dict import by_code  # noqa: E402
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   - from app.facts.extractor import extract_facts  # noqa: E402
36 + from app.facts.extractor import extract_facts
37 | from app.facts.metric_dict import by_code  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:37:44
   |
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.metric_dict import by_code  # noqa: E402
   |                                            ^^^^^^^^^^^^
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
39 | from app.facts.query import query_facts  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
36 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.facts.metric_dict import by_code  # noqa: E402
37 + from app.facts.metric_dict import by_code
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:38:80
   |
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.metric_dict import by_code  # noqa: E402
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
   |                                                                                ^^^^^^^^^^^^
39 | from app.facts.query import query_facts  # noqa: E402
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
37 | from app.facts.metric_dict import by_code  # noqa: E402
   - from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
38 + from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope
39 | from app.facts.query import query_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:39:42
   |
37 | from app.facts.metric_dict import by_code  # noqa: E402
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
39 | from app.facts.query import query_facts  # noqa: E402
   |                                          ^^^^^^^^^^^^
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
41 | from app.ingest.header import header_path_levels  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
   - from app.facts.query import query_facts  # noqa: E402
39 + from app.facts.query import query_facts
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:40:75
   |
38 | from app.facts.models import Agreement, FactCandidate, PeriodPrecision, Scope  # noqa: E402
39 | from app.facts.query import query_facts  # noqa: E402
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
   |                                                                           ^^^^^^^^^^^^
41 | from app.ingest.header import header_path_levels  # noqa: E402
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
39 | from app.facts.query import query_facts  # noqa: E402
   - from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
40 + from app.facts.validation import OfficialObservation, validate_candidate
41 | from app.ingest.header import header_path_levels  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:41:51
   |
39 | from app.facts.query import query_facts  # noqa: E402
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
41 | from app.ingest.header import header_path_levels  # noqa: E402
   |                                                   ^^^^^^^^^^^^
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
   - from app.ingest.header import header_path_levels  # noqa: E402
41 + from app.ingest.header import header_path_levels
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:42:55
   |
40 | from app.facts.validation import OfficialObservation, validate_candidate  # noqa: E402
41 | from app.ingest.header import header_path_levels  # noqa: E402
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
   |                                                       ^^^^^^^^^^^^
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
44 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
41 | from app.ingest.header import header_path_levels  # noqa: E402
   - from app.ingest.models import ParseResult, TableData  # noqa: E402
42 + from app.ingest.models import ParseResult, TableData
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:43:63
   |
41 | from app.ingest.header import header_path_levels  # noqa: E402
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
   |                                                               ^^^^^^^^^^^^
44 | from app.ingest.parser import parse_pdf  # noqa: E402
45 | from app.ingest.store import StoreOutcome, store_document  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
   - from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
43 + from app.ingest.normalize import classify_cell, parse_number
44 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:44:42
   |
42 | from app.ingest.models import ParseResult, TableData  # noqa: E402
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
44 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
45 | from app.ingest.store import StoreOutcome, store_document  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
   - from app.ingest.parser import parse_pdf  # noqa: E402
44 + from app.ingest.parser import parse_pdf
45 | from app.ingest.store import StoreOutcome, store_document  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_pdf_e2e.py:45:60
   |
43 | from app.ingest.normalize import classify_cell, parse_number  # noqa: E402
44 | from app.ingest.parser import parse_pdf  # noqa: E402
45 | from app.ingest.store import StoreOutcome, store_document  # noqa: E402
   |                                                            ^^^^^^^^^^^^
46 |
47 | SAMPLES = {
   |
help: Remove unused `noqa` directive
   |
44 | from app.ingest.parser import parse_pdf  # noqa: E402
   - from app.ingest.store import StoreOutcome, store_document  # noqa: E402
45 + from app.ingest.store import StoreOutcome, store_document
46 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_probe.py:35:48
   |
33 | sys.path.insert(0, str(BACKEND))
34 |
35 | from app.facts.extractor import extract_table  # noqa: E402
   |                                                ^^^^^^^^^^^^
36 | from app.ingest.models import StatementKind  # noqa: E402
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
34 |
   - from app.facts.extractor import extract_table  # noqa: E402
35 + from app.facts.extractor import extract_table
36 | from app.ingest.models import StatementKind  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_probe.py:36:46
   |
35 | from app.facts.extractor import extract_table  # noqa: E402
36 | from app.ingest.models import StatementKind  # noqa: E402
   |                                              ^^^^^^^^^^^^
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
38 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
35 | from app.facts.extractor import extract_table  # noqa: E402
   - from app.ingest.models import StatementKind  # noqa: E402
36 + from app.ingest.models import StatementKind
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_probe.py:37:59
   |
35 | from app.facts.extractor import extract_table  # noqa: E402
36 | from app.ingest.models import StatementKind  # noqa: E402
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
   |                                                           ^^^^^^^^^^^^
38 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
36 | from app.ingest.models import StatementKind  # noqa: E402
   - from app.ingest.normalize import detect_unit_declaration  # noqa: E402
37 + from app.ingest.normalize import detect_unit_declaration
38 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_probe.py:38:42
   |
36 | from app.ingest.models import StatementKind  # noqa: E402
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
38 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
37 | from app.ingest.normalize import detect_unit_declaration  # noqa: E402
   - from app.ingest.parser import parse_pdf  # noqa: E402
38 + from app.ingest.parser import parse_pdf
39 |
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p2_a_share_probe.py:149:16
    |
147 |         try:
148 |             probe(path)
149 |         except Exception as exc:
    |                ^^^^^^^^^
150 |             print(f"\n=== {path.stem} 失败：{type(exc).__name__}: {exc}")
151 |     return 0
    |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_a_share_validation_probe.py:20:1
   |
18 |   sys.path.insert(0, str(ROOT / "backend"))
19 |
20 | / from p2_fetch_a_share import TARGETS  # noqa: E402
21 | |
22 | | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
23 | | from app.facts.authority import candidate_order_key  # noqa: E402
24 | | from app.facts.metric_dict import by_code  # noqa: E402
25 | | from app.facts.models import (  # noqa: E402
26 | |     ExtractorKind,
27 | |     FactCandidate,
28 | |     PeriodPrecision,
29 | |     Scope,
30 | |     UnitSource,
31 | | )
32 | | from app.facts.validation import (  # noqa: E402
33 | |     OfficialObservation,
34 | |     ValidationResult,
35 | |     validate_candidate,
36 | | )
   | |_^
37 |
38 |   TICKERS = {
   |
help: Organize imports
   |
19 |
   - from p2_fetch_a_share import TARGETS  # noqa: E402
   -
20 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
--------------------------------------------------------------------------------
34 | )
35 + from p2_fetch_a_share import TARGETS  # noqa: E402
36 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:20:39
   |
18 | sys.path.insert(0, str(ROOT / "backend"))
19 |
20 | from p2_fetch_a_share import TARGETS  # noqa: E402
   |                                       ^^^^^^^^^^^^
21 |
22 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
19 |
   - from p2_fetch_a_share import TARGETS  # noqa: E402
20 + from p2_fetch_a_share import TARGETS
21 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:22:74
   |
20 | from p2_fetch_a_share import TARGETS  # noqa: E402
21 |
22 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
   |                                                                          ^^^^^^^^^^^^
23 | from app.facts.authority import candidate_order_key  # noqa: E402
24 | from app.facts.metric_dict import by_code  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
21 |
   - from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
22 + from app.facts.a_share import fetch_a_share_sina, normalize_sina_report
23 | from app.facts.authority import candidate_order_key  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:23:54
   |
22 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
23 | from app.facts.authority import candidate_order_key  # noqa: E402
   |                                                      ^^^^^^^^^^^^
24 | from app.facts.metric_dict import by_code  # noqa: E402
25 | from app.facts.models import (  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
22 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
   - from app.facts.authority import candidate_order_key  # noqa: E402
23 + from app.facts.authority import candidate_order_key
24 | from app.facts.metric_dict import by_code  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:24:44
   |
22 | from app.facts.a_share import fetch_a_share_sina, normalize_sina_report  # noqa: E402
23 | from app.facts.authority import candidate_order_key  # noqa: E402
24 | from app.facts.metric_dict import by_code  # noqa: E402
   |                                            ^^^^^^^^^^^^
25 | from app.facts.models import (  # noqa: E402
26 |     ExtractorKind,
   |
help: Remove unused `noqa` directive
   |
23 | from app.facts.authority import candidate_order_key  # noqa: E402
   - from app.facts.metric_dict import by_code  # noqa: E402
24 + from app.facts.metric_dict import by_code
25 | from app.facts.models import (  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:25:33
   |
23 | from app.facts.authority import candidate_order_key  # noqa: E402
24 | from app.facts.metric_dict import by_code  # noqa: E402
25 | from app.facts.models import (  # noqa: E402
   |                                 ^^^^^^^^^^^^
26 |     ExtractorKind,
27 |     FactCandidate,
   |
help: Remove unused `noqa` directive
   |
24 | from app.facts.metric_dict import by_code  # noqa: E402
   - from app.facts.models import (  # noqa: E402
25 + from app.facts.models import (
26 |     ExtractorKind,
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_a_share_validation_probe.py:32:37
   |
30 |     UnitSource,
31 | )
32 | from app.facts.validation import (  # noqa: E402
   |                                     ^^^^^^^^^^^^
33 |     OfficialObservation,
34 |     ValidationResult,
   |
help: Remove unused `noqa` directive
   |
31 | )
   - from app.facts.validation import (  # noqa: E402
32 + from app.facts.validation import (
33 |     OfficialObservation,
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_cninfo_snapshot_probe.py:21:1
   |
19 |   sys.path.insert(0, str(ROOT / "scripts"))
20 |
21 | / from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
22 | | from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
23 | |
24 | | from app.facts.cninfo_snapshot import (  # noqa: E402
25 | |     CNINFO_FIELDS,
26 | |     fetch_cninfo_snapshot_observations,
27 | | )
28 | | from app.facts.validation import validate_candidate  # noqa: E402
   | |___________________________________________________^
29 |
30 |   DEFAULT_PRIORITY = ROOT / "backend/var/p2-a-share-20-annual-priority.json"
   |
help: Organize imports
   |
20 |
   - from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
   - from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
   -
21 | from app.facts.cninfo_snapshot import (  # noqa: E402
--------------------------------------------------------------------------------
25 | from app.facts.validation import validate_candidate  # noqa: E402
26 + from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
27 + from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
28 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_cninfo_snapshot_probe.py:21:63
   |
19 | sys.path.insert(0, str(ROOT / "scripts"))
20 |
21 | from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
   |                                                               ^^^^^^^^^^^^
22 | from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
20 |
   - from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
21 + from p2_a_share_validation_probe import _selected_candidates
22 | from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_cninfo_snapshot_probe.py:22:43
   |
21 | from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
22 | from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
   |                                           ^^^^^^^^^^^^
23 |
24 | from app.facts.cninfo_snapshot import (  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
21 | from p2_a_share_validation_probe import _selected_candidates  # noqa: E402
   - from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
22 + from p2_fetch_a_share import SEARCH_YEAR
23 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_cninfo_snapshot_probe.py:24:42
   |
22 | from p2_fetch_a_share import SEARCH_YEAR  # noqa: E402
23 |
24 | from app.facts.cninfo_snapshot import (  # noqa: E402
   |                                          ^^^^^^^^^^^^
25 |     CNINFO_FIELDS,
26 |     fetch_cninfo_snapshot_observations,
   |
help: Remove unused `noqa` directive
   |
23 |
   - from app.facts.cninfo_snapshot import (  # noqa: E402
24 + from app.facts.cninfo_snapshot import (
25 |     CNINFO_FIELDS,
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_cninfo_snapshot_probe.py:28:54
   |
26 |     fetch_cninfo_snapshot_observations,
27 | )
28 | from app.facts.validation import validate_candidate  # noqa: E402
   |                                                      ^^^^^^^^^^^^
29 |
30 | DEFAULT_PRIORITY = ROOT / "backend/var/p2-a-share-20-annual-priority.json"
   |
help: Remove unused `noqa` directive
   |
27 | )
   - from app.facts.validation import validate_candidate  # noqa: E402
28 + from app.facts.validation import validate_candidate
29 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_eval_set.py:45:1
   |
43 |   sys.path.insert(0, str(BACKEND))
44 |
45 | / from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
46 | | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
47 | | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
48 | | from app.ingest.parser import parse_html_filing  # noqa: E402
   | |_______________________________________________^
help: Organize imports
   |
45 | from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
   - from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
46 + from app.facts.extractor import (  # noqa: E402
47 +     extract_facts,
48 +     extract_table,
49 +     resolve_scopes,
50 + )
51 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_eval_set.py:45:70
   |
43 | sys.path.insert(0, str(BACKEND))
44 |
45 | from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
   |                                                                      ^^^^^^^^^^^^
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
44 |
   - from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
45 + from app.facts.authority import candidate_order_key, candidate_rank
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_eval_set.py:46:79
   |
45 | from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
   |                                                                               ^^^^^^^^^^^^
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
48 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
45 | from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
   - from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
46 + from app.facts.extractor import extract_facts, extract_table, resolve_scopes
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_eval_set.py:47:61
   |
45 | from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
   |                                                             ^^^^^^^^^^^^
48 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
   - from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
47 + from app.facts.metric_dict import by_code, normalize_label
48 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_eval_set.py:48:50
   |
46 | from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
48 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
47 | from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
48 + from app.ingest.parser import parse_html_filing
49 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_external_probe.py:16:1
   |
14 |   sys.path.insert(0, str(ROOT / "backend"))
15 |
16 | / from p1_fetch_samples import UA  # noqa: E402
17 | |
18 | | from app.facts.authority import candidate_rank  # noqa: E402
19 | | from app.facts.extractor import extract_facts  # noqa: E402
20 | | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
21 | | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
22 | | from app.ingest.parser import parse_html_filing  # noqa: E402
   | |_______________________________________________^
help: Organize imports
   |
15 |
   - from p1_fetch_samples import UA  # noqa: E402
   -
16 | from app.facts.authority import candidate_rank  # noqa: E402
17 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
   - from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
18 + from app.facts.validation import (  # noqa: E402
19 +     export_validation_report,
20 +     validate_candidate,
21 + )
22 + from app.facts.xbrl import (  # noqa: E402
23 +     CONCEPT_MAP,
24 +     fetch_companyfacts,
25 +     parse_companyfacts,
26 + )
27 | from app.ingest.parser import parse_html_filing  # noqa: E402
28 + from p1_fetch_samples import UA  # noqa: E402
29 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:16:34
   |
14 | sys.path.insert(0, str(ROOT / "backend"))
15 |
16 | from p1_fetch_samples import UA  # noqa: E402
   |                                  ^^^^^^^^^^^^
17 |
18 | from app.facts.authority import candidate_rank  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
15 |
   - from p1_fetch_samples import UA  # noqa: E402
16 + from p1_fetch_samples import UA
17 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:18:49
   |
16 | from p1_fetch_samples import UA  # noqa: E402
17 |
18 | from app.facts.authority import candidate_rank  # noqa: E402
   |                                                 ^^^^^^^^^^^^
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 |
   - from app.facts.authority import candidate_rank  # noqa: E402
18 + from app.facts.authority import candidate_rank
19 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:19:48
   |
18 | from app.facts.authority import candidate_rank  # noqa: E402
19 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
18 | from app.facts.authority import candidate_rank  # noqa: E402
   - from app.facts.extractor import extract_facts  # noqa: E402
19 + from app.facts.extractor import extract_facts
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:20:80
   |
18 | from app.facts.authority import candidate_rank  # noqa: E402
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
   |                                                                                ^^^^^^^^^^^^
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
22 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
19 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
20 + from app.facts.validation import export_validation_report, validate_candidate
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:21:81
   |
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
   |                                                                                 ^^^^^^^^^^^^
22 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
   - from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
21 + from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts
22 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_external_probe.py:22:50
   |
20 | from app.facts.validation import export_validation_report, validate_candidate  # noqa: E402
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
22 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
21 | from app.facts.xbrl import CONCEPT_MAP, fetch_companyfacts, parse_companyfacts  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
22 + from app.ingest.parser import parse_html_filing
23 |
   |

BLE001 Do not catch blind exception: `Exception`
  --> scripts\p2_external_probe.py:40:20
   |
38 |                     cache.parent.mkdir(parents=True, exist_ok=True)
39 |                     cache.write_text(json.dumps(payload, default=str), encoding="utf-8")
40 |             except Exception as exc:
   |                    ^^^^^^^^^
41 |                 status = (
42 |                     exc.response.status_code
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_facts_e2e.py:26:1
   |
24 |   sys.path.insert(0, str(BACKEND))
25 |
26 | / from app.config.settings import EnvSettings  # noqa: E402
27 | | from app.db.models.chunks import Chunk  # noqa: E402
28 | | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
29 | | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
30 | | from app.db.session import (  # noqa: E402
31 | |     dispose_engine,
32 | |     get_session_factory,
33 | |     init_engine,
34 | | )
35 | | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | | from app.facts.extractor import extract_facts  # noqa: E402
37 | | from app.facts.query import query_facts  # noqa: E402
38 | | from app.ingest.parser import parse_html_filing  # noqa: E402
39 | | from app.ingest.store import store_document  # noqa: E402
   | |___________________________________________^
help: Organize imports
   |
34 | )
   - from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
35 + from app.facts.committer import (  # noqa: E402
36 +     commit_facts,
37 +     record_extraction_gaps,
38 +     seed_metric_dict,
39 + )
40 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:26:46
   |
24 | sys.path.insert(0, str(BACKEND))
25 |
26 | from app.config.settings import EnvSettings  # noqa: E402
   |                                              ^^^^^^^^^^^^
27 | from app.db.models.chunks import Chunk  # noqa: E402
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
25 |
   - from app.config.settings import EnvSettings  # noqa: E402
26 + from app.config.settings import EnvSettings
27 | from app.db.models.chunks import Chunk  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:27:41
   |
26 | from app.config.settings import EnvSettings  # noqa: E402
27 | from app.db.models.chunks import Chunk  # noqa: E402
   |                                         ^^^^^^^^^^^^
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
26 | from app.config.settings import EnvSettings  # noqa: E402
   - from app.db.models.chunks import Chunk  # noqa: E402
27 + from app.db.models.chunks import Chunk
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:28:56
   |
26 | from app.config.settings import EnvSettings  # noqa: E402
27 | from app.db.models.chunks import Chunk  # noqa: E402
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
   |                                                        ^^^^^^^^^^^^
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
30 | from app.db.session import (  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
27 | from app.db.models.chunks import Chunk  # noqa: E402
   - from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
28 + from app.db.models.facts import Entity, Fact, FactGap
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:29:62
   |
27 | from app.db.models.chunks import Chunk  # noqa: E402
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |                                                              ^^^^^^^^^^^^
30 | from app.db.session import (  # noqa: E402
31 |     dispose_engine,
   |
help: Remove unused `noqa` directive
   |
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
   - from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
29 + from app.db.models.ingest import Document, Table, TableCell
30 | from app.db.session import (  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:30:31
   |
28 | from app.db.models.facts import Entity, Fact, FactGap  # noqa: E402
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
30 | from app.db.session import (  # noqa: E402
   |                               ^^^^^^^^^^^^
31 |     dispose_engine,
32 |     get_session_factory,
   |
help: Remove unused `noqa` directive
   |
29 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   - from app.db.session import (  # noqa: E402
30 + from app.db.session import (
31 |     dispose_engine,
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:35:89
   |
33 |     init_engine,
34 | )
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   |                                                                                         ^^^^^^^^^^^^
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.query import query_facts  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
34 | )
   - from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
35 + from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict
36 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:36:48
   |
34 | )
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
37 | from app.facts.query import query_facts  # noqa: E402
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
   - from app.facts.extractor import extract_facts  # noqa: E402
36 + from app.facts.extractor import extract_facts
37 | from app.facts.query import query_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:37:42
   |
35 | from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.query import query_facts  # noqa: E402
   |                                          ^^^^^^^^^^^^
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
39 | from app.ingest.store import store_document  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
36 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.facts.query import query_facts  # noqa: E402
37 + from app.facts.query import query_facts
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:38:50
   |
36 | from app.facts.extractor import extract_facts  # noqa: E402
37 | from app.facts.query import query_facts  # noqa: E402
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
39 | from app.ingest.store import store_document  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
37 | from app.facts.query import query_facts  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
38 + from app.ingest.parser import parse_html_filing
39 | from app.ingest.store import store_document  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_facts_e2e.py:39:46
   |
37 | from app.facts.query import query_facts  # noqa: E402
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
39 | from app.ingest.store import store_document  # noqa: E402
   |                                              ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
38 | from app.ingest.parser import parse_html_filing  # noqa: E402
   - from app.ingest.store import store_document  # noqa: E402
39 + from app.ingest.store import store_document
40 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_fetch_holdout.py:13:34
   |
11 | sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | from p1_fetch_samples import UA  # noqa: E402
   |                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
12 |
   - from p1_fetch_samples import UA  # noqa: E402
13 + from p1_fetch_samples import UA
14 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_fixture_capture.py:13:50
   |
11 | sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
12 |
   - from app.ingest.parser import parse_html_filing  # noqa: E402
13 + from app.ingest.parser import parse_html_filing
14 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_history_probe.py:14:1
   |
12 |   sys.path.insert(0, str(ROOT / "backend"))
13 |
14 | / from app.config.settings import EnvSettings  # noqa: E402
15 | | from app.db.models.chunks import Chunk  # noqa: E402
16 | | from app.db.models.facts import Fact, FactGap  # noqa: E402
17 | | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
18 | | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
19 | | from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
   | |____________________________________________________________________________^
help: Organize imports
   |
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   - from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   - from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
18 + from app.db.session import (  # noqa: E402
19 +     dispose_engine,
20 +     get_session_factory,
21 +     init_engine,
22 + )
23 + from app.facts.backfill import (  # noqa: E402
24 +     backfill_source_chunks,
25 +     inspect_source_chunks,
26 + )
27 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:14:46
   |
12 | sys.path.insert(0, str(ROOT / "backend"))
13 |
14 | from app.config.settings import EnvSettings  # noqa: E402
   |                                              ^^^^^^^^^^^^
15 | from app.db.models.chunks import Chunk  # noqa: E402
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
13 |
   - from app.config.settings import EnvSettings  # noqa: E402
14 + from app.config.settings import EnvSettings
15 | from app.db.models.chunks import Chunk  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:15:41
   |
14 | from app.config.settings import EnvSettings  # noqa: E402
15 | from app.db.models.chunks import Chunk  # noqa: E402
   |                                         ^^^^^^^^^^^^
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
14 | from app.config.settings import EnvSettings  # noqa: E402
   - from app.db.models.chunks import Chunk  # noqa: E402
15 + from app.db.models.chunks import Chunk
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:16:48
   |
14 | from app.config.settings import EnvSettings  # noqa: E402
15 | from app.db.models.chunks import Chunk  # noqa: E402
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
   |                                                ^^^^^^^^^^^^
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
15 | from app.db.models.chunks import Chunk  # noqa: E402
   - from app.db.models.facts import Fact, FactGap  # noqa: E402
16 + from app.db.models.facts import Fact, FactGap
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:17:62
   |
15 | from app.db.models.chunks import Chunk  # noqa: E402
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   |                                                              ^^^^^^^^^^^^
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
19 | from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
   - from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
17 + from app.db.models.ingest import Document, Table, TableCell
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:18:78
   |
16 | from app.db.models.facts import Fact, FactGap  # noqa: E402
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   |                                                                              ^^^^^^^^^^^^
19 | from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
   - from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
18 + from app.db.session import dispose_engine, get_session_factory, init_engine
19 | from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_history_probe.py:19:79
   |
17 | from app.db.models.ingest import Document, Table, TableCell  # noqa: E402
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
19 | from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
   |                                                                               ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
18 | from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
   - from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402
19 + from app.facts.backfill import backfill_source_chunks, inspect_source_chunks
20 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_jpm_period_probe.py:17:55
   |
15 | sys.path.insert(0, str(BACKEND))
16 |
17 | from app.facts.calendar import detect_period_columns  # noqa: E402
   |                                                       ^^^^^^^^^^^^
18 | from app.facts.extractor import extract_facts  # noqa: E402
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
16 |
   - from app.facts.calendar import detect_period_columns  # noqa: E402
17 + from app.facts.calendar import detect_period_columns
18 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_jpm_period_probe.py:18:48
   |
17 | from app.facts.calendar import detect_period_columns  # noqa: E402
18 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 | from app.facts.calendar import detect_period_columns  # noqa: E402
   - from app.facts.extractor import extract_facts  # noqa: E402
18 + from app.facts.extractor import extract_facts
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_jpm_period_probe.py:19:50
   |
17 | from app.facts.calendar import detect_period_columns  # noqa: E402
18 | from app.facts.extractor import extract_facts  # noqa: E402
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
20 |
21 | REPORTS = {
   |
help: Remove unused `noqa` directive
   |
18 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
19 + from app.ingest.parser import parse_html_filing
20 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:11:47
   |
 9 | sys.path.insert(0, str(ROOT / "backend"))
10 |
11 | from app.config.manager import ConfigManager  # noqa: E402
   |                                               ^^^^^^^^^^^^
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
13 | from app.facts.models import Scope  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
10 |
   - from app.config.manager import ConfigManager  # noqa: E402
11 + from app.config.manager import ConfigManager
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:12:56
   |
11 | from app.config.manager import ConfigManager  # noqa: E402
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
   |                                                        ^^^^^^^^^^^^
13 | from app.facts.models import Scope  # noqa: E402
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
11 | from app.config.manager import ConfigManager  # noqa: E402
   - from app.facts.llm_extractor import extract_table_llm  # noqa: E402
12 + from app.facts.llm_extractor import extract_table_llm
13 | from app.facts.models import Scope  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:13:37
   |
11 | from app.config.manager import ConfigManager  # noqa: E402
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
13 | from app.facts.models import Scope  # noqa: E402
   |                                     ^^^^^^^^^^^^
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
15 | from app.ingest.quality import compute_quality  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
   - from app.facts.models import Scope  # noqa: E402
13 + from app.facts.models import Scope
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:14:57
   |
12 | from app.facts.llm_extractor import extract_table_llm  # noqa: E402
13 | from app.facts.models import Scope  # noqa: E402
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
   |                                                         ^^^^^^^^^^^^
15 | from app.ingest.quality import compute_quality  # noqa: E402
16 | from app.llm.client import LLMClient  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
13 | from app.facts.models import Scope  # noqa: E402
   - from app.ingest.models import StatementKind, TableData  # noqa: E402
14 + from app.ingest.models import StatementKind, TableData
15 | from app.ingest.quality import compute_quality  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:15:49
   |
13 | from app.facts.models import Scope  # noqa: E402
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
15 | from app.ingest.quality import compute_quality  # noqa: E402
   |                                                 ^^^^^^^^^^^^
16 | from app.llm.client import LLMClient  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
   - from app.ingest.quality import compute_quality  # noqa: E402
15 + from app.ingest.quality import compute_quality
16 | from app.llm.client import LLMClient  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_llm_probe.py:16:39
   |
14 | from app.ingest.models import StatementKind, TableData  # noqa: E402
15 | from app.ingest.quality import compute_quality  # noqa: E402
16 | from app.llm.client import LLMClient  # noqa: E402
   |                                       ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
15 | from app.ingest.quality import compute_quality  # noqa: E402
   - from app.llm.client import LLMClient  # noqa: E402
16 + from app.llm.client import LLMClient
17 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_pdf_coordinates.py:13:1
   |
11 |   sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | / import pymupdf  # noqa: E402
14 | |
15 | | from app.ingest.parser import parse_pdf  # noqa: E402
16 | | from app.ingest.pdf_context import column_edges, text_lines  # noqa: E402
   | |___________________________________________________________^
help: Organize imports
   |
13 | import pymupdf  # noqa: E402
   -
14 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_coordinates.py:13:17
   |
11 | sys.path.insert(0, str(ROOT / "backend"))
12 |
13 | import pymupdf  # noqa: E402
   |                 ^^^^^^^^^^^^
14 |
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
12 |
   - import pymupdf  # noqa: E402
13 + import pymupdf
14 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_coordinates.py:15:42
   |
13 | import pymupdf  # noqa: E402
14 |
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
16 | from app.ingest.pdf_context import column_edges, text_lines  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
14 |
   - from app.ingest.parser import parse_pdf  # noqa: E402
15 + from app.ingest.parser import parse_pdf
16 | from app.ingest.pdf_context import column_edges, text_lines  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_coordinates.py:16:62
   |
15 | from app.ingest.parser import parse_pdf  # noqa: E402
16 | from app.ingest.pdf_context import column_edges, text_lines  # noqa: E402
   |                                                              ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
15 | from app.ingest.parser import parse_pdf  # noqa: E402
   - from app.ingest.pdf_context import column_edges, text_lines  # noqa: E402
16 + from app.ingest.pdf_context import column_edges, text_lines
17 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_guard_probe.py:16:63
   |
14 | sys.path.insert(0, str(BACKEND))
15 |
16 | from app.facts.extractor import extract_facts, extract_table  # noqa: E402
   |                                                               ^^^^^^^^^^^^
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
18 | from app.facts.validation import validate_candidate  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
15 |
   - from app.facts.extractor import extract_facts, extract_table  # noqa: E402
16 + from app.facts.extractor import extract_facts, extract_table
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_guard_probe.py:17:65
   |
16 | from app.facts.extractor import extract_facts, extract_table  # noqa: E402
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
   |                                                                 ^^^^^^^^^^^^
18 | from app.facts.validation import validate_candidate  # noqa: E402
19 | from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
16 | from app.facts.extractor import extract_facts, extract_table  # noqa: E402
   - from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
17 + from app.facts.models import Agreement, PeriodPrecision, Scope
18 | from app.facts.validation import validate_candidate  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_guard_probe.py:18:54
   |
16 | from app.facts.extractor import extract_facts, extract_table  # noqa: E402
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
18 | from app.facts.validation import validate_candidate  # noqa: E402
   |                                                      ^^^^^^^^^^^^
19 | from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
   - from app.facts.validation import validate_candidate  # noqa: E402
18 + from app.facts.validation import validate_candidate
19 | from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_pdf_guard_probe.py:19:61
   |
17 | from app.facts.models import Agreement, PeriodPrecision, Scope  # noqa: E402
18 | from app.facts.validation import validate_candidate  # noqa: E402
19 | from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
   |                                                             ^^^^^^^^^^^^
20 |
21 | # These are one-based pages containing primary audited statements in the cached PDF
   |
help: Remove unused `noqa` directive
   |
18 | from app.facts.validation import validate_candidate  # noqa: E402
   - from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402
19 + from app.ingest.parser import parse_html_filing, parse_pdf
20 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_priority_probe.py:16:1
   |
14 |   sys.path.insert(0, str(ROOT / "backend"))
15 |
16 | / import pymupdf  # noqa: E402
17 | |
18 | | from app.facts.calendar import detect_period_columns  # noqa: E402
19 | | from app.facts.extractor import extract_facts  # noqa: E402
20 | | from app.ingest.parser import parse_pdf  # noqa: E402
21 | | from app.ingest.pdf_context import text_lines  # noqa: E402
   | |_____________________________________________^
help: Organize imports
   |
16 | import pymupdf  # noqa: E402
   -
17 | from app.facts.calendar import detect_period_columns  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_priority_probe.py:16:17
   |
14 | sys.path.insert(0, str(ROOT / "backend"))
15 |
16 | import pymupdf  # noqa: E402
   |                 ^^^^^^^^^^^^
17 |
18 | from app.facts.calendar import detect_period_columns  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
15 |
   - import pymupdf  # noqa: E402
16 + import pymupdf
17 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_priority_probe.py:18:55
   |
16 | import pymupdf  # noqa: E402
17 |
18 | from app.facts.calendar import detect_period_columns  # noqa: E402
   |                                                       ^^^^^^^^^^^^
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.ingest.parser import parse_pdf  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 |
   - from app.facts.calendar import detect_period_columns  # noqa: E402
18 + from app.facts.calendar import detect_period_columns
19 | from app.facts.extractor import extract_facts  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_priority_probe.py:19:48
   |
18 | from app.facts.calendar import detect_period_columns  # noqa: E402
19 | from app.facts.extractor import extract_facts  # noqa: E402
   |                                                ^^^^^^^^^^^^
20 | from app.ingest.parser import parse_pdf  # noqa: E402
21 | from app.ingest.pdf_context import text_lines  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
18 | from app.facts.calendar import detect_period_columns  # noqa: E402
   - from app.facts.extractor import extract_facts  # noqa: E402
19 + from app.facts.extractor import extract_facts
20 | from app.ingest.parser import parse_pdf  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_priority_probe.py:20:42
   |
18 | from app.facts.calendar import detect_period_columns  # noqa: E402
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.ingest.parser import parse_pdf  # noqa: E402
   |                                          ^^^^^^^^^^^^
21 | from app.ingest.pdf_context import text_lines  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
19 | from app.facts.extractor import extract_facts  # noqa: E402
   - from app.ingest.parser import parse_pdf  # noqa: E402
20 + from app.ingest.parser import parse_pdf
21 | from app.ingest.pdf_context import text_lines  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_priority_probe.py:21:48
   |
19 | from app.facts.extractor import extract_facts  # noqa: E402
20 | from app.ingest.parser import parse_pdf  # noqa: E402
21 | from app.ingest.pdf_context import text_lines  # noqa: E402
   |                                                ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
20 | from app.ingest.parser import parse_pdf  # noqa: E402
   - from app.ingest.pdf_context import text_lines  # noqa: E402
21 + from app.ingest.pdf_context import text_lines
22 |
   |

FURB167 [*] Use of regular expression alias `re.I`
  --> scripts\p2_priority_probe.py:38:5
   |
36 |     r"statement of financial position|statement of changes in equity|"
37 |     r"statement of cash flows?)",
38 |     re.I,
   |     ^^^^
39 | )
40 | _YEAR_PREFIX = re.compile(
   |
help: Replace with `re.IGNORECASE`
   |
37 |     r"statement of cash flows?)",
   -     re.I,
38 +     re.IGNORECASE,
39 | )
   |

PLW1510 `subprocess.run` without explicit `check` argument
  --> scripts\p2_record_run.py:29:14
   |
27 |         parser.error("需要提供要运行的命令")
28 |     sys.stdout.reconfigure(encoding="utf-8")
29 |     result = subprocess.run(
   |              ^^^^^^^^^^^^^^
30 |         [sys.executable, *command],
31 |         cwd=ROOT / "backend",
   |
help: Add explicit `check=False`

DTZ005 `datetime.datetime.now()` called without a `tz` argument
  --> scripts\p2_record_run.py:42:13
   |
40 |     log_dir = ROOT / "backend/var/p2-runs"
41 |     log_dir.mkdir(parents=True, exist_ok=True)
42 |     stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
   |             ^^^^^^^^^^^^^^
43 |     log = log_dir / f"{stamp}.log"
44 |     log.write_text(output, encoding="utf-8")
   |
help: Pass a `datetime.timezone` object to the `tz` parameter

PLW1510 `subprocess.run` without explicit `check` argument
  --> scripts\p2_record_run.py:56:16
   |
54 |     if git is None:
55 |         raise RuntimeError("找不到 git")
56 |     revision = subprocess.run(
   |                ^^^^^^^^^^^^^^
57 |         [git, "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
58 |     ).stdout.strip()
   |
help: Add explicit `check=False`

DTZ005 `datetime.datetime.now()` called without a `tz` argument
  --> scripts\p2_record_run.py:62:20
   |
60 |     with record.open("a", encoding="utf-8", newline="\n") as stream:
61 |         stream.write(
62 |             f"\n| {datetime.now().isoformat(timespec='seconds')} | {revision} + 工作树 | "
   |                    ^^^^^^^^^^^^^^
63 |             f"`{' '.join(command)}` | {summary}；"
64 |             f"exit={result.returncode}；原始输出见 `{log.relative_to(ROOT).as_posix()}` |\n"
   |
help: Pass a `datetime.timezone` object to the `tz` parameter

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_scope_probe.py:18:49
   |
16 | sys.path.insert(0, str(BACKEND))
17 |
18 | from app.facts.extractor import resolve_scopes  # noqa: E402
   |                                                 ^^^^^^^^^^^^
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
17 |
   - from app.facts.extractor import resolve_scopes  # noqa: E402
18 + from app.facts.extractor import resolve_scopes
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_scope_probe.py:19:50
   |
18 | from app.facts.extractor import resolve_scopes  # noqa: E402
19 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
18 | from app.facts.extractor import resolve_scopes  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
19 + from app.ingest.parser import parse_html_filing
20 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p2_sse_xbrl_probe.py:21:1
   |
19 |   sys.path.insert(0, str(ROOT / "scripts"))
20 |
21 | / from p2_a_share_validation_probe import (  # noqa: E402
22 | |     _selected_candidates,
23 | | )
24 | | from p2_fetch_a_share import SEARCH_YEAR, TARGETS  # noqa: E402
25 | |
26 | | from app.facts.models import Agreement  # noqa: E402
27 | | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
28 | | from app.facts.validation import validate_candidate  # noqa: E402
   | |___________________________________________________^
29 |
30 |   SSE_CODES = {code for code, market, _company, _note in TARGETS if market == "sse"}
   |
help: Organize imports
   |
20 |
21 + from app.facts.models import Agreement  # noqa: E402
22 + from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
23 + from app.facts.validation import validate_candidate  # noqa: E402
24 | from p2_a_share_validation_probe import (  # noqa: E402
25 |     _selected_candidates,
26 | )
27 | from p2_fetch_a_share import SEARCH_YEAR, TARGETS  # noqa: E402
   -
   - from app.facts.models import Agreement  # noqa: E402
   - from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
   - from app.facts.validation import validate_candidate  # noqa: E402
28 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_sse_xbrl_probe.py:21:44
   |
19 | sys.path.insert(0, str(ROOT / "scripts"))
20 |
21 | from p2_a_share_validation_probe import (  # noqa: E402
   |                                            ^^^^^^^^^^^^
22 |     _selected_candidates,
23 | )
   |
help: Remove unused `noqa` directive
   |
20 |
   - from p2_a_share_validation_probe import (  # noqa: E402
21 + from p2_a_share_validation_probe import (
22 |     _selected_candidates,
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_sse_xbrl_probe.py:24:52
   |
22 |     _selected_candidates,
23 | )
24 | from p2_fetch_a_share import SEARCH_YEAR, TARGETS  # noqa: E402
   |                                                    ^^^^^^^^^^^^
25 |
26 | from app.facts.models import Agreement  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
23 | )
   - from p2_fetch_a_share import SEARCH_YEAR, TARGETS  # noqa: E402
24 + from p2_fetch_a_share import SEARCH_YEAR, TARGETS
25 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_sse_xbrl_probe.py:26:41
   |
24 | from p2_fetch_a_share import SEARCH_YEAR, TARGETS  # noqa: E402
25 |
26 | from app.facts.models import Agreement  # noqa: E402
   |                                         ^^^^^^^^^^^^
27 | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
28 | from app.facts.validation import validate_candidate  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
25 |
   - from app.facts.models import Agreement  # noqa: E402
26 + from app.facts.models import Agreement
27 | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_sse_xbrl_probe.py:27:73
   |
26 | from app.facts.models import Agreement  # noqa: E402
27 | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
   |                                                                         ^^^^^^^^^^^^
28 | from app.facts.validation import validate_candidate  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
26 | from app.facts.models import Agreement  # noqa: E402
   - from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
27 + from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations
28 | from app.facts.validation import validate_candidate  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_sse_xbrl_probe.py:28:54
   |
26 | from app.facts.models import Agreement  # noqa: E402
27 | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
28 | from app.facts.validation import validate_candidate  # noqa: E402
   |                                                      ^^^^^^^^^^^^
29 |
30 | SSE_CODES = {code for code, market, _company, _note in TARGETS if market == "sse"}
   |
help: Remove unused `noqa` directive
   |
27 | from app.facts.sse_xbrl import SSE_FIELDS, fetch_sse_xbrl_observations  # noqa: E402
   - from app.facts.validation import validate_candidate  # noqa: E402
28 + from app.facts.validation import validate_candidate
29 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_table_context.py:19:42
   |
17 | sys.path.insert(0, str(BACKEND))
18 |
19 | from app.ingest.models import BlockKind  # noqa: E402
   |                                          ^^^^^^^^^^^^
20 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
18 |
   - from app.ingest.models import BlockKind  # noqa: E402
19 + from app.ingest.models import BlockKind
20 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_table_context.py:20:50
   |
19 | from app.ingest.models import BlockKind  # noqa: E402
20 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
19 | from app.ingest.models import BlockKind  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
20 + from app.ingest.parser import parse_html_filing
21 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_table_dump.py:21:50
   |
19 | sys.path.insert(0, str(BACKEND))
20 |
21 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
20 |
   - from app.ingest.parser import parse_html_filing  # noqa: E402
21 + from app.ingest.parser import parse_html_filing
22 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_vie_intro_probe.py:19:48
   |
17 | sys.path.insert(0, str(BACKEND))
18 |
19 | from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
   |                                                ^^^^^^^^^^^^
20 | from app.ingest.models import BlockKind  # noqa: E402
21 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
18 |
   - from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
19 + from app.facts.extractor import _VIE_INTRO_RE
20 | from app.ingest.models import BlockKind  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_vie_intro_probe.py:20:42
   |
19 | from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
20 | from app.ingest.models import BlockKind  # noqa: E402
   |                                          ^^^^^^^^^^^^
21 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
19 | from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
   - from app.ingest.models import BlockKind  # noqa: E402
20 + from app.ingest.models import BlockKind
21 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p2_vie_intro_probe.py:21:50
   |
19 | from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
20 | from app.ingest.models import BlockKind  # noqa: E402
21 | from app.ingest.parser import parse_html_filing  # noqa: E402
   |                                                  ^^^^^^^^^^^^
help: Remove unused `noqa` directive
   |
20 | from app.ingest.models import BlockKind  # noqa: E402
   - from app.ingest.parser import parse_html_filing  # noqa: E402
21 + from app.ingest.parser import parse_html_filing
22 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> scripts\p3_jieba_probe.py:34:1
   |
32 |   sys.path.insert(0, str(BACKEND))
33 |
34 | / from sqlalchemy import text  # noqa: E402
35 | | from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
36 | |
37 | | from app.config.settings import EnvSettings  # noqa: E402
38 | | from app.db.session import dispose_engine, init_engine  # noqa: E402
   | |______________________________________________________^
39 |
40 |   # 探针文本：覆盖三类真实形态（英文科目行 / 中文科目行 / 混排）
   |
help: Organize imports
   |
33 |
   - from sqlalchemy import text  # noqa: E402
   - from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
   -
34 | from app.config.settings import EnvSettings  # noqa: E402
35 | from app.db.session import dispose_engine, init_engine  # noqa: E402
36 + from sqlalchemy import text  # noqa: E402
37 + from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
38 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p3_jieba_probe.py:34:30
   |
32 | sys.path.insert(0, str(BACKEND))
33 |
34 | from sqlalchemy import text  # noqa: E402
   |                              ^^^^^^^^^^^^
35 | from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
33 |
   - from sqlalchemy import text  # noqa: E402
34 + from sqlalchemy import text
35 | from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p3_jieba_probe.py:35:50
   |
34 | from sqlalchemy import text  # noqa: E402
35 | from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
   |                                                  ^^^^^^^^^^^^
36 |
37 | from app.config.settings import EnvSettings  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
34 | from sqlalchemy import text  # noqa: E402
   - from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
35 + from sqlalchemy.ext.asyncio import AsyncSession
36 |
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p3_jieba_probe.py:37:46
   |
35 | from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
36 |
37 | from app.config.settings import EnvSettings  # noqa: E402
   |                                              ^^^^^^^^^^^^
38 | from app.db.session import dispose_engine, init_engine  # noqa: E402
   |
help: Remove unused `noqa` directive
   |
36 |
   - from app.config.settings import EnvSettings  # noqa: E402
37 + from app.config.settings import EnvSettings
38 | from app.db.session import dispose_engine, init_engine  # noqa: E402
   |

RUF100 [*] Unused `noqa` directive (non-enabled: `E402`)
  --> scripts\p3_jieba_probe.py:38:57
   |
37 | from app.config.settings import EnvSettings  # noqa: E402
38 | from app.db.session import dispose_engine, init_engine  # noqa: E402
   |                                                         ^^^^^^^^^^^^
39 |
40 | # 探针文本：覆盖三类真实形态（英文科目行 / 中文科目行 / 混排）
   |
help: Remove unused `noqa` directive
   |
37 | from app.config.settings import EnvSettings  # noqa: E402
   - from app.db.session import dispose_engine, init_engine  # noqa: E402
38 + from app.db.session import dispose_engine, init_engine
39 |
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\p3_jieba_probe.py:104:16
    |
102 |             ).scalar_one()
103 |             print(f"   [{label}] {sample[:40]!r}\n      → {row}")
104 |         except Exception as exc:
    |                ^^^^^^^^^
105 |             print(f"   [{label}] 失败：{type(exc).__name__}: {str(exc)[:160]}")
106 |             return 3
    |

I001 [*] Import block is un-sorted or un-formatted
   --> scripts\run_ingest.py:225:5
    |
223 |   async def _resolve_doc_id(data: bytes) -> uuid.UUID | None:
224 |       """按内容哈希反查已落库的 doc_id（ingest 阶段跳过时的入口）。"""
225 | /     from sqlalchemy import select
226 | |
227 | |     from app.db.models.ingest import Document
228 | |     from app.db.session import session_scope
229 | |     from app.ingest.store import content_hash
    | |_____________________________________________^
230 |
231 |       async with session_scope() as session:
    |
help: Organize imports
    |
224 |     """按内容哈希反查已落库的 doc_id（ingest 阶段跳过时的入口）。"""
    -     from sqlalchemy import select
    -
225 |     from app.db.models.ingest import Document
226 |     from app.db.session import session_scope
227 |     from app.ingest.store import content_hash
228 +     from sqlalchemy import select
229 |
    |

I001 [*] Import block is un-sorted or un-formatted
   --> scripts\run_ingest.py:354:5
    |
352 |       就地钳制并打印提示（见 `resolve_scoped_limit`）。
353 |       """
354 | /     from sqlalchemy import func, select
355 | |
356 | |     from app.db.models.chunk_embeddings import ChunkEmbedding
357 | |     from app.db.models.chunks import Chunk
358 | |     from app.db.session import session_scope
359 | |     from app.embed.store import nearest_chunks
    | |______________________________________________^
360 |
361 |       # 候选集规模：不重排时 5 条够看；重排时取 rerank_candidates（默认 50，
    |
help: Organize imports
    |
353 |     """
    -     from sqlalchemy import func, select
    -
354 |     from app.db.models.chunk_embeddings import ChunkEmbedding
355 |     from app.db.models.chunks import Chunk
356 |     from app.db.session import session_scope
357 |     from app.embed.store import nearest_chunks
358 +     from sqlalchemy import func, select
359 |
    |

I001 [*] Import block is un-sorted or un-formatted
   --> scripts\run_ingest.py:473:5
    |
471 |   ) -> dict[uuid.UUID, tuple[str, str]]:
472 |       """chunk_id → (来源申报文件名, 切片类型)。命中属于哪份文档必须可见。"""
473 | /     from sqlalchemy import select
474 | |
475 | |     from app.db.models.chunks import Chunk
476 | |     from app.db.models.ingest import Document
    | |_____________________________________________^
477 |
478 |       if not chunk_ids:
    |
help: Organize imports
    |
472 |     """chunk_id → (来源申报文件名, 切片类型)。命中属于哪份文档必须可见。"""
    -     from sqlalchemy import select
    -
473 |     from app.db.models.chunks import Chunk
474 |     from app.db.models.ingest import Document
475 +     from sqlalchemy import select
476 |
    |

BLE001 Do not catch blind exception: `Exception`
  --> scripts\run_integration.py:68:12
   |
66 |     try:
67 |         host, port = parse_host_port(database_url)
68 |     except Exception as exc:  # DSN 形态不确定，原因要原样带给用户
   |            ^^^^^^^^^
69 |         return False, f"DSN 无法解析：{type(exc).__name__}（检查连接地址格式）"
70 |     reason = probe_reachable(host, port, timeout_s=timeout_s)
   |

BLE001 Do not catch blind exception: `Exception`
  --> scripts\run_integration.py:85:12
   |
83 |         url = make_url(database_url)
84 |         return f"{url.host or '<missing-host>'}:{url.port or DEFAULT_PORT}/{url.database or ''}"
85 |     except Exception:
   |            ^^^^^^^^^
86 |         return "<invalid-dsn>"
   |

BLE001 Do not catch blind exception: `Exception`
   --> scripts\run_integration.py:128:12
    |
126 |     try:
127 |         database_url = EnvSettings().database_url
128 |     except Exception as exc:  # 缺 .env / 缺变量都归到"不可达"
    |            ^^^^^^^^^
129 |         reason = f"未配置 FINTRACE_DATABASE_URL（{type(exc).__name__}: {exc}）"
130 |         target = "backend/.env"
    |

Found 149 errors.
[*] 128 fixable with the `--fix` option.

```

## 扩大规则后的全量 Ruff 与格式门

- 开始时间（UTC）：`2026-09-29T12:48:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' 'scripts\dev.py' lint`
- 退出码：`0`

```text
All checks passed!
198 files already formatted
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts

```

## 向量、健康检查、配置与动态访问日志回归

- 开始时间（UTC）：`2026-09-29T12:48:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -q backend/tests/test_embed_store.py backend/tests/test_embedding_client.py backend/tests/test_health.py backend/tests/test_config.py backend/tests/test_trace.py backend/tests/test_lifecycle.py`
- 退出码：`0`

```text
........................................................................ [ 44%]
........................................................................ [ 88%]
..................                                                       [100%]
============================== warnings summary ===============================
backend\.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 向量、健康检查、配置与动态访问日志回归（精确计数）

- 开始时间（UTC）：`2026-09-29T12:48:28+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -o addopts= -q backend/tests/test_embed_store.py backend/tests/test_embedding_client.py backend/tests/test_health.py backend/tests/test_config.py backend/tests/test_trace.py backend/tests/test_lifecycle.py`
- 退出码：`0`

```text
........................................................................ [ 44%]
........................................................................ [ 88%]
..................                                                       [100%]
============================== warnings summary ===============================
backend\.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
162 passed, 1 warning in 7.14s

```

## 全量 mypy（新增契约与 rerank 健康接线后）

- 开始时间（UTC）：`2026-09-29T12:54:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m mypy --config-file backend/pyproject.toml backend/app backend/tests`
- 退出码：`1`

```text
backend\tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
scripts\p2_a_share_validation_probe.py:20: error: Cannot find implementation or library stub for module named "p2_fetch_a_share"  [import-not-found]
backend\tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_p2_validation_probes.py:16: error: Unused "type: ignore" comment  [unused-ignore]
backend\tests\test_p2_priority_probe.py:12: error: Unused "type: ignore" comment  [unused-ignore]
backend\tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_p2_fetch_a_share.py:15: error: Unused "type: ignore" comment  [unused-ignore]
scripts\p2_sse_xbrl_probe.py:21: error: Cannot find implementation or library stub for module named "p2_a_share_validation_probe"  [import-not-found]
scripts\p2_sse_xbrl_probe.py:21: note: See https://mypy.readthedocs.io/en/stable/running_mypy.html#missing-imports
scripts\p2_sse_xbrl_probe.py:24: error: Cannot find implementation or library stub for module named "p2_fetch_a_share"  [import-not-found]
backend\tests\test_facts_sse_xbrl.py:18: error: Unused "type: ignore" comment  [unused-ignore]
backend\tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
backend\tests\test_config.py:98: error: Unused "type: ignore" comment  [unused-ignore]
Found 8 errors in 7 files (checked 151 source files)

```

## 全量 mypy（脚本包导入修复后）

- 开始时间（UTC）：`2026-09-29T12:56:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m mypy`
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
tests\test_p2_validation_probes.py:16: error: Cannot find implementation or library stub for module named "scripts"  [import-not-found]
tests\test_p2_priority_probe.py:12: error: Cannot find implementation or library stub for module named "scripts"  [import-not-found]
tests\test_p2_fetch_a_share.py:15: error: Cannot find implementation or library stub for module named "scripts.p2_fetch_a_share"  [import-not-found]
tests\test_facts_sse_xbrl.py:18: error: Cannot find implementation or library stub for module named "scripts"  [import-not-found]
tests\test_facts_sse_xbrl.py:18: note: See https://mypy.readthedocs.io/en/stable/running_mypy.html#missing-imports
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 4 errors in 4 files (checked 151 source files)

```

## 全量 mypy（显式仓库根模块路径后）

- 开始时间（UTC）：`2026-09-29T12:56:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m mypy`
- 退出码：`0`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 151 source files

```

## 全量单元测试（架构审查最终候选）

- 开始时间（UTC）：`2026-09-29T12:57:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -o addopts= -q -m 'not integration'`
- 退出码：`0`

```text
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 76%]
........................................................................ [ 84%]
........................................................................ [ 92%]
............................................................             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
852 passed, 68 deselected, 1 warning in 61.33s (0:01:01)

```

## 全量真实 PostgreSQL 集成测试（最终候选）

- 开始时间（UTC）：`2026-09-29T12:58:43+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pytest -o addopts= -q -m integration`
- 退出码：`0`

```text
....................................................................     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
68 passed, 852 deselected, 1 warning in 145.98s (0:02:25)

```

## 指标字典规模核对

- 开始时间（UTC）：`2026-09-29T13:01:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'from app.facts.metric_dict import all_metrics; print(f'"'"'metric_count={len(all_metrics())}'"'"')'`
- 退出码：`0`

```text
metric_count=83

```

## 最终迁移链隔离往返与开发库 schema 对账

- 开始时间（UTC）：`2026-09-29T13:01:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' 'scripts\check_review_migration.py'`
- 退出码：`0`

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade eaf5d156c274 -> d9f4c045b163, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
开发库预检查：{'duplicate_table_ordinals': 0, 'duplicate_block_orders': 0, 'duplicate_intro_chunks': 0, 'invalid_facts': 0}
隔离 schema：完整升级、最后迁移降级、再次升级通过

```

## 最终统一质量门 dev.py check

- 开始时间（UTC）：`2026-09-29T13:01:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`0`

```text
All checks passed!
199 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 151 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 76%]
........................................................................ [ 84%]
........................................................................ [ 92%]
............................................................             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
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
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   128, 273-387, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    665   1840    206    86%
852 passed, 68 deselected, 1 warning in 110.46s (0:01:50)
....................................................................     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      7     38      4    92%   99, 169, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   128, 319-331, 368->371, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    412   1840    211    91%
68 passed, 852 deselected, 1 warning in 147.04s (0:02:27)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      7     38      4    92%   99, 169, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   128, 319-331, 368->371, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    412   1840    211    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 最终 pre-commit 全仓钩子

- 开始时间（UTC）：`2026-09-29T13:09:39+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pre_commit run --all-files`
- 退出码：`1`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Failed
- hook id: mixed-line-ending
- exit code: 1

backend/app/facts/extractor.py: fixed mixed line endings
backend/app/facts/llm_extractor.py: fixed mixed line endings
backend/app/facts/authority.py: fixed mixed line endings
backend/tests/test_facts_committer_integration.py: fixed mixed line endings
backend/app/facts/committer.py: fixed mixed line endings
backend/app/ingest/parser.py: fixed mixed line endings
backend/app/facts/calendar.py: fixed mixed line endings
backend/app/ingest/continuations.py: fixed mixed line endings

ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 最终 pre-commit 全仓钩子（换行修复后复跑）

- 开始时间（UTC）：`2026-09-29T13:13:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pre_commit run --all-files`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 最终 Git 差异空白检查

- 开始时间（UTC）：`2026-09-29T13:14:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git diff --check`
- 退出码：`0`

```text

```

## 最终审查文档链接与指标一致性

- 开始时间（UTC）：`2026-09-29T13:14:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'import re
from pathlib import Path

root = Path.cwd()
documents = [
    root / "review.md",
    root / "ARCHITECTURE.md",
    root / "ROADMAP.md",
    root / "docs/reviews/README.md",
    root / "docs/adr/0025-review-boundaries-and-source-contract.md",
    root / "docs/adr/0026-durable-workflow-semantics.md",
]
missing = []
checked = 0
for document in documents:
    for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
        target = raw_target.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        checked += 1
        candidate = (document.parent / target).resolve()
        if not candidate.exists():
            missing.append(f"{document.relative_to(root)} -> {target}")
assert not missing, "broken local links:\n" + "\n".join(missing)
readme = (root / "README.md").read_text(encoding="utf-8")
review = (root / "review.md").read_text(encoding="utf-8")
for expected in ("199 files already formatted", "151 source files", "852 passed", "68 passed", "5839 stmts"):
    assert expected in readme, f"README missing current metric: {expected}"
for expected in ("852 passed", "68 passed", "151 source files", "199 files already formatted"):
    assert expected in review, f"review missing current metric: {expected}"
print(f"checked_documents={len(documents)}")
print(f"checked_local_links={checked}")
print("current_metric_assertions=9")'`
- 退出码：`0`

```text
checked_documents=6
checked_local_links=98
current_metric_assertions=9

```

## 未跟踪交付文件与 README 的 pre-commit 检查

- 开始时间（UTC）：`2026-09-29T13:15:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pre_commit run --files README.md backend/app/embed/constants.py backend/app/facts/cninfo_snapshot.py backend/app/facts/sse_xbrl.py backend/app/ingest/periods.py backend/app/ingest/statements.py backend/migrations/versions/20260929_2000_eaf5d156c274_source_contracts.py backend/tests/test_facts_cninfo_snapshot.py backend/tests/test_facts_sse_xbrl.py backend/tests/test_p2_fetch_a_share.py backend/tests/test_p2_priority_probe.py backend/tests/test_p2_validation_probes.py backend/tests/test_review_regressions.py docs/adr/0025-review-boundaries-and-source-contract.md docs/adr/0026-durable-workflow-semantics.md docs/reviews/2026-09-29-full-review-checks.md docs/reviews/2026-09-29-p2-code-continuation.md docs/reviews/2026-09-29-p2-continuation-code-review.md review.md scripts/__init__.py scripts/check_review_migration.py scripts/p2_a_share_mismatch_audit.py scripts/p2_cninfo_snapshot_probe.py scripts/p2_hk_validation_probe.py scripts/p2_sse_xbrl_probe.py scripts/precommit_backend.py scripts/record_check.py`
- 退出码：`1`

```text
trim trailing whitespace.................................................Failed
- hook id: trailing-whitespace
- exit code: 1

Fixing docs/reviews/2026-09-29-full-review-checks.md
Fixing review.md

fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Failed
- hook id: mixed-line-ending
- exit code: 1

backend/app/ingest/statements.py: fixed mixed line endings
backend/app/ingest/periods.py: fixed mixed line endings
docs/reviews/2026-09-29-full-review-checks.md: fixed mixed line endings

ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 审查记录换行规范化

- 开始时间（UTC）：`2026-09-29T13:17:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'from pathlib import Path; p=Path("docs/reviews/2026-09-29-full-review-checks.md"); data=p.read_bytes(); normalized=data.replace(b"\r\n", b"\n").replace(b"\r", b"\n"); p.write_bytes(normalized); print(f"normalized_bytes={len(data)-len(normalized)}")'`
- 退出码：`0`

```text
normalized_bytes=36

```

## 未跟踪交付文件与 README 的 pre-commit 复跑

- 开始时间（UTC）：`2026-09-29T13:17:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m pre_commit run --files README.md backend/app/embed/constants.py backend/app/facts/cninfo_snapshot.py backend/app/facts/sse_xbrl.py backend/app/ingest/periods.py backend/app/ingest/statements.py backend/migrations/versions/20260929_2000_eaf5d156c274_source_contracts.py backend/tests/test_facts_cninfo_snapshot.py backend/tests/test_facts_sse_xbrl.py backend/tests/test_p2_fetch_a_share.py backend/tests/test_p2_priority_probe.py backend/tests/test_p2_validation_probes.py backend/tests/test_review_regressions.py docs/adr/0025-review-boundaries-and-source-contract.md docs/adr/0026-durable-workflow-semantics.md docs/reviews/2026-09-29-full-review-checks.md docs/reviews/2026-09-29-p2-code-continuation.md docs/reviews/2026-09-29-p2-continuation-code-review.md review.md scripts/__init__.py scripts/check_review_migration.py scripts/p2_a_share_mismatch_audit.py scripts/p2_cninfo_snapshot_probe.py scripts/p2_hk_validation_probe.py scripts/p2_sse_xbrl_probe.py scripts/precommit_backend.py scripts/record_check.py`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 最终审查文档链接与指标一致性复跑

- 开始时间（UTC）：`2026-09-29T13:18:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'import re
from pathlib import Path

root = Path.cwd()
documents = [
    root / "README.md",
    root / "review.md",
    root / "ARCHITECTURE.md",
    root / "ROADMAP.md",
    root / "docs/reviews/README.md",
    root / "docs/adr/0025-review-boundaries-and-source-contract.md",
    root / "docs/adr/0026-durable-workflow-semantics.md",
]
missing = []
checked = 0
for document in documents:
    for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
        target = raw_target.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        checked += 1
        candidate = (document.parent / target).resolve()
        if not candidate.exists():
            missing.append(f"{document.relative_to(root)} -> {target}")
assert not missing, "broken local links:\n" + "\n".join(missing)
readme = (root / "README.md").read_text(encoding="utf-8")
review = (root / "review.md").read_text(encoding="utf-8")
for expected in ("199 files already formatted", "151 source files", "852 passed", "68 passed", "5839 stmts"):
    assert expected in readme, f"README missing current metric: {expected}"
for expected in ("852 passed", "68 passed", "151 source files", "199 files already formatted"):
    assert expected in review, f"review missing current metric: {expected}"
print(f"checked_documents={len(documents)}")
print(f"checked_local_links={checked}")
print("current_metric_assertions=9")'`
- 退出码：`0`

```text
checked_documents=7
checked_local_links=122
current_metric_assertions=9

```

## 交付快照最终 Git 差异空白检查

- 开始时间（UTC）：`2026-09-29T13:18:43+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git diff --check`
- 退出码：`0`

```text

```

## 记录器 LF 契约验证

- 开始时间（UTC）：`2026-09-29T13:18:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'from pathlib import Path; p=Path("docs/reviews/2026-09-29-full-review-checks.md"); data=p.read_bytes(); assert b"\r" not in data, "review check log contains CR bytes"; print(f"lf_only_bytes={len(data)}")'`
- 退出码：`0`

```text
lf_only_bytes=303035

```

## 阶段验收标准重构的历史数据比例复算

- 开始时间（UTC）：`2026-09-29T13:24:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'from fractions import Fraction

metrics = {
    "p1_statement_location": Fraction(100, 102),
    "p1_classified_header_path": Fraction(51, 56),
    "p1_c_numeric_header_path": Fraction(879, 907),
    "p1_pdf_low_quality_flag_rate": Fraction(8338, 8953),
    "p2_main_returned_precision_raw": Fraction(88, 92),
    "p2_main_coverage": Fraction(92, 192),
    "p2_main_overall_exact_raw": Fraction(88, 192),
    "p2_main_returned_precision_after_restatement_review": Fraction(91, 92),
    "p2_all_returned_precision": Fraction(495, 508),
    "p2_all_coverage": Fraction(508, 1623),
    "p2_all_overall_exact": Fraction(495, 1623),
}
for name, value in metrics.items():
    print(f"{name}={value.numerator}/{value.denominator}={float(value) * 100:.4f}%")'`
- 退出码：`0`

```text
p1_statement_location=50/51=98.0392%
p1_classified_header_path=51/56=91.0714%
p1_c_numeric_header_path=879/907=96.9129%
p1_pdf_low_quality_flag_rate=8338/8953=93.1308%
p2_main_returned_precision_raw=22/23=95.6522%
p2_main_coverage=23/48=47.9167%
p2_main_overall_exact_raw=11/24=45.8333%
p2_main_returned_precision_after_restatement_review=91/92=98.9130%
p2_all_returned_precision=495/508=97.4409%
p2_all_coverage=508/1623=31.3001%
p2_all_overall_exact=165/541=30.4991%

```

## 90% 分支覆盖率新门复核

- 开始时间（UTC）：`2026-09-29T18:29:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -m coverage report --show-missing`
- 退出码：`2`

```text
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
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
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   128, 273-387, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    665   1840    206    86%
Coverage failure: total of 86 is less than fail-under=90

```

## P0-P8 验收契约与文档链接一致性

- 开始时间（UTC）：`2026-09-29T18:29:37+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'import re
from pathlib import Path

root = Path.cwd()
roadmap = (root / "ROADMAP.md").read_text(encoding="utf-8")
architecture = (root / "ARCHITECTURE.md").read_text(encoding="utf-8")
readme = (root / "README.md").read_text(encoding="utf-8")
todo = (root / "TODO.md").read_text(encoding="utf-8")
pyproject = (root / "backend/pyproject.toml").read_text(encoding="utf-8")
review = (root / "review.md").read_text(encoding="utf-8")
assert len(re.findall(r"^### Phase [0-8] ", roadmap, re.M)) == 9
assert len(re.findall(r"^#### 退出标准$", roadmap, re.M)) == 9
for token in (
    "p1-core-v1",
    "p2-gold-v1",
    "p3-retrieval-v1",
    "p5-rules-v1",
    "p6-gateway-v1",
    "returned_precision ≥99%",
    "coverage ≥96%",
    "end_to_end_exact ≥95%",
    "四个窗口各 10 次",
    "至少完成 4 组高价值消融",
):
    assert token in roadmap, f"ROADMAP missing contract token: {token}"
assert "fail_under = 90" in pyproject
assert "阈值 90%" in readme
assert "精确率 ≥99%、覆盖率 ≥96%、全分母 exact ≥95%" in todo
assert "精确率 ≥99%、覆盖率 ≥96% 和全分母 exact ≥95%" in review
assert "│   ├── rag/" not in architecture
assert (root / "docs/adr/0027-stage-acceptance-evidence-contract.md").exists()
assert (root / "docs/adr/0028-uv-lockfile-reproducibility.md").exists()
documents = [
    root / "README.md",
    root / "ROADMAP.md",
    root / "ARCHITECTURE.md",
    root / "TODO.md",
    root / "review.md",
    root / "docs/adr/README.md",
    root / "docs/adr/0027-stage-acceptance-evidence-contract.md",
    root / "docs/adr/0028-uv-lockfile-reproducibility.md",
    root / "docs/reviews/README.md",
    root / "docs/reviews/2026-09-30-stage-acceptance-redesign.md",
]
missing = []
links = 0
for document in documents:
    for raw in re.findall(r"\[[^\]]+\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
        target = raw.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        links += 1
        if not (document.parent / target).resolve().exists():
            missing.append(f"{document.relative_to(root)} -> {target}")
assert not missing, "broken links:\n" + "\n".join(missing)
print("phase_headings=9")
print("exit_standard_sections=9")
print("acceptance_contract_assertions=14")
print(f"checked_documents={len(documents)}")
print(f"checked_local_links={links}")'`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "<string>", line 25, in <module>
    assert token in roadmap, f"ROADMAP missing contract token: {token}"
           ^^^^^^^^^^^^^^^^
AssertionError: ROADMAP missing contract token: 四个窗口各 10 次

```

## P0-P8 验收契约与文档链接一致性（修正探针后）

- 开始时间（UTC）：`2026-09-29T18:30:05+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' -c 'import re
from pathlib import Path

root = Path.cwd()
roadmap = (root / "ROADMAP.md").read_text(encoding="utf-8")
architecture = (root / "ARCHITECTURE.md").read_text(encoding="utf-8")
readme = (root / "README.md").read_text(encoding="utf-8")
todo = (root / "TODO.md").read_text(encoding="utf-8")
pyproject = (root / "backend/pyproject.toml").read_text(encoding="utf-8")
review = (root / "review.md").read_text(encoding="utf-8")
assert len(re.findall(r"^### Phase [0-8] ", roadmap, re.M)) == 9
assert len(re.findall(r"^#### 退出标准$", roadmap, re.M)) == 9
for token in (
    "p1-core-v1",
    "p2-gold-v1",
    "p3-retrieval-v1",
    "p5-rules-v1",
    "p6-gateway-v1",
    "returned_precision ≥99%",
    "coverage ≥96%",
    "end_to_end_exact ≥95%",
    "四个窗口，各执行 10 次",
    "至少完成 4 组高价值消融",
):
    assert token in roadmap, f"ROADMAP missing contract token: {token}"
assert "fail_under = 90" in pyproject
assert "阈值 90%" in readme
assert "精确率 ≥99%、覆盖率 ≥96%、全分母 exact ≥95%" in todo
assert "精确率 ≥99%、覆盖率 ≥96% 和全分母 exact ≥95%" in review
assert "│   ├── rag/" not in architecture
assert (root / "docs/adr/0027-stage-acceptance-evidence-contract.md").exists()
assert (root / "docs/adr/0028-uv-lockfile-reproducibility.md").exists()
documents = [
    root / "README.md",
    root / "ROADMAP.md",
    root / "ARCHITECTURE.md",
    root / "TODO.md",
    root / "review.md",
    root / "docs/adr/README.md",
    root / "docs/adr/0027-stage-acceptance-evidence-contract.md",
    root / "docs/adr/0028-uv-lockfile-reproducibility.md",
    root / "docs/reviews/README.md",
    root / "docs/reviews/2026-09-30-stage-acceptance-redesign.md",
]
missing = []
links = 0
for document in documents:
    for raw in re.findall(r"\[[^\]]+\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
        target = raw.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        links += 1
        if not (document.parent / target).resolve().exists():
            missing.append(f"{document.relative_to(root)} -> {target}")
assert not missing, "broken links:\n" + "\n".join(missing)
print("phase_headings=9")
print("exit_standard_sections=9")
print("acceptance_contract_assertions=14")
print(f"checked_documents={len(documents)}")
print(f"checked_local_links={links}")'`
- 退出码：`0`

```text
phase_headings=9
exit_standard_sections=9
acceptance_contract_assertions=14
checked_documents=10
checked_local_links=202

```

## 验收标准重构后的完整质量门（覆盖率阈值 90%）

- 开始时间（UTC）：`2026-09-29T18:30:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`1`

```text
All checks passed!
199 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 151 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 76%]
........................................................................ [ 84%]
........................................................................ [ 92%]
............................................................             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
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
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   128, 273-387, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    665   1840    206    86%
852 passed, 68 deselected, 1 warning in 120.75s (0:02:00)
FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF     [100%]
================================== FAILURES ===================================
_ TestPendingSelection.test_pending_excludes_chunks_already_embedded_with_that_model _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253172BB3F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestPendingSelection object at 0x0000025314990F50>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317045FD0>

    async def test_pending_excludes_chunks_already_embedded_with_that_model(self, session):
        """anti-join 的两个方向都要成立：本模型已做 → 不挑；换模型 → 全部重挑。

        第二条是"换 embedding 模型后全量重建"的实现基础。若写成
        `NOT IN (SELECT chunk_id FROM chunk_embeddings)`，换模型后会一条都挑不出来，
        而且症状是"任务跑完了但什么都没做"—— 静默且难查。

        挑取按 doc_id 圈定：开发库里有链路评测落的真实年报全量切片，
        全局口径下"挑出来的集合"取决于库里还有什么，测试会跟着时好时坏。
        """
>       doc_id, chunk_ids = await _seed(session)
                            ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:148:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253172BB3F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestPendingSelection.test_limit_and_doc_filter ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371470>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestPendingSelection object at 0x0000025314991090>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531739E0D0>

    async def test_limit_and_doc_filter(self, session):
>       doc_id, chunk_ids = await _seed(session)
                            ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:161:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371470>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestPendingSelection.test_cursor_pages_through_pending_without_gaps _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372130>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestPendingSelection object at 0x0000025314979940>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531739F610>

    async def test_cursor_pages_through_pending_without_gaps(self, session):
        """keyset 游标翻页：拼起来与一次全量挑选完全一致，不重不漏。

        这是 R-16 的安全底线 —— 游标改的是"怎么翻页"，不许改"挑哪些"。
        """
>       doc_id, _ = await _seed(session)
                    ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:175:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372130>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestPendingSelection.test_cursor_resumes_after_processed_prefix _______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestPendingSelection object at 0x0000025314979E00>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176D2B10>

    async def test_cursor_resumes_after_processed_prefix(self, session):
        """断点续跑语义：处理完前 N 条后带游标续挑，只返回剩下的。

        对应正式向量化任务的中断恢复：已写向量的切片不该再进待办。
        """
>       doc_id, chunk_ids = await _seed(session)
                            ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:194:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ TestPendingSelection.test_pending_query_uses_the_cursor_index ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373030>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestPendingSelection object at 0x0000025314969250>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176288A0>

    async def test_pending_query_uses_the_cursor_index(self, session):
        """计划断言（R-16）：游标条件下不许再走 Seq Scan on chunks。

        小表上规划器天然选 Seq Scan（几行顺序扫更便宜），那不算缺陷；
        用 enable_seqscan=off 把"索引可用"确定性地钉出来 —— 与 HNSW 那组
        测试同一手法（见 TestCandidateSetContract 的注释）。EXPLAIN 跑的是
        `_pending_stmt` 现编译出来的语句，不是手写副本，不会与实现漂移。

        两种形态分别断言：不带 doc_id 时只有 (created_at, chunk_id) 索引能
        同时满足游标范围与排序，必须选它；带 doc_id 时规划器可能选
        ix_chunks_doc_id + Sort（先圈文档再排，小表上更便宜）—— 那也是
        索引路径，同样不许退化成全表扫。
        """
        from sqlalchemy.dialects import postgresql

        from app.embed.store import _pending_stmt

>       doc_id, _ = await _seed(session)
                    ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:235:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373030>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
____ TestUpsertIdempotency.test_second_upsert_updates_instead_of_inserting ____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372EB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestUpsertIdempotency object at 0x00000253149911D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317708290>

    async def test_second_upsert_updates_instead_of_inserting(self, session):
>       _, chunk_ids = await _seed(session)
                       ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:257:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372EB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestUpsertIdempotency.test_model_column_is_updated_on_conflict ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestUpsertIdempotency object at 0x0000025314991310>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317614D10>

    async def test_model_column_is_updated_on_conflict(self, session):
        """同一 chunk 换模型重算：仍然是一行，但 model 要跟着变。"""
>       _, chunk_ids = await _seed(session)
                       ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:275:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
______________ TestNearestAndIndex.test_nearest_orders_by_cosine ______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54330>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestNearestAndIndex object at 0x0000025314991450>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176169C0>

    async def test_nearest_orders_by_cosine(self, session):
>       _, chunk_ids = await _seed(session)
                       ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:287:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54330>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________________ TestNearestAndIndex.test_hnsw_index_is_usable ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170403F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestNearestAndIndex object at 0x0000025314991590>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253130E3A50>

    async def test_hnsw_index_is_usable(self, session):
        """禁用 SeqScan 后规划器必须能用上 HNSW 索引。

        不禁用时小表会走 Seq Scan（几行数据顺序扫更便宜），那不算缺陷；
        但"索引存在且可用"必须可验证 —— 否则它可能是一个建失败/建错算子的索引，
        而查询照样能返回结果（退化成全表扫描），直到数据量上来才暴露。
        """
>       _, chunk_ids = await _seed(session)
                       ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:305:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170403F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
___ TestNearestDocFilter.test_doc_filter_scopes_candidates_to_one_document ____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371CB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestNearestDocFilter object at 0x00000253149916D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253130AA050>

    async def test_doc_filter_scopes_candidates_to_one_document(self, session):
        """按 doc_id 圈定：别的文档里更近的向量不许漏进来。

        两条断言方向相反、合起来才证明"圈定"真的在起作用：
        不圈定时 B 的条目必须是全局第一（否则测试只是碰巧通过）；
        圈定到 A 时结果只能全部来自 A。
        """
>       doc_id_a, chunks_a = await _seed(session)
                             ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:328:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371CB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__ TestNearestDocFilter.test_doc_filter_with_no_vectors_is_empty_not_global ___

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestNearestDocFilter object at 0x0000025314991810>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176F0F50>

    async def test_doc_filter_with_no_vectors_is_empty_not_global(self, session):
        """不存在的 doc_id 返回空，而不是悄悄退化成全局检索。"""
>       doc_id_a, chunks_a = await _seed(session)
                             ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:354:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestCandidateSetContract.test_adequate_ef_search_returns_full_limit _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373570>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x0000025314991950>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531731AC60>

    async def test_adequate_ef_search_returns_full_limit(self, session):
>       doc_id = await self._prepare(session)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:436:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:429: in _prepare
    doc_id, _ = await _seed(session)
                ^^^^^^^^^^^^^^^^^^^^
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373570>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestCandidateSetContract.test_auto_parameters_return_full_limit _______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371E30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x0000025314991A90>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176B5E10>

    async def test_auto_parameters_return_full_limit(self, session):
        """自动参数（ef_search=max(2*limit,100) + 默认 relaxed_order）必须取满。

        这条是 2026-09-21 审查 R-11 的核心断言：修法之前自动值在真实库上
        实测只返 38/50（缺额与查询相关、间歇性），测试却只敢断言单调关系；
        iterative_scan 落地后它可以变成硬断言 —— 缺额不允许再悄悄通过。
        """
>       doc_id = await self._prepare(session)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:453:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:429: in _prepare
    doc_id, _ = await _seed(session)
                ^^^^^^^^^^^^^^^^^^^^
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371E30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_ TestCandidateSetContract.test_ef_search_bounds_the_candidate_set_without_iterative_scan _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x0000025314979F30>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253172AAEB0>
caplog = <_pytest.logging.LogCaptureFixture object at 0x0000025316F2A270>

    async def test_ef_search_bounds_the_candidate_set_without_iterative_scan(self, session, caplog):
        """旧行为（iterative_scan=off）钉死：ef_search 确实在控制探索宽度。

        同一构造三个档位：极小 → 严重缺额（且告警）；自动值介于两者之间。
        显式传 off 才有这个意义 —— 默认档下 iterative_scan 会绕过 ef_search
        继续探索（见下一条测试），那时 ef_search 只是起点不是上界。

        不断言自动值的绝对覆盖率：HNSW 建图有随机性，小图上 ef=200 的实测覆盖率
        在 75~98/200 之间波动（真实万行级库上 ef=200 对 LIMIT 100 是满的，
        见 docs/reviews/2026-09-20-p3-reranker-ab.md §2.2）。
        """
>       doc_id = await self._prepare(session)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:470:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:429: in _prepare
    doc_id, _ = await _seed(session)
                ^^^^^^^^^^^^^^^^^^^^
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_ TestCandidateSetContract.test_iterative_scan_fills_the_limit_where_ef_search_alone_cannot _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317370B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x000002531497A060>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025318A9BEE0>
caplog = <_pytest.logging.LogCaptureFixture object at 0x000002531739D090>

    async def test_iterative_scan_fills_the_limit_where_ef_search_alone_cannot(
        self, session, caplog
    ):
        """R-11 的机制证明：同一构造、同一 ef_search，off 缺额、relaxed 取满。

        ef_search=40 时索引扫描最多探索 40 个候选，LIMIT 100 必然凑不齐；
        iterative_scan 让扫描在过滤后继续，直到凑满。两个断言方向相反、
        合起来才证明"继续探索"真的是 iterative_scan 的功劳。
        """
>       doc_id = await self._prepare(session)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:511:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:429: in _prepare
    doc_id, _ = await _seed(session)
                ^^^^^^^^^^^^^^^^^^^^
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317370B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ TestCandidateSetContract.test_iterative_scan_guc_is_in_effect ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54FF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x0000025314999B50>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317A55490>

    async def test_iterative_scan_guc_is_in_effect(self, session):
        """SET LOCAL 真的被数据库接受了（不是"发了语句但 GUC 不存在"）。

        `current_setting` 在同一事务里读回刚设的值：这是"机制生效"与
        "语句发了但数据库不认"在数据上的分界线。
        """
>       doc_id = await self._prepare(session)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:538:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:429: in _prepare
    doc_id, _ = await _seed(session)
                ^^^^^^^^^^^^^^^^^^^^
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54FF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_ TestCandidateSetContract.test_failed_set_inside_savepoint_does_not_poison_the_transaction _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56670>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCandidateSetContract object at 0x00000253148CD7B0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317A55850>

    async def test_failed_set_inside_savepoint_does_not_poison_the_transaction(self, session):
        """降级路径依赖的机制：嵌套事务里的失败 SET 不会把外层事务拖死。

        PG 里事务内的错误会让整个事务进入"已中止"，后续语句全部失败 ——
        `_set_iterative_scan` 因此把 SET 包在 SAVEPOINT 里。这里用必然失败的
        SET（给整数 GUC 传非整数值）验证：回滚的只是嵌套事务，外层事务随后
        的查询照常工作。

        注意"库不支持该 GUC"本身**不会**走到这里：带点的名字不存在时 PG 只会
        建一个无害占位符（见 store.py 的 `_set_iterative_scan` docstring），
        所以这条测试证的是 except 分支真正依赖的那半机制。
        """
        with pytest.raises(SQLAlchemyError):
            async with session.begin_nested():
                # 用内置 GUC（必然已定义）构造必然失败的 SET：库未加载时
                # hnsw.* 也只是占位符，拿它构造不出失败
>               await session.execute(text("SET LOCAL enable_seqscan = 'maybe'"))

tests\test_embedding_store_integration.py:568:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1177: in _connection_for_bind
    conn = self._parent._connection_for_bind(
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56670>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____________ TestCascade.test_deleting_document_removes_vectors ______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170406F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_embedding_store_integration.TestCascade object at 0x0000025314991BD0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531704D2E0>

    async def test_deleting_document_removes_vectors(self, session):
        """切片可重建，向量跟随删除（FK ON DELETE CASCADE）。

        少了这条约束，"重跑摄取"会留下指向已删切片的孤儿向量；
        而孤儿向量的表现是"检索命中的 chunk 查不到正文"。
        """
>       doc_id, chunk_ids = await _seed(session)
                            ^^^^^^^^^^^^^^^^^^^^

tests\test_embedding_store_integration.py:582:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_embedding_store_integration.py:107: in _seed
    outcome = await store_document(session, data=html, result=result, filename=filename)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170406F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ test_higher_authority_supersedes_with_real_version_chain ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531701B490>

    async def test_higher_authority_supersedes_with_real_version_chain(session):
>       entity, doc, _ = await _seed(session, ("100", "200"))
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:58:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ test_batch_authority_is_independent_of_input_order[False] __________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173736F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317826490>
reverse = False

    @pytest.mark.parametrize("reverse", [False, True])
    async def test_batch_authority_is_independent_of_input_order(session, reverse):
>       entity, doc, _ = await _seed(session, ("100", "200"))
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:74:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173736F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ test_batch_authority_is_independent_of_input_order[True] ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025315E33DB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317826210>
reverse = True

    @pytest.mark.parametrize("reverse", [False, True])
    async def test_batch_authority_is_independent_of_input_order(session, reverse):
>       entity, doc, _ = await _seed(session, ("100", "200"))
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:74:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025315E33DB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ test_history_backfill_uses_cell_and_diagnoses_bad_coordinates ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A57270>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253176DF800>

    async def test_history_backfill_uses_cell_and_diagnoses_bad_coordinates(session):
>       entity, doc, _ = await _seed(session, ("100", "200"))
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:88:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A57270>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
______ TestCommitFactsOnRealDb.test_same_value_is_duplicate_not_conflict ______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56AF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314993110>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025318B335D0>

    async def test_same_value_is_duplicate_not_conflict(self, session):
        """P2-3：同身份同值 → duplicates，不是 conflicts；库里只有一行。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:183:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56AF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
____ TestCommitFactsOnRealDb.test_different_value_is_conflict_keeps_first _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314993250>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253179E6650>

    async def test_different_value_is_conflict_keeps_first(self, session):
        """同身份异值 → conflicts；先到者留下（值不翻）。"""
>       entity_id, doc_id, _cells = await _seed(session, ("4424900", "710044"))
                                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:204:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_ TestCommitFactsOnRealDb.test_existing_same_value_across_batches_is_duplicate _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54DB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314A450F0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317AE5780>

    async def test_existing_same_value_across_batches_is_duplicate(self, session):
        """跨批次：库里已有同值事实，再提交同样记 duplicates 而不是冲突。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:223:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A54DB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestCommitFactsOnRealDb.test_unresolvable_source_cell_lands_in_gaps _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56D30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314A456E0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317AE7460>

    async def test_unresolvable_source_cell_lands_in_gaps(self, session):
        """溯源失败 → fact_gaps，不写 facts（坐标 (99, 1) 不存在）。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:244:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56D30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ TestCommitFactsOnRealDb.test_fact_keeps_row_chunk_source ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253130C19B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314A7E7B0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317EAC1D0>

    async def test_fact_keeps_row_chunk_source(self, session):
        """事实必须回指同一表同一行的 canonical row chunk。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:260:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253130C19B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ TestCommitFactsOnRealDb.test_missing_row_chunk_lands_in_gaps _________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170430F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314A709E0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317EAFA10>

    async def test_missing_row_chunk_lands_in_gaps(self, session):
        """cell 存在但 row chunk 缺失时不得静默写入事实。"""
>       entity_id, doc_id, cells = await _seed(session)
                                   ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:278:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170430F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ TestCommitFactsOnRealDb.test_incomplete_caliber_lands_in_gaps ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173739F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestCommitFactsOnRealDb object at 0x0000025314A70D10>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317E79190>

    async def test_incomplete_caliber_lands_in_gaps(self, session):
        """口径不全 → fact_gaps（I5：缺口径不进 facts）。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:305:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173739F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
____ TestSameTransactionRerun.test_rerun_same_value_is_duplicate_not_crash ____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372370>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestSameTransactionRerun object at 0x0000025314993390>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317E7D310>

    async def test_rerun_same_value_is_duplicate_not_crash(self, session):
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:331:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317372370>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__ TestSameTransactionRerun.test_rerun_different_value_is_conflict_not_crash __

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371B30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestSameTransactionRerun object at 0x00000253149934D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317A7F3B0>

    async def test_rerun_different_value_is_conflict_not_crash(self, session):
        """同事务重跑异值 → 冲突拒收、先到者留下，而不是 flush 时崩。"""
>       entity_id, doc_id, _cells = await _seed(session, ("4424900", "710044"))
                                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:355:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317371B30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
____ TestGapIdempotency.test_repeated_incomplete_candidate_writes_one_gap _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55E30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestGapIdempotency object at 0x0000025314993610>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317A7F530>

    async def test_repeated_incomplete_candidate_writes_one_gap(self, session):
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:384:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55E30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_________ TestSourceMarking.test_explicit_marks_are_written_verbatim __________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56A30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestSourceMarking object at 0x0000025314993750>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317E46450>

    async def test_explicit_marks_are_written_verbatim(self, session):
        """候选显式给 inherited + year → 库里就是 inherited + year（不推导）。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:408:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56A30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestSourceMarking.test_unmarked_precision_lands_in_gap_not_guessed ______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56970>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestSourceMarking object at 0x0000025314993890>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317AAAE10>

    async def test_unmarked_precision_lands_in_gap_not_guessed(self, session):
        """没给 period_precision → gap；修复前会按 confidence 反推一个值。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:430:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A56970>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ TestSourceMarking.test_unmarked_unit_source_lands_in_gap ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A549F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestSourceMarking object at 0x0000025314A45810>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317E40110>

    async def test_unmarked_unit_source_lands_in_gap(self, session):
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:445:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A549F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ TestRecordExtractionGaps.test_gaps_land_with_their_source __________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestRecordExtractionGaps object at 0x00000253149939D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317AA06B0>

    async def test_gaps_land_with_their_source(self, session):
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:474:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
__________ TestRecordExtractionGaps.test_rerun_does_not_double_gaps ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373270>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestRecordExtractionGaps object at 0x0000025314993B10>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317AA3C50>

    async def test_rerun_does_not_double_gaps(self, session):
        """重跑同一文档：只补不删（fact_gaps 无唯一约束，F-07 待拍板）。"""
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:491:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373270>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
___________ TestRecordExtractionGaps.test_empty_gaps_writes_nothing ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170406F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestRecordExtractionGaps object at 0x0000025314A45940>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317E469F0>

    async def test_empty_gaps_writes_nothing(self, session):
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:504:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170406F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestRecordExtractionGaps.test_real_sample_extraction_gaps_all_land ______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025315E33F30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_committer_integration.TestRecordExtractionGaps object at 0x0000025314A45A70>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317408710>
samples_html = [WindowsPath('C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html/aapl-10k.htm'), WindowsPath('C....htm'), WindowsPath('C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/samples/html-new/amzn-10k.htm'), ...]

    async def test_real_sample_extraction_gaps_all_land(self, session, samples_html):
        """端到端形状：真实样本抽取层缺口数 == 落库 fact_gaps 行数。

        修复前这里是 121 → 0。样本来自 `var/samples/`（conftest 的
        `samples_html`），没有 samples_html 时跳过（CI 无样本目录）。
        """
        from app.facts.extractor import extract_facts
        from app.ingest.parser import parse_html_filing

        sample = next((p for p in samples_html if p.stem == "aapl-10k"), None)
        if sample is None:
            pytest.skip("本地无 aapl-10k 样本")
>       entity_id, doc_id, _cells = await _seed(session)
                                    ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_committer_integration.py:522:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_committer_integration.py:119: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025315E33F30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ test_partial_unique_upgrade_and_downgrade_in_isolated_schema _________

self = <sqlalchemy.engine.base.Connection object at 0x00000253147E34D0>
engine = Engine(postgresql+psycopg://postgres:***@192.168.100.128:5432/postgres)
connection = None, _has_events = None, _allow_revalidate = True
_allow_autobegin = True

    def __init__(
        self,
        engine: Engine,
        connection: Optional[PoolProxiedConnection] = None,
        _has_events: Optional[bool] = None,
        _allow_revalidate: bool = True,
        _allow_autobegin: bool = True,
    ):
        """Construct a new Connection."""
        self.engine = engine
        self.dialect = dialect = engine.dialect

        if connection is None:
            try:
>               self._dbapi_connection = engine.raw_connection()
                                         ^^^^^^^^^^^^^^^^^^^^^^^

.venv\Lib\site-packages\sqlalchemy\engine\base.py:144:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

cls = <class 'psycopg.Connection'>
conninfo = 'host=192.168.100.128 dbname=postgres user=postgres password=1234 port=5432 hostaddr=192.168.100.128'
autocommit = False, prepare_threshold = 5
context = <psycopg.adapt.AdaptersMap object at 0x000002531739DF90>
row_factory = None, cursor_factory = None
kwargs = {'host': '192.168.100.128', 'dbname': 'postgres', 'user': 'postgres', 'password': '1234', ...}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: bool = False,
        prepare_threshold: int | None = 5,
        context: AdaptContext | None = None,
        row_factory: RowFactory[Row] | None = None,
        cursor_factory: type[Cursor[Row]] | None = None,
        **kwargs: ConnParam,
    ) -> Self:
        """
        Connect to a database server and return a new `Connection` instance.
        """

        params = cls._get_connection_params(conninfo, **kwargs)
        timeout = timeout_from_conninfo(params)
        rv = None
        attempts = conninfo_attempts(params)
        conn_errors: list[tuple[e.Error, str]] = []
        for attempt in attempts:
            tdescr = (attempt.get("host"), attempt.get("port"), attempt.get("hostaddr"))
            descr = "host: %r, port: %r, hostaddr: %r" % tdescr
            logger.debug("connection attempt: %s", descr)
            try:
                conninfo = make_conninfo("", **attempt)
                gen = cls._connect_gen(conninfo, timeout=timeout)
                rv = waiting.wait_conn(gen, interval=_WAIT_INTERVAL)
            except e.Error as ex:
                logger.debug("connection failed: %s: %s", descr, str(ex))
                conn_errors.append((ex, descr))
            except e._NO_TRACEBACK as ex:
                raise ex.with_traceback(None)
            else:
                logger.debug("connection succeeded: %s", descr)
                break

        if not rv:
            last_ex = conn_errors[-1][0]
            if len(conn_errors) == 1:
>               raise last_ex.with_traceback(None)
E               psycopg.OperationalError: connection failed: connection to server at "192.168.100.128", port 5432 failed: server closed the connection unexpectedly
E               	This probably means the server terminated abnormally
E               	before or while processing the request.

.venv\Lib\site-packages\psycopg\connection.py:122: OperationalError

The above exception was the direct cause of the following exception:

    def test_partial_unique_upgrade_and_downgrade_in_isolated_schema():
        path = (
            Path(__file__).parents[1]
            / "migrations/versions/20260923_2030_a3f1c0de5b27_p2_f03_facts_partial_unique.py"
        )
        spec = importlib.util.spec_from_file_location("facts_partial_unique", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        schema = "p2_migration_" + uuid.uuid4().hex
        engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
        try:
>           with engine.connect() as connection, connection.begin() as transaction:
                 ^^^^^^^^^^^^^^^^

tests\test_facts_migration_integration.py:29:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:146: in __init__
    Connection._handle_dbapi_exception_noconnection(
.venv\Lib\site-packages\sqlalchemy\engine\base.py:2450: in _handle_dbapi_exception_noconnection
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

cls = <class 'psycopg.Connection'>
conninfo = 'host=192.168.100.128 dbname=postgres user=postgres password=1234 port=5432 hostaddr=192.168.100.128'
autocommit = False, prepare_threshold = 5
context = <psycopg.adapt.AdaptersMap object at 0x000002531739DF90>
row_factory = None, cursor_factory = None
kwargs = {'host': '192.168.100.128', 'dbname': 'postgres', 'user': 'postgres', 'password': '1234', ...}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: bool = False,
        prepare_threshold: int | None = 5,
        context: AdaptContext | None = None,
        row_factory: RowFactory[Row] | None = None,
        cursor_factory: type[Cursor[Row]] | None = None,
        **kwargs: ConnParam,
    ) -> Self:
        """
        Connect to a database server and return a new `Connection` instance.
        """

        params = cls._get_connection_params(conninfo, **kwargs)
        timeout = timeout_from_conninfo(params)
        rv = None
        attempts = conninfo_attempts(params)
        conn_errors: list[tuple[e.Error, str]] = []
        for attempt in attempts:
            tdescr = (attempt.get("host"), attempt.get("port"), attempt.get("hostaddr"))
            descr = "host: %r, port: %r, hostaddr: %r" % tdescr
            logger.debug("connection attempt: %s", descr)
            try:
                conninfo = make_conninfo("", **attempt)
                gen = cls._connect_gen(conninfo, timeout=timeout)
                rv = waiting.wait_conn(gen, interval=_WAIT_INTERVAL)
            except e.Error as ex:
                logger.debug("connection failed: %s: %s", descr, str(ex))
                conn_errors.append((ex, descr))
            except e._NO_TRACEBACK as ex:
                raise ex.with_traceback(None)
            else:
                logger.debug("connection succeeded: %s", descr)
                break

        if not rv:
            last_ex = conn_errors[-1][0]
            if len(conn_errors) == 1:
>               raise last_ex.with_traceback(None)
E               sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at "192.168.100.128", port 5432 failed: server closed the connection unexpectedly
E               	This probably means the server terminated abnormally
E               	before or while processing the request.
E               (Background on this error at: https://sqlalche.me/e/20/e3q8)

.venv\Lib\site-packages\psycopg\connection.py:122: OperationalError
___ test_p2_new_migrations_roundtrip_and_period_identity_in_isolated_schema ___

self = <sqlalchemy.engine.base.Connection object at 0x0000025318535F70>
engine = Engine(postgresql+psycopg://postgres:***@192.168.100.128:5432/postgres)
connection = None, _has_events = None, _allow_revalidate = True
_allow_autobegin = True

    def __init__(
        self,
        engine: Engine,
        connection: Optional[PoolProxiedConnection] = None,
        _has_events: Optional[bool] = None,
        _allow_revalidate: bool = True,
        _allow_autobegin: bool = True,
    ):
        """Construct a new Connection."""
        self.engine = engine
        self.dialect = dialect = engine.dialect

        if connection is None:
            try:
>               self._dbapi_connection = engine.raw_connection()
                                         ^^^^^^^^^^^^^^^^^^^^^^^

.venv\Lib\site-packages\sqlalchemy\engine\base.py:144:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

cls = <class 'psycopg.Connection'>
conninfo = 'host=192.168.100.128 dbname=postgres user=postgres password=1234 port=5432 hostaddr=192.168.100.128'
autocommit = False, prepare_threshold = 5
context = <psycopg.adapt.AdaptersMap object at 0x0000025317931310>
row_factory = None, cursor_factory = None
kwargs = {'host': '192.168.100.128', 'dbname': 'postgres', 'user': 'postgres', 'password': '1234', ...}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: bool = False,
        prepare_threshold: int | None = 5,
        context: AdaptContext | None = None,
        row_factory: RowFactory[Row] | None = None,
        cursor_factory: type[Cursor[Row]] | None = None,
        **kwargs: ConnParam,
    ) -> Self:
        """
        Connect to a database server and return a new `Connection` instance.
        """

        params = cls._get_connection_params(conninfo, **kwargs)
        timeout = timeout_from_conninfo(params)
        rv = None
        attempts = conninfo_attempts(params)
        conn_errors: list[tuple[e.Error, str]] = []
        for attempt in attempts:
            tdescr = (attempt.get("host"), attempt.get("port"), attempt.get("hostaddr"))
            descr = "host: %r, port: %r, hostaddr: %r" % tdescr
            logger.debug("connection attempt: %s", descr)
            try:
                conninfo = make_conninfo("", **attempt)
                gen = cls._connect_gen(conninfo, timeout=timeout)
                rv = waiting.wait_conn(gen, interval=_WAIT_INTERVAL)
            except e.Error as ex:
                logger.debug("connection failed: %s: %s", descr, str(ex))
                conn_errors.append((ex, descr))
            except e._NO_TRACEBACK as ex:
                raise ex.with_traceback(None)
            else:
                logger.debug("connection succeeded: %s", descr)
                break

        if not rv:
            last_ex = conn_errors[-1][0]
            if len(conn_errors) == 1:
>               raise last_ex.with_traceback(None)
E               psycopg.OperationalError: connection failed: connection to server at "192.168.100.128", port 5432 failed: server closed the connection unexpectedly
E               	This probably means the server terminated abnormally
E               	before or while processing the request.

.venv\Lib\site-packages\psycopg\connection.py:122: OperationalError

The above exception was the direct cause of the following exception:

    def test_p2_new_migrations_roundtrip_and_period_identity_in_isolated_schema():
        paths = [
            "20260928_2230_b7d2a023f941_fact_authority.py",
            "20260928_2330_c8e3b034a052_fact_period_identity.py",
            "20260928_2340_d9f4c045b163_xbrl_period_identity.py",
        ]
        modules = []
        for index, filename in enumerate(paths):
            path = Path(__file__).parents[1] / "migrations/versions" / filename
            spec = importlib.util.spec_from_file_location(f"p2_new_{index}", path)
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules.append(module)
        engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
        schema = "p2_migration_" + uuid.uuid4().hex
        try:
>           with engine.connect() as connection, connection.begin() as transaction:
                 ^^^^^^^^^^^^^^^^

tests\test_facts_migration_integration.py:85:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:146: in __init__
    Connection._handle_dbapi_exception_noconnection(
.venv\Lib\site-packages\sqlalchemy\engine\base.py:2450: in _handle_dbapi_exception_noconnection
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

cls = <class 'psycopg.Connection'>
conninfo = 'host=192.168.100.128 dbname=postgres user=postgres password=1234 port=5432 hostaddr=192.168.100.128'
autocommit = False, prepare_threshold = 5
context = <psycopg.adapt.AdaptersMap object at 0x0000025317931310>
row_factory = None, cursor_factory = None
kwargs = {'host': '192.168.100.128', 'dbname': 'postgres', 'user': 'postgres', 'password': '1234', ...}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: bool = False,
        prepare_threshold: int | None = 5,
        context: AdaptContext | None = None,
        row_factory: RowFactory[Row] | None = None,
        cursor_factory: type[Cursor[Row]] | None = None,
        **kwargs: ConnParam,
    ) -> Self:
        """
        Connect to a database server and return a new `Connection` instance.
        """

        params = cls._get_connection_params(conninfo, **kwargs)
        timeout = timeout_from_conninfo(params)
        rv = None
        attempts = conninfo_attempts(params)
        conn_errors: list[tuple[e.Error, str]] = []
        for attempt in attempts:
            tdescr = (attempt.get("host"), attempt.get("port"), attempt.get("hostaddr"))
            descr = "host: %r, port: %r, hostaddr: %r" % tdescr
            logger.debug("connection attempt: %s", descr)
            try:
                conninfo = make_conninfo("", **attempt)
                gen = cls._connect_gen(conninfo, timeout=timeout)
                rv = waiting.wait_conn(gen, interval=_WAIT_INTERVAL)
            except e.Error as ex:
                logger.debug("connection failed: %s: %s", descr, str(ex))
                conn_errors.append((ex, descr))
            except e._NO_TRACEBACK as ex:
                raise ex.with_traceback(None)
            else:
                logger.debug("connection succeeded: %s", descr)
                break

        if not rv:
            last_ex = conn_errors[-1][0]
            if len(conn_errors) == 1:
>               raise last_ex.with_traceback(None)
E               sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at "192.168.100.128", port 5432 failed: server closed the connection unexpectedly
E               	This probably means the server terminated abnormally
E               	before or while processing the request.
E               (Background on this error at: https://sqlalche.me/e/20/e3q8)

.venv\Lib\site-packages\psycopg\connection.py:122: OperationalError
____________ test_candidate_value_must_equal_its_real_source_cell _____________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971470>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253185ACBF0>

    async def test_candidate_value_must_equal_its_real_source_cell(session):
>       entity, doc, _, table = await seed(session)
                                ^^^^^^^^^^^^^^^^^^^

tests\test_facts_pipeline_integration.py:77:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_pipeline_integration.py:64: in seed
    stored = await store_document(
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971470>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_________ test_real_pipeline_preserves_cell_value_and_computes_ratio __________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253185AED50>

    async def test_real_pipeline_preserves_cell_value_and_computes_ratio(session):
>       entity, doc, parsed, _ = await seed(session)
                                 ^^^^^^^^^^^^^^^^^^^

tests\test_facts_pipeline_integration.py:91:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_pipeline_integration.py:64: in seed
    stored = await store_document(
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____________ test_quarter_and_year_with_same_end_remain_separate _____________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972070>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531757A750>

    async def test_quarter_and_year_with_same_end_remain_separate(session):
>       entity, doc, _, table = await seed(session)
                                ^^^^^^^^^^^^^^^^^^^

tests\test_facts_pipeline_integration.py:142:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_pipeline_integration.py:64: in seed
    stored = await store_document(
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972070>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
______ test_rebuild_keeps_fact_chunk_identity_and_rejects_changed_source ______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253130C19B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253179B4110>

    async def test_rebuild_keeps_fact_chunk_identity_and_rejects_changed_source(session):
>       entity, doc, parsed, table = await seed(session)
                                     ^^^^^^^^^^^^^^^^^^^

tests\test_facts_pipeline_integration.py:175:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_pipeline_integration.py:64: in seed
    stored = await store_document(
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253130C19B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_________ TestQueryFactsOnRealDb.test_scope_filter_separates_calibers _________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170407B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314ECDE50>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317536390>

    async def test_scope_filter_separates_calibers(self, session):
        """合并口径与母公司口径必须可分开（P2-1 的原始痛点）。"""
>       entity_id, cell_id, _ordinal = await _seed(session)
                                       ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:118:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170407B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____________ TestQueryFactsOnRealDb.test_period_filter_and_order _____________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317370AB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314ECDF90>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175377D0>

    async def test_period_filter_and_order(self, session):
        """多期间时 period_end 倒序，且 period_end 过滤精确生效。"""
>       entity_id, cell_id, _ordinal = await _seed(session)
                                       ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:141:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317370AB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestQueryFactsOnRealDb.test_superseded_hidden_unless_requested ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314ED9350>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253173C97F0>

    async def test_superseded_hidden_unless_requested(self, session):
        """旧事实（superseded_by 非空）默认不可见；显式要才返回。"""
>       entity_id, cell_id, _ordinal = await _seed(session)
                                       ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:165:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55FB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestQueryFactsOnRealDb.test_same_identity_supersede_is_writable _______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972970>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314ED9480>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175B4950>

    async def test_same_identity_supersede_is_writable(self, session):
        """F-03：更正公告（同身份版本链）现在写得进去。

        失败样例（修复前真实输出）：同身份插新行即
        `UniqueViolationError ... uq_facts_identity` —— 版本链的写入路径
        根本不存在。现有 `test_superseded_hidden_unless_requested` 用不同
        period_end 造旧/新两行，绕开了身份碰撞，从没测过这条路径。
        """
>       entity_id, cell_id, _ordinal = await _seed(session)
                                       ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:198:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972970>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____ TestQueryFactsOnRealDb.test_second_live_row_still_violates_identity _____

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970C30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314F23BF0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175B6A50>

    async def test_second_live_row_still_violates_identity(self, session):
        """对照：未取代的同身份第二行仍然被唯一索引拒（防线没被部分索引拆掉）。"""
>       entity_id, cell_id, _ordinal = await _seed(session)
                                       ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:236:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970C30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________ TestQueryFactsOnRealDb.test_source_traceback_resolves_to_cell ________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314E7F570>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175A5D30>

    async def test_source_traceback_resolves_to_cell(self, session):
        """坐标回读：source_cell_id 必须指向 table_cells 里真实存在的那一格。"""
>       entity_id, cell_id, ordinal = await _seed(session)
                                      ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:246:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970930>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________________ TestQueryFactsOnRealDb.test_resolve_entity_id ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972DF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_facts_query_integration.TestQueryFactsOnRealDb object at 0x0000025314E7F680>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175406B0>

    async def test_resolve_entity_id(self, session):
>       entity_id, _cell_id, _ordinal = await _seed(session)
                                        ^^^^^^^^^^^^^^^^^^^^

tests\test_facts_query_integration.py:257:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_facts_query_integration.py:57: in _seed
    await seed_metric_dict(session)
app\facts\committer.py:117: in seed_metric_dict
    result = await session.execute(
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317972DF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestIdempotency.test_second_store_of_same_bytes_is_deduplicated _______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179731B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIdempotency object at 0x000002531506BED0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531756A2D0>

    async def test_second_store_of_same_bytes_is_deduplicated(self, session):
        result = parse_document(FILING, filename="bs.htm")

>       first = await store_document(session, data=FILING, result=result, filename="bs.htm")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:100:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179731B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestIdempotency.test_html_document_has_no_pages _______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIdempotency object at 0x00000253151082D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175A5D90>

    async def test_html_document_has_no_pages(self, session):
        """HTML 申报没有页的概念：占位页（page_no=0）不能落库。"""
        result = parse_document(FILING, filename="bs.htm")
>       outcome = await store_document(session, data=FILING, result=result)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:116:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253173737B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
______ TestIdempotency.test_cells_are_addressable_by_logical_coordinates ______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170401B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIdempotency object at 0x00000253150DD220>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253179B4110>

    async def test_cells_are_addressable_by_logical_coordinates(self, session):
        result = parse_document(FILING, filename="bs.htm")
>       outcome = await store_document(session, data=FILING, result=result)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:122:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170401B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestVersionChain.test_supersedes_bumps_version ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170403F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestVersionChain object at 0x0000025315108410>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317590470>

    async def test_supersedes_bumps_version(self, session):
        result = parse_document(FILING, filename="bs.htm")
>       original = await store_document(session, data=FILING, result=result, filename="bs.htm")
                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:149:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253170403F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
___________ TestVersionChain.test_unknown_supersedes_id_is_rejected ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317973C30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestVersionChain object at 0x0000025315108550>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317EA0710>

    async def test_unknown_supersedes_id_is_rejected(self, session):
        result = parse_document(FILING, filename="bs.htm")
        with pytest.raises(ValueError, match="不存在"):
>           await store_document(
                session,
                data=FILING,
                result=result,
                supersedes_id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
            )

tests\test_ingest_store_integration.py:174:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317973C30>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______ TestIngestJobs.test_second_active_job_for_same_file_is_rejected _______

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317973AB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIngestJobs object at 0x0000025315108690>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317EA3C50>

    async def test_second_active_job_for_same_file_is_rejected(self, session):
        file_hash = "a" * 64
        session.add(IngestJob(file_hash=file_hash, status=JobStatus.RUNNING, stage=JobStage.PARSE))
>       await session.flush()

tests\test_ingest_store_integration.py:188:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:69: in save_obj
    ) in _organize_states_for_save(base_mapper, states, uowtransaction):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:224: in _organize_states_for_save
    for state, dict_, mapper, connection in _connections_for_states(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:1760: in _connections_for_states
    connection = uowtransaction.transaction.connection(base_mapper)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in connection
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1041: in connection
    return self._connection_for_bind(bind, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1177: in _connection_for_bind
    conn = self._parent._connection_for_bind(
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317973AB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_________ TestIngestJobs.test_new_job_allowed_after_previous_finished _________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIngestJobs object at 0x00000253151087D0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253181087D0>

    async def test_new_job_allowed_after_previous_finished(self, session):
        file_hash = "b" * 64
        session.add(
            IngestJob(
                file_hash=file_hash,
                status=JobStatus.SUCCEEDED,
                stage=JobStage.EMBED,
                finished_at=datetime.now(UTC),
            )
        )
>       await session.flush()

tests\test_ingest_store_integration.py:209:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:69: in save_obj
    ) in _organize_states_for_save(base_mapper, states, uowtransaction):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:224: in _organize_states_for_save
    for state, dict_, mapper, connection in _connections_for_states(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:1760: in _connections_for_states
    connection = uowtransaction.transaction.connection(base_mapper)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in connection
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1041: in connection
    return self._connection_for_bind(bind, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1177: in _connection_for_bind
    conn = self._parent._connection_for_bind(
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317970B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________________ TestIngestJobs.test_progress_jsonb_round_trip ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971CB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIngestJobs object at 0x00000253150DD350>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317B6C0B0>

    async def test_progress_jsonb_round_trip(self, session):
        job = IngestJob(
            file_hash="c" * 64,
            status=JobStatus.RUNNING,
            stage=JobStage.CHUNK,
            progress={
                "parse": {"processed": 93, "total": 93},
                "chunk": {"processed": 120, "total": 480},
            },
        )
        session.add(job)
>       await session.flush()

tests\test_ingest_store_integration.py:229:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:69: in save_obj
    ) in _organize_states_for_save(base_mapper, states, uowtransaction):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:224: in _organize_states_for_save
    for state, dict_, mapper, connection in _connections_for_states(
.venv\Lib\site-packages\sqlalchemy\orm\persistence.py:1760: in _connections_for_states
    connection = uowtransaction.transaction.connection(base_mapper)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in connection
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1041: in connection
    return self._connection_for_bind(bind, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1177: in _connection_for_bind
    conn = self._parent._connection_for_bind(
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971CB0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
___________ TestIngestJobs.test_invalid_status_is_rejected_by_check ___________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971830>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestIngestJobs object at 0x00000253150DD480>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253175ACBF0>

    async def test_invalid_status_is_rejected_by_check(self, session):
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
>               await session.execute(
                    text(
                        "insert into ingest_jobs (file_hash, status) values (:h, 'not_a_status')"
                    ).bindparams(h="d" * 64)
                )

tests\test_ingest_store_integration.py:238:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:449: in execute
    result = await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2373: in execute
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1177: in _connection_for_bind
    conn = self._parent._connection_for_bind(
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317971830>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestChunks.test_chunks_are_stored_with_document _______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253180909F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestChunks object at 0x0000025315108910>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253178BD5B0>

    async def test_chunks_are_stored_with_document(self, session):
        result = parse_document(FILING, filename="bs.htm")
>       outcome = await store_document(session, data=FILING, result=result, filename="bs.htm")
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:250:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253180909F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestChunks.test_dedup_does_not_duplicate_chunks _______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317040330>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestChunks object at 0x0000025315108A50>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317593650>

    async def test_dedup_does_not_duplicate_chunks(self, session):
        result = parse_document(FILING, filename="bs.htm")
>       first = await store_document(session, data=FILING, result=result, filename="bs.htm")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:270:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317040330>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_______________ TestChunks.test_real_filing_chunk_counts_match ________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55BF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestChunks object at 0x00000253150DD6E0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253178BCF50>

    async def test_real_filing_chunk_counts_match(self, session):
        """真实年报（aapl-10k）：三类片计数一致——row/intro/text。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
>       await _clear_existing_document(session, data)

tests\test_ingest_store_integration.py:279:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_ingest_store_integration.py:91: in _clear_existing_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317A55BF0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
________________ TestChunks.test_text_chunks_carry_block_span _________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestChunks object at 0x00000253150DD810>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x0000025317829BB0>

    async def test_text_chunks_carry_block_span(self, session):
        """text 片的块跨度落库后可查（2026-09-21 审查 R-15）。

        验三件事：① text 片的 min/max_block_order 非空且与 blocks 表里的
        order_index 范围对得上（按跨度取块能取回非空集合）；② row/intro 片
        跨度为 NULL（只有 text 片跨块）；③ block_id 仍恒 NULL（单值 FK 表达
        不了范围，这是设计而非遗漏）。
        """
        html = (
            "<html><body><h1>ITEM 1. BUSINESS</h1>"
            "<p>第一段正文，讲公司做什么。</p><p>第二段正文，接着讲。</p>"
            "<h2>OVERVIEW</h2><p>第三段正文，在二级标题下。</p>"
            "<table><tr><td></td><td>2025</td></tr>"
            "<tr><td>Revenue</td><td>1,234</td></tr></table></body></html>"
        ).encode()
        result = parse_document(html, filename="span.htm")
>       outcome = await store_document(session, data=html, result=result, filename="span.htm")
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:310:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x0000025317373B70>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
____________ TestPdfPages.test_pdf_pages_are_stored_with_geometry _____________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179710B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestPdfPages object at 0x0000025315108CD0>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531781F5F0>

    async def test_pdf_pages_are_stored_with_geometry(self, session):
        """PDF 路径要落 `pages`（HTML 源不落）—— 页宽高是高亮坐标换算的基准。"""
        import pymupdf

        doc = pymupdf.open()
        for index in range(2):
            page = doc.new_page()
            page.insert_text((72, 72), f"Page {index + 1} with 1,234")
        data = doc.tobytes()
        doc.close()

        result = parse_document(data, filename="tiny.pdf")
>       outcome = await store_document(session, data=data, result=result, filename="tiny.pdf")
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_store_integration.py:381:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\store.py:275: in store_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179710B0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
---------------------------- Captured stdout call -----------------------------
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
_________________ TestRealFiling.test_apple_filing_round_trip _________________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179730F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestRealFiling object at 0x0000025315108E10>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000002531756CA70>

    @pytest.mark.skipif(
        not (SAMPLES / "aapl-10k.htm").exists(), reason="需要 backend/var/samples 里的真实样本"
    )
    async def test_apple_filing_round_trip(self, session):
        """真实年报（13k 格）：落库计数一致，且三大表能被 SQL 查回来。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
>       await _clear_existing_document(session, data)

tests\test_ingest_store_integration.py:403:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_ingest_store_integration.py:91: in _clear_existing_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179730F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
_____________ TestRealFiling.test_apple_filing_blocks_are_stored ______________

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179724F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
>           return ov.getresult()
                   ^^^^^^^^^^^^^^
E           OSError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:463: OSError

During handling of the above exception, another exception occurred:

self = <tests.test_ingest_store_integration.TestRealFiling object at 0x0000025315108F50>
session = <sqlalchemy.ext.asyncio.session.AsyncSession object at 0x00000253180CCE30>

    async def test_apple_filing_blocks_are_stored(self, session):
        """版面块随文档落库：aapl 申报无 heading 标签 → 标题树为空是设计行为。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
>       await _clear_existing_document(session, data)

tests\test_ingest_store_integration.py:428:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests\test_ingest_store_integration.py:91: in _clear_existing_document
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:505: in scalar
    return await greenlet_spawn(
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:201: in greenlet_spawn
    result = context.throw(*sys.exc_info())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2421: in scalar
    return self._execute_internal(
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2261: in _execute_internal
    conn = self._connection_for_bind(bind)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:2113: in _connection_for_bind
    return trans._connection_for_bind(engine, execution_options)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<string>:2: in _connection_for_bind
    ???
.venv\Lib\site-packages\sqlalchemy\orm\state_changes.py:137: in _go
    ret_value = fn(self, *arg, **kw)
                ^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\orm\session.py:1191: in _connection_for_bind
    conn = bind.connect()
           ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3295: in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:144: in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\base.py:3319: in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:448: in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:1290: in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:712: in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:178: in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\impl.py:176: in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:389: in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\pool\base.py:674: in __init__
    self.__connect()
.venv\Lib\site-packages\sqlalchemy\pool\base.py:900: in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
.venv\Lib\site-packages\sqlalchemy\pool\base.py:896: in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\create.py:667: in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\engine\default.py:630: in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:955: in connect
    await_only(creator_fn(*arg, **kw)),
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connection.py:2443: in connect
    return await connect_utils._connect(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1249: in _connect
    raise last_error or exceptions.TargetServerAttributeNotMatched(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1218: in _connect
    conn = await _connect_addr(
.venv\Lib\site-packages\asyncpg\connect_utils.py:1054: in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:1099: in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
.venv\Lib\site-packages\asyncpg\connect_utils.py:977: in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\proactor_events.py:286: in _loop_reading
    length = fut.result()
             ^^^^^^^^^^^^
D:\develop\Miniconda3\Lib\asyncio\windows_events.py:804: in _poll
    value = callback(transferred, key, ov)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

trans = 0, key = 0, ov = <_overlapped.Overlapped object at 0x00000253179724F0>

    @staticmethod
    def finish_socket_func(trans, key, ov):
        try:
            return ov.getresult()
        except OSError as exc:
            if exc.winerror in (_overlapped.ERROR_NETNAME_DELETED,
                                _overlapped.ERROR_OPERATION_ABORTED):
>               raise ConnectionResetError(*exc.args)
E               ConnectionResetError: [WinError 64] 指定的网络名不再可用。

D:\develop\Miniconda3\Lib\asyncio\windows_events.py:467: ConnectionResetError
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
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
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    107     48      0    21%   93, 123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      7     38      4    92%   99, 169, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     44     38      1    59%   128, 276-387, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    653   1840    204    86%
=========================== short test summary info ===========================
FAILED tests/test_embedding_store_integration.py::TestPendingSelection::test_pending_excludes_chunks_already_embedded_with_that_model
FAILED tests/test_embedding_store_integration.py::TestPendingSelection::test_limit_and_doc_filter
FAILED tests/test_embedding_store_integration.py::TestPendingSelection::test_cursor_pages_through_pending_without_gaps
FAILED tests/test_embedding_store_integration.py::TestPendingSelection::test_cursor_resumes_after_processed_prefix
FAILED tests/test_embedding_store_integration.py::TestPendingSelection::test_pending_query_uses_the_cursor_index
FAILED tests/test_embedding_store_integration.py::TestUpsertIdempotency::test_second_upsert_updates_instead_of_inserting
FAILED tests/test_embedding_store_integration.py::TestUpsertIdempotency::test_model_column_is_updated_on_conflict
FAILED tests/test_embedding_store_integration.py::TestNearestAndIndex::test_nearest_orders_by_cosine
FAILED tests/test_embedding_store_integration.py::TestNearestAndIndex::test_hnsw_index_is_usable
FAILED tests/test_embedding_store_integration.py::TestNearestDocFilter::test_doc_filter_scopes_candidates_to_one_document
FAILED tests/test_embedding_store_integration.py::TestNearestDocFilter::test_doc_filter_with_no_vectors_is_empty_not_global
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_adequate_ef_search_returns_full_limit
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_auto_parameters_return_full_limit
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_ef_search_bounds_the_candidate_set_without_iterative_scan
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_iterative_scan_fills_the_limit_where_ef_search_alone_cannot
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_iterative_scan_guc_is_in_effect
FAILED tests/test_embedding_store_integration.py::TestCandidateSetContract::test_failed_set_inside_savepoint_does_not_poison_the_transaction
FAILED tests/test_embedding_store_integration.py::TestCascade::test_deleting_document_removes_vectors
FAILED tests/test_facts_committer_integration.py::test_higher_authority_supersedes_with_real_version_chain
FAILED tests/test_facts_committer_integration.py::test_batch_authority_is_independent_of_input_order[False]
FAILED tests/test_facts_committer_integration.py::test_batch_authority_is_independent_of_input_order[True]
FAILED tests/test_facts_committer_integration.py::test_history_backfill_uses_cell_and_diagnoses_bad_coordinates
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_same_value_is_duplicate_not_conflict
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_different_value_is_conflict_keeps_first
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_existing_same_value_across_batches_is_duplicate
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_unresolvable_source_cell_lands_in_gaps
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_fact_keeps_row_chunk_source
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_missing_row_chunk_lands_in_gaps
FAILED tests/test_facts_committer_integration.py::TestCommitFactsOnRealDb::test_incomplete_caliber_lands_in_gaps
FAILED tests/test_facts_committer_integration.py::TestSameTransactionRerun::test_rerun_same_value_is_duplicate_not_crash
FAILED tests/test_facts_committer_integration.py::TestSameTransactionRerun::test_rerun_different_value_is_conflict_not_crash
FAILED tests/test_facts_committer_integration.py::TestGapIdempotency::test_repeated_incomplete_candidate_writes_one_gap
FAILED tests/test_facts_committer_integration.py::TestSourceMarking::test_explicit_marks_are_written_verbatim
FAILED tests/test_facts_committer_integration.py::TestSourceMarking::test_unmarked_precision_lands_in_gap_not_guessed
FAILED tests/test_facts_committer_integration.py::TestSourceMarking::test_unmarked_unit_source_lands_in_gap
FAILED tests/test_facts_committer_integration.py::TestRecordExtractionGaps::test_gaps_land_with_their_source
FAILED tests/test_facts_committer_integration.py::TestRecordExtractionGaps::test_rerun_does_not_double_gaps
FAILED tests/test_facts_committer_integration.py::TestRecordExtractionGaps::test_empty_gaps_writes_nothing
FAILED tests/test_facts_committer_integration.py::TestRecordExtractionGaps::test_real_sample_extraction_gaps_all_land
FAILED tests/test_facts_migration_integration.py::test_partial_unique_upgrade_and_downgrade_in_isolated_schema
FAILED tests/test_facts_migration_integration.py::test_p2_new_migrations_roundtrip_and_period_identity_in_isolated_schema
FAILED tests/test_facts_pipeline_integration.py::test_candidate_value_must_equal_its_real_source_cell
FAILED tests/test_facts_pipeline_integration.py::test_real_pipeline_preserves_cell_value_and_computes_ratio
FAILED tests/test_facts_pipeline_integration.py::test_quarter_and_year_with_same_end_remain_separate
FAILED tests/test_facts_pipeline_integration.py::test_rebuild_keeps_fact_chunk_identity_and_rejects_changed_source
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_scope_filter_separates_calibers
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_period_filter_and_order
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_superseded_hidden_unless_requested
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_same_identity_supersede_is_writable
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_second_live_row_still_violates_identity
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_source_traceback_resolves_to_cell
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_resolve_entity_id
FAILED tests/test_ingest_store_integration.py::TestIdempotency::test_second_store_of_same_bytes_is_deduplicated
FAILED tests/test_ingest_store_integration.py::TestIdempotency::test_html_document_has_no_pages
FAILED tests/test_ingest_store_integration.py::TestIdempotency::test_cells_are_addressable_by_logical_coordinates
FAILED tests/test_ingest_store_integration.py::TestVersionChain::test_supersedes_bumps_version
FAILED tests/test_ingest_store_integration.py::TestVersionChain::test_unknown_supersedes_id_is_rejected
FAILED tests/test_ingest_store_integration.py::TestIngestJobs::test_second_active_job_for_same_file_is_rejected
FAILED tests/test_ingest_store_integration.py::TestIngestJobs::test_new_job_allowed_after_previous_finished
FAILED tests/test_ingest_store_integration.py::TestIngestJobs::test_progress_jsonb_round_trip
FAILED tests/test_ingest_store_integration.py::TestIngestJobs::test_invalid_status_is_rejected_by_check
FAILED tests/test_ingest_store_integration.py::TestChunks::test_chunks_are_stored_with_document
FAILED tests/test_ingest_store_integration.py::TestChunks::test_dedup_does_not_duplicate_chunks
FAILED tests/test_ingest_store_integration.py::TestChunks::test_real_filing_chunk_counts_match
FAILED tests/test_ingest_store_integration.py::TestChunks::test_text_chunks_carry_block_span
FAILED tests/test_ingest_store_integration.py::TestPdfPages::test_pdf_pages_are_stored_with_geometry
FAILED tests/test_ingest_store_integration.py::TestRealFiling::test_apple_filing_round_trip
FAILED tests/test_ingest_store_integration.py::TestRealFiling::test_apple_filing_blocks_are_stored
68 failed, 852 deselected, 1 warning in 387.27s (0:06:27)

任务 cov 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0

```

## PostgreSQL 连接稳定性探针（失败后）

- 开始时间（UTC）：`2026-09-29T18:40:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`python var/probes/db_stability_probe.py`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\probes\db_stability_probe.py", line 8, in <module>
    from sqlalchemy import text
ModuleNotFoundError: No module named 'sqlalchemy'

```

## PostgreSQL 连接稳定性探针（项目虚拟环境重跑）

- 开始时间（UTC）：`2026-09-29T18:40:45+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' var/probes/db_stability_probe.py`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connection.py", line 2443, in connect
    return await connect_utils._connect(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    ...<22 lines>...
    )
    ^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connect_utils.py", line 1218, in _connect
    conn = await _connect_addr(
           ^^^^^^^^^^^^^^^^^^^^
    ...<6 lines>...
    )
    ^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connect_utils.py", line 1054, in _connect_addr
    return await __connect_addr(params, True, *args)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connect_utils.py", line 1099, in __connect_addr
    tr, pr = await connector
             ^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connect_utils.py", line 977, in _create_ssl_connection
    do_ssl_upgrade = await pr.on_data
                     ^^^^^^^^^^^^^^^^
asyncio.exceptions.CancelledError

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\probes\db_stability_probe.py", line 42, in <module>
    asyncio.run(main())
    ~~~~~~~~~~~^^^^^^^^
  File "D:\develop\Miniconda3\Lib\asyncio\runners.py", line 195, in run
    return runner.run(main)
           ~~~~~~~~~~^^^^^^
  File "D:\develop\Miniconda3\Lib\asyncio\runners.py", line 118, in run
    return self._loop.run_until_complete(task)
           ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "D:\develop\Miniconda3\Lib\asyncio\base_events.py", line 725, in run_until_complete
    return future.result()
           ~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\probes\db_stability_probe.py", line 25, in main
    async with engine.connect() as connection:
               ~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\base.py", line 121, in __aenter__
    return await self.start(is_ctxmanager=True)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\engine.py", line 275, in start
    await greenlet_spawn(self.sync_engine.connect)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 201, in greenlet_spawn
    result = context.throw(*sys.exc_info())
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\engine\base.py", line 3295, in connect
    return self._connection_cls(self)
           ~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\engine\base.py", line 144, in __init__
    self._dbapi_connection = engine.raw_connection()
                             ~~~~~~~~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\engine\base.py", line 3319, in raw_connection
    return self.pool.connect()
           ~~~~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 448, in connect
    return _ConnectionFairy._checkout(self)
           ~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 1290, in _checkout
    fairy = _ConnectionRecord.checkout(pool)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 712, in checkout
    rec = pool._do_get()
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\impl.py", line 178, in _do_get
    with util.safe_reraise():
         ~~~~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\impl.py", line 176, in _do_get
    return self._create_connection()
           ~~~~~~~~~~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 389, in _create_connection
    return _ConnectionRecord(self)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 674, in __init__
    self.__connect()
    ~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 900, in __connect
    with util.safe_reraise():
         ~~~~~~~~~~~~~~~~~^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\pool\base.py", line 896, in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\engine\create.py", line 667, in connect
    return dialect.connect(*cargs_tup, **cparams)
           ~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\engine\default.py", line 630, in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 955, in connect
    await_only(creator_fn(*arg, **kw)),
    ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 132, in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 196, in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\asyncpg\connection.py", line 2442, in connect
    async with compat.timeout(timeout):
               ~~~~~~~~~~~~~~^^^^^^^^^
  File "D:\develop\Miniconda3\Lib\asyncio\timeouts.py", line 116, in __aexit__
    raise TimeoutError from exc_val
TimeoutError

```

## 验收标准重构后的 pre-commit（全部改动文件）

- 开始时间（UTC）：`2026-09-29T18:41:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\pre-commit.exe' run --files .gitignore .pre-commit-config.yaml ARCHITECTURE.md backend/app/api/envelope.py backend/app/api/middleware/errors.py backend/app/api/middleware/trace.py backend/app/cache/redis.py backend/app/chunking/__init__.py backend/app/config/manager.py backend/app/config/models.py backend/app/db/models/chunk_embeddings.py backend/app/db/models/chunks.py backend/app/db/models/facts.py backend/app/db/models/ingest.py backend/app/db/session.py backend/app/embed/client.py backend/app/embed/constants.py backend/app/embed/store.py backend/app/facts/authority.py backend/app/facts/calculations.py backend/app/facts/calendar.py backend/app/facts/cninfo_snapshot.py backend/app/facts/committer.py backend/app/facts/extractor.py backend/app/facts/llm_extractor.py backend/app/facts/models.py backend/app/facts/pdf_guard.py backend/app/facts/sse_xbrl.py backend/app/facts/validation.py backend/app/health/checks.py backend/app/health/registry.py backend/app/ingest/continuations.py backend/app/ingest/html_pass.py backend/app/ingest/html_tables.py backend/app/ingest/layout.py backend/app/ingest/models.py backend/app/ingest/normalize.py backend/app/ingest/parser.py backend/app/ingest/pdf_context.py backend/app/ingest/pdf_tables.py backend/app/ingest/periods.py backend/app/ingest/quality.py backend/app/ingest/statements.py backend/app/ingest/store.py backend/app/ingest/unit_inherit.py backend/app/llm/client.py backend/app/main.py backend/app/observability/logging.py backend/app/observability/redaction.py backend/app/rerank/client.py backend/app/utils/http_pool.py backend/migrations/env.py backend/migrations/versions/20260929_2000_eaf5d156c274_source_contracts.py backend/pyproject.toml backend/tests/conftest.py backend/tests/test_config.py backend/tests/test_embed_store.py backend/tests/test_embedding_client.py backend/tests/test_embedding_store_integration.py backend/tests/test_facts_cninfo_snapshot.py backend/tests/test_facts_committer_integration.py backend/tests/test_facts_extractor.py backend/tests/test_facts_pdf_guard.py backend/tests/test_facts_pipeline_integration.py backend/tests/test_facts_sse_xbrl.py backend/tests/test_facts_validation.py backend/tests/test_health.py backend/tests/test_ingest_html_tables.py backend/tests/test_ingest_normalize.py backend/tests/test_ingest_pdf_context.py backend/tests/test_ingest_pdf_tables.py backend/tests/test_ingest_quality.py backend/tests/test_ingest_store_integration.py backend/tests/test_ingest_store.py backend/tests/test_lifecycle.py backend/tests/test_p2_fetch_a_share.py backend/tests/test_p2_priority_probe.py backend/tests/test_p2_validation_probes.py backend/tests/test_redaction.py backend/tests/test_review_regressions.py backend/tests/test_trace.py docs/adr/0007-degrade-instead-of-fail.md docs/adr/0025-review-boundaries-and-source-contract.md docs/adr/0026-durable-workflow-semantics.md docs/adr/0027-stage-acceptance-evidence-contract.md docs/adr/0028-uv-lockfile-reproducibility.md docs/adr/README.md docs/reviews/2026-09-29-full-review-checks.md docs/reviews/2026-09-29-p2-code-continuation.md docs/reviews/2026-09-29-p2-continuation-code-review.md docs/reviews/2026-09-29-roadmap-architecture-doc-review.md docs/reviews/2026-09-30-stage-acceptance-redesign.md docs/reviews/README.md README.md review.md ROADMAP.md scripts/__init__.py scripts/check_embedding.py scripts/check_llm.py scripts/check_review_migration.py scripts/dev.py scripts/p1_chunk_eval.py scripts/p1_compare_extractors.py scripts/p1_fetch_samples.py scripts/p1_ingest_probe.py scripts/p1_pdf_truncation_eval.py scripts/p1_probe_tables.py scripts/p1_statement_probe.py scripts/p1_unit_inherit_probe.py scripts/p1_unit_inherit_verify.py scripts/p2_a_conflict_probe.py scripts/p2_a_share_fixture_capture.py scripts/p2_a_share_mismatch_audit.py scripts/p2_a_share_pdf_e2e.py scripts/p2_a_share_probe.py scripts/p2_a_share_validation_probe.py scripts/p2_cninfo_snapshot_probe.py scripts/p2_eval_set.py scripts/p2_external_probe.py scripts/p2_facts_e2e.py scripts/p2_fetch_a_share.py scripts/p2_fetch_holdout.py scripts/p2_fixture_capture.py scripts/p2_history_probe.py scripts/p2_hk_validation_probe.py scripts/p2_jpm_period_probe.py scripts/p2_llm_probe.py scripts/p2_pdf_coordinates.py scripts/p2_pdf_guard_probe.py scripts/p2_priority_probe.py scripts/p2_record_run.py scripts/p2_scope_probe.py scripts/p2_sse_xbrl_probe.py scripts/p2_table_context.py scripts/p2_table_dump.py scripts/p2_vie_intro_probe.py scripts/p3_jieba_probe.py scripts/precommit_backend.py scripts/record_check.py scripts/run_ingest.py scripts/run_integration.py scripts/smoke.py TODO.md`
- 退出码：`1`

```text
trim trailing whitespace.................................................Failed
- hook id: trailing-whitespace
- exit code: 1

Fixing docs/reviews/2026-09-29-full-review-checks.md

fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## PostgreSQL 恢复后的五次认证连接探针

- 开始时间（UTC）：`2026-09-29T18:46:31+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' var/probes/db_stability_probe.py`
- 退出码：`0`

```text
attempt=1 result=1 latency_ms=201.6
attempt=2 result=1 latency_ms=99.8
attempt=3 result=1 latency_ms=115.0
attempt=4 result=1 latency_ms=73.1
attempt=5 result=1 latency_ms=85.4
summary successes=5/5 min_ms=73.1 max_ms=201.6

```

## PostgreSQL 恢复后的完整质量门（覆盖率阈值 90%）

- 开始时间（UTC）：`2026-09-29T18:46:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`

```text
All checks passed!
199 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 151 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 76%]
........................................................................ [ 84%]
........................................................................ [ 92%]
............................................................             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      4     38      5    93%   82, 121, 127, 130->129, 169
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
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
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   128, 273-387, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    665   1840    206    86%
852 passed, 68 deselected, 1 warning in 105.56s (0:01:45)
....................................................................     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.13.12-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      7     38      4    92%   99, 169, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   128, 319-331, 368->371, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    412   1840    211    91%
68 passed, 852 deselected, 1 warning in 140.83s (0:02:20)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          46      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 95      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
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
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           110     23     64     17    74%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->85, 94-104, 116, 118-121, 148, 150, 154, 158, 161
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             126      1     52      4    97%   134->136, 136->138, 138->exit, 204
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   282, 293
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      7     38      4    92%   99, 169, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   128, 319-331, 368->371, 401-404
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5839    412   1840    211    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## PostgreSQL 恢复后的迁移往返与开发库模型对账

- 开始时间（UTC）：`2026-09-29T18:51:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' scripts/check_review_migration.py --apply`
- 退出码：`0`

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade eaf5d156c274 -> d9f4c045b163, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
开发库预检查：{'duplicate_table_ordinals': 0, 'duplicate_block_orders': 0, 'duplicate_intro_chunks': 0, 'invalid_facts': 0}
隔离 schema：完整升级、最后迁移降级、再次升级通过
No new upgrade operations detected.
开发库：升级与模型一致性检查通过

```

## PostgreSQL 恢复后验收契约与文档链接一致性

- 开始时间（UTC）：`2026-09-29T18:53:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe' backend/var/probes/acceptance_docs_probe.py`
- 退出码：`0`

```text
phase_headings=9
exit_standard_sections=9
acceptance_contract_assertions=20
checked_documents=10
checked_local_links=202

```

## 验收标准重构最终文档 pre-commit

- 开始时间（UTC）：`2026-09-29T18:53:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\pre-commit.exe' run --files README.md ROADMAP.md ARCHITECTURE.md TODO.md review.md backend/pyproject.toml docs/adr/README.md docs/adr/0027-stage-acceptance-evidence-contract.md docs/adr/0028-uv-lockfile-reproducibility.md docs/reviews/README.md docs/reviews/2026-09-29-full-review-checks.md docs/reviews/2026-09-30-stage-acceptance-redesign.md`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...............................................................Passed
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...............(no files to check)Skipped
ruff 格式检查（与 make lint 同目录同参数）...........(no files to check)Skipped
backend 快速测试（仅单元测试，不连外部依赖）.........(no files to check)Skipped

```

## 验收标准重构最终 pre-commit（全部改动文件复跑）

- 开始时间（UTC）：`2026-09-29T18:53:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\pre-commit.exe' run --files .gitignore .pre-commit-config.yaml ARCHITECTURE.md backend/app/api/envelope.py backend/app/api/middleware/errors.py backend/app/api/middleware/trace.py backend/app/cache/redis.py backend/app/chunking/__init__.py backend/app/config/manager.py backend/app/config/models.py backend/app/db/models/chunk_embeddings.py backend/app/db/models/chunks.py backend/app/db/models/facts.py backend/app/db/models/ingest.py backend/app/db/session.py backend/app/embed/client.py backend/app/embed/constants.py backend/app/embed/store.py backend/app/facts/authority.py backend/app/facts/calculations.py backend/app/facts/calendar.py backend/app/facts/cninfo_snapshot.py backend/app/facts/committer.py backend/app/facts/extractor.py backend/app/facts/llm_extractor.py backend/app/facts/models.py backend/app/facts/pdf_guard.py backend/app/facts/sse_xbrl.py backend/app/facts/validation.py backend/app/health/checks.py backend/app/health/registry.py backend/app/ingest/continuations.py backend/app/ingest/html_pass.py backend/app/ingest/html_tables.py backend/app/ingest/layout.py backend/app/ingest/models.py backend/app/ingest/normalize.py backend/app/ingest/parser.py backend/app/ingest/pdf_context.py backend/app/ingest/pdf_tables.py backend/app/ingest/periods.py backend/app/ingest/quality.py backend/app/ingest/statements.py backend/app/ingest/store.py backend/app/ingest/unit_inherit.py backend/app/llm/client.py backend/app/main.py backend/app/observability/logging.py backend/app/observability/redaction.py backend/app/rerank/client.py backend/app/utils/http_pool.py backend/migrations/env.py backend/migrations/versions/20260929_2000_eaf5d156c274_source_contracts.py backend/pyproject.toml backend/tests/conftest.py backend/tests/test_config.py backend/tests/test_embed_store.py backend/tests/test_embedding_client.py backend/tests/test_embedding_store_integration.py backend/tests/test_facts_cninfo_snapshot.py backend/tests/test_facts_committer_integration.py backend/tests/test_facts_extractor.py backend/tests/test_facts_pdf_guard.py backend/tests/test_facts_pipeline_integration.py backend/tests/test_facts_sse_xbrl.py backend/tests/test_facts_validation.py backend/tests/test_health.py backend/tests/test_ingest_html_tables.py backend/tests/test_ingest_normalize.py backend/tests/test_ingest_pdf_context.py backend/tests/test_ingest_pdf_tables.py backend/tests/test_ingest_quality.py backend/tests/test_ingest_store_integration.py backend/tests/test_ingest_store.py backend/tests/test_lifecycle.py backend/tests/test_p2_fetch_a_share.py backend/tests/test_p2_priority_probe.py backend/tests/test_p2_validation_probes.py backend/tests/test_redaction.py backend/tests/test_review_regressions.py backend/tests/test_trace.py docs/adr/0007-degrade-instead-of-fail.md docs/adr/0025-review-boundaries-and-source-contract.md docs/adr/0026-durable-workflow-semantics.md docs/adr/0027-stage-acceptance-evidence-contract.md docs/adr/0028-uv-lockfile-reproducibility.md docs/adr/README.md docs/reviews/2026-09-29-full-review-checks.md docs/reviews/2026-09-29-p2-code-continuation.md docs/reviews/2026-09-29-p2-continuation-code-review.md docs/reviews/2026-09-29-roadmap-architecture-doc-review.md docs/reviews/2026-09-30-stage-acceptance-redesign.md docs/reviews/README.md README.md review.md ROADMAP.md scripts/__init__.py scripts/check_embedding.py scripts/check_llm.py scripts/check_review_migration.py scripts/dev.py scripts/p1_chunk_eval.py scripts/p1_compare_extractors.py scripts/p1_fetch_samples.py scripts/p1_ingest_probe.py scripts/p1_pdf_truncation_eval.py scripts/p1_probe_tables.py scripts/p1_statement_probe.py scripts/p1_unit_inherit_probe.py scripts/p1_unit_inherit_verify.py scripts/p2_a_conflict_probe.py scripts/p2_a_share_fixture_capture.py scripts/p2_a_share_mismatch_audit.py scripts/p2_a_share_pdf_e2e.py scripts/p2_a_share_probe.py scripts/p2_a_share_validation_probe.py scripts/p2_cninfo_snapshot_probe.py scripts/p2_eval_set.py scripts/p2_external_probe.py scripts/p2_facts_e2e.py scripts/p2_fetch_a_share.py scripts/p2_fetch_holdout.py scripts/p2_fixture_capture.py scripts/p2_history_probe.py scripts/p2_hk_validation_probe.py scripts/p2_jpm_period_probe.py scripts/p2_llm_probe.py scripts/p2_pdf_coordinates.py scripts/p2_pdf_guard_probe.py scripts/p2_priority_probe.py scripts/p2_record_run.py scripts/p2_scope_probe.py scripts/p2_sse_xbrl_probe.py scripts/p2_table_context.py scripts/p2_table_dump.py scripts/p2_vie_intro_probe.py scripts/p3_jieba_probe.py scripts/precommit_backend.py scripts/record_check.py scripts/run_ingest.py scripts/run_integration.py scripts/smoke.py TODO.md`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## PostgreSQL 恢复后最终 Git 差异空白检查

- 开始时间（UTC）：`2026-09-29T18:55:21+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git diff --check`
- 退出码：`0`

```text

```

## 验收报告精确计数修正后的 pre-commit

- 开始时间（UTC）：`2026-09-29T18:55:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\pre-commit.exe' run --files docs/reviews/2026-09-30-stage-acceptance-redesign.md`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
ruff 检查（与 make lint 同目录同参数）...............(no files to check)Skipped
ruff 格式检查（与 make lint 同目录同参数）...........(no files to check)Skipped
backend 快速测试（仅单元测试，不连外部依赖）.........(no files to check)Skipped

```

## 验收报告精确计数修正后的 Git 差异空白检查

- 开始时间（UTC）：`2026-09-29T18:55:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git diff --check`
- 退出码：`0`

```text

```
