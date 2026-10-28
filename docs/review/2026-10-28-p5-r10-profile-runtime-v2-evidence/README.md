# P5 R10 真实来源登记及恢复证据

[阶段记录](../../implementation/2026-10-28-p5-r10-profile-runtime-registration.md)汇总32文档、33作业含1历史失败、941 XML字段块、2／5／6项检查及完整画像开放边界。本目录名称沿首次v2恢复准备保留，同时归档v3最终结果。

- runtime_v2.py：显式加载deferred原件列，保留原首份成功检查点；v2在首份XML被默认解析器拒绝后停止。
- ownership_parser.py、runtime_v3.py：仅原32份SHA白名单，XML通过已有parser注入点形成路径／原值块；XML仍unknown，不产表格或财务事实。只对明确诊断的旧XML失败作业调用原生retry，其余按新版本首次执行。
- launch-v2.ps1／launch-v3.ps1：真实工程SID校验、隐藏工作进程及独立执行收据，不接受负责人身份代跑。
- v1／v2／v3-execution.raw：Windows原始收据；对应json为无BOM的可读归档，原始字节不覆盖。v1／v2失败日志另保存脱敏副本，完整日志仍在私有目录。
- runtime-result-v3.json：真实工程32来源回执；reader-verification.json为负责人独立只读回查，不是模拟结果。
- verify_reader.py：校验原件、实际doc／job身份、类型、XML路径原值、原失败作业保留和零事实／向量。
- profile-source-bindings.json：四案来源映射与旧年度财务快照身份分别保存；完整画像回执、集团及可得日均未生成。
- recovery-bindings.json：原269文件不变及5个恢复增量摘要；v3-deployment-hashes.json单列v3部署摘要。
- bootstrap-receipt.json／engineering-processes.json／console-submit-v2.json／console-submit-v3.json：实际工程身份、启动及空闲终端固定命令的提交证据；当前是否存活须重新查询，不能把归档PID当作实时状态。
- deferred-tests-final.xml／xml-parser-tests.xml／reader-contract-tests.xml：分别2／5／6项最终检查。deferred-tests.xml是首次检查快照，不重复计数。

只读回查：`backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence/verify_reader.py`。需要保留的受限reader资源与真实数据库；缺失即失败，不回落维护角色。

runtime_v2／runtime_v3及launch脚本均为历史执行入口，**不能当只读复放重新启动**。首次XML失败已按明确版本恢复；不得重复提交、换库或伪造成功回执。应用核心与原包未改，XML适配仅本批生效，不声称普通上传已增加通用XML支持。
