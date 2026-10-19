# L1：Target FY2022 库存处置业务候选

日期：2026-10-19。本例由助手筛查、核对并提出，属于原 192 项之外的补充候选，不计入已冻结原候选分母。

[Target 当期年报](https://www.sec.gov/Archives/edgar/data/27419/000002741923000015/tgt-20230128.htm)说明，公司针对需求转变采取清仓促销、移除过剩库存、取消采购订单等措施；利润率分析同时提及库存减值及处理过剩库存的成本。公司[官网同年度说明](https://corporate.target.com/investors/annual/2022-annual-report/10-k-report/10-k-part-ii/item-7-management-s-discussion-and-analysis-of-financial-condition-and-results-of-operations)也包含这些披露。它有实际库存事件依据，适合作为业务正例候选进一步核验。

## 实算结果

金额为百万美元。采用三期原始余额、两期合并成本及期初/期末平均余额公式；两期都是 364 天。

| 原始输入 | 金额 |
|---|---:|
| 2021-01-30 存货 | 10653 |
| 2022-01-29 存货 | 13902 |
| 2023-01-28 存货 | 13499 |
| FY2021 销售成本 | 74963 |
| FY2022 销售成本 | 82229 |

周转天数为 **59.6162 → 60.6475 天，增加 1.0313 天**。期末库存有所下降，但平均余额计算与当期披露仍值得一并检查，不能只看期末余额。

若只用增加超过两天作筛选，本例不会命中；目前尚未确定本例的 R08 规则重大性标签，因此不能据此计算漏报率或宣布应采用某个阈值。`inventory_issue_candidate_label=true` 只表示助手提出业务正例候选；`rule_gold_label=null`、`is_gold=false`，尚无独立复核或规则 gold。该例为定向筛查材料，不用于估计泛化准确率。

## 身份与消费记录

[case.json](case.json)绑定原件 SHA、表序号/行/列、币种/倍率、实际期间、跨报告重叠金额以及当期第 251/279 段的完整段落摘要和短引文定位。未使用未来年度或季度材料决定本例标签。

[sources.json](sources.json)记录两份下载原件：FY2022、[FY2021](https://www.sec.gov/Archives/edgar/data/27419/000002741922000007/tgt-20220129.htm)。[合并本地清单](dataset-with-incident.json)通过 DatasetManifest 契约，现为 27 份本地文件、26 个报告家族。此前 Sonos 网页线索及本轮 Target 其他年度/季度的检索摘要另列；[本轮网页曝光记录](web-research-exposure.json)不是已下载原件或额外独立年报，后续未见验收须排除相关家族及主体依赖。

[统计](summary.json)：原 192 项仍为 78 项有核对记录、114 项尚未核对；另列本例一项补充候选。独立 gold 仍为 52 条（14 正/38 负），新增规则 gold 为零。未准入运行事实、披露或正式同业快照，未配置风险阈值或发送模型请求。

## 复现

从仓库根目录运行，回读阶段禁止 TCP：

```powershell
backend/.venv/Scripts/python.exe scripts/p5_prepare_inventory_incident.py --verify-only
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_inventory_incident.py -q
```

本轮新增三项定向测试、原件重算和 Ruff 通过；K 批十七项及旧 J 批十四项有效结果复用，没有跑全量。环境仍有既有 Starlette/httpx 弃用提示。
