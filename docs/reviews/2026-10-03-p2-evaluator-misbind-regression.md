# 2026-10-03 评测器错绑判定补全与 12 条封存 case 双向回归

> 执行项：用户 2026-10-03 方案第 1 条"补齐评测器双向回归"。
> 范围：`scripts/p2_gold_eval.py`（计分语义修改）、`backend/tests/test_p2_first_core_regressions.py`、
> `backend/tests/fixtures/p2/first-core-regressions-v1/`。P2 状态不变：仍是诊断，未关闭。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03 | 工作树（HEAD `6281032` + 本阶段） | 12 条封存 case 逐条 + 12×4 错绑矩阵回归 | **67 passed**（原 7 + 新 60），1.65 s |
| 2026-10-03 | 同上 | 诊断探针 v2 重跑（评测器收紧后） | 重评分**逐位不变**：749/2/30，覆盖率 96.158771%，12 条重分类不变 |
| 2026-10-03 | 同上 | ruff check + format + mypy | 全过；mypy 176 源文件 0 错误 |

## 计分语义修改（按"严格审查"要求记录）

`score_case` 的错绑（misbound）判定从"只扫 `broad`（同 metric + 同 period_end）"扩展为
"**扫描全部返回事实**"。动机：gold 原格被绑上错误 period_end 的事实不落入 `broad`，
旧逻辑会把它静默放行成 `no_data`——正是双向回归要求覆盖的"期间错误仍必须触发严重错误"
形态。扩展后：原格与 gold 源格吻合、但身份八个字段任一不符（scope/币种/单位/倍率/
期间起止/期间类型）→ 一律 `mismatch` + `serious_errors=["caliber_mismatch"]`。

**不放松的证明**：封存首跑输出在收紧后的评测器下重评分与修订前逐位一致
（749/2/30；12 条重分类全部保持 `no_data`）。伊利母公司事实来自 table 153 的
不同单元格，不命中 gold 源格，因此不触发错绑——"合法母公司事实不回答缺失的
合并身份"与"原格错绑必严重"两个方向同时成立。

## 新增回归（60 条参数化用例，独立纯计分文件）

`backend/tests/test_p2_evaluator_misbind_regression.py`：

- `test_sealed_parent_facts_do_not_answer_missing_consolidated_cases`（×12）：
  逐条构造"合法母公司事实在场、合并身份缺失"场景，断言 `no_data` 且无严重错误；
- `test_sealed_gold_cell_misbound_in_any_dimension_stays_severe`（×12×4）：
  gold 原格分别错绑 scope/币种/period_end/period_type，全部断言
  `mismatch` + `serious_errors==["caliber_mismatch"]`；其中 period_end 形态
  直接钉住本次补的漏洞。

**用例刻意做成纯计分语义（不 import 抽取器）**：首次提交尝试被 pre-commit 拦下——
快测钩子对暂存态跑全量单测（`pytest -x -m "not integration"`），而抽取依赖型回归
必须与生产修复**同一阶段**提交，否则 stash 未暂存改动后抽取修复消失、测试变红。
计分语义回归不依赖任何生产改动，单独成阶段、可独立回退。
（母公司候选的真实抽取预检已完成：table 153 共 50 个候选，覆盖 12 指标×2 年。）

fixture 字节不可变由既有 `test_first_failure_fixture_bytes_are_immutable` 继续守护
（台账仅含三个 LF 数据文件，无自引用；CRLF 的 ledger.json 被行尾钩子转 LF 不影响断言）。

## 复跑方法

```bash
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p2_first_core_regressions.py
# 诊断探针 v2（评测器收紧后的只读重评分；原 v1 输出不覆盖）
PYTHONIOENCODING=utf-8 backend/.venv/Scripts/python.exe backend/var/p2-data/diagnose-no-data-budget-v2.py
```

## 恢复复核（追加，同日）

针对"修复了吗"的逐条验证：`backend/var/p2-data/verify-first-core-repair.py`（只读，
按回归测试同一口径对 fixture 内可核金标准逐条断言同身份+同值+同原格）：

```text
pg-2024: 12/12 恢复（另有 39 条引用 fixture 未收录的表，跳过）
ashare-600887-2024: 24/24 恢复
pep-2024: 30/30 恢复（另有 12 条引用 fixture 未收录的表，跳过）
合计: 66/66
```

要点：P&G 恢复走的是**重分类**路径——table 29 原被判 `OTHER`，`classify_and_score`
修复后判为损益表，抽取才产出；复核探针最初漏跑分类得到 0/12，补上后 12/12，
本身即修复机制的直接证据。此复核为抽取层等价条件（生产查询"同身份且原格一致"
的前提），官方门 427→441 的最终数字仍以冻结分母上的正式验收为准。

## 边界

- 本次只改评测器与测试，未动生产抽取代码；P&G/伊利/百事修复属执行序第 2 项，另行提交。
- 诊断重评分仍是诊断：P2 未关闭，正式验收须待执行序第 4~5 步（冻结候选与评测器后一次跑完）。
