# P3 修复与计划优化提交前验证（2026-10-05）

提交范围由用户确认：四轮 P3 复审的代码修复、回归用例、探针/审查证据，以及词法
A/B 计划的 12 项优化。四轮编号为 R-01～R-07、RR-01～RR-05、RRR-01～RRR-06、
R4-01～R4-04，合计 22 项。保留原报告和失败快照，不覆盖历史成绩。

## P2 退出状态与回归校正

**P2 已正式退出**，对应 [v5 首次正式验收](../reviews/2026-10-04-p2-core-v5-first-run.md)
及提交 `66537ed`。此前唯一哈希失败不是 P2 正式退出被撤销：v5 audit 冻结时消费日志
为 4 个事件，正式验收合法追加第 5 个事件。旧测试将活跃日志整文件与冻结前输入做
字节比较，因而错误报警。

本次将该回归对齐已有 `consumption-at-freeze.json`，同时验证当前日志的摘要链、
历史基线与完整冻结前缀。没有更改 P2 Gold、approval、audit、manifest、消费事件或
正式验收结果。原测试源代码也是历史审计输入，因此从 HEAD 归档其原字节到
[冻结测试源快照](2026-10-05-p3-commit-validation-evidence/test_p2_core_gold_v5.py.snapshot)，
SHA256 `5fe7d2a13911ccb907a71f1640794210f66aa63a92a64d5bd0c4e08babc470c1`，与
audit 完全一致；维护回归不改写历史候选的代码指纹。

原预期消费 hash `687481ae…` 不变；当前合法追加后的 hash `7dbb8123…` 也不变。
16 个审计输入的解析后绑定和 4/5 个事件的前缀检查见
[审计核验](2026-10-05-p3-commit-validation-evidence/audit-inputs-check.json)。
计划的 P2 状态已修正，P3 自身仍须完成 Gold、校准和 sealed 验收。

## 本次已执行验证

| 检查 | 本次结果 |
|---|---|
| P3 非集成单测 | 373 passed、10 deselected |
| P3 数据库集成 | 10 passed |
| P2 v5/消费历史回归 | 40 passed |
| Ruff lint / format | 通过；320 files already formatted |
| mypy | 通过；218 source files |

以上均为本次真实复跑结果。历史四轮逐项回归和探针详情仍见原修复记录；没有重跑
正式业务 Gold/Holdout、BM25 A/B 或付费模型。DB 集成使用隔离测试结构，未迁移共享库。

为提交后仍能重放哈希证据，新增 `docs/review/*-evidence/**` 的 Git 字节保留规则，
并仅将这些原始证据排除自动空白/末尾换行/行尾改写钩子；JSON、密钥、大小、冲突、
依赖锁及代码/测试门继续执行。`.zcodeignore` 不属于本次修复提交范围。
