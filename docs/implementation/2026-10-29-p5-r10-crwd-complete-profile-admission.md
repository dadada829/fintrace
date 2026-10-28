# CRWD完整开发画像独立签收及运行核验

负责人对[具体候选](../review/2026-10-29-p5-r10-crwd-profile-review-evidence/review.md)明确答复“签收CRWD完整候选，仅开发”。该答复新增确认了集团边界、适用时点和完整画像命题，不是把旧控制包“通过”或业务／成本意见扩签。其他三案、统计参数及生产未批准。

## 冻结签收与实际运行

经济集团为`CRWD-consolidated-issuer-group`（CrowdStrike Holdings, Inc.及其合并子公司），行业为企业安全SaaS平台订阅，US_GAAP，保留专业服务及合并GAAP成本边界，规模带按已采纳A方案。财务期间2025-02-01～2026-01-31，画像适用于2026-10-18，五来源最晚公开日2026-06-22。

完整命题SHA：`f7c93e0cc1de293f6acb29e241f762e4e0de4af0a217dfd432653e79a1397531`。真实[原答复记录](../review/2026-10-29-p5-r10-crwd-profile-admission-evidence/user-decision.json)绑定该命题；[完整画像回执](../review/2026-10-29-p5-r10-crwd-profile-admission-evidence/review-receipt.json)由真实用户签收形成`human_verified`，没有由助手来源核对代签。提案说明本身仍保留原准备状态，批准以新答复及收据为准。

新输入以CRWD为目标，其余三案保持未合格；证据包和完整收据摘要分别进入后继冻结政策。实际核对36来源引用、3受限来源环境后，在随机自有schema提交，再以新会话回读一致。CRWD运行画像缺口0，总候选画像缺口13→10；report-v3保留12条事实来源状态，整体degraded。R10其他三候选均因`unqualified_peer_profile`排除，保留同业数0，不能因目标画像合格而声称统计或R10金融样本通过。

实际[登记回执](../review/2026-10-29-p5-r10-crwd-profile-admission-evidence/registration-result.json)、[报告](../review/2026-10-29-p5-r10-crwd-profile-admission-evidence/report.json)及[准备摘要](../review/2026-10-29-p5-r10-crwd-profile-admission-evidence/summary.json)分别冻结。输入SHA为`9ea222c3186450b0704d2bf30e219f88ecd29d154267d5fa3869f944b5d4b0ff`；准备摘要中的未登记状态不覆盖后继真实登记结果。测试schema结束后清理，不冒充持久业务部署或工程账户下的生产验收。

## 验证与后继

6项定向检查全部通过：精确用户答复及完整命题绑定、技术／业务任一资格撤销、集团或日期改变不能继承回执、其他三案和统计政策保持。Ruff／格式通过；核心未改，复用仍有效的v3业务及工作流验收。新增Gold0、模型调用0，开发画像完整签收1／4，合格同业组仍0。

复放准备：`backend/.venv/Scripts/python.exe scripts/p5_prepare_crwd_profile_review.py`及`backend/.venv/Scripts/python.exe scripts/p5_admit_crwd_complete_profile.py`，不加`--register`不会写库；输出变化即拒绝覆盖。定向检查入口为证据目录`test_admission.py`。带`--register`为历史写入入口，已有回执时拒绝重跑。

继续独立推进Okta原PDF具体公开日，以及S／RBRK成本边界与各案完整画像；CRWD新签收不传播至其他主体。现有来源／曝光102文件／51家族、203主体排除及CRM／IBM保护交集2保持。
