# P6 报告导出新候选资格证据

[最终结果](results.json)、[入口状态](candidate-status.json)、[源码绑定](source-bindings.json)及[实施记录](../../implementation/2026-10-23-p6-report-qualification.md)。

candidate/ 仅保存本候选最终有效尝试的白名单材料：冻结清单/收集身份、JUnit、日志、执行锁记录、回执及具名 JSON 元数据。真实报告组的 19 份正文边界、授权竞争、Chrome 和备份恢复证明由回执逐文件绑定。Windows 证据包含两实际身份和独立 MCP 子进程身份、数据库/WAL/SHM ACL、只读拒绝和重启回读。

失败原件保留于 backend/var 私有工作目录，private-attempts.json 登记摘要；不能复用或拼接其成绩。Chrome profile、数据库文件、报告正文、私钥、client.json、private/state.json 与凭据不归档。URI 用户信息替换若发生，redactions.json 记录原始与公开摘要；资格由原始候选实际验得，SHA256SUMS.json 校验公开字节。

复跑必须使用全新 backend/var 目录：freeze、独立 latency、逐组 run，Windows 必须绑定新指纹/nonce 和全新隔离目录。execution/ 的一次性编排仅供追溯，不要从归档路径原地执行。工程通过不代表财务内容人工签核或生产启用。
