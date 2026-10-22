# P6 正式延迟门与新候选证据

[最终结果](results.json)、[入口状态](candidate-status.json)与[实施记录](../../implementation/2026-10-22-p6-formal-latency.md)。

candidate/ 保存全新候选、固定用例身份、逐次原始证据及不可变回执；source-bindings.json 绑定实现提交与源码字节。原候选目录保持原样，未移植其通过回执。公开白名单排除 Chrome 隔离 profile/缓存，仅归档候选清单、收集身份、具名 JSON 证据、JUnit、日志及回执。execution/ 保存本轮可复跑脚本、JUnit 和执行日志；最新失败或中断尝试也保留。

execution/ 中的一次性编排脚本记录当次路径；如需复跑，应复制到新的 backend/var 工作目录并更新路径，不要从归档目录原地执行，也不要覆盖本候选或复用其 nonce。

复跑使用新的 backend/var 目录：先 python -m scripts.p6_unified_acceptance freeze --candidate 新目录，再 latency --candidate 新目录，之后逐组 run --group 组名。Windows 门必须创建新隔离目录、部署当前候选并由实际工程账户执行后登记，不能复签旧目录。

不归档私钥、private/state.json、client.json 或数据库凭据；敏感 URI 如需遮盖，redactions.json 保存原摘要与遮盖位置。SHA256SUMS.json 校验公开封存字节。本机工程延迟没有生产 SLA 或历史改进含义；假 MCP 工程通过不关闭真实业务与生产资格。
