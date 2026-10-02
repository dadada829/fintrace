# 2026-10-02 P2 代码验收、金标准格式与统一评测入口

用户授权启动 P2 现有代码验收、金标准格式和统一评测入口，并要求每完成一个可独立回退且验证通过的阶段就本地 commit；默认不 push。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02 | `8ca3257` + 本会话已关闭的 P1 工作树 | 先保存已验收 P1 基线，再独立提交 P2 审查和评测工具 | 本轮进行中；不将格式/入口完成宣称为 P2 全阶段业务验收通过 |

| 2026-10-02 | `3901ce3` + 当次工作树 | P1基线保存前：确认记录、固定候选、依赖和完整关闭证据核对 [run-1] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 阶段P1基线：通过提交钩子后独立本地提交已关闭P1 [run-2] | exit=1；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 基线钩子修复：历史stdout恢复、旧JSON仅换行且语义一致 [run-3] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 基线钩子修复后：已批准候选与原始证据重新核对 [run-4] | exit=0；原始输出见同名节 |
| 2026-10-02 | `3901ce3` + 当次工作树 | 阶段P1基线：恢复证据保护后本地提交 [run-5] | exit=0；原始输出见同名节 |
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
