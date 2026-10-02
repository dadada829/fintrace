# 2026-10-02 P2 来源审计运行诊断

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02 | `7a241e3` + 初版统一入口工作树 | 只读 PG 活跃查询 | 唯一活跃查询为本轮源格审计；重复整表元数据传输导致长运行 |
| 2026-10-02 | 同上 | 校验查询前缀且唯一匹配后取消该查询 | `cancelled=True`；原入口显式失败、事务回滚，未作为通过 |

原始命令及输出如下。该诊断不修改生产代码、开发业务数据或其他会话查询。

## 统一入口长运行诊断：真库活跃查询与等待事件（不回显DSN）

- 开始时间（UTC）：`2026-10-02T13:07:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-db-activity.py`
- 退出码：`0`

```text
[{"pid": 88, "state": "active", "wait_event_type": null, "wait_event": null, "query": "SELECT table_cells.cell_id, table_cells.table_id, table_cells.row_idx, table_cells.col_idx, table_cells.row_span, table_cells.col_span, table_cells.header_path, table_cells.raw_text, table_cells.norm_text, table_cells.value_num, table_cells.value_type, table_cells.is_header, table_cells.bbox, table_cells.page_no, tables.table_id AS table_id_1, tabl"}]

```

## 取消已唯一定位的本轮来源审计查询，令原评测显式失败并回滚

- 开始时间（UTC）：`2026-10-02T13:08:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-db-activity.py --cancel-eval-source-query`
- 退出码：`0`

```text
[{"pid": 88, "state": "active", "wait_event_type": "Client", "wait_event": "ClientWrite", "query": "SELECT table_cells.cell_id, table_cells.table_id, table_cells.row_idx, table_cells.col_idx, table_cells.row_span, table_cells.col_span, table_cells.header_path, table_cells.raw_text, table_cells.norm_text, table_cells.value_num, table_cells.value_type, table_cells.is_header, table_cells.bbox, table_cells.page_no, tables.table_id AS table_id_1, tabl"}]
cancelled=True

```
