# 2026-10-02 P2 代码验收、金标准格式与统一评测入口

用户授权启动 P2 现有代码验收、金标准格式和统一评测入口，并要求每完成一个可独立回退且验证通过的阶段就本地 commit；默认不 push。

当前交付：严格格式 `7a241e3`、真实冲突修复 `12c412b`、统一入口 `e403caf` 均已本地提交。
完整质量门及同次双市场 pilot 工具验收完成；核心 P2 业务退出门未关闭，具体分母和缺口见末尾交付表。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02 | `8ca3257` + 本会话已关闭的 P1 工作树 | 先保存已验收 P1 基线，再独立提交 P2 审查和评测工具 | 本轮进行中；不将格式/入口完成宣称为 P2 全阶段业务验收通过 |
| 2026-10-02 | `8ca3257` + 当次工作树 | P1基线保存前：确认记录、固定候选、依赖和完整关闭证据核对 [run-1] | exit=0；原始输出见同名节 |
| 2026-10-02 | `8ca3257` + 当次工作树 | 阶段P1基线：通过提交钩子后独立本地提交已关闭P1 [run-2] | exit=1；原始输出见同名节 |
| 2026-10-02 | `8ca3257` + 当次工作树 | 基线钩子修复：历史stdout恢复、旧JSON仅换行且语义一致 [run-3] | exit=0；原始输出见同名节 |
| 2026-10-02 | `8ca3257` + 当次工作树 | 基线钩子修复后：已批准候选与原始证据重新核对 [run-4] | exit=0；原始输出见同名节 |
| 2026-10-02 | `8ca3257` + 当次工作树 | 阶段P1基线：恢复证据保护后本地提交 [run-5] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 只读P2验收：人工确认PDF碎表在规则与坐标接地通道中的泄漏探针 [run-6] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 只读P2验收：既有事实单元测试与真实数据库集成回归 [run-7] | exit=2；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 只读P2复验：真实PDF解析复现人工网格并保留完整期间单位口径元数据 [run-8] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 只读P2验收：严格真库事实集成测试，不允许依赖跳过 [run-9] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 金标准格式：从既有独立标签迁移真实双市场pilot，保持待确认与已消费状态 [run-10] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 金标准格式：逐字契约、反篡改、分母和审批回归 [run-11] | exit=2；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 金标准格式：修正测试收集语法后复验严格契约 [run-12] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 格式阶段最终质量门：全范围Ruff与应用类型检查 [run-13] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 格式阶段最终回归：逐字Schema及固定分母25项 [run-14] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 阶段提交：金标准格式与真实候审pilot [run-15] | exit=1；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 阶段提交重试：README末尾格式由钩子修正后提交金标准契约 [run-16] | exit=0；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | 统一入口初验：双市场原报告生产解析、真库落盘查询及账目硬门 [run-17] | exit=1；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | F-02真实回归输入：截取MSFT源表净利润同身份异值，不制造财务真值 [run-18] | exit=0；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | F-02修复前红灯：真实MSFT冲突漏计与重跑新增缺口 [run-19] | exit=1；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | F-02修复后：真实冲突新增计数、原因稳定、原提交及版本链回归 [run-20] | exit=0；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | F-02阶段提交前：完整锁、Ruff、类型、单元与必须真库合并覆盖率 [run-21] | exit=1；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | F-02阶段完整质量门复验：修正新契约测试的返回类型 [run-22] | exit=0；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | 独立阶段提交：真实冲突缺口漏计与重跑修复 [run-23] | exit=1；原始输出见同名节 |
| 2026-10-02 | `7a241e3` + 当次工作树 | 独立修复阶段提交复验：保护新增逐字stdout记录 [run-24] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口回归：固定分母、硬门、同源SQL、官方分母和冻结时序 [run-25] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口真库并发：两条独立事务共享原表提交，唯一身份及缺口账目 [run-26] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口最终契约与类型：逐字汇总、反假绿防线 [run-27] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口最终静态门：全量Ruff [run-28] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口最终类型门 [run-29] | exit=1；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 入口类型修正复验：显式会话、结果契约及Decimal非空边界 [run-30] | exit=1；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口只验输入：真实pilot及参考字节一致；预期validated_only退出2 [run-31] | exit=2；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 入口最终完整质量门：契约、并发回归与生产候选合并覆盖率 [run-32] | exit=0；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 统一入口完整pilot复验：双市场原报告、全量来源、重放账目、独立PDF建议及必须真库硬门 [run-33] | exit=2；原始输出见同名节 |
| 2026-10-02 | `12c412b` + 当次工作树 | 阶段提交：统一入口与双市场同次pilot证据 [run-34] | exit=0；原始输出见同名节 |
| 2026-10-02 | `e403caf` + 当次工作树 | 提交后封存核对：生产、评测、冻结输入和完整同次归档一致 [run-35] | exit=0；原始输出见同名节 |

| 2026-10-02 | `e403caf` + 文档增量 | 文档封存提交首次未继承项目环境 [doc-commit-1] | exit=1；锁钩子找不到 uv（127）；恢复此前完整环境后重试 |

## 本轮范围与阶段

1. 核对并保存已验收 P1 基线，排除无关改动。
2. 按抽取、口径、校验、提交、查询、计算的执行路径审查 P2；发现须有真实样本/探针证据。
3. 定义严格的 `p2-gold-v1` 数据格式和固定分母评测入口，使用真实来源验证工具。
4. 完成相称的质量门并分阶段本地提交；人工金标准缺口、保留集和官方第二来源缺口明确报告。

退出阈值沿用 [ROADMAP](../../ROADMAP.md) 和 ADR-0027，不降低通过线，不把 `no_data` 或缺服务跳过当通过。既有 P1 40 表人工确认不等于 P2 400 个事实标签的人工确认。

## 当前审查与阶段结论

- 已保存独立 P1 基线 `3901ce3`；所有提交钩子通过，未 push。首次提交被格式钩子拦截，原失败输出保留。
- 审查执行路径：事实模型、指标匹配规则、期间/口径解析、PDF 行校验、规则及坐标接地补充、独立验证、SEC/新浪/SSE/CNINFO 适配、提交/来源绑定/权威版本链、缺口去重、查询、计算、历史回填和切片重建。目录与测试分别交叉检查。
- 本轮真库事实提交、流水线、查询、迁移回归 34 项通过。PDF 原页重现 40 张人工网格，20 碎表两通道产出候选均为 0；健康表在生产元数据下确实产生并接地候选。首次仅网格探针缺少元数据的结果不作为验收成绩，已追加完整解析复验。
- F-01（评测契约缺口）：既有 `scripts/p2_eval_set.py` 从候选合计/排序派生判断，`scripts/p2_a_share_pdf_e2e.py` 只验既有 3 份 A 股与来源格；它们不能给出 ADR-0027 的完整双市场固定 gold 分母、文档保留集与审批绑定。目录检索和原脚本阅读可复现。修正：独立版本化格式、严格身份/可用性/来源及统一入口；旧探针仍保留。
- 格式阶段：真实 MSFT/茅台 pilot 2 份原报告、76 条既有标签迁移，全部标为已消费开发集；未制作 P2 人工审批。严格 Schema、逐字输出、重复字段/身份、非法值/期间、输入 hash 与审批回归 25 项通过。
- 新测试首次有收集语法错误，修正后通过；初次 Ruff 指出 E402 和长行，随后按项目配置格式化并修正导入标记，失败事实保留。格式冻结文件与主入口分阶段交付，不据 pilot 声称 P2 已关闭。

