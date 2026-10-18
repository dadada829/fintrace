# P4-A 崩溃矩阵证据（ADR-0034 D4）

- 时间：2026-10-16T15:56:29.663798+00:00 ~ 2026-10-16T16:05:14.881449+00:00
- 数据库：192.168.100.128:5432/postgres（隔离 schema `p4_matrix_58cebad04bae`，跑完即删）
- lease_ttl_s=60；每窗口 10 次独立进程 SIGKILL
- 计划 3 步；基线预期 spent tokens=93

## 判定口径

- W1/W2/W4 与可查询的 W3：恢复后必须与无崩溃基线**同状态、同 digest**；
  digest 只覆盖业务结果（kind/status/步骤状态与 result/预算 spent），
  排除 run/trace 身份、时间、attempt、fencing 与事件序号。
- 外部调用次数（假供应商回执数）与账本重放单独核验，不用 digest 隐藏重复消费。
- 外部不确定性变体的正确结果是停在 `unknown`（可查询时对账成功），不进可恢复分母。

## 结果

- 基线：status=succeeded digest=`768ed5030c04ef97` receipts=3
- W1（W1_claim_committed）：10/10 通过
- W2（W2_reserve_committed）：10/10 通过
- W3（W3_send_done_before_settle）：10/10 通过
- W4（W4_step_succeeded_committed）：10/10 通过
- 变体 INTENT_before_send（期望 unknown）：通过 —— intent 已提交、实际发送前被杀：按可能已发送处理，无回执 → unknown
- 变体 W3_no_protocol（期望 unknown）：通过 —— 供应商无查询协议：回执在盘上但对账方查不到，保持 unknown
- 变体 W3_usage_missing（期望 unknown）：通过 —— 回执缺用量：不能当 0，保持 unknown 且预留不释放
- 变体 W3_settle_flushed（期望 recovered）：通过 —— 结算事务提交期间被杀：整事务回滚，恢复后按回执对账成功

## 结论

全部窗口与变体通过：崩溃恢复与无崩溃基线同状态同 digest，无重复外发，账本可重放。
