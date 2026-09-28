# 2026-09-28 P2 事实落库端到端验收

## 范围

把 `html/` 与 `html-new/` 中的 10 份真实年报走生产路径：缺失文档临时调用 `store_document`，规则通道抽取候选，`Facts Committer` 写入事实与缺口，再从 `query_facts` 回读金标准。整个过程处在同一事务，脚本显式 rollback，并在 rollback 后比较六类表的行数。

8 项查询都断言金额、精确 `period_end`、源表/行/列、`source_authority=statement`、`source_cell_id` 和规范 row chunk。这样数值相同但来源错误也会失败。

## 可复现命令

仓库根目录 PowerShell：

```powershell
backend\.venv\Scripts\python.exe -u scripts/p2_facts_e2e.py
backend\.venv\Scripts\python.exe scripts/p2_history_probe.py --rollback
```

后端单元回归（运行目录 `backend/`）：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_facts_authority.py tests/test_facts_extractor.py -q -o console_output_style=classic --tb=short -ra
```

## 实际结果

| 路径 | 实际结果 |
|---|---|
| 10 份 SEC 申报 | 全部处理；6 份已有文档、4 份在事务内临时新增 |
| 临时文档写入 | 932 tables、200,010 cells、8,783 chunks |
| 候选裁决 | 1,409 候选；写入 910、异值冲突 334、同值重复 129、committer gaps 16、unresolved 0 |
| 抽取层缺口 | 3,045 条；库内 `fact_gaps` 共 3,219 条，其中含 158 条去重后的同批异值冲突诊断 |
| 数据库金标准查询 | **8/8 通过；0 失败；0 跳过** |
| 回滚前后持久化计数 | 均为 6 documents、930 tables、165,108 table_cells、11,586 chunks、0 facts、0 fact_gaps |
| 历史来源回填探针 | `BackfillReport(linked=0, unresolved=[])`；回填前后均为 0 facts / 0 NULL source chunk，结束已 rollback |
| 代码回归 | 80 项 extractor/authority 测试通过；1 条已知 Starlette/httpx deprecation warning |
| Ruff | 本阶段改动文件检查通过；首轮发现 1 处 101 字符注释行，缩短注释后复查通过 |

精确数据库回读：

| 样本 | 指标 / 期间 | 值 | authority / 源格 |
|---|---|---:|---|
| AAPL | `total_assets` / 2025-09-27 | 359,241 | statement，(24,17,4) |
| AAPL | `net_income` / 2025-09-27 | 112,010 | statement，(22,23,4) |
| MSFT | `total_revenue` / 2025-06-30 | 281,724 | statement，(23,11,3) |
| BABA | `total_assets` / 2025-03-31 | 1,804,227 | statement，(25,21,11) |
| JPM | `noninterest_revenue` / 2024-12-31 | 84,973 | statement，(328,12,9) |
| JPM | `net_income` / 2025-12-31 | 57,048 | statement，(328,30,4) |
| JPM | `net_income` / 2024-12-31 | 58,471 | statement，(328,30,10) |
| JPM | `net_income` / 2023-12-31 | 49,552 | statement，(328,30,16) |

八行均返回非空 `source_cell_id` 与 `chunk_id`。事务内临时新建的数据库行未保留；`p2_history_probe.py --rollback` 的只读盘点再次确认开发库仍是原有 6 份文档，未残留 facts 或 fact gaps。

## 发现与修复

1. 扩展金标准最初把 BABA FY2025 总资产期望值写成 1,764,829；源 PDF 的 FY2025 审计资产负债表值是 **1,804,227**，1,764,829 属于 FY2024。期望期间和值已更正。
2. 第一次严格来源断言发现 query 虽返回正确值，却选中 BABA table 13 的 Parent/VIE 拆分行。审计合并资产负债表是 table 25。现在有结构边界的无标题资产负债表识别为 `statement`；Parent/VIE/Eliminations breakdown 识别为 `note`。同值排序后 table 25 胜出，数据库回读固定为 `(25,21,11)`。
3. 第一轮脚本因漏定义 `persisted_counts` 在开始读取行数时退出，尚未播种、摄取或写入事实。补齐 helper 后完整重跑并通过；另补了硬失败条件，缺样本、值/期间/源格不符或缺少 source/chunk 都会令进程退出非零。

## 限制

- 这是 10 份 SEC HTML 年报的事务内数据库验收，不代表 A 股 PDF 已落库闭环；A 股 PDF 的跨页来源与金额连续性仍在 TODO 5.2 / P2-5。
- 回填探针只证明当前开发库没有历史事实需要回填，不能外推到其它环境。
- 真库原子事务结束后临时写入数据被回滚；验收不改变开发库内容。