格式说明见 [金标准格式](../evaluation/p2-gold-v1.md)。下一阶段接生产解析、真库提交与查询，运行同一候选的固定分母和全部硬门；不足的硬门明确返回非零。

### F-02：真实净利润异值冲突漏计缺口，重跑追加不同文案的缺口

位置：`backend/app/facts/committer.py` 的同批/库内冲突分支及 `_gap_writer` 自然键。
统一入口初验实际 MSFT：报告缺口合计 144、真实行数 145；重跑 `fact_gaps` 增加 1。
同口径 2024-06-30 净利润的原表 23 格(36,7)为 88136，原表 45 格(7,3)为 88308；保留原报告
hash 和两个原表到 `msft-net-income-conflict-v1.json`，未制造财务值。
修复前 2 条真库回归分别复现 `gaps=0` 但新增行数为 1，以及重跑新增原因不同的缺口。
修正：所有新冲突缺口按写入器的去重返回值计数；同批/库内使用稳定理由；兼容旧理由但不改写旧记录。

修复验证：真实原表红灯回归已转绿，另补两种历史理由的兼容回归。完整质量门通过：921 条单元测试、82 条必须真库集成测试，合并分支覆盖率 91%；锁文件、Ruff 和 mypy 均通过。命令和原始输出见末尾同名记录。本阶段仅提交生产缺口修复和回归，统一入口仍在下一阶段验收。

### F-03：初版来源审计重复携带大块表元数据

位置：新入口 `read_actual` 的源格查询。初验直接选出整 `Table`，使跨页 `source_pages` 等大 JSON
随每格重复传回。实际长运行的 PG 查询与定向取消证据见 [运行诊断](2026-10-02-p2-runtime-diagnostics.md)。
本轮失败和取消保留，不能把它记为通过。修正为只查询返回事实引用的源格，投影必要列，不携带跨页整表 JSON；
后续由真库读回和查询 SQL 回归验证。

## 原始命令与输出

下面由 `scripts/record_check.py` 逐次追加，失败输出保留。结束时汇总审查覆盖、发现、格式、入口及各阶段实测结果。

## P1基线保存前：确认记录、固定候选、依赖和完整关闭证据核对

- 开始时间（UTC）：`2026-10-02T12:25:36+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_p1_closed.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "approval_sha256": "e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3", "human_review": "confirmed", "core_status": "passed", "phase_status": "closed", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "pdf_fragment_recall": [20, 20], "pdf_healthy_rejection": [0, 20], "frozen_environment": "matched", "performance_signatures": "matched across 3 runs", "archived_stdout_hashes": "all matched", "document_statuses": "all closed", "ledger_records_checked": 92, "json_links_file_sizes_diff": "PASS"}

```

## 阶段P1基线：通过提交钩子后独立本地提交已关闭P1

- 开始时间（UTC）：`2026-10-02T12:27:15+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p1-review/p1-baseline-commit.txt`
- 退出码：`1`

```text
trim trailing whitespace.................................................Failed
- hook id: trailing-whitespace
- exit code: 1
- files were modified by this hook

Fixing docs/reviews/2026-09-30-p1-code-acceptance.md

fix end of files.........................................................Failed
- hook id: end-of-file-fixer
- exit code: 1
- files were modified by this hook

Fixing docs/reviews/p1-full-closure-raw/initial-state.md

check yaml...............................................................Passed
check toml...............................................................Passed
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Failed
- hook id: mixed-line-ending
- exit code: 1

backend/tests/fixtures/p1/jpm-rowspan-tail.json: fixed mixed line endings
backend/tests/fixtures/p1/core-v1.revision2.json: fixed mixed line endings
backend/tests/fixtures/p1/msft-10k-26.json: fixed mixed line endings
backend/tests/fixtures/p1/msft-10k-25.json: fixed mixed line endings
backend/tests/fixtures/p1/gs-10k-232.json: fixed mixed line endings
backend/tests/fixtures/p1/msft-10k-18.json: fixed mixed line endings
backend/tests/fixtures/p1/jpm-rowspan-364.json: fixed mixed line endings
backend/tests/fixtures/p1/msft-10k-23.json: fixed mixed line endings
backend/tests/fixtures/p1/holdout-v1.json: fixed mixed line endings
backend/tests/fixtures/p1/upload-cases-v1.json: fixed mixed line endings
backend/tests/fixtures/p1/core-v1.initial.json: fixed mixed line endings

uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 基线钩子修复：历史stdout恢复、旧JSON仅换行且语义一致

- 开始时间（UTC）：`2026-10-02T12:33:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python backend/var/p1-review/preserve_frozen.py`
- 退出码：`0`

```text
旧 holdout 初始 hash 非当前快照，保留原引用，不追改；JSON 仅统一换行
钩子修改的 JSON 与提交前索引语义全部一致
历史审查与原始状态从未修改的索引恢复；初始状态 hash 匹配

```

## 基线钩子修复后：已批准候选与原始证据重新核对

- 开始时间（UTC）：`2026-10-02T12:33:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_p1_closed.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "approval_sha256": "e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3", "human_review": "confirmed", "core_status": "passed", "phase_status": "closed", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "pdf_fragment_recall": [20, 20], "pdf_healthy_rejection": [0, 20], "frozen_environment": "matched", "performance_signatures": "matched across 3 runs", "archived_stdout_hashes": "all matched", "document_statuses": "all closed", "ledger_records_checked": 92, "json_links_file_sizes_diff": "PASS"}

