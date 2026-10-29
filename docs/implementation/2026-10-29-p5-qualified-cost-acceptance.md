# ADR-0066负展示成本开发验收

已按采纳的ADR-0066修订版2接通政策、逐事实展示命题、服务端真实来源核验、版本4计算和报告。两SAP原件完成登记、提交后新会话回读、来源连接关闭后的八阶段执行及报告发布，共16阶段通过、2报告发布。六个新增R04视图为4差异提醒／2 clear，逐项残差和容差与原签收卡一致；原成本负号保持，正成本只作派生计算。

## 实现和资格边界

register_inputs在新政策下强制CostSourceContext；由服务端注入受限reader绑定、实际作业／原件、实体CIK及可信原答复内容，输入不能扩充复核根。核对收入、成本、毛利同原件同表同完整期间及合并口径，重新解析原件iXBRL的概念、context、币种、费用符号、倍率和精度，保留L1实际other及原库各6条L3事实。冻结快照新增的收入／成本／毛利事实不是L3新行。

v1拒绝显式新字段，包括空值；v2／v3省略新字段保持旧摘要及报告。新政策缺资格不回退旧算法，R04全部结果使用版本4；旧R04版本2、R07版本3和R08原成本使用保持。正成本引用仅连接原成本格，残差／容差连接三项原格；报告保留舍入限定，不将差异认定为财务错误。执行重放不再访问来源库，v3画像来源要求继续生效。

## 完整分母

[同候选43条复放](../review/2026-10-29-p5-qualified-cost-final-acceptance-evidence/denominator.json)使用未改字节的99条标签（46正／53负，SHA为45d7d09ff687b3bf4b0f61c6a6a911b06c521b5737ed3b69edf243d1fd0f9138）。原未评估六项被实际发布结果替换，无删项或调阈值。

| 规则 | 完整分母 | TP | TN | FP／FN | 未评估 | 独立质量门 |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | 10 | 1 | 9 | 0／0 | 0 | 未关闭 |
| R04 | 18 | 4 | 14 | 0／0 | 0 | 未关闭 |
| R05 | 15 | 3 | 12 | 0／0 | 0 | 未关闭 |

43结果的来源分别为27旧冻结快照、4原生R01、6复核现金源格、6已核验负成本源格。37个版本2结果与6个版本4结果分别列明，各案保留原冻结政策，不称统一业务政策。各规则记录级precision／recall／F1均为1，正例少于最低计数；全台账仍缺28正／30负记录，独立样本、M4／M5及阈值门未启动。六成本视图仍属同一SAP依赖组、4个不同年度；跨年报重复版本不增加独立事件。

## 验证证据

- [两份实际发布及阶段回执](../review/2026-10-29-p5-qualified-cost-final-workflow-evidence/summary.json)：每份8阶段通过、1发布；报告与冻结输入重放一致。两报告均degraded，各33项独立来源状态均no_data，未升为matched。
- [真实来源及复核边界探针](../review/2026-10-29-p5-qualified-cost-final-acceptance-evidence/boundary-probes-v2.json)：自重签chunk／table身份、未登记复核根、原答复内容篡改、错案例、自称人工签收、跨原件、跨期间及改倍率共9项，全部被拒绝，放行0。此前六项回执保留原字节。
- [实际清理查询](../review/2026-10-29-p5-qualified-cost-final-acceptance-evidence/cleanup.json)：两个自有临时schema实际剩余均0。
- [29项定向检查](../review/2026-10-29-p5-qualified-cost-final-acceptance-evidence/contract-tests.xml)通过，失败／错误／跳过0；覆盖六真实源格、旧v1／v2／v3逐字兼容、缺／撤资格、歧义成本不按回执挑选、缺期间版本、登记缺上下文及原件声明约束。核心提交e5e99b2的完整后端快速门通过；锁一致性、Ruff及格式检查通过。
- [原件声明真实来源负向验证](../review/2026-10-29-p5-qualified-cost-final-acceptance-evidence/metadata-boundaries.json)：伪报大小、版本及来源类型3项全部拒绝。与九项复核／源格探针合计12项拒绝、放行0。

本阶段源库L3写入0、供应商回执0、模型调用0、费用0、新Gold 0。仅自有临时验收schema中有工作流及产物写入，均已清理。产品原生抽取12视图缺口继续保留，不触发P3冻结中的other修复，不覆盖旧标签、输入、报告或签核。

复放入口：scripts/p5_verify_sap_qualified_cost_final.py（最终同候选双发布／12项边界及43分母，已有回执时拒绝重复运行）；scripts/p5_verify_qualified_cost_followup.py（离线全分母及只读清理核验）；scripts/p5_probe_qualified_cost_boundaries.py（受限来源负向探针）。Windows验证显式设置PYTHONUTF8=1及PYTHONIOENCODING=utf-8，避免子进程输出按GBK解码。

## 补验发现与修复

| 发现 | 结论及关键改动 | 回归证据 |
| --- | --- | --- |
| F-01 原件计量与真实来源未绑定 | 补验将实际12,810,994字节原件声明为1字节并把资源限额降至1，初版来源门仍放行；已改为真实文档大小、版本、来源类型逐项等于冻结DocumentRef，防止成功登记时虚报原件计量。 | [修前现场](../review/2026-10-29-p5-qualified-cost-acceptance-evidence/metadata-resource-before.json)及同目录修前核验器代码；3项真实原件元数据回归及修后3项实际来源拒绝均通过。 |

最终验收以final-workflow／final-acceptance目录为准；修前双发布及37＋6分母现场保留，不拼为最终候选。修后重新登记、双发布、来源边界、清理及全分母均已完成；两份输入SHA及报告金额与原候选一致。
