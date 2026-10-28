# R02／R03 小计来源复核准备

[阶段记录](../../implementation/2026-10-28-p5-r02-r03-source-preparation.md)汇总两份完整20-F、24源格、8候选视图及7项检查。

- sap-submissions.json.gz及metadata-receipt.json：真实SEC主体索引、响应状态、大小与SHA；selected-metadata.json保存两份20-F的原索引行。
- 两份html.gz及receipt.json：固定SEC原件及完整摘要，实际主文档名称来自原索引，未猜测链接。
- acquire.py：仅首次获取入口，有副作用，不能用于只读复放或自动重试。
- build.py：离线复核原件、上下文、精度和小计，生成中立候选及版本差异；不写事实或签收。
- cases.json、sources.json及review-cards.md：逐源格定位、舍入原文和中立复核材料，全部本人判断为空。
- comparative-versions.json：同一2024时点的两个原件版本分别保留，差异原因未独立核定。
- dataset-with-subtotal-sources.json：99文件／51家族开发后继，两新增身份为注释UUID。
- exposure-exclusions.json：累计202主体排除；含搜索结果片段旁及CIK，不表示读取其完整正文或建立关系。
- tests.xml：7项检查，含跨版本／期间、币种／精度、维度及舍入差异不能自动成为Gold。

只读复放：`backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-subtotal-source-evidence/build.py --verify`。复放使用缓存并禁止模型或数据库调用；不要覆盖已封存JUnit。

本次网页只做一次限定SAP／SEC的来源检索；未使用晚于2026-10-18的季度结果，也未打开返回的其他发行人正文。原件获取另有三次直接HTTP收据。Gold74、R10四案名单、原容差和已冻结32来源工程包均不变。
