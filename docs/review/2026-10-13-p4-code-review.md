# P4-A 代码审查与修复报告

- 日期：2026-10-13（Asia/Shanghai）
- 审查对象：`codex/p4-orchestration` 分支工作树上的 **P4-A 编排内核**（提交 `8821125` 及其前序 8 个提交，约 4,400 行新增代码）
- 契约依据：[ADR-0034](../adr/0034-p4-orchestration-kernel.md)（D1~D6、OQ1~OQ9）、[ADR-0026](../adr/0026-durable-workflow-semantics.md)、[ROADMAP §Phase 4](../../ROADMAP.md)
- 审查方式：四个并行审查 agent 分模块对照契约 + 逐条在真实 PostgreSQL 16.15 上复现，确认后修复
- 本轮**只审查并修复生产代码**，未改动 ADR 决策内容、未移动 ROADMAP 退出门数值、未改写既有验收证据

## 结论

确认 **20 项缺陷**，其中 4 项在真实库/公开 API 路径上可直接复现，9 项影响 run 收敛性或动作身份
（不修则 run 永远无法 succeeded、或不同逻辑动作共享供应商幂等键）。全部 20 项已修复，
并补 41 项回归测试（23 单测 + 18 集成）。

**遗留事项**：本轮 20 项缺陷与 3 项遗留已全部处理完毕。崩溃矩阵（40/40 + 4 变体）与
三道规模门在修复后重跑并通过（证据 `docs/review/2026-10-13-p4-crash-matrix/`）；
`test_inject` 已移出 `canonical_args` 改走进程内侧信道；digest 字段集升 v2 纳入
`step.error`；`_load_ledger_state` 前缀模式已做到 spent/released/outstanding 三者同范围。
**剩余仅 OQ9 相关的两门**（token/真实计量、P3 边界）——需真实有费检索适配器，
ADR 已登记，非本轮范围。

## 实测结果

| 检查 | 本轮结果 | 说明 |
|---|---|---|
| P4 专项单测 | 82 passed / 0 failed | 含本轮新增 26 项回归 |
| P4 集成测试 | 49 passed / 0 failed | 含本轮新增 19 项回归；真库随机 schema 隔离 |
| 崩溃矩阵（ADR-0034 D4） | **40/40 + 4 变体全通过** | 修复后重跑，四窗口各 10 次独立进程 SIGKILL，恢复后与无崩溃基线同状态同 digest（digest v2 基线 `768ed5030c04…`）；证据 `docs/review/2026-10-13-p4-crash-matrix/` |
| 三道规模门 | 3 passed（118.85s） | 50 轮 lease 抢占、1,000 次预算操作（103.91s）、1,000 事件 20 断点 SSE 重放；前缀模式修复后重跑，与改动前 116.27s 相比差 2.58s（约 2%，正常波动内） |
| 全量单测 | 3184 passed / 0 failed，162 个集成用例被筛除 | 无既有测试被破坏 |
| Ruff lint / format | 全范围通过（466 文件） | 含新增测试与脚本 |
| mypy | 288 个源文件无错误 | 修复过程中新引入 3 处，已清零 |
| alembic | `upgrade`/`downgrade` 往返通过；`alembic check` 无漂移 | 新迁移 `20261013_1330_p4_ledger_finite` |

## 缺陷清单

按严重程度排序。「复现」列标注该缺陷是否在真实环境实测复现（而非仅静态推断）。

### 影响收敛性 / 身份（高）

