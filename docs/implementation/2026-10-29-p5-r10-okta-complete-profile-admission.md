# Okta完整开发画像签收及实际登记

负责人对[完整候选](../review/2026-10-29-p5-r10-okta-profile-review-evidence/review.md)明确答复“签收Okta完整候选，仅开发”。本次确认集团、适用时点、完整画像及主PDF公开日的内容等价依据；没有扩签其他主体或统计政策。

集团为`OKTA-consolidated-issuer-group`，即Okta, Inc.及其合并子公司。行业沿用已接受的企业安全SaaS平台订阅，保留专业服务及合并GAAP成本边界，US_GAAP、已采纳的10亿～100亿美元规模带；财务期间2025-02-01～2026-01-31，画像适用于2026-10-18，十来源最晚公开日2026-09-18。原主PDF与官方ARS的完整191页内容等价支持2026-05-07公开日：文字仅封面／封底各一空格差，144dpi逐像素一致；不声称不同SHA的文件同字节。

完整命题SHA为`b5b517e30d06464995663c02c99695bd9b9d0f2ae5587a571d975e3fda8f046f`，完整收据SHA为`9c4e7cfd1864771a11db9d5d24add78ae4bfabca193d688baa582a2dc3c92466`。[真实答复](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/user-decision.json)和[收据](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/review-receipt.json)绑定此命题，原CRWD收据逐字保持。准备提案仍保留未批准历史状态，以新答复和收据为准。

## 最终结果

| 范围 | 实际结果 |
| --- | --- |
| 开发画像 | CRWD／OKTA共2／4完整签收；S／RBRK未批准 |
| 实际登记 | 36来源引用、3受限来源环境，提交后新会话回读一致 |
| 工程候选画像缺口 | 9→6，均属于S／RBRK；不是全部业务未知项的穷尽计数 |
| 原生比较器 | 保留Okta真实同业值1条，排除S／RBRK共2条，`policy_unconfigured`，Q1／Q3为空 |
| 报告 | report-v3、12条事实来源状态、degraded；R10统计未评估，报告不附上述独立比较器结果 |
| 定向检查 | 7通过，失败／错误／跳过均0；含双签收、撤销、错误收入角色及反向开发视图 |
| 增量 | Gold0、模型调用0；Gold总数仍74＝36正／38负 |

[登记回执](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/registration-result.json)、[原生比较](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/native-peer-comparison.json)、[报告](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/report.json)及[测试结果](../review/2026-10-29-p5-r10-okta-profile-admission-evidence/admission-tests.xml)分别冻结。输入SHA为`008027f2a1ec5442471d649db6c1786c61e4b3da18bd40fd4511a745f74479e7`。负责人运行的随机自有schema已在结束后清理，不是留存业务部署或工程账户下的新生产验收。

Ruff／格式通过，核心实现未改，复用仍有效的v3核心与旧版本验证。反向开发视图仅检验两真实主体的角色互换，不新增独立样本。最少同业数和IQR倍数仍为空，合格正式同业组0；不得用夹具参数填补。来源账本103文件／51家族、曝光203及CRM／IBM保护交集2保持。

复放准备使用`backend/.venv/Scripts/python.exe scripts/p5_prepare_okta_profile_review.py`及`backend/.venv/Scripts/python.exe scripts/p5_admit_okta_complete_profile.py`，默认不写库；已有输出变化即拒绝覆盖。`--register`是历史真实登记入口，已有回执时拒绝重跑。接续验证本份实际签收输入的完整报告工作流，再按来源、业务与样本资格推进；不重问此次签收。
