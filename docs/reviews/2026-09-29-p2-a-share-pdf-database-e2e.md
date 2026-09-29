# 2026-09-29 P2 A 股 PDF 数据库端到端验收

## 范围

将缓存中的 000001 平安银行、600519 贵州茅台、601318 中国平安三份真实年报 PDF，逐份走生产 `parse_pdf`、事实抽取、`store_document`、Facts Committer 和 `query_facts`。全程使用一个数据库事务，最后显式 rollback 并核对所有受影响表的持久化行数。

除 162 条 PDF 源格金标准外，还把三份报告的全部逻辑表格矩阵与落库单元格逐格对照，检查原文、归一化文本、数字、跨度、表头路径、bbox、页码、跨页表 `spans_pages` 和行级 `source_pages`。这验证的是三个缓存样本的数据库连续性，不代表 A 股所有年报或所有指标都已覆盖。

## 可复现命令

仓库根目录 PowerShell：

```powershell
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
backend\.venv\Scripts\python.exe scripts\p2_a_share_validation_probe.py
backend\.venv\Scripts\python.exe -u scripts/p2_a_share_pdf_e2e.py
```

若要从缓存 PDF 更新三个主报表与新浪输入快照，先运行
`backend\.venv\Scripts\python.exe scripts\p2_a_share_fixture_capture.py`；该命令会改写已提交的 `backend/tests/fixtures/p2/` 文件。

