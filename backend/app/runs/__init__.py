"""P4 编排内核：持久线性内核（P4-A）。

分层（ADR-0034 D2/D3）：

- `canonical`：动作参数规范化协议与 hash（纯函数）。
- `budget`：预算账本数学（纯函数）；DB 侧的原子协议在 `repository`。
- `repository`：四表的同事务协议 —— 创建、CAS 领取/接管、heartbeat、步骤迁移、事件追加。
- `worker`（后续）：lease 扫描器与线性执行器（独立进程）。

状态与事件同事务；所有 worker 写入先锁 `runs` 行再写子表
（锁顺序 runs → run_steps → ledger/events）。
"""

from __future__ import annotations

__all__: list[str] = []
