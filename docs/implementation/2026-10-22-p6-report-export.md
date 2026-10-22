# P6 已签核报告的真实本地导出

- 日期：2026-10-22（Asia/Shanghai）。
- 授权：负责人已采纳 ADR-0061 并要求实施；本地分阶段提交，不推送。
- 承接：[ADR-0061](../adr/0061-p6-published-report-local-export.md)、[报告授权与签核模块](2026-10-22-p6-report-authority.md)。
- 范围：真实本地 JSON 适配器和授权、审批、工作流、回执恢复接线。生产默认关闭，P6/WP06 与真实财务内容认可保持开放。

## 实现

真实配置采用独立 `reports.local-export` 能力，仅登记 `export_report`、`get_tool_receipt`，由运行时生成受管服务命令。旧假服务注册表保留原政策。部署清单绑定部署/存储身份、绝对数据库路径、有限字节/回执容量及执行时限；缺库、清单不符、非 WAL、重解析路径均拒绝接入，不自动新建空库。

申请只接受发布版本、签核引用、规范目标等元数据。网关从真实 P5 publication、冻结输入和程序核验结果装配同一份规范 JSON；意图与传输模型分别入政策指纹。正文上限 1 MiB、完整 JSON-RPC 上限 2 MiB、意图和回执分别上限 16 KiB。专用预览显式选择允许字段，审批摘要包含签核身份/版本与字节摘要；正文和 Base64 不进入治理预览。

首次登记、批准和发送前重新验证当前主体政策、报告授权及签核状态。排序锁定所有相关主体、报告授权/资源和状态头，再进入步骤/调用/审批锁；内联工作流首次登记也遵循这一顺序。撤回与 dispatch 使用相同状态头和持久发送事务竞争。dispatch 已提交后，撤回不撤销原在途事实，也不提前释放其 pin 或预算。

SQLite 在同一事务保存字节、效果/目标占位和当前调用终态。相同效果的新调用只增加绑定新 call 的 `reused` 回执，不重复保存字节；同一调用不能改写原终态。目标/业务额度拒绝持久保存 `rejected_not_executed` 后才提供最终未执行证明。网关在同一 PG 事务结算已知费用、标记调用/步骤/run 失败并释放占位；普通 MCP 错误、缺失回执和未提交事务继续保持 unknown。

恢复按原调用、动作指纹、完整请求摘要、部署/存储身份和版本校验回执。错误最终性、错误来源或旧调用回执不进入成功结算；查询自身的可信费用独立结算。真实配置下，未显式给预算的 HTTP 申请固定为一次业务调用加最多五次查询的额度；显式不足的预算拒绝登记，不事后增加 run 预算。

导出读取先核验 PG 当前领域权限与报告授权，再使用 SQLite 只读连接按当前主体/报告定位产物，核对字节后返回。已认证但无权的报告内容读取统一 404，认证缺失/无效仍 401；旧 report/findings/citations 同样保护。最小页面提供完整原文、签核/撤回与状态版本，浏览器凭据只保存在内存。

## 最终验证

| 检查 | 最终通过 | 范围 |
| --- | --- | --- |
| 存储/stdio/真实写进程终止 | 50/50 | 41 存储、5 stdio、4 提交前后强制终止 |
| 授权与 dispatch 竞争 | 10/10 | 真实 PG 阻塞、双胜负、独立签核人撤权、内联锁序、读取隔离 |
| 真实导出与回执恢复 | 16/16 | 创建/复用/拒绝、身份篡改、错误查询证明、HTTP 与正文边界 |
| 真实 Chrome 完整链路 | 1/1 | 完整内容签核、撤回重签、L2 审批与授权下载 |
| 受影响既有集成 | 74/74 | 14 报告授权、1 迁移、7 治理、13 发送边界、17 内联工作流、22 P4 repository |
| 提交强制单元 | 4957/4957 | 包含上述 50 项执行端用例，不与专项分母相加 |

