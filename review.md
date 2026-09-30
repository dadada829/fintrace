# FinTrace 全量代码与架构审查

审查日期：2026-09-29
基线提交：`594b6bd01eeec5031209794a027195e7a9c3e764`
结论：代码级高风险缺陷已修复并通过完整质量门；P0 运行底座稳定，但按 2026-09-30 新验收口径仍缺 `uv.lock` 的干净环境复现；P1 主链可继续演进，P2 仍需用固定金标准完成产品级验收，P3 只有部分检索原语，P4～P8 尚处于规划阶段。

## 1. 审查结论

当前项目适合继续采用**分层模块化单体 + PostgreSQL 单一持久真相**。现阶段不需要拆微服务，也不应提前实现复杂的并行 Agent 编排。解析、事实、向量、配置、健康检查和 API 基础设施的模块边界基本合理，主要问题集中在边界输入校验、资源生命周期、来源身份约束，以及文档把未来设计写成当前能力。

本轮已修复审查中可复现的代码缺陷，并同步修改了 [ARCHITECTURE.md](./ARCHITECTURE.md)、[ROADMAP.md](./ROADMAP.md)、[TODO.md](./TODO.md) 和相关 ADR。最终质量门为 852 个单元测试、68 个真实 PostgreSQL 集成测试、151 个文件的类型检查、199 个文件的格式检查和 91% 合并分支覆盖率，全部通过。

“全量审查”在这里指：盘点仓库内一方 Python 代码、迁移、测试、脚本和架构文档；对高风险边界建立失败探针；修复后运行静态检查、完整单元/集成测试及真实迁移往返。它不等同于证明所有真实财报、第三方服务或尚未实现阶段都正确。P2 仍需在冻结金标准上同时达到返回项精确率 ≥99%、覆盖率 ≥96% 和全分母 exact ≥95%。

## 2. 工作区与归属说明

审查开始时工作区已经存在未提交改动，主要位于 P2 抽取、A 股/XBRL 校验、测试、探针和审查文档。本轮没有 reset、checkout 或覆盖这些工作；开始状态和文件副本保存在被忽略的 `backend/var/backups/full-review-2026-09-29/`。

因此，当前 `git diff` 同时包含审查开始前的项目改动和本轮重构，不能把整个 diff 都归因于本报告。`baseline-status.txt` 是两者的分界证据。所有测试以这份已有工作区为基线运行。

## 3. 已确认并处理的发现

