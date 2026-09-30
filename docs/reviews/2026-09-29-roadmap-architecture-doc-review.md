# 2026-09-29 ROADMAP / ARCHITECTURE 文档与代码同步性审查

> 审查对象：`ROADMAP.md`（1,065 行）、`ARCHITECTURE.md`（1,422 行），以当前工作树（62 个未提交文件，含并行会话的重构批次）为代码基线逐项验证。
> 审查方式：只读代码 + 独立重跑质量门；发现编号 D-01 起。
> 结论先行：**两份文档与代码的同步度显著高于常见水平**——快照口径、状态标签、退出标准的"当前证据"列基本都能对上代码与实测。
> 发现 6 项：1 项断链引用（D-01）、1 项目录树标记系统失效（D-02）、2 项低危失配（D-03/D-04）、2 项记录过时（D-05/D-06）。

## 运行记录

| 日期 | 代码版本 | 检查 | 一句话结论 |
|---|---|---|---|
| 2026-09-29 | 工作树（62 文件未提交） | `dev.py check` 全量质量门 | lint/typecheck/单元全过（**852 passed** / 151 mypy 文件 / 199 格式文件）；集成测试因目标库 `192.168.100.128:5432` 超时被 `--require` **正确拒绝**，cov 任务失败中止——防线"跳过不等于通过"按设计工作，**不是代码回归** |
| 2026-09-29 | 同上 | 表清单 / 约束 / 阈值 / ADR 引用 / 目录树逐项 grep 验证 | 见下文核查表 |

## 一、验证吻合项（文档声称 → 代码实证）

| 文档声称 | 验证方式 | 结果 |
|---|---|---|
| ROADMAP 状态表：P0 已实现 / P1 主链已实现 / P2 实现中 / P3 部分实现 / P4~P8 规划 | 与 TODO.md、代码现状三方对照 | 一致 |
| ARCHITECTURE 快照：P2"阶段验收指标仍未达成" | 与 TODO 5.1/P2-A 开放项对照 | 一致（文档如实自曝短板） |
| §5.1 当前表 15 张（dynamic_config/ingest_jobs + L1 五张 + L2 两张 + L3 六张） | `grep __tablename__` 全量列出 | **逐表一致** |
| facts 口径字段 NOT NULL（scope/period_type/unit/scale/period_end）+ 倍率/置信度/期间/有限数值 DB 约束 | `db/models/facts.py` + 本批次新迁移 CHECK | 一致，且防线比文档更强（4 条 CHECK 是文档更新后才加的） |
| P0 证据行：852 单测 / 151 mypy 文件 / 199 格式文件 | 本轮独立重跑 | **数字逐项复现**（集成 68 与覆盖率 91% 因 DB 不可达本轮无法复验，见 D-06） |
| P1 闸门阈值 `numeric_ratio < 0.15` | `ingest/models.py:40 MIN_NUMERIC_RATIO = 0.15` | 一致 |
| P2 任务"[x] akshare 探针" | `facts/a_share.py:100 importlib.import_module("akshare")` | 真实存在 |
| P2 任务"[x] 巨潮快照、SSE XBRL" | `facts/cninfo_snapshot.py`、`facts/sse_xbrl.py` + 各自探针/测试 | 真实存在 |
| concept_map 是当前表 | `db/models/facts.py:279 __tablename__ = "concept_map"` | 一致 |
| langgraph 仅规划未进依赖（P4 未开工） | pyproject 无 langgraph | 一致 |
| pre-commit 12 个钩子 | `.pre-commit-config.yaml` 计数 | 一致 |
| `api 不直接拼 SQL`、`ingest 不反向依赖 facts` | grep 依赖方向 | 一致 |

特别值得肯定的三处：① ROADMAP §9 把三次真实事故（LangGraph 废表、密钥入库、定义漂移漏检）写进文档当教材；② §统一验收契约（先冻结评测集、率必须带分子分母、硬不变量与统计指标分开、同一候选一次跑完）质量很高，直接回应了此前审查发现的"no_data 不能计作通过"问题；③ ARCHITECTURE 每个未来模块都有状态标签，避免了"写了就当做了"。

## 二、发现清单（只报告，未动手）

### D-01（中）ADR-0027 断链引用

- 位置：`ROADMAP.md:144`"这套口径由 [ADR-0027](./docs/adr/0027-stage-acceptance-evidence-contract.md) 固化"。
- 验证：`ls docs/adr/` 无 0027（0026 在本审查进行期间已被并行批次补上，0027 至今不存在）。
- 影响：统一验收契约是全路线图的验收口径基石，"固化"它的 ADR 缺失，等于契约本身没有决策记录。
- 建议：补写 ADR-0027（背景/决策/备选/代价四段），或把引用改到实际承载该内容的文档。

### D-02（中）ARCHITECTURE §4 目录树的 ✅/★ 标记系统失效

