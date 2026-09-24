# 2026-09-24 全量代码审查

## 结论摘要

本次审查覆盖当前工作树中的后端生产代码、测试、迁移、脚本、配置和既有 `docs/reviews/` 历史记录。未修改生产代码、测试代码或既有 review；只新增本记录并更新索引。

当前测试套件在正确工作目录下全绿，但仍有若干实现缺口和在线验证欠账。测试全绿不代表以下问题已经闭环。

## 审查基线与验证命令

工作树包含用户已有的未提交改动，审查以该状态为准。验证命令均从仓库根目录或 `backend` 目录执行。

| 命令 | 真实结果 |
|---|---|
| `backend/.venv/Scripts/python.exe -m pytest -q`（cwd=`backend` 时实际使用 `.venv/Scripts/python.exe -m pytest -q`） | 退出码 0，100% 通过 |
| `.venv/Scripts/python.exe -m pytest --tb=no -ra`（cwd=`backend`） | `653 passed, 56 deselected, 1 warning in 52.53s` |
| Ruff | 通过 |
| Ruff format | `145 files already formatted` |
| Mypy | `Success: no issues found in 118 source files` |
| `git diff --check` | 无输出、退出码 0 |
| `.venv/Scripts/python.exe -m alembic upgrade feb081462c5b:a3f1c0de5b27 --sql` | 成功生成升级 SQL |
| `.venv/Scripts/python.exe -m alembic downgrade a3f1c0de5b27:feb081462c5b --sql` | 成功生成对称回滚 SQL |

pytest 的唯一警告为 Starlette `TestClient` 使用当前 httpx 方式已弃用，属于依赖升级待办，不是测试失败。

## 仍存在的问题

### F-01 [P1] 动态配置读取失败会清空 last-known-good 覆盖

- **位置**：`backend/app/config/store.py:22-49`，`backend/app/config/manager.py:288-301`
- **证据**：`fetch_active_overrides()` 在数据库不可用时返回 `{}`；`refresh()` 直接用该结果重建 effective config。数据库短暂故障会把已经生效的数据库覆盖项替换成静态默认值。
- **影响**：配置故障被降级为静默行为变化，恢复数据库后还需要再次 refresh 才能恢复覆盖项。
- **建议**：区分“数据库确实没有覆盖项”和“读取失败”；读取失败时保留上一份成功快照，并记录失败状态/时间。为连续 refresh、故障恢复和并发 refresh 增加测试。
- **状态**：仍存在。

### F-02 [P1] 已创建依赖不会消费动态 logging/LLM 配置刷新

- **位置**：`backend/app/main.py:137-149, 209-229`，`backend/app/config/manager.py:183-200`
- **证据**：应用启动时先创建 logging 与 LLM/embedding 客户端，再执行 `manager.refresh()`；客户端构造函数保存 `model` 和 `timeout_s`。刷新 manager 只改变读取结果，不重建这些已存在对象。
- **影响**：管理面显示配置已刷新，但运行中的日志级别、日志格式、LLM model、LLM timeout 不变，形成“刷新成功但行为未变”。
- **建议**：明确采用“下一次实例生效”还是支持热更新；若支持，提供依赖注册/重建钩子并验证并发请求期间的替换安全性。
- **状态**：已知设计缺口，仍存在。

### F-03 [P1] 跨页表来源映射尚未实现

- **位置**：`backend/app/ingest/store.py:23-27, 99-100`
- **证据**：`build_table_row()` 将 `spans_pages` 写成当前 `table.pages`，而 `source_pages` 恒为 `None`；模块注释明确写明跨页合并尚未实现。
- **影响**：跨页表的逻辑行无法可靠映射到原始页，后续引用、高亮和审计只能定位到当前表页，无法保证来源完整性。
- **建议**：在解析模型中保留逻辑行到原始页的映射，落库 `source_pages` 的结构化坐标；使用跨页真实样本增加 round-trip 和引用定位测试。
- **状态**：部分修复（2026-09-24）。PDF 行级页码与 cell bbox 已写入 `source_pages`；相邻页续表的逻辑合并仍未实现，跨页合并仍是 TODO/P1 遗留。

### F-04 [P1] facts 来源 chunk 仍未回填

- **位置**：`backend/app/facts/query.py:22-24, 161`，`backend/app/db/models/facts.py:132-138`
- **证据**：模型允许 `source_chunk_id`，查询映射也读取该字段，但当前 facts 写入路径没有把抽取事实关联到 chunk；历史 e2e 记录确认该列仍全为 `NULL`。
- **影响**：事实值可以查询，但无法从事实直接跳转到检索片段，证据链和用户可解释性不完整。
- **建议**：先确定一个稳定的关联契约（抽取行/表格 chunk 的身份和版本），再增加写入、回读和删除/重建 chunk 后的一致性测试；不要用模糊文本匹配补链。
- **状态**：仍存在，历史 TODO P2-2 欠账。

