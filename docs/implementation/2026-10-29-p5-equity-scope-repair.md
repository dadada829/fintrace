# P5真实勾稽筛查及合并权益范围修复

已在P5既有曝光及SHA清单内只读筛查36份开发原件。原生候选可组成82个R01～R04同表同期间算式，其中4个超出原容差。逐格核对确认这些不是新财务正例：SunPower的母公司股东权益被先于已披露的合并权益总额选中；Tesla另列普通及可赎回非控股权益，现有三项勾稽的完整集团权益输入不足。

修复已提交3850e1a：同一资产负债表有明确、无维度、非零MinorityInterest／NoncontrollingInterests时，将StockholdersEquity／EquityAttributableToOwnersOfParent行标为owners_only。既有source_metric_contexts随L1元数据保留，抽取和唯一写入口复用同一语义拒绝原因，不能靠改候选标签绕过。未通过资产差额补造权益。

| 原件／期间 | 修复后结果 | 原件完整算式 |
| --- | --- | --- |
| SunPower 2023-01-01、2022-01-02 | 取已披露合并权益556,045／383,603千USD，R01算式均0残差 | 资产＝负债＋含非控股权益的权益总计 |
| Tesla 2024-12-31、2023-12-31 | 不再用72,913／62,634百万USD母公司股东权益替代集团权益；两期保留未评估 | 资产＝负债＋母公司股东权益＋普通非控股权益＋可赎回非控股权益，均0残差；此诊断不生成权益新事实 |

[逐格及完整组成见证](../review/2026-10-29-p5-equity-scope-repair-evidence/four-view-source-check.json)冻结原件SHA、坐标、原标签和原概念。[相同36原件前后比较](../review/2026-10-29-p5-equity-scope-repair-evidence/screen-comparison.json)：80个仍可评估算式、0超容差；SunPower两视图改为正确总额，Tesla两视图不再具备完整输入，其他78视图结果不变。零超容差不包括Tesla未评估项，也不代表所有原件／规则可评估。

4个真实失败回归由失败转为通过；完整backend快速测试（not integration）及Ruff／格式／依赖锁等提交门通过。首次单位筛选排除了million等金额的准备结果，以及首次夹具解码失败快照均独立保留，不用于上述有效结论。测试夹具为两份真实完整源表，不改值或合成异常。

当前语义检查作用于新抽取及携带新L1行上下文的提交。既有冻结L1、L3、P5快照和Gold没有回写，不能声称历史库已补修；未取得新上下文的旧来源不被伪装为已重新核验。other分类／期间处理及P3冻结语料按原计划保持；本轮修复的是P5已复现的权益范围错误。

本阶段没有数据库写入、模型调用或新增标签，开发台账仍99。筛查脚本只分析SHA命中既有dev且已曝光的原件，不解析未命中或未见原件；筛查自身不修改产品代码，实际产品修改已由3850e1a单独提交。复放scripts/p5_screen_exposed_equation_sources.py需指定新的--output，禁止覆盖旧现场；四视图复查入口scripts/p5_verify_equity_scope_repair.py。
