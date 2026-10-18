# P5.1 / WP01～02：输入、盘点与契约

日期：2026-10-18，Asia/Shanghai。用户明确要求完成 P5.1，并授权完成后直接继续 P5.2。P5.1 代码交付完成；真实标签和最终未见集缺口继续阻断 P5 整体质量验收，不将输入盘点等同于规则算法通过。

## 交付

- `backend/app/diligence/`：冻结范围/快照、Decimal 字符串、源格及文本引用、规则/数字声明、命题/证据、发现/报告契约；未知字段拒绝、不可变容器、来源/期间/身份校验。
- `backend/app/rules/catalog.py`：十二规则输入角色，直接映射 P2 的 83 指标目录；本包算法状态为 `contract_only`。
- 文档级数据切分：文件 hash、近重复家族、重叠事实、修订依赖均禁止跨 split；已读内容和开发 peer 不得充未见留出。每条规则分别登记开发/留出标签可行性。
- 快照读取在一致只读事务中完成，范围在 SQL limit 前下推；核对源格/行片/文档、原件 hash 和解析清单版本；重复身份不擅自择优。计算数据留在快照内，捕获时间不进入语义 hash。
- 显式资源政策、超限/取消出口，以及本地提交、后缀补证、一次封存绑定 S7、最终发布意图契约。此处只有协议，原子数据库接线由 WP03 验证，完整 L4 与发布能力仍留 WP08～10。
- `scripts/p5_prepare_foundation.py`：只读导出和完全离线重放，同路径内容冲突拒绝覆盖；导出 schema、覆盖矩阵、来源、资源和标签缺口。

## 真实结果

[最终准备清单](../review/2026-10-18-p5-foundation/accepted/manifest.json)、[快照](../review/2026-10-18-p5-foundation/accepted/snapshot.json)、[覆盖矩阵](../review/2026-10-18-p5-foundation/accepted/coverage.json)、[标签可行性](../review/2026-10-18-p5-foundation/accepted/labels.json)。首次开发导出另保留于 `export/`，最终结果以 `accepted/` 为准。

[逐规则真实数据与标注协议](../evaluation/p5/README.md)区分实际可用候选池、缺少生产的事实、标签/复核责任、同业/文本来源和完整未见集；没有把未知来源许可或未指定的复核责任补成已解决。

| 项目 | 本次实测 |
|---|---|
| 来源 | 已登记的 AAPL FY2025 公开只读副本；未读取 P3 私有 Holdout |
| 原件 | 1,520,322 字节，SHA-256 `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`；完整副本保留在 accepted/sources 下 |
| 事实 | 88 候选 / 88 合格 / 0 拒绝；原文累计 717 UTF-8 字节，事实与源格值一致 |
| 独立来源校验 | 88 条均 `xbrl_agreement=no_data`，没有宣称 XBRL 核验通过 |
| 语义快照 | `fe4fcbae7ba9e5212a2bbf0b1f34a88690b8781c0fafd578b8c9001e4a2af247` |
| 规则输入 | R01/02/03/04/06 具备基础数值输入；不代表政策/标签或算法已经通过 |
| 真实 gold | 各规则已独立复核正/负标签均 0；未见完整年报 0/10，当前已读样例登记为 dev |
| 模型、写源库、迁移 | 均 0；原件读取前后验证全部登记表及 schema 指纹 |
| 测试 | 基础初验 50 项；源表量级及每股收益例外补齐后新增检查共 52 项，与既有计算/范围/规范化/后缀规则定向组共 91 项；扩大回归见 P5.2 记录 |

测试变体中的改值/错配仅用于拒绝路径，不能计入真实财务异常标签。未读年报、真实正负例、同业及文本资格仍需后续取得，当前不声称 P5 总体完成。

## 复现

在仓库根执行：

```powershell
backend/.venv/Scripts/python.exe scripts/p5_prepare_foundation.py --copy-dir docs/review/2026-10-17-p4-reader-wiring/copy --scope docs/evaluation/p5/aapl-2025-scope.json --decimal-policy docs/evaluation/p5/decimal-policy-v1.json --resources docs/evaluation/p5/aapl-2025-resources.json --dataset-manifest docs/evaluation/p5/development-dataset-v1.json --output backend/var/p5-foundation-export
backend/.venv/Scripts/python.exe scripts/p5_prepare_foundation.py --snapshot backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json --resources docs/evaluation/p5/aapl-2025-resources.json --dataset-manifest docs/evaluation/p5/development-dataset-v1.json --output backend/var/p5-foundation-replay
```

在 `backend/` 执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p5_foundation.py tests/test_facts_calculations.py tests/test_rag_facts_scope.py tests/test_p4_canonical.py tests/test_p4b_domain.py --no-cov
.venv/Scripts/python.exe -m ruff check app/diligence app/rules tests/test_p5_foundation.py ../scripts/p5_prepare_foundation.py
.venv/Scripts/python.exe -m ruff format --check app/diligence app/rules tests/test_p5_foundation.py ../scripts/p5_prepare_foundation.py
.venv/Scripts/python.exe -m mypy app/diligence app/rules tests/test_p5_foundation.py
```

数据库导出仅使用副本私有目录中的既有凭据，不输出连接串，不回退共享数据库。资源配置仅依据本样例盘点和已有工程上限冻结，其他规模必须提供新的显式配置。完整原文复核还需校验保留原件；快照离线回放本身无需数据库在线。
