# R06／R12 追加来源复核证据

[最终记录](../../implementation/2026-10-25-p5-r06-r12-source-review.md)。四项实际共同答复为“已核对原文 值得提醒”；C2/C4 新增两条来源级正例，C1/C3 按 ADR-0056 保留提醒意见、暂缓规则标签。累计 71 Gold（33 正／38 负），负类缺口未补齐。新增运行准入、写库、来源家族和模型发送均为 0。

- `capture.py` / `candidates.json` / `bindings.json`：从四份已曝光原件准备源格、完整年度、精确算式和 R12 完整原文；金额/输入资格与标签分开。Meta 两个 Revenue 源格明确标记 `candidate=null`，原生缺口保留。
- `render_review.py` / `review.md` / `review-template.json`：取得意见前的中立复核卡及空白模板，保持原样。原件链接、来源摘要及每项候选摘要可追溯。
- `verify.py` / `verification.json`：独立读取原件 iXBRL 的币种、量级、无分部维度 context 和完整期间，复算 12 金额与 3 组增长算式；保留分步 Decimal28 与精确分数舍入差，不设置业务阈值。
- `review-response.json` / `notice-records.json` / `record_review.py`：实际用户原话、共同答复范围、原文核对自述、候选摘要及方向投射。未取得逐项理由，未代填本人理由或运行命题批准。
- `development-gold.json` / `combined-development-gold.json` / `label-readiness.json` / `label-summary.json`：新增两条来源级正例及保留旧 69 条的累计后继；源文档属于既有曝光清单，现行 `RuleGold` 验证通过，未宣称正式 FrozenGold。
- `r12-screening.json`：六份既有准则来源的扫描及本批选取边界；同一 ASU 共因不当作多条独立事件，未用未知影响或未来评估当负例。
- `test_evidence.py` / `tests.xml`：18 项真实来源及复核边界检查全部通过。
- `record_summary.py` / `review-outcome.template.md` / `review-outcome.md` / `summary.json`：实际答复后的结果和精确摘要；`attempt001/` 仅保存格式重组前的摘要及其生产器历史副本。

原件继续使用 `backend/var/p5-r09-research-20261024` 的 goog/nvda/meta/cvx.htm。准则扫描及历史尝试日志在 private `backend/var/p5-r12-counterclass-20261025`，不提交第三方完整原件。

```powershell
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-r12-review-evidence/verify.py
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-r12-review-evidence/record_review.py
```

候选、历史意见、旧标签及运行快照不覆盖；新版本或更正另建后继。R12 来源级正向标签不直接签发重大性命题、时点和运行披露资格，Meta 来源级原格不直接进入事实表。
