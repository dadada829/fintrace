# P2 真实样本与质量门验证记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-09-28 | `ce23c49` + 工作树 | 三份 A 股年报 PDF 全量生产解析 | 366 个事实候选、1698 个缺口诊断、22 次续表合并 |
| 2026-09-28 | `ce23c49` + 工作树 | 新浪辅助数据 × 三家公司 2023–2024 年报候选 | 36 match、278 no_data、0 mismatch；no_data 未计作通过 |
| 2026-09-28 | `ce23c49` + 工作树 | 单元测试、真实 PostgreSQL 集成测试、合并分支覆盖率 | 700 单测 + 67 集成通过；合并覆盖率 90.16% ≥ 89% |
| 2026-09-28 | `ce23c49` + 工作树 | `alembic check` | `No new upgrade operations detected.` |

## 1. 中断探针复核

复跑命令：

```powershell
backend/.venv/Scripts/python.exe scripts/p2_priority_probe.py --full
```

探针使用本地三份真实年报，并经 `parse_pdf` 和生产 `extract_facts` 全文处理：

| 样本 | 候选 | 缺口诊断 | 续表合并 | 期间 |
|---|---:|---:|---:|---|
| 平安银行 `000001` | 113 | 718 | 8 | 2023、2024 年末 |
| 贵州茅台 `600519` | 157 | 517 | 10 | 2022、2023、2024 年末 |
| 中国平安 `601318` | 96 | 463 | 4 | 2023、2024 年末 |
| **合计** | **366** | **1698** | **22** | — |

缺口诊断包含附注表期间形态未验证、标签未匹配、结构不完整等项目。候选数只是生产抽取产物数量，不代表准确率。完整 JSON 明细在被 Git 忽略的 `backend/var/p2-a-share-priority.json`。

## 2. A 股期间与独立来源比对

全量新浪缓存与生产候选的同口径比对：

| 样本 | 可比候选 | 规范化来源观察值 | match | no_data | mismatch |
|---|---:|---:|---:|---:|---:|
| 平安银行 `000001` | 104 | 895 | 10 | 94 | 0 |
| 贵州茅台 `600519` | 154 | 1013 | 16 | 138 | 0 |
| 中国平安 `601318` | 56 | 791 | 10 | 46 | 0 |
| **合计** | **314** | **2699** | **36** | **278** | **0** |

“合并期末”标记的是主体口径，没有提供累计期间文本。适配器根据报表类别处理期间：资产负债表为时点事实，利润表和现金流量表的法定季末数按新浪接口已核实的年初至今语义设置 `period_start=当年 1 月 1 日`。非季末数据不推测起点。

复跑命令：

```powershell
backend/.venv/Scripts/python.exe scripts/p2_a_share_validation_probe.py
```

36 条 `match` 覆盖三家公司经生产抽取且可与新浪字段对齐的候选；278 条 `no_data` 都因新浪没有相同主体、币种、指标和期间的参考值，不作为通过。脚本退出码为 0 表示没有数值不一致；它不把 `no_data` 当成通过。新浪是辅助数据源，不代表交易所官方数据。

## 3. 三家公司年度金标准

`scripts/p2_a_share_fixture_capture.py` 从真实 PDF 与新浪缓存生成离线快照；表序号来自全量生产探针，格坐标和表页保留原始来源。金标准断言在[三家公司回归测试](../../backend/tests/test_facts_a_share.py)，快照位于 `backend/tests/fixtures/p2/`。

| 样本 | 期间 | 指标范围 | 金标准断言 | 来源 PDF SHA-256 |
|---|---|---|---:|---|
| 平安银行 `000001` | 2023、2024 年报 | `total_assets`、`total_liabilities`、`net_income`、`cfo_operating` | 10 | `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1` |
| 贵州茅台 `600519` | 2023、2024 年报 | 资产负债、收入、净利润和三类现金流共 8 项 | 16 | `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30` |
| 中国平安 `601318` | 2023、2024 年报 | `total_assets`、`total_liabilities`、`total_equity`、`net_income`、`cfo_operating` | 10 | `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2` |
| **合计** | — | 3 家公司、三大表、两年度 | **36** | — |

`2024年度` 年报发生额保留明确起止日并标为精确期间；裸年份不补成精确财年。平安银行现金流候选中两个不同源格重复呈现同值，两格均作为来源坐标金标准保留。新浪 AKShare 数据有浮点表示误差：PDF 格值按十进制精确断言，来源比较由校验器按既定容差判为 `match`；测试另要求来源值与 PDF 金标准差异不超过 0.001 CNY。

**完整金标准范围仍未完成**：36 项覆盖可由当前新浪适配器对齐的主报表核心候选；尚未覆盖指标字典全部科目、附注事实、半年报、单季度发生额和港股样本。

## 4. 质量门与数据库验证

正式命令：

```powershell
backend/.venv/Scripts/python.exe scripts/dev.py check
```

| 检查 | 实际结果 |
|---|---|
| Ruff lint | 通过：`All checks passed!` |
| Ruff format | 通过：176 files already formatted |
| Mypy | 通过：139 source files，0 错误 |
| 单元测试 | 700 passed，67 deselected，1 个已知 Starlette/httpx 告警；109.17 秒 |
| PostgreSQL 集成测试 | 67 passed，700 deselected，1 个已知 Starlette/httpx 告警 |
| 合并分支覆盖率 | **90.16%**：5215 statements、405 missed、1566 branches、152 partial；阈值 89% |
| 全量质量门 | `dev.py check` 完成并输出“全部检查通过” |
| Alembic | 通过：`No new upgrade operations detected.` |

覆盖率报告由当前 `.coverage` 转 JSON 后读取：`90.16369267069754%`，按两位小数记录为 **90.16%**。此前仅统计单测时为 **84.78%**；P2 的数据库路径由集成测试覆盖，因此 `dev.py cov/check` 现在将集成覆盖追加后再应用阈值。若数据库不可达，集成门会显示 SKIP，合并覆盖率仍会失败，不会将跳过算作通过。

## 5. 过程中发现并修复

| 探针或质量门 | 真实结果 | 修复与复测 |
|---|---|---|
| 茅台净利润真实样本 | 首轮金标准测试发现总 `净利润` 与 `持续经营净利润` 同时匹配，虽然样本数值相同 | 排除持续/终止经营子项；三家公司最终有 **36 项** 独立来源金标准断言 |
| Ruff | 首轮全范围检查发现 14 项行宽或导入问题 | 整理迁移 SQL、集成测试导入和探针格式；最终全范围检查通过 |
| Mypy | 首轮新夹具测试有 4 项动态 JSON 类型与可空值错误 | 收窄类型并显式检查可空字段；最终 **139 files** 通过 |
| 覆盖率 | 首轮单测 **696 passed / 84.78%**，低于 89% | 让覆盖率门追加 67 条真库集成测试；新增 A 股回归后正式质量门为 700 单测 + 67 集成，合并覆盖率 **90.16%** |

## 复跑方法

```powershell
backend/.venv/Scripts/python.exe scripts/p2_a_share_fixture_capture.py
backend/.venv/Scripts/python.exe scripts/p2_priority_probe.py --full
backend/.venv/Scripts/python.exe scripts/p2_a_share_validation_probe.py
backend/.venv/Scripts/python.exe scripts/p2_a_share_fixture_capture.py
backend/.venv/Scripts/python.exe -m pytest tests/test_facts_a_share.py tests/test_ingest_pdf_context.py --tb=short -ra
backend/.venv/Scripts/python.exe scripts/dev.py check
backend/.venv/Scripts/python.exe -m alembic check
```