| ID | 位置 | 缺陷 | 复现 |
|---|---|---|---|
| F-01 | `repository.py` `settle_budget` | 余款释放只遍历 `usage` 里出现的维度：供应商没报的那个维度永久 outstanding → `mark_step_succeeded` 永远抛「存在未闭合预留」、`_converge_run` 的 `open_refs` 永远非空 → **run 永不 succeeded** | 真实库：reserve `{tokens:100, tool_calls:1}`、settle 只给 tokens → run 卡 `running`，`tool_calls reserved=1` |
| F-02 | `actions.py` `request_fingerprint` | 指纹不含 `run_id`/`logical_step_id`：同 run 内两个不同逻辑步骤用相同 operation + 相同参数（合法计划）会共享供应商幂等键，第二个步骤直接拿到第一个的回执、**被标记成功却从未外调** | 纯函数：两逻辑步骤指纹相同 |
| F-03 | `repository.py` `schedule_step_retry` | 不校验旧预留是否闭合、是否已提交 `dispatch_intent` → 孤儿预留（前缀换成 N+1 后再匹配不到）+ 「有 intent 却盲重试」违反 D4 | 真实库：有 intent+预留仍调度重试，旧 reserve 行仍在 |
| F-04 | `repository.py` `_converge_run` | 不看 `cancel_requested_at`：取消中 run 的最后一个步骤成功会收敛成 `succeeded`，`_finish` 又因终态早退 → **取消永久失效** | 真实库：取消后末步成功 → `status=succeeded` |
| F-05 | `actions.py` `registry_version` | 只散列操作名集合（注册表本身以 operation 为键，映射退化成 `{"fake.noop@1": "fake.noop@1"}`）：改 `safe_replay`/`risk_level` 不换版本号，D3「恢复不能换成新版本实现」形同虚设 | 纯函数：换 L3 子类版本号不变 |
| F-06 | `worker.py` `_heartbeat_loop` | `return` 无条件，`missed >= 2` 不可达、`suspect_after_missed_heartbeats` 全仓无读取点：一次瞬时抖动即永久停止续租 → lease 过期被接管、在途执行者结果永远无法结算 | 代码走查 + grep 确认无读取点 |
| F-07 | `worker.py` `execute_run` | 只用进程级 config，不读回 `execution_config` 冻结的 lease/重试参数：运营改配置重启后在飞 run 的 TTL/心跳/重试上限被静默替换 | 代码走查（`execution_config` 只写不读） |
| F-08 | `worker.py`/`recovery.py` | `settle_budget` 与 `mark_step_succeeded` 是两个事务，违反 D2「同事务」：两 commit 之间被杀留下「预算已结算、步骤仍 running」的中间态，恢复还会二次 settle 并写空用量假结算记录 | 代码走查 |
| F-09 | `repository.py` `start_step` | `verify_canonical_args` 抛裸 `CanonicalizationError` 逃出 worker 主循环：run 永久卡 `running`、无任何事件、scanner 反复重领 | 代码走查 |

### 输入校验 / 安全（高，公开 API 可达）

| ID | 位置 | 缺陷 | 复现 |
|---|---|---|---|
| F-10 | `budget.py` `parse_limits` | 用数值比较代替文本校验：`"1.0"`/`"1e3"`/`"Infinity"` 均放行，落库撞 DB `^[0-9]+$` CHECK → **500 而不是 422**；`"NaN"` 抛未捕获的 `decimal.InvalidOperation` | 纯函数复现 |
| F-11 | `api/schemas/runs.py` | JSON 数字 `100.0` 穿过 pydantic 与 `parse_limits`，INSERT 时撞 CHECK → IntegrityError / HTTP 500 | 真库端到端：`status=500` |
| F-12 | `repository.py` `create_run` | `BudgetError`/`CanonicalizationError`（裸 `ValueError`）逃到 API 层 → 500 而非 400/422 | 代码走查 + 异常注册表核对 |
| F-13 | `worker.py` `_execute_step` | `canonical_args.test_inject` 可由公开 `POST /runs` 携带：绕过供应商幂等、制造第二次真实外发并双扣预算 | 代码走查 |
| F-14 | `api/routers/runs.py` | 未注册的 operation 也正常 202：物化出 pending run，执行期才判 denied → run failed，把可预防的输入错误变成真实失败运行 | 真库端到端 |
| F-15 | `db/models/runs.py` + 迁移 | `amount` 只有 `>=0` 与 `=trunc()` 两条 CHECK；PG 14+ 的 numeric 支持 NaN/Infinity 且 `'NaN'::numeric >= 0` 为真 → **毒值可入库**，之后 SUM 变 NaN、`outstanding>0` 恒真、该 ref 永不闭合 | 真库：`amount=NaN/Infinity` 均被接受 |
| F-16 | `canonical.py` | `to_storable` 用 `str(key)` 静默坍缩非字符串键：`{1:'a','1':'b'}` → `{'1':'b'}`，丢的参数连 hash 都看不出来 | 纯函数复现 |
| F-17 | `canonical.py` | Decimal 按**表示**而非**值**散列：`Decimal("1.10")` 与 `Decimal("1.1")`、`-0` 与 `0` 数值相等却得到不同 hash → 同一逻辑动作被物化两行、外调两次、预算双记 | 纯函数复现 |