以上最终用例失败/错误/跳过均为 0；15 个生产模块聚焦 mypy 通过，离线锁、全量 Ruff/格式及提交钩子通过。各组按影响范围执行并保留原始结果，不拼成一次统一冻结验收。

代码提交 `134ed6ace2fcd0382745aa2796fba3b9ed2da77c`。证据见[结果清单](../review/2026-10-22-p6-report-export-evidence/results.json)、[源码绑定](../review/2026-10-22-p6-report-export-evidence/source-bindings.json)与[逐文件摘要](../review/2026-10-22-p6-report-export-evidence/SHA256SUMS.json)。


实际 P5 AAPL 受控发布报告为 **92,119 字节**，不是为体积测试任意拼装的正文。浏览器逐字展示后完成 approve → withdraw → approve，状态版本为 0 → 1 → 2 → 3，再经既有 L2 审批、inline worker 真实导出和授权下载；独立 SQLite 读回与浏览器计算的 SHA-256、字节数一致。这是工程输入与交互验证，不代替负责人对财务结论的人工认可。

撤回竞态使用真正重叠的 PG 事务及 `pg_blocking_pids()` 证明等待关系，检查发送次数、实际 SQLite 行、预算和 pin；内联锁序回归另用 NOWAIT 证明等待较小 signer 时未抢先锁 requester。进程终止测试实际终止独立 Python 写进程，覆盖成功/拒绝事务提交前后，不把测试包装器丢响应等同于进程崩溃。

正文边界检查覆盖治理 run 的 canonical_args、args_preview、审批摘要、审计 payload 与事件，均不含 Base64 字段或选定的原文片段。正常成功路径捕获日志为零；错误响应不回显正文另由 stdio 负例验证，不能把零日志扩大为所有日志路径证明。

恢复用例显式把 `unconfirmed_calls` 挂起 run 放回受控核验队列，再由真实 CAS 领取、查询权威回执；不是自动重新发送业务，也不是证明重启会自动解除挂起。相同效果 B 用 A 的回执冒充时保持 unknown，随后查询 B 自己的 `reused` 回执才完成结算。

首轮触发的 run 失败未收敛已修复，并由直接/查询恢复的权威拒绝覆盖。测试夹具的 lease 配对、挂起领取及浏览器视口点击问题已修正；原始失败记录保留，最终成绩不采用失败或跳过项。现有 Starlette/httpx 弃用告警仍存在。

## 复跑

在 `backend` 下使用项目解释器；集成用例只写随机自有 schema，不能改成升级受保护业务库：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_report_store.py tests/test_p6_report_stdio.py tests/test_p6_report_store_crash.py
.venv/Scripts/python.exe -m pytest -m integration tests/test_p6_report_export_integration.py tests/test_p6_report_dispatch_races_integration.py tests/test_p6_report_browser_integration.py
```

受信任部署可用 `python -m app.mcp.report_server --manifest <清单JSON> --initialize` 显式初始化一次空的自有目录；应用运行时不会初始化。报告授权继续使用 `scripts/p6_report_authorize.py`；生产账户、实际授权和真实内容签核未在本轮执行。

## 资格边界

本轮是增量代码/专项验收，没有把旧冻结候选的十组、独立延迟或 Windows 成绩移植到新代码，也不声称新候选总入口 passed。后续按 ADR 第三阶段冻结新候选并验证适用门。

SQLite WAL/FULL、重启和真实进程终止已有专项；Windows 导出目录及 WAL 在实际服务账户下的 ACL、生产备份恢复和断电耐久性尚未取得资格。当前不能仅靠 SQLite 自身识别同身份历史备份回滚；不得直接恢复旧备份后继续接入，应停止服务并按在途调用处理，另行完成恢复流程验收。同账户任意改库也不属于只读连接选项能防止的权限边界。

未外发、未删除、未付费、未启用生产；原 P3 文档 12 行增加及未跟踪工作保留，不纳入本阶段提交。
