# P2 阶段提交与最终封存证据完整性

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | c89e1eb；生产71307d6481e6 | 完整核心长事务进度只读观察（UTC 10:44:07） | exit 0；原输出见同名节 |
| 2026-10-03 | c89e1eb；生产71307d6481e6 | 完整核心中段原格事务只读观察（UTC 10:50:43） | exit 0；原输出见同名节 |
| 2026-10-03 | c89e1eb；生产71307d6481e6 | 阶段提交后原始证据及完整核心候选身份复核（UTC 10:32:05） | exit 0；原输出见同名节 |
| 2026-10-03 | c89e1eb；生产71307d6481e6 | 从封存扩展裁决导出三个独立指标及空分母边界（UTC 10:34:20） | exit 0；原输出见同名节 |

## 阶段提交后原始证据及完整核心候选身份复核

- 开始时间（UTC）：`2026-10-03T10:32:05+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/verify-stage-evidence.py`
- 退出码：`0`

```text
{"sealed_parts_verified": 35, "original_bytes_verified": 10229626, "production_unchanged": true, "evaluator_unchanged": true, "gold_unchanged": true, "boundary": "只验证已封存字节与当前候选身份；不替代正在运行的核心生产分数。"}

```

## 从封存扩展裁决导出三个独立指标及空分母边界

- 开始时间（UTC）：`2026-10-03T10:34:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/report-extension-metrics.py`
- 退出码：`0`

```text
{"季度候选辅助筛查": {"available": 410, "match": 224, "mismatch": 0, "no_data": 186, "returned": 224, "returned_precision": "1", "coverage": "0.5463414634146341463414634146", "end_to_end_exact": "0.5463414634146341463414634146"}, "港股固定完整身份": {"available": 10, "match": 7, "mismatch": 0, "no_data": 3, "returned": 7, "returned_precision": "1", "coverage": "0.7", "end_to_end_exact": "0.7"}, "附注明细": {"available": null, "match": null, "mismatch": null, "no_data": null, "returned_precision": null, "coverage": null, "end_to_end_exact": null, "status": "未建立独立事实金标准；未评测"}}

```

## 完整核心长事务进度只读观察

- 开始时间（UTC）：`2026-10-03T10:44:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/core-readonly-progress.py`
- 退出码：`0`

```text
{"activity": [{"pid": 834, "state": "idle in transaction", "wait_event_type": null, "wait_event": null, "xact_start": "2026-10-03 10:30:58.476639+00:00", "operations": [["INSERT INTO", "table_cells"]]}], "boundary": "只读进程进度；不返回查询参数、连接配置或事实值，不代表评分或通过。"}

```

## 完整核心中段原格事务只读观察

- 开始时间（UTC）：`2026-10-03T10:50:43+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/core-readonly-progress.py`
- 退出码：`0`

```text
{"activity": [{"pid": 834, "state": "idle in transaction", "wait_event_type": "Client", "wait_event": "ClientRead", "xact_start": "2026-10-03 10:30:58.476639+00:00", "operations": [["INSERT INTO", "table_cells"]]}], "boundary": "只读进程进度；不返回查询参数、连接配置或事实值，不代表评分或通过。"}

```
