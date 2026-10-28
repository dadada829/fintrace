# other表修复离线盘点证据

本目录对应[阶段记录](../../implementation/2026-10-28-other-table-facts-inventory.md)。仅盘点三份已暴露的公开原件，未改产品规则、冻结语料或业务库；未调用模型。A阶段的离线基线与首批范围已冻结，后续修复仍需满足P3封存／明确解冻窗口。

| 文件 | 用途 |
| --- | --- |
| `plan.json` | 原件／公开名册／历史归档摘要，逐表分流、首批类型和明确参考源格；解冻状态为尚未确认 |
| `inventory.json` | 全表定位、网格摘要、表头／标签、实际候选与缺口；独立原件回查、原始context和主表同值候选定位；实际产品及工具源码摘要 |
| `summary.json` | 最终精确结果、统计口径和当前14项工具检查成绩 |
| `test_inventory.py` | 使用真实原件验证完整盘点、零联网运行及来源／语义／期间／维度／金额／引用拒收 |
| `tests-current.xml` | 最终工具版本的JUnit；`tests.xml`和`tests-final.xml`为早期版本的成功快照，分别保留，不合并计数 |

`inventory.json`中完整候选是当前规则的内存产物，未经过本批Committer写入；历史收据是2026-10-11归档身份，未重新连接旧库。首批17个源格已有主表同值候选，不能据此承诺新增17条活跃事实。`expected_source_authority`表示目标，`parsed_source_authority`保留当前实际结果。

在仓库根运行只读复查；要求本机原件、名册、历史归档及登记代码摘要不变，结果不同直接失败，不覆盖原证据：

```powershell
$env:PYTHONUTF8 = '1'
& backend/.venv/Scripts/python.exe scripts/other_table_inventory.py --output docs/review/2026-10-28-other-table-inventory-evidence/inventory.json --verify
```

定向工具检查：

```powershell
& backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-28-other-table-inventory-evidence/test_inventory.py -q -o addopts=
```

这些命令不执行上传、索引、事实补建或模型调用。泛化、当前数据库基线和产品修复的隔离库验收尚未执行，不用本目录结果代替后续成绩；原方案与ADR-0059仍在原工作区位置保留。
