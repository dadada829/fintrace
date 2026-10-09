# P3 Task 4：公开角色部署验收

负责人已在 CentOS `192.168.100.128` 执行运行环境部署包。
本阶段只读归档公开收据并复核实际路径权限、源码和镜像，**公开角色试点通过**。
原 [部署包记录](./2026-10-09-p3-task4-owner-runtime.md)保留当时待安装快照。

| 最终有效检查 | 结果 |
|---|---|
| 公开验收项 | 10 通过，0 失败 |
| 三个实际 UID | engineer 1000、runner 1001、scorer 1002，互不相同且非 root |
| 独立角色实际文件可读矩阵 | engineer 四项均不可读；runner 仅候选输入可读；scorer 仅评分输入可读 |
| 输出前评分权限 | scorer 四项均不可读，历史交付收据与当前实际路径检查一致 |
| 并发首次消费 | 16 次尝试，1 次提交；本阶段未追加消费 |
| pilot 账本收据 | 5 个事件；准备/候选消费/评分各 1 次，失败批次 0 |
| 正式 Holdout 消费 | 0 次 |
| 引用契约 | quote-norm-v1 验证通过 |
| 固定包与镜像 | 源码摘要逐文件一致，实际 image ID 与负责人保存的 ID 一致 |

检查路径依次为候选输入、评分输入、公开 control Gold、pilot 账本。
普通工程 UID 的拒绝不代表工程进程无法经已恢复的 root SSH 进入管理员环境。
本轮保留用户要求的 root SSH；当前管理员隔离与宿主机隔离均未成立，
`vm_engineering_isolation_verified=false`、`host_isolation_verified=false`、
`task4_formal_ready=false`。公开试点不是正式密封或检索成绩。

原公开 [部署收据](./2026-10-09-p3-task4-role-pilot-acceptance-evidence/live/public-receipt.json)、
[当前实测](./2026-10-09-p3-task4-role-pilot-acceptance-evidence/live/live.json)、
[验收结果](./2026-10-09-p3-task4-role-pilot-acceptance-evidence/live/verification.json)
分开归档；没有读取 Holdout 正文、私有题集或 DB 凭证，也没有重跑已消费的 pilot。

复跑 [capture.py](./2026-10-09-p3-task4-role-pilot-acceptance-evidence/capture.py)，
传入不存在的新输出目录。首次部署代码及历史隔离/SSH 恢复记录保持原样。
本阶段只改证据与当前状态文档，不重复业务单元/集成测试；提交执行仓库适用钩子。

下一步使用已消费的 P2 原文与冻结标注，完成 50 条公开 Train/Dev 指南试点材料与独立复核。
其后补齐正式题集、未见资格与隔离条件，完成正式 split/seal。