| ID | 严重度 | 发现 | 处理结果 |
|---|---|---|---|
| F-01 | 高 | embedding 响应接受缺失、重复、越界或非整数 `index`，也接受 `NaN`、`Infinity`、空向量；结果可能错位或污染 pgvector | 客户端强制索引为 `0..n-1` 的完整排列并校验有限、非零向量；存储入口再次校验维度、有限值、模型名和查询参数 |
| F-02 | 高 | rerank 接受非有限分数，非法 `top_n` 会进入网络与鉴权路径 | 分数必须有限；`top_n` 必须是正整数且在发起请求前失败 |
| F-03 | 高 | 动态配置刷新不是完整的 last-known-good 发布；文件刷新、数据库覆盖和运行中依赖可能处于不同版本 | 刷新加锁并采用候选快照原子发布；数据库不可用时仍能发布合法文件配置；非法覆盖保留上一份完整快照；LLM/embedding/rerank/日志支持热更新 |
| F-04 | 高 | 应用关闭依赖进程全局指针，多个 app 或指针被替换时可能关闭错误资源或泄漏连接池 | app 记录自己创建的 DB、Redis、HTTP/模型资源并按所有权关闭；健康检查也绑定该 app 的资源 |
| F-05 | 高 | `facts` 提交只验证源格存在，没有证明候选值等于源格值；表序号、块顺序和 intro chunk 缺少数据库级唯一性 | 提交器按完整来源身份校验真实值并批量加载依赖；新迁移增加来源字段、唯一约束、事实值/日期检查和必要索引 |
| F-06 | 高 | 事实提交的查询与逐行写入形成 N+1，实体并发写入缺少稳定串行边界 | 来源、chunk 与既有事实批量读取；实体行锁保护同实体提交；冲突与 gap 统计保持可解释 |
| F-07 | 中 | HTML 尾部裸文本未 flush，嵌套表格只保存部分状态；PDF 表序号按页重置，来源身份会漂移 | 补齐 EOF/FanOut 关闭；嵌套表保存完整状态栈；PDF 使用文档级阅读顺序，block 记录源表序号 |
| F-08 | 中 | 期间解析遇到非法月日会抛原生异常；duration 事实去重漏掉 `period_start`；平均余额计算绕过部分事实校验 | 期间模块移入 ingest 领域并安全拒绝非法日期；duration 身份包含起止日；所有计算复用有限值、口径、期间与单位校验 |
| F-09 | 中 | ready 检查没有接入 rerank；配置了未知检查时会被静默忽略 | rerank 加入默认检查和 app 接线；未知检查显式返回失败，避免“配置了等于检查了”的假绿灯 |
| F-10 | 中 | trace header 名称未验证为合法 HTTP field-name；错误中间件丢失 `HTTPException.headers` | 启动配置阶段验证 header；异常响应保留协议头，避免认证/限流语义丢失 |
| F-11 | 中 | 脱敏规则对嵌套 credential 叶子与超深对象存在漏出路径 | 键名脱敏扩展到嵌套秘密字段，超出深度时 fail closed；新增嵌套与边界回归 |
| F-12 | 中 | `scripts/` 不在完整 Ruff 范围，pre-commit 命令依赖特定平台；质量门可在脚本坏掉时仍显示通过 | Ruff 覆盖 app/tests/migrations/scripts，增加 BLE 边界规则；pre-commit 使用跨平台 Python 入口；脚本成为可导入包以便探针测试 |
| A-01 | 高 | 架构文档把已实现模块与 P4～P8 目标混写，容易对外误报能力和错误安排开发顺序 | 文档增加当前快照、状态标签与真实表清单；ROADMAP 按真实实现重新勾选 |
| A-02 | 高 | 原方案让 Redis TTL checkpoint 承担恢复真相，无法和 PostgreSQL 状态、事件形成原子提交 | PostgreSQL 改为 runs/run_steps/run_events/checkpoint/预算账本的唯一持久真相；Redis 仅负责缓存与通知 |
| A-03 | 高 | 单个幂等键被描述为外部副作用“恰好一次”，没有覆盖“供应商成功、本地落库前崩溃”窗口 | 工具状态增加稳定动作键、request hash、lease/fencing、provider request ID 与 `unknown` 对账；文档不再承诺 exactly-once |
| A-04 | 高 | 预算先检查后扣减会在并行 worker 下超支；单独 hash chain 无法发现截断或整链替换 | 规划改成 append-only ledger 的原子 reserve/settle/release；审计链要求 append-only 角色和外部签名链头，只宣称篡改可检测 |

最初的定向回归探针在修正夹具后稳定得到 **28 failed**，说明这些边界不是仅靠阅读推测。修复期间出现的兼容回归、静态检查失败和一次迁移探针设计错误也全部保留在实测记录里，没有只保留最终绿灯。

## 4. 主要重构

### 配置和应用生命周期

- `ConfigManager` 使用候选配置构建完整快照，通过校验后一次发布；并发 refresh 串行化。
- 静态配置明确为重启生效，动态白名单配置支持运行时更新。
- 启动顺序调整为数据库初始化后刷新动态配置，再创建依赖该配置的客户端。
- LLM 请求在一次调用内固定模型快照，避免请求中途刷新造成请求体和日志口径不一致。
- 连接池和外部客户端按 app 实例所有权管理，关闭流程不再依赖可变全局对象。

### 摄取、来源和事实层

