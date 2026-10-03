# P2 正式验收首次运行结果（v3 金标准，状态 failed）

## 运行记录

| 项 | 值 |
|---|---|
| 开始时间（UTC） | 2026-10-03T15:27:15.064538+00:00（本地 23:27，墙钟约 28 分钟） |
| 代码版本 | `8c871466a60660d48492280f4d84f2991f0284a3`（人工审批绑定 manifest 49bf0e35 的 HEAD） |
| manifest / approval | `49bf0e35…` / `6805f8cc…`（均经运行前后字节校验，未变） |
| production / evaluator | `641825d3…` / `533c0149…`（运行前后哈希校验，未变） |
| 环境 | Python 3.13.12 主 venv，装了 ocr extra：rapidocr 3.9.2 / onnxruntime 1.30.0（模型随包内置，无下载依赖） |
| 命令 | `backend/.venv/Scripts/python.exe scripts/p2_gold_eval.py --manifest docs/reviews/p2-core-labels-v3/manifest.json --approval docs/reviews/p2-core-labels-v3/approval.json --out-dir backend/var/p2-eval/p2-gold-v3-formal-acceptance-ocr` |
| 退出码 | 1（failed） |

同目录还保留首次缺 OCR 失败的原始输出 `p2-gold-v3-formal-acceptance/`（git_head `ad87572`，RuntimeError），
与本次一并构成"失败记录按追加式纪律保留"的完整证据链。

## 总量数字

计数：**match=623，mismatch=106，no_data=77，unscored=0**（共 806，与冻结 manifest 逐条对齐）。

| 门 | 值 | 要求 | 判定 |
|---|---|---|---|
| returned_precision | 623/729 = 85.5% | ≥99% | ❌ |
| coverage | 729/806 = 90.4% | ≥96%（no_data ≤32） | ❌（77 条） |
| end_to_end_exact | 623/806 = 77.3% | ≥95% | ❌ |
| A_SHARE exact | 204/368 = 55.4% | ≥93% | ❌ |
| SEC exact | 419/438 = 95.7% | — | — |
| official_tolerance | 417/438 = 95.2% | ≥99%（非匹配 ≤4） | ❌（21 条） |
| serious_errors_zero | 100 条 gold_source_mismatch | 0 | ❌ |
| runtime_gates | 硬门 2/2 退出 0、跳过测试 0 | 全过 | ✅ |
| 重放/回滚 | 20 份文档 replay_delta 全零；rollback_counts before==after | 零增量 | ✅ |

官方 21 条非匹配构成：19 条 extraction（强生 10 / 耐克 9）+ **2 条 wmt-2025 total_equity 参考冲突**
（SEC companyfacts 与申报口径分歧，按治理纪律保留：不计通过也不删除）。硬门明细：`scripts/p2_pdf_acceptance_probe.py` 退出 0；
`run_integration.py --require -- -k facts` 39 passed、0 skipped、退出 0。

## 按文档分布（16 开发 + 4 保留）

| 文档 | match | mismatch | no_data | 备注 |
|---|---|---|---|---|
| aapl/msft/jpm/tsla/amzn/gs/meta/wmt（8 SEC） | 352 | 0 | 0 | 全满分 |
| ashare-600036 / 000333 / 002594 / 600276 / 600031 | 132 | 0 | 0 | 全满分 |
| ashare-000001-2024 平安银行 | 28 | 12 | 0 | gold_source_mismatch |
| ashare-600519-2024 贵州茅台 | 14 | 56 | 0 | gold_source_mismatch |
| ashare-601318-2024 中国平安 | 18 | 32 | 0 | gold_source_mismatch |
| ashare-601633-2024 长城（保留） | 12 | 6 | 20 | 合并 BS 缺失/错值 |
| ashare-600690-2024 海尔（保留） | 0 | 0 | 38 | 合并 BS 几乎全缺 |
| jnj-2024 强生（保留） | 32 | 0 | 10 | EPS/所得税/筹资小计 |
| nke-2024 耐克（保留） | 35 | 0 | 9 | 三大现金流小计 |

## 失败原因聚类（按 reason 修一轮的依据）

### A. gold_source_mismatch ×100（赋值正确、原格物理同一，坐标约定不一致）

贵州茅台 56 / 平安 32 / 平安银行 12，全部是"原格数值与 gold 相同、来源绑定/原格几何判定不同"：

- 生产绑定：逻辑格（续表合并后）table 123 / row 14 / col 3 / page 59，bbox 与 gold **逐位相同**；
- gold 来源：同一物理格，但 evaluator 现在优先拿 `original_coordinates`（续表持久化原格映射，124/10/3）与 gold 比对。
- `ad87572`（"补齐三阶段验收并修复主表解析与原格计分"）把 `source_matches_gold` 改为原格优先，
  依据是"已消费 AAPL 续表真库回归"——那条回归的 gold 按**原格坐标**约定手写；
  而 v3 冻结金标准（`3e68925`，930/930 独立原格回读）按**逻辑格坐标**记录并被用户审批绑定。
  两套约定在 evaluator 里只能选一，选错即把 100 条"值对格也对"的旧确认事实误判为严重错口径。
- **修复前全量核验（本记录补充证据）**：逐条比对 100 条 gold_source_mismatch，逻辑格坐标 + page + bbox
  与 gold **全部逐位一致（100/100）**，无一条两套坐标都不匹配——证明这是坐标约定分歧而非真实错绑。

### B. 新保留成员抽取缺口 ×83（首次进生产评测暴露）

- **海尔 600690**：247 页 / 490 表，仅 16 条 active facts；合并资产负债表 19 个指标 × 2 期间共 38 条全未抽出。
- **长城 601633**：330 页 / 611 表，合并 BS 10 个指标 × 2 期间 no_data，另有 contract_assets /
  deferred_tax_assets / other_payables 3 指标 × 2 期间取到错值（疑母公司口径或错期间列）。
- **强生 jnj**：basic_eps 2 / diluted_eps 2 / income_tax_expense 3 / cff_financing 3 共 10 条未抽出。
- **耐克 nke**：cfo_operating / cfi_investing / cff_financing 各 3 期共 9 条小计未抽出。

## 判定与后续

按用户 2026-10-03 拍板的执行序与判定线（核心 no_data ≤32、官方门非匹配 ≤4、精确率 ≥99%），
本次三项全部超限。按"若超 → 按 reason 修一轮重跑（评测集冻结不动）"的约定处理：

1. 修复 evaluator 坐标约定兼容（A 类 100 条）——须以回归测试同时锁定"原格约定"与"逻辑格约定"两种金标准，
   且错绑/caliber_mismatch 防线不放松；
2. 修复 B 类 4 份新保留成员的生产抽取缺口（评测集零改动）；
3. 重跑正式验收并重新判定。最终记录与 P2 裁决随重跑结果落盘。
