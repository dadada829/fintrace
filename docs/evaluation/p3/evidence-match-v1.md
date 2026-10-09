# P3 证据覆盖契约 evidence-match-v1

Task 2 的统一判定入口为 `scripts/p3_evidence_match.py` 的 `covers` 与
`evaluate_groups`。L0～L4 必须使用同一入口、同一 Gold、同一来源目录和相同去重规则。
本契约已用公开已见 Apple HTML、平安银行原生 PDF 重放；结果与代码摘要见
[交付记录](../../implementation/2026-10-09-p3-task2-evidence-match.md)。

## 输入与来源证明

Gold 使用 [gold-v1.schema.json](./gold-v1.schema.json)，来源目录和候选分别使用
[来源 schema](./evidence-match-source-v1.schema.json)、
[候选 schema](./evidence-match-candidate-v1.schema.json)。引用复用运行时
`hydration.normalize_quote` 的 `quote-norm-v1`，定位版本复用 `locator-v1`。
文档身份使用原始文件 SHA256；UUID 与候选 ID 只用于运行定位，不是永久身份。

独立来源目录保留原始 block/cell 引文、原始 SHA256、稳定定位及真实合并格跨度。
HTML 使用完整源锚点；PDF 使用从 1 起算的原页和有限非空 bbox；源格还包含从 0
起算的 table ordinal、row、col。同一文档的同一稳定位置不能登记两份不同原文。
目录 canonical hash 对文档、原子单元、上下文映射排序，输入列表换序不会改变摘要。

候选必须绑定目录 hash、解析器版本、定位/引用版本，逐个引用目录中的真实单元；
其引文规范化后必须与目录一致。缺来源、跨允许文档范围、重写引文、版本或目录不符
都返回明确 miss，不把模型文本、section prefix、row_qi 或相同金额当作来源证明。

目录是独立原文重放的输入，不能由候选自行生成后自证。公开构建器先核对缓存文件
SHA256，再调用生产 `parse_document`、`extract_facts` 和 Decimal 计算；没有把 Gold
值抄入候选。这是离线来源证明，尚不证明当前数据库库存；Task 5/6 仍须校验生产
manifest、版本、权限及实库内容。输出始终包含 `corpus_binding_verified=false` 与
`formal_acceptance=false`，不设置任何 A/B、充分性或正式验收阈值。

## 四类覆盖

| 空间 | 必须同时满足 | 明确拒绝 |
|---|---|---|
| Narrative | 相同文档 hash、相同 HTML 锚点，或同页 PDF bbox 真正包含 Gold 区域；规范化后的原文中唯一覆盖 Gold 子引文 | 整块 hash 不同不构成失败；但错锚点、错页、重复子引文歧义、截断单词/金额均拒绝 |
| Table | 相同表/行/列的目标原格、原格引文一致、真实行标签与期间列头均被引用 | 同一行、同数值、只有 intro、缺上下文、`row ±1` 均拒绝 |
| Fact | 完整 document/entity/metric/period/scope/currency/unit/scale/authority 身份一致；Decimal 值一致；原金额格可解析为该值；源格及上下文证明有效 | 仅有源格或金额一致不够；目录文档与 entity 也必须一致 |
| Calc | 公式名称/版本、具名输入角色及顺序一致；全部输入逐一通过 Fact 判定；输出 Decimal 值/单位/scale/currency 一致 | 缺任一输入使该计算的所有必需组失配；不伪造一个“计算结果格” |

PDF bbox 使用精确包含/交叠判断，不加坐标 epsilon。正文允许大原块覆盖小引文，
不要求整个块的 quote hash 等于子引文 hash。英文/数字子引文不能从更长 token
中截取；数字前的符号、会计括号以及后面的小数/千分位/百分号不能被悄悄截掉。

表格普通上下文必须来自同表：标签格位于目标格左侧，真实 row span 覆盖目标行；
期间 header 在目标行上方，真实 col span 覆盖目标列。标签须规范化后相等，期间
可为原 header 中唯一且完整的子引文。不得从“知道是 2024 年”反向补一个表头。

