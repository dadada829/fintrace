# P5 Nokia／Ericsson小计来源及六视图签收

接续ADR-0066，补充SAP以外的发行人开发来源。取得5个官方文件：Nokia完整20-F、Ericsson申报主文与纳入引用的完整财务报告、两份SEC申报目录。5次原件HTTP请求均成功，自动重试0；浏览检索与打开目录页单列，不将工具缓存计为可知HTTP请求数。新增发行人正文前已核对保护名单，未读取保护发行人正文。

[来源后继](../review/2026-10-29-p5-independent-subtotal-sources-evidence/dataset-with-independent-subtotals.json)逐字段保留原103文件／51家族，当前108文件／53家族。原件名称扫描及检索旁及按[最新曝光排除v2](../review/2026-10-29-p5-independent-subtotal-sources-evidence/exposure-exclusions-v2.json)登记：245个保守排除，保护交集仍CRM／IBM两项；新增发行人保护交集0，密封名册不改。检索返回申报路径的CIK提示仅保守排除，不等于已验证发行主体；未命中名称不证明未见。

## 已签收范围

负责人对[带合并标题见证的复核卡](../review/2026-10-29-p5-independent-subtotal-review-evidence/review-with-scope.md)答复“签收6项clear，仅开发”。[原答复](../review/2026-10-29-p5-independent-subtotal-review-evidence/user-decision.json)绑定复核卡、六案及范围见证摘要；没有复用旧16项签收，也未扩大为经济集团独立性或R10同业准入。

| 发行人 | 规则及期间 | 可构造视图 | 原件复算及签收 | 当前完整生产解析资格 |
| --- | --- | --- | --- | --- |
| Nokia | R02，2024／2025年末 | 2 | 2 clear，残差均0 | 完整6个原生候选 |
| Nokia | R03，同上 | 2 | 2 clear，残差均0 | 负债续表实际other，未完整原生抽取 |
| Ericsson | R02，同上 | 2 | 2 clear，残差均0 | 资产表为balance_sheet，但币种／资源等资格仍缺 |
| Ericsson | R03，同上 | 0 | 两个来源期间槽位未评估 | 未披露本规则所需唯一负债总计，禁止资产减权益补造 |

八个来源／规则／期间槽位保留为六个已签收clear加两个来源缺口，没有新增差异正例。两家不同CIK不自动等于已核验经济集团独立；两个年度也不算两个独立集团。Gold仍99条，待后继实际运行及标签登记后增加，阈值与M4／M5不启动。

## 实际来源及边界验证

[实际登记与回读](../review/2026-10-29-p5-independent-subtotal-runtime-evidence/summary.json)：两个专用新开发环境中3个持久摄取作业成功，18格原文／金额及唯一行片只读回查一致，两环境均冻结且verify_environment通过。该来源阶段L3事实0、向量0、模型调用0；并未为已签收标签补造运行事实。

Ericsson财务附录的原context／unit实际定义在同一SEC申报主文，源格来自财务附录。准备层校验同一申报及发行人后保留两个原件SHA，并解析实际context／unit；不拼出一个“新原件”，也不当独立第二来源。三个完整源表均有明确的合并报表标题和真实源锚点。

[六项边界与原生资格核对](../review/2026-10-29-p5-independent-subtotal-review-evidence/scope-and-boundary-verification.json)通过：错原件摘要、跨发行人资源、跨期间、错context主体、改倍率均拒绝，缺负债总计的两个期间不生成伪造clear。基础extract_tables分类只作为准备快照；最终产品资格以parse_document完整标题富化及extract_facts为准，不能把基础解析other误报成所有目标均被产品阻断。

源码未改backend/app或backend/tests，P3冻结及other修复窗口保持。准备脚本确定性复放、Ruff及格式检查通过，当前完整核心仍为e5e99b2，复用其有效完整快速测试；本阶段不声称重新实跑全量业务测试。

已自动进入后继：在另一专用来源沿唯一Committer生产Nokia R02原生事实，再分别核验其余四个已签收复核源格视图，完成实际报告、发布及105条标签后继登记。既有来源环境与冻结输入不回写，不再重复询问这六项标签。