### 契约偏差 / 健壮性（中低）

| ID | 位置 | 缺陷 |
|---|---|---|
| F-18 | `repository.py` `fail_step` | 协议内未发送（无 `dispatch_intent`）时不释放预留 → 终态 run 带 outstanding>0 的账本行，available 被永久占用 |
| F-19 | `repository.py` `run_info` | 对外暴露 `lease_owner`（`hostname:pid:uuid8`），与 P1 `job_info` 不暴露 `owner_token` 的口径不一致 |
| F-20 | `digest.py` `_spent_of` | snapshot 损坏时静默按 0 参与 digest：基线与崩溃候选双方同样损坏时 digest 相等 → 崩溃矩阵门在编造数据上通过 |

其余已修小额项：`mark_step_unknown` 的 `unknown→unknown` 空转重复发事件、`release_budget` 早退不
rollback、`request_cancel` 用应用时钟而非库时间、`run_steps.error`/`step.error` 不过脱敏、
`receipt` 列从不写入、W3 crash 探针未 flush、`budget_snapshot` 初始为 `{}`、
`create_run` 硬编码 `canonicalization_version="1"`、`plan` 无长度上限、SSE 轮询硬编码且心跳复用
lease 心跳、`RunsSection` 缺 lease 交叉校验、`runtime.provider` 死代码、`FakeProvider.query`
返回首个匹配回执。

## 修复要点

- **契约变更需重新过门**：参数规范化协议 v1 → v2（Decimal 归一到值的唯一文本表示）、
  协议版本进入 `verify_canonical_args`、新迁移补 `amount_finite` CHECK /
  `canonicalization_version` 改 Text / `execution_config_shape` CHECK。已在 ADR-0034
  「实施修订记录」登记。
- **`settle_and_succeed`**：结算 + 标记成功 + run 收敛 + 事件合入同一事务（D2 铁律），
  worker 与 recovery 均改走该入口。
- **`_frozen_params`**：worker 从 `execution_config` 读回 lease/重试参数，非法值告警并保留
  默认值，不静默替换。
- **`allow_test_inject`**：故障注入默认关闭，只有测试/崩溃矩阵驱动显式开启；
  公开 `POST /runs` 不再能借 `canonical_args.test_inject` 绕过供应商幂等。
- **`StepRejectedError`**：参数复核/协议版本不符走 `denied` + `run failed` + 事件后抛出，
  worker 捕获后放弃该 run，不再无声卡死。

## 回归测试

| 文件 | 用例数 | 覆盖 |
|---|---|---|
| `tests/test_p4_review_fixes.py` | 23 | parse_limits 文本校验、指纹绑定 run/逻辑步骤、注册表版本绑定行为、usage 不伪造、非字符串键、孤立代理符、Decimal 归一化、重复 settle、digest 损坏报错 |
| `tests/test_p4_review_fixes_integration.py` | 18 | settle 闭合全维度、reserve 幂等重放与内容冲突、retry 前置校验（预留未闭合 / 有 intent / 释放后可重试）、取消优于末步成功、fail_step 闭合预留、参数复核走 denied+事件、初始 snapshot 带上限、API 422（float 限额 / 未注册 operation）、不暴露 lease_owner、NaN/Infinity 与残缺 execution_config 被 DB 拒绝、worker 读冻结参数、注入默认关闭 |