### F-05 [P1] A 股真实样本三大表抽取仍未闭环

- **位置**：历史实测记录 `docs/reviews/2026-09-22-p2-5-a-share-retest.md`，相关解析/表头逻辑在 `backend/app/ingest/header.py` 与 `backend/app/facts/*`。
- **证据**：中国平安、茅台样本三大表候选为 0；平安银行的 11 条候选全部来自管理层讨论表。已确认的主要缺口是“2024 年12 月31日”等期间列识别和跨页拆表头丢失。
- **影响**：metric_dict 即使包含中文别名，也不能宣称覆盖 A 股核心报表；事实层在该类文档上会产生系统性缺口或错误来源。
- **建议**：先修期间列粒度与跨页表头合并，再用固定的 A 股回归样本验证三大表命中率、科目值和来源页；在此之前保持能力边界声明。
- **状态**：仍存在，历史问题未闭环。

### F-06 [P1] facts 部分唯一索引迁移未完成在线验证

- **位置**：`backend/migrations/versions/20260923_2030_a3f1c0de5b27_p2_f03_facts_partial_unique.py`，历史记录 `docs/reviews/2026-09-23-p2-f03-f07-fixes.md:28-40`
- **证据**：升级/回滚 SQL 离线生成成功；目标 PostgreSQL 不可达，因此在线 upgrade、`alembic check`、真实集成测试均未执行。
- **影响**：版本链和部分唯一约束的实际数据库行为仍未被验证，模型与迁移可能出现漂移或数据库方言差异。
- **建议**：数据库恢复后依次执行在线 upgrade、`alembic check`、事实版本链集成测试和 downgrade 探针，并把输出追加到修复记录。
- **状态**：实现已提交到工作树，验证未完成。

## 低优先级与未来约束

### F-07 [P2] SSE/长连接路由接入时必须显式跳过请求超时

- **位置**：`backend/app/api/middleware/timeout.py:69-71`，`backend/app/config/models.py:47-52`
- **证据**：当前没有 SSE endpoint；中间件按路径前缀跳过超时，配置注释要求 SSE/长连接路径显式加入 skip list。
- **影响**：未来新增 SSE 路由若漏配，会被普通请求超时中断。
- **建议**：新增 SSE 路由时同时增加 skip path、心跳和断开测试；把路由与 skip path 的契约纳入启动期检查。
- **状态**：未来约束，当前不是线上缺陷。

### F-08 [P3] TestClient 依赖弃用警告

- **位置**：`backend/.venv/Lib/site-packages/fastapi/testclient.py:1`（依赖环境）
- **证据**：pytest 输出 1 条 `StarletteDeprecationWarning`，提示安装 `httpx2`。
- **影响**：未来依赖升级可能使测试客户端失效或改变行为。
- **建议**：在依赖升级窗口统一处理 Starlette/httpx 兼容矩阵，并锁定可复现版本。
- **状态**：依赖维护项。

## 历史问题闭环

| 历史记录 | 当前判断 |
|---|---|
| 2026-09-18 P0 安全与错误响应问题 | 已有修复记录，当前静态检查与测试通过；仍应在依赖升级时复跑密钥扫描 |
| 2026-09-19 P1 ingest 持久化与幂等 | 已实现并有回归测试；跨页来源映射仍由 F-03 遗留 |
| 2026-09-21 检索链路 R-11~R-20 | 已有修复与独立复测记录，当前未发现新的阻断项 |
| 2026-09-22 P2 facts/query 与重复记账 | 已有实现和测试；`source_chunk_id` 仍为 F-04 |
| 2026-09-22 P2-5 A 股复测 | F-05 仍未闭环 |
| 2026-09-23 facts F-01~F-07 修复 | 代码级回归通过；F-06 的在线迁移/真实库验证仍缺 |

## 后续行动顺序

1. 修复 F-01，避免数据库短暂故障覆盖 last-known-good 配置。
2. 在数据库可达环境完成 F-06 的在线迁移、`alembic check` 和集成测试。
3. 明确并实现 F-04 的事实到 chunk 关联契约。
4. 修复 A 股期间列和跨页表头后，重跑固定样本并更新 F-05 证据。
5. 设计跨页来源模型并关闭 F-03；新增 SSE 时按 F-07 契约接入。