```

## 阶段P1基线：恢复证据保护后本地提交

- 开始时间（UTC）：`2026-10-02T12:33:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p1-review/p1-baseline-commit.txt`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[main 3901ce3] feat: 交付 P1 摄取产品链并依据同源证据关闭阶段
 76 files changed, 36799 insertions(+), 90 deletions(-)
 create mode 100644 backend/app/api/routers/documents.py
 create mode 100644 backend/app/ingest/jobs.py
 create mode 100644 backend/app/ingest/ocr.py
 create mode 100644 backend/app/ingest/pdf_quality.py
 create mode 100644 backend/migrations/versions/20260930_1600_p1_ingest_events.py
 create mode 100644 backend/tests/fixtures/p1/core-v1.initial.json
 create mode 100644 backend/tests/fixtures/p1/core-v1.json
 create mode 100644 backend/tests/fixtures/p1/core-v1.revision2.json
 create mode 100644 backend/tests/fixtures/p1/gs-10k-232.json
 create mode 100644 backend/tests/fixtures/p1/holdout-consumption-v1.json
 create mode 100644 backend/tests/fixtures/p1/holdout-v1.json
 create mode 100644 backend/tests/fixtures/p1/jpm-rowspan-364.json
 create mode 100644 backend/tests/fixtures/p1/jpm-rowspan-tail.json
 create mode 100644 backend/tests/fixtures/p1/msft-10k-18.json
 create mode 100644 backend/tests/fixtures/p1/msft-10k-23.json
 create mode 100644 backend/tests/fixtures/p1/msft-10k-25.json
 create mode 100644 backend/tests/fixtures/p1/msft-10k-26.json
 create mode 100644 backend/tests/fixtures/p1/pdf-review-approval-v1.json
 create mode 100644 backend/tests/fixtures/p1/pdf-review-candidates-v1.json
 create mode 100644 backend/tests/fixtures/p1/upload-cases-v1.json
 create mode 100644 backend/tests/test_ingest_jobs_integration.py
 create mode 100644 backend/tests/test_p1_ingest_contracts.py
 create mode 100644 backend/tests/test_p1_source_regressions.py
 create mode 100644 docs/reviews/2026-09-30-p1-code-acceptance.md
 create mode 100644 docs/reviews/2026-09-30-p1-full-closure.md
 create mode 100644 docs/reviews/p1-full-closure-raw/README.md
 create mode 100644 docs/reviews/p1-full-closure-raw/initial-state.md
 create mode 100644 docs/reviews/p1-full-closure-raw/manifest.json
 create mode 100644 docs/reviews/p1-full-closure-raw/stdout-01.md
 create mode 100644 docs/reviews/p1-full-closure-raw/stdout-02.md
 create mode 100644 docs/reviews/p1-full-closure-raw/stdout-03.md
 create mode 100644 docs/reviews/p1-full-closure-raw/stdout-04.md
 create mode 100644 scripts/p1_candidate_fingerprint.py
 create mode 100644 scripts/p1_capture_regressions.py
 create mode 100644 scripts/p1_core_eval.py
 create mode 100644 scripts/p1_freeze_core.py
 create mode 100644 scripts/p1_freeze_holdout.py
 create mode 100644 scripts/p1_header_failures_probe.py
 create mode 100644 scripts/p1_http_recovery_probe.py
 create mode 100644 scripts/p1_migration_probe.py
 create mode 100644 scripts/p1_ocr_decoration_probe.py
 create mode 100644 scripts/p1_pdf_regression_probe.py
 create mode 100644 scripts/p1_pdf_storage_contract.py
 create mode 100644 scripts/p1_pdf_word_audit.py
 create mode 100644 scripts/p1_performance_baseline.py
 create mode 100644 scripts/p1_prepare_review.py
 create mode 100644 scripts/p1_source_contract_probe.py

```

## 只读P2验收：人工确认PDF碎表在规则与坐标接地通道中的泄漏探针

- 开始时间（UTC）：`2026-10-02T12:36:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_pdf_acceptance_probe.py`
- 退出码：`0`

```text
period_column_layout_vote_tied
period_column_layout_vote_tied
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 44, "llm_candidates": 0, "example": [{"metric": "cash_and_equivalents", "value": "1", "source_cell": [2, 1]}, {"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 40, "llm_candidates": 0, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
{"case": "pdf-03", "human_label": "healthy", "needs_review": false, "rule_candidates": 32, "llm_candidates": 0, "example": [{"metric": "total_operating_revenue", "value": "174144069958.25", "source_cell": [1, 2]}, {"metric": "total_operating_revenue", "value": "150560330316.45", "source_cell": [1, 3]}]}
{"case": "pdf-04", "human_label": "healthy", "needs_review": false, "rule_candidates": 22, "llm_candidates": 0, "example": [{"metric": "total_revenue", "value": "4", "source_cell": [1, 1]}, {"metric": "total_revenue", "value": "94526736836.41", "source_cell": [1, 2]}]}
{"case": "pdf-05", "human_label": "healthy", "needs_review": false, "rule_candidates": 10, "llm_candidates": 0, "example": [{"metric": "cfo_operating", "value": "92463692168.43", "source_cell": [27, 2]}, {"metric": "cfo_operating", "value": "66593247721.09", "source_cell": [27, 3]}]}
{"case": "pdf-06", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-07", "human_label": "healthy", "needs_review": false, "rule_candidates": 14, "llm_candidates": 0, "example": [{"metric": "cfo_operating", "value": "36826593268.70", "source_cell": [11, 2]}, {"metric": "cfo_operating", "value": "28896651387.31", "source_cell": [11, 3]}]}
{"case": "pdf-08", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-09", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-10", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-11", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-12", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-13", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-14", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-15", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-16", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-17", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-18", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-19", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-20", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-21", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-22", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-23", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-24", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-25", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-26", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-27", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-28", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-30", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-31", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-32", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-33", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-34", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-35", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-36", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-37", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-38", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-39", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-40", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"counts": {"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0}, "fragment_leaks": [], "status": "passed"}

```

## 只读P2验收：既有事实单元测试与真实数据库集成回归

- 开始时间（UTC）：`2026-10-02T12:37:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python scripts/dev.py test-pg`
- 退出码：`2`

```text
未知任务：test-pg
运行 `python scripts/dev.py` 查看可用任务

```

## 只读P2复验：真实PDF解析复现人工网格并保留完整期间单位口径元数据

