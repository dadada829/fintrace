# P2 正式验收通过：v3 金标准 806 事实全 match，阶段关闭

## 结论

**2026-10-03T17:37:46Z（本地 10-04 01:37）的正式验收运行通过（exit 0），P2 关闭。**
冻结金标准 `p2-gold-v1`（manifest `49bf0e35…`，人工审批 `6805f8cc…` 绑定）806 条事实
在生产候选 `f979e5a` 上 **806 match / 0 mismatch / 0 no_data / 0 unscored**，
三指标门、双市场切片、官方门、严重错误零与两道同源硬门全部通过。

## 运行记录

| 项 | 值 |
|---|---|
| 开始时间（UTC） | 2026-10-03T17:37:45.976933+00:00（本地约 01:37，墙钟约 50 分钟） |
| 代码版本 | `f979e5ae896d3c2777660900f4a2b3b5028533f4` |
| manifest / approval | `49bf0e35…` / `6805f8cc…`（运行前后字节校验均未变） |
| production / evaluator | `c893f617…` / `81ec1a53…`（运行前后哈希校验均未变） |
| 环境 | Python 3.13.12 主 venv（含 ocr extra：rapidocr 3.9.2 / onnxruntime 1.30.0） |
| 命令 | `backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v3/manifest.json --approval docs/reviews/p2-core-labels-v3/approval.json --out-dir backend/var/p2-eval/p2-gold-v3-formal-acceptance-2` |
| 退出码 | 0（passed） |
| 原始输出 | `backend/var/p2-eval/p2-gold-v3-formal-acceptance-2/{summary,details}.json`、`cases.csv`、`report.md` |

首次运行（缺 OCR 失败）与第二次运行（六门未过）的原始输出保留在同级目录
`p2-gold-v3-formal-acceptance/` 与 `p2-gold-v3-formal-acceptance-ocr/`，
失败记录按追加式纪律保留，不覆盖。

## 判定数字（对照用户 2026-10-03 拍板的判定线）

| 门 | 值 | 通过线 | 判定 |
|---|---|---|---|
| returned_precision | 806/806 = 100% | ≥99% | ✅ |
| coverage | 806/806 = 100%（no_data 0） | ≥96%（no_data ≤32） | ✅ |
| end_to_end_exact | 806/806 = 100% | ≥95% | ✅ |
| SEC exact | 438/438 | ≥93% | ✅ |
| A_SHARE exact | 368/368 | ≥93% | ✅ |
| development / holdout | 644/644、162/162 | — | ✅ |
| 官方比对 | 436/438 = 99.54% | ≥99%（非匹配 ≤4） | ✅（2 条） |
| serious_errors_zero | 0 | 0 | ✅ |
| runtime_gates | 硬门 2/2 退出 0、跳过测试 0 | 全过 | ✅ |

`checks` 全为 true，`readiness` 为空。官方 2 条非匹配是 `wmt-2025-total_equity` 两个期间的
`source_conflict`（SEC companyfacts 与申报口径分歧），按治理纪律**保留：不计通过也不删除**——
准确归因见 [三阶段核对记录](./2026-10-03-p2-three-stage-code-review.md)；本条只记录它在
正式验收里的终值位置（2/438，在 ≤4 预算内）。

重放与回滚：20 份文档 `replay_delta` 全零、重放 `written/superseded` 为 0；
`rollback_counts` before == after。两道硬门明细：`scripts/p2_pdf_acceptance_probe.py` 退出 0；
`run_integration.py --require -- -k facts` 39 passed、0 skipped、退出 0。

## 从失败到通过的两轮修复（金标准 806 条零改动）

详见 [首次正式验收记录](./2026-10-03-p2-formal-acceptance-first-run.md)（match 623 /
mismatch 106 / no_data 77，六门未过）。两轮修复均只动生产与评测器，manifest/approval 字节不变：

1. **`41c2aa4` 评测器坐标约定**：100 条 `gold_source_mismatch` 是 `ad87572` 把
   `source_matches_gold` 改为原格坐标优先、与 v3 金标准（逻辑格约定，930/930 独立回读）
   不一致。逐条核验 100/100 为同一物理格（bbox+page 逐位一致）后修为两套约定任一命中；
   封存输出重放证明 100 条全部 mismatch→match、其余 706 条状态不变、严重错误 100→0。
   回归：纯计分层两种约定+异格负例 3 条、真库续表集成测试 original/logical/wrong_cell
   × 4 种损坏 12/12。
2. **`f979e5a` 保留集抽取缺口**（77 条 no_data + 6 条错值，全部集中在 4 份首次进生产
   评测的保留成员）：长城——统一 `STATEMENT_TITLE`（旧副本认不出丢了"母"字的
   "公司资产负债表"，母公司报表被缝进合并表取错值）+ 附注格式"(六)1"入 guard；
   海尔——`compute_quality` 密度分母剔除全空幻影列（拆分日期表头造成 12 列网格，
   ratio 0.44→0.115 撞门）；强生——装饰标题挂接（is_statement_title_line）+
   续表锚点词组；耐克——无标题现金流表锚点词组；指标词典补 7 个真实措辞别名 +
   `beginning of` 排除（现金流量表期初行装上期期末余额）。回归 19 条；
   修后预检 20/20 文档全覆盖、同身份无冲突候选；全量测试 1274 passed。

## 遗留事项（不影响关闭判定）

- wmt total_equity 2 条参考冲突按纪律保留（不删除、不计通过），若后续要消解需走
  "改金标准参考"的正式流程（本轮明确不做）。
- 季度报告、港股、附注等扩展集按 ROADMAP §P2 扩展指标行单独报告，不进核心分母。
- 本轮两个提交均未 push（遵循"完成一个阶段就 commit、不 push"的既有约定）。
