# P2 PDF 英文共享年度标题修复证据

[结果与下一步](../../implementation/2026-10-24-p2-pdf-annual-header.md)。

- `capture.py`：从已核验的 Rubrik、SentinelOne、Okta 公开原件捕获原页文字与修复前表格输入，拒读保护主体。`--check` 逐字验证回归快照；`--write` 显式重建。
- `backend/tests/fixtures/p2/pdf-annual-header.json`：3 个真实原页、5 个表视图，带原件摘要、来源和页码；仅派生回归输入，不替代原件或充当独立标签。
- `verify.py --run`：完整 Rubrik 原件及 SentinelOne/Okta 原件选择页的解析/抽取，禁网、不调用 Committer；保存 `results.json`。
- `verify.py --check`：重建原页快照、校验运行源码/依赖绑定及主表金额与期间；不重新执行完整 PDF 解析。
- `results.json`：准确期间候选、页码/源格、缺失字段和源码绑定。完整口径候选仍为 0，禁止把期间修复当作事实准入。

旧阶段结果保留于 `5806a39`，不改写旧绑定。原件和数据/模型边界沿用 R10 固定候选研究。