- 开始时间（UTC）：`2026-10-02T12:37:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_pdf_acceptance_probe.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 44, "llm_candidates": 42, "example": [{"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "69070136376.12", "source_cell": [2, 3]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 40, "llm_candidates": 38, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
{"case": "pdf-03", "human_label": "healthy", "needs_review": false, "rule_candidates": 32, "llm_candidates": 32, "example": [{"metric": "total_operating_revenue", "value": "174144069958.25", "source_cell": [1, 2]}, {"metric": "total_operating_revenue", "value": "150560330316.45", "source_cell": [1, 3]}]}
{"case": "pdf-04", "human_label": "healthy", "needs_review": false, "rule_candidates": 22, "llm_candidates": 22, "example": [{"metric": "total_revenue", "value": "94526736836.41", "source_cell": [1, 2]}, {"metric": "total_revenue", "value": "81415570788.59", "source_cell": [1, 3]}]}
{"case": "pdf-05", "human_label": "healthy", "needs_review": false, "rule_candidates": 10, "llm_candidates": 6, "example": [{"metric": "cfo_operating", "value": "92463692168.43", "source_cell": [27, 2]}, {"metric": "cfo_operating", "value": "66593247721.09", "source_cell": [27, 3]}]}
{"case": "pdf-06", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-07", "human_label": "healthy", "needs_review": false, "rule_candidates": 14, "llm_candidates": 10, "example": [{"metric": "cfo_operating", "value": "36826593268.70", "source_cell": [11, 2]}, {"metric": "cfo_operating", "value": "28896651387.31", "source_cell": [11, 3]}]}
{"case": "pdf-08", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-09", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-10", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-11", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-12", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-13", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-14", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-15", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-16", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-17", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-18", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-19", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-20", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-21", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-22", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-23", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-24", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-25", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-26", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-27", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-28", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-30", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-31", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-32", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-33", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-34", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-35", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-36", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-37", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-38", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-39", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"case": "pdf-40", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "example": []}
{"counts": {"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0}, "fragment_leaks": [], "status": "passed"}

```

## 只读P2验收：严格真库事实集成测试，不允许依赖跳过

- 开始时间（UTC）：`2026-10-02T12:40:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/run_integration.py --require -- tests/test_facts_committer_integration.py tests/test_facts_pipeline_integration.py tests/test_facts_query_integration.py tests/test_facts_migration_integration.py`
- 退出码：`0`

```text
..................................                                       [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
34 passed, 1 warning in 17.07s

```

## 金标准格式：从既有独立标签迁移真实双市场pilot，保持待确认与已消费状态

- 开始时间（UTC）：`2026-10-02T12:44:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_migrate_gold_pilot.py --out backend/tests/fixtures/p2/p2-pilot-v1.json`
- 退出码：`0`

```text
{"documents": 2, "facts": 76, "manifest_sha256": "0328fc186deff009229a83f7edf720577050a5c1f7426de5512ea2214ccf7737", "status": "pilot_pending_human_approval", "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "不足3个行业", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"]}

```

## 金标准格式：逐字契约、反篡改、分母和审批回归

- 开始时间（UTC）：`2026-10-02T12:46:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest backend/tests/test_p2_gold_contract.py -q --override-ini=addopts=`
- 退出码：`2`

```text

=================================== ERRORS ====================================
_______________ ERROR collecting tests/test_p2_gold_contract.py _______________
backend\var\p1-full\Lib\site-packages\_pytest\python.py:508: in importtestmodule
    mod = import_path(
backend\var\p1-full\Lib\site-packages\_pytest\pathlib.py:596: in import_path
    importlib.import_module(module_name)
backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\importlib\__init__.py:126: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<frozen importlib._bootstrap>:1204: in _gcd_import
    ???
<frozen importlib._bootstrap>:1176: in _find_and_load
    ???
<frozen importlib._bootstrap>:1147: in _find_and_load_unlocked
    ???
<frozen importlib._bootstrap>:690: in _load_unlocked
    ???
backend\var\p1-full\Lib\site-packages\_pytest\assertion\rewrite.py:179: in exec_module
    source_stat, co = _rewrite_test(fn, self.config)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
backend\var\p1-full\Lib\site-packages\_pytest\assertion\rewrite.py:348: in _rewrite_test
    tree = ast.parse(source, filename=strfn)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\ast.py:50: in parse
    return compile(source, filename, mode, flags,
E     File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\tests\test_p2_gold_contract.py", line 48
E       ]):
E         ^
E   SyntaxError: invalid syntax
============================== warnings summary ===============================
backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
ERROR backend\tests\test_p2_gold_contract.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 warning, 1 error in 0.78s

```

## 金标准格式：修正测试收集语法后复验严格契约

- 开始时间（UTC）：`2026-10-02T12:48:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest backend/tests/test_p2_gold_contract.py -q --override-ini=addopts=`
- 退出码：`0`

```text
.........................                                                [100%]
============================== warnings summary ===============================
backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
25 passed, 1 warning in 0.29s

```

## 格式阶段最终质量门：全范围Ruff与应用类型检查

- 开始时间（UTC）：`2026-10-02T12:49:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python scripts/dev.py lint`
- 退出码：`0`

```text
All checks passed!
229 files already formatted
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts

```

## 格式阶段最终回归：逐字Schema及固定分母25项

- 开始时间（UTC）：`2026-10-02T12:49:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest backend/tests/test_p2_gold_contract.py -q --override-ini=addopts=`
- 退出码：`0`

```text
.........................                                                [100%]
============================== warnings summary ===============================
backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
25 passed, 1 warning in 0.17s

```

## 阶段提交：金标准格式与真实候审pilot

- 开始时间（UTC）：`2026-10-02T12:50:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-format-commit.txt`
- 退出码：`1`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Failed
- hook id: end-of-file-fixer
- exit code: 1
- files were modified by this hook

Fixing docs/reviews/README.md

check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 阶段提交重试：README末尾格式由钩子修正后提交金标准契约

- 开始时间（UTC）：`2026-10-02T12:52:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-format-commit.txt`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[main 7a241e3] feat: 冻结 P2 金标准格式和双市场真实候审样例
 11 files changed, 4089 insertions(+)
 create mode 100644 backend/tests/fixtures/p2/p2-metrics-contract-v1.json
 create mode 100644 backend/tests/fixtures/p2/p2-pilot-v1.json
 create mode 100644 backend/tests/test_p2_gold_contract.py
 create mode 100644 docs/evaluation/p2-gold-approval-v1.schema.json
 create mode 100644 docs/evaluation/p2-gold-v1.md
 create mode 100644 docs/evaluation/p2-gold-v1.schema.json
 create mode 100644 docs/reviews/2026-10-02-p2-code-acceptance.md
 create mode 100644 scripts/p2_gold_contract.py
 create mode 100644 scripts/p2_migrate_gold_pilot.py
 create mode 100644 scripts/p2_pdf_acceptance_probe.py

