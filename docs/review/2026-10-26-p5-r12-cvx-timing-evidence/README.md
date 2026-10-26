# Chevron R12 时间及原件版本证据

本份 FY2025 年报披露日已核验为 2026-02-24，FY2025 适用年度有原文支持。精确实际采用日和事件首次公开日继续空；原重大提醒问题及实际答复保留，不新问同一判断。20 项定向检查通过，运行来源身份与回执绑定仍待后继。[实施记录](../../implementation/2026-10-26-p5-r12-chevron-timing.md)。

- `fetch.py` / `source-plan.json` / `download-receipt.json`：只访问固定官方 HTTPS 入口；主体保护和既有曝光先于正文，完整响应在 private。
- `qualify.py` / `filing-metadata.json` / `variant-proof.json`：唯一 accession 核验、严格文末空脚本对照、两原始版本全部表格与段落一致。旧原件和原始哈希不改写。
- `event-proposal.json` / `typed-context.json`：实际采用及 Note 17 两个 FY2025 原文块、适用年度及报告披露日；不造具体采用日、零金额或运行回执。
- `prior-question-scope.json` / `review.md` / `review-template.json`：保留实际重大提醒提问范围；新日期由助手技术核验，真实来源 UUID 和当前回执待绑定。最初多余的重问草稿已移至 private，未向用户重复发问。
- `exposure.py` / `web-research-exposure.json` / `dataset-with-r12-timing.json` / `exposure-exclusions.json`：旧59条保持、同家族新字节版本和五个旁及主体的片段排除；不把搜索片段当完整原件或独立标签。
- `test_evidence.py` / `tests.xml` / `record_result.py` / `summary.json`：20 项最终检查及绑定汇总。工程夹具回执不写入业务，产品代码未改。

私有响应、旧草稿与日志位于 `backend/var/p5-r12-cvx-timing-20261026`。完整 HTTP 响应不重新取来覆盖本批；缺失或摘要变化即失败，后继另立版本。

```powershell
# 仓库根，使用已有缓存离线复核；不访问数据库或模型
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-26-p5-r12-cvx-timing-evidence/record_result.py
```
