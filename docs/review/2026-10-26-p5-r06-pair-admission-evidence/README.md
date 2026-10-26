# Alphabet／NVIDIA R06 实际工程输入证据

真实工程账户完成两原件摄取及八项主表事实，导出两份双年度快照；负责人独立 reader 回查一致。最终工程解释器下 25 项检查通过，Gold 74、模型 0；本批只完成事实输入，不选择比较政策／阈值，不声称 R06 已触发。

- [阶段记录](../../implementation/2026-10-26-p5-r06-pair-admission.md)、[最终汇总](summary.json)。
- [实际摄取](artifacts/ingestion.json)、[reader 环境绑定](artifacts/reader-binding.json)、[实际分母及权限](artifacts/readback.json)、[独立算式](artifacts/calculation.json)。
- [Alphabet 快照](artifacts/GOOG/snapshot.json)、[NVIDIA 快照](artifacts/NVDA/snapshot.json)、[工程进程收据](execution-receipt.json)、[负责人回查](owner-readback.json)、[部署收据](deployment-receipt.json)。
- `preflight-tests.xml`／`snapshot-tests.xml` 是源码环境的早期成功结果；最终使用工程环境的 `engineering-tests.xml`，25 项包含前两组，不重复计数。

专用库及执行包保留。实际 writer／reader 仅从本批 private 文件读取，维护凭证未进入工程目录。旧 Meta／Chevron 等批次未重跑或覆盖。业务原话、Gold 及来源曝光依赖沿用[准备阶段](../2026-10-26-p5-r06-goog-nvda-preparation-evidence/README.md)。

在仓库根使用原工程解释器离线复核及重算（不连数据库）：

```powershell
& D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r06-pair-admission-evidence/record_result.py
& D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r06-pair-admission-evidence/replay.py --check
```

确需重新读取保留库时，使用原冻结工程包及 reader：

```powershell
& D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B D:/fintrace-engineering/p5-r06-pair-admission-20261026/execution/docs/review/2026-10-26-p5-r06-pair-admission-evidence/run.py --check-db
```

已完成，无需再次初始化、发送工程启动命令或摄取原件。任何环境不符均保留失败，不回落到其他库、身份或解释器；准备和工程准入的结束不改变 R10／B1 等原有决策边界。