```

## 统一入口初验：双市场原报告生产解析、真库落盘查询及账目硬门

- 开始时间（UTC）：`2026-10-02T13:01:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --out-dir backend/var/p2-eval/initial-v1`
- 退出码：`1`

```text
{"document_id": "msft-2025", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "pages": 1, "tables": 83, "active_facts": 75, "commit": {"written": 75, "superseded": 0, "rejected_conflicts": 2, "duplicates": 0, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["net_income 2024-06-30 'Net income'：同批已有同口径事实（值 88136 ≠ 88308），保留先到者", "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 144, "gap_rows": 145, "accounted_gap_rows": 144, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 1, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 2, "duplicates": 75, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["net_income: 跨表异值冲突：现有来源权威度更高或相同，拒收候选", "net_income: 跨表异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者", "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者", "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "total_revenue 2025-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2024-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2023-06-30 'Total revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2025-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2024-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2023-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "research_and_development 2025-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2024-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2023-06-30 'Research and development'：库内已有同值事实，保留先到者", "marketing 2025-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2024-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2023-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "general_and_administrative 2025-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2024-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2023-06-30 'General and administrative'：库内已有同值事实，保留先到者", "operating_income 2025-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2023-06-30 'Operating income'：库内已有同值事实，保留先到者", "income_tax_expense 2025-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2024-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2023-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "net_income 2025-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2023-06-30 'Net income'：库内已有同值事实，保留先到者", "cash_and_equivalents 2025-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "cash_and_equivalents 2024-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "short_term_investments 2025-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "short_term_investments 2024-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "accounts_receivable_net 2025-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "accounts_receivable_net 2024-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "inventories 2025-06-30 'Inventories'：库内已有同值事实，保留先到者", "inventories 2024-06-30 'Inventories'：库内已有同值事实，保留先到者", "other_current_assets 2025-06-30 'Other current assets'：库内已有同值事实，保留先到者", "other_current_assets 2024-06-30 'Other current assets'：库内已有同值事实，保留先到者", "total_current_assets 2025-06-30 'Total current assets'：库内已有同值事实，保留先到者", "total_current_assets 2024-06-30 'Total current assets'：库内已有同值事实，保留先到者", "property_plant_equipment 2025-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "goodwill 2025-06-30 'Goodwill'：库内已有同值事实，保留先到者", "goodwill 2024-06-30 'Goodwill'：库内已有同值事实，保留先到者", "intangible_assets 2025-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "intangible_assets 2024-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "total_assets 2025-06-30 'Total assets'：库内已有同值事实，保留先到者", "total_assets 2024-06-30 'Total assets'：库内已有同值事实，保留先到者", "accounts_payable 2025-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "accounts_payable 2024-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "total_current_liabilities 2025-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "long_term_debt 2025-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "long_term_debt 2024-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2025-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2024-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2025-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2024-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2025-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "retained_earnings 2025-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "retained_earnings 2024-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2025-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "total_equity 2025-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_equity 2024-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2025-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2024-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "diluted_eps 2024-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2023-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "cash_dividends_paid 2025-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者"]}, "warnings": ["LLM 补充通道未启用"]}
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"status": "failed", "error_type": "DBAPIError", "reason": "运行失败；检查输入/依赖，不能记为跳过通过"}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-eval\initial-v1\report.md

```

## F-02真实回归输入：截取MSFT源表净利润同身份异值，不制造财务真值

- 开始时间（UTC）：`2026-10-02T13:10:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_capture_fact_conflicts.py`
- 退出码：`0`

```text
{"source_sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "conflicts": [{"table": 23, "cell": [36, 7], "value": "88136", "period_start": "2023-07-01", "period_end": "2024-06-30"}, {"table": 45, "cell": [7, 3], "value": "88308", "period_start": "2023-07-01", "period_end": "2024-06-30"}]}

```

## F-02修复前红灯：真实MSFT冲突漏计与重跑新增缺口

- 开始时间（UTC）：`2026-10-02T13:11:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/run_integration.py --require -- tests/test_facts_acceptance_integration.py`
- 退出码：`1`

```text
FF                                                                       [100%]
================================== FAILURES ===================================
_________ test_facts_real_conflict_report_counts_actual_new_gap_rows __________

real_conflict = (<sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000001DC94CEE110>, UUID('522afa3e-e2b3-46e0-8ae1-27d4b28d3db...source_authority='statement', source_format='html_table', source_concept='BusinessAcquisitionsProFormaNetIncomeLoss')])

    async def test_facts_real_conflict_report_counts_actual_new_gap_rows(real_conflict):
        session, entity_id, document_id, candidates = real_conflict
        report = await commit_facts(session, entity_id=entity_id, document_id=document_id,
                                    candidates=candidates)
        await session.flush()
        actual = await session.scalar(select(func.count()).select_from(FactGap).where(FactGap.entity_id == entity_id))
        assert report.rejected_conflicts == 2 and actual == 1
>       assert report.gaps == actual
E       assert 0 == 1
E        +  where 0 = CommitReport(written=3, superseded=0, rejected_conflicts=2, duplicates=0, gaps=0, unresolved_cells=0, conflict_details...（值 88136 ≠ 88308），保留先到者", "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者"], duplicate_details=[]).gaps

tests\test_facts_acceptance_integration.py:65: AssertionError
_____ test_facts_real_conflict_replay_does_not_change_gap_reason_or_count _____

real_conflict = (<sqlalchemy.ext.asyncio.session.AsyncSession object at 0x000001DC953E1190>, UUID('dcf11bb4-2f7f-4f1f-816d-48373afce40...source_authority='statement', source_format='html_table', source_concept='BusinessAcquisitionsProFormaNetIncomeLoss')])

    async def test_facts_real_conflict_replay_does_not_change_gap_reason_or_count(real_conflict):
        session, entity_id, document_id, candidates = real_conflict
        await commit_facts(session, entity_id=entity_id, document_id=document_id, candidates=candidates)
        await session.flush()
        before = (await session.execute(select(FactGap).where(FactGap.entity_id == entity_id))).scalars().all()
        replay = await commit_facts(session, entity_id=entity_id, document_id=document_id, candidates=candidates)
        await session.flush()
        after = (await session.execute(select(FactGap).where(FactGap.entity_id == entity_id))).scalars().all()
        assert replay.written == 0 and replay.gaps == 0 and replay.rejected_conflicts == 2
>       assert [(g.gap_id, g.reason) for g in before] == [(g.gap_id, g.reason) for g in after]
E       AssertionError: assert [(UUID('22e90...度保留候选，拒收此来源')] == [(UUID('22e90...度更高或相同，拒收候选')]
E         
E         Right contains one more item: (UUID('5ffa2c12-2ea6-4b11-aa5a-51780f8bbed0'), '跨表异值冲突：现有来源权威度更高或相同，拒收候选')
E         Use -v to get more diff

tests\test_facts_acceptance_integration.py:77: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_facts_acceptance_integration.py::test_facts_real_conflict_report_counts_actual_new_gap_rows
FAILED tests/test_facts_acceptance_integration.py::test_facts_real_conflict_replay_does_not_change_gap_reason_or_count
2 failed, 1 warning in 5.24s

```

## F-02修复后：真实冲突新增计数、原因稳定、原提交及版本链回归

- 开始时间（UTC）：`2026-10-02T13:12:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/run_integration.py --require -- tests/test_facts_acceptance_integration.py tests/test_facts_committer_integration.py`
- 退出码：`0`

```text
.......................                                                  [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
23 passed, 1 warning in 11.30s

```

## F-02阶段提交前：完整锁、Ruff、类型、单元与必须真库合并覆盖率

- 开始时间（UTC）：`2026-10-02T13:15:36+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python scripts/dev.py check`
- 退出码：`1`

```text
Resolved 104 packages in 2ms
All checks passed!
232 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_p2_gold_contract.py:28: error: Returning Any from function declared to return "dict[Any, Any]"  [no-any-return]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 1 error in 1 file (checked 161 source files)

任务 typecheck 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy

```

## F-02阶段完整质量门复验：修正新契约测试的返回类型

- 开始时间（UTC）：`2026-10-02T13:15:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python scripts/dev.py check`
- 退出码：`0`

```text
Resolved 104 packages in 2ms
All checks passed!
232 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 161 source files
........................................................................ [  7%]
........................................................................ [ 15%]
........................................................................ [ 23%]
........................................................................ [ 31%]
........................................................................ [ 39%]
........................................................................ [ 46%]
........................................................................ [ 54%]
........................................................................ [ 62%]
........................................................................ [ 70%]
........................................................................ [ 78%]
........................................................................ [ 85%]
........................................................................ [ 93%]
.........................................................                [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150    115     54      0    17%   100, 108-130, 137-151, 169-182, 202-447, 460-514, 536-550
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-334, 337-345, 348-416
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              128     24     46      7    80%   47-53, 100, 175, 178-204, 237, 250, 259, 265, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    913   1994    213    83%
921 passed, 82 deselected, 1 warning in 195.72s (0:03:15)
........................................................................ [ 87%]
..........                                                               [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    465   1994    235    91%
82 passed, 921 deselected, 1 warning in 206.36s (0:03:26)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    465   1994    235    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 独立阶段提交：真实冲突缺口漏计与重跑修复

- 开始时间（UTC）：`2026-10-02T13:24:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-gap-fix-commit.txt`
- 退出码：`1`

```text
trim trailing whitespace.................................................Failed
- hook id: trailing-whitespace
- exit code: 1
- files were modified by this hook

Fixing docs/reviews/2026-10-02-p2-code-acceptance.md

fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed

```

## 独立修复阶段提交复验：保护新增逐字stdout记录

- 开始时间（UTC）：`2026-10-02T13:27:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-gap-fix-commit.txt`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[main 12c412b] fix: 修复真实事实冲突的缺口漏计和重跑重复
 10 files changed, 2144 insertions(+), 20 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/msft-net-income-conflict-v1.json
 create mode 100644 backend/tests/test_facts_acceptance_integration.py
 create mode 100644 docs/reviews/2026-10-02-p2-runtime-diagnostics.md
 create mode 100644 scripts/p2_capture_fact_conflicts.py

```

## 统一入口回归：固定分母、硬门、同源SQL、官方分母和冻结时序

- 开始时间（UTC）：`2026-10-02T13:31:13+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_gold_contract.py tests/test_p2_gold_eval.py -q`
- 退出码：`0`

```text
...................................................                      [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 统一入口真库并发：两条独立事务共享原表提交，唯一身份及缺口账目

- 开始时间（UTC）：`2026-10-02T13:32:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' ../scripts/run_integration.py --require -- -o addopts= -q tests/test_facts_concurrency_integration.py tests/test_facts_acceptance_integration.py`
- 退出码：`0`

```text
.....                                                                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
5 passed, 1 warning in 12.04s

```

## 统一入口最终契约与类型：逐字汇总、反假绿防线

- 开始时间（UTC）：`2026-10-02T13:33:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_gold_contract.py tests/test_p2_gold_eval.py -o addopts= -q`
- 退出码：`0`

```text
.....................................................                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
53 passed, 1 warning in 0.62s

```

## 统一入口最终静态门：全量Ruff

- 开始时间（UTC）：`2026-10-02T13:33:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 统一入口最终类型门

- 开始时间（UTC）：`2026-10-02T13:33:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:111: error: Need type annotation for "base"  [var-annotated]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:150: error: Argument 1 to "Decimal" has incompatible type "str | None"; expected "Decimal | float | str | tuple[int, Sequence[int], int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:151: error: Argument 1 to "Decimal" has incompatible type "str | None"; expected "Decimal | float | str | tuple[int, Sequence[int], int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:185: error: Function is missing a type annotation for one or more parameters  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:192: error: Function is missing a type annotation  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:217: error: Function is missing a type annotation for one or more parameters  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:287: error: Function is missing a type annotation for one or more parameters  [no-untyped-def]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:520: error: Argument 1 to "at_least" has incompatible type "object"; expected "list[int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:521: error: Argument 1 to "at_least" has incompatible type "object"; expected "list[int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:522: error: Argument 1 to "at_least" has incompatible type "object"; expected "list[int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:524: error: Argument 1 to "at_least" has incompatible type "object"; expected "list[int]"  [arg-type]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:683: error: Need type annotation for "result"  [var-annotated]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:768: error: Item "TextIO" of "TextIO | Any" has no attribute "reconfigure"  [union-attr]
Found 13 errors in 1 file (checked 163 source files)

```

## 入口类型修正复验：显式会话、结果契约及Decimal非空边界

- 开始时间（UTC）：`2026-10-02T13:34:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:231: error: List comprehension has incompatible type List[UUID | None]; expected List[UUID]  [misc]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_gold_eval.py:311: error: Argument "statement" to "normalize_sina_report" has incompatible type "Literal['资产负债表', '利润表', '现金流量表'] | None"; expected "str"  [arg-type]
Found 2 errors in 1 file (checked 163 source files)

```

## 统一入口只验输入：真实pilot及参考字节一致；预期validated_only退出2

- 开始时间（UTC）：`2026-10-02T13:38:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --check-only`
- 退出码：`2`

```text
{"status": "validated_only", "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "不足3个行业", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "documents": 2, "facts": 76}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-eval\20261002-133824-f7b74a42\report.md

```

## 入口最终完整质量门：契约、并发回归与生产候选合并覆盖率

- 开始时间（UTC）：`2026-10-02T13:34:37+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`python scripts/dev.py check`
- 退出码：`0`

```text
Resolved 104 packages in 2ms
All checks passed!
234 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 163 source files
........................................................................ [  7%]
........................................................................ [ 15%]
........................................................................ [ 22%]
........................................................................ [ 30%]
........................................................................ [ 37%]
........................................................................ [ 45%]
........................................................................ [ 53%]
........................................................................ [ 60%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 83%]
........................................................................ [ 91%]
........................................................................ [ 98%]
.............                                                            [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150    115     54      0    17%   100, 108-130, 137-151, 169-182, 202-447, 460-514, 536-550
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     21     26      2    60%   67-77, 90, 94, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-334, 337-345, 348-416
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              128     24     46      7    80%   47-53, 100, 175, 178-204, 237, 250, 259, 265, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    911   1994    211    83%
949 passed, 83 deselected, 1 warning in 191.54s (0:03:11)
........................................................................ [ 86%]
...........                                                              [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    464   1994    234    91%
83 passed, 949 deselected, 1 warning in 197.17s (0:03:17)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                150      4     54      6    94%   180->182, 248->257, 271->281, 293->302, 304->314, 356-366
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     12     26      4    76%   67-77, 90, 94, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6351    464   1994    234    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 统一入口完整pilot复验：双市场原报告、全量来源、重放账目、独立PDF建议及必须真库硬门

- 开始时间（UTC）：`2026-10-02T13:41:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --out-dir backend/var/p2-eval/verified-v2`
- 退出码：`2`

```text
{"document_id": "msft-2025", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "pages": 1, "tables": 83, "active_facts": 75, "commit": {"written": 75, "superseded": 0, "rejected_conflicts": 2, "duplicates": 0, "gaps": 1, "unresolved_cells": 0, "conflict_details": ["net_income 2024-06-30 'Net income'：同批已有同口径事实（值 88136 ≠ 88308），保留先到者", "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 144, "gap_rows": 145, "accounted_gap_rows": 145, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 2, "duplicates": 75, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["net_income: 异值冲突：现有来源权威度更高或相同，拒收候选", "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者", "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者", "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "total_revenue 2025-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2024-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2023-06-30 'Total revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2025-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2024-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2023-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "research_and_development 2025-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2024-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2023-06-30 'Research and development'：库内已有同值事实，保留先到者", "marketing 2025-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2024-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2023-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "general_and_administrative 2025-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2024-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2023-06-30 'General and administrative'：库内已有同值事实，保留先到者", "operating_income 2025-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2023-06-30 'Operating income'：库内已有同值事实，保留先到者", "income_tax_expense 2025-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2024-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2023-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "net_income 2025-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2023-06-30 'Net income'：库内已有同值事实，保留先到者", "cash_and_equivalents 2025-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "cash_and_equivalents 2024-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "short_term_investments 2025-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "short_term_investments 2024-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "accounts_receivable_net 2025-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "accounts_receivable_net 2024-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "inventories 2025-06-30 'Inventories'：库内已有同值事实，保留先到者", "inventories 2024-06-30 'Inventories'：库内已有同值事实，保留先到者", "other_current_assets 2025-06-30 'Other current assets'：库内已有同值事实，保留先到者", "other_current_assets 2024-06-30 'Other current assets'：库内已有同值事实，保留先到者", "total_current_assets 2025-06-30 'Total current assets'：库内已有同值事实，保留先到者", "total_current_assets 2024-06-30 'Total current assets'：库内已有同值事实，保留先到者", "property_plant_equipment 2025-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "goodwill 2025-06-30 'Goodwill'：库内已有同值事实，保留先到者", "goodwill 2024-06-30 'Goodwill'：库内已有同值事实，保留先到者", "intangible_assets 2025-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "intangible_assets 2024-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "total_assets 2025-06-30 'Total assets'：库内已有同值事实，保留先到者", "total_assets 2024-06-30 'Total assets'：库内已有同值事实，保留先到者", "accounts_payable 2025-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "accounts_payable 2024-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "total_current_liabilities 2025-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "long_term_debt 2025-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "long_term_debt 2024-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2025-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2024-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2025-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2024-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2025-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "retained_earnings 2025-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "retained_earnings 2024-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2025-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "total_equity 2025-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_equity 2024-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2025-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2024-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "diluted_eps 2024-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2023-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "cash_dividends_paid 2025-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者"]}, "warnings": ["LLM 补充通道未启用"]}
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"document_id": "moutai-2024", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "pages": 143, "tables": 367, "active_facts": 158, "commit": {"written": 158, "superseded": 0, "rejected_conflicts": 4, "duplicates": 0, "gaps": 3, "unresolved_cells": 0, "conflict_details": ["interest_expense 2024-12-31 '其中：利息费用'：同批已有同口径事实（值 105127802.03 ≠ 14474584.09），保留先到者", "interest_expense 2023-12-31 '其中：利息费用'：同批已有同口径事实（值 113500129.93 ≠ 12624628.35），保留先到者", "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 3244917681.91 ≠ 1476991223.18），保留先到者", "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 2866725322.31 ≠ 1942301920.98），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 527, "gap_rows": 530, "accounted_gap_rows": 530, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 4, "duplicates": 158, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者", "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者", "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者", "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者", "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者", "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者", "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者", "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者", "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者", "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者", "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者", "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者", "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者", "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者", "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者", "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者", "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者", "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者", "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者", "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者", "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者", "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者", "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_operating_revenue 2024-12-31 '一、营业总收入'：库内已有同值事实，保留先到者", "total_operating_revenue 2023-12-31 '一、营业总收入'：库内已有同值事实，保留先到者", "total_revenue 2024-12-31 '其中：营业收入'：库内已有同值事实，保留先到者", "total_revenue 2023-12-31 '其中：营业收入'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "cost_of_revenue 2024-12-31 '其中：营业成本'：库内已有同值事实，保留先到者", "cost_of_revenue 2023-12-31 '其中：营业成本'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者", "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者", "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者", "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者", "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者", "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "total_revenue 2024-12-31 '一、营业收入'：库内已有同值事实，保留先到者", "total_revenue 2023-12-31 '一、营业收入'：库内已有同值事实，保留先到者", "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者", "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者", "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者", "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者", "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者", "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者", "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者", "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者", "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者"]}, "warnings": ["跨页续表合并：表124 → 表123，页[59]", "跨页续表合并：表126 → 表123，页[60]", "跨页续表合并：表128 → 表123，页[61]", "跨页续表合并：表131 → 表129，页[62]", "跨页续表合并：表133 → 表129，页[63]", "跨页续表合并：表136 → 表134，页[64]", "跨页续表合并：表138 → 表134，页[65]", "跨页续表合并：表141 → 表139，页[66]", "跨页续表合并：表144 → 表142，页[67]", "跨页续表合并：表149 → 表147，页[69]", "LLM 补充通道未启用"]}
运行硬门：PDF真实人工网格两通道
运行硬门：严格真库：来源/版本链/并发/冲突账目
{"schema_version": "p2-evaluation-v1", "dataset_id": "p2-pilot-v1", "status": "incomplete", "metrics": {"counts": {"match": 76, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [76, 76], "coverage": [76, 76], "end_to_end_exact": [76, 76]}, "slices": {"document_id": {"moutai-2024": {"counts": {"match": 70, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [70, 70], "coverage": [70, 70], "end_to_end_exact": [70, 70]}, "msft-2025": {"counts": {"match": 6, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [6, 6], "coverage": [6, 6], "end_to_end_exact": [6, 6]}}, "market": {"A_SHARE": {"counts": {"match": 70, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [70, 70], "coverage": [70, 70], "end_to_end_exact": [70, 70]}, "SEC": {"counts": {"match": 6, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [6, 6], "coverage": [6, 6], "end_to_end_exact": [6, 6]}}, "split": {"development": {"counts": {"match": 76, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [76, 76], "coverage": [76, 76], "end_to_end_exact": [76, 76]}}}, "checks": {"returned_precision": true, "coverage": true, "end_to_end_exact": true, "market_slices": true, "serious_errors_zero": true, "runtime_gates": true}, "official_within_tolerance": [6, 6], "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "不足3个行业", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%", "官方双来源可比较事实不足100条（辅助来源不计入）"], "serious_errors": []}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-eval\verified-v2\report.md

```

## 本轮交付结论：完成工具验收，P2 业务门仍未关闭

| 项目 | 本次实际结果 | 范围 |
|---|---|---|
| 完整质量门 | 949 单元、83 必须真库集成通过；合并分支覆盖率 91%；锁、Ruff、mypy 通过 | 同一生产与评测代码工作树；原始命令见上节 |
| 金标准及入口回归 | 53 项通过，包含逐字 Schema/摘要、固定分母、空/跳过硬门、官方分母及未来冻结拒收 | 负例是测试，不充当真实事实审批 |
| pilot 精确率 / 覆盖率 / 全分母 exact | [76, 76] / [76, 76] / [76, 76] | 双市场 2 份已消费报告，未作为核心集 |
| 全量已返回事实来源 | 233 条审计，严重错误 0 | 原格值、文档、行 chunk、HTML 坐标或 PDF 页码/bbox；归档保留所有绑定 |
| 官方同口径比对 | [6, 6] | 仅 SEC；新浪辅助值未计入官方门，仍不足 100 条 |
| PDF 硬门 | `{"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0, "healthy_rejected_by_gate": 0, "fragmented_received_suggestions": 20}`，碎表泄漏列表 `[]` | 所有碎表收到独立非空坐标建议；非线上 LLM 生成 |
| 真实事务与重放 | 两份报告重放新增行为 0；回滚前后公共业务计数一致；并发及冲突/版本链硬门通过 | 不把不可达、跳过或失败计作通过 |
| 最终状态 | `incomplete`，CLI 退出 2 | 人工确认、20 份/400 事实核心集、未见 holdout、官方 100 条数量门尚不满足 |

本轮独立修复提交 `12c412b` 已修复 F-02；F-03 通过必要列/目标格 SQL 回归及真实全量回读验证。
PDF 探针旧版从规则候选生成补充建议，在规则产出为零时建议也为空，不能独立证明接地拒收。
本次已改为直接从真实网格构造非空建议，同时检查健康误拒比例和非空样本分母，旧输出作为快照保留。

完整同次结果、环境和逐事实输出见 [pilot 归档](2026-10-02-p2-pilot-evaluation.md)；
复跑与退出语义见 [统一入口说明](../evaluation/p2-gold-v1.md#统一评测入口)。
后续需在人审直接对照原报告的前提下补齐核心集；当前已经用于开发的报告不能追认为未见 holdout。

## 阶段提交：统一入口与双市场同次pilot证据

- 开始时间（UTC）：`2026-10-02T13:48:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-entry-commit.txt`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[main e403caf] feat: 交付固定金标准分母的 P2 统一真库评测入口
 15 files changed, 12036 insertions(+), 22 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/p2-evaluation-summary-v1.json
 create mode 100644 backend/tests/test_facts_concurrency_integration.py
 create mode 100644 backend/tests/test_p2_gold_eval.py
 create mode 100644 docs/reviews/2026-10-02-p2-pilot-evaluation.md
 create mode 100644 docs/reviews/p2-pilot-v2/details.json
 create mode 100644 docs/reviews/p2-pilot-v2/summary.json
 create mode 100644 scripts/p2_gold_eval.py

```

## 提交后封存核对：生产、评测、冻结输入和完整同次归档一致

- 开始时间（UTC）：`2026-10-02T13:50:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-verify-delivery.py`
- 退出码：`0`

```text
{"status": "verified", "git_head": "e403caf13b2b9f4df64ac7ec0f1d2a448cb0d8ab", "checks": {"manifest_unchanged": true, "production_unchanged": true, "evaluator_unchanged": true, "fixed_cases": true, "full_source_audit": true, "rollback_counts": true, "replay_and_accounting": true, "required_runtime_gates": true, "not_false_closure": true}, "archive_sha256": {"summary.json": "b95528f928cda7a12b44be738ee9ee1f97225ae1836dd7c13a390025df4e4307", "details.json": "19a858a4dc0131de31d8cc775a4fc9a74d99533d845062bfafb9f07fc3be1f11"}}

```

## 本地分阶段提交

| 提交 | 内容 | 验证与边界 |
|---|---|---|
| `7a241e3` | 严格金标准格式与候审双市场 pilot | 不创建人工审批；逐字格式回归通过 |
| `12c412b` | F-02 冲突缺口漏计与重跑修复 | 真实原表红灯转绿、历史理由兼容、完整质量门通过 |
| `e403caf` | 统一入口、并发真库、独立 PDF 坐标硬门及同次归档 | 949 单元/83 真库，91% 分支覆盖率；pilot incomplete/退出 2 |

提交后封存核对通过，代码/输入指纹与原始归档字节一致，未 push。最后仅提交文档增量，业务候选不变。

## 文档封存提交的环境失败记录

命令：`git commit -F backend/var/p2-records-commit.txt`，退出 1；未继承本轮
`UV_PROJECT_ENVIRONMENT`，导致锁钩子选择默认环境并找不到 uv（钩子退出 127）。
这次没有执行业务测试，也没有创建提交。恢复完整质量门所用的同一虚拟环境后重试。
实际控制台输出（默认环境未设置 UTF-8，乱码按收到的文本保留）：

```text
trim trailing whitespace.............................(no files to check)Skipped
fix end of files.....................................(no files to check)Skipped
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check json...........................................(no files to check)Skipped
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending....................................(no files to check)Skipped
uv 依赖锁一致性（离线，不更新锁）........................................Failed
- hook id: uv-lock-check
- exit code: 127

δ�ҵ� uv���������У�python -m pip install uv==0.12.21

ruff 检查（与 make lint 同目录同参数）...............(no files to check)Skipped
ruff 格式检查（与 make lint 同目录同参数）...........(no files to check)Skipped
backend 快速测试（仅单元测试，不连外部依赖）.........(no files to check)Skipped
```
