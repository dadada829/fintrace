# p6-gateway-v1 调用矩阵与进程终止工程专项

日期：2026-10-20。状态：具名矩阵与三窗口专项通过，P6 WP06 总验收开放。

- `matrix.csv`：八个工具×API/workflow/replan/resume/replay，共四十个具名单元；replay 为只读回放，准备数据的一次发送与回放零发送分列。
- `crashes.csv`：三个窗口各十次独立 worker 进程终止，记录原动作、PID、指纹、自然 lease/fencing、查询次数和预算。十项保留 unknown，二十项成功，均无新增业务发送。
- `manifest.json`：最终专项分母、候选、政策和原始证据入口。

数据来自真实 PostgreSQL 随机 schema 与独立假 MCP，使用受控/合成协议输入，不是财务 gold、真实外发/删除或生产启用证明。[实现与限制](../../../implementation/2026-10-20-p6-matrix-crash.md)保留各项边界；[原始证据](../../../review/2026-10-20-p6-matrix-evidence/README.md)保留最终及历史结果。