运行目录 `backend/` 的金标准回归与静态检查：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_facts_a_share.py -vv -o addopts='' --tb=short -ra
.\.venv\Scripts\ruff.exe format ..\scripts\p2_a_share_pdf_e2e.py
.\.venv\Scripts\ruff.exe check ..\scripts\p2_a_share_pdf_e2e.py
```

## 实际结果

| 样本 | PDF 页数 | 逻辑表 | 单元格 | 候选 / 抽取缺口 | 跨页表 / 跨页逻辑行 | 金标准源格绑定 |
|---|---:|---:|---:|---:|---:|---:|
| 000001 平安银行 | 296 | 415 | 53,501 | 113 / 718 | 6 / 0 | 42/42 |
| 600519 贵州茅台 | 143 | 367 | 59,202 | 157 / 517 | 6 / 0 | 70/70 |
| 601318 中国平安 | 346 | 186 | 46,245 | 96 / 463 | 3 / 0 | 50/50 |
| **合计** | **785** | **968** | **158,948** | **366 / 1,698** | **15 / 0** | **162/162** |

162 条金标准都绑定到唯一的真实解析候选，期间精度为 exact，PDF 源值与 `pdf_value_cny` 完全一致。缓存新浪值用生产 `validate_candidate` 比对，**162/162 为 `match`**；其中 2 条新浪 JSON 浮点序列化文本有尾差，最大绝对差 **0.00003 CNY**，在生产相对容差内。

## 新浪字段映射扩展

本轮复核发现，独立来源探针此前有 150 条 `match`、164 条 `no_data`。从缓存的三家公司新浪数据字段名中，只增加了五个含义明确的同义项，并为其新增的 12 条 PDF 主报表源格建立金标准：

| 新浪字段 | 指标 | 新增匹配 | 年报来源 |
|---|---|---:|---|
| `递延税款借项` | `deferred_tax_assets` | 4 | 平安银行、中国平安，各 2023/2024 |
| `递延税款贷项` | `deferred_tax_liabilities` | 2 | 中国平安，2023/2024 |
| `所有者权益(或股东权益)合计` | `total_equity` | 2 | 贵州茅台，2023/2024 |
| `归属于母公司的净利润` | `net_income_attributable_parent` | 2 | 中国平安，2023/2024 |
| `手续费及佣金净收入` | `net_fee_commission_income` | 2 | 平安银行，2023/2024 |
| **合计** | — | **12** | — |

更新后的 `scripts/p2_a_share_validation_probe.py` 结果如下：

| 年报 | 候选 | 新浪规范化观察值 | match | no_data | 仅有其他主体范围 | 没有同期间指标观察值 |
|---|---:|---:|---:|---:|---:|---:|
| 平安银行 `000001` | 104 | 3,635 | 42 | 62 | 42 | 20 |
| 贵州茅台 `600519` | 154 | 3,980 | 70 | 84 | 66 | 18 |
| 中国平安 `601318` | 56 | 3,026 | 50 | 6 | 0 | 6 |
| **合计** | **314** | **10,641** | **162** | **152** | **108** | **44** |

生产比较器给出的数值差异为 **0 mismatch**。`no_data` 依据实体、指标、币种、期间起止日和发生额类型分类；108 条只有另一主体范围的观察值，44 条在缓存的独立来源中没有该指标同期间观察值。两类都不计为匹配。

别名扩展采用真实值筛选：临时加入的另四个近似标签组合会产生 **10 个数值 mismatch**，所以没有写入生产映射。新增的五个映射均保留来源原值，不做符号翻转或数值修补。

金标准只收录全报告生产探针实际产出的候选。一次仅用三张页子集表重建夹具的试探得到 190 条，其中 28 条未出现在全报告候选流，因此未纳入；最终新增的 12 条经全 PDF 数据库端到端路径逐一复核。

数据库事务结果：

| 检查 | 实际结果 |
|---|---|
| 临时摄取 | 3 份文档、785 页、968 张表、158,948 格、9,691 个 chunk |
| 单元格与来源坐标回读 | **158,948/158,948**；22,503 个数值格；文本/数字/跨度/表头路径/bbox/页码/跨页来源映射差异 **0** |
| 事实流水线 | 366 个候选；写入 304 facts；冲突拒收 6；同值重复 4；committer 新增 gap 30；未解析源格 **0**；抽取层 gap 1,698 |
| 金标准事实查询 | **160/160 个唯一身份通过**；162 条夹具行里有 2 组同身份同值的重复源格，数据库按唯一身份只保留一条事实 |
| 溯源 | 每条通过查询都匹配允许的 PDF 源格；`source_cell_id` 指向对应 `table_cells`；`source_chunk_id` 指向同表同一逻辑行的 row chunk；来源权威度为 `statement` |
| 事务内 `fact_gaps` | 1,731 行；所有新增事实与缺口随事务 rollback |
| 回滚前后行数 | 完全相同：6 documents、0 pages、11,723 blocks、930 tables、165,108 table_cells、11,586 chunks、0 entities、0 facts、0 fact_gaps、0 metric_dict |
| 独立 A 股回归 | `test_facts_a_share.py`：**14 passed**，0 failed，1 条既有 Starlette/httpx deprecation warning，0.59 秒 |
| Ruff | 变更文件 `ruff check` 通过；`ruff format --check`：3 files already formatted |

三份年报的 `metric_dict` 事务内播种数为 **83**，满足 ROADMAP 的“至少 80 个指标定义”数量门槛；seed 随事务 rollback，运行期 `run_facts_pipeline` 会幂等播种指标字典。

## 探针校准记录

早期探针校准有两次未通过：首次在数据库事务启动前把 PDF 值 `150560330316.45` 与 Sina 缓存文本 `150560330316.44998` 要求精确相等；下一次虽完成全表回读，但身份汇总仍做了这项错误比较，报 146/148。两轮均未留下数据库变更。探针改为对每条候选使用生产 `validate_candidate` 容差校验，身份汇总只比较重复 PDF 源值后，旧版 150 条夹具通过 148/148 唯一身份查询。加入 12 条新金标准后，本次完整复跑结果为 **160/160 唯一身份查询通过**，并以 `ROLLBACK BASELINE MATCH: True` 确认数据库恢复。

## 限制与结论

- 162 条金标准来自三家公司、两个年度的主报表。完整财报抽取另有 152 条候选缺少同口径新浪参考，仍不能计为通过；指标字典剩余覆盖、附注事实和港股样本仍待评估。
- 这里的 160 是 162 条源格金标准合并同身份重复后的事实查询数，不把同一身份的两处重复出现算成两条独立数据库事实。
- 多页合并表有 15 张；逻辑行自身跨多个来源页的计数为 0。本次逐表保留并核对 `spans_pages` 与 `source_pages`，不能外推到需要拆分单行再合并的版式。
- 所有测试数据仅在事务中临时写入。数据库没有保留 A 股样本或金标准事实。
