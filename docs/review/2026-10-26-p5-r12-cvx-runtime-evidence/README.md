# Chevron R12 专用业务库登记及原生规则证据

实际结果：真实工程账户登记 1 份完整年度输入，资格白名单含 1 份既有意见回执＋6 处数字分类；原生 R12 返回 `triggered`。工程 reader 和负责人 reader 重建真实来源、读取同一持久输入并重算，两次结果一致。13 项预检及 7 项执行后检查全部通过，Gold 74 不变，来源库写入和模型发送均为 0。

- [阶段记录](../../implementation/2026-10-26-p5-r12-chevron-runtime.md)、[机器汇总](summary.json)、[产品门禁](product-gate.json)。
- [实际登记](artifacts/registration.json)、[持久输入读回](artifacts/inputs.json)、[R12 结果](artifacts/r12-result.json)、[工程 reader](artifacts/engineering-reader.json)、[负责人 reader](artifacts/owner-reader.json)。
- [实际权限审计](privilege-audit.json)、[库准备结果](database-ready.json)、[运行文件清单](runtime-manifest.json)、[传输及执行后逐字核对](deployment-receipt.json)、[实际工程退出状态](execution-status.json)。
- [前继回执溯源](../2026-10-26-p5-r12-cvx-binding-evidence/receipt-provenance.json)保持原样。本批 `disclosure.json` 与前继逐字相同；新日期不是新的人类意见。

专用业务库 `fintrace_p5_r12_run_e569dbdb2f5849a4` 和工程目录 `D:/fintrace-engineering/p5-r12-runtime-20261026/execution` 均保留。维护连接仅用于负责人侧准备，未复制至工程目录；业务 writer 仅可 SELECT／INSERT `diligence_inputs`，reader 仅 SELECT。旧 Chevron 来源库、原件及其原冻结绑定不变，只复制了受限 reader 连接。

本案完整原文有 4 处引用编号、2 处日期，无财务金额。年度快照的 0 项事实不是抽取失败，而是明确的 R12 披露输入范围；旧 R09 只有两个时点事实，本批不消费它们。`prepared-inputs.json`、`preflight-result.json` 为负责人事前预检，实际登记和两次读回另存 `artifacts/`，逐字比对。

在仓库根离线复核最终摘要（不连数据库）：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r12-cvx-runtime-evidence/record_result.py
```

需要重新回查保留的实际库时，只运行读取入口；需专用 reader 和冻结执行包可用，不换库、不重建来源：

```powershell
& D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B D:/fintrace-engineering/p5-r12-runtime-20261026/execution/docs/review/2026-10-26-p5-r12-cvx-runtime-evidence/run.py --check
```

`prepare.py`、`bootstrap-engineering.ps1` 和 `launch-engineering.ps1` 是已完成的初始化／写入入口，无需重送。`attempt001/` 保留初始化 ACL 顺序失败材料，未覆盖旧目录；产品首次格式／换行及括号 ASU 识别失败快照保留在负责人 private。`postflight-tests.xml` 是早期成功检查，最终结果使用 `postflight-final-tests.xml`，不将两次 7 项重复计数。没有创建 workflow run、报告、发布或签核，不能以本案结果关闭 M4／M5。