- 期间检测从 facts 移到 `app/ingest/periods.py`，报表识别移到 `app/ingest/statements.py`；facts 仅保留兼容导出，依赖方向回到“摄取产生结构，事实消费结构”。
- HTML 解析器补齐尾部文本、嵌套表状态恢复和来源序号；PDF 统一文档级表格阅读顺序。
- `TableData`、block、table、cell、chunk 和 fact 之间的来源身份收紧；事实值必须与实际源格一致。
- `FactCommitter` 批量加载来源和既有事实，加入实体锁、有限金额、正数 scale、合法期间等硬约束。
- 新迁移 `20260929_2000_eaf5d156c274_source_contracts.py` 固化文档内 ordinal/order 唯一性、intro chunk 部分唯一索引和事实检查约束；表格金额改为不限精度 `Numeric`，避免数据库层静默截断业务值。

### 外部模型和向量边界

- embedding、rerank 均把第三方 JSON 当成不可信输入，先验证结构、类型、索引、维度和有限值，再进入领域层。
- embedding 存储在 SQL 前验证模型、limit、`ef_search` 与向量，避免非法输入依赖数据库驱动偶然报错。
- HTTP 共享客户端支持安全更新 timeout，供动态配置刷新使用。

### 健康检查、错误和可观测性

- `/readyz` 覆盖 DB、Redis、LLM、embedding、rerank 和磁盘；未知检查会失败并给出名称。
- HTTP 异常头得到保留；trace header 配置在启动时校验。
- 日志级别/格式可以随动态配置重配；access log 每个请求读取当前开关。
- 脱敏对嵌套秘密字段和递归深度采用失败关闭策略。

### 工程门

- `scripts/dev.py check` 统一执行 Ruff lint、Ruff format、mypy、单元覆盖率、强制真实集成测试和合并覆盖率阈值。
- Ruff 纳入 `scripts/`，边界异常需要显式说明；脚本中的导入路径和 DSN 输出做了可测试、可脱敏处理。
- 新增 `scripts/record_check.py`，每次精确测试结果都追加到 Markdown，包括失败结果。

## 5. 数据库和迁移结果

新迁移已在隔离 schema 中完成：完整升级 → 最后一版降级 → 再升级。开发库升级前数据预检结果为：

```text
duplicate_table_ordinals=0
duplicate_block_orders=0
duplicate_intro_chunks=0
invalid_facts=0
```

这说明现有开发数据满足新约束。该结果只覆盖当前开发数据库；部署到其他环境时，仍应先运行同一预检，再执行迁移。

## 6. 最终验证

| 检查 | 最终结果 |
|---|---|
| Ruff lint | `All checks passed!` |
| Ruff format | `199 files already formatted` |
| mypy | `Success: no issues found in 151 source files` |
| 单元测试 | `852 passed, 68 deselected` |
| PostgreSQL 集成测试 | `68 passed, 852 deselected` |
| 合并分支覆盖率 | `91%`；5839 statements、412 missed、1840 branches、211 partial |
| pre-commit `--all-files` | 12 个钩子全部通过；首轮发现并修复 8 个混合换行文件，复跑无文件改动 |
| 指标字典探针 | `metric_count=83` |
| 迁移 | 隔离 schema 完整往返通过；开发库预检 4 项均为 0 |

完整命令、退出码和原始输出见 [docs/reviews/2026-09-29-full-review-checks.md](./docs/reviews/2026-09-29-full-review-checks.md)。测试仍有 1 条第三方兼容告警：Starlette `TestClient` 提示未来改用 `httpx2`。它不影响当前结果，升级前需要按现有 [兼容性审查](./docs/reviews/2026-09-24-f08-starlette-httpx-warning.md) 重新验证。

## 7. 架构调整

架构总体保留模块化单体。它与当前人员规模和阶段匹配，也能把事实提交与来源一致性放在一个数据库事务里。

本轮对未来架构做了四项关键修正：

1. P4 拆成 **P4-A 最小持久内核**和 **P4-B 动态/并行能力**。先证明线性单 worker 在四个崩溃窗口中可以恢复，再加入并行和重规划。
2. PostgreSQL 保存步骤、checkpoint、事件、预算和工具状态；状态更新与 `run_events` 同事务写入，SSE 用 `Last-Event-ID` 从 PostgreSQL 重放。
3. 工具副作用以“稳定身份 + 状态机 + unknown 对账”处理，不声称无法证明的外部 exactly-once。
4. 审计日志被定义为 tamper-evident；只有外部签名链头才能检测截断与整链替换。

