# P2 Meta HTML 主表 Revenue 恢复

基线 `c74e0e4`。已复现的 Meta FY2025 收入主表第 26 表使用裸 `Revenue`，其 iXBRL 概念同时对应总收入与净销售额，旧抽取器无法消歧。此次仅在原生 HTML、明确合并收入主表、首个金额行、完整 Revenue 标签及同币种货币源格同时成立时选择总收入；全局标签字典、PDF 和表格降权规则不变。

| 结论 | 关键改动 | 实际验证 |
| --- | --- | --- |
| Meta 三年营收恢复 | 总收入/净销售额共用概念增加主表限定消歧 | 修复前真实回归 1 失败、14 通过；修复后与 R09 合并 24 通过、0 失败、0 跳过 |
| 既有候选保持一致 | 不扩大全局 Revenue 别名 | 五份完整原件共 735 表：新增 3，删除 0；其余四案候选完整字段无变化 |
| 源格和期间准确 | 绑定原始第 26 表第 3 行 | 2025/2024/2023 年分别为 200966/164501/134902 百万美元，列 4/10/16，均为完整年度、合并、精确期间 |

产品文件已通过 Ruff 与 mypy；提交时执行项目既有全量后端单元测试门禁，结果保留在私有 `backend/var/p2-meta-revenue-20261025/commit-gate.log`。原始修复前后完整候选、源文件绑定和首次失败日志保留在同一私有目录。

可复跑：在仓库根使用工程 Python 执行 `docs/review/2026-10-25-p2-meta-revenue-evidence/verify.py`，校验五案完整候选差异与聚焦报告；聚焦测试为 `backend/tests/test_meta_html_revenue.py` 和 `backend/tests/test_r09_html_input.py`。

证据：[结构化汇总](../review/2026-10-25-p2-meta-revenue-evidence/summary.json)、[校验器](../review/2026-10-25-p2-meta-revenue-evidence/verify.py)。本阶段数据库写入 0、模型调用 0、Gold 新增 0。历史 C3 来源复核和缺口记录不回写；真实工程输入准入另立新批次。Gold 仍为 71 条，业务方向、阈值和 B1 窗口尚未关闭。
