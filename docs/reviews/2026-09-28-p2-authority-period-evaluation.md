# 2026-09-28 P2 权威度裁决与 JPM 期间复核

## 范围

本轮收口 P2-1/P2-4 的跨表排序、表内合计行评测和 JPM Selected 表期间核对。写入端和评测端共用 `candidate_order_key`：先按来源权威度、格式、抽取器降序；同权候选再按表序号、行、列稳定排序。来源坐标只打破同级候选的平局，低权威的早出现表不会因此抢先写入。

抽取器另补了一个小节边界：原始标签是合计行时结束当前 section。此前 JPM 分部摘要里的 `Employees` 会继承上一段 `Net income/(loss)` 前缀，被错误抽成净利润。

## 可复现验证

运行目录均为仓库 `backend/`：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_facts_extractor.py tests/test_facts_authority.py -q --tb=short -ra
.venv/Scripts/python.exe ../scripts/p2_eval_set.py
.venv/Scripts/python.exe ../scripts/p2_jpm_period_probe.py
```

结果：

| 检查 | 样本与判据 | 实际结果 |
|---|---|---|
| 抽取器与排序回归 | `test_facts_extractor.py`、`test_facts_authority.py` | **77 个测试通过**，退出码 0；有 1 条已知 Starlette/httpx deprecation warning |
| P2 §A 表内合计行 | SEC 年报 18 份 | 631 个适用组，合计行优先丢弃 61 行，失败 **0** |
| P2 §B 全流权威度 | SEC 年报 18 份 | 354 个可判定身份，6 个低权威 `Total` 被正确压过，失败 **0** |
| JPM FY2023 Selected 表 | 表 73；`Net income` 源格行 11、列 3 | 原始表格值 **49,552**，期间 2023-12-31，匹配 |
| JPM FY2024 Selected 表 | 表 79；行 11、列 3/6 | **58,471** → 2024-12-31；**49,552** → 2023-12-31，均匹配 |
| JPM FY2025 Selected 表 | 表 72；行 11、列 3/6 | **57,048** → 2025-12-31；**58,471** → 2024-12-31，均匹配 |

JPM 的三份原始申报都确认表头标题为 `Selected income statement data`。评测脚本按精确表序号、标题、标签、格值和期间核验，避免把业务分部汇总表混进真值。完整复跑命令已列出；上表值均由生产 `parse_html_filing`、`extract_facts` 和 `detect_period_columns` 路径取得。

## 过程中发现并修正

| 首轮观察 | 原因 | 修正及最终结果 |
|---|---|---|
| §A 曾报 6 个失败；适用组 637、丢弃行 97 | 评测辅助谓词把 `Total net income/(loss)` 这类分部 subtotal 当成实体级 `net_income` 合计行；生产抽取器并不按这个宽松尾部条件判断 | 评测谓词与生产尾部规则对齐后为 631 组、丢弃 61 行、0 失败；这 6 个差值是判据范围收窄，不是将生产失败隐藏 |
| 新增 section 边界测试首轮失败 | extractor 测试用到 `normalize_label`，但首轮未导入该函数 | 补齐导入，新增 JPM 风格回归通过；最终抽取器与排序测试 77 通过 |
| JPM 全文搜索净利润曾出现错误候选 | 首轮探针将 Selected 表以外的分部摘要表并入期间结果 | 按精确 table ordinal 并校验表标题后，FY2023/2024/2025 三份报告均通过 |

## 限制与结论

- 当前可用的 FY2025 JPM 年报表 72 对应 **2025 / 2024** 两列；FY2024 表 79 与 FY2023 表 73 也呈现连续期间。
- TODO 中旧记录引用的 JPM 表 72 历史文件不在当前样本缓存，因此无法逐字重放旧快照。结论限于本轮持有的三份原始年报，不能据此宣称旧文件本身已被重新验证。
- 随后的数据库端到端回归发现 BABA FY2025 总资产此前会从同值 VIE 拆分表回读；来源权威分类现已修正并固定为审计主表 table 25，见[数据库端到端验收](./2026-09-28-p2-facts-database-e2e.md)。
- 18 份评测的 §A/§B 是权威排序与合计行选择评测，不等于 P2 全指标金标准验收；全覆盖范围见 [P2 总体验收记录](./2026-09-28-p2-acceptance.md)（该记录完成后补入）。