决策和代价记录在 [ADR-0025](./docs/adr/0025-review-boundaries-and-source-contract.md) 与 [ADR-0026](./docs/adr/0026-durable-workflow-semantics.md)。

## 8. 尚未关闭的风险

| 优先级 | 风险 | 关闭条件 |
|---|---|---|
| P0 | 仓库没有依赖 lockfile，当前 venv 可运行不等于干净环境可复现 | 选择 `uv`，提交 `uv.lock`，在干净 Python 3.11 环境用 `uv sync --frozen --extra dev` 跑通质量门 |
| P0 | P2 代码很多，但没有冻结的 `p2-gold-v1`；旧“有返回项准确率”会掩盖大量 `no_data` | 固定 20 份文档和 ≥400 个核心事实；同时通过精确率 ≥99%、覆盖率 ≥96%、全分母 exact ≥95%，并审阅每个 mismatch/no_data |
| P0 | P3 尚无完整 BM25 + dense + RRF + rerank 产品链，当前不能宣称“混合检索已完成” | 先建立单跳检索基线和失败集，再实现融合；多跳只在单跳有量化瓶颈后加入 |
| P1 | P1 缺 OCR、HTTP 摄取接口和摄取进度 SSE | 按 ROADMAP 的未勾选任务完成，并加入真实扫描件与断线恢复测试 |
| P1 | P4 的持久 workflow 仍是设计，没有生产代码 | 严格先完成 P4-A：PG 状态/事件、lease/fencing、预算账本和 kill-9 测试 |
| P1 | 个别模块覆盖率偏低，例如 Redis 53%、健康探针 73%、LLM client 74% | 在相应行为改动时补真实失败/恢复测试；不为抬数字复制实现细节测试 |
| P2 | 进程全局访问入口仍为脚本兼容而保留 | 新代码优先显式依赖注入；待脚本迁移完再删除兼容入口 |
| P2 | Starlette/httpx 兼容层已有弃用告警 | 等依赖兼容矩阵明确后单独升级并重跑 API/lifespan 全套测试 |

## 9. 建议的下一步顺序

1. 提交 `uv.lock` 并在干净环境复现 P0，关闭依赖漂移缺口。
2. 冻结 `p2-gold-v1`，按同一分母完成精确率、覆盖率和全分母 exact 三道门；在此之前不把 P2 标成完成。
3. 建立 P3 单跳检索评测，交付 BM25 + dense + RRF + rerank 的可复现基线。
4. 补 P1 的 HTTP 摄取、进度 SSE 和扫描件 OCR，避免从内部脚本直接跳到 Agent 编排。
5. 实现 P4-A 持久线性内核并做真实 kill-9 恢复测试；通过后再讨论并行 DAG。
6. 每个阶段继续维护“失败探针 → 修复 → 完整门”的审查链，精确输出追加到 Markdown。

当前代码底座已经可以支撑上述顺序。最大的剩余风险已经从“代码边界会静默写错”转为“产品级评测和未来阶段尚未完成”，这两类风险已在路线图中明确标注，不能用当前 91% 代码覆盖率替代业务准确率验收。

## 10. 后续关闭记录（2026-09-30）

本报告前文保留审查时点结论，不回写历史数字。P0 工程底座已由同源候选 `66c2a08`
补上依赖锁、离线锁门和双干净 Python 3.11 验收：每套 862 单元、68 真库集成通过，
合并分支覆盖率 91%；真实迁移、HTTP 启停及安全钩子通过。
实测还复现并修复 Windows 3.11 请求超时异常归属缺陷 F-P0-01。
完整失败过程、最终输出和运行边界见 [P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md)。

§8 第一项依赖漂移风险已关闭。其余 P0 优先级的 P2 金标准和 P3 完整检索产品链风险
仍开放；Phase 0 验收不替代这些业务退出标准，也不宣称所有外部依赖健康。
