# P2 PDF 金额输入门证据

[最终记录](../../implementation/2026-10-24-p2-pdf-monetary-input.md)。基线 `d467a9f`，不改写旧诊断。

- `capture.py --check`：重建 5 个真实公开原页/14 个原表视图，与 `backend/tests/fixtures/p2/pdf-monetary-input.json` 逐字比较；金额和源格保持原样。保护主体先按元数据排除。
- `verify.py --run`：完整 Rubrik 原件、SentinelOne 原件第 75/87 页、Okta 原件第 138/153 页的实际解析/抽取；禁网，不调用 Committer。选择页探针读取其他页纯文字以承接章节和报告币种，只对指定页抽表。
- `results.json`：绑定来源、源码与 PyMuPDF；记录明确币种原文、主表/MD&A 候选、百分比拒收及来源页格。开始/结束绑定不一致则拒绝保存。
- `verify.py --check`：重建原页快照，核验已运行探针的绑定及主表金额、期间、来源等级和迁移案例缺口。
- `summary.json`：从结果与私有 JUnit 汇总 163 项定向检查、12 项新增回归及业务边界；含 JUnit 和完整探针摘要。

本次定向命令（在 `backend` 中）：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_ingest_pdf_tables.py tests/test_ingest_pdf_context.py tests/test_ingest_normalize.py tests/test_ingest_parser.py tests/test_pdf_annual_header.py tests/test_pdf_monetary_input.py tests/test_facts_authority.py tests/test_facts_pdf_guard.py tests/test_facts_llm_extractor.py tests/test_p2_first_core_regressions.py tests/test_p2_statement_title_regressions.py --junitxml=var/p2-pdf-monetary-input-20261024/targeted-tests.xml
```

原件仍在既有私有缓存，不作为新来源重复计数。完整主表候选 3 项，当前尚未写 facts/快照；同业准入和新增 Gold 均为 0。
