# 上传事实作业与 API 接线证据

阶段 2 完成主体标识注册、独立持久作业、待确认续跑、原输入恢复、独立重试和指定历史文档补产。普通上传的解析事务登记原解析快照及作业，提交后自动调度；事实不依赖向量化成功。默认旧实例不自动启用，须在已登记独立实例迁移后显式配置。

本批 63 项定向单元检查和 10 项真实 PostgreSQL 集成检查全部通过，失败／错误／跳过均 0。集成用受限应用角色，DDL 由维护角色仅在新独立数据库／随机测试 schema 执行，不在业务请求中使用维护连接。10 案为工程构造输入，不是新增金融 Gold；完整真实原件的应用启动验收由阶段 3 单列。

`migration-check.json` 记录真实迁移往返及三张新表的列／约束核对；`runtime-manifest.json` 绑定源码及处理摘要；两个 JUnit 文件是实际结果。`summary.json` 汇总最终有效数字。原失败及临时环境问题留在 private；最终没有跳过或放宽门禁。

复跑单元：`backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_upload_issuer.py backend/tests/test_facts_source_snapshot.py backend/tests/test_p1_ingest_contracts.py backend/tests/test_migration_file_discipline.py backend/tests/test_fact_production_contracts.py -q`。

真实库复跑：先准备新的独立库与受限角色，在本机设置 `FINTRACE_UPLOAD_FACTS_RESOURCES` 指向 private 资源文件，再运行 `backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_upload_facts_integration.py -m integration -q`。没有显式资源时跳过，不回落默认库；该资源文件含凭证，不进入 Git、不打印内容。

已修复回归：enqueue 的 flush 之后必须整体重赋 JSONB 进度才能保存事实作业 ID；失败回滚及中断恢复测试保持。阶段 1 的 P3 控制台检查曾因系统 TEMP 权限失败，任务专用 TEMP 单项复测和完整提交门禁已通过，不改 P3 实现。

使用与启用见[运行说明](runbook.md)。Gold 74（36 正／38 负）、同业画像与生产边界保持，网络／模型增量为 0。