原生 PDF 的解析网格可能丢字。允许在目录登记 `SourceContext`：目标原格映射到
同页真实字形片段，每片保留原 bbox 和原 quote；行标签的区域在格左侧并交叠行带，
期间区域在格上方并交叠列带。片段按登记顺序、显式 `""` 或 `" "` 连接，再调用
同一个引用规范化函数。所有片段必须在候选引用中出现且不能重复。这个来源重放
步骤不改写单片原文、不扩大 quote 规范化规则；缺片段、错页、位置不符一律失败。

Fact/Calc 还须绑定本证据组所属答案槽。携带 A 的 Fact 以及 A/B 全部源引用的
候选只能覆盖 A，不能借多放引用替代 B 的完整事实载体。只有完整 Calc 能同时
覆盖其全部具名输入组。`retrieval_ready` 的 Fact/Calc 若未提供独立结构化真值，
返回 `structured_truth_incomplete`，不猜测值或公式。

## OR、AND、去重与分母

一个组内预登记的等价来源为 OR；题目的独立必需组为 AND。组列表在 Gold 冻结后
即为固定分母；失败候选仍占原排名，失败题保留空候选列表，不能删除题或组。
CLI 要求候选题 ID 与 Gold 题 ID 完全相同。

来源去重键包含文档 ID/hash、稳定 locator、规范化引文 hash 及规范化行/期间上下文，
不含运行 UUID、候选 ID 或排名。记录首次组覆盖排名与全部必需组完成排名；重复
证据只标记 `duplicate_coverage`，不会压缩排名或凭重复引用增加独立证据数量。
未命中的候选逐项输出原因。累计 numerator 为被覆盖组数，denominator 为原组数。

## 迁移与错标裁决

解析/切片/定位变化不能通过 UUID 恰好存在或 `row ±1` 自动迁移。迁移必须独立
回读原文，登记旧/新 locator、内容与上下文、来源 hash、复核依据和裁决者；无法
证明等价时维持 miss。登记迁移后升 Gold/来源目录版本，重建 binding 和基线，
两条排序 arm 使用同一个版本完整重跑，不混用修订前后的最佳成绩。

Train/Dev 错标保留旧 Gold、旧分母与旧输出，发布新版本及字段差异；纯来源纠错
保留 split，语义或家族变化必须重审隔离。裁决不得参考 A/B 候选名称或排名，
歧义需独立复核。已消费 Holdout 错标须宣布该批次无效并保留消费历史，不能改
标签重跑后继续声称首次未见；新的验收需要重新准备独立未见批次。

本次公开 pilot 将 Apple 原期间 `September 27,2025` / `September 28,2024`
修订为实际源格的 `September 27, 2025` / `September 28, 2024`；旧
`public-gold-v1.json` 和旧访问 sidecar 完整保留，新增 `public-gold-v2.json`
及绑定其原始字节的 sidecar。原五题身份/值/split 不变，新增两道已见 PDF 题覆盖
三输入 ROA 和正文子引文。这个公开来源纠错没有消费 Holdout，也没有改变规范化。

## 复跑

在项目根目录（`python` 为 `backend/.venv/Scripts/python.exe`）：

```powershell
python scripts/p3_build_match_golden.py
python scripts/p3_match_evidence.py backend/tests/fixtures/p3/public-gold-v2.json --access-manifest backend/tests/fixtures/p3/public-gold-v2.access.json --catalog backend/tests/fixtures/p3/match-source-v1.json --candidates backend/tests/fixtures/p3/match-candidates-v1.json
```

第一条需要仓库已有的已见 HTML/PDF 缓存，拒绝来源摘要漂移；不下载任何报告。
第二条仅使用已封存公开 fixture，离线即可运行。先检查 Gold 访问 sidecar 再读取
Gold/来源/候选；工程身份在打开 sealed Gold 正文前即被拒绝。输入不合法返回 1；
合法离线覆盖计算返回 0，miss 仍在结果中，返回 0 不代表正式验收通过。
