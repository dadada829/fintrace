# P3 摄入生产收据误签修复

已修复 **F-INGEST-01：已有语料跳过解析，却生成当前代码生产收据**。真实公开库的摄入命令现在在打开写角色前被正确拒绝，固定错误码为 `public_production_target_not_empty_rebuild_required`，实际退出码 1。现有公开语料保持；**新版生产与新版检索尚未执行，P3 正式验收仍开放。**

| 缺陷与影响 | 改动 | 验证 |
|---|---|---|
| 原脚本对旧报告走 existing_document_retained，却写当前 producer.json 并返回生产完成；会把旧抽取/切片误标为新版 | 新生产命令先用注册只读角色检查实例、角色、只读事务、固定 revision 及 12 张业务表；仅允许预置 metric_dict，有业务行即拒绝 | 真实 24 份原报告记录的驱动回放：旧流程保留 24、解析 0、声称当前生产完成；修复后写连接 0、解析 0、生产收据 0 |
| 只做初始预检不能覆盖期间出现已有文档、store_document 去重的竞争窗口 | 循环查到已有文档即失败；stored.created 为 false 时在事实流水线前抛错，事务异常退出 | 两种竞争状态均拒绝；事实流水线未执行，不输出完成摘要 |
| 执行中源码改变后仍可能签原配方的完成结果 | 完成前重新核对全部生产代码及依赖锁；发生变化仅保留局部真实收据 | 版本改变拒绝，局部收据保留，完成摘要不存在 |
| 驱动异常直接回显可能暴露连接凭证，而仅有异常类型又无法说明旧库拒绝 | 自定义错误只接受固定错误码；CLI 回显该码，其他异常仍仅给类型 | 实库明确说明需重建；动态消息/凭证拒绝回归通过 |

本次变更作用于公开评测生产脚本。该命令要求从空业务语料生产，不能用“跳过已存在报告”证明当前代码重新抽取完成。中断或既有语料的续生产需要另行实现有收据和版本核验的恢复路径；本次没有清库、改签原配方、修改旧收据或回滚共享库迁移。

旧行为回放使用[上一阶段实库快照](./2026-10-11-p3-calc-adapter-fix-evidence/corpus-before.json)的真实 24 个报告摘要、doc_id 和表计数，绑定原生产收据与摘要固定的旧脚本。数据库驱动被替换，回放连接和写入均 0；不将驱动回放声称为新的实际生产。修复后的 CentOS 命令则实际连接 `192.168.100.128:15432/fintrace_eval` 的注册只读角色，被拒绝后完整 corpus 与上一阶段仍同为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`。

| 最终质量门 | 实际结果 |
|---|---|
| 新增生产版本/拒绝回归 | 28 条 |
| 定向回归 | 135 passed；失败、错误、跳过均 0 |
| 当前工作树单元 | 2856 passed；106 integration deselected；失败、错误、跳过均 0 |
| 摄入任务与冗余索引迁移实库测试 | 9 passed；失败、错误、跳过均 0 |
| Ruff / 格式 / mypy | 通过；392 文件格式、245 源文件类型检查 |

实库测试范围是 `test_ingest_jobs_integration.py` 与 `test_p3_drop_dup_idx_migration_integration.py`，使用开发库 `192.168.100.128:5432/postgres` 的随机隔离 schema，未执行共享库 upgrade/downgrade。测试前后只读核对全部 17 张 public 表的完整业务行摘要、列/索引定义和 fts 函数定义，状态均为 `e4d2eccd70434014599222e71f875c58cd7c4011217d91d0c73e21a0591d4504`；临时测试 schema 遗留 0。9 条定向集成通过不代表其余集成或新版 24 份完整摄入已验证。

质量门包含你现有的摄入/迁移改动和本次改动。13 个原有工作区路径保持，未归入本次提交。单元、定向及集成各有 1 条同源第三方 Starlette 弃用告警；原始 JUnit、日志及初次探针/CLI 元数据按原字节保存在 ZIP，对外 JSON 从实际元数据规范导出。未启动任何 VM、未修改 root SSH 或私有权限、未读取 Holdout。

下一步需保留旧评测库及收据，准备新版公开生产目标，按当前完整候选重新抽取、向量化和建立独立绑定，再重跑 160+42。上一阶段旧交付重计分的 85/203 来源组、63/160 完整来源题保留为历史结果；不能作为新版检索成绩。来源期间文字/PDF 字形、组合题、year 精度及正式独立复核/隔离/密封仍待完成。

证据：[最终摘要](./2026-10-11-p3-ingestion-provenance-fix-evidence/summary.json)、[旧代码固定快照](./2026-10-11-p3-ingestion-provenance-fix-evidence/before-runner.snapshot.txt)、[旧流程回放](./2026-10-11-p3-ingestion-provenance-fix-evidence/before-replay/summary.json)、[修复后回放](./2026-10-11-p3-ingestion-provenance-fix-evidence/after-final/summary.json)、[实库命令与退出码](./2026-10-11-p3-ingestion-provenance-fix-evidence/live-cli-result.json)、[公开 corpus](./2026-10-11-p3-ingestion-provenance-fix-evidence/corpus-after-live-refusal.json)、[开发库测试前](./2026-10-11-p3-ingestion-provenance-fix-evidence/development-before.json)、[测试后](./2026-10-11-p3-ingestion-provenance-fix-evidence/development-after.json)、[静态检查](./2026-10-11-p3-ingestion-provenance-fix-evidence/static-checks.json)、[原始质量门 ZIP](./2026-10-11-p3-ingestion-provenance-fix-evidence/quality-results.zip)、[文件摘要](./2026-10-11-p3-ingestion-provenance-fix-evidence/files.sha256.json)。首次独立复现的原输出另存 before-reproduction，未覆盖。

在新目录复跑驱动回放；真实摄入命令当前预期退出 1：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_probe_ingestion_provenance.py before --output backend/var/p3-provenance-before-new
backend/.venv/Scripts/python.exe scripts/p3_probe_ingestion_provenance.py after --output backend/var/p3-provenance-after-new
backend/.venv/Scripts/python.exe scripts/p3_public_corpus.py ingest --output backend/var/p3-production-attempt-new
backend/.venv/Scripts/python.exe scripts/run_integration.py --require -- tests/test_ingest_jobs_integration.py tests/test_p3_drop_dup_idx_migration_integration.py
```
