# 双真实签收画像的八阶段报告验证

同一份CRWD／OKTA实际签收输入已完成八State工作流、证据封存与报告发布，全部8／8通过。实际发布报告与同一输入离线计算完全一致；统计政策仍为空，报告保留degraded及R10未评估，未新增Gold。

## 最终有效结果

| 检查范围 | 结果 |
| --- | --- |
| 输入身份 | `008027f2a1ec5442471d649db6c1786c61e4b3da18bd40fd4511a745f74479e7`，未修改已签收画像／事实／政策 |
| 来源登记 | 36引用／3受限来源环境，提交后新会话回读一致 |
| 完整工作流 | sources、facts、equations、peers、screen、evidence、rank、report，8／8通过 |
| 运行同业产物 | Okta真实值1条、S／RBRK排除2条，与原生比较逐项一致；`policy_unconfigured`，Q1／Q3为空 |
| 发布及版本绑定 | 各1条；发布报告与离线报告一致，12条事实来源状态保留 |
| 零调用 | 费用账本0、供应商回执0、模型调用0；未使用付费额度 |
| 独立回读检查 | 3通过，失败／错误／跳过均0；含报告及渲染回放、财务依据与统计缺口、单次发布及零费用 |
| 资源清理 | 退出随机自有schema后，实际查询PG目录确认该schema不存在 |

[工作流回执](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/workflow-result.json)、[八阶段状态](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/progress.json)、[持久化同业产物](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/persisted-peers.json)、[实际发布产物](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/published-report.json)、[清理回读](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/cleanup-verification.json)及[测试XML](../review/2026-10-29-p5-r10-signed-profile-workflow-evidence/readback-tests.xml)分别保留。

来源核验后先dispose全部来源引擎，回调只接收目标库factory与已登记输入；工作流不装配来源连接。此项验证的是冻结输入的离线消费，不以停止来源服务器作为条件。增加的回调仅在探针脚本内，旧登记入口默认行为保持；未改变产品或生产工作流。Ruff／格式及本地提交门通过，核心代码未改，复用既有v3与旧版本回归。

真实写入由负责人运行的随机自有schema夹具执行，已在退出后清理；这是开发集成验证，报告发布也只发生于该隔离schema。没有留存业务部署或新增工程账户部署验收。脚本`backend/.venv/Scripts/python.exe scripts/p5_verify_signed_profile_workflow.py`为真实复现入口，已存在成功回执时拒绝重复写入；离线检查运行证据目录`test_readback.py`。

## 后续准入边界

完整开发画像2／4、工程候选画像缺口6保持，S／RBRK尚无完整业务批准。SentinelOne当期库存／服务成本未可靠量化，不能用历史库存核销证明当期影响为零；Rubrik期限许可、重大权利及配套成本仍未约束，不能仅按订阅收入占比放行。复用[原文成本见证](2026-10-29-p5-r10-remaining-cost-boundaries.md)，不重复摄取同一原件或扩签旧意见。

当前两个独立合格集团，对任一目标仅有1个peer。即使另行选择代码允许的最低2个peer，现有资格仍不足；设置统计参数本身不能消除缺口。固定四案及研究截止保持，须先取得足够独立且可比的完整画像，再冻结业务统计政策和相应标签；不得从夹具补入3／1.5，不以双向视图计两个新样本。Gold仍74＝36正／38负，整体阈值、M4/M5及生产门开放。
