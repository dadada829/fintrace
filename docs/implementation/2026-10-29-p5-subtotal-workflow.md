# SAP两冻结版本的八阶段发布验证

两份已独立签收的SAP输入分别经受限reader重新读取原生快照，确认与已冻结输入一致；关闭来源连接后，在各自随机测试schema登记并提交，再以新会话回读，创建和执行完整八State工作流。每份8／8通过，共两次运行16／16实际阶段，不能称16个独立金融样本。

每份实际发布1次、报告与对应离线JSON完全一致，source_validation各12条。结果保持7 clear／1 triggered；两份report均degraded，事实no_data状态保持，原件舍入说明review-notes.md随发布产物保留。费用账本0、供应商回执0、模型调用0。各自测试schema上下文退出后清理，原件来源库仍保留。

[汇总回执](../review/2026-10-29-p5-subtotal-workflow-evidence/summary.json)和两子目录progress.json、publication.json、result.json及review-notes.md可追溯。入口scripts/p5_verify_sap_subtotal_workflow.py是实际有副作用的复现脚本，已有成功回执时拒绝重复发布。验证为负责人运行的隔离集成检查，未生产部署。Ruff／格式及提交门通过，未改核心，复用9ee18c2完整快速测试。

本阶段仍新增Gold0；下一阶段再把既有真实独立标签及运行绑定登记为开发标签后继，并独立披露重复期间、依赖组和正式样本资格，不能以本次发布次数增加独立样本。
