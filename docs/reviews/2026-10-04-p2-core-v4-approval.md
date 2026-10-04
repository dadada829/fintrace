# P2 v4 金标准人工审批

用户已在本对话回复“确认”，批准绑定下列摘要的整个 v4 包。审批在冻结后、正式运行前登记；P2 退出门仍待一次完整正式验收。

| 范围 | 最终精确结果 |
|---|---|
| 人工确认范围 | 805 条事实；644 条沿用既有审批，161 条新事实 |
| 核心报告 | 20 份，SEC/A股各10；未见保留报告4/20，已消费0/4 |
| 带审批格式检查 | `validated_only`、退出2；缺失前置条件0；消费台账字节未变 |
| 依赖预检 | PostgreSQL及既有表结构可用；生产所需OCR依赖已安装 |

manifest SHA256：`690723aa58f883209778fe16ed76273ea421e1d960de9ffc502f7bed69e84172`。
审批 SHA256：`be86607b341eddad020649dac84a01ef522edf0dfacb80babd7099d5087ef455`。
生产候选 SHA256：`5fbbdbe95d6cc64bbc237dbeb6e38515238259d847dbb4304d541953472617be`。

[真实审批](p2-core-labels-v4/approval.json)、[带审批检查摘要](p2-core-labels-v4/approved-check-summary.json)、
[原候审快照](p2-core-labels-v4/human-review.md)。格式检查不计作业务验收；原候审证据与历史失败原样保留。
