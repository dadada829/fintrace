# R10 四命题实际业务／成本意见

`decision.json` 保存指定问题、完整原话“可接受 已核对原文”及适用 O1／O2／C1／C2 的范围。普通消息和结构化答复是同一事件的重复投递，合并为 1 项实际答复、4 个命题、2 家公司的具体业务／成本意见。`proposition-reviews.json` 绑定完整原卡命题、卡片与原件摘要；这是本地证据记录，不是服务端 ReviewReceipt。

`profile-dossiers.json` 是前批四份材料的后继，关闭 Okta／CrowdStrike 对应具体业务／成本待复核项；不回写旧快照。最终控制、完整画像可得性和最终整体验证继续开放，四案运行画像及集团批准仍为 0。SentinelOne、Rubrik 的缺口不因答复改变，统计参数与生产仍未批准。

`control-detail.json` 继续从已有 Okta 完整 PDF 第 74 页核对信托权力限定：脚注13列示的部分受益持股明确不由 McKinnon 本人行使表决和处置权。此为助手来源核对，未取得人的控制关系判断；不把受益所有权、信托名、机构管理或共用投资者直接当作发行人最终控制关系。

11 项检查通过。复跑 `backend/.venv/Scripts/python.exe -B -m pytest docs/review/2026-10-26-p5-r10-business-review-evidence/test_review.py -q`；`bind_review.py` 校验绑定并重放，`record_result.py` 绑定最终 JUnit。无新下载、写库或模型；Gold 74（36 正／38 负）保持。