- 位置：`ARCHITECTURE.md:184-277`。图例声明"带 ✅/★ 的条目已经存在，未标记的条目仍是规划"，但：
  - `rag/`（221 行）被标 ★，**目录实际不存在**（P3 未开工，正确状态是规划）；
  - `ingest/` 三个子文件名与实际不符：`tables.py`/`merge_tables.py`/`pipeline.py` 不存在，
    实际是 `pdf_tables.py`/`html_tables.py`/`continuations.py`（编排实际在 `parser.py` + `store.py`）；
  - `facts/` 三个子文件名与实际不符：`concept_map.py`/`reconcile.py`/`xbrl_check.py` 不存在
    （concept_map 是 DB 表 + `metric_dict` 内字典；实际文件是 `calculations.py`/`xbrl.py`）；
  - 实际存在的 14+ 个文件（`store.py`、`header.py`、`quality.py`、`periods.py`、`statements.py`、
    `unit_inherit.py`、`inline_xbrl.py`、`html_pass.py`、`pdf_context.py`、`models.py`、
    `a_share.py` 等）完全不在树中。
- 影响：节首虽有免责声明（"以实际文件为准"），但 ✅/★ 标记本身是"存在性断言"，现状是**断言一半是错的**——恰是本项目自己在 ROADMAP §9 记录过的"文档数字漂移"形态。
- 建议：把该节拆成"当前目录树"（由 `find backend/app` 输出生成，脚本可固化进 `record_check`）+ "目标增量"两段，标记只留给当前树。

### D-03（低）§9.2 口径伪代码与真实数据模型不一致

- 位置：`ARCHITECTURE.md:984-997`。`unit: Literal["CNY","USD","HKD"]` 把**币种**写成了**单位**
  （实际模型中 `unit` 是计量单位/数量级文本如 `million`/`千元`，`currency` 才是独立字段）；
  `scale: Literal[1, 1000, 10000, 100000000]` 漏掉实际在用的 `1_000_000`（million，港股本批样本在用）与 `1_000_000_000`。
- 影响：示意代码与真实模型偏离，按此伪代码实现会丢掉已验证的 million/billion 维度。
- 建议：按 `facts` 模型改写（unit/currency/scale 三字段分开），或显式标注"简化示意，以模型为准"。

### D-04（低）依赖锁定承诺无落地无门

- 位置：`ROADMAP.md:104`"`uv`（快）或 Poetry，二选一，锁死 lockfile"。
- 验证：仓库无 `uv.lock`/`poetry.lock`/`requirements*.txt` 任何锁文件（venv + pyproject 直装）。
- 影响：可复现性主张（P0 退出标准"可复现"）缺一块；质量门也不检查它。
- 建议：要么落 lockfile 并纳入 P0 证据，要么在 §3 标注"未实施"。

### D-05（信息）TODO §7 已被本批次兑现，自身过时

- 验证：README 已无"当前只完成 P0"；`facts/query.py`"source_chunk_id 全 NULL"与 `ingest/store.py`"blocks 未实现"旧注释均已清理；`chunking/__init__.py` 尚余 1 处旧待办。
- 建议：更新 TODO §7（勾掉已清欠账，保留 chunking 一条）。

### D-06（信息）P0 证据行的集成/覆盖率数字当前不可复验

- 事实：本轮重跑时目标库 `192.168.100.128:5432` 超时不可达，集成 68 项与合并覆盖率 91% 无法复现；
  单元侧 852 passed / 151 mypy / 199 format 已复现。`run_integration.py --require` 拒绝静默跳过并让门变红——
  **这是防线在正确工作**（TODO 坑 #12"跳过不等于通过"的活例）。
- 建议：库恢复后重跑 `dev.py check` 补齐复验；P0 证据行可加注"2026-09-29 库中断期间集成侧未复验"。

## 三、复跑方法

```bash
# 质量门（需目标库可达；本轮集成侧因 192.168.100.128:5432 超时未能复验）
PYTHONIOENCODING=utf-8 backend/.venv/Scripts/python.exe -u scripts/dev.py check

# 表清单对照（§5.1）
grep -rhn "__tablename__" backend/app/db/models/*.py | sed 's/.*= *"\(.*\)".*/\1/' | sort

# ADR 引用存在性
ls docs/adr/ | grep -E "0026|0027"

# 口径字段 NOT NULL（§5.4）
grep -n "nullable=False" backend/app/db/models/facts.py
```

## 四、与上一轮架构审查（对话记录）的关系

上一轮对话审查的架构观察（报表标题识别 4 份规则集待收拢到 `statements.py`、来源适配器建议独立子包、
`metric_dict.py` 978 行数据/逻辑混合、门增殖的维护成本、62 文件未提交批次建议分批提交）本轮复核仍然成立，
未在此重复展开；其中"报表标题 4 份规则集"与 D-02 同属"同一约束多个执行者"的漂移风险家族。
