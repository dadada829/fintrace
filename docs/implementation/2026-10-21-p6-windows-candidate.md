# P6 当前冻结候选 Windows 双身份验收

2026-10-21：当前候选实际 Windows 双身份验收通过，WP06 总验收仍开放。[最终结果](../review/2026-10-21-p6-windows-candidate-evidence/results.json)、[公开证据与复跑说明](../review/2026-10-21-p6-windows-candidate-evidence/README.md)、[逐文件摘要](../review/2026-10-21-p6-windows-candidate-evidence/SHA256SUMS.json)。

候选 SHA256 为 `8829d9c35b79883fc2be76120cb0aaeeabd85e2b2be398bf77ed85bbe0ab1132`，源码对应 `1b159911cea432c7fe0b6d465201fbd17867f75d`。本轮未改冻结源码；960 项源码/固定夹具绑定复核通过，工程账户实际部署的 206 个源码摘要一致。正式入口同时核验候选随机 nonce、实际 SID、子进程和公开签名，再登记不可变回执。

| 验证项 | 最终有效结果 |
| --- | --- |
| 应用父/子进程禁止权限 | 20/20 拒绝，实际 Windows 错误码均为 5 |
| 独立签名与应用验签 | 2 次签名，首签/更新后均 complete |
| 真实应用数据库追加/独立锚定 | 均到 seq=2，旧 seq=1 回执保留 |
| 应用探针退出码 | 0 |
| 临时数据库资源清理 | 检查 2 个 schema、6 个角色，残留均为 0 |

实际应用 SID 为 `S-1-5-21-209110835-2573414607-402027490-1011`，锚定账户 SID 为 `S-1-5-21-209110835-2573414607-402027490-1003`；应用父/子进程为 37360/16100。应用 Python 3.11.16、cryptography 50.0.2；锚定侧 Python 3.13.12、cryptography 46.0.5，双方 SQLAlchemy 2.0.54、psycopg 3.3.6、pydantic 2.13.5。同代码候选的两个运行环境分别登记，不声明平台或依赖完全相同。

认证等待超时、控制台原生 CP936 输出与 UTF-8 解码冲突，以及控制器登记时缺少模块搜索路径的失败均保留在原始证据中。最终应用命令仅临时设置 PYTHONUTF8=0 并恢复原值 1；未修改系统代码页或机器策略。登记改用仓库根目录模块入口 `python -m scripts.p6_unified_acceptance windows ...` 完成，不修改冻结代码。上述准备/登记错误不计入最终 20 项权限测试分母。

数据库资源已清理；两个自有 Windows 目录及其密钥仍保留原保护权限，公开归档仅含白名单证据，不含私钥、客户端配置或数据库凭据。

本轮新增 pytest 执行数为 0。源码及候选未变，复用此前该候选的 302 项 P6 分组和 3 项真实 Chrome 回执；4,833 项钩子单元为上一轮成绩，不称本轮重跑通过。公开证据 44 文件的摘要单独封存。

下一步先独立串行取得延迟基线，再完成该候选其余八组：governance 75、matrix 40、crash 34、late_owner 14、records 8、audit_database 1、audit_permissions 32、compatibility 40。当前外部门只剩 isolated_latency，统一入口仍 incomplete。真实 L2/L3 业务适配、供应商能力、报告内容签核和生产生命周期仍开放。本轮模型费用 ¥0，生产未启用，提交仅本地保存、未 push。
