# Meta 双年度真实工程输入准入

已完成：1 份原件、73 表、4 条主表事实、1 份双年度快照，独立只读回查及 20＋17 项检查通过。最终结果见[实施记录](../../implementation/2026-10-25-p5-r06-meta-admission.md)与 `summary.json`；不得再次调用摄取或启动入口。

本批复用已经暴露的 Meta FY2025 HTML 完整原件，独立准备新库和受限角色，固定 FY2024、FY2025 的总收入与经营现金流四条主表事实。不得用旧批次收据替代本批实际执行，不补造来源字段。

`source.py`、`prepare.py` 和 `run.py` 绑定原件、生产代码、依赖、真实工程账户及四条完整原生候选。`dispatch.ps1` 通过既有守卫核验固定 PID/SID/创建时间及空闲提示符；工程账户建立独立目录，负责人验包后才放行摄取。失败保留原作业与检查点，不自动重试。

`check_ready.py` 验证开始前空库及权限；`collect.ps1` 采集真实进程和完成收据；`replay.py` 对实际快照独立复算两种增速及差值，记录 Decimal28 顺序运算与精确分数的一次舍入差异。`test_preflight.py`、`test_snapshots.py` 与 `record_result.py` 生成最终有效验收证据。

完成后的复查仅运行以下只读入口（在仓库根，使用登记的 private reader）：

```powershell
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-meta-admission-evidence/run.py --check-db
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r06-meta-admission-evidence/replay.py --check
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B -m pytest docs/review/2026-10-25-p5-r06-meta-admission-evidence/test_snapshots.py -q --override-ini addopts=''
```

工程目录：`D:/fintrace-engineering/p5-r06-meta-admission-20261025/execution`；私有准备目录：`backend/var/p5-r06-meta-admission-20261025`。原件与凭证不进入 Git。产品代码变化后在保留的工程目录复查，不能覆盖旧运行清单。历史 C3 复核意见不迁移到新快照；本批不新增 Gold、不选择阈值、不调用模型，也不改变 B1 解冻状态。
