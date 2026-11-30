# ADR-0078 M3a 第二批原件复核及落库预检

2026-11-29（Asia/Shanghai），在候选与基线均未作答的情况下完成 18 道题的原件参考和临时 PostgreSQL 预检。4 家发行人的 12 份 SEC 原件完成摄取，共导出 639 条 Fact。12 道原件可完整回答题中有 7 道绑定到全部必需 Fact。第二批的正式配对尚未运行。[原件清单](formal-source-intake-v3.json) · [题单](formal-question-draft-v4.json) · [原件参考](formal-source-gold-v2.json)

## 原件参考

- 三类各 6 题，各含 4 道可完整回答题和 2 道自然缺口题。核对了 39 个不同的 iXBRL 锚点及 11 处原文段落。数值参考保留发行人、期间、合并口径、USD 单位与倍率、原格坐标和精确计算值。R06 的 28 个独立锚点覆盖触发 1、未触发 3、期间不可评估 2。[R06 计算参考](formal-r06-reference-v2.json)
- C05 两个财年分别为 53 周与 52 周。C06 在允许的年报中缺独立半年度毛利输入。R05 的相邻财年周数不同，R06 对应的两个累计期间不相邻。D04 与 D06 分别有一般服务或施工政策及汇总披露，允许的本期报告未给所问的逐合同明细。
- D04、D06 原草稿的“是否逐一披露”改为要求交付逐合同进度及对应政策，使评分对象明确。修订发生在两端作答前，保留原草稿、其他 16 题和全部固定分母。[修订前草稿](formal-question-draft-v3.json)

## 落库与路由结果

| 题型 | 正例全部 Fact 已绑定 | 缺口 |
|---|---:|---|
| 同比或环比 | 2/4 | C02（APOG）两期毛利未落库。C04（STRL）两期营业收入未落库 |
| R06 | 3/4 | R01（APOG）两期销售收入未落库，两期经营现金流已绑定 |
| 数值与同期间披露 | 2/4 | D01（DY）和 D02（APOG）的本期收入未落库 |

APOG 的独立合并利润表标题 `Consolidated Results of Operations` 未进入主表分类，影响 C02、R01、D02。C02 的真实环比基期为 `2024-03-03` 至 `2024-06-01`，问答解析把 13 周窗口前移三个月，得出 `2024-03-02` 至 `2024-06-01`，差一天。DY 的 `Contract revenues` 和 STRL 的 `Revenues` 均在有权威的合并利润表首行，使用共用的收入 iXBRL 概念。抽取器未用这两种显式收入行标签消歧，分别影响 D01 和 C04 的 Fact。[原件参考和准确坐标](formal-source-gold-v2.json)

原始摄取及导出在 `backend/var/adr0078-m3a-20261129-post-reveal-v1/next-source-intake/engineering-db-v1/`，绑定与路由检查在同级 `gold-binding-engineering-v1.json`。临时 schema 已由测试夹具清理。预检无新增模型费用，原隔离库账本余额仍为 `60.05392352` 元。本批正例分母保留全部 12 道，历史首轮结果保留。已记录的缺口可用于工程修复，参与修复的对应发行人报告族在后续配对中转入回归。[历史首轮](formal-first-pair-v1.md)

## 根据预检缺口完成的工程回归

独立合并利润表标题 `Consolidated Results of Operations` 复用已有主表分类，保留 MD&A 权威限制。`Revenues` 和 `Contract revenues` 只在合并利润表的首个金额行、原格币种和共用 iXBRL 概念均明确时补齐营业收入。非自然月的完整 13 周环比以相邻 13 周为基期，完整自然月仍按月历推导。

12 份原件在新临时 PostgreSQL schema 重摄取并导出 721 条 Fact，12/12 道正例全部绑定，C02 的基期与原件一致。定向测试 211/211 通过。修复受影响的 APOG、DY 和 STRL 报告族保留为回归，下一批重新登记发行人。工程结果保存在同目录 `engineering-db-v2/` 与 `gold-binding-engineering-v2.json`。
