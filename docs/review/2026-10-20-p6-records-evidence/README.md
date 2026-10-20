# P6 结果记录与无回执恢复原始证据

最终结论见[实现记录](../../implementation/2026-10-20-p6-result-records.md)。`results.json` 逐测试指定有效 XML 来源，`candidate.json` 绑定八个最终源文件和运行时/依赖；源文件副本在 `source/`。

有效百组为 `records-v1/records-direct-*.json` 的 50 组及 `records-query-v2/records-*.json` 的 50 组。v1 查询记录仅保留历史，不叠加进最终分母。无回执四案在 `no-receipt-v1/`；无效原用量、深度边界、审计失败回滚和恢复代表例各有对应 JSON。`unit-hook.xml` 与 `code-commit-hook.log` 是本次实际提交钩子输出。

`baseline_large_probe.py` 从 Git `1a99d26` 只加载旧版网关，使用当前受控假服务产生大响应，在随机 schema 实测旧记录缺口。它不回退共享库或修改工作区源文件。`before*.xml/log`、`unit-scope-v1.*`、中间检查和深度修订前的结果是历史，不计入最终通过数。

从仓库根设置 `PYTHONUTF8=1`，在 backend 使用 `.venv/Scripts/python.exe`，并把仓库根加入 `PYTHONPATH`。复跑主入口：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_result_records.py
.venv/Scripts/python.exe -m pytest tests/test_p6_result_records_integration.py tests/test_p6_no_receipt_process_integration.py -m integration
.venv/Scripts/python.exe -m pytest tests/test_p6_workflow_integration.py -m integration
.venv/Scripts/python.exe -m pytest tests/test_p6_call_matrix_integration.py tests/test_p6_process_crash_integration.py -m integration -k 'api or workflow or trial-01'
```

实际分组包括：`records-v1.xml` 选择直返两项；查询修订后执行 `records-query-v2.xml` 的两个查询路径及无效原用量负例；`recovery-final.xml` 补受影响恢复；`deep-final-v2.xml` 验深度正负例和查询已知费用。原始同名日志保留完整命令输出。设置 `P6_ACCEPTANCE_EVIDENCE_DIR` 可生成逐组 JSON，目录相对于 backend。

这里只运行随机 `p6_test_<uuid>` schema、受控输入、独立假 MCP 和探针；不访问 P3 冻结语料/Holdout、不调用收费模型、不真实外发/删除。操作者/供应商真实身份权限隔离未由本专项替代。

`prepare_evidence.py` 从实际 XML/JSON 生成去重清单；`SHA256SUMS.json` 按原始字节封存，排除索引自身。所有旧失败与中间结果保留，Markdown 只汇总最终有效指标。
