# R10 六原则与方案 A 采纳证据

实际政策选择已登记，冻结 `adr0063-a-v1`；从 4 份既有快照读取 4 个准确年度收入事实并分带，31 项检查通过。画像、经济集团、统计参数及生产仍未批准，Gold 74，数据库写入／模型 0。

[原问答及范围](decision.json)、[冻结政策](policy.json)、[原快照字节绑定](input-bindings.json)、[逐公司技术归属](size-assignments.json)、[最终汇总](summary.json)、[阶段记录](../../implementation/2026-10-26-p5-r10-policy-a-adoption.md)。归属记录保留实际收入 fact_id、doc_id、表／格及原件摘要，政策只取收入，不取毛利计算分界。

在仓库根离线重放，无数据库或网络：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-policy-a-evidence/apply_policy.py
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-policy-a-evidence/record_result.py
```

最终测试采用 `policy-final-tests.xml`。`tests.xml` 保留首次测试夹具的 1 失败／28 通过，`final-tests.xml` 为补足两项原则边界检查前的 29 项成功结果，不与最终 31 项叠加；完整失败日志／源码位于本批 private。四个新规模标签仅是技术候选，经济集团为空、回执与业务同业标记为 false，不凭同带认定同业。旧输入／快照／报告及旧提议记录仍保留历史状态。
