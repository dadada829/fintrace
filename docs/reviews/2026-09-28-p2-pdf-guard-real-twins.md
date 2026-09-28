# 2026-09-28 P2 PDF 事实闸门真实孪生样本复核

## 范围

对缓存中的 AAPL、BABA、JPM、MSFT、Tesla 五份 SEC 年报 PDF，在原始 PDF 标题明确的审计主报表页运行生产 `parse_pdf`、`extract_table` 与 `validate_candidate`。同一申报的 HTML 孪生作为数值和期间参照。页码为 PDF 的 1-based 页码；本轮检查的是这些指定页，不代表整份 PDF 或附注表覆盖率。

这轮同时验证三件事：低质量表及不完整标签能否在 facts 候选层拦截；质量闸门通过的表能否产出精确期间事实；只有年份的期间能否被独立来源校验拒绝。

## 可复现命令

仓库根目录 PowerShell：

```powershell
backend\.venv\Scripts\python.exe -u scripts/p2_pdf_guard_probe.py
backend\.venv\Scripts\python.exe -u scripts/p2_facts_e2e.py
```

运行目录 `backend/` 的代码回归与静态检查：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_facts_authority.py tests/test_facts_extractor.py -vv -o addopts='' --tb=short -ra
.\.venv\Scripts\ruff.exe format ..\scripts\p2_pdf_guard_probe.py app\facts\extractor.py tests\test_facts_extractor.py
.\.venv\Scripts\ruff.exe check ..\scripts\p2_pdf_guard_probe.py app\facts\extractor.py tests\test_facts_extractor.py
```

## 实际结果

| PDF 孪生样本 | 检查页 | 主报表表数（低质量 / 通过） | 候选与 HTML 对照 |
|---|---|---:|---|
| AAPL 10-K | 35、39、43 | 3 / 0 | 0 个事实候选 |
| BABA 20-F | 86–90 | 1 / 1 | 2 个同值同年候选；均为 YEAR 精度，精确期间校验 `NO_DATA` |
| JPM 10-K | 337、340–342 | 2 / 0 | 0 个事实候选 |
| MSFT 10-K | 116–119、125、129–130 | 0 / 1 | 6 项同值、同精确期间，其中总资产 FY2025/FY2024 金标准 2/2 |
| Tesla 10-K | 66–70、74 | 3 / 0 | 0 个事实候选 |
| **合计** | 五份年报的指定审计主报表页 | **9 / 2** | **8 个候选：6 项精确匹配、2 项只有年份匹配** |

质量通过的 MSFT PDF_TEXT 资产负债表是第 129 页 table 34，形状 59×6。`inventories`、`goodwill`、`total_assets` 的 FY2025/FY2024 六个值和精确期间全部与 HTML 孪生一致。总资产为 619,003（2025-06-30，源格 `(37,3)`）及 512,163（2024-06-30，源格 `(37,5)`）。六项候选都保留了 PDF 表格源格坐标。

BABA 第 86 页 PDF_TEXT 资产负债表 table 1（58×5）抽到 Goodwill 255,501 和 Total assets 1,804,227，与 HTML FY2025 数值相同。但 PDF 文本表头只恢复为 YEAR 精度，期间被暂存为 2025-12-31，不能和源报告财年末 2025-03-31 等同。两项调用 `validate_candidate` 均返回 `NO_DATA`，理由为“缺少完整口径、币种或精确日期”；因此只计同值同年，不计精确期间命中。同行 PDF_LINES 表（42×17）质量闸门未通过。

PDF 闸门合计记录 23 个质量闸门拒绝行、3 个不完整标签/未验证限定词拒绝行，所选页面没有样本跳过。摘要输出为：`tables={'low_quality': 9, 'quality_pass': 2}`、`HTML same-value/year rows=8`、`exact-period rows=6`、`skipped=0`；脚本中的 BABA 2 项 YEAR 拒绝断言和 MSFT 总资产精确日期金标准均通过。PDF SHA-256 固定在探针逐样本输出中，用于识别本地缓存文件。

代码回归共 **81 passed**，退出码 0，耗时 76.62 秒；有一条既有 Starlette/httpx `TestClient` deprecation warning。Ruff format 与 check 均通过。

抽取器标签回归后另重跑 SEC 数据库事务端到端：10 份申报、910 facts、3,219 fact gaps，外部金标准查询 **8/8 通过**。rollback 前后行数相同：6 documents、930 tables、165,108 table_cells、11,586 chunks、0 facts、0 fact_gaps；数据库未留下探针数据。完整坐标与候选统计见[数据库端到端记录](./2026-09-28-p2-facts-database-e2e.md)。

## 过程中发现并修正

MSFT PDF 第 129 页把 “Equity and other investments” 拆成多个相邻行。抽取器把最后的 `investments` 当成小节前缀，原先会将后面的源标签记录为 `investments Goodwill`、`investments Total assets`，尽管这些行本身已经能直接匹配指标。现在只有裸标签无法匹配时才将继承上下文存进候选；新增回归固定该规则，同时保留 `Current assets` 小节下裸 `Total` 的前缀兜底。真实探针复跑后，候选标签与源行分别为 `Goodwill` 和 `Total assets`。

## 限制与结论

- 本轮关闭的是五份年报指定审计主报表页上的 PDF 行结构闸门与健康表可用性验证。未覆盖这些 PDF 的全部页面、附注事实、扫描件/OCR，也不能据此宣称 PDF 主路径准确率达标。
- BABA 的两项数值能被提取，但 YEAR 精度不能作为精确年报期间事实；该边界继续由 `period_precision` 和 `validate_candidate` 强制表达。
- A 股 PDF 数据库落库回读仍属于 TODO 5.2；A 股全部字段、164 条无参考数据及 P2 总体验收也仍未关闭。
