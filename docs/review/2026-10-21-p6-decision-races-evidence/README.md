# P6 决策竞态与首版基线证据

最终分母见 results.json；final.xml 为 20 项新增集成，legacy.xml 为 9 项原流程回归，unit-scoped.xml 为 7 项新增单元，unit-hook.xml 为当前工作区钩子单元。baseline-final.xml 与 baseline-final/ 为唯一基线口径；latency-final/ 为 nearest-rank 汇总。

candidate.json 冻结源码/配置和实际解释器依赖，source/ 保存 7 个本轮修改文件。已有源码可由 results.json 的 code_commit 还原。SHA256SUMS.json 覆盖本目录除清单本身以外所有文件。

在仓库根设置 PYTHONPATH 为仓库根、PYTHONUTF8=1；进入 backend，使用 .venv/Scripts/python.exe -m pytest tests/test_p6_decision_races_integration.py tests/test_p6_dispatch_boundaries_integration.py -m integration。需要现有私有测试 PostgreSQL，fixture 使用新随机 schema/真实受限登录，测试结束清理。设置 P6_DECISION_EVIDENCE_DIR 可保存 JSON。

单独运行 tests/test_p6_decision_races_integration.py::test_fifty_uncontended_create_approve_read_baseline，再用 scripts/p6_governance_latency_summary.py --input <baseline.json> --output <新目录> 汇总；不要同时运行其他负载测试。不需要任何付费模型请求。

repro/、repro-binding/、repro-cancel-v4/ 是真实缺陷反例；repro-cancel、v2、v3 是夹具 SQL 修正过程，cancel-fix-v1 是收敛检查修正前记录，不能当作最终结果。boundaries-v1 在超时排查中中断，无有效完整 JUnit；boundaries-v2 揭示测试 worker 注册表未与 API 对齐；boundaries-v3 修正后 11 项通过，final 为完整 20 项。原日志不覆盖。

primary-v1/fix-v1 等为中间专项；final/baseline.json 同时有并行回归负载，不能替代单独基线。interruption-cleanup.json 仅涉及被中断夹具的精确随机命名空间，未触及其他库/角色。日志 PostgreSQL URI 密码遮盖记录见 redaction.json；无私钥、令牌配置或 DSN 文件归档。
