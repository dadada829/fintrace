# F-05 修复记录：中文期间解析与月份边界

## 日期与范围

- 日期：2026-09-24
- 范围：`backend/app/facts/calendar.py` 的期间识别与规范化

## 修复内容

- 年份正则支持 `2024年` 及带空格的中文年份表头。
- 支持完整中文日期、中文年月和无年份的 `12月31日`。
- 只有月份时使用真实月末日期，避免 30 天月份生成非法 31 日。
- 修复 `February 2025` 被错误解析为 `2025-02-20` 的回归。
- 增加中文日期、中文表头和英文 month-year 回归测试。

## 可复现验证

工作目录：`backend`

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_facts_extractor.py -k "not TestRealFilingInvariants" -q
```

输出：`72 passed, 1 warning`。

完整文件复测：`74 passed, 1 warning in 66.86s`。

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_facts_extractor.py::TestRealFilingInvariants::test_named_conflicts_stay_separated -vv -s
```

输出：`1 passed, 1 warning in 18.04s`。

静态检查：`ruff check app/facts/calendar.py tests/test_facts_extractor.py` 和 `mypy app/facts/calendar.py` 均通过。

## 限制

- 跨页表头合并仍未实现；这需要抽取层的表结构合并策略，而不是单纯日期正则修复。
- A 股三大表的完整识别闭环仍未完成；本修复只解决期间文本解析的一部分前置问题。
