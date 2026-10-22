# P6 正式独立延迟门

2026-10-22（Asia/Shanghai）。承接 [P6 交接](2026-10-22-p6-handoff.md)，补正式独立延迟执行、回执登记和 status 语义复核；WP06 与生产资格仍分别验收。

统一入口新增 `latency --candidate ...`，只启动冻结的单个基线用例。实际 pytest 子进程持有仓库级 OS 排他文件锁，功能组也通过同一锁执行；跨候选的正式验收串行，控制器中断不会释放仍存活子进程的锁，进程退出由 OS 释放。锁不管理绕过统一入口的手动测试，测量期间仍应避免其他重负载。

证据绑定候选 SHA256、nonce、独立 run_id、实际 PID、完整用例身份及成功退出。status 重读 JUnit、日志、原始样本与执行记录的摘要，并验证受限数据库实际登录、禁止直接审计写入、业务发送 0、并发 1、池 8、无预热剔除、每操作恰好 50 个正整数纳秒样本，再按 nearest-rank 独立重算全部统计。汇总只作为本机 ASGI + PostgreSQL 工程观测，不增加未批准的 SLA 阈值。

每次执行新建尝试目录，不覆盖回执；最新尝试失败、中断或不完整时不能继承历史通过。冻结清单增加延迟配置/用例和单元测试使用的四个历史证据夹具，旧样本仅用于门契约测试，不作为新候选实测结果。

| 验证范围 | 本轮结果 |
| --- | --- |
| 新增门契约、原统一入口及分位数定向测试 | 73 通过，失败/错误/跳过均 0 |
| 定向静态检查 | 通过；使用 backend 工作目录及项目配置 |

定向命令：`backend/.venv/Scripts/python.exe -m pytest -o addopts= -q backend/tests/test_p6_isolated_latency.py backend/tests/test_p6_unified_acceptance.py backend/tests/test_p6_governance_latency_summary.py --junitxml=backend/var/p6-formal-latency-20261022/focused-junit.xml`。提交钩子自动执行依赖锁、全范围 lint/format 及非集成单元；精确结果在后续证据封存时补记。

负例覆盖异源候选/nonce、篡改原始文件、重算摘要后仍不合法的样本/汇总/登录/配置、缺样本/重复序号、错误用例、JUnit 跳过/失败/错误/损坏、最新尝试不完整及控制器中断；另以真实子进程证明并发锁拒绝且崩溃后释放。

本记录的实现提交之后须新建候选，串行实测独立延迟，再重新核验十个功能分组和实际 Windows 双身份门；不能复用旧候选回执。真实 L2/L3 适配、供应商能力、报告内容签核与生产生命周期继续开放；模型付费调用 0，生产保持未启用。
