# P3 协议采纳 v1

2026-10-12，项目负责人指示“先补task5 6 7和协议采纳，私有复核与隔离条件”，
据此采纳[既有 v0.3 政策](../lexical-ab-protocol-v2.md)及其完整 gates。
原草案和历史证据保留；本次未改变公式、参数网格、预算、分母、阈值或验收政策。

[采纳收据](./adoption.json)绑定原 gates 字节、原协议文本及规范化政策摘要。
[新 gates](./gates.json)由 `scripts/p3_adopted_protocol.py` 校验真实收据和全部政策，
不能通过改 status 或重签文件摘要降低原门槛。

策略缺项为 **0**；正式产物绑定缺项仍为 **8**。
该采纳允许按原政策继续准备公开语料与候选上限检查，尚不允许正式 A/B 或密封验收。
Ceiling 的 Narrative/Table Recall 与 Complete 门均为 **95%**。

实际收据与聚合结果见[本轮记录](../../../implementation/2026-10-12-p3-policy-private-review.md)。
