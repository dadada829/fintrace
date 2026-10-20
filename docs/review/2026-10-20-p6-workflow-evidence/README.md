# P6 流程内审批增量证据

日期：2026-10-20。最终结论见[实现记录](../../implementation/2026-10-20-p6-workflow-approval.md)。本目录保留实际 stdout、JUnit、源文件摘要与聚合结果；失败快照不覆盖。`results.json` 逐项标明有效 XML 来源，增量复用不表示一次完整冻结运行。

## 复跑

在仓库的 `backend` 目录使用项目解释器；设置 `PYTHONUTF8=1`。P4/P5 文件会导入仓库根目录的 `scripts`，需将仓库根路径放入 `PYTHONPATH`。PostgreSQL 使用项目环境配置，每个集成夹具自行创建/清理随机 schema；禁止对共享源执行迁移。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Get-Item ..).FullName
$files = @(Get-ChildItem tests -Filter 'test_p6*.py' -File | ForEach-Object { $_.FullName })
.venv/Scripts/python.exe -m pytest @files -m 'integration or not integration' --tb=short --junitxml=var/p6-rerun.xml

.venv/Scripts/python.exe -m pytest tests/test_p4_oq9_metering_integration.py tests/test_p4_runs_repository_integration.py tests/test_p4b_workflow_integration.py tests/test_p5_workflow_integration.py tests/test_p5_api_integration.py tests/test_p5_policy_workflow_integration.py -m integration --tb=short --junitxml=var/p4-p5-rerun.xml
```

上面的完整 P6 命令用于未来复跑，不表示本轮执行过该合并命令；本轮实际分组如下：

- `contracts-v1.xml`：`test_p6_workflow_contract.py` 与 `test_p6_gateway_review.py`，17 项成功。
- `p6-regression-v1.xml`：其他全部 P6 文件，102 成功/2 失败；两项失败分别为旧恢复样例只提供一次预算、静态边界未登记独立查询模块。
- `receipt-final-v1.xml`：在 `test_p6_workflow_integration.py`、`test_p6_governance_resilience_integration.py`、`test_p6_identity_and_page.py` 使用 `-k 'unknown_keeps_source or receipt_query or verified_query_response or unknown_is_reconciled or unknown_stays_unknown or gateway_is_only_module'`；九项全部成功，替换对应的旧结果。
- `query-cache-redaction-before.xml`：嵌套假凭据写入查询缓存的真实失败复现，修复后的对应用例已纳入九项补测。
- `p4-p5-regression-v2.xml`：上述六个 P4/P5 文件，69 项成功；v1 的导入收集错误保留。

最终唯一 P6 用例合计 121 项成功，P4/P5 另计 69 项成功。Ruff/format/mypy 的真实命令及退出码在 `checks-final.json`，输出在同名日志。首次和中间专项结果仅供追溯，不再叠加计算通过数。

实现入口和测试输入摘要在 `candidate.json`；钩子如仅统一换行，不影响已验证的执行语义，摘要记录前后字节差异。`SHA256SUMS.json` 用于核对归档原始文件完整性。

实现提交为 `5191b68`。`code-commit-hook-v5.log` 证明所有适用钩子通过，含完整仓库单元测试；日志未输出该成功测试总数，不与上述分母重复相加。此前钩子的缓存/临时目录权限失败原样保留，最终进程环境与固定缓存身份分别见 `verification-environment.json`、`hook-cache.json`；未改变检查配置或跳过强制检查。
