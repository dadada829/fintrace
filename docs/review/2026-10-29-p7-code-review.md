# P7 代码审查与职责归位

日期：2026-10-29。基线：`cad1066`，修改尚未提交。

## 模块边界

P0～P7 是交付阶段，不作为运行时代码的模块边界。本次按用户确认的方向移除
`app/p7`，复用既有运行、尽调和治理模块，不建立独立执行内核。

| 原模块 | 新位置（相对 backend/app） |
| --- | --- |
| p7/read_model.py | runs/read_model.py |
| p7/events.py | runs/event_projection.py |
| p7/cursor.py | runs/cursor.py |
| p7/cost.py | runs/cost_view.py |
| p7/report.py | diligence/report_reader.py |
| p7/sources.py | diligence/source_reader.py |
| p7/context.py | diligence/context_audit.py |
| p7/access.py | gating/run_access.py |
| p7/legacy.py | gating/run_guards.py |
| p7/contracts.py | api/schemas/read_models.py |
| p7/api.py、api/routers/p7.py | api/routers/run_views.py |

外部 `/p7` 路径、`p7.enabled` 配置、响应版本及既有审计产物身份保持兼容。
阶段测试名称与历史实施记录保留；历史记录中的旧路径是当时的代码快照。
响应契约保持集中，业务读取分别归属领域模块，由路由组合。

## 发现与修复

| 编号 | 发现与影响 | 修复 | 回归 |
| --- | --- | --- | --- |
| F-01 | 创建入口只验证身份，未保存创建者；普通创建者无法按所有者范围读取任务，幂等键也没有主体隔离 | 在创建前冻结 `execution_config.run_creator_id`；查看、操作和列表统一解析归属；幂等命名空间按主体隔离，创建事务重验授权 | 新旧入口两主体同请求创建、同主体重试、列表隔离、跨主体读取/取消拒绝，以及无全量权限的报告发布链 |
| F-02 | `cost._step_cost` 接受缺少或非法 `price_basis_sha256` 的金额，错误计入已计算费用 | 缺有效价格身份时返回 unknown_price，不计入金额合计 | 三种缺失/非法价格身份；原多币种测试补全冻结价格前提 |
| F-03 | 跳过不兼容回执后仍可宣称零模型调用；not_sent 无释放账本也被当作证明 | 解析异常禁止零模型确认；每个 not_sent 必须有对应 reserve/release 且无 settle | 不兼容版本、非法 calls、无释放证据三个用例；保留有完整释放证据的正例 |

F-02/F-03 的回归在修复前实际得到 **6 failed、7 passed**，断言分别为
`computed != unknown_price`、`zero_model_confirmed=True`。修复后的费用测试通过。
F-01 真库验证进一步确认 `principal_id` 受治理专用约束，尽调执行配置初始化后不可修改，
因此创建者身份在首次插入前冻结，不扩大治理权限、不放松数据库约束、不追认历史任务所有者。

## 验证

使用项目 `backend/.venv/Scripts/python.exe`，最终有效结果如下：

| 检查 | 结果 |
| --- | --- |
| P7 单元/接口及受影响的配置、身份、生命周期回归 | 153 passed |
| P7 运行读模型、上下文在线审计真库回归 | 13 passed |
| P7 报告发布链及新旧创建入口隔离真库回归 | 3 passed |
| P5 旧创建路径并发幂等回归 | 1 passed，11 deselected |
| Ruff、格式检查 | 通过 |
| mypy（改动涉及的模块与新增测试，18 个文件） | 通过 |
| git diff --check | 通过 |

集成结果是按影响范围分批执行后的有效结果，不是全仓一次性验收。
报告测试最后一批修正了新增夹具缺少审计 DDL，以及原有断言仍预期 v2 而当前报告为 v3；
其他 13 个真库测试没有受该测试夹具修改影响，复用本次通过结果。
测试存在第三方 Starlette 弃用告警。完整应用在精简 P5 测试 schema 中启动时，
后台索引扫描还会记录缺少 `index_jobs` 的错误；本次验证的是指定运行/报告链路，
不据此声称整个应用依赖健康或索引链路验收通过。

原始最终输出位于工作区 `tmp/p7-refactor-unit.log`、`tmp/p7-refactor-integration.log`
（其中报告测试失败由下一批补测关闭）、`tmp/p7-report-final.log` 和
`tmp/p7-legacy-create-regression.log`；日志为本地验证产物，不纳入业务代码。

真库测试使用随机测试 schema；未对业务 schema 做迁移。

复跑入口（工作目录 backend）：

```powershell
$py = '.venv/Scripts/python.exe'
& $py -m pytest tests/test_p7_api_contract.py tests/test_p7_contracts_and_access.py tests/test_p7_cost.py tests/test_p7_sources.py tests/test_p7_context.py tests/test_p7_report_expansion.py tests/test_p4_runs_config.py tests/test_envelope.py tests/test_p6_identity_and_page.py tests/test_config.py tests/test_lifecycle.py -o addopts= -q
& $py -m pytest tests/test_p7_report_integration.py tests/test_p7_read_model_integration.py tests/test_p7_context_online_integration.py -m integration -o addopts= -q
& $py -m pytest tests/test_p5_workflow_integration.py -k same_request_concurrently -m integration -o addopts= -q
```

本次不替代 P7 正式退出验收：前端、真实账单对账及上下文压缩质量门仍按原计划管理。