## 复跑入口

```powershell
cd backend
# P4 专项单测（含本轮回归）
.venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration' tests/test_p4_budget_math.py tests/test_p4_canonical.py tests/test_p4_actions_and_provider.py tests/test_p4_runs_config.py tests/test_p4_review_fixes.py
# P4 集成（含本轮回归）
.venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration tests/test_p4_review_fixes_integration.py tests/test_p4_runs_api_integration.py tests/test_p4_runs_repository_integration.py
# 全量单测
.venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
# 质量门
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
.venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
.venv/Scripts/python.exe -m mypy app tests
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m alembic check
```

## 遗留事项

1. ~~**崩溃矩阵与三道规模门证据需重跑**~~ —— **已于 2026-10-13 重跑并通过**：
   崩溃矩阵 40/40 + 4 变体全通过（证据 `docs/review/2026-10-13-p4-crash-matrix/`；
   首轮重跑基线 digest 为 v1 的 `46d97bdae093…`，digest 字段集升 v2 后重跑变为
   `768ed5030c04…`，属预期），三道规模门 3 passed（116s）。
   本轮 20 项修复未破坏恢复语义与规模阈值。
2. **`W3_settle_flushed_before_commit` 探针曾失效**（重跑时发现并已修）：
   `settle_budget` 与 `mark_step_succeeded` 合入同事务的 `settle_and_succeed` 后，
   该注入点只留在仅被测试调用的 `settle_budget` 里，生产路径永不触发 ——
   表现为"进程正常结束、未被硬杀"的假通过。已在 `settle_and_succeed` 的
   flush 之后、commit 之前补上同一注入点。教训：**重构调用路径后必须核对崩溃探针的可达性**，
   否则矩阵会在缺失的格子上给出绿色。
3. ~~**`test_inject` 迁移的历史包袱**~~ —— **已修复**：新增 `app/runs/injection.py`
   的进程内侧信道（`InjectionRegistry`，按 (run_id, logical_step_id) 索引，不落库、
   不进 hash、不进动作身份、不进 digest）。`canonical_args.test_inject` 现在只是普通
   业务参数，无任何注入语义；`POST /runs` 改为接受顶层 `inject` 字段（仅当
   `runs.allow_test_inject=true`，否则 422）；崩溃矩阵经 `P4_INJECT` 环境变量把注入
   意图传给驱动进程。矩阵重跑 40/40 + 4 变体全通过，基线 digest 不变。
4. ~~**digest 字段集未含 `step.error`**~~ —— **已修复**：digest 升 v2，步骤字段集加入
   脱敏后的 `error`，"预算不足"与"动作未注册"不再得到同一 digest。同时把
   `start_step` 拒绝路径的裸 `str(exc)` 改成 `redact_value`，`step.error` 的四个写入
   路径现在统一脱敏。按 ADR D4「字段集合先冻结」登记为契约变更，已重跑崩溃矩阵
   确认同状态同 digest 仍成立（v2 基线 digest 与 v1 不同属预期——字段集变了）。
5. ~~**`_load_ledger_state` 前缀模式只过滤 outstanding**~~ —— **已修复**：
   `_LEDGER_TOTALS_SQL` 与 `_LEDGER_OUTSTANDING_SQL` 现在共用同一个 `ref_prefix`
   参数，前缀模式下 `spent` / `released` / `outstanding_by_ref` **三者同范围**，
   从数据层面消除了"全局 spent + 前缀 reserved"的错值陷阱（该错值会让
   `available()` 算出负额并抛 BudgetError，表现为难以定位的偶发失败）。
   无前缀时传 `'%'`，行为与原先逐字一致。补了集成回归钉住该不变量；
   三道规模门重跑 3 passed（118.85s，其中 1000 次预算操作 103.91s），
   与改动前 116.27s 相比差 2.58s（约 2%），在 DB 并发测试的正常波动内，
   无可测量性能退化。
